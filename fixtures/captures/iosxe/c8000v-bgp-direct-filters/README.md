# Direct BGP neighbor filters on IOS XE

The [same candidate](../../../../lab/c8000v/bgp-direct-filters.cfg) ran in two isolated Catalyst 8000V 17.18.5 boots. Both started with none of the 20 selected commands present. The guest accepted each command. The first run produced an incomplete comparison. The second returned the entire selection twice in a row.

| Trial | What the reader found |
|---|---|
| [1](trial-1/projection.psv) | Sixteen settings matched twice. The BLUE IPv6 family under the VRF definition matched once. IPv6 activation and the two IPv6 prefix-list attachments under BGP never matched. [Run details](trial-1/provenance.json) |
| [2](trial-2/projection.psv) | Scans one, three and four found all 20 settings. Scan two missed the BGP IPv6 family and its four child commands. Scans three and four matched consecutively. [Run details](trial-2/provenance.json) |

The second run silenced console messages and allowed up to five scans without changing the candidate between readings. The cause of the earlier omissions is unknown. A missing match can reflect an incomplete console reading. No settings were combined across scans.

In each projection the columns give the command ID, CLI result, baseline, first reading and second reading of the recorded pair. The [command plan](../../../../lab/c8000v/bgp-direct-filters.psv) defines the exact input, its parent and any alternate spelling. The runner stores only these outcomes. Each run lists the revision matching the runner files by content and the checksums recorded at launch.

The [selected configuration](trial-2/selected.cfg) reconstructs the matched lines in plan order with section endings added. Thirteen spellings matched the input and seven used the predefined alternatives, including uppercase IPv6 addresses. Replay compares the parsed model, checks policy references, regenerates IOS XE configuration and evaluates [ten sample routes](../../../../examples/iosxe-bgp-direct-routes.json) offline.

```sh
python -m lab.c8000v.replay_direct_filters fixtures/captures/iosxe/c8000v-bgp-direct-filters/trial-2/projection.psv
python -m pytest -q tests/opennv/test_c8000v_direct_filters.py
```

For another licensed lab run, follow the [isolated router procedure](../../../../lab/c8000v/README.md#direct-bgp-neighbor-prefix-list-readback). No external peer, BGP update, forwarding or SD-WAN Manager test ran here.
