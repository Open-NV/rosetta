# VyOS Ethernet edge services

The [nine commands](candidate.set) configure a synthetic Ethernet interface, a single OSPFv2 network with explicit cost and timers, and a restricted DNS forwarder. The server has no external path to the upstream documentation address. The examples use the VyOS guides for [OSPF](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) and [DNS forwarding](https://docs.vyos.io/en/rolling/configuration/service/dns.html). Validate effective listener access, peer timers and actual routing on the intended release.

From the checkout run the offline checks first.

```sh
PYTHONPATH=. .venv/bin/python lab/vyos/validate-extra.py lab/vyos/edge-services/candidate.set
.venv/bin/python -m pytest -q tests/opennv/test_vyos_edge_services_campaign.py
```

With a free lab slot use `./lab/vyos/run.sh edge-services` from an interactive terminal. The [VyOS runner](../README.md) verifies the signed rolling ISO, starts one guest, compares the original Ethernet identity, checks all nine statements after commit and shuts the guest down. It retains only the checked subset in candidate order and release metadata. A readback leaves DNS resolution, client ACL behavior, OSPF adjacency, convergence and persistence open.
