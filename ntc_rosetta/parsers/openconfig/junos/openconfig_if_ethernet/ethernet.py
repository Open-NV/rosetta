# OpenNV modified imports for vendored Yangify and Yangson compatibility.
from ntc_rosetta.parsers.openconfig.junos.openconfig_vlan import switched_vlan

from ntc_rosetta._vendor.yangify.parser import Parser, ParserData


class Ethernet(Parser):
    class Yangify(ParserData):
        path = (
            "openconfig-interfaces:interfaces/interface/openconfig-if-ethernet:ethernet"
        )

    switched_vlan = switched_vlan.SwitchedVlan
