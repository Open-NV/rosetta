# SONiC management services

[Configure outbound telemetry](sonic-dialout.md) covers the client side, collector selection, TLS references and high-frequency counters.

Rosetta projects a subset of community SONiC CONFIG_DB into the
`sonic-management` container. Absent rows and absent fields stay absent.
Rosetta requires string scalar values in CONFIG_DB, including lowercase
boolean values and decimal integers. In the model, ports are numbers and
the comma-separated SSH port string becomes an ordered list.

| Native row | Fields modeled | Upstream schema |
|---|---|---|
| `MGMT_VRF_CONFIG / vrf_global` | Explicit enablement | [Management VRF][vrf] |
| `SSH_SERVER / POLICIES` | Listener ports, retries, timeouts, maximum sessions, root access and password policy | [SSH][ssh] |
| `GNMI / gnmi`, `TELEMETRY / gnmi` | Listener port and VRF, authentication options, logging, CRL settings and save-on-set | [gNMI][gnmi] and [telemetry][telemetry] |
| `RESTAPI / config` | Client authentication, insecure mode and log level | [REST API][rest] |
| `certs` in those three services | Paths to the CA, server certificate and server key | Service schemas above |

The schemas are pinned separately from the tested VS image. A gNMI or
telemetry listener requesting `mgmt` with an explicitly disabled management
VRF fails validation. An absent VRF declaration leaves a prerequisite for
review in a partial configuration. Device checks also flag access risks and
certificate references. The parser can retain older paths such as the
`.pem` and `.crt` values in `sonic-more-telemetry-tls-file-references`.
The review flag for these extensions calls out disagreement with the
pinned telemetry schema. No file content is read or generated.

The [nine test cases](../lab/sonic/campaign-management-9.json) cover
disabled and enabled VRF state, SSH limits and boundary values, gNMI
management and persistence settings, telemetry and REST certificate paths.
The [VS results](../fixtures/captures/sonic/campaigns/sonic-management-9/manifest.json)
establish that the supplied rows survived CONFIG_DB readback. A daemon may
reject a stored value. Before deployment verify file ownership, service
startup, listener isolation, authentication, telemetry responses and saved
configuration after a controlled restart on the exact release.

[vrf]: https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mgmt_vrf.yang
[ssh]: https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ssh-server.yang
[gnmi]: https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-gnmi.yang
[telemetry]: https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-telemetry.yang
[rest]: https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-restapi.yang
