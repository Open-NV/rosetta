# VyOS BFD and IS-IS readback campaign

Run from the repository root with `./lab/vyos/run.sh igp`. The runner first applies the strict typed parser and pinned VyOS path checks, then boots the existing isolated live ISO setup, configures the candidate one command at a time, commits, reads back `show configuration commands`, and saves only a sanitized allowlisted result.

The candidate uses IPv4 and IPv6 documentation prefixes on `eth0`, plus loopback documentation addresses. Both BFD peer definitions reference a named profile. There are no remote peers in the guest, so the campaign checks configuration acceptance and readback. It cannot establish BFD session state. IS-IS is level-2, wide metric, and passive on both configured interfaces so the guest does not initiate IS-IS adjacencies.

The command forms follow [VyOS BFD](https://docs.vyos.io/en/rolling/configuration/protocols/bfd.html) and [VyOS IS-IS](https://docs.vyos.io/en/rolling/configuration/protocols/isis.html). The BFD profile node and its interval leaves are also in the [VyOS rolling configuration definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/protocols_bfd.xml.in). Rolling documentation and the pinned VyOS image can differ. Command rejection fails the campaign. The sanitizer compares generated interface hardware identity against the boot snapshot and excludes it from the published result.

## First trial

On the signed 2026.12.24-0014 rolling image the [20 original statements](rejected-interface-only.set)
passed static path validation and reached commit. BFD rejected the IPv6 peer
because it specified a source interface alone. No completed readback was
obtained. This is now a negative regression. The revised candidate adds the
explicit source address on eth0, in line with the
[commit validator](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/protocols_bfd.py#L36-L47).

## Second trial

All 21 commands on the [revised candidate](candidate.set) matched after
commit on the same [verified build](provenance.json). The
[scoped readback](running-readback.set) preserves the guest's value quoting
in candidate order. Quotes account for the different bytes. The typed
candidates compare equal and have no unresolved references. The guest
powered off after readback and its container was removed. This trial
measures configuration acceptance only.
