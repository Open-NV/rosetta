# C8000V DHCP and RPKI configuration check

The C8000V server mode checks a small IOS XE autonomous DHCPv4 pool and one BGP RPKI cache configuration. It applies the DHCP scope first, confirms its running configuration, and saves that filtered checkpoint before attempting the RPKI command. The final capture is accepted only when the same DHCP scope and one RPKI cache endpoint both appear in the scoped readback.

The synthetic server LAN uses GigabitEthernet2 with 198.51.100.1/24. Its DHCP pool uses 198.51.100.0/24 with an explicit exclusion for 198.51.100.1 through 198.51.100.20, default router 198.51.100.1, two DNS addresses, DHCP option 150, and an eight-hour lease. The RPKI endpoint is 192.0.2.200 on TCP port 3323 with a 600-second refresh interval.

The command forms follow Cisco’s [IOS XE 17 DHCP Server guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_config-dhcp-server-xe.html), [IOS XE 17.18 provisioning guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/configuration/1718/b-1718-programmability-cg/Provisioning.html), and [IOS XE 17 BGP Origin AS Validation guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-origin-as-0.html).

## Running the mode

The existing C8000V lab setup owns image verification, the isolated container, resource limits, and guest cleanup. After those local prerequisites are met and a lab slot is explicitly available, use the normal build command and start the DHCP/RPKI mode:

~~~sh
source .venv/bin/activate   # python3 must have Rosetta's dependencies
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh servers
~~~

The mode stores only filtered synthetic command/readback evidence and a fixed status category in the external capture directory. It keeps the DHCP checkpoint when RPKI configuration is rejected. The shared boot routine suppresses console output. The verifier accepts one- or three-space pool indentation and reordered target blocks. It checks all required children within their original parents, preserves observed order, and compares the parsed and re-rendered models. No unfiltered running configuration is saved.

## Scope

The configured RPKI address is from documentation-only address space, and the lab adapters are isolated. The check covers prompt responses and running configuration. It does not save startup state or reboot the device. This lab does not reach an RPKI cache, load validated prefix records, or test origin policy. The IOS XE DHCP configuration check also does not serve client traffic or test lease allocation.

## Local IOS XE 17.18.5 trials

[Trial 12](../fixtures/captures/iosxe/c8000v-trial-12/) matched the ten expected lines in the DHCP checkpoint. The RPKI command returned to BGP configuration. The combined readback ended early in the verifier with `final-incomplete-target-pool`. Neither removal of the pool nor an explicit RPKI rejection can be inferred. The archive retains the planned inputs, the verified checkpoint and the bounded failure status.

The subsequent Docker runner allows 20 seconds after leaving configuration mode before requesting each readback. This is a test of whether console timing affects the observation. The cause of the incomplete sample is unknown. The same strict command, block and full-response checks still apply. A diagnostic interleaved into a target block must stop the readback.

[Trial 13](../fixtures/captures/iosxe/c8000v-trial-13/) repeated the same inputs with the settling period. The initial ten-line DHCP and LAN checkpoint was byte-for-byte identical to trial 12. The verifier stopped during the subsequent combined readback with `final-incomplete-ethernet-lan`. The delay did not produce a complete final observation. The cause remains unresolved. This does not demonstrate removal of interface settings or rejection of the cache command. No cache connection or DHCP lease was measured.

[Trial 14](../fixtures/captures/iosxe/c8000v-trial-14/result.json) returned the
same ten DHCP and LAN lines. Its first BGP-only checkpoint did not match.
The later [combined readback](../fixtures/captures/iosxe/c8000v-trial-14/final-readback.cfg)
matched all twelve selected lines, including AS 64512 and the TCP cache
at `192.0.2.200`, port 3323, refresh 600. The verifier stored both results
independently. The reason for the early mismatch is unknown. The guest
used isolated interfaces and stopped after the trial. The lab did not check
cache sessions, route validation, client leases, port forwarding or persistence.

## Independent cache checkpoint

After an accepted cache command and a validated DHCP baseline, the server runner now asks for the BGP section with `show running-config | section router bgp`. The [Cisco IOS XE 17 routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=1085) illustrates this output filter. The runner requires the exact BGP process and one exact cache child. The optional default neighbor logging statement is recognized. Extra commands, mismatched ports or refresh intervals, a prematurely ended parent and duplicate rows invalidate the checkpoint.

A returned prompt with a mismatched section records a fixed status and still allows the independent combined readback. A timed-out serial exchange stops the test. Replaying a successful checkpoint requires `python -m lab.c8000v.replay_servers PATH --rpki-checkpoint`. The separate status file uses `--checkpoint-status`. The final projection still requires the entire original DHCP, Ethernet and BGP subset. These three observations answer different questions and should be reported separately.

## Preparing a regression archive

After the guest stops, use the exact reviewed revision of the runner and a new trial number. The command below assumes a fresh checkout of the runner revision and a private capture directory from that run.

```sh
python -m tools.archive_xe_servers "$ROSETTA_CACHE_DIR/captures" 14 --runner-commit "$(git rev-parse HEAD)"
```

Choose an unused number starting at 14. The tool checks the fixed status categories, independent cache result, verified projections and tracked runner revision. It requires a verified initial DHCP checkpoint and does not overwrite prior trials. It also ignores unrelated files such as the console log. It cannot attest to the origin of a capture. Independently confirm the pinned image and release, isolated run, recorded date and revision. Inspect the proposed files before adding them to source control.
