# SONiC large-community checks

There are two separate checks here. The six-case campaign stores and reads back
the neighbor address-family `send_community` field in SONiC CONFIG_DB. The
thirteen-case probe asks the packaged FRR `vtysh` parser to check command
syntax. CONFIG_DB readback does not show that FRR consumed the field, and FRR
syntax acceptance does not show that a route map changed an update or that a
peer received an attribute.

## SONiC CONFIG_DB

The [pinned SONiC BGP common YANG](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-bgp-common.yang)
defines `send_community` on the common neighbor and peer-group address-family
model. Its enum includes `standard`, `large`, and `all` (as well as `extended`,
`both`, and `none`). This campaign tests six combinations across IPv4 and IPv6
unicast neighbors, each with `large`, `all`, and `standard`. It uses synthetic
documentation-prefix peer addresses and no credentials.

All six cases returned exact CONFIG_DB readbacks on the pinned
`master.1318746-cbd805516` VS image (config ID
`sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934`). See the
[capture manifest](../../../fixtures/captures/sonic/campaigns/sonic-large-communities-6/manifest.json).
The sanitized per-case records compare the submitted `BGP_GLOBALS`,
`BGP_NEIGHBOR`, and `BGP_NEIGHBOR_AF` rows and string values. The isolated
campaign used no network and one CPU. It only proves CONFIG_DB storage and
readback. It does not establish daemon consumption, BGP negotiation, outbound
attribute encoding, or peer receipt.

After following the main [SONiC lab image setup](../README.md), run a campaign
from a fresh private cache in a disposable checkout. Export the sanitized
observations to a new directory under the required campaigns root. The
runner refuses to reuse a campaign cache or overwrite an export.

```sh
export ROSETTA_CACHE_DIR=/absolute/path/to/a/new/private/cache
bash lab/sonic/run.sh fetch
bash lab/sonic/run.sh load
bash lab/sonic/run.sh campaign lab/sonic/campaign-large-communities-6.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-large-communities-6.json \
  "fixtures/captures/sonic/campaigns/sonic-large-communities-6-replay-$(date -u +%Y%m%d%H%M%S)"
```

The recorded plan is [campaign-large-communities-6.json](../campaign-large-communities-6.json).
The capture provenance pins the image and source revision. The common YANG URL
above is the source for the tested enum and leaf.

## Packaged FRR syntax probe

The [thirteen fixed inputs](cases.json) are passed to `vtysh -C -f` inside the
pinned SONiC VS image by the isolated [probe runner](probe.py). They cover
standard and expanded large-community lists, match, add and replace actions,
selective list deletion, neighbor `send-community large`, and negative
controls. FRR documents the main grammar in its [BGP manual](https://docs.frrouting.org/en/stable-10.3/bgp.html).
The delete form is also listed in the [FRR command index](https://docs.frrouting.org/en/latest/genindex.html)
and [BGP manual source](https://github.com/FRRouting/frr/blob/master/doc/user/bgp.rst).
Verify the installed FRR version before applying those references.

The sanitized [syntax result](../../../fixtures/captures/sonic/largecomm/syntax.json)
and [provenance](../../../fixtures/captures/sonic/largecomm/provenance.json)
record a failed overall expectation match. Eight expected-positive cases had
exit 0 with no unknown-command diagnostic. The selective-delete case was
rejected by the packaged parser. Of four expected-rejection controls, the
malformed `send-community enormous` was rejected, while `set large-community
none`, a two-field community, and a 32-bit overflow value returned exit 0 with
no diagnostic. Check these commands against the daemon before assuming selective deletion
or `set large-community none` works in SONiC.

The runner starts no routing daemon, applies no CONFIG_DB, generates no
traffic, has no network, and mounts no host paths. Run it only with the pinned
image already available and the lab idle.

```sh
.venv/bin/python lab/sonic/largecomm/probe.py
```

Offline safety and manifest checks do not require Docker.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_largecomm_probe.py
```
