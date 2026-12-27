import json

from tools.explorer import payload, render
from tools.inventory import PLATFORMS, read_features


def test_offline_explorer_keeps_all_examples_and_evidence_separate():
    data = payload()
    keys = {(r["p"], r["feature"]) for r in data["rows"]}
    assert len(keys) == len(data["rows"]) == len(PLATFORMS) * len(read_features())
    for r in data["rows"]:
        for i in r["refs"]:
            ref = data["sources"][i]
            assert ref["platform"] == r["p"] and r["feature"] in ref["feature"].split(",")
        for ex in r["examples"]:
            assert ex["native"]
            if ex["status"] == "Typed vector":
                assert ex["expected"]
            else:
                assert ex["source"] and ex["assumption"]
    html = render(data)
    encoded = html.partition('type="application/json">')[2].partition("</script>")[0]
    assert json.loads(encoded)["rows"] == data["rows"]


def test_offline_explorer_treats_native_data_as_inert_text():
    test = {"label": "</script><script>bad()</script>"}
    html = render(test)
    assert test["label"] not in html
    assert "innerHTML" not in html
