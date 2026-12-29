# cEOS readback campaign

Run this from the repository root after importing the verified image with the [EOS runner](../README.md).

```sh
bash lab/eos/run.sh campaign
```

The shell runner creates and removes one isolated guest. It passes the owned container ID to the Python campaign. The helper requires the exact `opennv-rosetta-lab` name, `lab-eos` owner label, running state and Docker network mode `none`. It rejects pre-existing BGP or campaign objects.

The container must use the isolated cEOS routing network setup and must be fresh with no BGP configuration. The campaign does not configure or start a peer. It uses unique synthetic VLANs 110, 120, 130, 140, and 150 and separate SVI/loopback contexts. It adds routing enablement, a trunk, IPv4/IPv6 SVI addresses, IPv4/IPv6 prefix lists and route-map sequences, standalone IPv4/IPv6 ACLs, independent IPv4 and IPv6 SVI attachment attempts, and a second independent pair of IPv4/IPv6 attachment attempts on routed `Ethernet2`. Only campaign mode creates the additional internal veth for `Ethernet2`; it has no host uplink or address. The campaign also covers two BGP filter definitions and their unattached route maps, two VRF/SVI examples, DHCP relay, passive OSPF, and VRRP. The DHCP relay points to a documentation address with no client present. OSPF is passive and VRRP has no peer. No real credentials or outside addresses are used.

Every CLI command is an audited string literal in `run.py`. The helper accepts no user-provided CLI. Each statement gets a prompt check with a 30-second bound and limited retries for an unavailable command. `ip routing` gets seven availability checks, waiting 15 seconds between attempts. The full campaign has a 15-minute deadline. A rejected command or unexpected prompt is recorded per case, followed by an attempt to return to privileged EXEC so independent cases can continue.

The final running configuration is filtered against exact case allowlists and parent contexts. The report records ordered commands, prompt mode, attempts, failed command index/category, exact matched lines, and each missing line. On a CLI rejection, it adds only a fixed allowlisted reason such as `unavailable_command` or `invalid_input`; raw CLI text is not recorded. A child line under the wrong interface or route-map is not accepted as a match. Reports are mode-0600 JSON under `~/Library/Caches/opennv-rosetta/eos/captures/campaign/`, or under `$ROSETTA_CACHE_DIR/captures/campaign/` when set. Raw console output is not saved.

Run the offline checks from the repository root.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_eos_campaign.py tests/opennv/test_eos_live_replay.py
```

[Four fresh runs](../../../fixtures/captures/eos/campaign/) tested nine cases each. The last two matched eight of nine. Both ACL definitions read back in trial 4. The two IPv4 attachment spellings were rejected on this guest. IPv6 attachment was skipped. In [trial 5](../../../fixtures/captures/eos/campaign/trial-5.json) the ACL definitions matched. Both independent SVI attachments and the standard community-list spelling were rejected. The AS-path route-map reference matched without an exact list definition match. Nine of 13 cases passed.

[Trial 6](../../../fixtures/captures/eos/campaign/trial-6.json) matched 11 of 13 cases. The named community command without the legacy keyword and the AS-path list with explicit `any` origin matched their respective route-map contexts. Both independent Vlan110 bindings were rejected again. The runner returns a nonzero exit on any miss. Keep the full filtered report even when some cases fail.

[Trial 7](../../../fixtures/captures/eos/campaign/trial-7.json) added a routed Ethernet2 baseline and independent inbound IPv4 and IPv6 ACL cases. Both bindings matched on Ethernet2. Vlan110 rejected the same commands with `unavailable_command` on three attempts each. The CLI accepted `no shutdown` on Ethernet2 and the explicit line did not appear in the filtered readback. Keep that mismatch even if the device suppresses its default. Traffic enforcement and operational port state still need independent checks.

Run `.venv/bin/python lab/eos/campaign/validate_report.py LOCAL_REPORT_PATH` before retaining a report from this 16-case plan. It checks the exact command allowlist, readback lines and failure categories without printing unrecognized values.

## Separate routing-feature readback set

`bash lab/eos/run.sh campaign-routing` runs the fixed `eos-routing-native-v1` set in its own fresh, network-isolated guest. It checks a non-default interface BFD interval, a passive loopback IS-IS configuration, and an unbound EOS NAT44 profile definition. Its exact command and readback allowlists are in [routing-cases-v1.json](routing-cases-v1.json); each case includes an official Arista source and its scope limitation. This set does not change the existing `campaign` case list or older report interpretation.

The BFD values are configuration readback only. The test creates no BFD session. The IS-IS interface is passive, so it sends and receives no IS-IS packets and forms no adjacency. The NAT profile is not attached with `ip nat service-profile`, so it does not enable address translation. The report includes a distinct `case_set_id`; validate it with the same report validator before retaining it. No guest, device, or traffic test has been run for this set.

### NAT profile retry behavior

Arista's [Data Plane Security guide](https://www.arista.com/en/um-eos/eos-data-plane-security) documents `ip nat profile <name>` followed by an `ip nat source dynamic access-list <name> overload` child. It does not document the exact interactive prompt string. The runner therefore accepts only two narrowly enumerated EOS profile-key forms when the prompt includes the exact synthetic profile name. If entering the profile leaves EOS at global configuration with a recognized CLI error, the report records the fixed rejection reason and `global_config`; it does not send the overload child. Other unexpected prompts remain failures. This improves diagnosis for the same cEOS image without claiming the profile works there. Rerun the existing `campaign-routing` mode on a fresh guest to retry only this fixed manifest; the NAT case ID and old reports remain unchanged.

## Separate switching-services readback set

`bash lab/eos/run.sh campaign-switch` runs the fixed `eos-l2-services-v1` set in a fresh network-isolated guest. The five cases cover DHCP snooping on a synthetic VLAN, DAI with its snooping and Option 82 prerequisites plus a trusted uplink, a routed-port DHCPv6 relay with a documentation-only server address, a static unicast FDB entry and an IP source guard access port. Each case has its own command/readback allowlist, so a command rejection is recorded while later feature cases continue.

The campaign sends no DHCP, ARP, or IPv6 relay traffic and does not validate bindings or forwarding. Static FDB state can override a dynamically learned MAC/VLAN entry. Release scopes and assumptions are in [switch-cases-v1.json](switch-cases-v1.json). The report uses `case_set_id=eos-l2-services-v1` and the existing report validator checks it.

## Local mirror, disabled HTTPS client-certificate, and IS-IS readbacks

`bash lab/eos/run.sh campaign-mirror-security` selects the fixed
[mirror-security-v1.json](mirror-security-v1.json) set. The local SPAN case
uses two guest-only Ethernet ports and no remote destination. The HTTPS case
requests a client certificate syntactically, then explicitly shuts down the
management API. It does not issue `no shutdown` or `protocol https`. The
IS-IS case uses a route map to constrain connected redistribution to one
documentation-prefix loopback. It does not enable IS-IS on an interface, so
the campaign can check configuration retention without a peer or adjacency.

These are CLI readback checks only. They do not test packet copying, TLS
client validation, route-map behavior, IS-IS adjacency or route advertisement.
[Trial 1](../../../fixtures/captures/eos/mirror-security/trial-1.json) returned the local SPAN prompts, then timed out at the HTTPS client certificate command and on return to EXEC. The runner never reached the explicit shutdown or IS-IS commands. No readback was taken. The cause remains unconfirmed.

Use `bash lab/eos/run.sh campaign-mirror-routing` for the two non-HTTPS cases. The runner now saves each successful readback before moving to the next case. The original campaign requires investigation of the certificate prompt on this image.


The switch runner creates Ethernet2 through Ethernet7 inside the isolated
guest. No physical or host link participates. Each case reads the running
configuration before the next case can coalesce VLAN ranges. The five cases
share a guest and global state. They are separate checks of selected lines,
with no claim that all five configurations coexist unchanged at the end.
The CLI explicitly selects switchport mode where required. The readback
selection omits the default `switchport` command. A missing prerequisite
in the selected lines can leave the projected fragment outside the strict
model even when the full command sequence round-trips offline.

### Focused trunk and static MAC follow-up

`bash lab/eos/run.sh campaign-targets` uses a separate
[manifest](switch-targets-v1.json) with collision checks for the test
MACs, VLANs and existing DHCP snooping. [The two reports](../../../fixtures/captures/eos/switching-features/)
keep the original incomplete and rejected outcomes separate from the
three matched projections. A passing line selection is insufficient
to verify effective switchport state or traffic.

## Separate Ethernet and MPLS readback set

`bash lab/eos/run.sh campaign-link` runs the fixed `eos-link-v1` set. It checks
an explicit Ethernet speed setting, administrative flow-control settings,
loose IPv4 uRPF on an isolated SVI, global MPLS enablement, a targeted LDP
neighbor using a documentation-only address, and an interface line-protocol
tracking object. Each case has independent commands and a scoped running-config
allowlist. There is no LDP peer and the campaign sends no test packets.

The cEOS image has virtual Ethernet ports and no optical transceiver. The EOS
Ethernet manual documents `error-correction encoding open` for 400GBASE-ZR, so
that FEC setting is excluded from this cEOS campaign. Speed and flow-control
cases check CLI acceptance and retained configuration only; negotiation and
pause-frame behavior require a supported port and peer. uRPF enforcement,
MPLS forwarding, and link-state transitions are not tested. The case sources
are the [Ethernet Ports guide](https://www.arista.com/en/um-eos/eos-ethernet-ports),
[IPv4 guide](https://www.arista.com/en/um-eos/eos-ipv4),
[MPLS Commands guide](https://www.arista.com/en/um-eos/eos-mpls-commands), and
[Data Transfer guide](https://www.arista.com/en/um-eos/eos-data-transfer).

The follow-up sets are `campaign-link-retry` (100 Mbps, a short tracking
name, routed-port uRPF and explicit LDP activation) and
`campaign-link-storm` (compact tracking readback and Ethernet storm limits).
Each starts a separate guest. The [three results](../../../fixtures/captures/eos/link/)
retain the initial failures and identify exactly what changed.

## Separate access-services readback set

Use `bash lab/eos/run.sh campaign-access` for the fixed `eos-access-v1` plan.
It tests global sFlow configuration, a MAC ACL and ingress binding on
Ethernet1, port security on Ethernet2, global 802.1X control, and an
authenticator configuration on Ethernet3. Ethernet2 and Ethernet3 are internal
veths created only for this mode; the guest remains `--network none`.

The sFlow destination is an unreachable RFC 5737 address, so the case checks
configuration only. The MAC ACL permits any MAC pair. Port security is set to
a maximum of two learned addresses without choosing a violation action. The
802.1X case has no RADIUS or supplicant; `port-control auto` may leave the
isolated interface unauthorized. No packet filtering, MAC learning,
authentication, or telemetry transmission is tested.

Sources and per-case limitations are recorded in
[access-v1.json](access-v1.json). Run the offline campaign tests with the following command.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_eos_access_campaign.py
```

The runner writes an allowlisted report under
`~/Library/Caches/opennv-rosetta/eos/captures/campaign/`. Validate it using
`python3 lab/eos/campaign/validate_report.py REPORT_PATH`.

[Access trial 1](../../../fixtures/captures/eos/access/trial-1.json) on
4.35.8M matched all four global sFlow settings, the Ethernet1 MAC ACL
and its binding, and global 802.1X enablement. The Ethernet2 port security
and Ethernet3 authenticator cases each omitted the explicit access mode
line. The [observed replay](../../../tests/opennv/test_eos_access_evidence.py)
requires that exact difference. Effective mode, enforcement, authorization
and sample delivery need separate verification.

## Routed Ethernet policies and ICMP

Run `bash lab/eos/run.sh campaign-pbr` in the exclusive lab slot. The
[fixed manifest](pbr-v1.json) requests a global ICMP redirect setting and
two independent policies on Ethernet2 and Ethernet3. Each policy has one
named ACL, class, policy, next hop and ingress binding. The prompt checks
use the synthetic names in the [Arista PBR command forms](https://www.arista.com/en/um-eos/eos-traffic-management).
Every selected line must appear under its original ancestors. The internal
ports have no uplink. The experiment does not test a neighbor, forwarding,
redirect generation, hardware programming or traffic counters.

### cEOSarm 4.35.8M trials

Each [report](../../../fixtures/captures/eos/pbr/) came from a fresh guest.
All five returned the global ICMP redirect setting. They used the same
ACLs, policy objects and ingress ports.

| Trial | Plan | Policy outcome |
|---|---|---|
| 1 | `eos-pbr-v1` | The prompt guard stopped at the two class-map headers. No actions or bindings were sent. |
| 2 and 3 | `eos-pbr-v1` | The guard accepted the PBR mode spelling with the exact synthetic object names. Both CLI sessions completed. Each unnumbered readback plan missed the match, class and nested next hop. |
| 4 | `eos-pbr-v2` | The same inputs matched all 24 expected policy lines with the first match and class each numbered 10 by EOS. |
| 5 | `eos-pbr-numbered-v1` | Explicit match 20 and class 30 survived on each port. Both next hops remained beneath the intended numbered classes. |

`bash lab/eos/run.sh campaign-pbr` now requests the trial 4 plan.
`bash lab/eos/run.sh campaign-pbr-numbered` requests the trial 5 plan.
Wait for cleanup between runs. Both plans derive from the fixed v1 manifest.
The [offline replay](../../../tests/opennv/test_pbr_readbacks.py) verifies the
original expectations, including earlier mismatches. No earlier report
has been rescored with later expectations.

## Server configuration

Run `bash lab/eos/run.sh campaign-servers` from the repository root with an isolated
lab slot. The fixed [server cases](servers-v1.json) probe DHCPv4 defaults, two
disjoint subnets and a BGP RPKI cache. Each command and its expected parent path
must appear in the running configuration. The lab checks configured values only.
A client lease, a live cache and route-origin policy all require separate tests.

`bash lab/eos/run.sh campaign-https-disabled` isolates the HTTPS case in another disposable guest. It confirms `shutdown` before requesting the client-certificate setting. It sends no activation command and stops immediately on any unconfirmed step, including a missing prompt. The [Arista command guide](https://www.arista.com/en/um-eos/eos-session-management-commands) documents the syntax in API management configuration mode. A missing prompt in an earlier guest remains unexplained.

[Mirror and routing trial 1](../../../fixtures/captures/eos/mirror-security/routing-trial-1.json) matched all nine requested IS-IS and dependency lines. Neither SPAN statement matched with spaced port names. The `campaign-span-compact` case repeats the same inputs and checks for `Ethernet1` and `Ethernet2`. Its separate report preserves the original mismatch.

[Compact SPAN trial 1](../../../fixtures/captures/eos/mirror-security/span-trial-1.json) used the same commands as mirror and routing trial 1 in a fresh guest. Both lines matched when expected port names used Ethernet1 and Ethernet2. The replay verifies the spaced and compact spellings map to the same session. This check leaves mirrored packets, encapsulation and hardware limits open.

[HTTPS disabled trial 1](../../../fixtures/captures/eos/mirror-security/https-disabled-trial-1.json) confirmed the shutdown prompt and then timed out on the client certificate step. The runner stopped at the unrecognized state. No effective settings, certificate exchange or API availability were observed.

## Management access

Run `bash lab/eos/run.sh campaign-management` first. In [trial 1](../../../fixtures/captures/eos/management/trial-1.json), the guest rejected `connection limit 20 per-host 4`. Five other cases matched. After cleanup, run `bash lab/eos/run.sh campaign-management-retry` in a fresh guest. [Trial 2](../../../fixtures/captures/eos/management/trial-2.json) matched all seven cases, including separate commands for those two settings as in [Arista's SSH template](https://github.com/aristanetworks/avd/blob/v6.1.0/python-avd/pyavd/_eos_cli_config_gen/j2templates/eos/management-ssh.j2#L39-L44).

The reports contain per-case projections. Replay combines the observed sections to exercise the [typed model](../../../docs/eos-management-services.md). It leaves SSH enforcement, TLS negotiation and API availability open.

## Routed Layer 3 counter commands

`bash lab/eos/run.sh campaign-counters` checks the fixed
[ingress and egress plan](counters-v1.json). Both commands were unavailable
in [the 4.35.8M trial](../../../fixtures/captures/eos/counters/trial-1.json).
The [archive and runner record](../../../fixtures/captures/eos/counters/provenance.json)
binds the result to the two-case plan. This negative result applies
only to that guest. Verify the ASIC and dedicated ARP prerequisite in
[the qualification notes](../../../docs/counters-and-events.md).

## System control-plane classes

The [CoPP plan](copp-v1.json) selects ARP, LLDP and BPDU under the built-in
policy. Each selection must reach the expected class before either rate
command is sent. Run `bash lab/eos/run.sh campaign-copp` with the verified
archive and imported image. A nonzero exit is expected on cEOSarm 4.35.8M.

The [first](../../../fixtures/captures/eos/copp/trial-1.json) and
[second](../../../fixtures/captures/eos/copp/trial-2.json) runs did not
reach any class prompt. The [third run](../../../fixtures/captures/eos/copp/trial-3.json)
also produced [bounded diagnostics](../../../fixtures/captures/eos/copp/class-diagnostics.json)
showing the platform limitation. The [fourth](../../../fixtures/captures/eos/copp/trial-4.json)
stopped each case at the policy header. These original classifications remain
unchanged. In the [fifth run](../../../fixtures/captures/eos/copp/trial-5.json)
the runner recognized an explicit unsupported-platform response for each
class selection. Every attempted case returned to exec mode. No rate step
ran. These observations cover only the selected image and classes. Use a
supported switch to validate [hardware rates](../../../docs/control-plane-rates.md).

## IPv4 BGP TTL settings

Run ```sh
bash lab/eos/run.sh campaign-gtsm
```

The [fixed inputs](gtsm-v1.json) use separate peers on an isolated guest.
The [4.35.8M result](../../../fixtures/captures/eos/gtsm/trial-1.json)
includes all three hop settings and their parent scopes. No peer was present
to establish a session or test TTL enforcement. See the
[model and test limits](../../../docs/bgp-session-policy.md).

## Ethernet and routing

Each plan uses a fresh, disconnected cEOSarm-lab 4.35.8M container. Choose
one command from the table and wait for cleanup before starting another.
The first three plans preserve failed expectations. The fourth checks the
corrected forms. The [reports](../../../fixtures/captures/eos/ethernet-policy/)
contain the selected statements and statuses. They omit raw terminal output.

| Run from the repository root | Matched | Evidence |
| --- | ---: | --- |
| `bash lab/eos/run.sh campaign-ethernet-policy` | 18 of 21 | Global IPv4 and IPv6 routing, Ethernet description and shutdown, LLDP direction, active and passive LACP members in separate bundles, OSPF passive default and exception, peer group, IPv4 and IPv6 route reflection, three maximum-route forms, weight, DNS priority and timezone. Two decimal OSPFv3 area selections missed. The logging buffer command with severity first was rejected. |
| `bash lab/eos/run.sh campaign-ethernet-policy-2` | 4 of 6 | Decimal area IDs came back in dotted notation. The size-first buffer command matched. Partial updates did not appear as separate lines. |
| `bash lab/eos/run.sh campaign-ethernet-policy-3` | 8 of 9 | Dotted input matched. After setting both logging parameters, changing one preserved the other. The exact all-facilities informational line was absent. |
| `bash lab/eos/run.sh campaign-ethernet-policy-4` | 7 of 7 | Dotted stub and summary IDs, global IPv6 routing, collector, initial size alone and two explicit size/severity pairs. |

The [Arista logging reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)
gives the buffer size in messages. The EOS-specific YANG field preserves
that unit separately from IOS buffer sizes. The reader accepts the
documented severity-first input and reports the observed rejection in
`check_device`. The writer places the count first. The all-facility
setting also requires readback review. Each [plan](ethernet-policy-v1.json)
records the command sources and scope of the check.

These trials check configuration retention only. They do not establish
LACP negotiation, LLDP exchange, an OSPF adjacency, BGP route exchange,
DNS resolution or log delivery. Replay offline with
`python -m pytest -q tests/opennv/test_eos_ethernet_policy.py`.

## Wired authentication

Use `bash lab/eos/run.sh campaign-wired-auth` with the verified local image and no other network guest running. The [plan](wired-auth-v1.json) uses isolated Ethernet2 through Ethernet7. The runner removes its guest on exit. Keep image files and raw transcripts outside the repository. Check the sanitized [selected lines](../../../fixtures/captures/eos/wired-auth/trial-1.json) against the plan and run the offline regression from the repository root.

```sh
python -m pytest -q tests/opennv/test_eos_wired_auth.py tests/opennv/test_eos_campaign_audit.py
```

The six cases check one host, multiple independently authenticated hosts, periodic reauthentication with a fixed or server-defined interval, and ordinary or concurrent MAC authentication. They deliberately exclude the earlier explicit access-mode assertion. The earlier discrepancy remains in the campaign ledger. The isolated guest has no external supplicant or RADIUS service. Check client admission, forwarding and timeout behavior in a separate authorized lab.

## Unattached route metrics

`bash lab/eos/run.sh campaign-route-metric` uses the [fixed metric plan](route-metric-v1.json). It checks three permit sequences in a fresh guest and keeps the selected readback separate from the [eBGP peer trial](../policy/README.md#exported-med-after-continuation). A successful configuration check establishes no route outcome.

For the independent retry use `bash lab/eos/run.sh campaign-route-metric-2`. The [six inputs](route-metric-v2.json) have separate permit clauses. A CLI rejection in one case leaves the other probes available. The [first](../../../fixtures/captures/eos/route-metric/trial-1.json) and [second](../../../fixtures/captures/eos/route-metric/trial-2.json) reports both contain an intentional regression case for review. On 4.35.8M, use joined signs. The runner reports a nonzero result if any input fails.
