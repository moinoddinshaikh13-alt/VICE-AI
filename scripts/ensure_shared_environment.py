"""Create or reuse a VICE-wide, dependency-versioned Windows Python environment."""
from __future__ import annotations
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import venv

def requirement_manifests(project_root: Path) -> list[Path]:
    candidates = {project_root / "requirements.txt"}
    separately_managed_manifests = {
        "dev-security-requirements.txt",
        "qwen-asr-requirements.txt",
        "qwen-asr-torch-requirements.txt",
        # Installed on demand by setup_voice_model.bat into the shared
        # environment. Changes here must update that add-on, not rotate the
        # core environment and force every VICE copy to create a duplicate.
        "voice-optional-requirements.txt",
        # Desktop UI runtime is reconciled by install_and_run.bat on every launch.
        # Its version must not rotate/reinstall the shared core environment.
        "desktop-requirements.txt",
    }
    candidates.update(
        p for p in project_root.glob("*-requirements*.txt")
        if p.name not in separately_managed_manifests
    )
    return sorted((p for p in candidates if p.is_file()), key=lambda p: p.name.casefold())

def dependency_fingerprint(project_root: Path) -> str:
    digest = hashlib.sha256()
    manifests = requirement_manifests(project_root)
    if project_root / "requirements.txt" not in manifests:
        raise FileNotFoundError("requirements.txt is missing from the VICE package.")
    for path in manifests:
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()

def environment_key(project_root: Path, base_python: Path | str | None = None) -> str:
    base = Path(base_python or sys.executable).resolve()
    fingerprint = dependency_fingerprint(project_root)
    cache_tag = sys.implementation.cache_tag or "python"
    platform_tag = sysconfig.get_platform().replace("-", "_").replace(".", "_")
    base_tag = hashlib.sha256(os.path.normcase(str(base)).encode("utf-8")).hexdigest()[:10]
    return f"py{sys.version_info.major}{sys.version_info.minor}-{cache_tag}-{platform_tag}-{base_tag}-{fingerprint[:20]}"

def _is_reparse_point(path: Path) -> bool:
    if os.name != "nt":
        return False
    get_attributes = ctypes.windll.kernel32.GetFileAttributesW
    get_attributes.argtypes = [ctypes.c_wchar_p]
    get_attributes.restype = ctypes.c_uint32
    attributes = get_attributes(str(path))
    return attributes != 0xFFFFFFFF and bool(attributes & 0x400)

def _same_path(left: Path, right: Path) -> bool:
    try:
        return os.path.samefile(left, right)
    except OSError:
        return os.path.normcase(os.path.abspath(left)) == os.path.normcase(os.path.abspath(right))

def _validate_runtime(python: Path, expected_version: tuple[int, int] | None = None) -> None:
    code = (
        "import sys, tkinter; "
        "assert (3, 11) <= sys.version_info[:2] < (3, 15), 'Unsupported Python version'; "
        "assert sys.argv[1] == 'any' or sys.version_info[:2] == tuple(map(int, sys.argv[1].split('.'))), "
        "'Python minor version mismatch'; "
        "print('Python:', sys.version.split()[0]); "
        "print('Tcl/Tk:', tkinter.Tcl().eval('info patchlevel'))"
    )
    expected = "any" if expected_version is None else f"{expected_version[0]}.{expected_version[1]}"
    subprocess.run([str(python), "-c", code, expected], check=True)

def _install_core_requirements(python: Path, project_root: Path) -> None:
    subprocess.run(
        [str(python), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(project_root / "requirements.txt")],
        cwd=str(project_root), check=True,
    )
    subprocess.run([str(python), "-m", "pip", "check"], cwd=str(project_root), check=True)

def _portable_shared_environment_root(project_root: Path) -> Path | None:
    """Find the user's VICE-AI folder when Current and Old-Releases sit beside each other."""
    for candidate in (project_root, *project_root.parents):
        if (candidate / "VICE-Current").is_dir() and (candidate / "Old-Releases").is_dir():
            return candidate / "Shared-Dependencies" / "python-environments"
    return None


def _shared_environment_path(project_root: Path, local_app_data: Path) -> Path:
    portable_root = _portable_shared_environment_root(project_root)
    if portable_root is not None:
        return portable_root / environment_key(project_root)
    # Keep compatibility with users whose VICE folder is not in the recommended layout.
    return local_app_data / "ViceAI" / "python-environments" / environment_key(project_root)

def _prepare_shared_environment(project_root: Path, env_path: Path) -> Path:
    python = env_path / "Scripts" / "python.exe"
    env_path.parent.mkdir(parents=True, exist_ok=True)
    if not python.is_file():
        print(f"Creating shared VICE Python environment: {env_path}")
        venv.EnvBuilder(with_pip=True, upgrade_deps=False).create(env_path)
    _validate_runtime(python, sys.version_info[:2])
    _install_core_requirements(python, project_root)
    marker = {
        "environment_key": env_path.name,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
        "base_python": str(Path(sys.executable).resolve()),
        "dependency_fingerprint": dependency_fingerprint(project_root),
        "requirement_manifests": [p.name for p in requirement_manifests(project_root)],
    }
    marker_path = env_path / ".vice-environment.json"
    temporary = marker_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, marker_path)
    return python

def _create_junction(link_path: Path, target_path: Path) -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    command = f'mklink /J "{link_path}" "{target_path}"'
    subprocess.run(command, cwd=str(link_path.parent), shell=True, check=True)
    if not (link_path / "Scripts" / "python.exe").is_file():
        raise RuntimeError("The .venv junction was created, but its Python interpreter is not accessible.")

def ensure_environment(project_root: Path, local_app_data: Path | None = None) -> Path:
    project_root = project_root.resolve()
    if os.name != "nt":
        raise RuntimeError("The shared .venv junction installer is supported on Windows only.")
    base_version = sys.version_info[:2]
    if not (3, 11) <= base_version < (3, 15):
        raise RuntimeError("VICE requires Python 3.11, 3.12, 3.13 or 3.14.")
    local_root = Path(local_app_data or os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")).resolve()
    link_path = project_root / ".venv"

    # Keep existing real per-folder environments intact for older installations.
    if os.path.lexists(link_path) and not _is_reparse_point(link_path):
        legacy_python = link_path / "Scripts" / "python.exe"
        if not legacy_python.is_file():
            backup = next(
                (project_root / f".venv-incomplete-{index}" for index in range(1000)
                 if not os.path.lexists(project_root / f".venv-incomplete-{index}")),
                None,
            )
            if backup is None:
                raise RuntimeError("Could not find a safe name to preserve the incomplete .venv folder.")
            link_path.rename(backup)
            print(f"Preserved incomplete local environment as {backup.name}.")
        else:
            _validate_runtime(legacy_python)
            _install_core_requirements(legacy_python, project_root)
            print("Using the existing per-folder VICE environment; it has been preserved.")
            return legacy_python

    env_path = _shared_environment_path(project_root, local_root)
    _prepare_shared_environment(project_root, env_path)

    if os.path.lexists(link_path):
        if _is_reparse_point(link_path):
            try:
                current_target = link_path.resolve(strict=False)
            except OSError:
                current_target = None
            if current_target is not None and _same_path(current_target, env_path):
                print(f"Reusing shared VICE environment: {env_path}")
                return link_path / "Scripts" / "python.exe"
            # Remove only the old junction; retain its target for older VICE copies.
            os.rmdir(link_path)
        else:
            raise RuntimeError("Refusing to replace an existing non-junction .venv folder.")

    _create_junction(link_path, env_path)
    _validate_runtime(link_path / "Scripts" / "python.exe", base_version)
    print(f"VICE shared environment ready: {env_path}")
    return link_path / "Scripts" / "python.exe"

def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare VICE's shared Windows Python environment.")
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        ensure_environment(args.project_root)
    except Exception as exc:
        print(f"VICE environment setup failed: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
