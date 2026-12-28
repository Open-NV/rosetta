# VyOS DNS forwarding probe

Run `./lab/vyos/run.sh dns-probe` after the disposable guest slot is available. The runner validates the five-command candidate before guest startup, runs a single signed VyOS rolling ISO with one emulated CPU and Docker network isolation, then exports only fixed status fields and sanitized configuration readback.

The probe configures a local bridge listener on `192.0.2.1`, restricts client sources to `192.0.2.0/24`, and forwards to a deterministic UDP stub at `192.0.2.53`. One Linux network namespace, connected by a guest-only veth pair, holds the allowed client and stub addresses. The client asks for `net.lab.example.com`. The stub returns the synthetic `203.0.113.9` A record. A second query uses a source outside the configured allow-from prefix, with an explicit guest-only return route so a missing route cannot explain the outcome. The probe requires the upstream request counter not to increase, then sends a second allowed query as a positive control. The stub counts only the two allowlisted test names and the denied test name, ignoring other DNS activity. It echoes the resolver’s upstream ID. The client checks the listener address and its own transaction ID. The negative control requires a timeout or an explicit REFUSED reply without answers.

VyOS documents that both listener and allow-from settings are required, the listener must be assigned to a local interface, and allow-from restricts clients by source prefix. The command forms and behavior scope follow the [VyOS DNS forwarding guide](https://docs.vyos.io/en/rolling/configuration/service/dns.html). The fixture uses documentation-only addresses and no host uplink.

A passing result establishes only that this guest configuration committed, the allowed synthetic A query traversed the forwarding service to the local stub and returned, and the out-of-prefix query did not reach that stub. It does not establish public DNS resolution, recursive behavior, TCP fallback, DNSSEC behavior, physical forwarding, or performance. The test does not make a claim about DNSSEC defaults or private-address upstream policy. The stub and namespace are removed before the final success marker.

Tests cover typed path validation, exact report markers, synthetic positive and negative report decoding, and the fixed one-NIC runner contract. They do not execute the guest.

## Recorded result

The [first completed guest trial](../../../fixtures/captures/vyos/dns-probe/trial-1/)
passed on the signed 2026.12.24-0014 rolling image. The first launcher
attempt stopped at phase validation before QEMU. The corrected launcher
then booted one guest. The probe observed two upstream queries from allowed
clients and zero for the out-of-prefix request. The client verified both
answers. The pass marker requires namespace, link, return-route and stub
cleanup. Docker removed the disposable guest.

`readback_order` contains one-based indexes into the five fixed commands.
The [replay tests](../../../tests/opennv/test_vyos_dns_probe.py) independently
check the order, probe and candidate digests, network isolation details,
configuration comparison and deliberate changes. No terminal transcript,
credentials or unrelated configuration are stored.
