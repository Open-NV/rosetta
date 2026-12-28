"""Bounded IOS XR ASR 9000 stateful NAT64 configuration projection."""

from __future__ import annotations

import re
from ipaddress import IPv4Interface, IPv6Network

from .model import ConfigError

PROFILES = {"iosxr"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")
_SERVICE = re.compile(r"service cgn ([A-Za-z][A-Za-z0-9_-]{0,31})")
_NAT64 = re.compile(r"service-type nat64 stateful ([A-Za-z][A-Za-z0-9_-]{0,31})")
_POOL = re.compile(r"ipv4 address-pool ([0-9.]+/[0-9]{1,2})")
_PREFIX = re.compile(r"ipv6-prefix ([0-9A-Fa-f:]+/[0-9]{1,3})")
_APP = re.compile(r"interface ServiceApp ?([1-9][0-9]{0,3})")
_LOCATION = re.compile(r"service-location preferred-active ([0-9]+/[0-9]+/CPU[0-9]+)")


def require(
    condition: bool, message: str = "Invalid or unsupported IOS XR stateful NAT64 setting"
) -> None:
    if not condition:
        raise ConfigError(message)


def _name(value: object) -> str:
    require(isinstance(value, str) and _NAME.fullmatch(value) is not None)
    return value


def _prefix(value: object) -> str:
    require(isinstance(value, str))
    try:
        parsed = IPv6Network(value, strict=True)
    except ValueError:
        raise ConfigError("Expected a canonical IPv6 NAT64 prefix") from None
    require(
        "%" not in value and parsed.prefixlen in {32, 40, 48, 56, 64, 96},
        "Unsupported IPv6 synthesis prefix",
    )
    return str(parsed)


def _pool(value: object) -> str:
    require(isinstance(value, str))
    try:
        parsed = IPv4Interface(value)
    except ValueError:
        raise ConfigError("Expected an IPv4 address pool in address/prefix form") from None
    require(str(parsed) == value, "Expected a canonical IPv4 address pool")
    return value


def _app(value: object) -> int:
    require(type(value) is int and 1 <= value <= 2000, "ServiceApp number must be 1 through 2000")
    return value


def validate(data: dict) -> None:
    require(isinstance(data, dict) and set(data) == {"profile", "cgn-service"})
    require(data["profile"] == "iosxr")
    services = data["cgn-service"]
    require(isinstance(services, list) and services)
    seen_services = set()
    for service in services:
        require(
            isinstance(service, dict)
            and set(service) <= {"name", "nat64-stateful", "service-location-preferred-active"}
            and {"name", "nat64-stateful"} <= set(service)
        )
        name = _name(service["name"])
        require(name not in seen_services)
        seen_services.add(name)
        if "service-location-preferred-active" in service:
            location = service["service-location-preferred-active"]
            require(
                isinstance(location, str)
                and _LOCATION.fullmatch(f"service-location preferred-active {location}")
            )
        instances = service["nat64-stateful"]
        require(isinstance(instances, list) and instances)
        seen_instances = set()
        for instance in instances:
            require(
                isinstance(instance, dict)
                and set(instance)
                <= {
                    "name",
                    "ipv6-prefix",
                    "ipv4-address-pool",
                    "serviceapp-ipv4",
                    "serviceapp-ipv6",
                }
                and len(instance) > 1
            )
            instance_name = _name(instance.get("name"))
            require(instance_name not in seen_instances)
            seen_instances.add(instance_name)
            if "ipv6-prefix" in instance:
                require(_prefix(instance["ipv6-prefix"]) == instance["ipv6-prefix"])
            if "ipv4-address-pool" in instance:
                pools = instance["ipv4-address-pool"]
                require(isinstance(pools, list) and 1 <= len(pools) <= 8)
                canonical = [_pool(value) for value in pools]
                require(len(canonical) == len(set(canonical)))
                networks = [IPv4Interface(value).network for value in canonical]
                for index, network in enumerate(networks):
                    require(
                        not any(network.overlaps(other) for other in networks[index + 1 :]),
                        "IOS XR NAT64 IPv4 pools must not overlap",
                    )
            for key in ("serviceapp-ipv4", "serviceapp-ipv6"):
                if key in instance:
                    values = instance[key]
                    require(isinstance(values, list) and values)
                    canonical = [_app(value) for value in values]
                    require(len(canonical) == len(set(canonical)))


class Projection:
    """Project the persistent stateful NAT64 subset without topology inference."""

    def __init__(self, profile: str):
        require(profile == "iosxr")
        self.services: dict[str, dict] = {}
        self.instances: dict[tuple[str, str], dict] = {}
        self.prepared = False
        self.owned_services: set[str] = set()

    def prepare(self, statements) -> None:
        """Identify CGN blocks owned by stateful NAT64 before extension dispatch."""
        kinds: dict[str, set[str]] = {}
        for statement in statements:
            if len(statement.parents) != 1:
                continue
            service_match = _SERVICE.fullmatch(statement.parents[0])
            if service_match is None:
                continue
            command = statement.command
            if _NAT64.fullmatch(command):
                kinds.setdefault(service_match[1], set()).add("nat64-stateful")
            elif re.fullmatch(r"service-type nat44 [A-Za-z][A-Za-z0-9_-]{0,31}", command):
                kinds.setdefault(service_match[1], set()).add("nat44")
            elif command.startswith("service-type "):
                kinds.setdefault(service_match[1], set()).add("other-service")
        for name, service_kinds in kinds.items():
            if "nat64-stateful" in service_kinds and "nat44" in service_kinds:
                raise ConfigError("IOS XR NAT44 and stateful NAT64 cannot share one CGN service")
            if "nat64-stateful" in service_kinds and "other-service" in service_kinds:
                raise ConfigError("Unsupported mixed IOS XR CGN service types")
        self.owned_services = {
            name for name, service_kinds in kinds.items() if "nat64-stateful" in service_kinds
        }
        self.prepared = True

    def consume(self, statement) -> bool:
        command = statement.command
        parents = statement.parents

        if self.prepared:
            service_name = None
            if not parents and (service_match := _SERVICE.fullmatch(command)):
                service_name = service_match[1]
            elif parents and (service_match := _SERVICE.fullmatch(parents[0])):
                service_name = service_match[1]
            if service_name is not None and service_name not in self.owned_services:
                return False

        if not parents:
            match = _SERVICE.fullmatch(command)
            if not match:
                if command.startswith("service cgn"):
                    raise ConfigError("Malformed IOS XR service cgn header")
                return False
            name = match[1]
            if name not in self.services:
                self.services[name] = {"name": name, "nat64-stateful": []}
            return True

        if len(parents) == 1 and (service_match := _SERVICE.fullmatch(parents[0])):
            service = self.services.get(service_match[1])
            require(service is not None, "CGN service has no matching header")
            if command.startswith("service-location"):
                match = _LOCATION.fullmatch(command)
                require(match is not None, "Malformed IOS XR preferred-active service location")
                require(
                    "service-location-preferred-active" not in service,
                    "Repeated IOS XR preferred-active service location",
                )
                service["service-location-preferred-active"] = match[1]
                return True
            match = _NAT64.fullmatch(command)
            if not match:
                if command.startswith("service-type nat64 stateful"):
                    raise ConfigError("Malformed IOS XR stateful NAT64 instance header")
                return False
            service_name = service_match[1]
            instance_name = match[1]
            key = (service_name, instance_name)
            require(key not in self.instances, "Repeated IOS XR stateful NAT64 instance")
            row = {"name": instance_name}
            self.instances[key] = row
            service["nat64-stateful"].append(row)
            return True

        if parents and (service_match := _SERVICE.fullmatch(parents[0])):
            service_name = service_match[1]
            require(len(parents) >= 2, "Malformed IOS XR NAT64 configuration scope")
            instance_match = _NAT64.fullmatch(parents[1])
            if not instance_match:
                return False
            key = (service_name, instance_match[1])
            row = self.instances.get(key)
            require(row is not None, "NAT64 instance has no matching service declaration")
            require(len(parents) in (2, 3), "Unsupported IOS XR NAT64 configuration depth")

            if len(parents) == 2:
                if match := _PREFIX.fullmatch(command):
                    require("ipv6-prefix" not in row, "Repeated IOS XR NAT64 IPv6 prefix")
                    row["ipv6-prefix"] = _prefix(match[1])
                    return True
                if match := _POOL.fullmatch(command):
                    pool = _pool(match[1])
                    pools = row.setdefault("ipv4-address-pool", [])
                    require(pool not in pools, "Repeated IOS XR NAT64 IPv4 pool")
                    require(len(pools) < 8, "IOS XR stateful NAT64 allows at most eight IPv4 pools")
                    pools.append(pool)
                    return True
                if command == "address-family ipv4":
                    row.setdefault("serviceapp-ipv4", [])
                    return True
                if command == "address-family ipv6":
                    row.setdefault("serviceapp-ipv6", [])
                    return True
                raise ConfigError("Unsupported command under IOS XR stateful NAT64 instance")

            family_match = re.fullmatch(r"address-family (ipv4|ipv6)", parents[2])
            require(family_match is not None, "Unsupported IOS XR NAT64 address-family scope")
            key_name = "serviceapp-" + family_match[1]
            require(key_name in row, "NAT64 address-family has no projected declaration")
            match = _APP.fullmatch(command)
            require(match is not None, "Only ServiceApp interface bindings are modeled for NAT64")
            number = _app(int(match[1]))
            values = row[key_name]
            require(number not in values, "Repeated IOS XR NAT64 ServiceApp binding")
            values.append(number)
            return True

        return False

    def data(self) -> dict | None:
        services = [service for service in self.services.values() if service["nat64-stateful"]]
        if not services:
            return None
        data = {"profile": "iosxr", "cgn-service": services}
        validate(data)
        return data


def render(profile: str, data: dict) -> str:
    require(profile == "iosxr")
    validate(data)
    lines = []
    for service in data["cgn-service"]:
        lines.append(f"service cgn {service['name']}")
        if "service-location-preferred-active" in service:
            lines.append(
                f" service-location preferred-active {service['service-location-preferred-active']}"
            )
        for instance in service["nat64-stateful"]:
            lines.append(f" service-type nat64 stateful {instance['name']}")
            if "ipv6-prefix" in instance:
                lines.append(f"  ipv6-prefix {instance['ipv6-prefix']}")
            for pool in instance.get("ipv4-address-pool", []):
                lines.append(f"  ipv4 address-pool {pool}")
            for family in ("ipv4", "ipv6"):
                key = "serviceapp-" + family
                if key in instance:
                    lines.append(f"  address-family {family}")
                    for number in instance[key]:
                        lines.append(f"   interface ServiceApp{number}")
            lines.append(" !")
        lines.append("!")
    return "\n".join(lines) + "\n"
