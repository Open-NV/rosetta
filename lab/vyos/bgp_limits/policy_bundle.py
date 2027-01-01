"""Verify the four fixed eBGP policy cases before starting a guest."""

import sys
from pathlib import Path

from lab.vyos.bgp_limits import bundle as limits
from lab.vyos.bgp_limits import policy_probe
from lab.vyos.bgp_transit import bundle

FILES = (*limits.FILES, "lab/vyos/bgp_limits/policy_probe.py", "lab/vyos/bgp_limits/policy_peer.py")
ENTRYPOINT = b"from lab.vyos.bgp_limits.policy_probe import main\nraise SystemExit(main())\n"


def verify():
    from opennv_rosetta import parse, translate
    from opennv_rosetta.references import check_references
    from opennv_rosetta.vyos_paths import require_valid

    limits.verify()
    cases = policy_probe.phases()
    original = (bundle.ROOT / "examples/vyos-bgp-limits.set").read_text("ascii")
    if cases["default"] != [*policy_probe.probe.PORTS, *original.splitlines()]:
        raise ValueError("Unexpected baseline settings")
    for phase, commands in cases.items():
        text = "\n".join(commands) + "\n"
        require_valid(text)
        model = parse("vyos", text)
        if check_references(model) or parse("vyos", translate("vyos", model)) != model:
            raise ValueError("Invalid eBGP policy case " + phase)


def archive(*, dual_only=False):
    main = ENTRYPOINT
    if dual_only:
        main = b"from lab.vyos.bgp_limits.policy_probe import main\nraise SystemExit(main(('import46',)))\n"
    return bundle.archive(FILES, main)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--dual-only"]):
        raise SystemExit(2)
    verify()
    with Path(sys.argv[1]).open("xb") as stream:
        stream.write(archive(dual_only=len(sys.argv) == 3))
