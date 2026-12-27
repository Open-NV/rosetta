"""Voice models retain explicit target syntax, codec ordering and peer identity."""

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    merge,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)

EDGE = "iosxe_sdwan"
CODECS = """voice class codec 10000
 codec preference 1 g711ulaw
 codec preference 24 g729r8
"""
PEER = """dial-peer voice 2147483647 voip
 description LAB-SIP
 destination-pattern 001..T
"""
SIP = " session protocol sipv2"
TARGET = " target ipv4:192.0.2.53\n"


@pytest.mark.parametrize("platform", ["ios", "iosxe", EDGE])
def test_peer_graph_and_profile_modes(platform):
    text = (
        CODECS
        + PEER
        + SIP
        + ("" if platform == EDGE else "\n session")
        + TARGET
        + " voice-class codec 10000\n"
    )
    expected = {
        ROOT: {
            "voice": {
                "profile": platform,
                "codec-class": [
                    {
                        "tag": 10000,
                        "codec-priority": [
                            {"rank": 1, "codec": "g711ulaw"},
                            {"rank": 24, "codec": "g729r8"},
                        ],
                    }
                ],
                "dial-peer": [
                    {
                        "tag": 2147483647,
                        "config": {
                            "description": "LAB-SIP",
                            "destination-pattern": "001..T",
                            "session-protocol": "sipv2",
                            "target-ipv4": "192.0.2.53",
                            "codec-class-tag": 10000,
                        },
                    }
                ],
            }
        }
    }
    assert parse(platform, text) == expected
    assert translate(platform, expected) == CODECS + "!\n" + text[len(CODECS) :] + "!\n"
    with pytest.raises(ConfigError):
        translate("iosxe" if platform == "ios" else "ios", expected)
    if platform == EDGE:
        addon = render_cli_addon(expected)
        assert addon.splitlines().count("exit") == 2
        assert parse_cli_addon(addon) == expected
        with pytest.raises(ConfigError):
            parse_cli_addon(addon.rsplit("exit", 1)[0])


@pytest.mark.parametrize(
    "text",
    [
        "dial-peer voice 0 voip\n description LAB",
        "dial-peer voice 2147483648 voip\n description LAB",
        "dial-peer voice 12 pots\n destination-pattern 601",
        "dial-peer voice 12 voip",
        PEER + " description LAB-SIP",
        PEER + " voice-class codec 51",
        PEER + " session target ipv4:192.0.2.1",
        PEER + SIP + TARGET,
        PEER + SIP + "\n session target ipv4:2001:db8::1",
        PEER + SIP + "\n session target ipv4:203.0.113.256",
        PEER + " session transport tcp",
        PEER + PEER,
        PEER + " codec preference 1 g711ulaw",
        PEER.replace("001..T", "[1-9]..."),
        PEER.replace("001..T", "1T1"),
        PEER.replace("LAB-SIP", "V" * 65),
        CODECS + " codec preference 24 g722-64",
        CODECS + " codec preference 9 g711ulaw",
        CODECS + " codec preference 3 ilbc mode 20",
        CODECS + " codec preference 25 g722-64",
        CODECS + " codec preference 3 unknown",
        CODECS.replace("10000", "10001"),
        "voice class codec 2",
        "voice class codec 1\n description LAB-CODEC",
    ],
)
def test_refuse_unrepresentable_voice(text):
    with pytest.raises(ConfigError):
        parse("ios", text)


def test_edge_target_must_be_combined():
    with pytest.raises(ConfigError):
        parse(EDGE, PEER + SIP + "\n session" + TARGET)


def test_keyed_update_keeps_other_peers_and_codec_priorities():
    running = parse(
        "ios",
        CODECS
        + PEER
        + " voice-class codec 10000\ndial-peer voice 5 voip\n destination-pattern 7005",
    )
    edit = parse(
        "ios",
        "voice class codec 10000\n codec preference 1 g711alaw\ndial-peer voice 5 voip\n description LAB-FIVE",
    )
    after = merge(edit, running)
    peers = after[ROOT]["voice"]["dial-peer"]
    assert peers[0]["tag"] == 2147483647
    assert peers[1]["config"] == {"destination-pattern": "7005", "description": "LAB-FIVE"}
    assert parse("ios", translate("ios", after)) == after
    assert after[ROOT]["voice"]["codec-class"][0]["codec-priority"] == [
        {"rank": 1, "codec": "g711alaw"},
        {"rank": 24, "codec": "g729r8"},
    ]
    with pytest.raises(ConfigError):
        merge(parse("iosxe", PEER), running)


def test_unsafe_candidate():
    candidate = parse("ios", PEER)
    candidate[ROOT]["voice"]["dial-peer"][0]["config"]["description"] = "LAB\nhostname invalid"
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize("platform", ["iosxr", "eos", "nxos"])
def test_unsupported_profile(platform):
    with pytest.raises(ConfigError):
        parse(platform, PEER)
