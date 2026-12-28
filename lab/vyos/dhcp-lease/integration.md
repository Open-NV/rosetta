# Integration notes

## Runner constraints

The isolated runner stages `probe.py` at `/run/rosetta.py` in the already signed VyOS guest, then invokes it from the guest console. Keep the Docker container isolated with `--network none`, one CPU, bounded memory, and the existing exact-name ownership/cleanup rules. QEMU should expose only the existing single guest Ethernet interface to a private internal hub. Do not add a host interface or uplink.

The guest MAC check in `probe.py` is fixed at `52:54:00:12:34:56`. If the lab's single-interface MAC or ISO changes, update candidate assumptions and tests deliberately before a future trial.

## Expect progress file

The external Expect wrapper writes ordered, allowlisted strings to a private scratch progress file.

1. `start <lowercase probe sha256>` before invoking the probe.
2. `login`, `shell`, and `verified` after the corresponding existing console milestones.
3. `started` after invoking the probe and seeing `ROSETTA_STARTED`.
4. `readback <comma-separated decimal masks>` on the single `ROSETTA_DHCP_READBACK` marker.
5. Capture the single final `ROSETTA_DHCP ...` line without adding any raw console text.

On failure, preserve only `fail <fixed-enum>` in the progress file and the runner return code. Do not include unfiltered console output in evidence. Keep progress and staged probe outside the repository and mode `0600`.

Then invoke `report.py SCRATCH OUTPUT_DIR RETURN_CODE` with the private scratch directory. Output creation uses exclusive files and mode `0700`. A successful JSON has fixed topology and scope claims only; its matching `running-readback.set` is candidate-limited.

## Probe markers

Success marker field order is fixed:

`offer ack address_in_pool subnet_mask router_option dns_option lease_option client_address client_default_route cleanup`

All fields except `lease_option` must be `1`. `lease_option` must equal `3600`.

Failure reasons are fixed: `preflight`, `preflight_interfaces`, `preflight_routes`, `preflight_namespace`, `configure`, `commit`, `readback`, `bridge_validation`, `namespace`, `peer_setup`, `broadcast_send`, `discover_timeout`, `offer_invalid`, `request_timeout`, `ack_invalid`, `client_address`, `client_route`, `client_readback`, `cleanup`, `internal`.

No default route is installed in the guest root namespace. The client namespace and both veth endpoints are removed after the test. The only route added is the acknowledged DHCP router as the client namespace's default route.
