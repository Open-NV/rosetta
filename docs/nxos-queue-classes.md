# Nexus system and queuing policies

The [NX-OS research cases](../fixtures/research/nxos.json) named `nxos-fabric-*` and `nxos-qos-lossless` are synthetic configurations. They were parsed, rendered and checked for local references offline. Device acceptance on virtual and physical Nexus switches remains untested. Use them to review a configuration snapshot, especially before changing the active system policy.

## Network QoS

```text
class-map type network-qos match-any LAB-NQ2
  match qos-group 2
policy-map type network-qos LAB-P2
  class type network-qos LAB-NQ2
    pause pfc-cos 2 receive
    mtu 2240
system qos
  service-policy type network-qos LAB-P2
```

* [Cisco’s network QoS procedure](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-network-qos/network-qos-policy-configurations.html) documents groups 0–3 for user-defined network QoS classification. The [eight-queue examples](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-mqc/changing-to-8q-mode.html) also show built-in upper groups. Match the active mode and the switch-provided classes before relying on those groups.
* The [PFC procedure](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-priority-flow-control/enable-priority-flow-control-on-a-traffic-class.html) shows one CoS followed by optional `receive`. Rosetta preserves this keyword for a class that honors received pause frames without sending them. Enablement on the physical interface is a separate prerequisite. The parser accepts one CoS from 0 through 7. Lists, ranges and a split `pause` line followed by `pfc-cos` remain outside this profile. The [10.6 guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/qos/cisco-nexus-9000-series-nx-os-quality-of-service-configuration-guide-106x.pdf#page=191) resolves a line wrap in the earlier research example.
* The optional per-class MTU is a buffer sizing input. Rosetta conservatively accepts 1500–9216 bytes. Cisco’s eight-queue example includes 1500, 2240 and 9216. The [system jumbo MTU guidance](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-priority-flow-control/priority-flow-control-guidelines-and-limitations.html) informs these bounds. Individual line cards, images and running settings can impose tighter limits. Check the interface MTU separately.
* The system attachment references one network policy. The device check flags its disruption risk even when every name resolves. Check PFC mode, headroom, watchdog settings, peer behavior, the number of no-drop classes, the active queue mode and rollback before making changes. System-provided policy and class names remain external references unless the candidate includes their definitions.

## Queuing

A saved configuration can include the following hierarchy.

```text
class-map type queuing match-any c-out-8q-q3
  match qos-group 3
policy-map type queuing LAB-RATES
  class type queuing c-out-8q-q3
    bandwidth percent 20
    shape min 100 mbps max 500 mbps
```

The [10.7 scheduling examples](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/configuration-examples-for-queuing-and-scheduling.html) show queuing class definitions. The [10.6 MQC guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/qos/cisco-nexus-9000-series-nx-os-quality-of-service-configuration-guide-106x.pdf#page=40) restricts queue classes to system definitions. Rosetta preserves names and group numbers from a snapshot, keeps policy class order and checks that references resolve to the same type. A name in a snapshot does not establish that a switch can create a custom queue class. Device checks require platform review for these records. Verify queue mapping, supported WRED thresholds, bandwidth and scheduling on the exact hardware.

## Offline regression checks

```sh
.venv/bin/python -m pytest -q tests/opennv/test_nxos_queue_classes.py tests/opennv/test_nxos_network_qos.py
```
