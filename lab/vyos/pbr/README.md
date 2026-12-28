# VyOS PBR readback mode

Run `./lab/vyos/run.sh pbr` from the repository root after other network guests are stopped. The mode uses the existing signed rolling live ISO, fixed-name collision refusal, bounded Docker container, one isolated QEMU Ethernet port, private scratch files, and cleanup by the runner-created container ID.

The fixed candidate assigns documentation-only IPv4 and IPv6 addresses to `eth0`. Separate route and route6 policies match source prefixes and select table 100 or `main`. It configures no next hop, static route, second interface, external link, or traffic. Table 100 is selected in policy statements but is not created. The mode checks the pinned VyOS command paths and typed PBR projection before starting the guest.

After commit, the runner captures the initial and final configuration commands. The sanitizer accepts the exact candidate statements and unchanged boot identity for `eth0`, and rejects missing, duplicate, changed, or unexpected scoped statements. Sanitized evidence is written under the private `.lab-cache/vyos-pbr` directory. A successful run proves commit and configuration readback only. It does not test forwarding or reachability.

The offline preflight and synthetic console, commit, and readback checks are in `tests/opennv/test_vyos_pbr_campaign.py`.

## Captured trial

[The signed rolling build](../../../fixtures/captures/vyos/pbr/provenance.json) committed
and returned [all 12 lines](../../../fixtures/captures/vyos/pbr/running-readback.set).
The boot configuration listed an empty `eth0` node. Its bare declaration
disappeared once the IPv4 and IPv6 addresses were configured. The initial
sanitizer rejected that change. Reprocessing the same transcript permits
this specific transition only after matching the complete candidate and
both addresses. Any recorded hardware identity must still match. The
sanitized output excludes hardware addresses.
