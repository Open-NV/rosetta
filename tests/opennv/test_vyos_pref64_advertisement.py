import ipaddress
import struct

import pytest

from lab.vyos.pref64.advertisement import decode

SOURCE_MAC = bytes.fromhex("525400123456")
DESTINATION_MAC = bytes.fromhex("333300000001")
SOURCE_IP = ipaddress.IPv6Address("fe80::1234").packed
DESTINATION_IP = ipaddress.IPv6Address("ff02::1").packed


def checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\0"
    total = sum(int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def pref64(prefix: str, lifetime_units: int, plc: int | None = None) -> bytes:
    network = ipaddress.IPv6Network(prefix)
    plc = {96: 0, 64: 1, 56: 2, 48: 3, 40: 4, 32: 5}[network.prefixlen] if plc is None else plc
    value = (lifetime_units << 3) | plc
    return bytes((38, 2)) + value.to_bytes(2, "big") + network.network_address.packed[:12]


def ra(
    options: bytes = b"",
    *,
    source: bytes = SOURCE_IP,
    destination: bytes = DESTINATION_IP,
    reachable_time: int = 0,
    retrans_timer: int = 0,
) -> bytes:
    fixed_body = struct.pack("!BBHII", 64, 0, 1800, reachable_time, retrans_timer)
    icmp = bytearray(b"\x86\x00\x00\x00" + fixed_body + options)
    pseudo = source + destination + len(icmp).to_bytes(4, "big") + b"\0\0\0\x3a"
    icmp[2:4] = checksum(pseudo + icmp).to_bytes(2, "big")
    ipv6 = struct.pack("!IHBB16s16s", 6 << 28, len(icmp), 58, 255, source, destination) + icmp
    return DESTINATION_MAC + SOURCE_MAC + b"\x86\xdd" + ipv6


def test_decodes_rfc_prefix_lengths_lifetime_and_withdrawal() -> None:
    frame = ra(
        pref64("64:ff9b::/96", 8191)
        + pref64("2001:db8:1200::/40", 0)
        + pref64("2001:db8:6400::/64", 7)
    )
    assert decode(frame) == {
        "64:ff9b::/96": 65528,
        "2001:db8:1200::/40": 0,
        "2001:db8:6400::/64": 56,
    }


def test_decodes_all_six_plc_values_with_nonzero_ra_timers() -> None:
    expected = {
        "2001:db8:abcd:ef01:2345:6789::/96": 8,
        "2001:db8:abcd:ef01::/64": 16,
        "2001:db8:ab00::/56": 24,
        "2001:db8:abcd::/48": 32,
        "2001:db8:ab00::/40": 40,
        "2001:db8::/32": 48,
    }
    options = b"".join(
        pref64(prefix, units)
        for prefix, units in (
            ("2001:db8:abcd:ef01:2345:6789::/96", 1),
            ("2001:db8:abcd:ef01::/64", 2),
            ("2001:db8:ab00::/56", 3),
            ("2001:db8:abcd::/48", 4),
            ("2001:db8:ab00::/40", 5),
            ("2001:db8::/32", 6),
        )
    )
    assert decode(ra(options, reachable_time=30_000, retrans_timer=1_000)) == expected


def test_decodes_independent_literal_checksummed_ra_vector() -> None:
    # Literal Ethernet frame; checksum and full 16-byte RA fixed body were
    # calculated independently of the packet-building helpers above.
    frame = bytes.fromhex(
        "33330000000152540012345686dd"
        "6000000000203aff"
        "fe800000000000000000000000001234"
        "ff020000000000000000000000000001"
        "8600"
        "8379"
        "40 00 0708 00007530 000003e8"
        "26 02 0050 0064ff9b0000000000000000"
    )
    assert decode(frame) == {"64:ff9b::/96": 80}


def test_skips_well_formed_ordinary_options_and_allows_empty_result() -> None:
    slla = bytes((1, 1)) + bytes.fromhex("525400abcdef")
    assert decode(ra(slla)) == {}


@pytest.mark.parametrize(
    "options",
    [
        b"\x01",  # partial option header
        b"\x01\x00",  # zero length
        b"\x01\x02" + b"\0" * 6,  # truncated option
        b"\x26\x01" + b"\0" * 6,  # PREF64 with wrong length
        pref64("64:ff9b::/96", 1, plc=6),  # reserved PLC
        pref64("64:ff9b::/96", 1) + pref64("64:ff9b::/96", 2),  # duplicate
    ],
)
def test_rejects_invalid_options(options: bytes) -> None:
    with pytest.raises(ValueError, match="^invalid Router Advertisement frame$"):
        decode(ra(options))


def test_rejects_nonzero_prefix_padding() -> None:
    option = bytearray(pref64("2001:db8::/32", 2))
    option[10] = 1
    with pytest.raises(ValueError):
        decode(ra(bytes(option)))


def test_rejects_eight_byte_ra_with_valid_icmp_checksum() -> None:
    short_icmp = bytearray(b"\x86\0\0\0\0\0\0\0")
    pseudo = SOURCE_IP + DESTINATION_IP + len(short_icmp).to_bytes(4, "big") + b"\0\0\0\x3a"
    short_icmp[2:4] = checksum(pseudo + short_icmp).to_bytes(2, "big")
    ipv6 = (
        struct.pack("!IHBB16s16s", 6 << 28, len(short_icmp), 58, 255, SOURCE_IP, DESTINATION_IP)
        + short_icmp
    )
    frame = DESTINATION_MAC + SOURCE_MAC + b"\x86\xdd" + ipv6
    with pytest.raises(ValueError, match="^invalid Router Advertisement frame$"):
        decode(frame)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda f: b"\x00" + f[1:],  # destination MAC
        lambda f: f[:6] + b"\x00" * 6 + f[12:],  # source MAC
        lambda f: f[:12] + b"\x81\x00" + f[14:],  # VLAN tagged
        lambda f: f[:14] + bytes((0x40,)) + f[15:],  # wrong IP version
        lambda f: f[:14] + f[14:18] + b"\x00\x01" + f[20:],  # wrong payload length
        lambda f: f[:20] + b"\x06" + f[21:],  # extension header / wrong NH
        lambda f: f[:21] + b"\xfe" + f[22:],  # wrong hop limit
        lambda f: f[:22] + b"\x20\x01" + f[24:],  # global source, not link-local
        lambda f: f[:38] + b"\x20\x01" + f[40:],  # wrong destination
        lambda f: f[:-1] + bytes((f[-1] ^ 1,)),  # checksum
        lambda f: f[:54] + b"\x85" + f[55:],  # not RA
        lambda f: f[:55] + b"\x01" + f[56:],  # nonzero ICMP code
    ],
)
def test_rejects_out_of_scope_or_corrupt_frames(mutation) -> None:
    with pytest.raises(ValueError, match="^invalid Router Advertisement frame$"):
        decode(mutation(ra(pref64("64:ff9b::/96", 1))))


class Listener:
    def __init__(self, frames):
        self.frames = iter(frames)

    def settimeout(self, timeout):
        assert 0 < timeout <= 55

    def recv(self, size):
        assert size == 4096
        try:
            return next(self.frames)
        except StopIteration:
            raise TimeoutError from None


def test_receive_checks_the_complete_option_set_in_one_advertisement():
    from lab.vyos.pref64_wire import probe

    options = [pref64(prefix, lifetime // 8) for prefix, lifetime in probe.EXPECTED.items()]
    good = ra(b"".join(reversed(options)))
    assert probe.receive(Listener([b"", good[:54], good])) == probe.EXPECTED
    for frames, reason in (
        ([], "timeout"),
        ([good[:54] + b"\x85" + good[55:]], "timeout"),
        ([ra(b"".join(options[:3])), ra(b"".join(options[3:]))], "options"),
        ([good[:-1]], "decode"),
    ):
        with pytest.raises(probe.ObservationError, match=reason):
            probe.receive(Listener(frames))


def test_zip_and_probe_share_the_fixed_candidate():
    import io
    import zipfile

    from lab.vyos.pref64_wire import bundle, probe

    raw = bundle.archive()
    assert raw == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.namelist() == ["__main__.py", "fixed.py", "advertisement.py"]
        for name, path in bundle.MEMBERS:
            assert z.read(name) == path.read_bytes()
    assert {
        row[6]: int(row[8]) if len(row) == 9 else 65528
        for row in probe.fixed.EXPECTED
        if row[5] == "nat64prefix"
    } == probe.EXPECTED
