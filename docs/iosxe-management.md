# Standalone IOS XE management checks

A single Catalyst 8000V running IOS XE 17.18.5 returned 18 of 21 management commands in the expected sections on two reads. The other three commands produced invalid input diagnostics. The initial packet capture check was inconclusive. A [follow-up](#inactive-capture-points) confirmed some settings.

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

## Active filter test

A later [two-port experiment](../lab/c8000v/README.md#second-attempt) measured packet counts on three temporary points. Nine matching packets and twelve excluded controls all reached their destinations. The buffer counts matched expectations. The extra item in the second reverse parameter view remains unexplained.

## Inactive capture points

On a second [survey run](../fixtures/captures/iosxe/c8000v-survey/trial-2/provenance.json), the router answered two queries about each temporary setup twice. We never started a capture. No packets were collected.

| Setup | What the router reported | What we can conclude |
|---|---|---|
| [LAB-CAP](../fixtures/captures/iosxe/c8000v-survey/trial-2/lab-cap-setup.txt) | Both views reported the point as unavailable. | The setup commands returned to the prompt, but we could not verify any settings. |
| [ROSE2](../fixtures/captures/iosxe/c8000v-survey/trial-2/rose2-setup.txt) | Both reads showed inbound traffic on GigabitEthernet2, the expected pair of IPv4 hosts and an inactive point with a 5 MB circular buffer. | A parameter on both reads and an extra setting on the second status check went unrecognized. The match is partial. |

The [saved observations](../fixtures/captures/iosxe/c8000v-survey/trial-2/points.txt) show an empty result after each cleanup. The name, port, direction and buffer size all changed between setups. To test whether the hyphen matters, keep the other settings fixed and change only the name.

A later query for the configured software level [timed out](../fixtures/captures/iosxe/c8000v-survey/trial-2/status.txt). A [later read-only check](../lab/c8000v/README.md#check-the-reported-software-levels) identified standalone IOS XE 17.18.5. The license summary reported no licenses in use. Neither reading established the active or next boot level. No license settings changed.

## Reuse the saved results

The [selected configuration](../fixtures/captures/iosxe/c8000v-management/trial-1/selected.cfg) is an offline test input. **Never deploy the account line.** It contains only a name and privilege. The lab generated a fresh credential inside the isolated guest environment. The selector required a hashed credential in both reads and discarded it. No one logged in with the account.

The [command results](../fixtures/captures/iosxe/c8000v-management/trial-1/projection.txt) record the baseline and two reads. A prompt alone earns no credit. The [test record](../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json) pins the image, scripts, commands and results. The [EPC commands](../fixtures/captures/iosxe/c8000v-management/trial-1/epc-setup.txt) describe a temporary setup in privileged EXEC mode. The test never started a packet recording or exported data.

Run the [offline checks](../tests/opennv/test_c8000v_management_observations.py) from the repository root with the development dependencies installed.

```sh
python -m pytest -q tests/opennv/test_c8000v_management_{report,observations}.py
```

The [lab guide](../lab/c8000v/README.md#management-and-capture-parameters) explains how to repeat the live run. See [DNS](dns.md), [event registration](configuration-services.md#local-syslog-notifications), [gNMI and telemetry](telemetry.md#ios-xe) and [packet capture plans](capture-plan.md#autonomous-ios-xe-epc) for syntax and model boundaries.
