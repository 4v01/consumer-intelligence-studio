"""Conservative index guard. Never print matched strings from files."""

import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = {
    "delivery/Studio-Plan.xlsx": "4d6ec4bbba83f8c7211ed66a05d0c657128572bdd5232ddc56b22df2660cf2c5",
    "delivery/Studio-Sizing.xlsx": "ea06efde8e7dcfb34b93b33e626100dafb15e7e991004783a5bfd28949acfe7c",
    "delivery/Studio-Excel-Demo.xlsx": "4ba1787645082069e42579b11697864437c7274d7c2f5e09872fb14e3ccd6e7f",
    "delivery/Studio-Excel-Review.xlsx": "8afcd3d25faf54a365e1a468eb95418b9571e0f542781162dfe42de0e1622829",
}
DENY = re.compile(
    r"(^|/)(?:\.private|\.consumer-studio|inbox|backups|browser-profile[^/]*)(/|$)"
    r"|^engine/(?:case/|config/(?:local/|historical_tu|stage1_labels|aspect_.*tsv|ti_annotations)|examples/templates/TU_reference)"
    r"|^delivery/(TU_|Quick_Delivery|Studio-Composer)"
    r"|(^|/)(?:\.env(?:\..*)?|sources\.json|.*cookie.*\.(?:json|txt)|storageState.*\.json|(?:studio|quality)-.*\.json)$"
    r"|\.(?:pem|p12|key|har|db|sqlite3?|xlsx)(?:-wal|-shm)?$",
    re.I,
)
SENSITIVE = re.compile(
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    rb"|(?<![A-Za-z0-9])(?:gh[pousr]_[\w]{34,}|github_pat_\w{60,}|sk-(?:proj-)?[\w-]{35,}|AKIA[A-Z0-9]{16})(?![A-Za-z0-9])"
    rb"|(?:web_session|sessionid|xsec_token|authorization: bearer|cookie:)\s*[=:]?\s*[\"']?[A-Za-z0-9_./+-]{20,}",
    re.I,
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def check():
    issues = []
    for entry in git("ls-files", "-sz").split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        path = name.decode(errors="replace")
        # Match both the inspected synthetic fixture and the exact repository path.
        if path in FIXTURES and metadata.startswith(b"100644 "):
            digest = hashlib.sha256(
                git("cat-file", "blob", metadata.split()[1].decode())
            )
            if digest.hexdigest() == FIXTURES[path]:
                continue
        if DENY.search(path):
            issues.append(("private path", path))
            continue
        raw = git("cat-file", "blob", metadata.split()[1].decode())
        if not raw.startswith((b"PK", b"\x89PNG", b"%PDF")) and SENSITIVE.search(raw):
            issues.append(("possible credential", path))
    for reason, path in issues:
        print(reason, repr(path))
    if issues:
        raise SystemExit(
            "Review flagged files locally. Do not paste their contents in issues."
        )
    print("Public index check passed. Review binaries and personal data manually.")


if __name__ == "__main__":
    check()
