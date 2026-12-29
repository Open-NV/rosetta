import unittest

from lab.vyos.lacp.projection import synchronized

MAC_A = "02:00:00:00:00:0a"
MAC_B = "02:00:00:00:00:0b"


def bond(side, wanted=(0, 1)):
    local = side == "a"
    names = ("eth0", "eth1") if local else ("eth2", "eth3")
    own_mac, peer_mac = (MAC_A, MAC_B) if local else (MAC_B, MAC_A)
    own_key, peer_key = (17, 23) if local else (23, 17)
    own_priority, peer_priority = (100, 200) if local else (200, 100)
    own_port_priority, peer_port_priority = (10, 20) if local else (20, 10)
    port_base = 1 if local else 3
    active = bool(wanted)
    out = [
        "Ethernet Channel Bonding Driver: v6.1",
        "Bonding Mode: IEEE 802.3ad Dynamic link aggregation",
        "MII Status: " + ("up" if active else "down"),
        "LACP rate: fast",
        "Active Aggregator Info:",
        "\tAggregator ID: " + ("1" if active else "0"),
        "\tNumber of ports: " + str(len(wanted)),
        f"\tActor Key: {own_key}",
        f"\tPartner Key: {peer_key}",
        "\tPartner Mac Address: " + peer_mac,
    ]
    for i, name in enumerate(names):
        forwarding = i in wanted
        agg = "1" if forwarding else "N/A"
        state = "63" if forwarding else "0"
        own_port, other_port = port_base + i, (3 if local else 1) + i
        if not local:
            own_port, other_port = 3 + i, 1 + i
        out += [
            "Slave Interface: " + name,
            "MII Status: " + ("up" if (forwarding or not local) else "down"),
            "\tAggregator ID: " + agg,
            "details actor LACP pdu:",
            f"system priority: {own_priority}",
            "system mac address: " + own_mac,
            f"\tport key: {own_key}",
            f"\tport priority: {own_port_priority}",
            f"\tport number: {own_port}",
            "\tport state: " + state,
            "details partner LACP pdu:",
            f"system priority: {peer_priority}",
            "system mac address: " + peer_mac,
            f"\toper key: {peer_key}",
            f"\tport priority: {peer_port_priority}",
            f"\tport number: {other_port}",
            "\tport state: " + state,
        ]
    return "\n".join(out) + "\n"


class ProjectionTests(unittest.TestCase):
    def test_two_active(self):
        self.assertTrue(synchronized(bond("a"), bond("b"), (0, 1)))

    def test_single_active(self):
        self.assertTrue(synchronized(bond("a", (1,)), bond("b", (1,)), (1,)))

    def test_all_down_allows_peer_virtual_carrier(self):
        peer = bond("b", ()).replace("MII Status: down", "MII Status: up", 1)
        self.assertTrue(synchronized(bond("a", ()), peer, ()))

    def test_carrier_trial_requires_both_ends_down_for_the_missing_member(self):
        for i in (0, 1):
            wanted = (1 - i,)
            local, peer = bond("a", wanted), bond("b", wanted)
            with self.assertRaises(ValueError):
                synchronized(local, peer, wanted, paired=True)
            offline = peer.replace(
                f"Slave Interface: eth{i + 2}\nMII Status: up",
                f"Slave Interface: eth{i + 2}\nMII Status: down",
            )
            self.assertTrue(synchronized(local, offline, wanted, paired=True))

    def test_all_withdrawn_actor_bytes_with_both_carriers_down(self):
        local = bond("a", (1,))
        peer = bond("b", (1,)).replace(
            "Slave Interface: eth2\nMII Status: up", "Slave Interface: eth2\nMII Status: down"
        )
        for state in range(256):
            for on_local in (True, False):
                inputs = [local, peer]
                index = 0 if on_local else 1
                inputs[index] = inputs[index].replace("port state: 0", f"port state: {state}", 1)
                observed = []
                if state & 0x30:  # Either collecting or distributing disqualifies the sample.
                    with self.assertRaises(ValueError):
                        synchronized(*inputs, (1,), paired=True, withdrawn=observed)
                    self.assertEqual(observed, [])
                else:
                    self.assertTrue(synchronized(*inputs, (1,), paired=True, withdrawn=observed))
                    self.assertEqual(observed[index], str(state))
                    self.assertEqual(observed[1 - index], "0")

    def test_synchronization_alone_cannot_replace_active_forwarding(self):
        for state in range(256):
            if state == 63:
                continue
            local = bond("a").replace("port state: 63", f"port state: {state}", 1)
            with self.assertRaises(ValueError):
                synchronized(local, bond("b"), (0, 1), paired=True)

    def test_rejects_nonreciprocal_system(self):
        peer = bond("b").replace(MAC_B, "02:00:00:00:00:cc", 1)
        with self.assertRaises(ValueError):
            synchronized(bond("a"), peer, (0, 1))

    def test_rejects_defaulted_or_expired_bits(self):
        local = bond("a").replace("port state: 63", "port state: 127", 1)
        with self.assertRaises(ValueError):
            synchronized(local, bond("b"), (0, 1))

    def test_rejects_stale_inactive_bits(self):
        local = bond("a", (0,)).replace("port state: 0", "port state: 56", 1)
        with self.assertRaises(ValueError):
            synchronized(local, bond("b", (0,)), (0,))

    def test_rejects_local_withdrawal_that_is_still_up(self):
        local = bond("a", (0,)).replace(
            "Slave Interface: eth1\nMII Status: down", "Slave Interface: eth1\nMII Status: up"
        )
        with self.assertRaises(ValueError):
            synchronized(local, bond("b", (0,)), (0,))

    def test_rejects_stale_aggregator_membership(self):
        local = bond("a").replace(
            "Slave Interface: eth0\nMII Status: up\n\tAggregator ID: 1",
            "Slave Interface: eth0\nMII Status: up\n\tAggregator ID: 2",
        )
        with self.assertRaises(ValueError):
            synchronized(local, bond("b"), (0, 1))


if __name__ == "__main__":
    unittest.main()
