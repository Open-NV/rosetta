# EOS package repositories and KVM declarations

Rosetta reads and writes repository declarations and inactive virtual machine definitions.

- A nested `management package` section with a named repository and optional separate type, HTTPS URL and description.
- `management package repository NAME [description "..."] type url URL`, modeled as a remote extension-repository declaration.
- `virtual-machine NAME` with `disk-image PATH image-format qcow2` and `memory-size BYTES`, modeled as an unactivated KVM declaration.

Repository URLs are restricted to HTTPS with a host and an optional numeric
port. The model rejects usernames/passwords, query strings, fragments, encoded
paths, path traversal, control characters, and other URL schemes. It never
contacts a repository or performs package operations. EOS documents repository
configuration as a source for downloading optional software extensions, so
review the endpoint, its trust chain, and the package supply chain before
using a repository declaration on a device.

Guest disk images must use a local `flash:` or `file:` path with a `.qcow2` or
`.img` suffix. The model rejects remote URLs, traversal, and image formats
other than `qcow2`. It accepts only a positive memory byte count up to 1 TiB, represented as a decimal string for the YANG uint64.
Actual resource availability and KVM support depend on the target platform.
The projection rejects `enable` and all other guest commands outside the
limited disk-image and memory declaration. A definition therefore describes
configuration only and does not start a guest.

## Vendor references

- [Arista EOS 4.37.1F Session Management Commands](https://www.arista.com/en/um-eos/eos-session-management-commands) documents the package repository command, optional description, URL type, and remote repository purpose.
- [Arista EOS 4.37.1F Command-Line Interface: KVM](https://www.arista.com/en/um-eos/eos-command-line-interface-cli) documents virtual-machine configuration, disk image, image format, memory size, and separate `enable` command. Platform availability and resources remain release and hardware dependent.

## Repository settings the virtual switch retained

On cEOSarm 4.35.8M the repository name opened another command level. These lines come from the [saved configuration](../fixtures/captures/eos/repo-update/description.cfg).

```text
management package
   repository LAB-EXT
      type yum
      url https://repo.example.invalid/eos/extensions/
      description ROSETTA
```

The [first submode trial](../fixtures/captures/eos/hierarchy/observations.json) retained just the name, then the description, then the address. Combining the type and address on one line returned a diagnostic. In a [fresh guest](../fixtures/captures/eos/repo-update/observations.json), `type yum` worked as a separate line. A replacement address with port 8443 and a two-word label both appeared in two successive reads. Restoring them brought back the original declaration.

Rosetta preserves this layout as `syntax: nested`. It keeps an absent type unspecified. A repository without a URL triggers a review warning. A single input can contain multiple named repositories in the same section. The parser rejects repeated names, mixed global and nested syntax, and duplicate or misplaced fields. These trials did not fetch, install or activate software. The reserved domain is deliberately unusable. See the [isolated lab instructions](../lab/eos/README.md).

## Global command and combined forms rejected on cEOSarm 4.35.8M

The [first trial](../fixtures/captures/eos/declarations/observations.json)
returned diagnostics for one global command and two package subcommands.
The [follow-up](../fixtures/captures/eos/declarations/repositories.json)
included the exact `eos-extension-repository-url` example and five
alternatives under `management package`. The global form and every
subcommand returned `Invalid input`. Neither read after any attempt
contained a repository. The [fixed command paths](../lab/eos/declarations/probe.py)
separate the manual's spelling from exploratory forms. No package operation
or remote repository access was attempted.

The parser retains the documented form for offline work. Device checks
flag syntax and source trust for review. Reproduce each trial separately
with `bash lab/eos/run.sh declarations` and `bash lab/eos/run.sh repositories`.
Wait for cleanup before starting the next trial. The result is specific
to the tested build. Confirm the exact command hierarchy on the intended
release before considering an operational repository.
