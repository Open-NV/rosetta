from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.netconf_readback import check_readback

FIXTURES = Path(__file__).parents[2] / "fixtures" / "netconf"


def read(name):
    return (FIXTURES / name).read_text()


def check(platform, native, request="request.xml", reply="reply.xml", hello="hello.xml"):
    return check_readback(platform, read(native), read(hello), read(request), read(reply))


def test_eos_openconfig_description_fixture():
    result = check("eos", "eos.cfg")
    assert result == {
        "passed": True,
        "issues": [],
        "capabilities": {
            "base_1_0": True,
            "base_1_1": False,
            "candidate": True,
            "rollback_on_error": True,
            "validate": True,
            "writable_running": True,
        },
    }


def test_sonic_native_port_description_fixture():
    assert check("sonic", "sonic.json", "sonic-request.xml", "sonic-reply.xml")["passed"]


@pytest.mark.parametrize(
    ("request_file", "reply_file"),
    [
        ("request.xml", "reply.xml"),
    ],
)
def test_malformed_or_uncorrelated_documents_rejected(request_file, reply_file):
    broken = read(reply_file).replace('message-id="101"', 'message-id="102"')
    with pytest.raises(ConfigError):
        check_readback("eos", read("eos.cfg"), read("hello.xml"), read(request_file), broken)


def test_request_rejects_extra_interface():
    request = read("request.xml").replace(
        "</interfaces>",
        "<interface><name>Ethernet2</name><config><description/></config></interface></interfaces>",
    )
    with pytest.raises(ConfigError):
        check_readback("eos", read("eos.cfg"), read("hello.xml"), request, read("reply.xml"))


def test_reply_rejects_wrong_name_and_rpc_error():
    wrong = read("reply.xml").replace("Ethernet1", "Ethernet2")
    with pytest.raises(ConfigError):
        check_readback("eos", read("eos.cfg"), read("hello.xml"), read("request.xml"), wrong)
    error = read("reply.xml").replace(
        "<data>", "<rpc-error><error-tag>operation-failed</error-tag></rpc-error><data>"
    )
    with pytest.raises(ConfigError):
        check_readback("eos", read("eos.cfg"), read("hello.xml"), read("request.xml"), error)


def test_dtd_and_duplicate_leaves_are_rejected():
    hello = '<!DOCTYPE hello [<!ENTITY x "101">]>' + read("hello.xml")
    with pytest.raises(ConfigError):
        check_readback("eos", read("eos.cfg"), hello, read("request.xml"), read("reply.xml"))
    reply = read("reply.xml").replace("</config>", "<description>duplicate</description></config>")
    with pytest.raises(ConfigError):
        check_readback("eos", read("eos.cfg"), read("hello.xml"), read("request.xml"), reply)


def test_native_mismatch_is_reported_without_values():
    native = read("eos.cfg").replace("LAB-UPLINK", "other")
    result = check_readback(
        "eos", native, read("hello.xml"), read("request.xml"), read("reply.xml")
    )
    assert result["passed"] is False
    assert result["issues"] == [{"code": "value_mismatch", "leaf": "description"}]
    assert "LAB-UPLINK" not in str(result)


def test_sonic_disabled_netconf_feature_policy_is_rejected():
    native = '{"FEATURE":{"netconf-server":{"state":"disabled"}},"PORT":{"Ethernet1":{"description":"LAB-UPLINK"}}}'
    with pytest.raises(ConfigError, match="disabled by native policy"):
        check_readback(
            "sonic", native, read("hello.xml"), read("sonic-request.xml"), read("sonic-reply.xml")
        )


def test_unknown_selected_leaf_value_is_rejected():
    reply = read("reply.xml").replace("LAB-UPLINK", "not-a-boolean")
    request = read("request.xml").replace("<description/>", "<enabled/>")
    reply = reply.replace("<description>not-a-boolean</description>", "<enabled>maybe</enabled>")
    with pytest.raises(ConfigError, match="Unknown OpenConfig enabled value"):
        check_readback("eos", read("eos.cfg") + " no shutdown\n", read("hello.xml"), request, reply)


def test_base_11_only_and_exact_capability_urns():
    hello = (
        read("hello.xml")
        .replace("urn:ietf:params:netconf:base:1.0", "urn:ietf:params:netconf:base:1.1")
        .replace("urn:ietf:params:netconf:capability:candidate:1.0", "urn:vendor:candidate-ish")
    )
    caps = check_readback("eos", read("eos.cfg"), hello, read("request.xml"), read("reply.xml"))[
        "capabilities"
    ]
    assert caps["base_1_0"] is False
    assert caps["base_1_1"] is True
    assert caps["candidate"] is False


def test_filter_defaults_to_subtree_and_rejects_non_whitespace_content():
    request = read("request.xml").replace(' type="subtree"', "")
    assert check_readback("eos", read("eos.cfg"), read("hello.xml"), request, read("reply.xml"))[
        "passed"
    ]
    bad = request.replace("<running/>", "<running>unexpected</running>")
    with pytest.raises(ConfigError):
        check_readback("eos", read("eos.cfg"), read("hello.xml"), bad, read("reply.xml"))


def test_description_whitespace_is_compared_exactly():
    reply = read("reply.xml").replace("LAB-UPLINK", " LAB-UPLINK ")
    result = check_readback("eos", read("eos.cfg"), read("hello.xml"), read("request.xml"), reply)
    assert result["issues"] == [{"code": "value_mismatch", "leaf": "description"}]
