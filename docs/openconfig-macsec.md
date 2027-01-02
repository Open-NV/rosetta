# Move a MACsec policy from Cisco to Arista

Rosetta translates selected MACsec Key Agreement (MKA) settings through OpenConfig. Start with a **policy definition**. The [port example](#move-a-policy-and-its-ethernet-port) also translates the attachment. Both examples omit keys.

## Try it offline

| Stage | What to check |
|---|---|
| [Nexus configuration](../examples/nxos-macsec.cfg) | Policy LAB selects XPN-256, key server priority 96 and an explicit Secure Channel Identifier (SCI). |
| [OpenConfig JSON](../examples/openconfig-macsec.json) | The cipher is a single value in a list. Priority remains a number and `include-sci` is true. |
| [Arista configuration](../examples/eos-macsec.cfg) | The EOS profile has the same three settings. No port is attached. |

Run these commands from the repository root after installing Rosetta.

```sh
work=$(mktemp -d)
rosetta parse nxos examples/nxos-macsec.cfg --openconfig > "$work/policy.json"
rosetta translate eos "$work/policy.json" --openconfig > "$work/eos.cfg"
diff -u examples/eos-macsec.cfg "$work/eos.cfg"
rosetta parse eos "$work/eos.cfg" --openconfig
```

Expect an empty diff and the same structured values as the JSON example. The [saved trial](../fixtures/captures/eos/macsec-portable/observations.json) includes the input, OpenConfig data, commands sent to cEOS and both reads for each case.

## Move a policy and its Ethernet port

**An attached profile doesn’t prove encryption.** On our virtual switch all eight test frames reached the port unchanged while the profile was attached without keys. Use this example offline. Keep a live link out of service until you have verified the peers, keys and protected traffic.

The [IOS XE input](../examples/iosxe-macsec-port.cfg) names the policy `LAB` and enables it on `GigabitEthernet1`. The [OpenConfig JSON](../examples/openconfig-macsec-port.json) records both the physical interface and its reference to that policy. Choose the target port explicitly.

```sh
work=$(mktemp -d)
rosetta parse iosxe examples/iosxe-macsec-port.cfg --openconfig > "$work/port.json"
rosetta translate eos "$work/port.json" --openconfig \
  --rename-interface GigabitEthernet1=Ethernet2 > "$work/eos.cfg"
diff -u examples/eos-macsec-port.cfg "$work/eos.cfg"
rosetta parse eos "$work/eos.cfg" --openconfig > "$work/return.json"
rosetta translate iosxe "$work/return.json" --openconfig \
  --rename-interface Ethernet2=GigabitEthernet1 > "$work/xe.cfg"
rosetta parse iosxe "$work/xe.cfg" --openconfig > "$work/check.json"
diff -u "$work/port.json" "$work/check.json"
```

Both comparisons should be empty. The [EOS output](../examples/eos-macsec-port.cfg) attaches `LAB` to `Ethernet2` with the same XPN-256 cipher and priority 32. With `iosxe_sdwan` in place of `iosxe`, the same input exercises the managed syntax offline. Delivery through Cisco SD-WAN Manager still needs a controller test.

Rosetta also checks two ports sharing a policy and two ports with different policies. It rejects port collisions and any IOS XE per-port replay window when translating to EOS, including an explicit zero. Moving that value to a shared profile could change other ports.

## What happened without keys?

We [tested one cEOSarm-lab 4.35.8M switch](../fixtures/captures/eos/macsec-attachment/provenance.json) with private Ethernet links. We read the configuration and status before and after sending four distinct Ethernet frames in each stage. The same-VLAN control received all four every time. The other VLAN received none.

| Stage | Port kept the profile on both reads | Secured interfaces | Unchanged frames received on Ethernet2 |
|---|---|---:|---:|
| Before configuration | No | 0 | 4 of 4 |
| Profile defined only | No | 0 | 4 of 4 |
| Standalone XE translation attached | Yes | 0 | **4 of 4** |
| Attachment removed | No | 0 | 4 of 4 |
| Managed XE translation attached | Yes | 0 | **4 of 4** |
| Attachment and profile removed | No | 0 | 4 of 4 |

The switch reported zero active profiles throughout. Both attached stages failed our requirement to block clear traffic. The [saved observations](../fixtures/captures/eos/macsec-attachment/observations.json) keep these failures separate from the successful configuration checks. The result applies to this keyless virtual switch only. It leaves hardware behavior and key negotiation open.

Run `python -m lab.batch --eos macsec-attachment` to repeat the isolated experiment. Expect a nonzero exit if either isolation check fails. The offline tests verify that the saved record still reports both failures.

## Which settings transfer?

Rosetta validates the request against [OpenConfig MACsec 1.3.1](https://github.com/openconfig/public/blob/966c94ea195b33f7d597e438cd667bf1e98fe15c/release/models/macsec/openconfig-macsec.yang) and checks that the chosen target can express each setting. Missing values stay absent. A device may apply its own defaults.

| OS profile | Explicit settings in this conversion |
|---|---|
| [Standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_wan_macsec_MKA_support_enhancements.html) | Policy name, one cipher, key server priority and selected Ethernet WAN port settings |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html) | Same fields plus SAK rekey interval, delay protection, ICV indicator and updated Ethernet header flag |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) | Name, one cipher, priority, failure policy, confidentiality offset and SCI on or off |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/macsec-encryption-commands.html) | Name, one cipher, priority, failure policy and confidentiality offset |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-data-plane-security) | Name, XPN-128 or XPN-256, priority, SAK rekey interval, explicit SCI inclusion and a named profile on a physical Ethernet port |

For the two XE profiles, include the policy definition and both `macsec` and `mka policy NAME` on a physical Ethernet port. An optional replay window of 0 through 65,535 fits the OpenConfig interface field. Zero and omission remain distinct. Supply the target profile for this conversion. Use `--rename-interface` when port names change. Manager delivery and controller templates require separate checks.

Rosetta stops if the conversion would drop a setting. For example, a Nexus peer cipher list has a different purpose from a local cipher selection. A policy replay window cannot move to a port automatically. The managed XE confidentiality switch supplies no byte count. NX-OS and XR can specify 0, 30 or 50 bytes. The shared rekey range for managed XE and EOS is 30 through 65,535 seconds.

**Check SCI on both ends.** On Nexus, `no include-sci` turns SCI off. [cEOS removed the setting](../lab/eos/macsec/README.md) after `no sci`. Rosetta rejects a request to guarantee explicit false on EOS. It also rejects keys, key-chain references, additional port options and unsupported traffic exceptions in this conversion. See [native MACsec coverage](macsec.md) for other configurations, including classic IOS, SONiC and VyOS.

## What the virtual switches proved

The [parallel run](../fixtures/captures/eos/macsec-portable/provenance.json) took 81.6 seconds. On a single boot, Arista cEOS returned all seven translated policies twice. Rosetta removed each profile and checked twice that it was gone before loading another. The inputs include priority zero and both ends of the shared rekey range.

At the same time, [SONiC VS](../fixtures/captures/sonic/macsec/parallel.json) stored and returned the expected port and profile tables in all four independent cases. The SONiC check exercises database storage. The Cisco source examples were tested offline. Neither test established peer negotiation or encrypted traffic.

```sh
# Fast replay of saved examples, no Docker needed
python -m pytest -q tests/opennv/test_openconfig_macsec*.py
python -m tools.replay_snippets --feature 'MACsec policy' --feature 'MACsec forwarding' --jobs 4

# New device observations using the local lab images
python -m lab.batch --eos macsec-portable --sonic-macsec --plan
python -m lab.batch --eos macsec-portable --sonic-macsec
```

See [the lab setup](../lab/README.md#parallel-lab-batches) for image prerequisites. To help verify a production variant, contribute a small sanitized policy, the device family and release, and what the device saved. Keep all key material, customer identifiers and management addresses private. For hardware checks, record [both ends of the link](macsec-pair.md), negotiated settings, encrypted frame counters and the result of a controlled peer outage.
