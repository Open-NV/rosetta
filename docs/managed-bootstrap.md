# Managed IOS XE bootstrap and transaction review

An Ethernet SD-WAN branch can have a working Internet connection and still fail to join the overlay. Check that the WAN interface named by `tunnel source` matches the one under `sdwan`. Then check when each change was committed.

Rosetta checks saved files offline. The following examples are synthetic and based on Cisco documentation. We have not replayed them on a Manager-enrolled router.

## Review a saved transaction

```sh
.venv/bin/rosetta audit-sdwan-session fixtures/devices/sdwan-onboarding/ethernet-pending.cfg
```

```json
{
  "round_trip": true,
  "stages": ["commit", "pending"],
  "ended": false,
  "reviews": ["manager-ownership-and-device-commit-state-unverified"]
}
```

The [first stage](../fixtures/devices/sdwan-onboarding/ethernet-pending.cfg) contains the Ethernet address, link settings and default route followed by `commit`. The tunnel settings follow that boundary. No second commit appears in this file. Rosetta leaves those settings pending when writing the session back.

| Try another file | Expected result |
|---|---|
| [Ethernet and tunnel committed](../fixtures/devices/sdwan-onboarding/ethernet-committed.cfg) | Two recorded commits, followed by an explicit end. |
| [Tunnel before Ethernet](../fixtures/devices/sdwan-onboarding/source-before-wan.cfg) | The source interface does not appear in an earlier commit. Check whether it already existed. |
| [Identity stage](../fixtures/devices/sdwan-onboarding/identity-committed.cfg) | A commit without a final end. |
| [Pending identity](../fixtures/devices/sdwan-onboarding/identity-pending.cfg) | No commit or end. |

[Cisco's onboarding example](https://www.cisco.com/c/en/us/support/docs/routers/xe-sd-wan-routers/218137-configure-basic-parameters-to-form-contr.html) first establishes the underlay. The next commit groups the IOS XE tunnel with the corresponding SD-WAN transport. The system settings bring up the control connections. On a configured router, earlier stages may be outside the saved text. Rosetta reports missing evidence without inferring the running configuration. A recorded commit cannot prove the device accepted it.

The CLI returns status 0 for a readable session that survives a round trip, including one with review flags. It returns 2 for unsupported input. Its report omits the configuration and device identifiers. Use the Python API to examine the structured data in private.

```python
from pathlib import Path
from opennv_rosetta import parse_sdwan_session, render_sdwan_session

text = Path("fixtures/devices/sdwan-onboarding/ethernet-pending.cfg").read_text()
session = parse_sdwan_session(text)
assert [stage.committed for stage in session.stages] == [True, False]
tunnel_candidate = session.stages[1].candidate
saved_session = render_sdwan_session(session)
assert saved_session.count("\ncommit") == 1
```

Use one plain `config-transaction` opener. Preserve indentation inside each candidate. A bare `!` may separate modes. A stage written with `exit` must instead use balanced, explicit CLI add-on exits throughout. The session reader supports plain commits and an optional final `end` after a commit. It rejects transcripts with prompts, operational commands, comments, banners, rollback requests or commit options. Each candidate must parse independently. The renderer may reorder settings within a stage. It keeps the stages separate and adds no implicit commit.

## Check the bootstrap settings

```sh
.venv/bin/rosetta check-device iosxe_sdwan fixtures/devices/sdwan-onboarding/ethernet-snapshot.cfg
```

This [configuration snapshot](../fixtures/devices/sdwan-onboarding/ethernet-snapshot.cfg) is expected to return status 1 for review. It contains a transport, a tunnel and an identity, without transaction history. Keep the original session for ordering checks.

- **Identity.** Check system IP, site, domain, organization and provider organization against the intended fabric and certificates. The [minimum bootstrap procedure](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/hardware-and-software-installation.html) shows domain 1 and both organization names. The [qualified system reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html) describes a narrower use for the provider name on multitenant control components. Verify the required role and release before supplying it. Rosetta stores domain IDs as unsigned 32-bit values. Check the actual device range before using a different domain.
- **Validator.** A DNS name, IPv4 address or IPv6 address can have an explicit port from 1 through 65535. Omitting the port leaves selection to the device. The examples use documentation addresses. Check actual reachability and trust separately. Local Validator and enterprise ZTP server roles are outside this edge profile.
- **Transport.** Rosetta preserves the address donor and tunnel source independently. A mismatch, a disabled port, an unexpected VRF or a missing transport requires review. Use a physical Ethernet port or its numbered subinterface. Check the tag, route and permitted services separately.
- **Dual stack.** [Tunnel IPv6 enablement](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/ipv6-in-dual-stack.html) and the [control connection family](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) are independent. Rosetta distinguishes an explicit true or false value, a reset and omission. A partial add-on can enable IPv6 on an existing tunnel without creating a source.

The inventory groups the minimum configuration under **Zero-touch provisioning**. This covers the readable settings that support onboarding. No one-time passwords, certificate chains or encrypted bootstrap files are needed here. Never publish those files. Use the documented PnP or bootstrap process for the target platform. [Controller-mode restrictions](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html) apply to classic AutoInstall and ZTP. Cisco also excludes policy and module-specific settings from this minimum bootstrap workflow.

## Verify on an isolated enrolled edge

1. Compare the Manager preview and the pending candidate. Discard a pending test change and confirm the running settings stayed unchanged.
2. Verify the WAN route before the tunnel stage. Check the configured source, address donor, encapsulation and allowed services against the SD-WAN view.
3. Verify certificate trust, Validator resolution and port, address family, control connections and intended template attachment. Retain a sanitized comparison after each step.
4. Verify [upgrade confirmation and recovery](managed-upgrade.md) separately. A device that joins the fabric still needs a recovery test.

[Saved configuration variations](../fixtures/research/iosxe_sdwan.json) · [Bootstrap tests](../tests/opennv/test_managed_bootstrap.py) · [Session tests](../tests/opennv/test_sdwan_session.py)

## Service tunnels and controller commands

A GRE service tunnel can name its source by port. Cisco's [qualified interface commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) include a GigabitEthernet subinterface. In `iosxe-sdwan-service-gre-ethernet` in the [saved examples](../fixtures/research/iosxe_sdwan.json), Tunnel100 belongs to VPN 10. Rosetta keeps `tunnel source GigabitEthernet3` even when it knows that port's address. Changing the source to GigabitEthernet4 changes the comparison.

The managed GRE profile covers a GigabitEthernet port or subinterface and an explicit IPv4 address as alternative sources. It requires a service VPN and rejects the original [short example](fragment-context.md) without one. This is a Rosetta requirement. Check the Manager preview, the route to the far endpoint and actual GRE forwarding on an enrolled edge. The separate transport tunnel uses `tunnel mode sdwan`.

Cisco's [OMP path guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/OMP-routing-protocol-ref/omp-paths.html) assigns `controller-send-path-limit` to exchanges between controllers. The [device tests](../tests/opennv/test_omp_controller_scope.py) reject this command on a managed edge, even at a value of 16. They check the edge's own `send-path-limit` at 1 and 32. Neither example proves path exchange.
