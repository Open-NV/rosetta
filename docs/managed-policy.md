# Local policy on IOS XE Catalyst SD-WAN

`managed-policy` is a narrow local cEdge `policy` projection for policer
definitions and ordered IPv4 access-list match/action sequences. It preserves
sequence numbers and omitted `default-action` values. Cisco evaluates sequences
from the lowest sequence number. When `default-action` is absent, Cisco
documents implicit drop. The renderer does not add that behavior as explicit
configuration.

Supported policers contain rate, burst, and exceed action. The uint64 rate is
encoded as a decimal string in YANG JSON. The qualified
reference requires all three for commit. It documents rate in bits per second
with an interface-dependent upper range of 1 Gbps or 10 Gbps and burst in bytes
from 15,000 to 10,000,000. The model accepts the documented 10 Gbps ceiling,
but the target interface must support the selected rate. `exceed` supports
`drop` and `remark`.

The access-list subset supports IPv4 source and destination prefix matches,
`accept` or `drop`, optional `log` and `count`, an optional policer reference on
`accept`, and an explicit optional default action. The module validates
references to policer definitions in this same projection. It does not model
interface attachment, class or mirror actions, other match types, IPv6, or
controller-managed `data-policy` and `app-route-policy` objects.

Cisco qualifies the base policer and localized access-list commands for CLI
templates beginning with IOS XE Catalyst SD-WAN 17.2.1v. This is command
qualification, not proof of platform forwarding or a deployment-safe policy.
See the [qualified policy command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)
and [synthetic unit cases](../tests/opennv/test_managed_policy.py). Review rate
and burst against the interface, preview the effective local list, confirm
attachment through a separate supported interface model, and test match and
nonmatch traffic before deployment.
