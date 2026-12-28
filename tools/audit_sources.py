"""Audit fixture documentation links without network access by default."""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

BASE = Path(__file__).resolve().parents[1]
FIXTURE_DIRS = ("fixtures/research", "fixtures/hardware", "fixtures/operations")
ALLOWED_HOSTS = frozenset(
    {
        "community.cisco.com",
        "developer.cisco.com",
        "docs.vyos.io",
        "github.com",
        "www.arista.com",
        "aristanetworks.github.io",
        "www.cisco.com",
    }
)
DEFAULT_TIMEOUT = 5.0
MAX_TIMEOUT = 10.0
DEFAULT_MAX_BYTES = 32768
MAX_BYTES = 65536


@dataclass(frozen=True)
class Reference:
    file: str
    line: int
    case_id: str
    source: str


@dataclass(frozen=True)
class AuditRow:
    url: str
    references: tuple[Reference, ...]
    status: str = "not-checked"
    bytes_read: int | None = None


class RedirectBlocked(Exception):
    """A redirect left HTTPS or the pinned public documentation hosts."""


def canonical_url(source: str) -> str:
    """Remove URL fragments so identical documents are checked once."""
    parts = urlsplit(source)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))


def validate_url(source: str) -> None:
    parts = urlsplit(source)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        raise ValueError("unsupported-host-or-scheme")
    if parts.username is not None or parts.password is not None:
        raise ValueError("credentials-in-url")
    if parts.port not in (None, 443):
        raise ValueError("unsupported-port")
    if not parts.path.startswith("/") or any(ord(c) < 33 for c in source):
        raise ValueError("invalid-path")


def _id_lines(text: str) -> dict[str, int]:
    result = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith('"id"') and ":" in stripped:
            try:
                value = json.loads("{" + stripped.rstrip(",") + "}")
            except json.JSONDecodeError:
                continue
            case_id = value.get("id")
            if isinstance(case_id, str):
                result[case_id] = line_number
    return result


def inventory(root: Path = BASE) -> tuple[AuditRow, ...]:
    """Read research, hardware and operational JSON fixtures into deterministic URL groups."""
    grouped: dict[str, list[Reference]] = defaultdict(list)
    for directory in FIXTURE_DIRS:
        for path in sorted((root / directory).glob("*.json")):
            text = path.read_text(encoding="utf-8")
            cases = json.loads(text)
            if not isinstance(cases, list):
                raise ValueError(f"fixture root is not a list: {path}")
            id_lines = _id_lines(text)
            for case in cases:
                if not isinstance(case, dict) or not isinstance(case.get("source"), str):
                    continue
                case_id = case.get("id")
                if not isinstance(case_id, str):
                    case_id = "<missing-id>"
                source = case["source"]
                grouped[canonical_url(source)].append(
                    Reference(
                        file=path.relative_to(root).as_posix(),
                        line=id_lines.get(case_id, 1),
                        case_id=case_id,
                        source=source,
                    )
                )
    return tuple(
        AuditRow(url, tuple(sorted(refs, key=lambda r: (r.file, r.line, r.case_id))))
        for url, refs in sorted(grouped.items())
    )


class PinnedRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            validate_url(newurl)
        except ValueError as exc:
            raise RedirectBlocked("redirect target is outside the pinned HTTPS hosts") from exc
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener():
    # A python.org macOS installation can lack the optional bundled cert store.
    # Use the system CA file only if no explicit or default store is available.
    defaults = ssl.get_default_verify_paths()
    system_ca = Path("/etc/ssl/cert.pem")
    if (
        sys.platform == "darwin"
        and not defaults.cafile
        and not defaults.capath
        and "SSL_CERT_FILE" not in os.environ
        and "SSL_CERT_DIR" not in os.environ
        and system_ca.is_file()
    ):
        context = ssl.create_default_context(cafile=str(system_ca))
        return urllib.request.build_opener(
            PinnedRedirectHandler(), urllib.request.HTTPSHandler(context=context)
        )
    return urllib.request.build_opener(PinnedRedirectHandler())


def _is_timeout(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return True
    return isinstance(exc, urllib.error.URLError) and isinstance(
        exc.reason, (TimeoutError, socket.timeout)
    )


def check_url(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
    opener=None,
) -> tuple[str, int | None]:
    """Check one URL safely; a reachable body does not validate its CLI syntax."""
    try:
        validate_url(url)
    except ValueError as exc:
        return f"unresolved-{exc}", None
    if not (0 < timeout <= MAX_TIMEOUT):
        raise ValueError(f"timeout must be between 0 and {MAX_TIMEOUT} seconds")
    if not (1 <= max_bytes <= MAX_BYTES):
        raise ValueError(f"max_bytes must be between 1 and {MAX_BYTES}")
    opener = opener or _opener()
    request = urllib.request.Request(
        url,
        method="GET",
        headers={
            "User-Agent": "OpenNV-Rosetta-SourceAudit/1 (+https://github.com/Open-NV/rosetta)"
        },
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            try:
                validate_url(response.geturl())
            except ValueError:
                return "unresolved-unsafe-final-url", None
            status_code = response.getcode()
            body = response.read(max_bytes)
    except RedirectBlocked:
        return "unresolved-redirect-blocked", None
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return "confirmed-404", None
        if exc.code == 403:
            return "unresolved-403", None
        if exc.code == 429:
            return "unresolved-429", None
        return f"unresolved-http-{exc.code}", None
    except (TimeoutError, socket.timeout, urllib.error.URLError) as exc:
        if isinstance(getattr(exc, "reason", exc), ssl.SSLCertVerificationError):
            return "unresolved-certificate", None
        if _is_timeout(exc):
            return "unresolved-timeout", None
        return "unresolved-network-error", None
    except (OSError, http.client.HTTPException, UnicodeError):
        return "unresolved-network-error", None
    if status_code != 200:
        return f"unresolved-http-{status_code}", len(body)
    if not body:
        return "zero-byte-200", 0
    # A storefront or browser challenge can return HTTP 200 with a nonempty body.
    # Inspect only the bounded prefix. Do not save page content or follow scripts.
    if re.search(
        rb"<title(?:\s[^>]*)?>\s*(?:client challenge|just a moment\.{0,3}|access denied|attention required! \| cloudflare)\s*</title>",
        body[:max_bytes],
        re.IGNORECASE,
    ):
        return "unresolved-access-page", min(len(body), max_bytes)
    return "reachable-nonempty-200", min(len(body), max_bytes)


def audit(rows: tuple[AuditRow, ...], *, timeout: float, max_bytes: int) -> tuple[AuditRow, ...]:
    checked = []
    next_request = {}
    throttled = set()
    for row in rows:
        try:
            validate_url(row.url)
        except ValueError as exc:
            status, count = f"unresolved-{exc}", None
        else:
            host = urlsplit(row.url).hostname
            if host in throttled:
                status, count = "unresolved-throttled-host", None
            else:
                delay = next_request.get(host, 0) - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                next_request[host] = time.monotonic() + 1
                status, count = check_url(row.url, timeout=timeout, max_bytes=max_bytes)
                if status == "unresolved-429":
                    throttled.add(host)
        checked.append(AuditRow(row.url, row.references, status, count))
    return tuple(checked)


def _ref_text(ref: Reference) -> str:
    return f"{ref.file}:{ref.line}#{ref.case_id}"


def render(rows: tuple[AuditRow, ...], *, network: bool) -> str:
    lines = ["Fixture source URL audit", "Network checked: " + ("yes" if network else "no")]
    for row in rows:
        detail = f"{row.status} · {len(row.references)} reference(s)"
        if row.bytes_read is not None:
            detail += f" · {row.bytes_read} byte(s) read"
        refs = ", ".join(_ref_text(ref) for ref in row.references)
        lines.append(f"{detail}\n  {row.url}\n  {refs}")
    lines.append(
        f"Total: {len(rows)} unique URL(s), {sum(len(r.references) for r in rows)} fixture reference(s)"
    )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-network",
        action="store_true",
        help="opt in to bounded HTTPS GET checks against pinned public documentation hosts",
    )
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    parser.add_argument("--report", type=Path, help="optionally write the audit rows as JSON")
    args = parser.parse_args(argv)
    if not (0 < args.timeout <= MAX_TIMEOUT):
        parser.error(f"--timeout must be between 0 and {MAX_TIMEOUT}")
    if not (1 <= args.max_bytes <= MAX_BYTES):
        parser.error(f"--max-bytes must be between 1 and {MAX_BYTES}")
    rows = inventory()
    result = (
        audit(rows, timeout=args.timeout, max_bytes=args.max_bytes) if args.check_network else rows
    )
    print(render(result, network=args.check_network), end="")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps([asdict(row) for row in result], indent=2) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
