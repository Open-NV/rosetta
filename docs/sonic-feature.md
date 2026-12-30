# SONiC application startup policy

Rosetta models the `FEATURE` row for an externally provisioned service.
The [application extension design](https://github.com/sonic-net/SONiC/blob/master/doc/sonic-application-extension/sonic-application-extention-hld.md)
describes how the package manifest supplies service units and lifecycle
scripts. Installing an image, managing resources, wiring interfaces and
starting a workload remain outside this profile.

## What the image showed

The installed `sonic-feature.yang` on SONiC VS `master.1318746-cbd805516`
matched both the [build source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-feature.yang)
and [indexed schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-feature.yang)
by SHA-256. The [storage trial](../fixtures/captures/sonic/feature-schema/storage-24/provenance.json)
ran before the separate [SonicYang trial](../fixtures/captures/sonic/feature-schema/trial-1/provenance.json).
Both used fictional service names. Neither installed a package.

| Input | CONFIG_DB observation | Installed model | Rosetta |
|---|---|---|---|
| 22 policy fragments with string values | All supplied fields matched | Matched after load and validation | Preserve strings and explicit omissions |
| Two JSON booleans in `has_global_scope` | Returned strings `"True"` and `"False"` | Two field projection mismatches | Keep the input type and report a difference |
| Two corresponding string controls | Exact matches in the global and ASIC cases | Both matched | Preserve spelling |
| Unknown owner, invalid readiness flag, unknown fallback leaf or 33-character name | No write attempted | Four load rejections | Reject |
| Undocumented state `other` | No write attempted | Accepted as a string | Reject |

The controls in the last three rows were separate schema inputs. The two
string controls repeat inputs from the 22 exact storage matches. See the
[24 database comparisons](../fixtures/captures/sonic/campaigns/sonic-feature-24/manifest.json)
and [31 installed-model outcomes](../fixtures/captures/sonic/feature-schema/trial-1/observations.json).
A database match only demonstrates storage of those fields.

## Operator checks

The [build template](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/files/build_templates/init_cfg.json.j2)
can emit an unquoted global scope flag. The [configuration samples](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-config-engine/config_samples.py)
also use title-case strings. The [boolean type](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-templates/sonic-types.yang.j2)
recognizes upper- and lower-case initials. The adapter accepts only a
conservative service identifier subset and never fills defaults. A flag for
memory alerting or syslog support supplies no resource limits.

1. Match the installed package, release, dependencies and rollback plan.
   Check that local startup, service timers and restart policy are allowed.
   Treat image-defined fixed states as observations.
2. Verify the unit files for global, per-ASIC and per-DPU instances. Check
   each requested instance separately, including after reboot.
3. For [Kubernetes ownership](https://github.com/sonic-net/SONiC/blob/master/doc/kubernetes/Kubernetes-support.md),
   inspect the deployment manifest, image availability, controller reachability
   and fallback behavior. This model carries the owner field only.
4. Compare service readiness, logging capabilities and alerts in an isolated
   deployment. A matching startup fragment never clears the review gate.
   Replacing an existing policy through a partial merge is refused.

See the [lab instructions](../lab/sonic/README.md#service-policy-storage-and-schema)
and [regression checks](../tests/opennv/test_sonic_feature_recordings.py).
