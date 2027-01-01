from __future__ import annotations

import unittest

from lab.eos.netconf_read.probe import project_reply


class ProjectReplyTests(unittest.TestCase):
    def test_projects_only_expected_interface_from_netconf_data(self) -> None:
        reply = b"""<rpc-reply xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="101">
          <data>
            <interfaces xmlns="http://openconfig.net/yang/interfaces">
              <interface><name>Ethernet1</name><config><description>LAB-UPLINK</description></config></interface>
              <interface><name>Ethernet2</name><config><description>OTHER</description></config></interface>
            </interfaces>
          </data>
        </rpc-reply>"""

        self.assertEqual(
            project_reply(reply),
            {"interface": "Ethernet1", "description": "LAB-UPLINK"},
        )

    def test_rejects_matching_interface_outside_netconf_data(self) -> None:
        reply = b"""<rpc-reply xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="101">
          <interfaces xmlns="http://openconfig.net/yang/interfaces">
            <interface><name>Ethernet1</name><config><description>LAB-UPLINK</description></config></interface>
          </interfaces>
          <data><interfaces xmlns="http://openconfig.net/yang/interfaces"/></data>
        </rpc-reply>"""

        with self.assertRaisesRegex(RuntimeError, "exactly one interface"):
            project_reply(reply)

    def test_unexpected_description_is_not_returned(self) -> None:
        reply = b"""<rpc-reply xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="101">
          <data><interfaces xmlns="http://openconfig.net/yang/interfaces">
            <interface><name>Ethernet1</name><config><description>UNEXPECTED</description></config></interface>
          </interfaces></data>
        </rpc-reply>"""

        with self.assertRaisesRegex(RuntimeError, "description did not match") as raised:
            project_reply(reply)
        self.assertNotIn("UNEXPECTED", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
