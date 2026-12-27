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

The current offline plan adds a routed `Ethernet2` baseline followed by separate IPv4 and IPv6 ACL attachment cases, so either family can be diagnosed independently of the SVI. These cases verify CLI acceptance and exact configuration readback only. Check traffic enforcement separately. The helper in `.lab-cache/eos16-report.py` validates a report against all 16 exact case plans.
