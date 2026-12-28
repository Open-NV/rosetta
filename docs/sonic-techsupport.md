# SONiC event-driven diagnostic controls

This adapter models only the declarative `AUTO_TECHSUPPORT|global` and
`AUTO_TECHSUPPORT_FEATURE|<feature>` CONFIG_DB settings from the pinned
[SONiC auto-techsupport YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-auto_techsupport.yang).
The [SONiC event-driven techsupport and coredump design](https://github.com/sonic-net/SONiC/blob/master/doc/auto-techsupport/auto_techsupport_and_coredump_mgmt.md)
describes core-dump and memory-threshold triggers, global and per-feature
enablement/rate limits, `--since` collection scope, and size-based cleanup.

SONiC uses `enabled|disabled` for state, rate intervals as
`uint16`, minimum available memory as `uint32`, percentage-like thresholds as
decimal64 with two fractional digits and range `0.0..99.99`, and `since` as a
1–255 character string. CONFIG_DB stores values as strings. The adapter keeps
decimal spelling such as `10.0` versus `10.00` intact and renders integer leaves
as decimal strings. It intentionally restricts feature names to names shown in
the upstream design's feature example and restricts `since` to a safe subset
of ISO dates and relative day/hour forms. This is narrower than the upstream
YANG (which allows any 1–255 character feature name and free-form `since`),
because that value is passed into diagnostic collection behavior. Unknown keys,
feature names, enum spellings, malformed numbers, and out-of-range values are
rejected.

The typed model records only configuration intent. It does not generate or
inspect techsupport archives, logs, core files, trigger events, delete files,
or verify runtime behavior. These settings can cause collection of diagnostic
data and cleanup of files under `/var/dump` and `/var/core`. Before deployment,
review diagnostic scope and contents, global and per-feature trigger/rate
interactions, storage budgets and deletion behavior, retention, access, and
data-handling policy. `check-device` reports these review items even when a
configuration round-trips offline.

Synthetic examples live in [the research fixtures](../fixtures/research/sonic.json). They use only
source-documented fields and illustrative, non-device-specific values.
