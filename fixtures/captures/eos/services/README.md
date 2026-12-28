# cEOS services and compatibility probes

[Trial 1](trial-1.json) used the [services plan](../../../../lab/eos/campaign/services-v1.json) on an isolated cEOSarm-lab 4.35.8M guest. Reproduce with `lab/eos/run.sh campaign-services`. Expect a nonzero exit because this plan retains two negative checks.

| Case | Observation | Limit |
| --- | --- | --- |
| RIP | Enabled explicitly. The IPv4 network and 60/90/150 second timers matched. | No matching interface, route exchange or timeout test. |
| Passive RIP | The CLI rejected `passive-interface default`. | Unsupported by the EOS projection. The negative example remains in the research corpus. |
| Trust and shaping | The Ethernet1 DSCP trust command and configured shaping rate matched. | No ASIC or traffic measurements. |
| Console and SSH | Both 30-minute idle timers matched. | No session timeout or recovery exercise. |
| Flat PIM RP | Command accepted. The literal global line was absent. | A [separate run](../compat/) established the stored representation. |
