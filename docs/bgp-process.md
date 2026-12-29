# Global BGP process tuning

`routing/bgp/config/process-tuning` models BGP process-wide timer and graceful-restart settings. Its mandatory native profile prevents IOS, NX-OS, EOS, and VyOS commands from being translated across dialects. Timer settings remain distinct from neighbor-specific timers.

## Supported settings

| Profile | Global settings | Numeric bounds |
| --- | --- | --- |
| IOS, standalone IOS XE | `timers bgp K H [minimum]`, `bgp graceful-restart`, with optional restart or stale-path timer | K and H 0–65535 seconds, optional minimum hold time 0–H, restart and stale-path 1–3600 seconds |
| Catalyst SD-WAN managed IOS XE | `timers bgp K H [minimum]`, `bgp graceful-restart` and `no bgp graceful-restart` | K and H 0–65535 seconds, minimum 0–H |
| NX-OS | `timers bgp K H`, `graceful-restart`, with optional restart and stale-path timer | K and H 0–3600 seconds, restart and stale-path 1–3600 seconds |
| EOS | `timers bgp K H`, `graceful-restart`, `graceful-restart stalepath-time N` | K 0–3600, H 0 or 3–7200, stale-path 1–3600 seconds |
| VyOS | `set protocols bgp parameters graceful-restart stalepath-time N` | Stale-path 1–3600 seconds |

IOS and standalone IOS XE accept the bare `bgp graceful-restart` command and timer-qualified forms such as `bgp graceful-restart restart-time 130` and `bgp graceful-restart stalepath-time 350`. The model records timer arguments independently from an explicitly configured bare command: timer-only input renders as timer-only input, while an explicit bare command is preserved alongside configured timers. It does not normalize timer-qualified commands into an additional bare command. NX-OS treats the base `graceful-restart` setting as enabled by default. Explicitly configuring it may reset BGP sessions. NX-OS and IOS may need session resets for capability negotiation after changes. EOS global timers apply to each peer connection. VyOS graceful-restart enablement remains a separate per-neighbor setting in the existing `vyos-bgp-policy` subtree.

The [qualified Catalyst SD-WAN commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) allow the bare enable and disable forms in CLI templates from 17.2.1r. The timer command is listed from 17.2.1v. The managed model covers process scope only and rejects autonomous restart-time and stalepath-time parameters. Check the installed release, VPN context, Manager preview and any OMP restart settings separately. Process timers do not replace peer-specific timer settings, and graceful-restart configuration does not establish peer capability negotiation or forwarding continuity.

## Evidence

The [first cEOS trial](../fixtures/captures/eos/gateway/trial-1.json) matched 30/90, graceful restart and a stale-path timer of 500 seconds. The [second](../fixtures/captures/eos/gateway/trial-2.json) matched 0/0, 1/3 and 3600/7200. Both ran without neighbors. The [independent typed fixtures](../tools/typed_cases.py) exercise process controls separately from peer overrides.

On [Catalyst 8000V 17.18.5](../fixtures/captures/iosxe/c8000v-tuning/trial-1.json), the [eight commands](../lab/c8000v/bgp-tuning.cfg) were accepted and each matched once in the global process. The explicit enable survived alongside restart and stale-path timers of 130 and 350 seconds. The process timers were 30/90/45 with a 15/45 neighbor override. This confirms the scoped settings only. No peer negotiated the timers. See the [replay procedure](../lab/c8000v/README.md#bgp-process-and-peer-timers).

## References

- [Cisco IOS BGP command reference: timers bgp](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp5.html)
- [Cisco IOS BGP command reference: bgp graceful-restart](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp1.html)
- [Cisco IOS XE 17.x BGP NSF awareness configuration guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-nsf-awareness.html)
- [Cisco NX-OS 10.7 BGP configuration guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html)
- [Cisco NX-OS 10.5 BGP configuration guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html)
- [Arista EOS BGP manual](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp)
- [VyOS rolling BGP manual](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)
