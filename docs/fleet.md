# Comparing complete configurations across a fleet

Run the offline command on the [example manifest](../fixtures/devices/fleet.json) from the repository root.

```sh
rosetta check-fleet fixtures/devices/fleet.json --require-all-profiles
```

Each of the eight rows pairs a synthetic [device configuration](../fixtures/devices/) with a [different spelling or ordering](../fixtures/devices/variants/) of the same settings. This is a regression test. Neither input represents a live device capture.

The IOS XR pair uses [a candidate](../fixtures/devices/fleet/iosxr.cfg) and [a second spelling](../fixtures/devices/fleet/iosxr-readback.cfg) without an explicit frame MTU. The [separate MTU example](../fixtures/devices/iosxr.cfg) still requires hardware review, even when both files agree.

## Private input

Prepare a separate directory outside the repository. List the desired configuration and the matching running configuration from the same profile, scope and software context. Use sanitized UTF-8 input and keep any redaction map local. Preserve relationships among references and identifiers. Removing an unmodeled stanza can hide a failure. Treat incomplete or heavily redacted source data as an open qualification gap.

```json
{
  "input_kind": "sanitized",
  "devices": [
    {
      "platform": "iosxe",
      "candidate": "desired/edge.cfg",
      "readback": "running/edge.cfg"
    },
    {
      "platform": "sonic",
      "candidate": "desired/leaf.json",
      "readback": "running/leaf.json"
    }
  ]
}
```

Run `rosetta check-fleet path/to/manifest.json`. Paths are relative to the manifest directory. The command reads only the listed regular files, one pair at a time. It rejects parent traversal, absolute paths, symlinks, a file used as its own readback, or reuse of a readback file in another row. The checks cannot determine whether a file was copied, collected from the intended device or altered before comparison. The input kind is a caller declaration. Keep independent device, release, collection and approval records.

## Results

The report indexes devices from 1 in manifest order. It includes profile names, comparisons, static issue codes, counts and missing profiles. It omits file names, addresses and configuration content. A bad device entry does not stop comparison of later entries.

Each row includes [`changed_fields`](device-check.md#find-what-changed). For example, a changed BGP peer AS can appear as `routing/bgp/neighbor/config/remote-as`. The report leaves out the neighbor address and both AS numbers.

| Comparison | Meaning |
| --- | --- |
| `identical` | Both files parsed and had identical native text. |
| `equivalent-model` | Both files parsed into equivalent normalized models. Native spelling or ordering differed. |
| `different` | At least one modeled setting differed. |
| `unavailable` | The pair could not be compared. Inspect the reported issue locally. |

Use `passed_offline_checks` for the final decision. Even identical inputs can have unresolved references or outstanding review flags. Without `--require-all-profiles` the check applies only to the listed devices. With that flag, every target profile must have a completed comparison. An empty batch always fails.

Exit code 0 indicates all selected offline checks passed. Code 1 indicates device, evidence or required coverage problems. Code 2 indicates invocation or manifest errors. To investigate one device, use the [audit](audit.md) and inspect the corresponding local files. This command makes no device connections and does not check operational state, rollback or forwarding.
