"""Create and load a local self-signed TLS certificate for the LAN companion API."""
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
from pathlib import Path
import socket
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
