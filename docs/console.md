# Console and management-line subset

`opennv_rosetta.console.Projection(profile)` consumes a narrow set of line and serial-console statements before the shared parser handles other native syntax. It returns `None` when no supported console configuration was present. The candidate subtree requires its original `profile`. `render(profile, data)` rejects profile mismatches. `config_db(data)` is available only for the SONiC profile.

Supported line forms are IOS and autonomous IOS XE `line console 0` / contiguous `line vty n m` with finite exec timeout, VTY SSH-only transport and inbound access-class reference. NX-OS console/VTY finite timeout and VTY session limit. IOS XR console/default line finite timeout. EOS management console/SSH idle timeout, and VyOS serial device speed. SONiC covers the upstream `CONSOLE_PORT` and disabled `CONSOLE_SWITCH` settings. For SONiC, these rows manage attached remote console ports. They do not represent the switch's own serial login line.

The subset deliberately omits usernames, passwords, shared secrets, AAA method binding, login prompts, Telnet, unrestricted transports, arbitrary line commands and enabled session logging. [Managed IOS XE](managed-edge.md) has a separate line subset for console 0 and VTY 0 through 4 with timeout and selected SSH transports. It rejects overlapping VTY ranges, duplicate line settings, unsupported profile/field combinations, zero-timeout values, unknown SONiC console fields, and cross-profile rendering. ACL references are strings only. This module does not prove that the referenced ACL exists or permits safe management access.

## References

- [Cisco IOS XE 17.18 system management guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sys_mgmt/b_1718_sys_mgmt_9400_cg.pdf) covers line ranges, `exec-timeout`, and SSH transport examples. The supported IOS forms are also present in stored IOS/IOS XE native examples.
- [Cisco NX-OS management best practices](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/best_practices/cli_mgmt_guide/cli_mgmt_bp/connect.html) covers console and VTY timeout, session limit, and access-class context. The typed subset includes only timeout and session limit.
- [Cisco IOS XR 8000 system management guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/configuration-guide/system-management-configuration-guide-for-cisco-8000-series-routers-cisco-ios-xr-releases.pdf) covers console line template and timeout syntax. This subset also accepts the documented default template.
- [Arista EOS session management commands](https://www.arista.com/en/um-eos/eos-session-management-commands) covers console and SSH idle timeout in minutes.
- [VyOS rolling serial console](https://docs.vyos.io/en/rolling/configuration/system/console.html) covers serial device and supported baud rates.
- [SONiC pinned console YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-console.yang) and [Configuration.md](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/doc/Configuration.md) covers `CONSOLE_PORT` fields and `CONSOLE_SWITCH` structure.

Syntax evidence and fixture projections do not prove runtime behavior, transport availability, access recovery, or hardware support. Verify on the exact software release and hardware before deployment.

All console inputs trigger `console-access-review-required` in `check_device`. Confirm out-of-band recovery and an independent access path. The [EOS lab](../fixtures/captures/eos/services/) verified only the two idle timeouts.
