# OpenNV modified imports for vendored Yangify and Yangson compatibility.
from ntc_rosetta.translators.ntc.ios.ntc_vlan.vlan import Vlan

from ntc_rosetta._vendor.yangify import translator
from ntc_rosetta._vendor.yangify.translator.config_tree import ConfigTree


class NTCTranslator(translator.RootTranslator):
    class Yangify(translator.TranslatorData):
        def init(self) -> None:
            self.root_result = ConfigTree()
            self.result = self.root_result

        def post(self) -> None:
            self.root_result = self.root_result.to_string()

    vlan = Vlan
