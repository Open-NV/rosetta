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
