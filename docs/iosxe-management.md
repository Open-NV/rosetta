# Standalone IOS XE management checks

A single Catalyst 8000V running IOS XE 17.18.5 returned 18 of 21 management commands in the expected sections on two reads. The other three commands produced invalid input diagnostics. The separate packet capture check was inconclusive.

| Feature | What the router returned | What remains open |
|---|---|---|
| Login notice | The message of the day matched. The router changed the delimiter. | Verify terminal display on the target release. |
| Local accounts | The temporary user had privilege 5 and a hashed credential. | Test login and the commands the role may run. |
| File services | The SCP server setting was present. | Check SSH, authorization and a real transfer. |
| DNS | The server setting, local mapping and upstream resolver were all present. | Check client restrictions, replies, forwarding and cache behavior. |
| Event automation | A manually triggered applet retained its syslog action. | Check invocation and delivery to a receiver. |
| Telemetry | Subscription 101 retained its encoding, XPath, source, stream, interval and receiver. | Verify the sensor path and delivery to a running collector. |
| gNMI | `gnxi`, `gnxi server` and `gnxi port 50000` each returned invalid input. | Check image and feature availability before retrying. The secure listener was not tried. |
| Packet capture | The three setup commands and cleanup returned to EXEC. Neither parameter query matched the expected settings. | Determine how this release reports a capture point, then test direction, filters and cleanup with synthetic traffic. |

## Reuse the saved results

The [selected configuration](../fixtures/captures/iosxe/c8000v-management/trial-1/selected.cfg) is an offline test input. **Never deploy the account line.** It contains only a name and privilege. The lab generated a fresh credential inside the isolated guest environment. The selector required a hashed credential in both reads and discarded it. No one logged in with the account.

The [command results](../fixtures/captures/iosxe/c8000v-management/trial-1/projection.txt) record the baseline and two reads. A prompt alone earns no credit. The [test record](../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json) pins the image, scripts, commands and results. The [EPC commands](../fixtures/captures/iosxe/c8000v-management/trial-1/epc-setup.txt) describe a temporary setup in privileged EXEC mode. The test never started a packet recording or exported data.

Run the [offline checks](../tests/opennv/test_c8000v_management_observations.py) from the repository root with the development dependencies installed.

```sh
python -m pytest -q tests/opennv/test_c8000v_management_{report,observations}.py
```

The [lab guide](../lab/c8000v/README.md#management-and-capture-parameters) explains how to repeat the live run. See [DNS](dns.md), [event registration](configuration-services.md#local-syslog-notifications), [gNMI and telemetry](telemetry.md#ios-xe) and [packet capture plans](capture-plan.md#autonomous-ios-xe-epc) for syntax and model boundaries.
