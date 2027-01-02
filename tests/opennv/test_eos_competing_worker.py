"""Test the actual source sent to the isolated peer, without opening sockets."""

from lab.eos.policy import competing


def _worker():
    code, entry = competing.worker("backup").rsplit("\nrun_competing(", 1)
    assert entry.strip() == "'backup')"
    ns = {"__name__": "competing_worker_test", "__package__": None}
    exec(compile(code, "competing_worker_test", "exec"), ns)
    return ns


def test_each_competing_role_encodes_its_pinned_path_and_both_prefixes():
    ns = _worker()
    for role, expected_as, expected_path in (
        ("primary", 64513, (64513, 64513)),
        ("backup", 64514, (64514,)),
    ):
        peer_ip, _eos_ip, _local_as, _remote_as, path = ns["COMPETING_PEERS"][role]
        assert _local_as == expected_as
        assert path == expected_path
        packet = ns["competing_update"](ns["COMPETING_PREFIXES"], path, peer_ip)
        withdrawn, announced = ns["parse_update"](packet[19:])
        assert withdrawn == []
        assert set(announced) == {"203.0.113.0/25", "203.0.113.128/25"}
        payload = packet[19:]
        attr_offset = 2 + int.from_bytes(payload[:2], "big")
        attr_len = int.from_bytes(payload[attr_offset : attr_offset + 2], "big")
        attrs = payload[attr_offset + 2 : attr_offset + 2 + attr_len]
        as_path = attrs[7 : 7 + attrs[6]]
        assert as_path[:2] == bytes((2, len(expected_path)))
        assert [
            int.from_bytes(as_path[i : i + 2], "big") for i in range(2, len(as_path), 2)
        ] == list(expected_path)


def test_withdrawal_covers_both_prefixes_and_empty_eor_is_allowed():
    ns = _worker()
    packet = ns["competing_withdrawal"](ns["COMPETING_PREFIXES"])
    withdrawn, announced = ns["parse_update"](packet[19:])
    assert set(withdrawn) == set(ns["COMPETING_PREFIXES"])
    assert announced == []
    ns["reject_competing_export"](2, b"\x00\x00\x00\x00")
    ns["reject_competing_export"](4, b"")


def test_any_nonempty_export_is_rejected():
    ns = _worker()
    announced = ns["competing_update"](["198.51.100.0/25"], (64512,), "192.0.2.105")
    withdrawal = ns["competing_withdrawal"](["198.51.100.0/25"])
    for packet in (announced, withdrawal):
        try:
            ns["reject_competing_export"](2, packet[19:])
        except ns["BgpError"]:
            pass
        else:
            raise AssertionError("nonempty EOS export was accepted")
