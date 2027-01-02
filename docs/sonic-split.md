# Read a SONiC switch and its routing files together

Use this workflow when a switch has a separate FRR file for each routing service. Rosetta keeps the switch database and those files separate in one JSON document. You can change one routing setting, check that it still refers to the correct interface and print one updated file.

SONiC's [device metadata model](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-device_metadata.yang#L75-L82) calls this mode `split`. Its [routing container startup script](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/dockers/docker-fpm-frr/docker_init.sh#L93-L102) treats an integrated `frr.conf` differently. Check how your image actually starts each service. The [virtual switch restart trial](../lab/sonic/split/startup/README.md) records the difference between saving a file and activating it.

## Try the example

The [sample directory](../examples/sonic-split/) contains a two-port switch and seven routing files for testing. Select the protocols your network uses. Running all seven together is a lab exercise.

```sh
work=$(mktemp -d)
rosetta parse-sonic-split examples/sonic-split > "$work/switch.json"
rosetta translate-sonic-split "$work/switch.json" --file bgpd.conf
```

The BGP file includes these IPv4 and IPv6 settings.

```text
router bgp 64512
 bgp router-id 192.0.2.2
 no bgp default ipv4-unicast
 neighbor 192.0.2.1 remote-as 64513
 neighbor 2001:db8:12::1 remote-as 64513
 address-family ipv4 unicast
  neighbor 192.0.2.1 activate
  network 203.0.113.0/24
 exit-address-family
 address-family ipv6 unicast
  neighbor 2001:db8:12::1 activate
  network 2001:db8:34::/64
 exit-address-family
exit
```

Each family has its own `activate` and `network` lists. Rosetta checks peer references and requires canonical prefixes from that address family. With [explicit FRR family activation](https://docs.frrouting.org/en/stable-10.7/bgp.html), the neighbor address and the route being advertised can use different families. Check next hops, filters and route availability on the switch. A network statement alone cannot establish that a peer received a route.

## Change one setting in Python

```python
from pathlib import Path
from opennv_rosetta import sonic_split

files = sonic_split.read_directory(Path("examples/sonic-split"))
models = sonic_split.parse(files)
ospf = models["ospf6d.conf"]["opennv-sonic-frr-routing:routing-config"]
link = next(row for row in ospf["ospf6-interface"] if row["name"] == "Ethernet0")
link["cost"] = 45
print(sonic_split.render(models)["ospf6d.conf"])
```

Omit `--file` in the CLI to print a JSON object with each native file as a string. All conversions run offline. None writes a live device or replaces a file.

## Which files to include

Copy the relevant settings into a new directory. Include `config_db.json` and at least one routing file from this table. Keep every file in the directory at the same level. Use regular files of at most 64 KiB each. The directory reader rejects symbolic links and unknown file names to prevent silently skipping configuration.

| File | Example contents |
|---|---|
| [config_db.json](../examples/sonic-split/config_db.json) | Routing mode, interface status and addresses for both families |
| [bgpd.conf](../examples/sonic-split/bgpd.conf) | Local and remote AS numbers, router ID, explicit families, advertised prefixes |
| [ospfd.conf](../examples/sonic-split/ospfd.conf) | IPv4 areas, costs, maximum paths, passive port |
| [ospf6d.conf](../examples/sonic-split/ospf6d.conf) | IPv6 areas, cost, timers, point-to-point and passive ports |
| [isisd.conf](../examples/sonic-split/isisd.conf) | Level 2 process, NET, IPv4 and IPv6 circuits and metric |
| [eigrpd.conf](../examples/sonic-split/eigrpd.conf) | Autonomous system, router ID and two IPv4 networks |
| [ripd.conf](../examples/sonic-split/ripd.conf) | RIPv2 partner, passive interface and directional prefix lists |
| [ripngd.conf](../examples/sonic-split/ripngd.conf) | RIPng partner and separate IPv6 prefix lists |

Use the exact interface names from the switch. The sample profile requires `docker_routing_config_mode` set to `split`, and rejects a competing management framework or CONFIG_DB settings for the same routing process. It checks named Ethernet interfaces against the database, including disabled ports and subinterface parents. An interface may be configured correctly and still be down. A network selector or a BGP peer address can span routed hops, so this check cannot infer the path.

For a single combined routing file, see [the FRR commands](frr-split.md) for supported sections. Do not rename an integrated file to a daemon file. Preserve all other switch configuration outside this scoped conversion.

## Limit what a BGP neighbor can send and receive

The [two-port example](../examples/sonic-split-filters/bgpd.conf) has separate inbound and outbound filters for IPv4 and IPv6. Read and regenerate the file locally.

```sh
work=$(mktemp -d)
rosetta parse-sonic-split examples/sonic-split-filters > "$work/router.json"
rosetta translate-sonic-split "$work/router.json" --file bgpd.conf > "$work/bgpd.conf"
diff -u examples/sonic-split-filters/bgpd.conf "$work/bgpd.conf"
```

| Direction | IPv4 | IPv6 |
|---|---|---|
| Accept from the peer | `198.51.100.0/25` | `2001:db8:56::/64` |
| Reject from the peer | `198.51.100.128/25` | `2001:db8:57::/64` |
| Advertise to the peer | `203.0.113.0/24` | `2001:db8:34::/64` |
| Keep local | `192.0.2.0/30` | `2001:db8:12::/64` |

Rosetta keeps the [FRR prefix lists](https://docs.frrouting.org/en/stable-10.7/filter.html) in the BGP file and attaches each list to an explicitly activated neighbor in one unicast address family. Use numbered entries. The first matching sequence decides. An exact prefix has no length range. Use `ge` and `le` to match longer prefixes. Rosetta expands `any` to the full range for that family. A missing list, conflicting direction or duplicate sequence stops conversion.

Check both directions on the target. A connected [BGP session](https://docs.frrouting.org/en/stable-10.7/bgp.html#require-policy-on-ebgp) can exchange zero routes when policy is missing.

## Check after a restart

Use three directories with the same set of reviewed files. Keep the intended files in `planned`, the files read from disk after restart in `saved`, and the corresponding active settings in `active`. For active settings, include the relevant CONFIG_DB rows and separate the matching sections of `show running-config` by routing service. Include unexpected settings within that scope. Capture the single output line from `vtysh -c 'show daemons'` in `daemons.txt` outside those directories. Collect all observations from the same boot.

```sh
rosetta check-sonic-split planned --startup saved --running active --daemons daemons.txt
```

The report shows each file as matched, different, missing, empty or unsupported. It checks that Zebra, the management daemon and each requested routing service respond. The report omits addresses, policies and raw device text. Exit status 0 means all comparisons passed, 1 means a difference or missing evidence, and 2 means invalid input. Separately verify neighbor state, installed paths and traffic, including after withdrawals.

### Catch an established neighbor that is blocking routes

Save `vtysh -c 'show bgp neighbors json'` on the same switch and from the same boot. Keep that file private. It can contain sensitive details. Include it in the comparison.

```sh
rosetta check-sonic-split planned --startup saved --running active \
  --daemons daemons.txt --neighbors neighbors.json
```

For each explicitly activated unicast neighbor, Rosetta checks the remote AS, the session state and the address family. A missing policy warning from FRR fails the check even if the two routers are connected. The report totals configured and established peers and accepted and sent prefixes by family. Counts are summed over peers. A prefix received from two peers counts twice.

Zero prefixes can be intentional. Verify the expected routes and packet path separately. Without `--neighbors`, the command checks configuration and responding services only. When BGP and RIP files define a prefix list with the same name and address family, their entries must agree.

See the [virtual switch experiment](../lab/sonic/split/startup/README.md#test-external-bgp-after-a-restart) for the route and packet evidence.
