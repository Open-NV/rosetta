# EOS multiline banner support

EOS `banner login` and `banner motd` use an interactive text editor. The body
may span multiple lines and the standalone line `EOF` ends editing. EOS also
expands `$(hostname)` in banner text. The model therefore preserves the stored
editor body. Displayed output can still vary with the device hostname.

The generic `login-banner` and `motd-banner` leaves remain single-line values
that can be represented across supported CLI profiles. EOS-specific multiline
or punctuation-heavy bodies use `eos-login-text` and `eos-motd-text`. The EOS
leaves preserve LF-separated lines, indentation, blank lines, and command-like
text. A body line whose trimmed, case-insensitive value is `EOF` is rejected
as a conservative delimiter safeguard. The
projection's 2048-character limit is a local model bound.
Native inspection accepts LF and CRLF input and rejects other line separators
so Unicode/control splitting cannot blur command and banner boundaries.

Arista's [EOS 4.37.1F switch administration reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)
documents multiline login/MOTD bodies, the `EOF` own-line terminator, the
`$(hostname)` expansion, and `no banner login` / `no banner motd` removal.

## Offline replay evidence

`lab/eos/banners/probe.py` uses a fixed plan of synthetic notices, compares
sanitized running-config readbacks immediately and on repeat for every phase,
and records only known plan labels, `absent`, or `different`. It does not
export unfamiliar banner contents. Reports distinguish `complete` (the fixed
commands and reads finished) from `verified` (preflight, plan digest, phase
order, entered steps, and both readbacks all matched expected states). A
mismatch is written as a sanitized JSON report and then exits unsuccessfully.

Use these tests for offline replay.

```sh
pytest tests/opennv/test_management.py tests/opennv/test_eos_banner_{editor,lab}.py
```

The [original capture](../fixtures/captures/eos/banners/observations.json)
from cEOSarm 4.35.8M predates the derived verdict. Offline replay checks
the original data directly. All six stages matched on both reads.
The tests also mutate each part of the report and simulate a failed edit.
Use `bash lab/eos/run.sh banners` to repeat the lab in isolation. Unicode
storage has offline examples only. Login-time display, variable expansion
and persistence after reload remain open.
