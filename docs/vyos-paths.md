# Release-pinned VyOS path checker

`opennv_rosetta.vyos_paths` checks paths, simple literal choices and basic leaf arity of VyOS `set` and `delete` input. It is standalone and does not execute commands, apply a configuration, render templates, or contact a device.

The bundled compact trie is derived from interface definitions for `vyos/vyos-1x` revision `879ddc3b32f6bc39e50c897b29afe77f919a80dd`. The model records path token names, dynamic key positions, and the `value`, `multi`, or `flag` arity class. It does not bundle vendor source files or documentation text. Repeat a `set` command to add values to a multi-value leaf.

Rosetta keeps 8,944 path entries after filtering out-of-scope media. The published index also omits explicit radio alternatives from the extracted Babel link type and SNMP interface choices. The upstream snapshot remains unchanged. Dynamic keys and free-text values are still checked only for shape. Use the typed model for Ethernet interface validation.

## Use

```python
from opennv_rosetta.vyos_paths import validate, require_valid

result = validate("set interfaces ethernet eth0 address 192.0.2.1/24\n")
if not result.valid:
    print([(error.index, error.code) for error in result.errors])

require_valid("set interfaces ethernet eth0 disable\n")
```

The parser delegates quoting and tokenization to `from opennv_rosetta.native import inspect`. Results contain only a statement index, operation, and a safe error code. Command text and supplied values are never copied into diagnostics. A malformed input raises `ConfigError("Invalid VyOS command text")`.

The CLI reads a file or standard input and emits a JSON report without echoing commands.

```sh
python tools/vyos_paths.py candidate.set
cat candidate.set | python tools/vyos_paths.py
```

Exit status is 0 for all accepted paths, 1 for one or more invalid paths, and 2 for unreadable or malformed command text.

## Scope

A leaf with a single constraint containing only an alternation of literal tokens has a finite value set. The extractor records these choices on 574 distinct paths and never executes vendor expressions. Other constraints, dynamic validators, dependencies, hardware behavior and commit-time semantics remain unchecked. A value outside a known set produces `invalid_value`. The [captured firewall rejection](../lab/vyos/README-extra.md) covers an ICMPv4 type name supplied for ICMPv6. Unknown paths and argument-count errors remain separate results.

 The pin describes one [upstream revision](https://github.com/vyos/vyos-1x/tree/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions). Run `python tools/schema_index.py vyos --full` in a development install to reproduce the bundled JSON from that revision. Review the inventory and grammar diffs together when updating the source pin.
