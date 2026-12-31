# When did SONiC install the redirect rules?

The virtual switch saved the same IPv4 and IPv6 rules in all five neighbor steps. Only the first two steps lacked entries in the simulated switch. A later step kept both entries after the neighbors disappeared. Checking only the configuration or only the rule status would miss a failure.

[Inputs](cases.json) · [Links down](../../../fixtures/captures/sonic/acl-redirect/unlinked.json) · [Links up](../../../fixtures/captures/sonic/acl-redirect/linked.json) · [Check a saved observation with Rosetta](../../../docs/sonic-redirect.md#check-a-saved-observation)

| Step on the linked switch | Neighbors in the application database | Status for both rules | Simulated entries |
|---|---|---|---:|
| Save rules before adding neighbors | Absent | Inactive | 0 |
| Add neighbors and observe after four seconds | Present | Inactive | 0 |
| Remove and reapply the rules in the lab | Present | Active | 2 |
| Remove the neighbors and observe after three seconds | Absent | Active | 2 |
| Restore the neighbors | Present | Active | 2 |

These are timed observations. We did not measure how long either condition would persist. Removing a production ACL could interrupt service or expose traffic. Review the current state and plan a controlled change before trying a remedy.

## Link failure and recovery

In both trials we ran the image’s Redis server, configuration services, `orchagent` and `syncd`. We used the native CONFIG_DB connector to write the same [policies](cases.json). The first trial used dummy ports with TAP disabled. Both group rules stayed inactive even with four neighbor entries. The second trial used private virtual Ethernet pairs and TAP interfaces. With the links up the simulated switch installed both groups.

| Linked trial | IPv4 group members | IPv6 group members | Rule status |
|---|---|---|---|
| Both links up | Ethernet4 and Ethernet8 | Ethernet4 and Ethernet8 | Active |
| Ethernet4 down | Ethernet8 | Ethernet8 | Active |
| Ethernet4 restored | Ethernet4 and Ethernet8 | Ethernet4 and Ethernet8 | Active |

The [replay tests](../../../tests/opennv/test_sonic_acl_install.py) follow the ingress port through the ACL group, table, rule and redirect target to each outgoing port. They check prefix masks, both IPv6 protocol spellings, TCP destination 443, the lower priority drop and UDP ports 5000–5010. They also check that removal cleared the test entries, bindings and tables.

These trials used the Force10-S6000 virtual profile on SONiC VS `master.1318746-cbd805516`. As in the [upstream virtual switch tests](https://github.com/sonic-net/sonic-swss/blob/master/tests/README.md), ASIC_DB contains simulated switch objects. Neither trial tested packet delivery or a physical ASIC. The linked run also logged a missing version argument during container startup and an unavailable reboot backend. The ACL processes continued to handle changes. Full system startup and restart remain unverified.

## Replay or reproduce

From the repository root, the offline check uses the saved evidence and starts no guest.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_acl_install.py
```

For a live run, use the [pinned image](../README.md#artifact-and-image-provenance) already loaded into Docker. Stop other network OS labs first. Each command requires a fresh output directory, starts one network-isolated guest and removes it before returning. The guest has one CPU, 3 GiB of memory and NET_ADMIN for its private links. Linked mode also gives it read and write access to the Docker engine’s `/dev/net/tun` device. Neither mode uses host network interfaces, published ports, host directories or privileged mode.

```sh
.venv/bin/python -m lab.sonic.acl_redirect.run ../sonic-acl-down
.venv/bin/python -m lab.sonic.acl_redirect.run ../sonic-acl-up --linked
```

Keep the new `trial.json` files private until reviewed. Object identifiers can change between boots. Compare the paths and the observed states. The [first revision of the runner](https://github.com/Open-NV/rosetta/tree/ee60a0f7f5f4532fe3ea6a81ea5828bc11f3aa72/lab/sonic/acl_redirect) produced the unlinked capture. The linked capture includes the updated runner hashes.
