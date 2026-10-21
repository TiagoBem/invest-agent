"""Structural fingerprints used to detect page / format changes. A fingerprint captures SHAPE, not values:
JSON key paths + value types, XML element paths, iCalendar property names, HTML selector-presence maps."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET


def _h(items):
    return hashlib.sha256("\n".join(sorted(set(items))).encode()).hexdigest()[:16]


def json_paths(obj, prefix="$", out=None, max_list=3):
    out = set() if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            json_paths(v, f"{prefix}.{k}", out, max_list)
    elif isinstance(obj, list):
        out.add(f"{prefix}[]")
        for v in obj[:max_list]:
            json_paths(v, f"{prefix}[]", out, max_list)
    else:
        out.add(f"{prefix}:{type(obj).__name__}")
    return out


def json_fp(obj, only=None):
    paths = json_paths(obj)
    if only:
        paths = {p for p in paths if any(p.startswith(o) for o in only)}
    return "json:" + _h(paths), sorted(paths)


def xml_paths(root, prefix="", out=None, max_children=5):
    out = set() if out is None else out
    path = f"{prefix}/{root.tag}"
    out.add(path)
    seen = {}
    for ch in root:
        seen[ch.tag] = seen.get(ch.tag, 0) + 1
        if seen[ch.tag] <= max_children:
            xml_paths(ch, path, out, max_children)
    return out


def xml_fp(body: bytes):
    paths = xml_paths(ET.fromstring(body))
    return "xml:" + _h(paths), sorted(paths)


def ics_fp(events):
    props = {k for e in events for k in e}
    return "ics:" + _h(props), sorted(props)


def html_fp(html: str, selectors: dict):
    """selectors: name -> regex that must match the page. Fingerprint = which named selectors are present."""
    present = [f"{n}={'1' if re.search(rx, html, re.S | re.I) else '0'}" for n, rx in sorted(selectors.items())]
    return "html:" + _h(present), present


def canonical_hash(payload) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
