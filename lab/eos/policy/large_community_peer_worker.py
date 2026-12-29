"""Optional large-community assertion appended only to this lab worker."""

if "EXPECTED_LARGE_COMMUNITIES" not in globals():
    raise RuntimeError("large-community expectations were not pinned")

_base_policy_update = policy_update  # noqa: F821 - injected after policy_worker source
_large_community_reported = False
_base_event = event  # noqa: F821 - injected after peer codec source


def event(name):
    if name == "completed" and _large_community_reported:
        _base_event("large_community_verified")
    _base_event(name)


def policy_update(payload):
    global _large_community_reported
    withdrawn, announced = _base_policy_update(payload)
    if announced:
        try:
            require_export_large_communities(payload, EXPECTED_LARGE_COMMUNITIES)  # noqa: F821
        except ValueError as exc:
            raise BgpError(  # noqa: F821
                "outbound large-community attributes did not match the pinned set"
            ) from exc
        if not _large_community_reported:
            _large_community_reported = True
    return withdrawn, announced
