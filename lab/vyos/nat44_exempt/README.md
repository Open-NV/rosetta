# VyOS NAT44 source exemption live lab

Run `./lab/vyos/run.sh nat44-exempt` from the repository root when no other network OS is running. This isolated fixed mode reuses the NAT44 guest topology and performs the same three completed TCP exchanges and exact configuration readback as `nat44`.

The candidate applies source rule 10 with the bare `exclude` keyword to 192.0.2.3, followed by rule 110 masquerading 192.0.2.0/24 out eth1. The `.2` exchange must reach the outside server with source 198.51.100.1. The client ending in `.3` must remain untranslated. The inbound TCP port forward remains unchanged.

The guest verifies its fixed probe digest, checks its isolated four NIC topology and absence of a default route, configures the candidate without saving it, checks every candidate statement in committed readback, and verifies all three TCP request/reply exchanges. Results are stored privately under `.lab-cache/vyos-nat44-exempt/`.

## Observed result

On the signed VyOS rolling 2026.12.24-0014 ISO, all [14 statements](../../../fixtures/captures/vyos/nat44-exempt/running-readback.set) matched after commit. [All three TCP checks](../../../fixtures/captures/vyos/nat44-exempt/trial-1.json) completed. The outside server saw the WAN address for 192.0.2.2 and the original source for 192.0.2.3. The inside server received the port forward on TCP 2443. This compares an exclusion and a broader rule on the same Ethernet interface. The [earlier control](../nat44/README.md) left the second client outside the match entirely.

Run the [offline checks](../../../docs/nat44.md#check-vyos-nat-rules) for quick changes. Their illustrative source ports do not affect these three rules. The live clients used ephemeral source ports. Both endpoints ran in namespaces on the same kernel. No physical hardware or restart was tested.
