from __future__ import annotations

import json
import socket
import urllib.error

import pytest

from tools import audit_sources


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200, url: str = "https://www.cisco.com/doc"):
        self.body = body
        self.status = status
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def geturl(self):
        return self.url

    def getcode(self):
        return self.status

    def read(self, size=-1):
        return self.body[:size]


class FakeOpener:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def open(self, request, timeout):
        self.calls.append((request, timeout))
        if self.error:
            raise self.error
        return self.response


def test_inventory_groups_same_url_without_fragment_and_has_id_location(tmp_path):
    fixture_dir = tmp_path / "fixtures" / "research"
    fixture_dir.mkdir(parents=True)
    (tmp_path / "fixtures" / "hardware").mkdir()
    (fixture_dir / "ios.json").write_text(
        json.dumps(
            [
                {"id": "ios-one", "source": "https://www.cisco.com/doc#section-a"},
                {"id": "ios-two", "source": "https://www.cisco.com/doc#section-b"},
            ]
        )
        + "\n"
    )
    rows = audit_sources.inventory(tmp_path)
    assert len(rows) == 1
    assert rows[0].url == "https://www.cisco.com/doc"
    assert [ref.case_id for ref in rows[0].references] == ["ios-one", "ios-two"]
    assert all(ref.line > 0 for ref in rows[0].references)


def test_inventory_reads_research_hardware_and_operations_json(tmp_path):
    for directory in ("research", "hardware", "operations"):
        folder = tmp_path / "fixtures" / directory
        folder.mkdir(parents=True)
        (folder / "ios.json").write_text(
            '[{"id":"ios-case","source":"https://www.cisco.com/doc"}]\n'
        )
    (tmp_path / "fixtures" / "typed").mkdir()
    (tmp_path / "fixtures" / "typed" / "ignored.json").write_text(
        '[{"id":"ignored","source":"https://www.cisco.com/elsewhere"}]'
    )
    rows = audit_sources.inventory(tmp_path)
    assert len(rows) == 1
    assert len(rows[0].references) == 3


def test_check_url_accepts_nonempty_200_and_bounds_read():
    opener = FakeOpener(FakeResponse(b"x" * 100))
    status, count = audit_sources.check_url(
        "https://www.cisco.com/doc", max_bytes=12, opener=opener
    )
    assert (status, count) == ("reachable-nonempty-200", 12)
    assert opener.calls[0][1] == audit_sources.DEFAULT_TIMEOUT


def test_check_url_flags_zero_byte_200():
    status, count = audit_sources.check_url(
        "https://www.cisco.com/doc", opener=FakeOpener(FakeResponse(b""))
    )
    assert (status, count) == ("zero-byte-200", 0)


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (404, "confirmed-404"),
        (403, "unresolved-403"),
        (429, "unresolved-429"),
        (500, "unresolved-http-500"),
    ],
)
def test_check_url_distinguishes_http_statuses(code, expected):
    error = urllib.error.HTTPError("https://www.cisco.com/doc", code, "status", {}, None)
    status, count = audit_sources.check_url(
        "https://www.cisco.com/doc", opener=FakeOpener(error=error)
    )
    assert (status, count) == (expected, None)


def test_check_url_distinguishes_timeout_and_network_error():
    status, _ = audit_sources.check_url(
        "https://www.cisco.com/doc", opener=FakeOpener(error=socket.timeout())
    )
    assert status == "unresolved-timeout"
    status, _ = audit_sources.check_url(
        "https://www.cisco.com/doc",
        opener=FakeOpener(error=urllib.error.URLError("offline")),
    )
    assert status == "unresolved-network-error"


@pytest.mark.parametrize(
    "url",
    [
        "http://www.cisco.com/doc",
        "https://unknown.example/doc",
        "https://user:password@www.cisco.com/doc",
    ],
)
def test_check_url_never_requests_unsupported_or_credential_urls(url):
    opener = FakeOpener(FakeResponse(b"body"))
    status, count = audit_sources.check_url(url, opener=opener)
    assert status.startswith("unresolved-")
    assert count is None
    assert opener.calls == []


def test_check_url_rejects_unsafe_final_url():
    opener = FakeOpener(FakeResponse(b"body", url="https://outside.example/doc"))
    status, count = audit_sources.check_url("https://www.cisco.com/doc", opener=opener)
    assert (status, count) == ("unresolved-unsafe-final-url", None)


def test_cli_defaults_to_offline_and_writes_optional_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        audit_sources,
        "inventory",
        lambda: (
            audit_sources.AuditRow(
                "https://www.cisco.com/doc",
                (
                    audit_sources.Reference(
                        "fixtures/research/ios.json", 2, "ios-case", "https://www.cisco.com/doc"
                    ),
                ),
            ),
        ),
    )
    monkeypatch.setattr(
        audit_sources,
        "check_url",
        lambda *_args, **_kwargs: pytest.fail("network check should be opt-in"),
    )
    report = tmp_path / "reports" / "sources.json"
    assert audit_sources.main(["--report", str(report)]) == 0
    output = capsys.readouterr().out
    assert "Network checked: no" in output
    assert "fixtures/research/ios.json:2#ios-case" in output
    data = json.loads(report.read_text())
    assert data[0]["status"] == "not-checked"


def test_limits_are_bounded():
    with pytest.raises(ValueError):
        audit_sources.check_url("https://www.cisco.com/doc", timeout=11)
    with pytest.raises(ValueError):
        audit_sources.check_url("https://www.cisco.com/doc", max_bytes=65537)


def test_redirect_handler_blocks_unpinned_redirects():
    handler = audit_sources.PinnedRedirectHandler()
    with pytest.raises(audit_sources.RedirectBlocked):
        handler.redirect_request(None, None, 302, "Found", {}, "https://outside.example/doc")


def test_throttled_origin_is_not_retried(monkeypatch):
    calls = []

    def probe(url, **options):
        calls.append(url)
        return ("unresolved-429", None) if "cisco.com" in url else ("reachable-nonempty-200", 18)

    monkeypatch.setattr(audit_sources, "check_url", probe)
    urls = ["https://www.cisco.com/a", "https://www.cisco.com/b", "https://www.arista.com/c"]
    rows = tuple(audit_sources.AuditRow(url, ()) for url in urls)
    result = audit_sources.audit(rows, timeout=1, max_bytes=30)
    assert calls == [urls[0], urls[2]]
    assert result[1].status == "unresolved-throttled-host"


def test_reject_nonstandard_port():
    opener = FakeOpener(FakeResponse(b"ok"))
    assert (
        audit_sources.check_url("https://www.arista.com:8123/doc", opener=opener)[0]
        == "unresolved-unsupported-port"
    )
    assert not opener.calls


def test_untrusted_certificate_does_not_trigger_insecure_fallback():
    import ssl

    error = urllib.error.URLError(ssl.SSLCertVerificationError("test untrusted issuer"))
    opener = FakeOpener(error=error)
    result = audit_sources.check_url("https://www.arista.com/page", opener=opener)
    assert result == ("unresolved-certificate", None)
    assert len(opener.calls) == 1


def test_macos_missing_python_bundle_uses_system_ca_when_present(monkeypatch):
    import ssl
    from types import SimpleNamespace

    calls = []
    monkeypatch.setattr(audit_sources.sys, "platform", "darwin")
    monkeypatch.setattr(
        ssl, "get_default_verify_paths", lambda: SimpleNamespace(cafile=None, capath=None)
    )
    monkeypatch.setattr(
        audit_sources.Path, "is_file", lambda path: str(path) == "/etc/ssl/cert.pem"
    )
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

    def create(**kwargs):
        calls.append(kwargs)
        return context

    monkeypatch.setattr(ssl, "create_default_context", create)
    audit_sources._opener()
    assert calls == [{"cafile": "/etc/ssl/cert.pem"}]
    monkeypatch.setenv("SSL_CERT_FILE", "/explicit/issuer.pem")
    audit_sources._opener()
    assert len(calls) == 1


@pytest.mark.parametrize(
    "title",
    ["Client Challenge", "Just a moment...", "Access Denied", "Attention Required! | Cloudflare"],
)
def test_successful_status_with_challenge_title_is_unresolved(title):
    url = "https://developer.cisco.com/docs/sdwan/basic-management-examples/"
    body = f"<html><TITLE class='test'>\n{title}  </TITLE></html>".encode()
    status, count = audit_sources.check_url(url, opener=FakeOpener(FakeResponse(body, url=url)))
    assert (status, count) == ("unresolved-access-page", len(body))


def test_reference_to_a_challenge_in_documentation_is_not_a_challenge_title():
    body = b"<title>IP security</title><p>Client Challenge</p>"
    status, count = audit_sources.check_url(
        "https://www.arista.com/en/um-eos/", opener=FakeOpener(FakeResponse(body))
    )
    assert (status, count) == ("reachable-nonempty-200", len(body))
