# Where does SONiC send telemetry?

Rosetta reads collector addresses, counter subscriptions and client certificate references from SONiC CONFIG_DB. Use these checks before moving a switch to a new collector.

## Try the saved example

The [example](../examples/sonic-telemetry-client.json) selects two collectors in order. It requests port counters every five seconds and sets the retry timer to 30 seconds.

```sh
work=$(mktemp -d)
rosetta parse sonic examples/sonic-telemetry-client.json > "$work/client.json"
rosetta translate sonic "$work/client.json" > "$work/restored.json"
rosetta check-device sonic examples/sonic-telemetry-client.json --readback "$work/restored.json"
```

The last command compares the settings and exits with a review flag because it cannot confirm that a collector received data. Look under `opennv-rosetta:device` → `sonic-dialout` for the structured values. Address order matters for failover. The retry interval is in seconds and the reporting interval is in milliseconds. These two unsigned 64-bit values use decimal strings in YANG JSON.

## What to check on a real switch

| Setting | What Rosetta checks | What to verify on the device |
|---|---|---|
| [Destinations and subscriptions](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/doc/Configuration.md#telemetry-client) | Exact group names, IPv4 collector addresses and ports, path order, targets and timers. Include every referenced group in the input. | Check reachability, path support, failover order and arrival times. Review any export from CONFIG_DB for sensitive data. |
| [Client behavior](https://github.com/sonic-net/sonic-gnmi/blob/aba556a18e3296f649cecec14e1f51edfd77d2c9/dialout/dialout_client/dialout_client.go) | Keeps both `DestinationGroup\|east` and `DestinationGroup_east` styles. Rejects two definitions of the same group or subscription, even if the separators differ. | The linked client forces JSON_IETF and one-way publishing. Its sending code handles periodic and streaming reports. It can store a request for `once` without sending a report. Specify the report mode explicitly. |
| [High-frequency counters](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-high-frequency-telemetry.yang) | Profile and group relationships, the polling interval and allowed counters for ports, buffer pools, queues and ingress priority groups. | Check object names, counter availability, actual sampling rate and collector transport. An explicit endpoint without a certificate path needs review. |
| [Outbound gNMI](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/doc/Configuration.md#gnmi_client) | `GNMI_CLIENT` paths for the trust root, client certificate and key. | Check that the certificate files exist, are readable by the service and match the remote endpoint. |
| [Dual-ToR gRPC](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/doc/Configuration.md#grpcclient) | `GRPCCLIENT` security mode, authentication level, log level, certificate paths and expected peer name. | The `grpc_ssl_credential` field names the peer in its certificate. The documented cable service cannot open a channel with the `client` authentication mode. Check the actual cable and service. |

The [client schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-telemetry_client.yang) and the [client implementation](https://github.com/sonic-net/sonic-gnmi/blob/aba556a18e3296f649cecec14e1f51edfd77d2c9/dialout/dialout_client/dialout_client.go) can disagree. Rosetta preserves the explicit request and reports known differences. It does not open files, import private keys or contact a collector. `OC_YANG` names a subscription target. It does not convert the entire switch configuration to OpenConfig.

## Evidence and limits

All [20 examples](../fixtures/captures/sonic/campaigns/sonic-telemetry-20/manifest.json) matched the values and types read from an isolated SONiC virtual switch. The eight dial-out configurations include [ordered failover](../fixtures/captures/sonic/campaigns/sonic-telemetry-20/sonic-dialout-periodic.json). Five client settings and seven high-frequency counter cases ran in the same boot. The switch had `sonic-cfggen` available. The dial-out client was absent from its executable search path. This run establishes database storage only. Collector delivery, TLS negotiation, real hardware counters and polling rates remain open.

Replay the conversions without Docker.

```sh
python -m pytest -q tests/opennv/test_sonic_dialout.py tests/opennv/test_sonic_hft.py tests/opennv/test_sonic_client_tls.py
```

Use the [SONiC lab instructions](../lab/sonic/README.md) and the [case list](../lab/sonic/campaign-telemetry-20.json) for a new device comparison.
