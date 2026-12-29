# IOS XR ASR 9000 RSVP bandwidth projection

`opennv_rosetta.xr_rsvp.Projection` is registered under the independent
`xr-rsvp` extension key for RSVP interface bandwidth on Cisco ASR 9000 IOS XR
26.1.x through 26.4.x. It stays separate from `xr-te` tunnel and LFA syntax.
The main parser, renderer, schema, and device review gate include this subtree.
It supports the documented total-only form, the prestandard total/max-flow/
sub-pool form, and the documented RDM and MAM examples. Its model uses
unsuffixed values as Kbps, matching Cisco's ASR 9000 examples that explicitly
identify numeric values such as `bandwidth 5000` as 5000 Kbps.

```python
from opennv_rosetta import parse, translate

source = "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 1000 100 sub-pool 150\n"
model = parse("iosxr", source)
assert parse("iosxr", translate("iosxr", model)) == model
```

The model is deliberately closed. It does not infer physical capacity, check
network-wide reservation sums, convert explicit Kbps/Mbps/Gbps variants, or
claim a particular interface is supported by every ASR 9000 platform profile.
Cisco states the numeric ranges for the documented commands and separately
notes that physical interface bandwidth is not used by MPLS-TE. The projection
checks syntax, representation, and documented numeric range only.

The existing native fragments `iosxr-mpls-rsvp-interface-bandwidth` and
`iosxr-mpls-te-link-bandwidth` use `bandwidth 100` and `bandwidth 1000` under
RSVP interface context. They are total-only Kbps values in the ASR 9000 command
reference examples, not megabits per second. The guide's interface task also
shows `bandwidth 1000 100 sub-pool 150` for total, maximum flow, and sub-pool.
Inputs that mix this projection's unsuffixed forms with `xr_te`'s older
explicit-Mbps form inside RSVP sections are rejected because independent
renderers would otherwise create duplicate `rsvp` roots.

RSVP interface bandwidth is distinct from a tunnel's requested/signalled
bandwidth. This projection does not parse tunnel interface bandwidth or named
tunnel path options. The separate historical `iosxr-mpls-te-named-tunnel-explicit`
fixture points to the Cisco 8000 command reference and uses explicit
computation, outside the supported dynamic path subset in `xr_te`.

## Cisco sources

- [ASR 9000 IOS XR 26.1.x–26.4.x MPLS Traffic Engineering guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/mpls/configuration/guide/b-mpls-cg-asr9000-26xx/implementing-mpls-te.html): the prestandard RSVP interface task gives `bandwidth total-bandwidth max-flow sub-pool sub-pool-bw` and the `1000 100 sub-pool 150` example. Its DS-TE sections show RDM and MAM commands, including `bandwidth rdm 100 150 bc1 50` and `bandwidth mam max-reservable-bw 400 bc0 300 bc1 200`.
- [ASR 9000 IOS XR 26.1.x–26.4.x RSVP guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/mpls/configuration/guide/b-mpls-cg-asr9000-26xx/implementing-rsvp.html): describes the bandwidth task, RSVP interface hierarchy, and tunnel bandwidth prerequisites.
- [ASR 9000 RSVP infrastructure command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/mpls/command/reference/b-mpls-cr-asr9000/rsvp-infrastructure-commands.html): documents numeric ranges, command modes, defaults, and examples such as `bandwidth 5000` meaning 5000 Kbps. It also documents MAM/RDM command forms. This reference is product-specific but not release-pinned, so the 26.x guide supplies the release context.
- [Cisco 8000 MPLS Traffic Engineering command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/command/reference/b-mpls-cr-8k/b-mpls-te-commands.html): source context for the separate named-tunnel fixture, not evidence for ASR 9000 support.

## Verification

Run `.venv/bin/python -m pytest tests/opennv/test_xr_rsvp.py` for focused
synthetic parser and typed-model checks. This does not validate router acceptance,
platform licensing, reservation planning, or path availability.
