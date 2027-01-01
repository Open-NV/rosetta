# Optional NETCONF server on SONiC

Rosetta can read and write startup settings for a service named `netconf-server`. Our virtual switch stored all six examples. We could not verify a running NETCONF service on that image.

## What the examples cover

```json
{"FEATURE":{"netconf-server":{"state":"enabled"}}}
```

The [NTT lab presentation](https://speakerdeck.com/sonic/sonicjp-20260619-ntt-netconf) describes enabling the service on a custom virtual switch. The [SONiC feature command](https://github.com/sonic-net/sonic-utilities/blob/master/config/feature.py) expects an existing service entry. Adding a database row cannot install a server. The [build proposal](https://github.com/sonic-net/sonic-buildimage/pull/19492) at [the reviewed revision](https://github.com/sonic-net/sonic-buildimage/tree/0ac899b4b6c703fc61e16aea79ae748786688b10) makes the [server](https://github.com/sonic-net/sonic-netconf-server) optional with `INCLUDE_NETCONF_SERVER=y`. The proposal was still open at review.

The [six inputs](../fixtures/research/sonic.json) cover enabled, disabled, restart on or off, delayed startup and local ownership with explicit scope. The latter four use general SONiC service options as assumptions. Confirm that the package honors them on the target release.

| Check on SONiC VS master.1318746-cbd805516 | Result |
| --- | --- |
| [Installed schema and package checks](../fixtures/captures/sonic/netconf-schema/trial-1.json) | SonicYang accepted both startup states. It preserved the proposed `NETCONF_SERVER/default/port` without validating it. Rosetta rejects that table. |
| [Write, then read CONFIG_DB](../fixtures/captures/sonic/campaigns/sonic-netconf-startup-6/manifest.json) | All six settings matched, including value types. The runner cleared the database before each example. |
| Service availability | The checked paths contained no server binary, service unit or NETCONF model. This trial started no service and made no connection. |

## Repeat the checks

From a checkout with the development dependencies installed, run the first command offline. The other two need the verified [SONiC lab image](../lab/sonic/README.md).

```sh
python -m tools.replay_snippets --platform sonic --feature NETCONF
python -m lab.sonic.netconf_schema
python -m lab.batch --sonic campaign-netconf-startup-6.json
```

On a build with the server installed, confirm its runtime status, collect the server capabilities and compare a filtered Ethernet read against the [port model](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-port.yang). The [saved exchange checker](netconf-readback.md) includes a synthetic example. Editing, locking, discarding and rolling back changes still require separate tests on a disposable system that advertises the necessary capabilities.
