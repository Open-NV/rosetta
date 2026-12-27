# SONiC CONFIG_DB path checks

`opennv_rosetta.sonic_paths` checks the table and field names in a SONiC
CONFIG_DB JSON fragment against the repository's pinned SONiC YANG path
extract. It provides an offline structural check. Runtime acceptance requires separate evidence.

The checker accepts a file or stdin.

```sh
python tools/sonic_paths.py candidate.json
cat candidate.json | python tools/sonic_paths.py
```

The JSON report contains only positions and status codes. It does not echo
table names, entry keys, field names, or values. `known` means that the pinned
extract contains that table or field path. `unverified_table` and
`unverified_field` mean the extract cannot establish support or rejection.
They identify open questions. No value domains, required fields, leafrefs,
cross-field rules, or table-specific entry keys are validated.

The path snapshot contains 1,841 leaves from 144 source modules and records
five unresolved YANG imports. In particular, common ACL CONFIG_DB tables are
listed as unverified because the available extraction does not include their
schema. `TC_TO_QUEUE_MAP` is present, but its dynamic/composite entry keys are
not validated. The checker only reports whether the extracted table has a
matching field name.

After fetching the pinned inputs with `python tools/schema_index.py --full`, regenerate the compact table and field index.

```sh
python tools/sonic_paths.py --generate
```

The generator input is `.lab-cache/sources/sonic-paths.tsv`. Its source
revision and summary are recorded in `inventory/schema/sonic.json`. The
generated index is `opennv_rosetta/yang/sonic-paths.json`.
