"""Deterministic URL-string-only features shared by training and inference."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

FEATURE_NAMES = [
    "url_length",
    "hostname_length",
    "hostname_label_count",
    "subdomain_count_approx",
    "dot_count_host",
    "hyphen_count_host",
    "digit_count_host",
    "special_char_count_url",
    "has_ip_literal",
    "uses_https",
    "uses_http",
    "percent_escape_count",
    "malformed_percent_escape_count",
    "has_suspicious_keyword",
    "path_length",
    "path_segment_count",
    "query_present",
    "query_length",
    "query_parameter_count",
    "fragment_present",
    "userinfo_present",
    "explicit_port_present",
    "nondefault_port_present",
    "idn_or_punycode_present",
    "shortener_host_flag",
]
FEATURE_SCHEMA_NAME = "url_features_v2"

_PERCENT = re.compile(r"%[0-9a-fA-F]{2}")
_BAD_PERCENT = re.compile(r"%(?![0-9a-fA-F]{2})")
_SUSPICIOUS = re.compile(r"(?:login|verify|secure|account|update|password|wallet|payment|confirm)", re.I)
_SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "buff.ly", "ow.ly",
    "cutt.ly", "shorturl.at", "rebrand.ly", "tiny.cc",
}


def _hostname(url: str) -> tuple[str, object | None]:
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".").lower()
        return host, parts
    except (ValueError, UnicodeError):
        return "", None


def extract_url_features_v1(url: str) -> dict[str, int | float]:
    """Legacy v1 features, retained only to serve existing v1 model artifacts."""
    if not isinstance(url, str):
        raise TypeError("URL must be text")
    raw = url.strip()
    host, parts = _hostname(raw)
    labels = [label for label in host.split(".") if label]
    ip_literal = 0
    try:
        ipaddress.ip_address(host.strip("[]"))
        ip_literal = 1
    except ValueError:
        pass

    port_present = 0
    nondefault_port = 0
    if parts is not None:
        try:
            port = parts.port
            if port is not None:
                port_present = 1
                nondefault_port = int(not ((parts.scheme.lower() == "https" and port == 443) or (parts.scheme.lower() == "http" and port == 80)))
        except ValueError:
            port_present = 1
            nondefault_port = 1

    query = parts.query if parts is not None else ""
    path = parts.path if parts is not None else ""
    fragment = parts.fragment if parts is not None else ""
    userinfo = int("@" in (parts.netloc if parts is not None else ""))
    scheme = parts.scheme.lower() if parts is not None else ""
    return {
        "url_length": len(raw),
        "hostname_length": len(host),
        "hostname_label_count": len(labels),
        # Approximation: assumes the final two labels are the registrable domain.
        "subdomain_count_approx": max(len(labels) - 2, 0),
        "dot_count_host": host.count("."),
        "hyphen_count_host": host.count("-"),
        "digit_count_host": sum(ch.isdigit() for ch in host),
        "special_char_count_url": sum(not ch.isalnum() for ch in raw),
        "has_ip_literal": ip_literal,
        "uses_https": int(scheme == "https"),
        "uses_http": int(scheme == "http"),
        "percent_escape_count": len(_PERCENT.findall(raw)),
        "malformed_percent_escape_count": len(_BAD_PERCENT.findall(raw)),
        "has_suspicious_keyword": int(bool(_SUSPICIOUS.search(raw))),
        "path_length": len(path),
        "path_segment_count": sum(bool(segment) for segment in path.split("/")),
        "query_present": int(bool(query)),
        "query_length": len(query),
        "query_parameter_count": len([item for item in query.split("&") if item]),
        "fragment_present": int(bool(fragment)),
        "userinfo_present": userinfo,
        "explicit_port_present": port_present,
        "nondefault_port_present": nondefault_port,
        "idn_or_punycode_present": int(any(ord(ch) > 127 for ch in host) or "xn--" in host),
        "shortener_host_flag": int(host in _SHORTENERS),
    }


def extract_url_features(url: str) -> dict[str, int | float]:
    """Extract v2 features, canonicalizing www and an empty root slash.

    Those syntactic variants should not dominate URL risk. This is still a
    lexical model; no hostname is resolved and no URL is fetched.
    """
    features = extract_url_features_v1(url)
    raw = url.strip()
    host, parts = _hostname(raw)
    if not host or parts is None:
        return features
    canonical_host = host[4:] if host.startswith("www.") else host
    labels = [label for label in canonical_host.split(".") if label]
    root_slash = parts.path == "/" and not parts.query and not parts.fragment
    features.update({
        "url_length": max(0, len(raw) - (4 if host.startswith("www.") else 0) - (1 if root_slash else 0)),
        "hostname_length": len(canonical_host),
        "hostname_label_count": len(labels),
        "subdomain_count_approx": max(len(labels) - 2, 0),
        "dot_count_host": canonical_host.count("."),
        "special_char_count_url": max(0, features["special_char_count_url"] - (1 if host.startswith("www.") else 0) - (1 if root_slash else 0)),
        "path_length": 0 if root_slash else features["path_length"],
        "shortener_host_flag": int(canonical_host in _SHORTENERS),
    })
    return features


def get_hostname(url: str) -> str:
    """Return a lowercased hostname for grouping; never resolves it."""
    return _hostname(url)[0]


def get_evaluation_hostname(url: str) -> str:
    """Normalize www for host-disjoint evaluation, without DNS or PSL lookups."""
    host = get_hostname(url)
    return host[4:] if host.startswith("www.") else host
