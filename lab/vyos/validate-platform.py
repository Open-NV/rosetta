"""Lock each platform trial to exact reviewed, non-secret inputs on a fresh ISO."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from opennv_rosetta.vyos_paths import require_valid

PLANS = {
    "containerbridge": "set container name lab-placeholder log-driver none\n",
    "containeridle": "set container name lab-placeholder log-driver none\n",
    "restauth": "set service https api rest strict\n",
    "updates": "set system update-check auto-check\nset system update-check url 'https://updates.example.invalid/version.json'\n",
    "reststrict": "set service https api rest strict\n",
    "containerlog": "set container name lab-placeholder log-driver none\n",
}


def validate(phase: str, path: Path) -> None:
    raw = path.read_bytes()
    if phase not in PLANS or raw != PLANS[phase].encode("ascii"):
        raise ValueError("Unrecognized VyOS platform trial or input")
    lines = PLANS[phase]
    if len(require_valid(lines).commands) != len(lines.splitlines()):
        raise ValueError("Unexpected platform statement count")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(2)
    validate(sys.argv[1], Path(sys.argv[2]))
    print("Sealed platform plan validated.")
