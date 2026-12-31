# Which IOS XE traffic goes to the inspection engine?

On standalone IOS XE, a [UTD threat policy](utd-policy.md) defines what the engine looks for. The service configuration selects traffic and directs it to the engine. Rosetta keeps those settings separate so reading a policy never adds inspection to a port.

**Catalyst 8000V 17.18.5 rejected these settings in our lab.** The [recorded trial](../lab/c8000v/README.md#utd-service-insertion) used the standalone image without a separate inspection package. The console rejected the policy and service commands and the per-port setting. We could not determine whether the cause was the platform, release, license or missing service. The documented profiles below remain available for offline translation and testing on other targets.

## Try the two-port example

The [input file](../examples/iosxe-utd.cfg) selects only GigabitEthernet0/0/1. The other Ethernet port has an address but no inspection command. Run these checks offline.

```sh
rosetta parse iosxe examples/iosxe-utd.cfg > inspection.json
rosetta translate iosxe inspection.json > inspection.cfg
rosetta check-device iosxe examples/iosxe-utd.cfg --readback inspection.cfg
```

The first two commands preserve the selected port, detection policy and explicit `fail close` setting. The last command compares generated text with the example. It should exit 1 because the inspection service requires review even if both configurations match.

**Review the failure action before deployment.** Cisco describes `fail close` as dropping affected traffic during an engine failure. The documented default lets traffic bypass the engine. Rosetta keeps an omitted command absent and warns about possible bypass. An omitted command in a partial file cannot establish the effective setting. See Cisco’s [IOS XE 17.x Snort IPS guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_utd_integ_ids_ips.html).

## Supported settings

| Setting | What Rosetta preserves |
|---|---|
| Interface scope | `utd enable` stays on the selected Ethernet port, tagged subinterface or routed VLAN. |
| Global scope | `all-interfaces` in the `utd` block selects all supported routed interfaces. Rosetta rejects a mix of global and individual selections to prevent an accidental change in scope. |
| Standard engine | The data interface can be explicit or omitted. Rosetta preserves VirtualPortGroup numbers 0 through 31, including zero. |
| Advanced engine | The ISR example uses threat detection, an optional rate from 1,000 through 4,000,000 packets per second and a bridge-domain interface. Rosetta retains the two documented spellings `redirect interface` and `redirect-interface`. |
| Failure action | An explicit `fail close` belongs to the selected engine. Rosetta rejects a misplaced or repeated command. |

The [IOS XE UTD model](https://raw.githubusercontent.com/YangModels/yang/main/vendor/cisco/xe/17151/Cisco-IOS-XE-utd.yang) describes the engine, redirect target and per-interface enablement. The [interface model](https://raw.githubusercontent.com/YangModels/yang/main/vendor/cisco/xe/17151/Cisco-IOS-XE-interfaces.yang) defines the VirtualPortGroup range. Rosetta stores these settings in the OpenNV model under `xe-utd-service` and `interfaces/interface/config/xe-utd-enabled`. The portable OpenConfig export cannot carry them.

The [ISR Firepower IDS guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec_data_fpwr_utd_xe.html) shows both redirect spellings and inconsistent command prompts. Our [examples](../fixtures/research/iosxe.json) treat the rate and failure action as engine settings. They pair the advanced engine with a BDI and the standard engine with a VirtualPortGroup. The BDI range of 1 through 4094 is a Rosetta limit. The examples leave out the ambiguous top-level `utd enable` and retain explicit per-interface enablement. Check the software release and running configuration before relying on either spelling. The managed [SD-WAN service chain](managed-services.md) uses a different configuration.

## What still needs a router

These [offline tests](../tests/opennv/test_xe_utd_service.py) verify representation and rejection of conflicting settings. They do not show that the target has the correct service package or that the engine saw traffic.

1. In an isolated lab, confirm the image, license, engine state and redirect target. Keep the management path independent of the ports under test.
2. Compare the saved running configuration with the proposal. Check the service context and service node status. Use synthetic traffic and inspection counters to compare a selected port with an unselected port.
3. With a recovery path available, check the actual traffic outcome during engine failure and recovery. Record the exact release, scope and effective failure setting. [Share only an authorized, sanitized example](../CONTRIBUTING.md#share-a-production-example).
