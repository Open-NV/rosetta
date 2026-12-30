"""Keep the short GitHub overview in sync with offline configuration coverage."""

import csv
import io

NAMES = {
    "ios": "Cisco IOS",
    "iosxe": "Cisco IOS XE (standalone)",
    "iosxe_sdwan": "Cisco IOS XE (SD-WAN managed)",
    "nxos": "Cisco NX-OS",
    "iosxr": "Cisco IOS XR",
    "eos": "Arista EOS",
    "sonic": "SONiC",
    "vyos": "VyOS",
}
START = "<!-- BEGIN OS TABLES -->"
END = "<!-- END OS TABLES -->"


def readme_tables(markdown, gaps):
    """Replace just the OS tables. Only count modeled, in-scope examples."""
    if markdown.count(START) != 1 or markdown.count(END) != 1:
        raise ValueError("Expected one marked region for README feature tables")
    before, body = markdown.split(START)
    _, after = body.split(END)
    by_system = {key: {} for key in NAMES}
    for row in csv.DictReader(io.StringIO(gaps)):
        if row["primary_case"] != "typed fragment" or row["lab_plan"] in {"-", "N"}:
            continue
        groups = by_system[row["platform"]]
        groups.setdefault(row["domain"], []).append(row["feature"])

    lines = [
        "| Operating system | Rosetta name | Features with examples |",
        "|---|---|---:|",
    ]
    for key, name in NAMES.items():
        count = sum(map(len, by_system[key].values()))
        lines.append(f"| {name} | `{key}` | {count} |")
    lines.extend(
        [
            "",
            "## Supported features by operating system",
            "",
            "Open a table to see which features Rosetta can read and write. Each has at least one tested configuration example. Some settings work only on their original system. Device testing varies by feature and software version.",
            "",
        ]
    )
    for key, name in NAMES.items():
        lines.extend(
            [
                "<details>",
                f"<summary><strong>{name}</strong></summary>",
                "",
                "| Area | Features |",
                "|---|---|",
            ]
        )
        for area, features in by_system[key].items():
            values = " · ".join(features)
            lines.append(f"| {area} | {values} |")
        lines.extend(
            [
                "",
                f"[Examples and test results for {name}](inventory/platforms/{key}.md)",
                "",
                "</details>",
                "",
            ]
        )
    return before + START + "\n" + "\n".join(lines) + END + after
