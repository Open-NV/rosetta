# Replaying different presentations of a configuration

Each typed vector has an independent expected model. Research and hardware samples use the frozen results of earlier offline checks, so these regressions detect changes to previous interpretations. The latter need separate documentation and device review for correctness. Unmodeled examples and IOS XR transaction boundaries have separate tests.

The [generator](../tools/fixture_variants.py) derives two different inputs for every eligible case. The native source and both variants must be distinct. The [regression suite](../tests/opennv/test_fixture_variants.py) checks those inputs against the stored expectations.

| Profile | What varies |
|---|---|
| Cisco CLI and EOS | CRLF line endings, nesting indentation, separators and final line endings. Multiline banner bodies remain opaque. |
| VyOS | CRLF, shell token quoting, comments and final line endings. Commands stay in source order. |
| SONiC | JSON spacing and object member ordering. Arrays retain their original order. Checked rows must still render the same values. |

From the checkout, list the available representations for a profile, collection and case ID. Add the variation name to write just its UTF-8 bytes, including the original test's choice of line endings.

```sh
python -m tools.fixture_variants sonic research sonic-tacacs-order
python -m tools.fixture_variants sonic research sonic-tacacs-order reordered-json
python -m tools.fixture_variants ios typed acl4-transport-0 crlf
python -m pytest -q tests/opennv/test_fixture_variants.py
```

The generator reads only repository fixtures. Its output is for offline replay. Some inputs contain disruptive commands or refer to absent resources. The [hardware cases](../inventory/hardware.md) and [gap report](../inventory/qualification.md) give the remaining checks.
