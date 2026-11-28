"""Preview and bounded, approved batch file-copy planning."""
from __future__ import annotations

from pathlib import Path

MAX_BATCH_FILES = 25
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_BATCH_BYTES = 250 * 1024 * 1024


def plan_batch_file_operation(operation: str, source_folder: str, destination_folder: str, pattern: str, broker, allowed_roots):
    """Build per-file PolicyBroker proposals for a bounded, non-recursive batch."""
    if operation not in {"copy_file", "move_file"}:
        raise ValueError("Only batch copy and batch move are supported.")
    if not isinstance(pattern, str) or not pattern.strip() or len(pattern) > 100:
        raise ValueError("Enter a filename pattern such as *.pdf.")
    pattern = pattern.strip()
    if any(sep in pattern for sep in ("/", "\\")) or ".." in pattern or "\x00" in pattern:
        raise ValueError("Pattern must be a filename pattern only, not a path.")
    raw_source = Path(source_folder).expanduser()
    raw_destination = Path(destination_folder).expanduser()
    if raw_source.is_symlink() or raw_destination.is_symlink():
        raise ValueError("Source and destination folders must not be symbolic links.")
    source = raw_source.resolve(strict=True)
    destination = raw_destination.resolve(strict=True)
    if not source.is_dir():
        raise ValueError("Source must be an existing regular folder.")
    if not destination.is_dir() or destination.is_symlink():
        raise ValueError("Destination must be an existing regular folder.")
    candidates = []
    for item in sorted(source.glob(pattern), key=lambda p: p.name.casefold()):
        try:
            if item.is_symlink() or not item.is_file():
                continue
            size = item.stat().st_size
            if size > MAX_FILE_BYTES:
                raise ValueError(f"{item.name} exceeds the 50 MB per-file batch limit.")
            candidates.append((item, size))
            if len(candidates) > MAX_BATCH_FILES:
                raise ValueError(f"Batch exceeds the {MAX_BATCH_FILES}-file limit.")
        except OSError:
            continue
    if not candidates:
        raise FileNotFoundError("No matching regular files were found in the source folder.")
    total = sum(size for _, size in candidates)
    if total > MAX_BATCH_BYTES:
        raise ValueError("Batch exceeds the 250 MB total size limit.")

    proposals = []
    try:
        for source_file, size in candidates:
            target = destination / source_file.name
            proposal = broker.propose_file_operation(
                operation, str(source_file), str(target), allowed_roots
            )
            proposals.append({
                "proposal": proposal,
                "source": str(source_file),
                "destination": str(target),
                "size": size,
            })
    except Exception:
        for item in proposals:
            try:
                broker.reject(item["proposal"].action_id)
            except Exception:
                pass
        raise
    return proposals


def plan_batch_copy(source_folder: str, destination_folder: str, pattern: str, broker, allowed_roots):
    return plan_batch_file_operation("copy_file", source_folder, destination_folder, pattern, broker, allowed_roots)


def plan_batch_move(source_folder: str, destination_folder: str, pattern: str, broker, allowed_roots):
    return plan_batch_file_operation("move_file", source_folder, destination_folder, pattern, broker, allowed_roots)


def format_batch_file_preview(proposals, operation="copy_file"):
    label = "BATCH MOVE" if operation == "move_file" else "BATCH COPY"
    total = sum(item["size"] for item in proposals)
    lines = [
        f"{label} PREVIEW — NO FILES HAVE BEEN CHANGED",
        f"Files: {len(proposals)} / {MAX_BATCH_FILES}",
        f"Total: {total / 1024 / 1024:.2f} MB / {MAX_BATCH_BYTES / 1024 / 1024:.0f} MB",
        "",
    ]
    for item in proposals:
        lines.append(f"{item['size']:>12} bytes  {Path(item['source']).name}")
        lines.append(f"    → {item['destination']}")
    lines.extend(["", "VICE will not overwrite existing destinations. Each operation uses the existing policy broker."])
    if operation == "move_file":
        lines.append("WARNING: successful moves remove source files. A later failure can leave a partially completed batch.")
    return "\n".join(lines)


def format_batch_copy_preview(proposals):
    return format_batch_file_preview(proposals, "copy_file")


def execute_batch_file_operation(proposals, broker, execute_function):
    """Execute prebuilt proposals; stop on first error and report partial success."""
    completed = []
    for index, item in enumerate(proposals):
        proposal = item["proposal"]
        try:
            approved = broker.approve(proposal.action_id, proposal.fingerprint)
            result = execute_function(approved)
            completed.append({"source": item["source"], "destination": item["destination"], "result": result})
        except Exception as exc:
            for remaining in proposals[index + 1:]:
                try:
                    broker.reject(remaining["proposal"].action_id)
                except Exception:
                    pass
            return {
                "completed": completed,
                "failed_source": item["source"],
                "error": f"{type(exc).__name__}: {exc}",
                "stopped": True,
            }
    return {"completed": completed, "failed_source": None, "error": None, "stopped": False}


def execute_batch_copy(proposals, broker, execute_function):
    return execute_batch_file_operation(proposals, broker, execute_function)


def execute_batch_move(proposals, broker, execute_function):
    return execute_batch_file_operation(proposals, broker, execute_function)
