# AsterNOS Enterprise v6 QinQ CLI subset

This distribution-specific offline profile models a bounded portion of the
[AsterNOS Enterprise v6 QinQ command reference](https://docs.asternos.com/enterprise/v6/command-line-reference/ethernet-switching/qinq-configuration/).
It is separate from community SONiC CONFIG_DB and does not qualify a release,
SKU, physical interface or forwarding behavior.

The model covers interface TPID selection (`qinq protocol 0x8100` and the
documented `0x88a8` example), the basic `qinq enable` command, explicit
`vlan-stack tagged` and `vlan-stack untagged` rules with optional
`remark-dot1p` and `remark-tc`, the documented `no qinq protocol` reset, and
the `no vlan-stack tagged` / `no vlan-stack untagged` clear forms. It limits
VLAN and stack IDs to 1–4094. The local remark range is 0–7. The vendor
page gives no numeric bounds for these parameters. The profile accepts at
most 64 interface contexts and 128 stack rules as local input-safety caps.

The typed subset represents basic QinQ and VLAN-stack rules as separate
interface modes. It rejects mixing those modes, mixing reset and set for the
same TPID, or clearing a stack mode while adding rules of that mode. The
reference documents the commands and its combined TPID-plus-stack example,
but does not specify all possible combinations or their conflict behavior.
The parser accepts only the two TPID spellings above.

The reference explains that basic QinQ applies the interface PVID as an outer
tag. VLAN-stack rules match tagged or untagged ingress and add a selected
outer stack ID. They can remark outer 802.1p and local TC values. The page
instructs operators to match the incoming TPID and describes different
egress handling depending on whether the stacked VLAN is joined tagged or
untagged. These behaviors need packet tests on the exact target and are not
validated by these fixtures.

The examples use `Ethernet1` and other illustrative interface numbers. They
do not establish port eligibility, supported hardware, supported scale,
asymmetric tag handling, MTU behavior, or deployment safety. Verify the
exact Enterprise v6 build and SKU, then check `show interface vlan-stack`
and `show interface qinq protocol` and capture both directions for tagged,
untagged, matched, unmatched and reset cases.

The local model lives in `opennv_rosetta/sonic_asternos_qinq.py`, with an
independent YANG module and the manual expected cases in
`fixtures/distribution/sonic-asternos-qinq.json`. The tests check parse,
render, YANG shape and rejection behavior only.

This example remarks both values on tagged traffic.

```text
interface ethernet 1
 qinq protocol 0x88a8
 vlan-stack tagged 100 101 remark-dot1p 4 remark-tc 4
 exit
```

## Offline replay

Save the example as `switch.cfg` and run these commands with Rosetta installed.

```sh
rosetta parse-asternos-qinq switch.cfg > switch.json
rosetta translate-asternos-qinq switch.json > rendered.cfg
```
