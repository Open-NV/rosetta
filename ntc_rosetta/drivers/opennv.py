"""OpenNV extension driver for the original NTC Rosetta factory."""
from functools import lru_cache

from ntc_rosetta.drivers.base import Driver, ParseResult
from opennv_rosetta import PLATFORMS, ConfigError, merge, parse, translate
from opennv_rosetta.model import datamodel


class OpenNVDriver(Driver):
    """Offline renderer. Partial YANG filters and destructive resets are unsupported."""

    platform: str
    datamodel_name = "opennv"

    @classmethod
    def get_datamodel(cls):
        return datamodel()

    def parse(self, native=None, validate=True, include=None, exclude=None):
        if not validate or include or exclude:
            raise ConfigError("OpenNV requires full validated fragments")
        if not isinstance(native, dict) or set(native) != {"dev_conf"}:
            raise ConfigError("Expected a single dev_conf input")
        model = self.get_datamodel()
        root = model.from_raw(parse(self.platform, native["dev_conf"]))
        return ParseResult(root, model)

    def translate(self, candidate, replace=False):
        if replace:
            raise ConfigError("OpenNV does not emit device resets")
        return translate(self.platform, candidate)

    def merge(self, candidate, running, replace=False):
        """Return a full rendered overlay, never a delete sequence or incremental diff."""
        return self.translate(merge(candidate, running), replace=replace)


@lru_cache(maxsize=len(PLATFORMS))
def for_platform(platform: str) -> type[OpenNVDriver]:
    if platform not in PLATFORMS:
        raise KeyError(platform)
    return type(f"{platform.upper()}DriverOpenNV", (OpenNVDriver,), {"platform": platform})
