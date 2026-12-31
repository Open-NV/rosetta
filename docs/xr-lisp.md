# LISP on Cisco ASR 9000 routers

**Checked offline only.** Rosetta reads selected IOS XR settings that tell a router where to send traffic for a customer network and which tunnel sources to accept. We have no IOS XR readback or forwarding result for these examples.

## Keep the same customer prefix in two routing tables

Two customers use the same addresses. BLUE needs to reach `192.0.2.8` and RED needs to reach `192.0.2.9`. The routing table and instance number tell the two networks apart.

```text
router lisp
 eid-table vrf BLUE instance-id 201
  address-family ipv4 unicast
   itr map-resolver 192.0.2.53
   itr
   database-mapping 203.0.113.0/24 192.0.2.8 priority 1 weight 100
  !
 !
 eid-table vrf RED instance-id 202
  address-family ipv4 unicast
   itr map-resolver 192.0.2.54
   itr
   database-mapping 203.0.113.0/24 192.0.2.9 priority 1 weight 100
  !
 !
!
```

Save the fragment as `sites.cfg`. These commands work offline in an [installed checkout](../README.md#try-it-with-python-311-or-newer).

```sh
.venv/bin/rosetta parse iosxr sites.cfg > sites.json
.venv/bin/rosetta translate iosxr sites.json > restored.cfg
diff -u sites.cfg restored.cfg
```

The comparison should be empty. In `sites.json`, each entry under `xr-lisp → lisp-eid-table` keeps its own resolver and mapping. This uses the OpenNV model. Rosetta stops a conversion to another platform or an automatic merge of two different LISP configurations.

The [saved examples](../fixtures/research/iosxr.json) include this case as `iosxr-lisp-overlapping-tenants`. We combined two instances of Cisco’s documented pattern to check for a common translation error. The example assumes both routing tables already exist. It omits credentials and registration. Do not deploy the fragment.

## What the examples cover

| Setting | What Rosetta preserves |
|---|---|
| Proxy tunnel routers | IPv4 and IPv6 endpoint families, an IPv4 ingress source, egress enablement and the resolver address for each family |
| Endpoint tables | The default table or a named VRF, the instance number and the tunnel roles within that table |
| IPv4 mappings | Local prefix, tunnel address, priority and weight, plus remote prefixes that trigger a lookup |
| Source filtering | A named set of addresses and the table using it to check incoming packets |
| Map server membership | Distribution and the difference between adding to a discovered list and replacing it. Replacement can remove valid peers. |

The [ASR 9000 command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/lisp-commands.html) describes the proxy forms and instance range. The [IOS XR 26.1.x through 26.4.x guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-data-plane-security.html) shows per-table mappings, filters and map server settings. Cisco excludes IPv6 routing locators and LISP data plane security on High Density 100GE Ethernet cards.

Rosetta flags missing VRFs, locator sets and resolvers for review. Registration keys, weighted locator sets, IPv6 database entries, fabric policy groups and session reset commands are outside this model. For IOS, standalone IOS XE and Nexus 7000, see [LISP ingress settings](lisp-itr.md).

## How to help verify these settings

1. On an authorized lab image, check which commands the release accepts and retains after commit. Record the exact image, card model and any defaults the router omits. XRv and XRd support for these commands remains open.
2. On supported hardware with peers, verify registration and resolver replies for both customers. Confirm each reaches only its own destination. Check that the filter admits a listed source and drops an unlisted one. Repeat after a membership change and rollback.
3. [Contribute a small sanitized example](../CONTRIBUTING.md#share-a-production-example) with the observed result. Remove all keys, customer details and real addresses before sharing.
