# Can a router save the configuration and still lose its time service?

**Yes.** A virtual VyOS router saved two Ethernet timestamp settings that left its time service, chrony, unable to answer a local status request. Removing each setting restored the service. Rosetta now flags these settings for a service check, even when it can read and write every line.

## Move a time server pool from VyOS to SONiC

The [VyOS example](../examples/vyos-ntp-pool.set) identifies a group of time servers by a DNS name. The name is synthetic.

```text
set service ntp server pool.example.org pool
```

With Rosetta installed, run these commands from the checkout.

```sh
rosetta parse vyos examples/vyos-ntp-pool.set --openconfig > pool.json
rosetta translate sonic pool.json --openconfig
```

The OpenConfig server entry in `pool.json` keeps the pool designation.

```json
{
  "address": "pool.example.org",
  "config": {
    "address": "pool.example.org",
    "port": 123,
    "association-type": "POOL"
  }
}
```

The SONiC output matches the [row read back from the virtual switch](../fixtures/captures/sonic/campaigns/sonic-ntp-8/sonic-ntp-portable-pool.json).

```json
{
  "NTP_SERVER": {
    "pool.example.org": {
      "association_type": "pool"
    }
  }
}
```

All [eight SONiC examples](../fixtures/captures/sonic/campaigns/sonic-ntp-8/manifest.json) matched the database. Six also went through OpenConfig and back. Rosetta stopped the other two conversions because one included a per-server disable setting and the other included trust and address overrides. Keep the native model when you need those fields. Database storage leaves DNS resolution, synchronization and restart behavior untested.

## Which settings can move through OpenConfig?

| Setting | Tested conversion profiles |
| --- | --- |
| NTP server by IP address on UDP 123 | All eight platforms |
| DNS name and named pool | VyOS and SONiC |
| Preferred numeric source | All except SONiC |
| Explicit version on a numeric source | IOS, both IOS XE modes, NX-OS, IOS XR and SONiC |
| Explicit initial burst on or off | SONiC |

Rosetta checks the target before writing the output. For example, a pool with an explicit burst setting needs review before conversion to VyOS. Omitting an option keeps it absent. The target can still apply a different default.

The [VyOS model](../opennv_rosetta/yang/opennv-rosetta.yang) also keeps poll bounds, presend, interleaved mode, F323, Network Time Security, excluded sources, NTP over PTP, local stratum, leap policy, allowed clients, source and listening addresses, interfaces, routing table and timestamp filters. The [reference checker](../opennv_rosetta/references.py) can check interface membership and source-address assignments in a complete configuration. A partial snippet may depend on an interface defined elsewhere.

## What happened on the router?

We used a signed VyOS rolling 2026.12.24-0014 live image with a virtual Ethernet port. The [first trial](../fixtures/captures/vyos/ntp-review/settings.json) checked the saved configuration twice after each of ten changes. It also recorded selected chrony settings and whether the service was active.

| Change | Result |
| --- | --- |
| Request PTP transport on a server before enabling it globally | VyOS rejected the change and retained the original settings. |
| Set the transport port and server options, then add a pool, an NTS server, IPv6, client ranges and loopback bindings | The router retained the settings. The port command appeared without a separate parent command. Chrony stayed active. |
| Request timestamps on `eth0`, then set `receive-filter none` | Both configurations were saved. Chrony stopped reporting as active. |
| Request the PTP, NTP or all-packets receive filter | The virtual router reported a hardware limitation. The earlier settings remained in place. |

On a [fresh boot](../fixtures/captures/vyos/ntp-review/recovery.json), we made one change at a time, asked chrony for its status twice and removed the change before trying the next one.

| Timestamp setting | Both checks after applying it | Both checks after removal |
| --- | --- | --- |
| `interface eth0` | No reply. The service was restarting after an error. | Responding |
| `interface eth0 receive-filter none` | No reply. Chrony still had a hardware timestamp directive. | Responding |
| `interface all` | Responding | Responding |

The guest reported an exit code while restarting. The collected diagnostics did not establish a specific driver failure. A response from chrony confirms that the process answers local requests. It cannot establish whether the clock is synchronized or the network card timestamped any packets.

**Before deploying**, repeat the service check on the exact router and OS release, verify a selected upstream and measure clock offset under traffic. Test NIC timestamp capability on the intended hardware. NTP carried over PTP has separate requirements from a standalone PTP clock or SyncE.

## Repeat the checks

For parser changes, replay the saved NTP examples across all platforms without booting a guest.

```sh
python -m tools.replay_snippets --feature NTP --jobs 4
```

The 86 saved examples took 1.1 seconds on our test machine. One used the separate IOS XR commit check. To compare with a live run, we scheduled `ntp-recovery` alongside the SONiC campaign. All eight SONiC cases finished in 42.4 seconds while VyOS booted. The combined run finished in 370.9 seconds, including the service outages and recovery checks.

For live checks, prepare the [VyOS](../lab/vyos/README.md) and [SONiC](../lab/sonic/README.md) images first. Run each command separately. Add `--plan` to preview the groups and memory budget without starting a guest.

```sh
python -m lab.batch --vyos ntp-review --sonic campaign-ntp-8.json
python -m lab.batch --vyos ntp-recovery
```

The scheduler can run both systems together when capacity allows. Each guest has a private network and a 3 GiB memory limit. The first VyOS boot runs all ten changes. The second starts clean to isolate each failure. Each matching VyOS stage counts once, including expected rejections and service outages. Compare the service observations before treating a matching run as safe to deploy.

The [settings input](../lab/vyos/ntp_review/candidate.set), [recovery input](../lab/vyos/ntp_recovery/candidate.set) and [run records](../fixtures/captures/vyos/ntp-review/provenance.json) identify exactly what was exercised. To export a new run locally, use `python -m lab.vyos.ntp_review.report settings PATH/TO/vyos/captures/observed.tsv` or substitute `recovery`. Review the selected fields before sharing. Keep raw logs, credentials and OS images private.

## References and assumptions

- The [VyOS NTP guide](https://docs.vyos.io/en/rolling/configuration/service/ntp.html) and [pinned command definitions](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/service_ntp.xml.in) informed the [synthetic VyOS examples](../fixtures/research/vyos.json).
- The [VyOS validation code](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/service_ntp.py#L65-L163) and [chrony template](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/data/templates/chrony/chrony.conf.j2#L34-L100) explain the interface checks and defaults. The template supplies polling exponents 6 and 10. Rosetta flags a lone bound that conflicts with the other default.
- The [SONiC NTP model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang#L166-L216) informed the [database examples](../fixtures/research/sonic.json). Each example includes its assumptions.
