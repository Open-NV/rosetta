# Offline scale checks

Run `python tools/scale.py --size 5000` from an installed development checkout. The generator builds one autonomous IOS XE document at a time. It checks independent BGP neighbors, static host routes, ordered prefix lists and extended IPv4 access entries. Each case verifies the decoded row count and compares every rendered statement with the generated input in order, ignoring standalone CLI separator lines. CI repeats a smaller batch and tests rejection of an unsupported final statement.

The JSON output separates parsing from rendering and its validation pass. Timings depend on the Python interpreter, CPU load, architecture and other work on the host. Use the same environment when comparing revisions. The test is offline and synthetic. It does not estimate an appliance's forwarding capacity, TCAM consumption, convergence, rollback behavior or support for a particular number of routes.
