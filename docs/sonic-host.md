# SONiC host-side supplemental configuration

`opennv_rosetta.sonic_host` parses two explicitly named host-side files. It does not translate them to CONFIG_DB, import them during public SONiC parsing, or perform device/network operations.

| Profile | Exact file | Contents represented |
| --- | --- | --- |
| `RadiusNssConfig` | `/etc/radius_nss.conf` | RADIUS privilege-level to local identity/group/shell mapping lines |
| `ZtpServiceConfig` | `/host/ztp/ztp_cfg.json` | The documented `feat-inband` ZTP option only |

## RADIUS NSS privilege mappings

Upstream SONiC documents `/etc/radius_nss.conf` for mapping a RADIUS Management-Privilege-Level to local identity data. Its documented line form is `user_priv=...;pw_info=...;gid=...;group=...;shell=...`. Example source-backed fields use an absolute shell path such as `/usr/bin/sonic-launch-shell`; no password, RADIUS secret, remote endpoint, or account database record is part of this profile.

```python
from opennv_rosetta.sonic_host import parse_radius_nss, render_radius_nss

profile = parse_radius_nss(
    "user_priv=15;pw_info=lab_admin;gid=1000;group=lab_ops,lab_review;"
    "shell=/usr/bin/sonic-launch-shell\n"
)
text = render_radius_nss(profile)
```

The parser enforces the documented field names, privilege levels 1 through 15, unique levels, numeric group IDs, unique comma-separated groups, safe identity tokens, and absolute shell path syntax. The renderer writes fields in a fixed order. The lab group names are synthetic and carry no implied permissions. It does not verify that the selected groups, shell, NSS/PAM modules, RADIUS server, or account policy exist on a particular SONiC build. The upstream HLD’s configurable `many_to_one` behavior is outside this profile.

## ZTP service setting

Upstream ZTP documentation identifies `/host/ztp/ztp_cfg.json` as the service settings file and documents `"feat-inband": false` as disabling in-band provisioning. The narrow parser accepts this one option.

```json
{
  "feat-inband": false
}
```

```python
from opennv_rosetta.sonic_host import parse_ztp_cfg, render_ztp_cfg

profile = parse_ztp_cfg('{"feat-inband":false}')
text = render_ztp_cfg(profile)
```

The settings file is distinct from startup CONFIG_DB. ZTP workflows reside under `/host/ztp/ztp_data.json` and can reference remote configuration files, images, or provisioning scripts. The parser does not follow those references. Unknown top-level options and non-boolean `feat-inband` values raise a configuration error.

## Synthetic fixtures

`fixtures/host/sonic/radius-nss.json` and `fixtures/host/sonic/ztp-service.json` wrap the exact path, profile identifier, and synthetic file contents. They contain no credentials and are independent of `fixtures/typed` CONFIG_DB fixtures.

## Sources

- [SONiC RADIUS Management User Authentication HLD](https://github.com/sonic-net/SONiC/blob/master/doc/aaa/radius_authentication.md) covers NSS mapping file path, documented line fields, privilege-level mapping, and PAM/NSS relationship.
- [SONiC ZTP design](https://github.com/sonic-net/SONiC/blob/master/doc/ztp/ztp.md) covers `/host/ztp/ztp_cfg.json`, `feat-inband`, and ZTP workflow persistence/behavior.
