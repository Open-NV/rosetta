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

## Forwarding sysctls

`opennv_rosetta.sonic_forwarding` parses a deliberately small Linux sysctl fragment for offline inspection. It does not parse SONiC CONFIG_DB, inspect or change a host, or claim that a sysctl is persisted or managed by SONiC.

| Typed key | Kernel setting | Values |
| --- | --- | --- |
| `net.ipv4.ip_forward` | Global IPv4 forwarding | `0` or `1` |
| `net.ipv4.conf.all.forwarding` | Linux global IPv4 forwarding alias | `0` or `1` |
| `net.ipv6.conf.all.forwarding` | Global IPv6 forwarding | `0` or `1` |
| `net.ipv4.conf.all.send_redirects` | IPv4 redirect transmission on interfaces | `0` or `1` |

The IPv4 global forwarding forms cannot appear together in one fragment. Settings retain input order because the kernel documents that changing `net.ipv4.ip_forward` resets other IPv4 configuration parameters to host/router defaults. Duplicate keys, comments, whitespace variants, inline annotations, other sysctls and values beyond `0`/`1` are rejected. IPv6 forwarding may affect Router Advertisement based stateless autoconfiguration; check the target host behavior before use.

```python
from opennv_rosetta.sonic_forwarding import (
    parse_forwarding_sysctls,
    render_forwarding_sysctls,
)

fragment = parse_forwarding_sysctls(
    "net.ipv4.ip_forward=1\nnet.ipv4.conf.all.send_redirects=0\n"
)
print(render_forwarding_sysctls(fragment))
```

The [IPv4](../fixtures/host/sonic/forwarding.json), [IPv6](../fixtures/host/sonic/forwarding-v6.json) and [redirect](../fixtures/host/sonic/redirects.json) fixtures each isolate one setting. The upstream SONiC FAQ discusses IPv6 forwarding through `/etc/sysctl.conf`. CONFIG_DB representation and persistence on each image remain open. The generic kernel and FRR documentation describe Linux kernel forwarding requirements and behavior. Check SONiC integration separately. Confirm the exact release and startup persistence mechanism independently before applying these values.

### Forwarding sources

- [SONiC technical FAQ](https://github.com/sonic-net/SONiC/wiki/technical_faq) notes IPv6 forwarding support and references `/etc/sysctl.conf` and the effect on SLAAC.
- [Linux kernel IP sysctl documentation](https://docs.kernel.org/networking/ip-sysctl.html) documents IPv4 `ip_forward`, IPv4/IPv6 global forwarding, redirect controls and their semantics.
- [FRR installation documentation](https://docs.frrouting.org/en/latest/installation.html#linux-sysctl-settings-and-kernel-modules) identifies IPv4/IPv6 forwarding as Linux sysctl prerequisites when using Linux as a router.
