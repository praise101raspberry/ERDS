"""A certificate for the demo, made on this computer.

Phones only share their location over HTTPS. No authority has checked this
certificate, so a phone warns about it once. A real server gets a proper one.
"""

import ipaddress
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

VALID_FOR = timedelta(days=90)


def folder() -> Path:
    data = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"

    return Path(data) / "siyeza-demo"


def is_usable(file: Path) -> bool:
    try:
        certificate = x509.load_pem_x509_certificate(file.read_bytes())
    except (OSError, ValueError):
        return False

    return certificate.not_valid_after_utc > datetime.now(timezone.utc)


def certificate_for(address: str) -> Path:
    """A file with a key and certificate for this network address.

    Kept for next time, so the phone does not have to be asked again.
    """

    file = folder() / f"{address}.pem"

    if is_usable(file):
        return file

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Siyeza demo")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        # An hour ago, for phones whose clock is a little behind
        .not_valid_before(now - timedelta(hours=1))
        .not_valid_after(now + VALID_FOR)
        .add_extension(
            x509.SubjectAlternativeName([
                x509.IPAddress(ipaddress.ip_address(address))
            ]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )

    file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    file.unlink(missing_ok=True)

    # Private from the moment it exists, because it holds the key
    with open(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        out.write(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
        out.write(certificate.public_bytes(serialization.Encoding.PEM))

    return file
