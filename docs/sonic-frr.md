# SONiC OSPFv2, PIM and IGMP management rows

The `routing/sonic-frr` extension models nine CONFIG_DB tables, including their composite keys. It accepts JSON through the ordinary `sonic` driver. Do not send FRR CLI text or mix these rows with an independently managed daemon configuration.

The [field handlers](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) and [OSPF templates](https://github.com/sonic-net/sonic-buildimage/tree/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd) are pinned to the source revision in the VS build label. The [startup logic](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/dockers/docker-fpm-frr/docker_init.sh) selects different configuration paths. Verify the actual routing mode, management framework, running daemons and generated configuration on each target. These tables are absent from Rosetta's pinned SONiC YANG extract. The path checker continues to report them as unverified.

| Native table | Key in order | Scope |
|---|---|---|
| OSPFV2_ROUTER | VRF | IPv4 router ID, passive default, costs, administrative distances, SPF and LSA timers, drain settings |
| OSPFV2_ROUTER_AREA | VRF, area | Stub type, default cost, import, export and directional filters |
| OSPFV2_ROUTER_AREA_NETWORK | VRF, area, prefix | Empty row assigning a network to an area |
| OSPFV2_ROUTER_AREA_POLICY_ADDRESS_RANGE | VRF, area, prefix | Range, advertisement and metric |
| OSPFV2_ROUTER_PASSIVE_INTERFACE | VRF, interface, address | Empty passive row |
| OSPFV2_INTERFACE | Interface, address | VRF attribute, area, cost, network type, priority, BFD and timers |
| PIM_GLOBALS | VRF, family | Join/prune and keepalive intervals, SSM prefix list, ECMP and rebalance |
| PIM_INTERFACE | VRF, family, interface | Sparse mode, DR priority, BFD |
| IGMP_INTERFACE_QUERY | Interface | Enable, version 2 or 3 and query parameters |

Use the literal `default` or a named `Vrf...` instance. Key components use the native vertical bar separator. `0.0.0.0` as an interface address means interface-wide in the OSPF handler. The initial profile uses dotted-quad areas. The PIM family spelling `ipv4` is an assumption. These examples do not cover MLD, PIMv6 or OSPFv3.

## Configuration and template checks

The [26 cases](../lab/sonic/campaign-frr-26.json) reference synthetic [source fragments](../fixtures/research/sonic.json) with per-case assumptions. CI checks same-platform round trips, independently specified key and type expectations, invalid rows and merge behavior. The native string representation of numbers and booleans matters. An omitted attribute is different from `"false"`.

For a fresh, verified VS cache, run `bash lab/sonic/run.sh campaign lab/sonic/campaign-frr-26.json` from the checkout. It fetches seven upstream templates by immutable commit and verifies each SHA-256 before starting a single isolated container. For the twenty OSPF cases the runner also renders the database through the pinned OSPF template. The local `ospf-render.json` reports differences against [independent expectations](../lab/sonic/ospf-templates.json). Unexpected command text is withheld. Template mismatches produce a nonzero exit even when every database row matched.

Two negative tests check whether the template interprets a false passive default by field presence and whether networks from two VRFs stay under the correct router. A third issue needs a live daemon comparison. The static template prints the three SPF fields in a different order from the dynamic handler's attribute list. Rosetta preserves each named value. Do not rely on timer ordering, VRF separation, protocol activation or routes without verifying the running daemon and real neighbors.

## Observed template hazards and local check

On VS `master.1318746-cbd805516`, all [26 CONFIG_DB cases](../fixtures/captures/sonic/campaigns/sonic-frr-26/manifest.json) matched exactly. The [separate static OSPF template comparison](../fixtures/captures/sonic/templates/ospf-render.json) matched 18 of 20. The upstream templates were loaded explicitly from the matching source revision. This does not establish which templates the distribution enables by default.

| Input | Observed generated configuration | Consequence |
|---|---|---|
| `passive-interface-default` set to string `false` | Emitted `passive-interface default` | The rendered intent changes. Check effective peer activation |
| One network each for VrfRed and VrfBlue | Both networks appeared under both router instances | The rendered VRF scopes diverge from the input. Neither route installation nor a forwarding leak was observed |

Run `rosetta check-sonic-ospf config_db.json` before using this template. Exit 1 blocks the two known hazards and flags an unresolved SPF ordering difference, missing process references and unrepresented interface VRFs. Exit 2 indicates malformed or unsupported OSPF input. Exit 0 means the modeled OSPF subset passed these specific checks. The JSON result excludes device values and counts unrelated tables separately. The ordinary SONiC translator remains a CONFIG_DB converter. It reproduces the original database values, including the inputs that expose these template defects.
