import pytest

from opennv_rosetta import ConfigError, parse


def config(
    flow="CLIENT",
    children="    match ip protocol tcp\n    match destination port 443\n    action drop",
):
    return f"directflow\n no shutdown\n flow {flow}\n{children}\n"


def test_directflow_valid_minimal_flow_and_boundaries():
    parse("eos", config())
    parse(
        "eos",
        config(
            "EDGE",
            "    match ip protocol udp\n    match source port 0\n    match destination port 65535\n    action drop",
        ),
    )
    parse("eos", config("VLAN", "    match vlan 4094 mask 4095\n    action drop"))


@pytest.mark.parametrize(
    "text",
    [
        "directflow\ndirectflow\n no shutdown\n flow CLIENT\n    match ip protocol tcp\n    action drop\n",
        config("DUP") + " flow DUP\n    match ip protocol udp\n    action drop\n",
        config(children="    match ip protocol tcp\n    match ip protocol udp\n    action drop"),
        config(children="    no persistent\n    match ip protocol tcp\n    action drop"),
        config(children="    match destination port 65536\n    action drop"),
        config(
            children="    match source ip 192.0.2.1\n    match ipv6 destination 2001:db8::1\n    action drop"
        ),
        config(
            children="    match ip protocol icmp\n    match destination port 80\n    action drop"
        ),
        config(children="    match ip protocol udp\n    match tcp flag syn\n    action drop"),
        config(children="    action drop\n    action output interface ethernet 1"),
        "directflow\n no shutdown\n flow CLIENT\n    match ip protocol tcp\n",
        "directflow\n no shutdown\n flow CLIENT\n    match unsupported value\n    action drop\n",
        "directflow\n    match ip protocol tcp\n flow CLIENT\n    action drop\n",
        config(children="    match ip protocol tcp\n      action drop"),
    ],
)
def test_invalid_directflow_snapshots_raise_config_error(text):
    with pytest.raises(ConfigError):
        parse("eos", text)
