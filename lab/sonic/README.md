# SONiC VS CONFIG_DB lab

## Check translated ACL priorities

With the pinned VS image available locally, run `python -m lab.sonic.acl_portable.run "$HOME/rosetta-acl-trial" --linked` from the repository root using a new output directory. The runner checks the IOS translation against the reviewed [SONiC input](../../fixtures/devices/acl/sonic.json). A disposable switch with private Ethernet links tests two priority assignments and repeats the compact assignment after removal. See the [saved status report and interpretation](../../docs/openconfig-acl.md#check-what-the-switch-actually-installed).

[Compare eight time server configurations](../../docs/vyos-ntp.md) with the stored rows and convert a named pool between SONiC and VyOS.

This runner tests synthetic CONFIG_DB fixtures against the official SONiC VS image. The archive is cached outside the repository at `~/Library/Caches/opennv-rosetta/docker-sonic-vs.gz`. Its SHA-256 is checked before inspection and load.

## Replay outbound telemetry

Start with the [saved telemetry examples](../../docs/sonic-dialout.md) for routine parser changes. For a fresh database comparison after the image is loaded, run the following from the repository root.

```sh
python -m lab.batch --sonic campaign-telemetry-20.json --plan
bash lab/sonic/run.sh campaign lab/sonic/campaign-telemetry-20.json
python lab/sonic/compare_campaign.py lab/sonic/campaign-telemetry-20.json
```

The standalone runner and comparison use the same private cache. The batch scheduler uses a new directory per run. To run live tests on another OS at the same time, use `python -m lab.batch --sonic campaign-telemetry-20.json --eos macsec-portable`.

Each case checks guest identity and state in one Docker request. A single session then stages the JSON, resets the isolated database, runs the image's two `sonic-cfggen` commands and removes the temporary input. Each stage has a separate failure result. One before-and-after comparison on the same host took 142 and 122 seconds respectively, including guest startup and cleanup. The 20 sanitized reports and manifest matched byte for byte. Timing depends on the host.

## Check spanning-tree configuration and services

[The VLAN 53 trial](../../docs/openconfig-stp.md#what-sonic-stored) compares seven configuration tables and checks the processes and STP database keys before and after the write. Run `python lab/sonic/stp/probe.py` with the pinned local VS image. The disposable guest has no external links. The probe emits only selected states, counts and field comparisons.

## Check LLDP advertisements on the wire

[The discovery manager trials](../discovery/README.md#sonic-kept-advertising-its-management-address) found nine differences in twelve examples even though the database matched every request. The peer still saw the management address when the settings asked to hide it.

## IPv4 and IPv6 BGP filters

**The packaged supervisor kept the configuration but did not load the filters.** [Compare the restart and explicit routing service tests](bgp_startup/README.md), including actual packet counts and live changes to export rules.

[Replay the filter test](bgp_filters/README.md) to compare the translated database rows, active route maps and actual BGP advertisements and withdrawals. The runner delivers rows directly to the packaged routing handlers. The results are separate from the [database comparison totals](../../docs/sonic-readbacks.md#isolated-database-comparisons).

## OpenConfig VLAN translations

Rosetta translated [eight switch configurations](../../fixtures/openconfig-vlan-sources.json) from IOS, standalone and managed IOS XE, NX-OS and EOS through OpenConfig. The [SONiC VS results](../../fixtures/captures/sonic/campaigns/sonic-oc-vlan-8/manifest.json) matched every supplied CONFIG_DB field, including 28 VLAN memberships. The [EOS trunk example](../../docs/openconfig.md#move-a-switched-trunk-from-eos-to-sonic) uses selected lines previously returned by cEOS. All other source configurations were synthetic.

Run these offline tests to compare the source settings, translated configurations and saved observations in both directions.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_openconfig_switching.py tests/opennv/test_openconfig_sonic_vlan.py
```

For a live repeat, load the pinned SONiC VS image, stop any other network OS lab and use a fresh campaign output directory in the cache. The first command removes its single guest when it finishes. The second compares the saved files to the archived results.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-oc-vlan-8.json
.venv/bin/python lab/sonic/compare_campaign.py lab/sonic/campaign-oc-vlan-8.json
```

The [pinned VLAN model](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-vlan.yang#L308-L350) describes member keys and tagging. A database match cannot establish forwarding. Check allowed and disallowed tags, native VLAN traffic, port-channel membership and persistence on the target switch.

## IPv6 filters on host ports

[Replay the 13 host port cases](first_hop/README.md) to check which ports and VLANs the virtual switch selected. The saved results cover rule installation and removal. Physical packet tests remain open.

## Ingress ACL redirection

[Reproduce the virtual switch installation trials](acl_redirect/README.md) to check how IPv4 and IPv6 rules respond to missing neighbors, failed links and recovery. These tests run the SONiC switch software. The database checks below cover storage.

The [14 saved examples](campaign-acl-redirect-14.json) use one isolated guest with a fresh database for each input. All [supplied fields matched](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/manifest.json). The [traffic checks](../../docs/sonic-redirect.md#what-still-needs-a-switch) require a switch that can install the ACLs.

With the verified image already loaded and an unused campaign output directory, run from the repository root.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-acl-redirect-14.json
.venv/bin/python lab/sonic/compare_campaign.py lab/sonic/campaign-acl-redirect-14.json
```

For offline replay, run `.venv/bin/python -m pytest -q tests/opennv/test_sonic_redirect.py`.

## Packet exceptions

The [fixed set of 16 cases](campaign-copp-traps-16.json) covers packet selection, meter rates, color actions and CPU queues. The [recorded results](../../docs/sonic-operational-controls.md#what-the-virtual-switch-accepted) distinguish storage from validation. The two checks run sequentially. Start with the matching cached image and a fresh campaign output directory.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-copp-traps-16.json
python3 lab/sonic/compare_campaign.py lab/sonic/campaign-copp-traps-16.json
python3 -m lab.sonic.copp_schema
```

The first command applies only the 16 examples to a disposable CONFIG_DB instance. The second compares sanitized values to the archived files. Confirm cleanup before the third command, which starts the read-only validator without networking. Its JSON includes those 16 examples, seven controls and nine variations on the original missing-rate case. The last 16 inputs never enter CONFIG_DB.

## PortChannel minimums and tagged routing

The [four-case plan](campaign-lacp-4.json) checks declared membership and a route over a tagged PortChannel. See [per-case results and remaining checks](../../docs/sonic-routes.md#portchannel-member-readbacks). Run only when all other network guests are stopped. Start with the verified cache and an unused campaign directory. Export a replay outside the recorded captures.

~~~sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-lacp-4.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-lacp-4.json .lab-cache/sonic-lacp-replay
~~~

## Priority maps, scheduling and VXLAN

The [24-case linked configuration run](campaign-linked-24.json) covers static routes and their dependencies, empty ECMP positions, relay and QoS references. See the [saved results, limits and replay commands](../../docs/sonic-routes.md#saved-sonic-vs-trial).

The [30-case fabric run](campaign-fabric-30.json) covers global and local port bindings, mask presence, scheduler rates, two tunnels, L3 VNIs and VLAN string encodings. See [replay commands and limits](../../docs/sonic-fabric-variants.md) and the [capture manifest](../../fixtures/captures/sonic/campaigns/sonic-fabric-30/manifest.json).

## Proxy and gratuitous ARP

The [12-case plan](campaign-arp-12.json) varies physical ports, VLAN interfaces and VRF assignments. Run the plan once against the matching isolated image after the setup below. The comparison command requires an archived campaign. These checks measure fields returned by Redis only. See [typed controls and limits](../../docs/sonic-proxy-arp.md).

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-arp-12.json
python3 lab/sonic/compare_campaign.py lab/sonic/campaign-arp-12.json
```

The [advertised IPv6 MTU campaign](campaign-ra-mtu-6.json) checks six
database projections. Run it in a fresh private capture directory with no
other guest active. Confirm removal of the container before starting another.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-ra-mtu-6.json
python3 lab/sonic/compare_campaign.py lab/sonic/campaign-ra-mtu-6.json
```

## Ethernet and multihop eBGP

The [fixed manifest](campaign-ethernet-22.json) selects 22 synthetic inputs by ID. Review the [field assertions and boundaries](../../docs/sonic-ethernet-variants.md) and [observed results](../../fixtures/captures/sonic/campaigns/sonic-ethernet-22/manifest.json). Reproduce locally from the repository root after following the image setup below. Export to a new directory to preserve historical evidence.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-ethernet-22.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-ethernet-22.json .lab-cache/sonic-ethernet-replay
```

## Artifact and image provenance

The [official VS endpoint](https://sonic-build.azurewebsites.net/api/sonic/artifacts?branchName=master&platform=vs&target=target/docker-sonic-vs.gz) tracks a moving branch. The fetched archive SHA-256 was `70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15`. This digest identifies the local bytes. No independent upstream signed checksum was established.

The archive contains `docker-sonic-vs:latest` with image label `master.1318746-cbd805516`. The [matching source revision](https://github.com/sonic-net/sonic-buildimage/commit/cbd805516d447590cbfaa934ee0a444a66673b2f) specifies [CONFIG_DB as Redis database 4](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/platform/vs/docker-sonic-vs/database_config.json) on `/var/run/redis/redis.sock`. The [pinned YANG snapshot](../../inventory/schema/sonic.json) is from a different revision. The captures record both.

## Actual run

The image was loaded and the one-command probe completed **28 of 28** non-MACsec fixture roundtrips, including both ACL fixtures. Each case started from an isolated CONFIG_DB state, applied the fixture with the image's `sonic-cfggen`, read it back, and compared every supplied field using strict JSON equality. No field conversions were needed. Extra rows or fields outside a fixture's supplied fields are allowed.

The container ran with `--network none`, a 1 CPU limit, 3 GB memory and swap limits, no published ports, no host mounts, and no privileged mode. The source model's `CONFIG_DB_INITIALIZED=1` marker was restored after each DB flush because the source connector's read path waits for initialization. Guest `sonic-cfggen` calls have a 30 second timeout. The image is `linux/amd64` and ran under `linux/arm64` host emulation. The container was stopped and removed after the sweep.

Sanitized per-case captures and an aggregate manifest are in [`fixtures/captures/sonic/`](../../fixtures/captures/sonic/). They include only fixture rows and supplied fields projected from actual readbacks, plus input and artifact digests and source provenance. Full guest logs and unrelated CONFIG_DB contents are not included. MACsec fixtures were excluded because they contain key placeholders. These results verify configgen and CONFIG_DB data handling. They do not establish ASIC, service convergence, platform hardware support, or dataplane behavior.

## Reproduce

```sh
lab/sonic/run.sh fetch
lab/sonic/run.sh inspect
lab/sonic/run.sh load
lab/sonic/run.sh probe
```

`load` reads only the archive manifest and image config metadata before loading. It skips an identical image already present and refuses to overwrite a tag that points at a different image. `probe` selects every non-MACsec fixture, including the ACL cases. It refuses an existing container with the lab name. The runner checks the created container's exact name, owner and run labels, `network=none`, empty port bindings and host binds, non-privileged mode, CPU cap, and memory cap before starting it. It uses only the container's Redis Unix socket and `docker exec`/`docker cp`. It does not publish ports, mount host paths, or connect to a host DB. It writes per-case result and readback files and a summary under the external cache, then cleans up only the current run's exact container ID after checking its owner, run, and name labels. Docker calls have deadlines; the cleanup deadline is separately configurable with `PROBE_CLEANUP_DEADLINE`.

To run a smaller subset, pass fixture IDs:

```sh
lab/sonic/run.sh probe sonic-port-basic sonic-vlan-members
```

## Prepared additional campaign

`campaign-extra-20.json` is a fixed list of 20 additional non-MACsec fixture IDs. It pins both the archive SHA-256 and image config ID from the first run. It includes prefix lists, route maps, ACLs, and the six SONiC system cases. The runner checks the pinned artifact and image identities, confirms every source ID exists and does not overlap the frozen manifest, and uses a new private cache directory at `ROSETTA_CACHE_DIR/campaigns/sonic-extra-20`. A cache directory collision is an error; it will not reuse prior campaign readbacks.

After an authorized lab slot is available, the operator can use:

```sh
lab/sonic/run.sh load
lab/sonic/run.sh campaign
lab/sonic/run.sh export-campaign
```

`campaign` runs the one existing isolated guest workflow against only those fixed IDs, one fresh CONFIG_DB per fixture, and cleans up its owned container on completion or error. `export-campaign` reads the private candidate, readback, and verifier result files. It projects only fixture-provided rows and fields, preserving JSON booleans, numbers, strings, and arrays without coercion. A missing path, strict type/value mismatch, or failed runner result becomes an explicit failed case; it cannot be exported as passed. The output is a new subdirectory under `fixtures/captures/sonic/campaigns/`, so the original frozen manifest and captures stay untouched. Existing output directories are never overwritten. Raw database readbacks stay in the private cache.

The campaign spec itself is the source-ID and image-digest manifest. The export adds a campaign manifest and one existing-format capture JSON per case. A failed campaign export returns nonzero and retains mismatch paths without recording mismatching field values as successful evidence.

Never use real credentials or MACsec key material in a fixture.

## Recorded second run

The [second campaign](../../fixtures/captures/sonic/campaigns/sonic-extra-20/manifest.json) used the identical archive and image ID. Eighteen cases had exact readbacks. The syslog port and four LLDP settings were returned as JSON strings. We retain the two failures and five original mismatches. Both the runner and exporter return a nonzero exit code when differences are present. Run the export after reviewing the campaign status and verifying container removal. Use a fresh output location within the campaigns directory on a repeat run. Never overwrite a prior result.

## Additional CONFIG_DB cases

The [services campaign](campaign-services-37.json) pins 37 synthetic cases to the same image and limits. All 37 [matched the supplied CONFIG_DB rows and values](../../fixtures/captures/sonic/campaigns/sonic-services-37/manifest.json). It covers routing, monitoring, management, policy, overlays and port settings. Each input is checked against pinned field names and kept separate from the earlier readbacks. Examples with external dependencies such as authentication servers contain no credentials. The lab starts only Redis and the configuration tooling. It cannot authenticate clients or establish that a service applied a row.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-services-37.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-services-37.json
```

Review mismatches even when the campaign exits nonzero. The exporter requires a new destination, filters the observations to the synthetic inputs and never overwrites the previous campaigns.

The [access and QoS campaign](campaign-access-36.json) uses the same image, memory, CPU and network isolation for 36 different cases. It includes console and provisioning settings, resolver rows, DHCP server fields, traffic classification, queue references, scheduling, MAC move protection and telemetry file references. No file contents, client credentials or peer traffic are involved. All [36 observed cases](../../fixtures/captures/sonic/campaigns/sonic-access-36/manifest.json) matched the submitted CONFIG_DB rows and field types.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-access-36.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-access-36.json
```

## Additional routing and service trial

On 2026-12-27, the [21-case campaign](campaign-research-21.json) returned [21 exact CONFIG_DB comparisons](../../fixtures/captures/sonic/campaigns/sonic-research-21/manifest.json) on the same VS build. The selected settings include IPv4 and IPv6 static routes, BFD flags, VRF next-hop lookups, multipath columns, discard and distance fields, route redistribution, BMP, MPLS and services. No live network endpoints were used. These results measure storage and scalar types only. They cannot validate the routing daemon, an operational BFD session, an authorization decision or ASIC behavior.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-research-21.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-research-21.json
```

The five independent runs cover 142 cases. In 140 cases, every supplied field matched exactly. The two earlier type differences remain part of the regression suite.

The [five service and policy cases](campaign-services-5.json) returned [five exact CONFIG_DB matches](../../fixtures/captures/sonic/campaigns/sonic-services-5/manifest.json) on the same VS build. They cover a port-channel ACL binding, a byte policer, an IPv4 VRRP instance, the RESTCONF listener port and a timezone. Arbitrary Redis keys can survive this test. Check the target schema, daemons, peer behavior and ASIC programming separately.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-services-5.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-services-5.json
```

The [gateway and BGP campaign](campaign-gateway-9.json) adds four VRRP rows and five BGP neighbor address-family configurations. [All nine cases](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/manifest.json) preserved the supplied values and types. CI parses and renders each projected readback, including ordered VIP lists, timer fields, explicit boolean spellings, reflection and prefix limits.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-gateway-9.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-gateway-9.json
```

## NAT44

The [four NAT candidates](campaign-nat-4.json) exercise TCP and UDP service
translations, an address pool with source port overload, explicit disabled
timeouts, and a source/destination pair with a shared twice NAT ID.
[All four](../../fixtures/captures/sonic/campaigns/sonic-nat-4/manifest.json)
returned the supplied rows with exact values and field types. The isolated
database does not run the NAT service or exercise packets. The pool has
no ACL and could select every host if activated. See the [policy checks](../../docs/nat44.md).

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-nat-4.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-nat-4.json
```

## DHCPv6 relay, PAC and scalar types

[Six of eight inputs](../../fixtures/captures/sonic/campaigns/sonic-relay-pac-8/manifest.json)
matched the supplied types. The two PAC rows with numeric reauthentication
intervals and client limits came back with those fields converted to strings.
The string-input variants, both Interface-ID settings and the Syslog and
LLDP string retries matched. Neither the relay service nor the access
control service ran. Expect a nonzero status for the original type
differences. Export only after the runner has removed its guest.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-relay-pac-8.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-relay-pac-8.json
```

The [eleven isolated runs](../../docs/sonic-readbacks.md) total 202 distinct
cases. 198 matched exactly. See the [OSPF scope comparisons](../../docs/sonic-frr.md#interface-scope-comparisons) for the additional render checks. All four original differences are retained.

## Separate MACsec storage check

All four [profile and port comparisons](macsec/) passed using disposable
fields created in the guest. These checks are separate from the 202 general
database comparisons. The original placeholder fixtures remain excluded.
No MKA daemon or forwarding plane was tested.

## Flexible counter settings

On an idle lab host with the verified image loaded, run one campaign and wait for its exit before exporting. Use a fresh local directory for comparison with the [checked-in observations](../../fixtures/captures/sonic/campaigns/sonic-flex-30/).

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-flex-30.json
python3 lab/sonic/compare_campaign.py lab/sonic/campaign-flex-30.json
```

All 30 cases matched on the pinned VS image. [Scope and constraints](../../docs/sonic-flex.md) distinguish CONFIG_DB storage from polling and ASIC support.

## SONiC startup with a separate RIP file

[The restart tests](rip/startup/README.md) recovered the Ethernet addresses
and saved routing files. RIP stayed stopped. [Compare saved and active routing
settings offline](../../docs/frr-rip.md#check-rip-after-a-restart).

## Direct FRR RIP and RIPng tests

[Four more tests](rip/guard/README.md) show how an import filter stopped
a passive Ethernet port from learning routes. The [offline check](../../docs/ethernet-wan.md#sonic-with-a-separate-frr-file)
compares the FRR file, CONFIG_DB ports and a partner agreement.

[Two dual-stack partner trials](rip/partner/) started the packaged daemons
directly and checked running configuration, policy direction, advertisements
and route withdrawal. These trials bypassed normal switch startup and left
CONFIG_DB untouched.

The [packaged FRR dry run](rip/) uses a dedicated single-process entry point
with the network disabled. It is independent of the CONFIG_DB campaigns
and their exact-match totals.

## OSPFv3 and IS-IS route exchange

[Isolated endpoint trials](split/interior/) started the packaged daemons
directly, then checked both routing tables across an Ethernet link outage.
Endpoint reachability is recorded separately from forwarding through a
router and from CONFIG_DB behavior.

## Separate OSPFv3, IS-IS and PBR grammar checks

[Split-mode FRR syntax](split/) covers six documented configurations and three
invalid inputs. All three relevant daemon binaries were present with startup
flags off in the packaged file. The image check leaves runtime integration,
route installation and forwarding open.

## DHCP server and binding combinations

The [initial campaign](campaign-dhcp-6.json) demonstrates how a database can
accept invalid input. For [current DHCP examples](../../docs/sonic-dhcp.md),
use a fresh campaign cache with the pinned image. Run each step in order.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-dhcp-yang-20.json
python -m lab.sonic.dhcp_schema
```

The validator in the image checks 20 corrected inputs and 15 controls.
The separate pool check uses two reviewed Python files from the
[upstream snapshot](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-dhcp-utilities/dhcp_utilities).
Store [utils.py](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-dhcp-utilities/dhcp_utilities/common/utils.py)
and [dhcp_cfggen.py](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-dhcp-utilities/dhcp_utilities/dhcpservd/dhcp_cfggen.py) together outside the checkout.
Pass that directory to `python -m lab.sonic.dhcp_schema --source /path/to/files`.
The runner verifies both digests and executes only the pool checks in an
unprivileged networkless guest. Compare the [saved generator results](../../fixtures/captures/sonic/dhcp/dhcp-gen.json)
with the [separate validator results](../../fixtures/captures/sonic/dhcp/dhcp-schema.json).
The pool experiment stopped before starting the server. The separate
[lease lab](leases/README.md) runs Kea and checks which options reached
clients, whether a second client received an address during exhaustion and
whether the server reused that address after release.

## Management and telemetry

The comparison re-exports the private readback into a temporary directory under the allowed capture tree, checks the complete file set and contents, then removes the temporary copy.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-management-9.json
python3 lab/sonic/compare_campaign.py lab/sonic/campaign-management-9.json
```

The [nine readbacks](../../fixtures/captures/sonic/campaigns/sonic-management-9/manifest.json) matched each supplied CONFIG_DB field and type in isolation. See [management fields and review flags](../../docs/sonic-management.md) for the gap between stored values and service behavior.

## Fine-grained ECMP and VLAN router advertisements

Run `bash lab/sonic/run.sh campaign lab/sonic/campaign-ecmp-ra-9.json`, then `python3 lab/sonic/compare_campaign.py lab/sonic/campaign-ecmp-ra-9.json`. The [nine records](../../fixtures/captures/sonic/campaigns/sonic-ecmp-ra-9/manifest.json) preserve the supplied values and field types. The two prefix-based examples include the maximum next-hop count required by the [pinned model](../../docs/sonic-switching.md). The original prefix-based readback without that field remains a separate schema discrepancy. Database storage alone cannot confirm route installation, ECMP balancing or IPv6 advertisements on a VLAN.

## Scoped BGP, named policy sets and operational controls

Run each campaign with the pinned Docker VS image. Wait for container cleanup
before the next run. The comparison script reads the completed private cache
and checks a fresh sanitized export against the tracked files.

```sh
set -e
for trial in routing-18 policy-controls-18
do
    plan="lab/sonic/campaign-$trial.json"
    bash lab/sonic/run.sh campaign "$plan"
    python3 lab/sonic/compare_campaign.py "$plan"
done
```

Both the [first 18 cases](../../fixtures/captures/sonic/campaigns/sonic-routing-18/manifest.json)
and the [18 follow-ups](../../fixtures/captures/sonic/campaigns/sonic-policy-controls-18/manifest.json)
matched the selected CONFIG_DB fields and types. The latter cover five named
route-map policies, three [prefix set bindings](../../docs/sonic-prefix-sets.md)
and ten [operational settings](../../docs/sonic-operational-controls.md).
Compare the [unresolved policy examples](../../docs/sonic-bgp.md) with their
declared variants. A database match cannot establish FRR policy application,
BFD liveness, control-plane policing, switch recovery, provisioning or forwarding.

## Resource and MCLAG settings

The [eight inputs](campaign-resources-8.json) produced
[eight exact CONFIG_DB readbacks](../../fixtures/captures/sonic/campaigns/sonic-resources-8/manifest.json).
Six exercise polling and the 20 non-DPU [CRM resource types](../../docs/sonic-crm.md).
Two store reciprocal [MCLAG peer configurations](../../docs/sonic-mclag.md) with
Ethernet members and PortChannels. Each peer ran independently. This
does not test a dual-chassis system, traffic, resource exhaustion or alarms.
MACsec templates remain outside this campaign.

### Compare MCLAG port definitions

The [peer checks](../../docs/sonic-mclag.md#compare-two-switches) work offline. With the pinned image cached, run both sets of twelve database checks in one guest, then use the image's model validator separately.

```sh
python -m lab.batch --sonic campaign-mclag-unique-12.json --sonic campaign-mclag-lanes-12.json
python -m lab.sonic.mclag_schema --variant unique
python -m lab.sonic.mclag_schema --variant lanes
```

The first set deliberately omits physical port lanes. All 24 database records matched. Only the [12 with lane assignments](../../fixtures/captures/sonic/mclag/schema-with-lanes.json) passed validation. The two schema runs each add six invalid inputs and run without network access or switching services. Check the individual results, since rejection is expected for some inputs.

## Warm restart and automatic diagnostics

The [14-case plan](campaign-restart-events-14.json) produced
[14 exact CONFIG_DB matches](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/manifest.json)
in the isolated SONiC VS build. Six cases cover [restart timers](../../docs/sonic-warm.md)
for teamd and swss, including a combined case with BGP. Eight cover
[diagnostic settings](../../docs/sonic-techsupport.md), including global and
per-feature controls, disabled thresholds and decimal precision.

The runner used an isolated Redis instance and the image's configuration
tools. It did not restart daemons, upgrade the image, trigger diagnostics,
read logs or core files, or verify retention and deletion behavior. Check
the available services, diagnostic data policy and operational effects on
the specific release before enabling these settings.

## Global password policy

The [nine-case plan](campaign-passwh-9.json) produced [nine matching CONFIG_DB readbacks](../../fixtures/captures/sonic/campaigns/sonic-passwh-9/manifest.json) on master.1318746-cbd805516. The probe checks storage of the global policy in an isolated Redis instance. It creates no accounts and performs no login or authorization tests. See the [field limits and remaining assumptions](../../docs/sonic-passwh.md).

## Dual-ToR link probes

The [ten-case campaign](campaign-mux-10.json) matched the expected CONFIG_DB
fields and types on VS master.1318746-cbd805516. Each input started from an
empty test database with its initialization marker restored. The
[archived readbacks](../../fixtures/captures/sonic/campaigns/sonic-mux-10/manifest.json)
cover thresholds, IPv4 and IPv6 intervals, packet-loss reporting, source
MAC choices and per-port endpoints. [Dual-ToR qualification](../../docs/sonic-mux.md)
still requires a functioning link manager, compatible physical peers and traffic.

For a live repeat use a fresh cache with the pinned image prepared as above.
Start only with the network lab idle. Wait for cleanup before comparing
the exported projections. The comparison refuses to replace an archive.

```sh
plan=lab/sonic/campaign-mux-10.json
bash lab/sonic/run.sh campaign "$plan"
python lab/sonic/compare_campaign.py "$plan"
```

Replay the captured results offline with
`python -m pytest -q tests/opennv/test_sonic_mux.py tests/opennv/test_sonic_capture.py`.

## PFC watchdog configuration

The [nine configurations](campaign-pfcwd-9.json) cover timer limits, three actions, port overrides, statistics history and two priority masks. The [readbacks](../../fixtures/captures/sonic/campaigns/sonic-pfcwd-9/manifest.json) compare only the selected CONFIG_DB fields. [Hardware validation](../../docs/sonic-pfc-watchdog.md) remains open.

Use a fresh prepared cache and verify that no other network guest is running. Wait for cleanup between campaigns.

```sh
plan=lab/sonic/campaign-pfcwd-9.json
bash lab/sonic/run.sh campaign "$plan"
python lab/sonic/compare_campaign.py "$plan"
```

Offline replay uses `python -m pytest -q tests/opennv/test_sonic_pfcwd.py tests/opennv/test_sonic_capture.py`.

## Route-map MED and policy actions

The [six-case fixed campaign](campaign-route-map-actions-6.json) uses a
separate CONFIG_DB input for each MED boundary and policy action. It checks
the canonical string values `75`, `0`, and `4294967295`, local preference
`150`, an ordered inline community list, and a combined eBGP export-policy
case. Every input declares `ROUTE_MAP_SET` and a matching
`ROUTE_MAP` statement. The row shape follows the pinned
[SONiC route-map YANG model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang).
The eBGP example uses the documented CONFIG_DB tables and fields described
in the [SONiC FRR management interface design](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md).
These cases check stored CONFIG_DB rows and values only. Policy application,
route advertisement and peer behavior require separate runtime checks.

After the pinned image is prepared and the lab is idle, run the campaign and
compare its isolated readbacks with the archived cases.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-route-map-actions-6.json
python3 lab/sonic/compare_campaign.py lab/sonic/campaign-route-map-actions-6.json
```

Run the static checks before booting a guest.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_metric_runner.py
```

## Large-community send settings

[Replay six neighbor settings and thirteen FRR syntax checks](largecomm/README.md).
The image retained all three selectors on both IPv4 and IPv6 peers in
CONFIG_DB. The separate parser accepted two invalid values and rejected the
selective deletion example. Neither test started a BGP session.

## VXLAN schema and CONFIG_DB

After verifying and loading the pinned VS artifact, run the packaged
validator in a new disposable guest from the repository root. Supply a
new private directory for the inputs and bounded results.

```sh
bash lab/sonic/run.sh vxlan-schema "$HOME/.rosetta-vxlan-validation"
```

The [case generator](vxlan_cases.py) checks the archive digest, image ID,
fixture IDs and native data. The [worker](vxlan_schema.py) loads an
independent SonicYang instance for each case, validates the tree, and
checks every supplied field on reverse translation. It never writes
the negative controls into CONFIG_DB. Treat a missing validator or a
failed model load as an infrastructure issue.

The [four companion inputs](campaign-vxlan-companions-4.json) and
[eight boundary inputs](campaign-vxlan-boundaries-8.json) use the separate
`campaign` and `export-campaign` commands with each plan path. Run each
campaign in sequence and check cleanup before starting the next guest.
The exporter expects a fresh output directory. Use a private second
argument after the plan to compare with existing published observations.
See the [results and limitations](../../docs/sonic-vxlan.md#image-schema-and-storage-comparison).

## Service policy storage and schema

The [FEATURE plan](campaign-feature-24.json) uses 24 fictional package
configurations. Use the verified VS image and a new private campaign cache
as above. Complete each step and verify the named container is absent before
starting another guest. The storage runner exits with code 1 when it finds
the two recorded scalar differences. Inspect all case statuses and confirm
cleanup before comparing the results or continuing.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-feature-24.json
docker ps -a --filter name=opennv-rosetta-lab
python lab/sonic/compare_campaign.py lab/sonic/campaign-feature-24.json
python -m lab.sonic.feature_schema
```

The [schema runner](feature_schema.py) uses a separate read-only container,
no network or host mounts, no added capabilities and half a CPU. Its fixed
input includes seven additional controls. It reads the image's installed
model with SonicYang, without touching CONFIG_DB. Compare the result with
[the recorded outcomes](../../fixtures/captures/sonic/feature-schema/trial-1/observations.json).
The [service policy notes](../../docs/sonic-feature.md) distinguish stored
field equality, YANG acceptance and package behavior.

## Physical port, bundle and VLAN MTU

Use the already verified VS image and a fresh campaign cache. Run the database
and schema checks serially. Stop if removal of the first guest fails.

```sh
set -e
plan=lab/sonic/campaign-mtu-12.json
bash lab/sonic/run.sh campaign "$plan"
python3 lab/sonic/compare_campaign.py "$plan"
python3 -m lab.sonic.mtu_schema
```

The schema process uses a read-only root filesystem, no network and half a CPU.
Compare its JSON with the [saved statuses](../../fixtures/captures/sonic/mtu-schema/trial-1/observations.json).
The six invalid controls go only to SonicYang. Read the [MTU analysis](../../docs/ethernet-mtu.md)
before interpreting a match as evidence of packet delivery.
