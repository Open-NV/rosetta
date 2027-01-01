# FlowSpec and BGP-LS on SONiC

Rosetta can read and write these standalone FRR routing files. They use
the [split routing mode](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-device_metadata.yang#L75-L82).
The [pinned configuration handler](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L2143)
maps other address families. SONiC CONFIG_DB integration and persistence across a restart remain open.

## Try the examples offline

From the repository root, use the [README installation](../../../../README.md#try-it-with-python-311-or-newer).
Replace `flowspec` with `link-state` or `fabric` to try the other files.

```sh
.venv/bin/rosetta parse-sonic-frr-bgp lab/sonic/split/bgp/flowspec.cfg > flowspec.json
.venv/bin/rosetta translate-sonic-frr-bgp flowspec.json
```

The [OpenNV YANG model](../../../../opennv_rosetta/yang/opennv-sonic-frr-bgp.yang)
covers a single BGP process, numbered peers, passive mode, IPv4 unicast defaults
and activation by address family. Each family needs at least one defined peer.
[FlowSpec](flowspec.cfg) selects Ethernet interfaces or `any` for local installation.
[BGP-LS](link-state.cfg) accepts both FRR spellings and writes `link-state link-state`.
The [fabric example](fabric.cfg) also exports topology with instance ID `100`.
JSON encodes this 64-bit identifier as a decimal string.
The [RPKI file](rpki.cfg) and [invalid family](bad-family.cfg) are rejection tests.

## What happened in the lab

Each trial ran the packaged FRR 10.7.1-sonic-0 daemons directly inside a separate
isolated SONiC VS guest, build `master.1318746-cbd805516`. The records include
the image ID, source revision, exact input hashes and runner revision.

| Trial | Observation |
|---|---|
| [1](../../../../fixtures/captures/sonic/split/bgp/trial-1/) | The selected FlowSpec settings appeared. The first peer returned `BgpError` before negotiating a session. |
| [2](../../../../fixtures/captures/sonic/split/bgp/trial-2/) | After adding a startup wait and retries, three peers connected. TCP destination port 443 rules for `203.0.113.0/24` and `2001:db8:44::/64` appeared. Withdrawing IPv4 left IPv6 in place until its own withdrawal. |
| [3](../../../../fixtures/captures/sonic/split/bgp/trial-3/) | The FlowSpec check passed again. A third peer received one node and three links for protocol 7, domain 100. Turning off fabric export withdrew all four entries. The peer compared the full entry bytes. |

Both load commands returned zero with diagnostic text. The capture records its presence only.
The local display check extracted no topology types, so the BGP-LS finding relies on
the peer's updates. The FlowSpec rules had no discard, redirect or rate action.
Filtering, hardware installation and traffic forwarding remain unverified.

This build reported `--disable-rpki`, lacked the RPKI module and rejected both
the polling interval and TCP cache commands. Repeat with an enabled build before
testing route validation.

## Reproduce the checks

The offline tests check the saved settings, session state, updates, withdrawals
and rejected commands. With the project test dependencies installed, run

```sh
python -m pytest -q tests/opennv/test_sonic_frr_bgp.py tests/opennv/test_sonic_bgp_trials.py
```

For an optional live rerun, first stop any other network OS lab and make sure
the [pinned image](../../campaign-wan-6.json) is already local. Choose a new
output directory outside the repository. The runner saves the report before
checking it and removes the disposable guest.

```sh
python -m lab.sonic.split.bgp.run ../sonic-bgp-trial
```

See the [FRR 10.7 BGP guide](https://docs.frrouting.org/en/stable-10.7/bgp.html#flowspec),
[IPv4 FlowSpec](https://www.rfc-editor.org/rfc/rfc8955.html),
[IPv6 FlowSpec](https://www.rfc-editor.org/rfc/rfc8956.html) and
[BGP-LS](https://www.rfc-editor.org/rfc/rfc9552.html).
