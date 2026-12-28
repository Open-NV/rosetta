# VyOS platform settings

The `vyos-platform` projection owns three small, independent configuration
areas. The [isolated guest trials](../lab/vyos/platform.md) record when the synthetic fragments require additional configuration for commit.

`update-check` accepts the `system update-check auto-check` presence leaf and
one HTTPS URL. The URL is checked for a host and rejects user information,
queries, fragments, whitespace, and shell quoting characters. The public
[VyOS updates guide](https://docs.vyos.io/en/rolling/configuration/system/updates.html)
documents periodic update checks and an update metadata URL. This projection
does not run `show system updates`, download or install an image, set boot
order, or reboot the router.

`https-api` accepts `service https api rest` and its `strict` child.
A strict command can establish its own parent. The renderer preserves whether the input also contained a separate REST enable command. The
[VyOS HTTP API guide](https://docs.vyos.io/en/rolling/configuration/service/https.html)
defines strict mode as rejecting delete requests for nonexistent configuration
paths. The guide also says a working REST API needs at least one API key. API
keys grant full access and are plaintext configuration values, so this
projection rejects the key subtree and does not claim the API is operational
without separately managed credentials. Listener addresses, certificates,
GraphQL, debug settings, and API operations are outside this model.

`container` accepts only a configured name and its `log-driver` value. The
allowed values are `k8s-file`, `journald`, and `none`, matching the pinned
[VyOS CLI definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/container.xml.in#L9-L16)
and [log driver leaf](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/container.xml.in#L586-L603).
The [container guide](https://docs.vyos.io/en/rolling/configuration/container/)
describes Podman-backed container configuration. Image pulls, images, command
or environment values, registry credentials, host access, networking, and
runtime actions are not represented.

The projection is profile-bound to VyOS and rejects unsupported sibling paths
and secret-bearing values. See [tests](../tests/opennv/test_vyos_platform.py)
for positive render round trips and fail-closed cases.
