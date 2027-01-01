"""Start only the pinned, manually supervised FRR stack in a private SONiC VS guest."""

import json
import time
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import docker, require
from opennv_rosetta.frr_rip import parse_frr_rip, render_frr_rip

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.extranet"
ALIGNED = "../../docs/examples/extranet-eos-sonic/frr.conf"
PINS = {
    ALIGNED: "80ada6686862284d96ca5b72de5a04226628616fc9a773559da00c17c645a47f",
    "frr.cfg": "df5d6140ccb70948daf609bd5b3b3cf02e573c0e3c4cb7dcf6d26280ff297f74",
    "sonic_guest.py": "3a340b27cf53d7d04f0dd5fba43b5b49aa81f87533c32333e4e84f18cabb0f0f",
    "isis/sonic_guest.py": "1dcd6d6e34ecea21684e0ff527b9f0c909ae5627ae05accc16b57eafd7ee2a98",
    "isis/frr.cfg": "fec34570de407173f024d7987131314cc5a8c940e9f1a861c9464b2b53d582c3",
    "wire.py": "391407833cdbb43f29a1f6a1bcd8fb1270caa375139d39a6d8018326e28af4e9",
    "../sonic/rip/partner/guest.py": "2df05d7807143d839d39677e2c216e1680d3fb0d93b2f8fa62df601d6ff53e93",
}
LOADER = """import sys, types
partner = sys.modules["partner"] = types.ModuleType("partner")
exec(sys.argv.pop(1), vars(partner))
exec(sys.argv.pop(1))
"""


def source(name):
    data = (BASE / name).read_bytes()
    require(sha256(data).hexdigest() == PINS[name])
    return data.decode("ascii")


def arguments(aligned=True):
    cfg = source(ALIGNED if aligned else "frr.cfg")
    model = parse_frr_rip(cfg)
    require(parse_frr_rip(render_frr_rip(model)) == model)
    return [
        "-I",
        "-c",
        LOADER,
        source("../sonic/rip/partner/guest.py"),
        source("sonic_guest.py"),
        cfg,
    ]


@contextmanager
def routing_stack(aligned=True):
    with supervised(arguments(aligned), parse_frr_rip) as pair:
        yield pair


@contextmanager
def supervised(args, parser):
    """Run one fixed FRR plan and require matching initial and final readbacks."""
    with frr_lab.created(args, LABEL) as (cid, owner):
        docker("start", cid)
        deadline = time.monotonic() + 55
        while time.monotonic() < deadline:
            state = frr_lab.owned(cid, owner, LABEL)["State"]
            if not state["Running"]:
                phase = json.loads(docker("logs", cid)).get("phase")
                if phase in ("isolation", "ethernet", "daemons", "load", "readback"):
                    raise RuntimeError("FRR guest stopped at " + phase)
                raise RuntimeError("Unexpected FRR guest exit")
            try:
                ready = docker("exec", cid, "cat", "/tmp/ready", timeout=5) + "\n"
            except RuntimeError:
                time.sleep(0.5)
                continue
            require(parser(ready) == parser(args[-1]))
            break
        else:
            raise TimeoutError("FRR did not return a configuration")
        yield cid, ready
        docker("exec", cid, "touch", "/tmp/stop")
        require(docker("wait", cid, timeout=18) == "0")
        state = frr_lab.owned(cid, owner, LABEL)["State"]
        require(not state["OOMKilled"] and state["Status"] == "exited")
        require(json.loads(docker("logs", cid)) == {"phase": "complete"})


def routes(rows):
    """Require both local controls, no covering route and a single learned host path."""
    expected = {
        "192.0.2.100/30": "Ethernet0",
        "203.0.113.0/25": "Ethernet4",
        "203.0.113.128/25": "Ethernet4",
    }
    seen = {}
    for row in rows:
        dst = row["dst"]
        require(dst not in seen)
        if dst == "198.51.100.1":
            require(
                row.get("protocol") == "rip"
                and row.get("dev") == "Ethernet0"
                and row.get("gateway") == "192.0.2.101"
            )
        else:
            require(
                dst in expected
                and row.get("dev") == expected[dst]
                and row.get("protocol") == "kernel"
                and "gateway" not in row
            )
        seen[dst] = {k: row[k] for k in ("dev", "protocol", "gateway") if k in row}
    require(set(expected) <= seen.keys())
    return seen


def query(cid):
    return routes(json.loads(docker("exec", cid, "ip", "-4", "-j", "route", "show")))
