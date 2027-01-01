# Cisco Ethernet ring protection

Rosetta can read and write Resilient Ethernet Protocol (REP) settings for classic Cisco IOS and standalone IOS XE. A direct link check catches disagreements between two ports before you try the configuration on a switch.

The examples come from Cisco documentation. We have **no physical ring result**. In particular, a port marked `preferred` might never become the alternate. The role in the configuration is the role requested by the operator.

## Check a link

The [IOS port](../examples/ios-rep.cfg) is the primary edge of segment 47. The adjacent [IOS XE port](../examples/iosxe-rep.cfg) is an internal port. Both declare administrative VLAN 210 and a link status timeout of 5,000 milliseconds. The primary selects the secondary edge by its offset of −1 and asks it to block VLANs 20 and 21 after preemption.

From a [development checkout](project-guide.md#try-it-offline), run the following commands.

```sh
.venv/bin/rosetta check-ethernet-pair ios examples/ios-rep.cfg iosxe examples/iosxe-rep.cfg
.venv/bin/python -m tools.replay_snippets --feature 'Cisco REP'
```

The example ports agree on all seven compared settings. In a copy of the IOS XE file, change only `rep lsl-age-timer 5000` to `rep lsl-age-timer 6000`. The comparison reports `rep-lsl-age-mismatch` even though both trunks still allow the same VLANs. Cisco warns that different timeouts can cause a link to flap.

A missing administrative VLAN or a timer specified at only one end leaves the comparison incomplete. An edge marked `no-neighbor` can face a non-REP network. Connecting it directly to a REP member gets flagged. A pair check cannot see remote ports, select an alternate or measure recovery.

## What the examples cover

| Setting | Scope |
|---|---|
| Membership | Internal, primary and secondary roles, no-neighbor boundaries and preferred ports. The model retains the source OS. |
| Topology changes | Notifications to STP, another interface or a list of segments. |
| VLAN blocking | A port ID, signed offset or preferred alternate. IOS XE examples include repeated disjoint VLAN selections for one alternate. |
| Timing | Preemption in seconds, link timeout in milliseconds and IOS XE retry count. Classic 3750 timeouts have different limits. |
| Trunks | Physical ports and a classic IOS port-channel example. A fragment can omit trunk mode, which triggers a review. |

Rosetta represents REP in its own YANG model. An OpenConfig export stops if it would lose these settings. Generated commands put trunk and VLAN settings before segment membership. The model leaves one-time preemption commands out of saved configuration. The [IOS examples](../fixtures/hardware/ios.json) and [IOS XE examples](../fixtures/hardware/iosxe.json) include the intended platform, source, assumptions and required observations for each case. Look for the IDs containing `-rep-`.

## Verify on hardware

Use a separate ring with a console path independent of the test ports. Confirm hardware, release and interface support before connecting the final link. Adding REP can initially block traffic.

1. Compare `show rep topology` and `show interfaces GigabitEthernet1/0/1 rep detail` with the expected segment, both edges, the administrative VLAN and each link timer. Verify the elected alternate and the actual port IDs.
2. Send traffic over each test VLAN. Check which port blocks each VLAN. Interrupt a single transit link and record lost traffic, the new forwarding path and topology notifications.
3. Restore the link and time the return to the intended VLAN split. Verify the original forwarding state again. Keep identifying details and usable credentials out of [contributions](../CONTRIBUTING.md).

Cisco documents [Catalyst 3750 IOS 15.0(2)SE behavior](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html), [IOS XE 17.x REP](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html) and [Catalyst 9400 retry settings](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/17-13/command_reference/b_1713_9400_cr/layer_2_3_commands.pdf#page=55). Verify each command on the target release, especially the classic example that omits the `id` keyword.
