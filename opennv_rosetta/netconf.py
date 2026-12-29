"""Strict declarative NETCONF and HTTPS management API settings."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"eos", "nxos", "iosxr", "iosxe_sdwan"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,31}")


def _binding_fields(api):
    fields = {"vrf": "vrf "}
    if api == "restconf":
        fields.update({"ip-access-group": "ip access-group ", "ssl-profile": "ssl profile "})
    return fields


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.value = {}

    def _set(self, key, value=True):
        if key in self.value:
            raise ConfigError("Duplicate management API setting")
        self.value[key] = value

    def consume(self, stmt):
        line, parents = stmt.command, stmt.parents
        if self.profile == "eos":
            for api, protocol in (("netconf", "ssh"), ("restconf", "https")):
                header = f"management api {api}"
                context = f"eos-{api}-context"
                key = f"eos-{api}-{protocol}"
                if not parents and line == header:
                    self._set(context)
                    return True
                if not parents or parents[0] != header:
                    continue
                if len(parents) == 1 and (
                    m := re.fullmatch(
                        rf"transport {protocol} ([A-Za-z0-9][A-Za-z0-9_.:-]{{0,31}})", line
                    )
                ):
                    self._set(key, {"name": m[1]})
                    return True
                transport = self.value.get(key)
                if transport and parents == (header, f"transport {protocol} {transport['name']}"):
                    if (
                        m := re.fullmatch(r"port ([1-9][0-9]{0,4})", line)
                    ) and "port" not in transport:
                        transport["port"] = int(m[1])
                        return True
                    for key, prefix in _binding_fields(api).items():
                        if (
                            key not in transport
                            and line.startswith(prefix)
                            and _NAME.fullmatch(line[len(prefix) :])
                        ):
                            transport[key] = line[len(prefix) :]
                            return True
                raise ConfigError("Unverified or duplicate EOS management API child")
        elif self.profile == "nxos":
            if not parents and line in {"feature netconf", "feature restconf"}:
                key = {
                    "feature netconf": "netconf-enabled",
                    "feature restconf": "restconf-enabled",
                }[line]
                self._set(key)
                return True
            if not parents and line.startswith("nxapi "):
                m = re.fullmatch(r"nxapi https port ([0-9]{1,5})", line)
                if not m:
                    raise ConfigError("Only NX-API HTTPS is modeled")
                port = int(m[1])
                if not 1 <= port <= 65535:
                    raise ConfigError("Invalid NX-API HTTPS port")
                self._set("nxapi-https-port", port)
                return True
            if not parents and line in {
                "no feature netconf",
                "no feature nxapi",
                "no feature restconf",
            }:
                raise ConfigError("NX-OS service disable commands are outside this candidate")
        elif self.profile == "iosxr":
            if not parents and line == "netconf-yang agent ssh":
                self._set("xr-agent-ssh-enabled")
                return True
            if not parents and line.startswith("ssh server netconf"):
                m = re.fullmatch(
                    r"ssh server netconf(?: vrf ([A-Za-z0-9][A-Za-z0-9_.:-]{0,31}))?", line
                )
                if not m:
                    raise ConfigError("Unsupported IOS XR NETCONF SSH scope")
                self._set("xr-ssh-server-enabled")
                if m[1]:
                    self._set("xr-netconf-vrf", m[1])
                return True
        elif self.profile == "iosxe_sdwan":
            if parents == ("system",) and line.startswith("aaa netconf-accounting"):
                m = re.fullmatch(r"aaa netconf-accounting ([A-Za-z0-9][A-Za-z0-9_.:-]{0,62})", line)
                if not m:
                    raise ConfigError("Invalid managed IOS XE NETCONF accounting list")
                self._set("netconf-accounting-method-list", m[1])
                return True
        return False

    def data(self):
        if not self.value:
            return None
        return {"profile": self.profile, **self.value}


def validate(data):
    if not isinstance(data, dict) or not isinstance(data.get("profile"), str):
        raise ConfigError("Invalid management API profile")
    if data["profile"] not in PROFILES:
        raise ConfigError("Invalid management API profile")
    profile = data["profile"]
    allowed = {
        "eos": {
            "profile",
            "eos-netconf-context",
            "eos-restconf-context",
            "eos-netconf-ssh",
            "eos-restconf-https",
        },
        "nxos": {
            "profile",
            "netconf-enabled",
            "restconf-enabled",
            "nxapi-https-port",
        },
        "iosxr": {"profile", "xr-agent-ssh-enabled", "xr-ssh-server-enabled", "xr-netconf-vrf"},
        "iosxe_sdwan": {"profile", "netconf-accounting-method-list"},
    }[profile]
    if set(data) - allowed or len(data) == 1:
        raise ConfigError("Unsupported management API fields")
    bool_keys = {key for key in data if key.endswith(("enabled",))}
    if any(type(data[key]) is not bool for key in bool_keys):
        raise ConfigError("Management API state must be boolean")
    if any(data[key] is not True for key in bool_keys):
        raise ConfigError("Explicit service disable state is outside this projection")
    if profile == "eos":
        for api, protocol in (("netconf", "ssh"), ("restconf", "https")):
            context = f"eos-{api}-context"
            key = f"eos-{api}-{protocol}"
            if context in data and data[context] is not True:
                raise ConfigError("Invalid EOS API context")
            if key not in data:
                continue
            row = data[key]
            fields = {"name", "port", *_binding_fields(api)}
            if (
                context not in data
                or not isinstance(row, dict)
                or row.keys() - fields
                or not isinstance(row.get("name"), str)
                or not _NAME.fullmatch(row["name"])
            ):
                raise ConfigError("Invalid EOS transport binding")
            if "port" in row and (type(row["port"]) is not int or not 1 <= row["port"] <= 65535):
                raise ConfigError("Invalid EOS transport port")
            for field in _binding_fields(api):
                if field in row and (
                    not isinstance(row[field], str) or not _NAME.fullmatch(row[field])
                ):
                    raise ConfigError("Invalid EOS transport binding name")
    elif profile == "nxos":
        if "nxapi-https-port" in data and (
            type(data["nxapi-https-port"]) is not int or not 1 <= data["nxapi-https-port"] <= 65535
        ):
            raise ConfigError("Invalid NX-API HTTPS port")
        if data.get("restconf-enabled") and "nxapi-https-port" not in data:
            raise ConfigError("NX-OS RESTCONF requires NX-API HTTPS")
    elif profile == "iosxr":
        xr_keys = {"xr-agent-ssh-enabled", "xr-ssh-server-enabled", "xr-netconf-vrf"}
        if xr_keys & data.keys() and not (
            data.get("xr-agent-ssh-enabled") is True and data.get("xr-ssh-server-enabled") is True
        ):
            raise ConfigError("IOS XR NETCONF requires both agent and SSH server binding")
        if "xr-netconf-vrf" in data and (
            not isinstance(data["xr-netconf-vrf"], str)
            or not _NAME.fullmatch(data["xr-netconf-vrf"])
        ):
            raise ConfigError("Invalid IOS XR NETCONF VRF")
    else:
        if "netconf-accounting-method-list" in data and (
            not isinstance(data["netconf-accounting-method-list"], str)
            or not _NAME.fullmatch(data["netconf-accounting-method-list"])
        ):
            raise ConfigError("Invalid managed IOS XE accounting method list")
    return data


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        raise ConfigError("Management API profile mismatch")
    out = []
    if profile == "eos":
        for api, protocol in (("netconf", "ssh"), ("restconf", "https")):
            if data.get(f"eos-{api}-context"):
                out.append(f"management api {api}")
                if row := data.get(f"eos-{api}-{protocol}"):
                    out.append(f"   transport {protocol} {row['name']}")
                    for field, prefix in {**_binding_fields(api), "port": "port "}.items():
                        if field in row:
                            out.append(f"      {prefix}{row[field]}")
    elif profile == "nxos":
        if data.get("netconf-enabled"):
            out.append("feature netconf")
        if "nxapi-https-port" in data:
            out.append(f"nxapi https port {data['nxapi-https-port']}")
        if data.get("restconf-enabled"):
            out.append("feature restconf")
    elif profile == "iosxr":
        if data.get("xr-agent-ssh-enabled"):
            out.append("netconf-yang agent ssh")
        if data.get("xr-ssh-server-enabled"):
            line = "ssh server netconf"
            if "xr-netconf-vrf" in data:
                line += " vrf " + data["xr-netconf-vrf"]
            out.append(line)
    elif "netconf-accounting-method-list" in data:
        out += ["system", " aaa netconf-accounting " + data["netconf-accounting-method-list"], "!"]
    return "".join(line + "\n" for line in out)
