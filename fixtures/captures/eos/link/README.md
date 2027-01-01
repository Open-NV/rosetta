# cEOS Ethernet, tracking and label configuration

All four runs used the local cEOSarm-lab 4.35.8M archive checked by [the isolated runner](../../../../lab/eos/run.sh). Each run used a fresh guest with one CPU and no external network. The first two preflight attempts stopped before sending the trial configuration. The preflight now checks command boundaries so unrelated text or negated defaults cannot count as existing test settings.

| Trial | Matched running configuration | Rejected or unmatched |
|---|---|---|
| [1](trial-1.json) · [input](../../../../lab/eos/campaign/link-v1.json) | Receive and send pause on Ethernet2, global MPLS, targeted LDP neighbor | Invalid input for 1000full and the LINK-LAB object. Loose IPv4 uRPF unavailable on Vlan190. |
| [2](trial-2.json) · [input](../../../../lab/eos/campaign/link-retry-v1.json) | 100full on Ethernet1, targeted neighbor with explicit LDP activation | Strict IPv4 uRPF unavailable on routed Ethernet3. The E3 declaration was accepted but the spaced interface spelling did not match. |
| [3](trial-3.json) · [input](../../../../lab/eos/campaign/link-storm-v1.json) | Repeating the E3 declaration produced `track E3 interface Ethernet3 line-protocol`. | The 1000 pps broadcast and unknown-unicast storm limits were unavailable. |
| [4](trial-4.json) · [input](../../../../lab/eos/campaign/link-openconfig-v1.json) | Ethernet1 kept `speed 100full` and Ethernet2 kept `speed auto 100full`. Both pause directions were `on` for Ethernet3 and `off` for Ethernet4. | None. |

All commands, prompt outcomes and missing expected lines remain in the reports. The reports retain only allowlisted readbacks with the expected parent. The second trial checked the routed port's enable command at the prompt only. The Ethernet3 declaration and the compact readback project to the same tracking object. Each negative outcome applies to this build, form and setup.

Run `python lab/eos/campaign/validate_report.py fixtures/captures/eos/link/trial-3.json` to verify the fixed command sequence and result classifications. To repeat the trials, run the [documented campaigns](../../../../lab/eos/campaign/) serially. A nonzero campaign exit on a mismatch is expected and still produces the filtered report. No LDP adjacency, packet delivery, traffic policing, MAC/PHY negotiation, pause behavior or tracking-client reaction was measured.

Trial 4 used one fresh cEOS guest with one CPU and `--network none`. Each speed and flow-control variant used its own Ethernet port. The `off` case was explicitly entered and read back. All four cases matched the running configuration. Physical negotiation and the response to pause frames remain untested. Run `python lab/eos/campaign/validate_report.py fixtures/captures/eos/link/trial-4.json` to validate the report.

## IP access lists

The [dual-stack ACL trial](acl.json) saved the translated ingress and egress bindings. Ethernet1 was explicitly prepared as a routed lab port. The unbound service-list check recorded the [numeric inputs and returned names](../../../../docs/openconfig-acl.md#other-lab-results-and-remaining-tests) separately.

The [packet trial](acl-traffic/observations.json) applied, detached, reapplied and reordered the translated lists on two routed ports. [Compare the seven stages and replay the results](../../../../docs/openconfig-acl.md#what-crossed-the-virtual-ethernet-links).

## Per-priority settings

The [priority trial](priority.json) tested both command orders on a fresh cEOSarm-lab 4.35.8M switch. The test description appeared every time. Neither PFC command appeared on the port. EOS reported a possible hardware limitation or forwarding agent startup delay on all four attempts. [Rosetta keeps an incomplete priority rule separate from enablement](../../../../docs/pfc.md). This remains a physical test case.

## Pause settings and counters

The [separate pause trial](pause.json) compared five settings on Ethernet1. All nine zero-time resume frames reached the virtual interface. The switch reported zero in both counters and marked both operating directions unknown. See [the test procedure and remaining physical checks](../../../../docs/ethernet-pause.md).
