"""Check installed assets and drivers when invoked from outside the source tree."""

from pathlib import Path
from tempfile import TemporaryDirectory

from ntc_rosetta import get_driver
from opennv_rosetta import PLATFORMS, ROOT
from opennv_rosetta.sonic_paths import validate as sonic_paths
from opennv_rosetta.vyos_paths import require_valid

with TemporaryDirectory() as directory:
    import os

    os.chdir(directory)
    for model in ("openconfig", "ntc"):
        for platform in ("ios", "junos"):
            get_driver(platform, model).get_datamodel()
    for platform in PLATFORMS:
        doc = {ROOT: {"system": {"config": {"hostname": "edge-01"}}}}
        driver = get_driver(platform, "opennv")()
        assert driver.parse({"dev_conf": driver.translate(doc)}).raw_value() == doc
    assert sonic_paths('{"PORT":{"Ethernet0":{"mtu":"1500"}}}').known_fields == 1
    assert require_valid("set system host-name edge-01").valid
    assert not Path("ntc_rosetta").exists()
