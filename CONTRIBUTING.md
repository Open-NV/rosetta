# Contributing to OpenNV Rosetta

NTC's original contribution notes are preserved in [CONTRIBUTING.rst](CONTRIBUTING.rst) for historical context. For this fork use the Python environment in the [README](README.md). Run `make check` and `python -m build` before proposing a change.

## Share a production example

Use a local copy of a configuration that you’re authorized to review. Test it offline. For example, run `.venv/bin/rosetta audit eos local-copy.cfg` from the repository root for Arista EOS. Substitute the [Rosetta name](README.md#supported-operating-systems) for your OS. Keep the original file and report outside the repository. If the audit flags a problem, [find the affected lines and check the file type](docs/audit.md#what-to-do-if-the-file-is-unsupported).

1. Reduce the example to the few lines that demonstrate the behavior. Keep the command order and indentation. Include related definitions only when needed.
2. Replace identifiers and addresses consistently. Use example names, documentation addresses such as `192.0.2.10` and `2001:db8::10`, and invented descriptions. Remove credentials, hashes, keys, certificates, tokens, serial numbers, customer names and other private details from input, output, logs and file names.
3. Run the sanitized example locally to check that it still demonstrates the behavior. Review every file you intend to share and confirm you have permission to publish it.
4. Open a pull request with the minimal example and the expected result. Include the OS and release, device family, whether the input came from hardware or a virtual lab, what Rosetta produced and how you checked the result. Examples that work are useful too.

A short example is enough to start a review. Maintainers can help turn it into an automated regression test. Keep device images, raw console transcripts and complete production files private.

## Evidence workflow

1. Add the family and per-platform lab tiers in [features.psv](inventory/features.psv). Unknown is a valid entry. Include the exact release, applicable role and source link in the corresponding platform notes. Keep autonomous XE and cEdge tests separate.
2. Add a small synthetic native example to `fixtures/research/<platform>.json`. Use a stable kebab-case ID, feature, direct upstream HTTPS source, explicit assumption and native text. Assign the case ID one primary feature in [research-map.psv](inventory/research-map.psv). Keep command order, quoting and delimiters. Mask secret material with obvious placeholders. Never commit full device dumps, vendor images or private inventory.
3. Record independent input and expected data in `tools/typed_cases.py` when a typed mapping exists. Run `python tools/typed_cases.py`. Add negative tests that prove unknown statements and invalid values are rejected.
4. Review the observed native structure, then run `python tools/syntax_baseline.py` and `make inventory`. Review every digest, expected model and coverage change. Fingerprints only catch future changes in behavior. They cannot demonstrate correctness of the initial assumptions. Never refresh them automatically on test failure.
5. For a new build, follow the [lab procedure](lab/README.md) and store only sanitized fixtures. Keep documentation, virtual readback, peer/traffic results and hardware evidence separate. The test suite must run offline on a clean checkout.

The [fixture regression tests](tests/opennv/test_fixture_invariants.py) include every modeled example and IOS XR session candidate. Merging a model with itself must preserve both inputs. An unfamiliar final command or table must trigger rejection. IOS XR sessions also reject content after the transaction boundary.

Use `fixtures/hardware/<platform>.json` for hardware and controller examples. Each case needs a stable ID, an exact feature label from the inventory, a reference, a target scope, assumptions, a native snippet and a verification procedure. State which management plane owns the syntax. Review the generated `hardware-baseline` diff and `inventory/hardware.md`. Record evidence of a real run separately.

Keep the licensing notice and original authorship. External contributions must be redistributable under the project license. Do not bundle vendor sources or firmware. Use documented YANG structures where possible, keep extensions in an OpenNV namespace, declare keys and data types, retain absence versus explicit values and document nonportable mappings.
