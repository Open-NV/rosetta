"""Measure MAC learning with marked Ethernet frames on private lab peers."""

import os
import select
import socket
import time

if __package__:
    from lab.eos.fdb.frames import COUNT, ENDPOINTS, peers


def sample(trial):
    if not 1 <= trial <= 9:
        raise ValueError("trial must be from 1 through 9")
    peers()
    sockets = {}
    try:
        for name in ENDPOINTS:
            sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
            sockets[name] = sock
            sock.bind((name, 0))

        senders = (sockets["labsw2"], sockets["labsw3"])
        listeners = {sockets[name]: name for name in ("labsw2", "labsw3", "labsw5", "labsw6")}
        trainer = sockets["labsw4"]
        training_seen = [set(), set()]
        reply_seen = [[set() for _ in listeners] for _ in senders]
        unexpected = 0
        marker = b"ROSETTA-LEARN-%04x-" % trial + os.urandom(16)
        broadcast = "ffffffffffff"
        probe_source = "02000000ff04"
        training_frames = {}
        reply_frames = {}

        # Each sender has one trial-specific source address. Frames retain
        # independent markers so repeats can be distinguished and counted.
        for source_index, sock in enumerate(senders):
            for seq in range(COUNT):
                source = "0200aa%04x%02x" % (trial, source_index + 2)
                frame = (
                    bytes.fromhex(broadcast + source + "88b5")
                    + marker
                    + b"T"
                    + bytes([source_index, seq])
                    + bytes(24)
                )
                training_frames[frame] = (source_index, seq)
                if sock.send(frame) != len(frame):
                    raise RuntimeError("short transmission")
                time.sleep(0.02)

        # Count the training broadcasts arriving on the fourth switch port.
        training_end = time.monotonic() + 0.25
        while time.monotonic() < training_end:
            ready = select.select([trainer], [], [], max(0, training_end - time.monotonic()))[0]
            for sock in ready:
                data, info = sock.recvfrom(256)
                if (
                    info[2] == socket.PACKET_OUTGOING
                    or len(data) < 14
                    or not data[14:].startswith(marker + b"T")
                ):
                    continue
                match = training_frames.get(data)
                if match is None:
                    unexpected += 1
                elif match[1] in training_seen[match[0]]:
                    unexpected += 1
                else:
                    training_seen[match[0]].add(match[1])

        time.sleep(1)

        # Probe each learned source independently from port 4.
        for source_index in range(len(senders)):
            for seq in range(COUNT):
                learned_source = "0200aa%04x%02x" % (trial, source_index + 2)
                frame = (
                    bytes.fromhex(learned_source + probe_source + "88b5")
                    + marker
                    + b"R"
                    + bytes([source_index, seq])
                    + bytes(24)
                )
                reply_frames[frame] = (source_index, seq)
                if trainer.send(frame) != len(frame):
                    raise RuntimeError("short transmission")
                time.sleep(0.02)

        reply_end = time.monotonic() + 1.25
        while time.monotonic() < reply_end:
            ready = select.select(list(listeners), [], [], max(0, reply_end - time.monotonic()))[0]
            for sock in ready:
                data, info = sock.recvfrom(256)
                if (
                    info[2] == socket.PACKET_OUTGOING
                    or len(data) < 14
                    or not data[14:].startswith(marker + b"R")
                ):
                    continue
                match = reply_frames.get(data)
                if match is None:
                    unexpected += 1
                    continue
                stream, seq = match
                listener_index = list(listeners.values()).index(listeners[sock])
                seen = reply_seen[stream][listener_index]
                if seq in seen:
                    unexpected += 1
                else:
                    seen.add(seq)

        return {
            "training": [len(seen) for seen in training_seen],
            "replies": [[len(seen) for seen in stream] for stream in reply_seen],
            "unexpected": unexpected,
        }
    finally:
        for sock in sockets.values():
            sock.close()
