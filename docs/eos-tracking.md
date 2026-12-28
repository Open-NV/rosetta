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

The [first trial](../fixtures/captures/eos/link/trial-1.json) rejected the longer LINK-LAB object name. The [second](../fixtures/captures/eos/link/trial-2.json) accepted the E3 command but missed the spaced interface spelling in the running configuration. The third run checked the compact `Ethernet3` spelling successfully. These trials did not exercise failover or establish a general rule for permitted names.

Numeric IOS tracking remains with the first-hop redundancy parser. Deletion and unsupported properties fail validation. Closed-world reference checks flag missing EOS tracked interfaces and VRRP tracking objects.
