# EOS named object tracking

`opennv_rosetta.eos_tracking` models the persistent EOS declaration that tracks
an interface's line-protocol state. The module consumes top-level commands,
validates the `eos-track` system list, and renders deterministic native lines.
The [YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) keys the list under
`system/config` by the tracking object name.

The [third cEOS link trial](../fixtures/captures/eos/link/trial-3.json) accepted this declaration.

```text
track E3 interface ethernet 3 line-protocol
```

The adapter accepts Ethernet, Loopback, Management, Port-Channel, VLAN, and
VXLAN interface references with numeric identifiers. It supports the
`line-protocol` property. Rosetta stores the compact Ethernet3 readback in the following form.

```json
{
  "eos-track": [
    {
      "name": "E3",
      "interface": "Ethernet3",
      "mode": "line-protocol"
    }
  ]
}
```

Arista EOS 4.37.1F documents `track object_name interface INTERFACE_NAME
PROPERTY`, with `line-protocol` as the documented tracked property. The guide
also states that a separate client process must use an object for tracking to
affect switch behavior. See the [Arista Data Transfer guide](https://www.arista.com/en/um-eos/eos-data-transfer).

The [first trial](../fixtures/captures/eos/link/trial-1.json) rejected the LINK-LAB object name. The [second](../fixtures/captures/eos/link/trial-2.json) accepted the E3 command but missed the spaced interface spelling in the running configuration. The third run checked the compact `Ethernet3` spelling successfully. These trials did not exercise failover or establish a general rule for permitted names.

Numeric IOS tracking remains with the first-hop redundancy parser. Deletion and unsupported properties fail validation. Closed-world reference checks flag missing EOS tracked interfaces and VRRP tracking objects.

## Tracking a VRRP gateway on cEOSarm-lab 4.35.8M

[Gateway trial 1](../fixtures/captures/eos/gateway/trial-1.json) matched a five-second advertisement interval, disabled preemption, a secondary IPv4 address and the canonical priority. The short `priority` command read back as `priority-level`. The `LAB-PEER-DOWN` shutdown binding failed. In [trial 2](../fixtures/captures/eos/gateway/trial-2.json), that declaration failed too, while a declared `E3` worked with both `shutdown` and `decrement 20`.

[Trial 3](../fixtures/captures/eos/gateway/trial-3.json) tried references before declarations with otherwise identical settings.

| Names | VRRP shutdown binding | Ethernet3 declaration |
|---|---|---|
| `L33`, `LINK0LAB`, `LAB1PEER2DOWN`, `E3` | Matched | Matched |
| `L-3`, `L.3`, `L_3`, `LINK-LAB` | Rejected | Rejected |

These comparisons implicate punctuation on this image. They do not establish a universal length or character limit. The offline model retains the original identifier for review. `check_device` blocks a clean result for punctuated names and reports dangling references separately. Neither referencing an undeclared name nor reading back a shutdown binding proves failover. Test physical carrier loss, role changes and recovery with a second router. See [Arista VRRP tracked objects](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) and [object tracking](https://www.arista.com/en/um-eos/eos-data-transfer).

Reproduce with `bash lab/eos/run.sh campaign-gateway`, `campaign-gateway-2` or `campaign-gateway-3` on separate clean boots. Each includes known negative cases. Expect a nonzero exit and compare individual statuses with the archived trial.
