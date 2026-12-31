# Contributing to OpenNV Rosetta

NTC's original contribution notes are preserved in [CONTRIBUTING.rst](CONTRIBUTING.rst) for historical context. For this fork use the Python environment in the [README](README.md).

## Share a production example

Test an authorized copy offline. Keep the file and report outside the repository. For an Arista EOS file named `leaf.cfg` in the parent directory, run `.venv/bin/rosetta audit eos ../leaf.cfg` from the repository root. For other systems, replace `eos` with the [Rosetta name](README.md#supported-operating-systems) for your OS. If the audit flags a problem, [find the affected lines and check the file type](docs/audit.md#what-to-do-if-the-file-is-unsupported).

1. Reduce the example to the few lines that demonstrate the behavior. Keep the command order and indentation. Include related definitions only when needed.
2. Replace identifiers and addresses consistently. Use example names, documentation addresses such as `192.0.2.10` and `2001:db8::10`, and invented descriptions. Remove credentials, hashes, keys, certificates, tokens, serial numbers, customer names and other private details from input, output, logs and file names.
3. Run the sanitized example locally to check that it still demonstrates the behavior. Review every file you intend to share and confirm you have permission to publish it.
4. Fill out this template locally. Check the text one last time before sharing it publicly.

````markdown
# Setting or feature tested

- Device family and OS release
- Rosetta version or commit, if known
- Configuration source (physical device, virtual lab or controller)
- What I checked (offline conversion, device readback or traffic)
- What I expected
- What actually happened

## Smallest sanitized example

```text
Replace this line with the commands or JSON needed to reproduce the result.
```
````

Open [Open-NV/rosetta](https://github.com/Open-NV/rosetta) in your browser. Choose **Add file** and **Create new file**, then paste your sanitized example. Give it a descriptive path such as `docs/field-reports/iosxe-wan-macsec.md`. [GitHub can create a fork for you](https://docs.github.com/en/repositories/working-with-files/managing-files/creating-new-files). When you [open a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/creating-a-pull-request-from-a-fork), choose **Open-NV/rosetta** and **main** as the base repository and branch.

Successful tests help too. For example, if you checked both ends of a MACsec link, tell us whether you compared settings or also verified encrypted traffic on physical ports. Keep keys, full configurations, audit reports and raw captures private. Maintainers can turn your example into a regression test.

## Evidence workflow

For code changes, run `make check` and `python -m build` before opening a pull request.

1. Add the family and per-platform lab tiers in [features.psv](inventory/features.psv). Unknown is a valid entry. Include the exact release, applicable role and source link in the corresponding platform notes. Keep autonomous XE and cEdge tests separate.
2. Add a small synthetic native example to `fixtures/research/<platform>.json`. Use a stable kebab-case ID, feature, direct upstream HTTPS source, explicit assumption and native text. Assign the case ID one primary feature in [research-map.psv](inventory/research-map.psv). Keep command order, quoting and delimiters. Mask secret material with obvious placeholders. Never commit full device dumps, vendor images or private inventory.
3. Record independent input and expected data in `tools/typed_cases.py` when a typed mapping exists. Run `python tools/typed_cases.py`. Add negative tests that prove unknown statements and invalid values are rejected.
4. Review the observed native structure, then run `python tools/syntax_baseline.py` and `make inventory`. Review every digest, expected model and coverage change. Fingerprints only catch future changes in behavior. They cannot demonstrate correctness of the initial assumptions. Never refresh them automatically on test failure.
5. For a new build, follow the [lab procedure](lab/README.md) and store only sanitized fixtures. Keep documentation, virtual readback, peer/traffic results and hardware evidence separate. The test suite must run offline on a clean checkout.

The [fixture regression tests](tests/opennv/test_fixture_invariants.py) include every modeled example and IOS XR session candidate. Merging a model with itself must preserve both inputs. An unfamiliar final command or table must trigger rejection. IOS XR sessions also reject content after the transaction boundary.

Use `fixtures/hardware/<platform>.json` for hardware and controller examples. Each case needs a stable ID, an exact feature label from the inventory, a reference, a target scope, assumptions, a native snippet and a verification procedure. State which management plane owns the syntax. Review the generated `hardware-baseline` diff and `inventory/hardware.md`. Record evidence of a real run separately.

Keep the licensing notice and original authorship. External contributions must be redistributable under the project license. Do not bundle vendor sources or firmware. Use documented YANG structures where possible, keep extensions in an OpenNV namespace, declare keys and data types, retain absence versus explicit values and document nonportable mappings.
