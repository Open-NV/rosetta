"""Offline startup settings. Never retrieve a boot file or contact a provisioning agent."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos"}
NAME = r"[A-Za-z0-9][A-Za-z0-9._-]{0,62}"
IFACE_TYPE = (
    r"(?:AppGigabitEthernet|FourHundredGigE|TwoHundredGigE|HundredGigE|"
    r"TwentyFiveGigE|FortyGigabitEthernet|TenGigabitEthernet|GigabitEthernet|"
    r"FastEthernet|Ethernet|Port-channel|Loopback|Vlan|Tunnel|Serial|Dialer|Cellular)"
)
IFACE_NUMBER = r"\d{1,4}(?:/\d{1,4}){0,3}(?:\.\d{1,4})?"
PORT = IFACE_TYPE + IFACE_NUMBER
PORT_NATIVE = r"(?i:" + IFACE_TYPE + r" ?" + IFACE_NUMBER + ")"
HTTPS = re.compile(
    r"(backup )?transport https (host|ipv4|ipv6) (\S{1,253})"
    r"(?: port ([0-9]{1,5}))?"
    rf"(?: source ({PORT_NATIVE}))?"
    r"(?: localcert (\S{1,63}))?(?: remotecert (\S{1,63}))?"
)
CNS = re.compile(
    r"cns config initial (\S{1,253})( encrypt)?(?: ([0-9]{1,5}))?"
    r"( syntax-check)?( no-persist)?"
)


def require(ok):
    if not ok:
        raise ConfigError("Invalid or ambiguous Cisco startup provisioning settings")


def name(value):
    require(isinstance(value, str) and re.fullmatch(NAME, value))


def host(kind, value):
    require(isinstance(value, str))
    if kind == "host":
        require(1 <= len(value) <= 253 and not re.fullmatch("[0-9.]+", value))
        for label in value.split("."):
            require(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label))
        return
    require(kind in ("ipv4", "ipv6") and "%" not in value)
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        raise ConfigError("Invalid provisioning address") from None
    require(
        ip.version == (4 if kind == "ipv4" else 6)
        and not ip.is_unspecified
        and not ip.is_multicast
        and not ip.is_loopback
        and not ip.is_link_local
        and not (ip.version == 4 and ip.is_reserved)
        and not (ip.version == 6 and ip.ipv4_mapped is not None)
    )


def endpoint(row):
    require(isinstance(row, dict))
    host(row.get("family"), row.get("server"))
    if "port" in row:
        require(type(row["port"]) is int and 1 <= row["port"] <= 65535)


def validate(data):
    require(isinstance(data, dict))
    profile = data.get("profile")
    require(isinstance(profile, str) and profile in PROFILES)
    if profile == "nxos":
        require(set(data) == {"profile", "perpetual-poap"} and type(data["perpetual-poap"]) is bool)
        return
    if profile == "ios":
        require(set(data) == {"profile", "autoinstall"})
        auto = data["autoinstall"]
        require(
            isinstance(auto, dict) and set(auto) == {"service-config", "tftp-server", "filename"}
        )
        require(auto["service-config"] is True)
        host("ipv4", auto["tftp-server"])
        path = auto["filename"]
        require(isinstance(path, str) and 1 <= len(path) <= 255)
        for part in path.split("/"):
            require(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part))
        return
    require(len(data) > 1 and set(data) <= {"profile", "cns-initial", "pnp-profile"})
    if "cns-initial" in data:
        row = data["cns-initial"]
        endpoint(row)
        require(row["family"] in ("host", "ipv4"))
        flags = {"encrypt", "syntax-check", "no-persist"}
        require(set(row) <= {"server", "family", "port"} | flags)
        for key in flags.intersection(row):
            require(row[key] is True)
    if "pnp-profile" in data:
        rows = data["pnp-profile"]
        seen = set()
        require(isinstance(rows, list) and rows)
        for entry in rows:
            require(isinstance(entry, dict) and set(entry) == {"name", "https"})
            name(entry["name"])
            require(entry["name"] not in seen)
            seen.add(entry["name"])
            pairs = entry["https"]
            require(isinstance(pairs, list) and 1 <= len(pairs) <= 2)
            roles = []
            for item in pairs:
                endpoint(item)
                require(
                    set(item)
                    <= {
                        "role",
                        "family",
                        "server",
                        "port",
                        "source-interface",
                        "local-trustpoint",
                        "remote-trustpoint",
                    }
                )
                roles.append(item.get("role"))
                if "source-interface" in item:
                    value = item["source-interface"]
                    require(
                        isinstance(value, str)
                        and len(value) <= 63
                        and re.fullmatch(PORT, value, re.IGNORECASE)
                    )
                for k in ("local-trustpoint", "remote-trustpoint"):
                    if k in item:
                        name(item[k])
            require(roles in (["primary"], ["backup"], ["primary", "backup"]))


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.settings = {"profile": profile}
        self.pnp = {}

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if not parents:
            if self.profile == "nxos" and line in ("boot poap enable", "no boot poap enable"):
                require("perpetual-poap" not in self.settings)
                self.settings["perpetual-poap"] = line == "boot poap enable"
                return True
            if self.profile == "ios":
                if line == "service config":
                    entry = self.settings.setdefault("autoinstall", {})
                    require("service-config" not in entry)
                    entry["service-config"] = True
                    return True
                if m := re.fullmatch(r"boot network tftp://([^/]{1,253})/(\S{1,255})", line):
                    entry = self.settings.setdefault("autoinstall", {})
                    require("tftp-server" not in entry)
                    entry.update({"tftp-server": m[1], "filename": m[2]})
                    return True
            if self.profile == "iosxe":
                if m := CNS.fullmatch(line):
                    require("cns-initial" not in self.settings)
                    item = {
                        "server": m[1],
                        "family": "ipv4" if re.fullmatch("[0-9.]+", m[1]) else "host",
                    }
                    if m[3]:
                        item["port"] = int(m[3])
                    for flag in (m[2], m[4], m[5]):
                        if flag:
                            item[flag.strip()] = True
                    self.settings["cns-initial"] = item
                    return True
                if m := re.fullmatch(r"pnp profile (\S{1,63})", line):
                    require(m[1] not in self.pnp)
                    self.pnp[m[1]] = []
                    return True
        if (
            self.profile == "iosxe"
            and len(parents) == 1
            and (p := re.fullmatch(r"pnp profile (\S+)", parents[0]))
        ):
            m = HTTPS.fullmatch(line)
            require(m and p[1] in self.pnp)
            item = {"role": "backup" if m[1] else "primary", "family": m[2], "server": m[3]}
            if m[4]:
                item["port"] = int(m[4])
            if m[5]:
                item["source-interface"] = m[5].replace(" ", "")
            for token, key in [(m[6], "local-trustpoint"), (m[7], "remote-trustpoint")]:
                if token:
                    item[key] = token
            self.pnp[p[1]].append(item)
            return True
        return False

    def data(self):
        if self.pnp:
            self.settings["pnp-profile"] = [
                {"name": key, "https": rows} for key, rows in self.pnp.items()
            ]
        if len(self.settings) == 1:
            return None
        validate(self.settings)
        return self.settings


def render(profile, data):
    validate(data)
    require(profile == data["profile"])
    if profile == "nxos":
        return ("" if data["perpetual-poap"] else "no ") + "boot poap enable\n"
    if profile == "ios":
        entry = data["autoinstall"]
        return f"service config\nboot network tftp://{entry['tftp-server']}/{entry['filename']}\n"
    lines = []
    if row := data.get("cns-initial"):
        words = ["cns config initial", row["server"]]
        if row.get("encrypt"):
            words.append("encrypt")
        if "port" in row:
            words.append(str(row["port"]))
        words.extend(key for key in ("syntax-check", "no-persist") if row.get(key))
        lines.append(" ".join(words))
    for entry in data.get("pnp-profile", []):
        lines.append("pnp profile " + entry["name"])
        for server in entry["https"]:
            words = [
                "backup transport" if server["role"] == "backup" else "transport",
                "https",
                server["family"],
                server["server"],
            ]
            for key, opt in (
                ("port", "port"),
                ("source-interface", "source"),
                ("local-trustpoint", "localcert"),
                ("remote-trustpoint", "remotecert"),
            ):
                if key in server:
                    words.extend((opt, str(server[key])))
            lines.append(" " + " ".join(words))
    return "\n".join(lines) + "\n"


def references(data, interface_names, ref):
    index = 0
    for position, profile in enumerate(data.get("pnp-profile", []), 1):
        ref("pnp-primary-transport", position, profile["https"][0]["role"] == "primary")
        for row in profile["https"]:
            index += 1
            if "source-interface" in row:
                ref(
                    "pnp-source-interface",
                    index,
                    row["source-interface"].casefold() in interface_names,
                )
            for key in ("local-trustpoint", "remote-trustpoint"):
                if key in row:
                    ref("pnp-external-" + key, index, False)
