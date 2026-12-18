"""Create and load a local self-signed TLS certificate for the LAN companion API."""
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
from pathlib import Path
import os
import socket
import ssl
import uuid
from .windows_acl import secure_current_user_acl

def ensure_certificate(cert_path, key_path, bind_host):
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
    except ImportError as exc:
        raise RuntimeError("Install requirements.txt; the cryptography package is required for TLS.") from exc

    cert_file, key_file = Path(cert_path), Path(key_path)
    cert_file.parent.mkdir(parents=True, exist_ok=True)
    secure_current_user_acl(cert_file.parent, is_directory=True)
    if cert_file.exists() != key_file.exists():
        raise RuntimeError("VICE TLS certificate/key pair is incomplete. Resolve it explicitly; VICE will not overwrite a partial pair.")
    if cert_file.exists() and key_file.exists():
        secure_current_user_acl(key_file, is_directory=False)
        cert = x509.load_pem_x509_certificate(cert_file.read_bytes())
        return cert_file, key_file, cert.fingerprint(hashes.SHA256()).hex()

    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Vice Local Companion")])
    sans = [x509.DNSName("localhost")]
    try:
        sans.append(x509.IPAddress(ipaddress.ip_address(bind_host)))
    except ValueError:
        if bind_host not in {"0.0.0.0", "::"}:
            sans.append(x509.DNSName(bind_host))
    sans.append(x509.IPAddress(ipaddress.ip_address("127.0.0.1")))
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc) - timedelta(minutes=1))
        .not_valid_after(datetime.now(timezone.utc) + timedelta(days=825))
        .add_extension(x509.SubjectAlternativeName(sans), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    key_file.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()
    ))
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    os_chmod_private(key_file)
    secure_current_user_acl(key_file, is_directory=False)
    return cert_file, key_file, cert.fingerprint(hashes.SHA256()).hex()

def os_chmod_private(path):
    import os
    if os.name != "nt":
        path.chmod(0o600)


def rotate_certificate(cert_path, key_path, bind_host):
    """Safely replace the local TLS pair, rolling back on ordinary failures.

    New material is generated and validated beside the active pair first. The
    previous pair is moved to unique same-directory rollback names before the
    new pair is published. If any publication/validation step fails, the old
    pair is restored; if rollback itself fails, its backup files are retained
    and their paths are included in the raised error.
    """
    cert_file, key_file = Path(cert_path), Path(key_path)
    cert_file.parent.mkdir(parents=True, exist_ok=True)
    secure_current_user_acl(cert_file.parent, is_directory=True)
    if cert_file.exists() != key_file.exists():
        raise RuntimeError(
            "VICE TLS certificate/key pair is incomplete. Resolve it explicitly; "
            "rotation will not delete or overwrite a partial pair."
        )

    token = uuid.uuid4().hex
    staged_cert = cert_file.with_name(f".{cert_file.name}.{token}.staged")
    staged_key = key_file.with_name(f".{key_file.name}.{token}.staged")
    backup_cert = cert_file.with_name(f".{cert_file.name}.{token}.backup")
    backup_key = key_file.with_name(f".{key_file.name}.{token}.backup")
    had_pair = cert_file.exists() and key_file.exists()
    moved_cert = moved_key = published_cert = published_key = False
    try:
        _staged_cert, _staged_key, fingerprint = ensure_certificate(
            staged_cert, staged_key, bind_host
        )
        # Validate that the generated certificate and private key are a usable
        # matching pair before touching the active files.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(staged_cert), str(staged_key))

        if had_pair:
            os.replace(cert_file, backup_cert)
            moved_cert = True
            os.replace(key_file, backup_key)
            moved_key = True

        # Publish the private key before the certificate. The server is stopped
        # during CLI rotation; a crash between replacements fails closed because
        # ensure_certificate refuses an incomplete pair on the next startup.
        os.replace(staged_key, key_file)
        published_key = True
        os.replace(staged_cert, cert_file)
        published_cert = True
        secure_current_user_acl(key_file, is_directory=False)

        # Re-open the active pair as a final consistency check.
        context.load_cert_chain(str(cert_file), str(key_file))
    except Exception as exc:
        rollback_errors = []
        for target, backup, moved, published in (
            (cert_file, backup_cert, moved_cert, published_cert),
            (key_file, backup_key, moved_key, published_key),
        ):
            try:
                if published and (target.exists() or target.is_symlink()):
                    target.unlink()
                if moved and backup.exists():
                    os.replace(backup, target)
            except OSError as rollback_exc:
                rollback_errors.append(f"{target}: {rollback_exc}")
        if rollback_errors:
            raise RuntimeError(
                "TLS certificate rotation failed and automatic rollback was incomplete. "
                f"Preserve and inspect rollback files: {', '.join(str(p) for p in (backup_cert, backup_key) if p.exists())}. "
                + "; ".join(rollback_errors)
            ) from exc
        raise RuntimeError("TLS certificate rotation failed; the previous certificate pair was restored.") from exc
    finally:
        for staged in (staged_cert, staged_key):
            try:
                staged.unlink(missing_ok=True)
            except OSError:
                pass

    for backup in (backup_cert, backup_key):
        try:
            backup.unlink(missing_ok=True)
        except OSError:
            # A stale backup is safer than failing after the new pair is active.
            pass
    return cert_file, key_file, fingerprint
