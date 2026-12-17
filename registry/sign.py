"""Detached Ed25519 signatures over immutable registry bytes. Requires OpenSSL 3."""

import subprocess
import sys
import tempfile
from pathlib import Path

from reference.check_registry import need, parse, read, replay

DOMAIN = b"ChronoRule registry v1\0"


def openssl(*args):
    return subprocess.run(
        ["openssl", *args], check=True, capture_output=True, stdin=subprocess.DEVNULL
    ).stdout


def signed(action, key, pkg, sig, *args):
    need(
        (action, len(args))
        in {("sign", 0), ("verify", 0), ("verified-run", 4), ("verify-update", 1)},
        "usage",
    )
    signing = action == "sign"
    data = read(pkg, 131072)
    with tempfile.TemporaryDirectory() as d:
        message = Path(d) / "message"
        signature = Path(d) / "signature"
        message.write_bytes(DOMAIN + data)
        pub = () if signing else ("-pubin",)
        der = openssl(
            "pkey", *pub, "-in", str(Path(key).resolve()), "-pubout", "-outform", "DER"
        )
        need(
            len(der) == 44 and der[:-32].hex() == "302a300506032b6570032100",
            "expected Ed25519",
        )
        if signing:
            parse(data.decode("ascii"))
            out = openssl(
                "pkeyutl",
                "-sign",
                "-rawin",
                "-inkey",
                str(Path(key).resolve()),
                "-in",
                message,
            )
            need(len(out) == 64, "signature")
            with open(sig, "xb") as f:
                f.write(out)
            return b"SIGNED\n"
        raw = read(sig, 64)
        need(len(raw) == 64, "signature")
        signature.write_bytes(raw)
        public = Path(d) / "public.der"
        public.write_bytes(der)
        openssl(
            "pkeyutl",
            "-verify",
            "-rawin",
            "-pubin",
            "-inkey",
            public,
            "-keyform",
            "DER",
            "-in",
            message,
            "-sigfile",
            signature,
        )
        if action == "verify-update":
            old = read(args[0], 131072)
            prev = parse(old.decode("ascii"))
            nxt = parse(data.decode("ascii"))
            need(data.startswith(old) and len(nxt[2]) > len(prev[2]), "not_append_only")
            return b"EXTENDED\n"
        if args:
            return replay(data, args)
        parse(data.decode("ascii"))
        return b"VERIFIED\n"


if __name__ == "__main__":
    try:
        need(
            len(sys.argv) in (5, 6, 9),
            "usage: sign|verify|verify-update|verified-run KEY PACKAGE SIGNATURE [BASE | CSV ID ON CUT]",
        )
        sys.stdout.buffer.write(signed(*sys.argv[1:]))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print("ERROR", exc, file=sys.stderr)
        sys.exit(2)
