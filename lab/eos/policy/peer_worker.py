"""Policy experiment body appended to the existing isolated BGP codec."""

POLICY_ALLOWED_IN = "203.0.113.0/25"
POLICY_DENIED_IN = "203.0.113.128/25"
POLICY_ALLOWED_OUT = "198.51.100.0/25"
POLICY_DENIED_OUT = "198.51.100.128/25"


def policy_update(payload):
    withdrawn, announced = parse_update(payload)
    if announced and globals().get("CHECK_EXPORT_MED"):
        try:
            require_export_med(payload, 75)
        except ValueError as exc:
            raise BgpError("outbound BGP MED did not match the pinned policy") from exc
    if announced and "EXPECT_STANDARD" in globals():
        try:
            require_export_community(payload, EXPECT_STANDARD)
        except ValueError as exc:
            raise BgpError("outbound BGP communities did not match the pinned selector") from exc
    return withdrawn, announced


def make_update_many(prefixes):
    attrs = b"".join(
        (
            b"\x40\x01\x01\x00",
            b"\x40\x02\x04\x02\x01" + struct.pack("!H", LOCAL_AS),
            b"\x40\x03\x04" + ipaddress.IPv4Address(PEER_IP).packed,
        )
    )
    nlri = b"".join(encode_nlri(prefix) for prefix in prefixes)
    return encode_message(2, struct.pack("!H", 0) + struct.pack("!H", len(attrs)) + attrs + nlri)


def make_withdrawals(prefixes):
    withdrawn = b"".join(encode_nlri(prefix) for prefix in prefixes)
    return encode_message(2, struct.pack("!H", len(withdrawn)) + withdrawn + b"\x00\x00")


def exact_export_set(routes, ever_announced):
    expected = {POLICY_ALLOWED_OUT}
    return routes == expected and ever_announced == expected


def remember_updates(sock, routes, ever_announced, timeout):
    deadline = time.monotonic() + timeout
    next_keepalive = time.monotonic() + 20
    while time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_keepalive:
            sock.sendall(encode_message(4))
            next_keepalive = now + 20
        ready, _, _ = select.select([sock], [], [], min(0.5, max(0, deadline - now)))
        if not ready:
            continue
        kind, payload = recv_message(sock)
        if kind == 4:
            continue
        if kind != 2:
            raise BgpError("unexpected message while checking policy routes")
        withdrawn, announced = policy_update(payload)
        routes.difference_update(withdrawn)
        routes.update(announced)
        ever_announced.update(announced)


def wait_policy_control(sock, expected, routes, ever_announced, timeout):
    deadline = time.monotonic() + timeout
    next_keepalive = time.monotonic() + 20
    while time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_keepalive:
            sock.sendall(encode_message(4))
            next_keepalive = now + 20
        ready, _, _ = select.select([sock, sys.stdin], [], [], min(0.5, deadline - now))
        if sock in ready:
            kind, payload = recv_message(sock)
            if kind == 2:
                withdrawn, announced = policy_update(payload)
                routes.difference_update(withdrawn)
                routes.update(announced)
                ever_announced.update(announced)
            elif kind != 4:
                raise BgpError("unexpected BGP message during policy check")
        if sys.stdin in ready:
            command = sys.stdin.readline().strip()
            if command == "ABORT":
                raise BgpError("orchestrator aborted the policy check")
            if command != expected:
                raise BgpError("unexpected policy orchestration control")
            return
    raise BgpError("policy orchestration control timed out")


def run_policy_peer():
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.settimeout(12)
    try:
        listener.bind((PEER_IP, 179))
        listener.listen(1)
        event("peer_listener_ready")
        try:
            conn, peer = listener.accept()
        except socket.timeout:
            conn = socket.create_connection((EOS_IP, 179), timeout=12, source_address=(PEER_IP, 0))
            peer = conn.getpeername()
    except (OSError, socket.timeout) as exc:
        raise BgpError("could not accept the configured local EOS peer") from exc
    finally:
        listener.close()
    with conn:
        conn.settimeout(12)
        if peer[0] != EOS_IP:
            raise BgpError("BGP connection did not come from the pinned EOS address")
        establish(conn)
        event("bgp_established")
        conn.sendall(make_update_many([POLICY_ALLOWED_IN, POLICY_DENIED_IN]))
        event("peer_prefixes_sent")
        eos_routes = set()
        eos_announced = set()
        wait_policy_control(conn, "CHECK_INBOUND", eos_routes, eos_announced, 30)
        remember_updates(conn, eos_routes, eos_announced, 5)
        if not exact_export_set(eos_routes, eos_announced):
            raise BgpError("outbound BGP prefix set did not match the exact allowlist")
        event("export_policy_verified")
        wait_policy_control(conn, "WITHDRAW", eos_routes, eos_announced, 30)
        if not exact_export_set(eos_routes, eos_announced):
            raise BgpError("outbound BGP update violated the exact allowlist")
        conn.sendall(make_withdrawals([POLICY_ALLOWED_IN, POLICY_DENIED_IN]))
        event("withdraw_sent")
        wait_policy_control(conn, "FINISH", eos_routes, eos_announced, 20)
        if not exact_export_set(eos_routes, eos_announced):
            raise BgpError("outbound BGP update violated the exact allowlist")
        if globals().get("CHECK_EXPORT_MED"):
            event("export_med_75_verified")
        if "EXPECT_STANDARD" in globals():
            event("export_standard_present" if EXPECT_STANDARD else "export_standard_absent")
        event("completed")
        return 0


def main():
    try:
        return run_policy_peer()
    except Exception as exc:
        detail = str(exc) if isinstance(exc, BgpError) else type(exc).__name__
        print(f"ERROR {detail}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
