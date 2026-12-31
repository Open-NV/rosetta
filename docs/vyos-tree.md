# Read and write nested VyOS configuration

VyOS can show the same settings as nested blocks or as a list of `set` commands. Rosetta recognizes both forms when you select `vyos`. Use `--vyos-tree` to write blocks. The default output remains a list of commands.

## Try a tagged Ethernet link

[This branch configuration](../examples/vyos-branch.boot) puts IPv4 and IPv6 on VLAN 410.

```text
interfaces {
    ethernet eth0 {
        description "Branch WAN"
        vif 410 {
            address 198.51.100.2/30
            address 2001:db8:410::2/64
        }
    }
}
```

From the repository root with Rosetta installed, convert it to [OpenConfig JSON](openconfig.md). Then recreate the blocks and compare the files.

```sh
rosetta parse vyos examples/vyos-branch.boot --openconfig > branch.json
rosetta translate vyos branch.json --openconfig --vyos-tree > branch.cfg
diff -u examples/vyos-branch.boot branch.cfg
```

To see how the same link would look on Arista EOS, supply the target port name.

```sh
rosetta translate eos branch.json --openconfig --rename-interface eth0=Ethernet1
```

```text
interface Ethernet1
 description Branch WAN
!
interface Ethernet1.410
 encapsulation dot1q vlan 410
 ip address 198.51.100.2/30
 ipv6 address 2001:db8:410::2/64
!
```

Review the target's routing mode, VLAN availability and physical interface settings before trying the commands in a lab. For RIP, routing policies and other features outside Rosetta's OpenConfig subset, omit `--openconfig` on both commands. In Python, use `render` for the nested form.

```python
from pathlib import Path
from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_tree import render

device = parse("vyos", Path("examples/vyos-branch.boot").read_text())
print(translate("vyos", device))  # set commands
print(render(device))             # nested blocks
```

## What a block can represent

The [VyOS CLI guide](https://docs.vyos.io/en/1.5/cli.html) describes the active configuration, pending edits and saved `/config/config.boot`. Use an authorized copy of a complete supported subtree, including its top-level keyword. Rosetta does not contact the router. Keep inputs and translations private because both may include sensitive values.

- Use one node per line with braces for nested settings. The [pinned VyOS path index](../opennv_rosetta/yang/vyos-paths.json) distinguishes an interface name, a flag and a value. It also identifies lists such as repeated interface addresses.
- Double quotes can contain spaces and braces. Standalone `//` comments, including release metadata, are excluded from the model. The original input remains available through `inspect("vyos", text).native()`.
- Duplicate single-value settings, unbalanced blocks, unknown paths, mixed command and block input and unrecognized quoting stop parsing. A path in the index can still be outside the typed model. Use `rosetta audit vyos FILE` to check the file privately. It reports source line ranges and groups nested settings by top-level block.
- Output is a configuration fragment. It does not include the migration metadata needed to replace an installed boot file. Review the generated commands and keep a recovery copy.

Rosetta reads its own generated blocks back and compares them with the requested data before printing them. Some command lists carry more information than a tree can show. For example, the [REST example](vyos-platform.md) can explicitly enable the parent before setting `strict`. A single nested block loses that distinction. Firewall rules can also interleave conditions from different branches. If grouping the conditions changes their recorded order, the conversion stops. Use the ordinary `set` output in these cases.

## What we checked

[Offline tests](../tests/opennv/test_vyos_tree.py) preserved the model for 257 of 258 typed examples and 74 of 76 [previously saved VyOS command lists](../fixtures/captures/vyos/). Rosetta stopped on the explicit REST parent and on two saved files with interleaved firewall conditions. These counts refer to files and examples, not distinct features.

On the [third live attempt](../lab/vyos/brace/), the router returned all seven selected settings in both formats after commit. The NTP server appeared without quotes in the command list. The two earlier timeouts remain recorded. Complete boot-file replacement, reboot persistence and forwarding still need testing.
