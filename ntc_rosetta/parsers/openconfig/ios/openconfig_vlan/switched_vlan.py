# OpenNV modified imports for vendored Yangify and Yangson compatibility.
from typing import List, Optional, cast

from ntc_rosetta.helpers import json_helpers as jh

from ntc_rosetta._vendor.yangify.parser import Parser, ParserData


class SwitchedVlanConfig(Parser):
    class Yangify(ParserData):
        path = (
            "openconfig-interfaces:interfaces/interface/"
            + "openconfig-if-ethernet:ethernet/openconfig-vlan:switched-vlan/config"
        )

    def interface_mode(self) -> Optional[str]:
        v = jh.query('switchport.mode."#text"', self.yy.native)
        if v is not None:
            return cast(str, v.upper())
        else:
            return None

    def access_vlan(self) -> Optional[int]:
        v = jh.query('switchport.access.vlan."#text"', self.yy.native)
        if v is not None:
            return int(v)
        return None

    def trunk_vlans(self) -> Optional[List[int | str]]:
        v = jh.query('switchport.trunk.allowed.vlan."#text"', self.yy.native)
        if v is not None:
            return [int(item) if item.isdecimal() else item.replace("-", "..") for item in v.split(",")]
        return None


class SwitchedVlan(Parser):
    class Yangify(ParserData):
        path = (
            "openconfig-interfaces:interfaces/interface/"
            + "openconfig-if-ethernet:ethernet/openconfig-vlan:switched-vlan"
        )

    config = SwitchedVlanConfig
