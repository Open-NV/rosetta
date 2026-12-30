# Managed Catalyst SD-WAN software upgrade evidence

The C8000V workflow check validates a local plan for a device in
controller mode. The plan uses synthetic identifiers and Rosetta field names.
It does not contact Cisco Manager or send an installation request.

Run the installed CLI against the [synthetic plan](../fixtures/supplements/iosxe-sdwan-upgrade.json).

~~~sh
rosetta check-sdwan-upgrade fixtures/supplements/iosxe-sdwan-upgrade.json
~~~

A successful result means the input passed the offline workflow rules.
It makes no assertion about image availability or device eligibility in
a real Manager deployment.

## Settings saved on the router

The [qualified system commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html) include a confirmation window and a separate option for collecting diagnostics at reboot. For example, this configuration requests a 15-minute window.

```text
system
 upgrade-confirm 15
 admin-tech-on-failure
!
```

Rosetta reads and writes an explicit window of 5 through 60 minutes. The command `no upgrade-confirm` requests removal. A missing line makes no request. Rosetta rejects contradictory settings in the same candidate and flags explicit removal for review. Reboot diagnostics may contain confidential information. Keep them private.

The [six boot examples](../fixtures/research/iosxe_sdwan.json) combine both ends of the timer range, an intermediate value, explicit removal and both diagnostic choices. They are documentation-based. They cover settings that affect recovery after an upgrade. No image was installed or activated. Verify the previous image, confirmation deadline, control reconnection, diagnostic storage and recovery on an isolated enrolled edge. Capture both Manager and device views before and after the change. Keep the [transaction history](managed-bootstrap.md) alongside the configuration snapshots.

## Workflow scope

Cisco's device software workflow covers multiple Manager releases and
device families. This profile targets Manager 20.18.x and the C8000V
in controller mode. It checks two choices, downloading an image and
downloading with an upgrade. Patching, independent activation and
downgrades remain outside the local upgrade model.

The local release grammar accepts Manager 20.18.x and IOS XE SD-WAN
17.8 through 17.18, with ASCII numeric components and nonzero patch
versions. The validator uses the documented 17.8.1a workflow floor and
17.9.1a scheduling floor. It requires the exact suffix at both boundaries.
These local bounds do not establish Cisco compatibility for any release
pair or availability of every version in the range.

For 20.18.1+, the workflow requires platform family and version details for
the selected image. Cisco says an image may be uploaded locally or added from
a remote server, and images lacking those fields must be edited in the
Software Repository. The plan therefore requires matching `c8000v` family
labels and a repository choice of `local` or `remote-added`. Both fields use local labels.

The `schedule` choice is `now` or `later`. No schedule date or time is rendered
because there is no local Manager clock to validate it. A later schedule is
accepted only for `download-and-upgrade`, matching the 20.18.1 workflow's
scheduled-upgrade procedure, and is rejected below device 17.9.1a.

## Upgrade restrictions

For TLOC extension on a device running 17.9.x or
earlier, upgrading to 17.12.1–17.12.4 or 17.15.1–17.15.2 can crash and roll
back. The issue is fixed for 17.12.5+, 17.15.3+, and 17.18.1a+. The local
`tloc_extension` flag rejects those two affected target ranges for an upgrade
action when the device release is 17.9.x or earlier. Download-only plans may
stage those images because they do not install or activate the target. The
model does not assess any other upgrade compatibility,
image integrity, reachability, space, or precheck result.

For `download-and-upgrade`, the local validator requires the image version to
be strictly newer than the device version and rejects equal or lower targets.
Cisco documents the Manager Upgrade workflow as install and activate but the
cited workflow guide does not establish downgrade semantics. This strict
ordering is a local test limit. `download-only` does not apply this ordering rule.

## Cisco Manager API boundary

Cisco's published `Process Install` API page exposes a generic
`POST /device/action/install` schema, but its example uses `deviceType: vedge`
and vEdge VPN fields. The example is not proof of a managed cEdge request
shape. This supplement does not reuse that API or invent `deviceType: cedge`,
activation payloads, a precheck endpoint, task response fields, or bootstrap
request bodies. Manager workflow documentation describes pre-upgrade and
post-upgrade checks, but does not publish their request/response schema here.

For a managed IOS XE device, Cisco recommends upgrading through SD-WAN
Manager to keep devices and control components synchronized. Cisco also
documents a distinct CLI fallback with separate install and activate commands
and reload at activation. Those commands are intentionally not rendered by
this workflow plan.

```text
request platform software sdwan software install bootflash:/<image>
request platform software sdwan software activate <version>
```

## Onboarding and ZTP distinction

IOS XE Catalyst SD-WAN controller mode supports Plug and Play and bootstrap
onboarding. Classic Auto-Install and DHCP-based ZTP are autonomous-mode
onboarding. Cisco explicitly says their use in controller mode triggers a
mode change to Autonomous. This model therefore requires `device_mode` to be
`controller`, and does not represent bootstrap credentials, PnP enrollment,
ZTP, or day-zero activation.

## Synthetic plan

`fixtures/supplements/iosxe-sdwan-upgrade.json` contains the following offline plan.

```json
{
  "profile": "managed-iosxe-catalyst-sdwan-20.18-workflow",
  "device_mode": "controller",
  "platform_family": "c8000v",
  "device_id": "edge-doc-01",
  "manager_release": "20.18.1",
  "device_release": "17.9.1a",
  "image_release": "17.12.5",
  "image_platform_family": "c8000v",
  "image_repository": "local",
  "action": "download-and-upgrade",
  "schedule": "now",
  "tloc_extension": false
}
```

The Python module exposes `parse_plan`, `render_plan`, `model_to_yang`, and
`yang_to_model`. All are deterministic local validation/projection methods.
None performs an operation. `parse_plan` rejects autonomous/vEdge mode,
unsupported action labels, mismatched family labels, unknown keys, bools used
as data, below-minimum releases, and the documented TLOC-extension target
hazard.

## Sources

- [Cisco Catalyst SD-WAN Monitor and Maintain Configuration Guide: Software Upgrade Workflow](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/sw-upgrade-workflow.html) — workflow support floors, actions, platform/version image metadata, scheduling, and TLOC-extension restrictions.
- [Cisco Catalyst SD-WAN Getting Started Guide: Install and Upgrade for IOS XE 17.2.1r and Later](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html) — controller/autonomous distinction, unsupported controller-mode Auto-Install/ZTP, C8000V support and installation context.
- [Cisco Catalyst SD-WAN Network Maintenance Guide 26.x: Upgrading Devices](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/network-maintenance/network-maintenance/device-install-upgrade-17-2-later/upgrading-devices.html) — Manager recommendation and distinct CLI install/activate fallback.
- [Cisco Manager API: Process Install](https://developer.cisco.com/docs/sdwan/process-install/) — generic endpoint/schema whose example is vEdge-shaped.
- [Cisco Manager API: Find Supported Platform Family](https://developer.cisco.com/docs/sdwan/find-supported-platform-family/) — platform-family API reference. The workflow plan's `c8000v` restriction is a local test limit.
