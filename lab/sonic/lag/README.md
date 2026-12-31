# Did SONiC create the Ethernet bundles?

**No.** This lab stored six PortChannel configurations and brought up all 12 simulated Ethernet links. The operating system failed to create a single team device. A team device is the Linux interface that groups the physical ports. Each bundle reported an unsupported operation during creation. This result applies to the tested guest and host.

## What we checked

We ran two experiments on SONiC VS `master.1318746-cbd805516`. Each used one CPU, no external network and one disposable container at a time.

1. The [six database tests](../../../fixtures/captures/sonic/campaigns/sonic-lag-modes-6/manifest.json) used Ethernet0 and Ethernet4. All saved fields matched, including an explicit false timer. The [fast example](../../../fixtures/captures/sonic/campaigns/sonic-lag-modes-6/sonic-lag-mode-fast.json) matches the output from [this IOS XE configuration](../../../examples/iosxe-lacp.cfg) after conversion to OpenConfig and renaming the two ports for SONiC.
2. The [live trial](../../../fixtures/captures/sonic/lag/trial.json) used [six separate bundles](ports.json) on a fresh switch. We enabled the member and aggregate ports and waited for the switch services. Two samples showed all six configurations and 12 memberships. Neither sample showed any team interface, live runner or bundle entry in the application database. The last sample confirmed removal of the six configurations and 12 memberships.

| Logical interface | Ethernet members | Requested type | Fast timer | Minimum links |
| --- | --- | --- | --- | --- |
| PortChannel10 | 0, 4 | LACP | Omitted | Omitted |
| PortChannel20 | 8, 12 | LACP | On | 2 |
| PortChannel30 | 16, 20 | LACP | Off | 1 |
| PortChannel40 | 24, 28 | STATIC | Omitted | Omitted |
| PortChannel50 | 32, 36 | Omitted | On | Omitted |
| PortChannel60 | 40, 44 | Omitted | Off | Omitted |

The [diagnostic counts](../../../fixtures/captures/sonic/lag/diagnostics.json) came from the same guest while the bundles were configured. All six processes logged a team device creation failure and an unsupported operation. We saw no `team` entry in `/sys/module`. The exact cause still needs confirmation on a host with working team support. During 15 and 35 second observation windows the internal peers saw no LACP messages. They sent no responses. Negotiation, link loss and forwarding remain untested here.

## Why static mode needs a separate check

The [switch schema](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-portchannel.yang#L80-L150) accepts `STATIC` and `LACP` in `lag_type`. The [switch software revision selected by that build](https://github.com/sonic-net/sonic-buildimage/tree/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-swss) reads [the minimum and fast timer](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/cfgmgr/teammgr.cpp#L290-L336) and [constructs an active LACP runner](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/cfgmgr/teammgr.cpp#L805-L825). The runner choice comes from reading the implementation. The guest failed before it could demonstrate that choice on the wire.

Rosetta keeps the original type and timer in its native SONiC model, including an omitted type. `check-device` flags the need to check the runner and peer and gives an additional warning for static mode. OpenConfig translation to SONiC refuses static or passive bundles. A timer without a type stays in the native model. The [cross-platform guide](../../../docs/openconfig.md#move-an-ethernet-bundle-from-ios-xe-to-ios-xr) explains the remaining mappings.

## Reproduce

Run the [offline tests](../../../tests/opennv/test_sonic_lag_live.py) from the repository root without Docker.

```sh
python -m pytest -q tests/opennv/test_sonic_lag_live.py tests/opennv/test_sonic_lag_fields.py tests/opennv/test_openconfig_lag.py
```

For a new lab trial use a disposable Docker host with the [pinned image](../campaign-lag-modes-6.json) already loaded, TUN and no other network OS guest. The [runner](run.py) uses NET_ADMIN inside the guest, 3 GiB of RAM and no host volumes. The first command needs an unused campaign directory in the local image cache. Wait for cleanup before the next command. Choose a fresh private directory for each switch trial.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-lag-modes-6.json
python -m lab.sonic.lag.run ../private-lag-trial
```

The runner saves the table, service and frame observations. To repeat the optional diagnostic count, run the following in another terminal during the same live trial while the groups are present. Confirm the named container belongs to this trial first. The [counter](diagnostics.py) returns fixed error counts and a module presence flag. Keep full logs private.

```sh
docker exec -i opennv-rosetta-lab python3 -I - < lab/sonic/lag/diagnostics.py
```

On a working switch, verify the configured runner, actual membership, partner state and traffic after losing and restoring each link. [Share sanitized settings and observations](../../../CONTRIBUTING.md#share-a-production-example) with your release and switch model.
