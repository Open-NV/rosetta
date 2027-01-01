"""Community SONiC management and telemetry tables with exact CONFIG_DB scalar types."""

import re

from .model import ConfigError

PROFILES = {"sonic"}

# Each tuple identifies a singleton CONFIG_DB row and its model container.
_ROWS = {
    ("MGMT_VRF_CONFIG", "vrf_global"): "management-vrf",
    ("PASSW_HARDENING", "POLICIES"): "password-hardening",
    ("SSH_SERVER", "POLICIES"): "ssh",
    ("GNMI", "gnmi"): "gnmi",
    ("GNMI", "certs"): "gnmi-certificates",
    ("GNMI_CLIENT", "certs"): "gnmi-client-certificates",
    ("GRPCCLIENT", "config"): "grpc-client",
    ("GRPCCLIENT", "certs"): "grpc-client-certificates",
    ("TELEMETRY", "gnmi"): "telemetry",
    ("TELEMETRY", "certs"): "telemetry-certificates",
    ("RESTAPI", "config"): "rest",
    ("RESTAPI", "certs"): "rest-certificates",
}
_GRPC = {
    "client-auth": bool,
    "log-level": (0, 100),
    "port": (1, 65535),
    "save-on-set": bool,
    "enable-crl": bool,
    "crl-expire-duration": (0, 4294967295),
    "user-auth": {"cert", "password", "jwt", "none"},
    "vrf": {"default", "mgmt"},
}
_CERTIFICATES = {"ca-crt": "path", "server-crt": "path", "server-key": "path"}
_CLIENT_CERTIFICATES = {
    "ca-crt": "path",
    "client-crt": "path",
    "client-key": "path",
}
_FIELDS = {
    "management-vrf": {"enabled": bool},
    "password-hardening": {
        "state": {"enabled", "disabled"},
        "expiration": (-1, 365),
        "expiration-warning": (-1, 30),
        "history-count": (1, 100),
        "minimum-length": (1, 32),
        "reject-username-password-match": bool,
        "lowercase-required": bool,
        "uppercase-required": bool,
        "digits-required": bool,
        "special-required": bool,
    },
    "ssh": {
        "authentication-retries": (1, 100),
        "login-timeout": (1, 600),
        "ports": "ports",
        "inactivity-timeout": (0, 35000),
        "max-sessions": (0, 100),
        "permit-root-login": {"yes", "prohibit-password", "forced-commands-only", "no"},
        "password-authentication": bool,
    },
    "gnmi": _GRPC,
    "gnmi-certificates": _CERTIFICATES,
    "gnmi-client-certificates": _CLIENT_CERTIFICATES,
    "grpc-client": {
        "type": {"secure", "insecure"},
        "auth-level": {"server", "client", "mutual"},
        "log-level": {"info", "notice", "debug", "warning", "critical"},
    },
    "grpc-client-certificates": {
        "client-crt": "path",
        "client-key": "path",
        "ca-crt": "path",
        "tls-server-name": "dns-name",
    },
    "telemetry": _GRPC,
    "telemetry-certificates": _CERTIFICATES,
    "rest": {"client-auth": bool, "allow-insecure": bool, "log-level": {"trace", "info"}},
    "rest-certificates": _CERTIFICATES,
}
_PATH = re.compile(r"(?:/[A-Za-z0-9_-]+)+\.(?:cer|crt|pem|key)")
_NUM = re.compile(r"(?:-1|0|[1-9][0-9]{0,9})")


def _require(condition):
    if not condition:
        raise ConfigError("Invalid SONiC management singleton, field or value")


def _field(key):
    if key == "enabled":
        return "mgmtVrfEnabled"
    return {
        "tls-server-name": "grpc_ssl_credential",
        "expiration-warning": "expiration_warning",
        "history-count": "history_cnt",
        "minimum-length": "len_min",
        "reject-username-password-match": "reject_user_passw_match",
        "lowercase-required": "lower_class",
        "uppercase-required": "upper_class",
        "digits-required": "digits_class",
        "special-required": "special_class",
    }.get(key, key.replace("-", "_"))


def _number(raw):
    _require(isinstance(raw, str) and _NUM.fullmatch(raw))
    return int(raw)


def _decode(kind, raw):
    _require(isinstance(raw, str))
    if kind is bool:
        _require(raw in {"true", "false"})
        return raw == "true"
    if isinstance(kind, tuple):
        return _number(raw)
    if kind == "ports":
        return [_number(part) for part in raw.split(",")]
    return raw


def _encode(value):
    if isinstance(value, list):
        return ",".join(map(str, value))
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _check(key, kind, value):
    if kind is bool:
        _require(type(value) is bool)
    elif isinstance(kind, tuple):
        _require(type(value) is int and kind[0] <= value <= kind[1])
    elif isinstance(kind, set):
        _require(isinstance(value, str) and value in kind)
    elif kind == "dns-name":
        _require(
            isinstance(value, str)
            and len(value) <= 253
            and all(
                re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                for label in value.split(".")
            )
        )
    elif kind == "ports":
        _require(
            isinstance(value, list)
            and value
            and all(type(p) is int and 1 <= p <= 65535 for p in value)
            and len(set(value)) == len(value)
        )
    else:
        _require(isinstance(value, str) and len(value) <= 255 and _PATH.fullmatch(value))
        _require(value.endswith(".key") == key.endswith("-key"))


def needs_vrf(data):
    return any(data.get(key, {}).get("vrf") == "mgmt" for key in ("gnmi", "telemetry"))


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "sonic" and len(data) > 1)
    for name, fields in data.items():
        if name == "profile":
            continue
        _require(name in _FIELDS and isinstance(fields, dict) and fields)
        for key, value in fields.items():
            _require(key in _FIELDS[name])
            _check(key, _FIELDS[name][key], value)
            if name == "gnmi-client-certificates" and key != "client-key":
                _require(value.endswith(".cer"))
    if needs_vrf(data) and "management-vrf" in data:
        _require(data["management-vrf"]["enabled"])


def issues(data):
    result = {"sonic-management-service-and-access-review-required"}
    if needs_vrf(data) and "management-vrf" not in data:
        result.add("sonic-management-vrf-prerequisite-unverified")
    for name in ("gnmi", "telemetry", "rest"):
        service = data.get(name, {})
        if (
            service.get("client-auth") is False
            or service.get("allow-insecure") is True
            or service.get("user-auth") == "none"
        ):
            result.add("sonic-api-authentication-review-required")
        certs = data.get(name + "-certificates", {})
        if certs:
            result.add("sonic-certificate-files-and-permissions-unverified")
            # VS accepts CONFIG_DB strings even when stricter platform YANG
            # validation would reject a certificate file extension.
            if any(
                not path.endswith(".cer" if name != "rest" else ".crt")
                for key, path in certs.items()
                if key != "server-key" and not (name == "rest" and key == "ca-crt")
            ):
                result.add("sonic-certificate-extension-schema-review-required")
    if data.get("gnmi-client-certificates") or data.get("grpc-client-certificates"):
        result.add("sonic-certificate-files-and-permissions-unverified")
    grpc = data.get("grpc-client", {})
    if grpc or "grpc-client-certificates" in data:
        if grpc.get("type") != "secure":
            result.add("sonic-grpc-client-plaintext-review-required")
        if grpc.get("auth-level") == "client":
            result.add("sonic-grpc-client-ycabled-auth-level-unsupported")
        if grpc.get("type") == "secure":
            need = {"ca-crt", "tls-server-name"}
            if grpc.get("auth-level") == "mutual":
                need.update({"client-key", "client-crt"})
            if not need <= data.get("grpc-client-certificates", {}).keys():
                result.add("sonic-grpc-client-certificate-references-incomplete")
    if data.get("ssh", {}).get("permit-root-login") == "yes":
        result.add("sonic-ssh-root-access-review-required")
    if data.get("password-hardening"):
        result.add("sonic-password-hardening-enforcement-unverified")
    return result


class Projection:
    def __init__(self, platform):
        _require(platform == "sonic")
        self.config = {"profile": platform}

    def consume(self, stmt):
        if len(stmt.parents) != 1 or stmt.parents[0] not in {table for table, _ in _ROWS}:
            return False
        name = _ROWS.get((stmt.parents[0], stmt.command))
        _require(
            name is not None
            and name not in self.config
            and isinstance(stmt.fields, dict)
            and stmt.fields
        )
        mapping = {_field(k): k for k in _FIELDS[name]}
        _require(set(stmt.fields) <= set(mapping))
        self.config[name] = {
            mapping[k]: _decode(_FIELDS[name][mapping[k]], v) for k, v in stmt.fields.items()
        }
        return True

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def config_db(data):
    validate(data)
    result = {}
    for (table, row), name in _ROWS.items():
        if name in data:
            result.setdefault(table, {})[row] = {
                _field(key): _encode(value) for key, value in data[name].items()
            }
    return result
