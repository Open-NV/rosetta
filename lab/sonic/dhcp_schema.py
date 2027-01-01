"""Test the SONiC VS DHCP schema and the matching upstream pool generator independently."""

import argparse
import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic import feature_schema, vxlan_schema
from lab.sonic.rip.probe import ROOT, require

PLAN = Path(__file__).with_name("campaign-dhcp-yang-20.json")
LABEL = "opennv.rosetta.sonic.dhcp-schema"
FILES = {
    "utils.py": "012528d3badb0cef21ae668e6f4081a8a2e56be31b4e78914242bbbb616e855c",
    "dhcp_cfggen.py": "772b519c9d6015b6b75ca62f2075488925dcad7004d94ae613b82597d40c0a08",
}
MODELS = {
    "sonic-dhcp-server-ipv4.yang": "5ec4989b4876879da40e213c6f73ac3b9eaeb95a491375eea6c3912c3b085785",
    "sonic-types.yang": "f8d41cf3d90bd7f3d45c0db5404a7ca48d3d33de0531d2ddde046201380acaaf",
}
SERVER = "DHCP_SERVER_IPV4"
BINDING = SERVER + "_BINDING"
MATCH = SERVER + "_MATCH"


def cases():
    ids = json.loads(PLAN.read_bytes())["source_fixture_ids"]
    rows = json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())
    configs = {r["id"]: json.loads(r["native"]) for r in rows if r["id"] in ids}
    require(list(configs) == ids)

    def control(key, name="and-ranges"):
        candidate = deepcopy(configs["sonic-dhcp4-yang-" + name])
        configs["control-" + key] = candidate
        return candidate

    for state in ("up", "down"):
        control(state)[SERVER]["Vlan100"]["state"] = state
    for table, key, leaf in [
        (BINDING, "Vlan100|DEVICES", "matches"),
        (BINDING, "Vlan100|DEVICES", "ranges"),
        (SERVER + "_RANGE", "GUEST", "range"),
        (SERVER + "_PORT", "Vlan100|Ethernet0", "ips"),
        (SERVER, "Vlan100", "customized_options"),
    ]:
        base = "custom-port" if table == SERVER else "port-ips" if leaf == "ips" else "and-ranges"
        row = control("csv-" + leaf.replace("_", "-"), base)[table][key]
        row[leaf] = ",".join(row[leaf])
    control("equal-priority", "option60-address")[BINDING]["Vlan100|SECOND"] = {
        "matches": ["CIRCUIT"],
        "ips": ["192.0.2.77"],
    }
    control("partial-overlap", "fallback")[BINDING]["Vlan100|DEFAULT"]["ips"] = ["192.0.2.130"]
    control("no-port-member", "port-ips").pop("VLAN_MEMBER")
    control("no-circuit-member").pop("VLAN_MEMBER")
    control("no-address").pop("VLAN_INTERFACE")
    cfg = control("off-subnet")
    cfg["VLAN_INTERFACE"] = {"Vlan100": {}, "Vlan100|203.0.113.1/24": {}}
    cfg = control("overlapping-prefixes")
    cfg["VLAN_INTERFACE"]["Vlan100|192.0.2.9/25"] = {}
    cfg[SERVER + "_RANGE"]["GUEST"]["range"] = ["192.0.2.110"]
    cfg = control("multi-prefix")
    cfg[SERVER]["Vlan100"].pop("gateway")
    cfg["VLAN_INTERFACE"]["Vlan100|198.51.100.1/24"] = {}
    cfg[SERVER + "_RANGE"]["VOICE"]["range"] = ["198.51.100.100"]
    return configs


# The vendored image contains SonicYang. The optional upstream source is supplied
# separately, pinned by digest. No process reads Redis or starts Kea.
GUEST = r"""
import hashlib, json, runpy, sys, tempfile
from pathlib import Path
if not Path('/.dockerenv').is_file(): raise SystemExit(2)
payload=json.loads(sys.argv[2])
folder = Path('/usr/local/yang-models')
cases=payload['cases']
with tempfile.TemporaryDirectory() as tmp:
    worker = Path(tmp) / 'loader.py'
    worker.write_text(sys.argv[1])
    loader=runpy.run_path(str(worker))
if 'src' not in payload:
    with loader['suppress_library_output']():
        import sonic_yang
        results={key:loader['_one_case'](row,sonic_yang.SonicYang,folder) for key,row in cases.items()}
    hashes={f:hashlib.sha256((folder/f).read_bytes()).hexdigest() for f in ('sonic-dhcp-server-ipv4.yang','sonic-types.yang')}
else:
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        common=base/'dhcp_utilities'/'common'
        common.mkdir(parents=True)
        (common/'utils.py').write_text(payload['src']['utils.py'])
        (base/'dhcp_cfggen.py').write_text(payload['src']['dhcp_cfggen.py'])
        sys.path.insert(0,tmp)
        from dhcp_cfggen import DhcpServCfgGenerator
    hashes={k:hashlib.sha256(v.encode()).hexdigest() for k,v in payload['src'].items()}
    def generate(t):
        # Use the generator's pool methods on fixture tables. Bypass its Redis
        # constructor, template/file access, option catalog and service manager.
        g=DhcpServCfgGenerator.__new__(DhcpServCfgGenerator)
        g.db_connector=type("Tables",(),{"get_config_db_table":lambda _,key:t.get(key,{})})()
        g._parse_port_map_alias()
        g.lease_update_script_path=g.lease_path=g.hook_lib_path=''
        s='DHCP_SERVER_IPV4'
        interfaces,members=g._parse_vlan(t.get('VLAN_INTERFACE',{}),t.get('VLAN_MEMBER',{}))
        ranges=g._parse_range(t.get(s+'_RANGE',{}))
        ports,_=g._parse_port(t.get(s+'_PORT',{}),interfaces,members,ranges)
        matched,classes,_,_=g._parse_match_bindings(t[s],t.get(s+'_MATCH',{}),t.get(s+'_BINDING',{}),
                                                     interfaces,members,ranges,'switch')
        result,_,_,_=g._construct_obj_for_template(t[s],ports,'switch',{},match_pools=matched,match_client_classes=classes)
        pools=sum(len(subnet['pools']) for subnet in result['subnets'])
        return {'pools':pools,'classes':len(classes),'exclusion':any('and not' in x['condition'] for x in classes)}
    results={}
    for key,row in cases.items():
        try:
            results[key]=generate(row)
        except ValueError as exc:
            categories={'equal specificity':'ambiguous-match','partially overlapping pools':'partial-overlap',
                        'matches multiple IPv4 subnets':'ambiguous-prefix','cannot span multiple IPv4 prefixes':'multiple-prefixes'}
            verdict=next((v for k,v in categories.items() if k in str(exc)),None)
            if verdict is None:raise
            results[key]=verdict
print(json.dumps({'results':results,'hashes':hashes},sort_keys=True))
"""


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def run(source=None):
    items = cases()
    if source:
        items = {
            k: v
            for k, v in items.items()
            if not k.startswith(("control-csv-", "control-up", "control-down"))
        }
    raw = json.dumps(items, sort_keys=True, separators=(",", ":"))
    data = {"cases": items}
    if source:
        src = {name: (source / name).read_bytes() for name in FILES}
        require({k: hashlib.sha256(v).hexdigest() for k, v in src.items()} == FILES)
        data["src"] = {k: v.decode() for k, v in src.items()}
    evidence = feature_schema.run_isolated(
        GUEST, json.dumps(data, separators=(",", ":")), LABEL, name="opennv-rosetta-lab-sonic"
    )
    require(
        set(evidence) == {"results", "hashes"}
        and evidence["hashes"] == (FILES if source else MODELS)
    )
    require(set(evidence["results"]) == set(items))
    for row in evidence["results"].values():
        if not source:
            require(row in vxlan_schema.STATUSES)
        elif isinstance(row, dict):
            require(
                set(row) == {"pools", "classes", "exclusion"} and type(row["exclusion"]) is bool
            )
            require(all(type(row[k]) is int and 0 <= row[k] <= 100 for k in ("pools", "classes")))
        else:
            require(
                row
                in {"ambiguous-match", "partial-overlap", "ambiguous-prefix", "multiple-prefixes"}
            )
    return {
        "image_config_id": feature_schema.IMAGE_PIN,
        "captured_utc": datetime.now(timezone.utc).isoformat(),
        "network": "none",
        "daemons_started": False,
        "config_db_applied": False,
        "worker_sha256": feature_schema.WORKER_SHA,
        "guest_sha256": digest(GUEST),
        "cases_sha256": digest(raw),
        **evidence,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        help="Directory containing the two pinned upstream DHCP generator files",
    )
    args = parser.parse_args()
    print(json.dumps(run(args.source), indent=2, sort_keys=True))
