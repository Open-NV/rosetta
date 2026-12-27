# OpenNV modified imports for vendored Yangify and Yangson compatibility.
from ntc_rosetta.translators.openconfig.ios.openconfig_interfaces.interfaces import (
    Interfaces,
)
from ntc_rosetta.translators.openconfig.ios.openconfig_network_instance.network_instances import (
    NetworkInstances,
)
from ntc_rosetta.translators.openconfig.ios.openconfig_system.system import System

from ntc_rosetta._vendor.yangify import translator
from ntc_rosetta._vendor.yangify.translator.config_tree import ConfigTree


class IOSTranslator(translator.RootTranslator):
    class Yangify(translator.TranslatorData):
        def init(self) -> None:
            self.root_result = ConfigTree()
            self.result = self.root_result

        def post(self) -> None:
            self.root_result = self.root_result.to_string()

    interfaces = Interfaces
    network_instances = NetworkInstances
    system = System
