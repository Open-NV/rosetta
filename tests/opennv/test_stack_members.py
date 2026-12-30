from types import SimpleNamespace

import pytest

from opennv_rosetta import stack_members
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


@pytest.mark.parametrize(
    "profile,model",
    [
        ("ios", "WS-C3750X-24P"),
        ("ios", "ws-c3750x-48p"),
        ("iosxe", "C9300-24S"),
        ("iosxe", "C9300-24U"),
        ("iosxe", "C9300-24UX"),
        ("iosxe", "C9300-48P"),
        ("iosxe", "C9300-48S"),
        ("iosxe", "C9300-48UN"),
        ("iosxe", "C9300-48UXM"),
    ],
)
def test_supported_models_canonicalize_and_render(profile, model):
    projection = stack_members.Projection(profile)
    assert projection.consume(SimpleNamespace(parents=(), command=f"switch 2 provision {model}"))
    data = projection.data()
    assert data == {"profile": profile, "stack-member": [{"number": 2, "model": model.lower()}]}
    assert stack_members.render(profile, data) == f"switch 2 provision {model.lower()}\n"


def test_projection_orders_members_and_round_trips_native_statements():
    native = "switch 8 provision c9300-48uxm\nswitch 2 provision c9300-48p\n"
    projection = stack_members.Projection("iosxe")
    for statement in inspect("iosxe", native).statements:
        assert projection.consume(statement)
    data = projection.data()
    assert [row["number"] for row in data["stack-member"]] == [2, 8]
    assert stack_members.render("iosxe", data) == (
        "switch 2 provision c9300-48p\nswitch 8 provision c9300-48uxm\n"
    )


def test_empty_projection_and_unrelated_command():
    projection = stack_members.Projection("ios")
    assert projection.data() is None
    assert not projection.consume(SimpleNamespace(parents=(), command="switch 2 priority 14"))
    assert not projection.consume(
        SimpleNamespace(parents=("interface GigabitEthernet1/0/1",), command="description test")
    )
    assert stack_members.render("ios", None) == ""


@pytest.mark.parametrize(
    "profile,command",
    [
        ("ios", "switch 10 provision ws-c3750x-48p"),
        ("iosxe", "switch 9 provision c9300-48p"),
        ("ios", "switch 2 provision c9300-48p"),
        ("iosxe", "switch 2 provision ws-c3750x-48p"),
        ("ios", "switch 2 provision ws-c3750x-48"),
        ("iosxe", "switch 2 provision c9300-48p-extra"),
        ("ios", "switch 2 provision"),
        ("iosxe", "switch two provision c9300-48p"),
        ("iosxe", "no switch 2 provision c9300-48p"),
    ],
)
def test_rejects_out_of_family_or_malformed_commands(profile, command):
    with pytest.raises(ConfigError):
        stack_members.Projection(profile).consume(SimpleNamespace(parents=(), command=command))


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_duplicate_member_rejected(profile):
    model = next(iter(sorted(stack_members.MODELS[profile])))
    projection = stack_members.Projection(profile)
    statement = SimpleNamespace(parents=(), command=f"switch 2 provision {model}")
    assert projection.consume(statement)
    with pytest.raises(ConfigError, match="Duplicate"):
        projection.consume(statement)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "nxos", "stack-member": [{"number": 2, "model": "c9300-48p"}]},
        {"profile": "ios", "stack-member": [{"number": 2, "model": "WS-C3750X-48P"}]},
        {"profile": "iosxe", "stack-member": [{"number": True, "model": "c9300-48p"}]},
        {
            "profile": "iosxe",
            "stack-member": [
                {"number": 3, "model": "c9300-48p"},
                {"number": 2, "model": "c9300-48s"},
            ],
        },
        {
            "profile": "ios",
            "stack-member": [
                {"number": 2, "model": "ws-c3750x-48p"},
                {"number": 2, "model": "ws-c3750x-24p"},
            ],
        },
    ],
)
def test_rejects_invalid_typed_models(data):
    with pytest.raises(ConfigError):
        stack_members.validate(data)


def test_render_rejects_profile_mismatch():
    data = {"profile": "ios", "stack-member": [{"number": 2, "model": "ws-c3750x-48p"}]}
    with pytest.raises(ConfigError, match="source profile"):
        stack_members.render("iosxe", data)
