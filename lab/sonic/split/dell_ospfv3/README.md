# OSPFv3 over a private virtual Ethernet link

The [translation example](../../../../docs/sonic-dell-ospfv3.md) converts two synthetic Dell router configurations to FRR files. The guest runs the copy of FRR shipped in the pinned community SONiC VS image. It does not run a Dell switch image.

From the development checkout, run the offline checks with no guests.

```sh
python -m pytest -q tests/opennv/test_sonic_dell_ospfv3_lab.py
```

With the [verified local image](../../README.md), run the trial from the repository root.

```sh
python -m lab.sonic.split.dell_ospfv3.run
```

[The runner](run.py) verifies the image ID, fixtures, guest programs and translated inputs. Two separate routing processes share a single bounded guest with no external network or host mounts. The runner removes its own container after the trial. The peer observations contain only selected routing settings, carrier checks and endpoint measurements.

| State on the blue port | Remote routes at both ends | IPv6 echoes |
|---|---|---|
| Starting configuration | Installed | 3 each way |
| Passive | Withdrawn | Both lookups unreachable |
| Active again | Installed | 3 each way |
| New area on blue only | Withdrawn | Both lookups unreachable |
| Original area restored | Installed | 3 each way |

The [completed run](../../../../fixtures/captures/sonic/split/dell-ospfv3/trial-2.json) checked both neighbors and routes again after a delay at each stage. Ethernet stayed up. The [earlier run](../../../../fixtures/captures/sonic/split/dell-ospfv3/trial-1.json) stopped on direct area reassignment. Its input digest is reproducible. The exact first host wrapper revision is unverified. The [record of both attempts](../../../../fixtures/captures/sonic/split/dell-ospfv3/provenance.json) pins the successful runner and identifies each guest input.

The [tests](../../../../tests/opennv/test_sonic_dell_ospfv3_lab.py) compare proposed changes and rollbacks with the commands used here and in the [timer trials](../link/README.md). The test leaves daemon startup, persistence, transit forwarding and physical switch behavior open.
