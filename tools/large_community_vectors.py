"""Hand-authored positive BGP large-community model vectors."""

from __future__ import annotations


def vectors(platform, case):
    """Return independent native/model pairs for supported large-community profiles."""
    triple_a = "4200000001:100:7"
    triple_b = "4200000001:200:8"

    def group(name, profile, style, members, *, action="permit", sequence=None):
        row = {"position": 1, "action": action, "member": members}
        if sequence is not None:
            row["sequence"] = sequence
        return {
            "kind": "large-community",
            "name": name,
            "profile": profile,
            "list-type": style,
            "filter-rule": [row],
        }

    def route(name, row, profile):
        return {
            "name": name,
            "statement": [{"sequence": 10, "action": "permit", **row}],
        }

    if platform in {"iosxe", "nxos", "eos"}:
        profile = platform
        if platform == "iosxe":
            standard = f"ip large-community-list standard LC permit {triple_a} {triple_b}"
            expanded = "ip large-community-list expanded LX permit ^4200000001:.*$"
            delcmd = "set largecomm-list LC delete"
        elif platform == "nxos":
            standard = f"ip large-community-list standard LC seq 10 permit {triple_a} {triple_b}"
            expanded = 'ip large-community-list expanded LX seq 20 permit "^4200000001:.*$"'
            delcmd = "set large-community-list LC delete"
        else:
            standard = f"ip large-community-list LC permit {triple_a} {triple_b}"
            expanded = "ip large-community-list regexp LX permit ^4200000001:.*$"
            delcmd = "set large-community large-community-list LC delete"

        std_group = group(
            "LC",
            profile,
            "standard",
            [triple_a, triple_b],
            sequence=10 if platform == "nxos" else None,
        )
        exp_group = group(
            "LX",
            profile,
            "expanded",
            ["^4200000001:.*$"],
            sequence=20 if platform == "nxos" else None,
        )
        if platform == "eos":
            # EOS accepts a space-separated list of references in one match.
            exact = "match large-community LC exact_match"
            matchrow = {
                "match-large-community": {
                    "profile": profile,
                    "operator": "exact",
                    "list-refs": ["LC"],
                }
            }
            yield case(
                "largecomm-eos-match-exact",
                standard + "\nroute-map LC permit 10\n " + exact,
                **{
                    "routing-policy": {
                        "bgp-filter": [std_group],
                        "route-map": [route("LC", matchrow, profile)],
                    }
                },
            )
            yield case(
                "largecomm-eos-match-expanded",
                expanded + "\nroute-map LX permit 10\n match large-community LX",
                **{
                    "routing-policy": {
                        "bgp-filter": [exp_group],
                        "route-map": [
                            route(
                                "LX",
                                {
                                    "match-large-community": {
                                        "profile": profile,
                                        "operator": "match",
                                        "list-refs": ["LX"],
                                    }
                                },
                                profile,
                            )
                        ],
                    }
                },
            )
            yield case(
                "largecomm-eos-replace",
                "route-map LC permit 10\n set large-community " + triple_a + " " + triple_b,
                **{
                    "routing-policy": {
                        "route-map": [
                            route(
                                "LC",
                                {
                                    "set-large-community": {
                                        "profile": profile,
                                        "operation": "replace",
                                        "member": [triple_a, triple_b],
                                    }
                                },
                                profile,
                            )
                        ]
                    }
                },
            )
            yield case(
                "largecomm-eos-add",
                "route-map LC permit 10\n set large-community " + triple_a + " additive",
                **{
                    "routing-policy": {
                        "route-map": [
                            route(
                                "LC",
                                {
                                    "set-large-community": {
                                        "profile": profile,
                                        "operation": "add",
                                        "member": [triple_a],
                                    }
                                },
                                profile,
                            )
                        ]
                    }
                },
            )
            yield case(
                "largecomm-eos-delete-list",
                standard
                + "\nroute-map LC permit 10\n set large-community large-community-list LC delete",
                **{
                    "routing-policy": {
                        "bgp-filter": [std_group],
                        "route-map": [
                            route(
                                "LC",
                                {
                                    "set-large-community": {
                                        "profile": profile,
                                        "operation": "delete",
                                        "list-refs": ["LC"],
                                    }
                                },
                                profile,
                            )
                        ],
                    }
                },
            )
        else:
            marker = "exact-match"
            yield case(
                f"largecomm-{platform}-match",
                standard + f"\nroute-map LC permit 10\n match large-community LC {marker}",
                **{
                    "routing-policy": {
                        "bgp-filter": [std_group],
                        "route-map": [
                            route(
                                "LC",
                                {
                                    "match-large-community": {
                                        "profile": profile,
                                        "operator": "exact",
                                        "list-ref": "LC",
                                    }
                                },
                                profile,
                            )
                        ],
                    }
                },
            )
            yield case(
                f"largecomm-{platform}-expanded",
                expanded + "\nroute-map LX permit 10\n match large-community LX",
                **{
                    "routing-policy": {
                        "bgp-filter": [exp_group],
                        "route-map": [
                            route(
                                "LX",
                                {
                                    "match-large-community": {
                                        "profile": profile,
                                        "operator": "match",
                                        "list-ref": "LX",
                                    }
                                },
                                profile,
                            )
                        ],
                    }
                },
            )
            yield case(
                f"largecomm-{platform}-replace",
                f"route-map LC permit 10\n set large-community {triple_a} {triple_b}",
                **{
                    "routing-policy": {
                        "route-map": [
                            route(
                                "LC",
                                {
                                    "set-large-community": {
                                        "profile": profile,
                                        "operation": "replace",
                                        "member": [triple_a, triple_b],
                                    }
                                },
                                profile,
                            )
                        ]
                    }
                },
            )
            yield case(
                f"largecomm-{platform}-add",
                f"route-map LC permit 10\n set large-community {triple_a} additive",
                **{
                    "routing-policy": {
                        "route-map": [
                            route(
                                "LC",
                                {
                                    "set-large-community": {
                                        "profile": profile,
                                        "operation": "add",
                                        "member": [triple_a],
                                    }
                                },
                                profile,
                            )
                        ]
                    }
                },
            )
            yield case(
                f"largecomm-{platform}-delete",
                standard + f"\nroute-map LC permit 10\n {delcmd}",
                **{
                    "routing-policy": {
                        "bgp-filter": [std_group],
                        "route-map": [
                            route(
                                "LC",
                                {
                                    "set-large-community": {
                                        "profile": profile,
                                        "operation": "delete",
                                        "list-ref": "LC",
                                    }
                                },
                                profile,
                            )
                        ],
                    }
                },
            )
            if platform == "iosxe":
                yield case(
                    "largecomm-iosxe-clear",
                    "route-map LC permit 10\n set large-community none",
                    **{
                        "routing-policy": {
                            "route-map": [
                                route(
                                    "LC",
                                    {
                                        "set-large-community": {
                                            "profile": profile,
                                            "operation": "none",
                                        }
                                    },
                                    profile,
                                )
                            ]
                        }
                    },
                )
            else:
                yield case(
                    "largecomm-nxos-clear",
                    "route-map LC permit 10\n set large-community none",
                    **{
                        "routing-policy": {
                            "route-map": [
                                route(
                                    "LC",
                                    {
                                        "set-large-community": {
                                            "profile": profile,
                                            "operation": "none",
                                        }
                                    },
                                    profile,
                                )
                            ]
                        }
                    },
                )
        return

    if platform == "vyos":
        profile = "vyos"
        declaration = "set policy large-community-list LC rule 10 action permit\nset policy large-community-list LC rule 10 regex '^4200000001:[0-9]+:[0-9]+$'"
        definition = group("LC", profile, "expanded", ["^4200000001:[0-9]+:[0-9]+$"], sequence=10)
        prefix = "set policy route-map LC rule 10 action permit\n"
        yield case(
            "largecomm-vyos-match-expanded",
            declaration
            + "\n"
            + prefix
            + "set policy route-map LC rule 10 match large-community large-community-list LC",
            **{
                "routing-policy": {
                    "bgp-filter": [definition],
                    "route-map": [
                        route(
                            "LC",
                            {
                                "match-large-community": {
                                    "profile": profile,
                                    "operator": "match",
                                    "list-ref": "LC",
                                }
                            },
                            profile,
                        )
                    ],
                }
            },
        )
        yield case(
            "largecomm-vyos-add-two",
            prefix
            + f"set policy route-map LC rule 10 set large-community add {triple_a}\nset policy route-map LC rule 10 set large-community add {triple_b}",
            **{
                "routing-policy": {
                    "route-map": [
                        route(
                            "LC",
                            {
                                "set-large-community": {
                                    "profile": profile,
                                    "operation": "add",
                                    "member": [triple_a, triple_b],
                                }
                            },
                            profile,
                        )
                    ]
                }
            },
        )
        yield case(
            "largecomm-vyos-replace",
            prefix + f"set policy route-map LC rule 10 set large-community replace {triple_a}",
            **{
                "routing-policy": {
                    "route-map": [
                        route(
                            "LC",
                            {
                                "set-large-community": {
                                    "profile": profile,
                                    "operation": "replace",
                                    "member": [triple_a],
                                }
                            },
                            profile,
                        )
                    ]
                }
            },
        )
        yield case(
            "largecomm-vyos-delete-list",
            declaration
            + "\n"
            + prefix
            + "set policy route-map LC rule 10 set large-community delete LC",
            **{
                "routing-policy": {
                    "bgp-filter": [definition],
                    "route-map": [
                        route(
                            "LC",
                            {
                                "set-large-community": {
                                    "profile": profile,
                                    "operation": "delete",
                                    "list-ref": "LC",
                                }
                            },
                            profile,
                        )
                    ],
                }
            },
        )
        yield case(
            "largecomm-vyos-clear",
            prefix + "set policy route-map LC rule 10 set large-community none",
            **{
                "routing-policy": {
                    "route-map": [
                        route(
                            "LC",
                            {"set-large-community": {"profile": profile, "operation": "none"}},
                            profile,
                        )
                    ]
                }
            },
        )
        return

    if platform == "iosxr":
        profile = "iosxr"
        definition = "large-community-set LC\n 4200000001:100:7\nend-set"

        def xrroute(body):
            return "route-policy LC\n" + body + "\nend-policy"

        yield case(
            "largecomm-iosxr-match-wildcard",
            xrroute(
                " if large-community matches-any (4200000001:*:7) then\n  pass\n else\n  drop\n endif"
            ),
            **{
                "routing-policy": {
                    "route-policy": [
                        {
                            "name": "LC",
                            "match-large-community": {
                                "profile": profile,
                                "operator": "matches-any",
                                "member": ["4200000001:*:7"],
                            },
                        }
                    ]
                }
            },
        )
        xr_group = {
            "kind": "large-community",
            "name": "LC",
            "profile": profile,
            "list-type": "standard",
            "filter-rule": [{"position": 1, "member": ["4200000001:100:7"]}],
        }
        yield case(
            "largecomm-iosxr-match-set",
            definition
            + "\n"
            + xrroute(" if large-community matches-every LC then\n  pass\n else\n  drop\n endif"),
            **{
                "routing-policy": {
                    "bgp-filter": [xr_group],
                    "route-policy": [
                        {
                            "name": "LC",
                            "match-large-community": {
                                "profile": profile,
                                "operator": "matches-every",
                                "list-ref": "LC",
                            },
                        }
                    ],
                }
            },
        )
        yield case(
            "largecomm-iosxr-replace",
            xrroute(f" set large-community ({triple_a}, {triple_b})\n pass"),
            **{
                "routing-policy": {
                    "route-policy": [
                        {
                            "name": "LC",
                            "set-large-community": {
                                "profile": profile,
                                "operation": "replace",
                                "member": [triple_a, triple_b],
                            },
                        }
                    ]
                }
            },
        )
        yield case(
            "largecomm-iosxr-add",
            xrroute(f" set large-community ({triple_a}) additive\n pass"),
            **{
                "routing-policy": {
                    "route-policy": [
                        {
                            "name": "LC",
                            "set-large-community": {
                                "profile": profile,
                                "operation": "add",
                                "member": [triple_a],
                            },
                        }
                    ]
                }
            },
        )
        yield case(
            "largecomm-iosxr-delete-except-wildcard",
            xrroute(" delete large-community not in (4200000001:*:7)\n pass"),
            **{
                "routing-policy": {
                    "route-policy": [
                        {
                            "name": "LC",
                            "set-large-community": {
                                "profile": profile,
                                "operation": "delete-except",
                                "member": ["4200000001:*:7"],
                            },
                        }
                    ]
                }
            },
        )
        yield case(
            "largecomm-iosxr-clear",
            xrroute(" delete large-community all\n pass"),
            **{
                "routing-policy": {
                    "route-policy": [
                        {
                            "name": "LC",
                            "set-large-community": {"profile": profile, "operation": "none"},
                        }
                    ]
                }
            },
        )
