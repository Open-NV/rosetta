# EOS service configuration and observed state

On cEOSarm 4.35.8M, a retained transport did not guarantee a running
server. Two isolated runs changed only synthetic targets. Neither exposed a
host port or connected a management client.

| Experiment | What stayed in running configuration | What the guest reported |
| --- | --- | --- |
| [Named listeners](../fixtures/captures/eos/apis/named.cfg) | LABRPC, LABSSH and LABHTTPS had distinct ports in LAB-API. The gRPC transport also carried a standard ACL and request authorization. | NETCONF changed from disabled to enabled between samples. RESTCONF remained disabled. |
| [Change](../fixtures/captures/eos/apis/changed.cfg) and [restore](../fixtures/captures/eos/apis/restored.cfg) | Each new port appeared under the correct service. Restoration returned exactly the selected initial lines. | The first and second gNMI status samples differed after the change. The final restored state showed gRPC port 16030 and SSH port 10830. |
| [Second gRPC transport](../fixtures/captures/eos/apis/additional.cfg) | The default transport appeared alongside LABRPC. An API-level `no shutdown` returned a diagnostic and did not appear. | Two servers were reported. A single enabled value would be ambiguous. |
| [Secondary SSH and HTTPS attempts](../fixtures/captures/eos/bindings/parallel.cfg) | Both secondary names returned diagnostics before port selection. Only the first name remained under each service. The gRPC transport retained `shutdown`. | gNMI reported disabled. The [transport-level resume](../fixtures/captures/eos/bindings/resumed.cfg) removed the shutdown line and restored server status. |
| [SSL profile names](../fixtures/captures/eos/bindings/profiles.cfg) | Both gRPC and HTTPS retained the ACL and the reference to LAB-TLS. The trial deliberately supplied no certificates or profile definition. | Both reported disabled. Rosetta flags both unresolved profile names. |

## Interpretation

The [Arista OpenConfig guide](https://aristanetworks.github.io/openmgmt/configuration/openconfig/)
describes named gRPC transports, standard ACLs, SSL profiles and request
authorization. Check the [NETCONF](https://aristanetworks.github.io/openmgmt/configuration/netconf/)
and [RESTCONF](https://aristanetworks.github.io/openmgmt/configuration/restconf/)
examples separately. The observations place the VRF under the transport.
An API-level VRF remains outside this projection. An SSH access policy has
its own management context.

The historical `eos-gnmi-enabled` field records the API header.
The nested `enabled` field preserves explicit API-level syntax from earlier
fixtures and triggers a release review. A single unqualified default
transport retains its original representation. Other transports use a
name-keyed list. An omitted shutdown command, a configured shutdown and an
explicit resume are distinct inputs. A running configuration may omit a
resume command. Never infer service readiness from any of these fields.

## Replay

The probe uses a fixed command plan and discards unknown console text.
The [first report](../fixtures/captures/eos/apis/observations.json) and
[second report](../fixtures/captures/eos/bindings/observations.json)
contain command results, configuration path indices and bounded status
fields. A diagnostic records a command position only. Each snapshot uses
the actual configuration indentation to bind children. Exported text uses
three spaces per level. The replay checks duplicate and unexpected counts,
both samples, the exact command positions, reference resolution and typed
round trips for each phase.

```sh
python -m pytest tests/opennv/test_eos_api_probe.py tests/opennv/test_eos_api_observations.py \
  tests/opennv/test_eos_bindings_observations.py tests/opennv/test_eos_api_transports.py
```

With the verified [local image](../lab/eos/README.md), use
`bash lab/eos/run.sh apis` and `bash lab/eos/run.sh bindings` in sequence.
Use a fresh private capture directory for each run and confirm guest removal
between runs. The setup leaves authentication, permitted and denied RPCs,
TLS verification, client reachability, restart persistence and model support
for an authorized integration lab.
