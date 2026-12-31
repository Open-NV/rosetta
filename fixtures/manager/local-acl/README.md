# Did the router apply both filters?

The [Manager preview](../local-acl.json) changes the IPv4 destination port from 80 to 443 and adds an inbound IPv6 filter on GigabitEthernet5. All files here are synthetic. They illustrate [Cisco’s documented commands and our assumptions](../../../docs/managed-policy.md#cisco-references).

From the repository root, compare the preview with two ways of writing the proposed configuration.

```sh
rosetta audit-preview fixtures/manager/local-acl.json \
  --readbacks fixtures/manager/local-acl/sdwan.cfg \
              fixtures/manager/local-acl/readback.cfg
```

Both views report `matches-proposal`. Now keep the filter definition and remove only the line that applies it to the port.

```sh
rosetta audit-preview fixtures/manager/local-acl.json \
  --readbacks fixtures/manager/local-acl/sdwan.cfg \
              fixtures/manager/local-acl/missing-v6.cfg
```

Rosetta reports `running-ipv6-acl-binding-missing` and `device-views-disagree` and exits with status 1. Swap the last file to try each case.

| Last file | What changed | Finding for the running configuration |
|---|---|---|
| [readback.cfg](readback.cfg) | Same settings with different formatting | No differences |
| [missing-v6.cfg](missing-v6.cfg) | IPv6 filter defined but absent from the port | `running-ipv6-acl-binding-missing` |
| [moved-v4.cfg](moved-v4.cfg) | IPv4 filter applied outbound instead of inbound | `running-ipv4-acl-direction-changed` |
| [changed-port.cfg](changed-port.cfg) | IPv4 destination port differs from the proposal | `running-ipv4-acl-port-changed` |

The [first saved view](sdwan.cfg) represents `show sdwan running-config`. The second represents `show running-config`. Both must match the proposal. Checking actual traffic requires an isolated managed router. If you find another variation on real equipment, [share a few sanitized lines](../../../CONTRIBUTING.md#share-a-production-example).
