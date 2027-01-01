# Reproduce the SONiC DHCP client tests

Run from the repository root in the [development environment](../../../docs/project-guide.md#try-it-offline).
The [network results](../../../docs/sonic-dhcp.md#what-reached-the-clients) cover
the pinned SONiC generator and a separate Debian Kea 2.2.0 server.

## Fast replay

```sh
python -m pytest -q tests/opennv/test_sonic_dhcp_leases.py
```

This runs offline. It compares the saved input, the switch's database readback,
the output of Rosetta, the packaged schema result and the DHCP messages for
each configuration. The [expected replies](expectations.py) specify the
address sequence observed for this fixed allocator. Other builds may select
a different free address. Review any such difference before updating the test.

## Run the lab

First cache the [SONiC VS image](../README.md) identified in
[the campaign](../campaign-dhcp-lease-16.json). The first two commands below
create a new private directory and download four pinned upstream files plus
Debian packages. The package downloader has Internet access with no switch
services. APT checks the signed repository metadata. The [runner](run.py)
checks the source hashes, the [seven package hashes](packages.json) and the
option catalog before launching an isolated guest. If Debian replaces a
package, recover the recorded version from a trusted archive or review and
requalify the new inputs.

```sh
work=$(mktemp -d)
bash lab/sonic/leases/prepare.sh "$work/source"
python -m lab.sonic.leases.run "$work/source" "$work/result"
```

The last command runs the schema check and the lease test. Repeat it with
a new output directory to reuse the verified cache. It exits nonzero on
missing measurements or a change in the expected packets or lease records.
The two saved reports are [lease-schema.json](../../../fixtures/captures/sonic/dhcp/lease-schema.json)
and [leases.json](../../../fixtures/captures/sonic/dhcp/leases.json).
To repeat only storage checks, run the following from the same checkout.

```sh
python -m lab.batch --sonic campaign-dhcp-yang-20.json --sonic campaign-dhcp-lease-16.json
```

## What happens inside the lab

The unmodified guest validates all 36 outputs with SonicYang. In a second
guest the launcher extracts the Kea binaries and libraries into a disposable
filesystem. This guest has no network connection, published ports or host
mounts. It has one CPU and 1 GiB of RAM. Linux network administration, raw
packet access and low port binding are enabled only inside the guest.

The [probe](probe.py) builds an Ethernet pair with a synthetic relay on
one end. Rosetta converts each original configuration to structured data and
back before the generator reads those tables. The connector supplies a
synthetic hostname of `switch0`. The pinned SONiC generator loads the
[catalog](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-dhcp-utilities/dhcp_utilities/dhcpservd/dhcp_option.csv)
and [Kea template](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/dockers/docker-dhcp-server/kea-dhcp4.conf.j2).
It generates the server configuration for each case. The lease notification
hook calls `/bin/true` so no update reaches a switch database.

Each case starts a fresh server and lease file in the same guest. The
probe sends relayed discoveries and requests, then tests a relayed request
with an existing client address. For a negative result it sends a second
discovery and checks the server's received and sent counts. For a release it
checks the zero lifetime in the lease file and the change in lease owner.
Reports contain option values for synthetic clients, counts and hashes.
No raw packet capture, switch identity or operating system image is committed.
