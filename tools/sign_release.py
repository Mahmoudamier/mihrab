"""Ed25519 release signing helper for Mihrab updates (developer/CI only).

Generate a key pair once (keep the private key in a password manager / GitHub
secret, never in the repository):

    python tools/sign_release.py --keygen

Sign a built installer:

    set MIHRAB_SIGN_KEY_B64=<base64 private key>
    python tools/sign_release.py release\Mihrab-Setup-1.1.0.exe

The optional public key ships inside the app as
``app/assets/update-public-key.txt`` (or via MIHRAB_UPDATE_PUBKEY) so the
updater can verify ``<installer>.sig`` before running it.
"""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _load_private_key(raw: str) -> Ed25519PrivateKey:
    raw = raw.strip()
    if raw.startswith("-----"):
        key = serialization.load_pem_private_key(raw.encode(), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise SystemExit("The provided PEM key is not Ed25519.")
        return key
    data = base64.b64decode(raw)
    if len(data) == 32:
        return Ed25519PrivateKey.from_private_bytes(data)
    # Accept a full PKCS8 DER blob as well.
    key = serialization.load_der_private_key(data, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise SystemExit("The provided key is not Ed25519.")
    return key


def keygen() -> int:
    private = Ed25519PrivateKey.generate()
    seed = private.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    print("MIHRAB_SIGN_KEY_B64 =", base64.b64encode(seed).decode())
    print("public key (base64)  =", base64.b64encode(public).decode())
    print("\nSave the private value as the MIHRAB_SIGN_KEY_B64 secret in GitHub,")
    print("and put the public value in app/assets/update-public-key.txt.")
    return 0


def main(argv: list[str]) -> int:
    if "--keygen" in argv:
        return keygen()
    if len(argv) != 1:
        print(__doc__)
        return 2
    target = Path(argv[0])
    if not target.exists():
        raise SystemExit(f"File not found: {target}")
    raw_key = os.environ.get("MIHRAB_SIGN_KEY_B64", "")
    if not raw_key:
        raise SystemExit("MIHRAB_SIGN_KEY_B64 is not set.")
    signature = _load_private_key(raw_key).sign(target.read_bytes())
    sig_path = target.with_suffix(target.suffix + ".sig")
    sig_path.write_bytes(signature)
    print(f"Wrote {sig_path} ({len(signature)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
