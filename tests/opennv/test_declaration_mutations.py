"""Exercise both the direct profile API and schema-backed translation."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, parse, translate
from opennv_rosetta.profiles import FEATURES
from opennv_rosetta.render import normalized


def cases():
    fixtures = Path(__file__).parents[2] / "fixtures/typed"
    families = ("xrsid-", "hostapp-", "eventreg-", "provision-", "filesvc-", "l2fwd-", "vyqueue-")
    for platform in PLATFORMS:
        for row in json.loads((fixtures / (platform + ".json")).read_bytes()):
            if not row["id"].startswith(families):
                continue
            original = row["expected"][ROOT]
            for key in sorted(original.keys() & FEATURES.keys()):
                yield pytest.param(
                    platform, key, original, id=platform + "-" + row["id"] + "-" + key
                )


def locations(model, path=()):
    if isinstance(model, dict):
        items = model.items()
    elif isinstance(model, list):
        items = enumerate(model)
    else:
        return
    for name, value in items:
        yield (*path, name)
        yield from locations(value, (*path, name))


def substitute(original, path, replacement):
    changed = deepcopy(original)
    parent = changed
    for name in path[:-1]:
        parent = parent[name]
    parent[path[-1]] = replacement
    return changed


@pytest.mark.parametrize("platform,key,original", list(cases()))
def test_invalid_or_changed_values_have_a_defined_outcome(platform, key, original):
    """Wrong types must not raise arbitrary Python exceptions or change meaning on output."""
    feature = FEATURES[key]
    feature.validate(original[key])
    for path in locations(original[key]):
        for value in (None, [], {}, False, "", 1, "name\nother"):
            updated = substitute(original[key], path, value)
            proposed = {ROOT: {**original, key: updated}}
            try:
                feature.validate(updated)
            except ConfigError:
                # Public translation must not bypass the profile constraints.
                with pytest.raises(ConfigError):
                    translate(platform, proposed)
                continue
            try:
                text = translate(platform, proposed)
            except ConfigError:
                # Schema or device scope can impose additional restrictions.
                continue
            assert normalized(parse(platform, text)) == normalized(proposed), path
