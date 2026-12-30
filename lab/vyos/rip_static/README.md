# Static RIPv2 route-map commit and readback

Run `./lab/vyos/run.sh rip-static` after other VyOS guests have stopped. The
launcher first checks that the two named rows in `fixtures/research/vyos.json`
still match the fixed candidate and official VyOS documentation URL. It then
uses the pinned, signature-verified ISO, the existing fixed-container refusal,
one CPU, three GiB memory, no Docker network, and a private mode-0700 scratch
directory.

The guest has six isolated QEMU Ethernet ports. It commits the /24 input
on `eth4` and compares the result with the baseline. It then removes
that policy, including the singleton redistribution selector, while
preserving baseline hardware identifiers. The second commit installs
the /25 input on `eth5`. Each projection is a separate configuration.

## What the guest retained

The [first trial](../../../fixtures/captures/vyos/rip-static/trial-1/trial.json)
stopped at readback without confirming a projection. It did not identify
the specific setting. The [second trial](../../../fixtures/captures/vyos/rip-static/trial-2/trial.json)
confirmed both commits. Each input contains eleven statements. The
[eth4 readback](../../../fixtures/captures/vyos/rip-static/trial-2/case-24.set)
and [eth5 readback](../../../fixtures/captures/vyos/rip-static/trial-2/case-25.set)
each contain ten.

VyOS retained the RIP send and receive versions but omitted the standalone
`set protocols rip interface` statement for that port. The probe encodes
that specific absence separately and requires both version children.
It rejects other omissions, carryover of the first policy or a change to
unrelated baseline values. The saved projections use candidate order
and the quoting observed on the guest.

The [VyOS guide](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html)
describes the standalone command as enabling RIP on an interface. Rosetta
therefore keeps the explicit declaration distinct. Both original model
comparisons report a difference. These disabled ports cannot demonstrate
effective activation, next-hop reachability, peer behavior or route export.
Nothing is saved across reboot.

Run the [harness checks](../../../tests/opennv/test_vyos_rip_static_lab.py)
and [recorded observation checks](../../../tests/opennv/test_rip_static_observations.py)
offline with pytest.
