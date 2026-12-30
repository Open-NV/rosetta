# Static RIPv2 route-map commit and readback

Run `./lab/vyos/run.sh rip-static` after other VyOS guests have stopped. The
launcher first checks that the two named rows in `fixtures/research/vyos.json`
still match the fixed candidate and official VyOS documentation URL. It then
uses the pinned, signature-verified ISO, the existing fixed-container refusal,
one CPU, three GiB memory, no Docker network, and a private mode-0700 scratch
directory.

The guest has six isolated QEMU Ethernet ports so the fixture's `eth4` and
`eth5` names stay unchanged. It commits the RFC 5737 /24 route-map case and
checks its exact 11-command readback. It then deletes that complete case,
including the singleton static redistribution selector, commits the RFC 5737
/25 case, and checks its exact 11-command readback. The run records only these
two reduced command projections and fixed status fields.

This checks configuration acceptance and committed readback for each input.
Both interfaces are disabled; the run does not test route export, route-map
selection in the RIB, next-hop reachability, or neighbor behavior. The guest
configuration is disposable and is not installed or saved across reboot.

Offline checks are in `tests/opennv/test_vyos_rip_static_lab.py`. The runner
has not been launched as part of those checks.
