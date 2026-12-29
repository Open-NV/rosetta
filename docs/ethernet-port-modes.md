# Reviewing Ethernet port modes

The field cases cover requested settings. A virtual switch cannot qualify
the board, PHY, optic, cable, lane group, adjacent ports or remote peer.

## Arista EOS

The [AVD 6.1 Ethernet interface speed list](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)
supplies 82 spellings. The [regression tests](../tests/opennv/test_eos_high_speed_modes.py)
check each one. The [hardware cases](../fixtures/hardware/eos.json) pair the
requests with assumptions and observation steps. This vocabulary applies to
the data model. Availability on any individual product is a separate question.

For example, `speed 100g-4` and `speed 100g-2` have the same aggregate
rate but distinct lane counts. The `eos-speed-mode` leaf preserves the
spelling when the older speed and duplex fields alone cannot reproduce it.
An explicit advertisement or forced setting carries its own negotiation
choice. A bare lane choice leaves that choice unspecified. The
[Ethernet port guide](https://www.arista.com/en/um-eos/eos-ethernet-ports)
describes medium-specific behavior including optics with fixed rates.

Check `show interfaces Ethernet1/1 hardware` and
`show interfaces Ethernet1/1 interactions` for the actual port. Record the
part number, software release, speed group and existing sibling status
before making an isolated change. Afterward, compare the returned
configuration, peer rate and duplex, negotiated FEC, error counters and
sibling port state. Restore the starting mode and check those observations
again.

## Cisco Nexus 9000

The [NX-OS 10.7(x) interface guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)
lists the FEC choices. The
[Nexus Dashboard cabling example](https://www.cisco.com/c/en/us/td/docs/dcn/nd/4x/deployment/41x/cisco-nexus-dashboard-deployment-guide-41x/nd-deploy-physical-41x.html)
also shows an explicit off request. Keep the
[hardware scope](../fixtures/hardware/nxos.json) with each sample.

| Setting | Review on the actual link |
| --- | --- |
| `auto` | Check release support and read the operational mode on both ends. |
| `off` | Verify the cable and both endpoints permit operation with FEC disabled. |
| `fc-fec` | Confirm Clause 74 support at the selected rate. |
| `rs-ieee` | Check the 25G IEEE mode and optic requirement. |
| `rs-cons16` | Check the 25G Consortium 1.6 implementation on both ports. |
| `rs-fec` | Distinguish Clause 91 at 100G from the Consortium 1.5 interpretation at 25G or 50G. |

Inspect `show interface fec` and the individual interface counters on each
endpoint. Record the operational mode even when the configured names match.
The [pair tests](../tests/opennv/test_nexus_ethernet_fec.py) check all 36
same-profile combinations. Automatic or cross-vendor choices require
separate compatibility review. No physical error correction was measured.
