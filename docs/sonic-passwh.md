# SONiC password hardening policy

OpenNV models the `PASSW_HARDENING` / `POLICIES` CONFIG_DB singleton as
`sonic-management/password-hardening`. Supported scalar names and ranges match
the pinned `sonic-passwh.yang` revision `2022-05-03` at buildimage revision
`07b0b1a0c25ee58a97959932c46ac11afcce4982`. The upstream [YANG module](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang)
defines expiration `-1..365`, warning `-1..30`, history `1..100`, minimum
length `1..32`, a state enum, and boolean policy switches. The upstream
[CONFIG_DB reference](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md#password_hardening)
shows the `PASSW_HARDENING` JSON shape and string-valued scalar encoding.

This is a global policy projection. It does not create or edit local users,
define roles, or establish which authentication backends enforce the policy.
The implementation emits `sonic-password-hardening-enforcement-unverified`
for review. Image packaging and runtime enforcement remain release dependent.
No password values, hashes, usernames, or credentials are part of this model.

The projection accepts only the singleton row `POLICIES` and
the leaves in the pinned YANG module. Duplicate rows, unexpected
parents, unknown fields, malformed CONFIG_DB scalar strings, and out-of-range
values fail closed.

## Isolated database results

All [nine cases](../lab/sonic/campaign-passwh-9.json) matched their [CONFIG_DB readbacks](../fixtures/captures/sonic/campaigns/sonic-passwh-9/manifest.json) on VS master.1318746-cbd805516. Cases cover expiration bounds, minimum-length bounds, history bounds, selective complexity checks and the disabled state. Weak settings are synthetic boundary tests. No account was created. Policy application and enforcement remain unverified.
