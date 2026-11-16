"""Citation lint for generated reports.

Rule: every number in the report body must be followed (within the same table
cell / line segment, before any other number) by a reference token like [F12],
and every reference token must exist in the report's reference index.
Exempt from the rule: content in `code spans` / fenced blocks, URLs, ISO dates
and timestamps, fiscal-year labels (FY2025), horizon labels (3y, 10y, 5d, 3m, 1w), and
heading numbers. Forward-tenor pair labels (3m6m, 6m12m, 1y2y, 5y5y) are horizon
labels too; the renderer already leaves them uncited (D-149). These exemptions are deliberately narrow. A series name such as
H.15 is not a horizon label; the renderer cites it."""
import re

REF_RE = re.compile(r"\[([A-Z])(\d+)\]")
EXEMPT = [
    re.compile(r"```.*?```", re.S),
    re.compile(r"`[^`\n]*`"),
    re.compile(r"https?://\S+"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?)?"),
    re.compile(r"\bFY\d{4}\b"),
    re.compile(r"\b(?:10-K|10-Q|8-K|20-F|40-F)(?:/A)?\b"),
    re.compile(r"\bItem \d+[A-Z]?\b"),
    re.compile(r"\bsections? \d+(?:\s*(?:and|to|-)\s*\d+)?\b"),
    re.compile(r"\b\d+[dDwWmMyY]\d+[dDwWmMyY]\b"),  # forward-tenor pairs: 3m6m, 6m12m, 1y2y (D-149)
    re.compile(r"\b\d+y\b"),
    re.compile(r"\b\d+[dDwWmM]\b"),
    re.compile(r"^#+\s+(?:[A-Z]|\d+)\.?", re.M),
]
TOKEN_RE = re.compile(r"(\[[A-Z]\d+\])|((?<![A-Za-z0-9_])[-\u2212]?\d[\d,]*(?:\.\d+)?%?)")


def strip_exempt(text: str) -> str:
    for rx in EXEMPT:
        text = rx.sub(lambda m: " " * len(m.group(0)) if "\n" not in m.group(0) else re.sub(r"[^\n]", " ", m.group(0)), text)
    return text


def cite_numbers(text: str, ref: str) -> str:
    """Place `ref` after every number that is not a horizon token (5d, 3m, 1w, 10y).

    Horizon tokens stay in the text and are removed by the lint exemption.
    A series name such as H.15 keeps the digits and receives `ref`.
    """
    def repl(m):
        if m.group(1):
            return m.group(1)
        end = m.end()
        if end < len(text) and text[end] in "dDwWmMyY":
            return m.group(2)
        return m.group(2) + " " + ref
    return TOKEN_RE.sub(repl, text)


def lint(report: str, ref_index: dict) -> list[str]:
    """Returns a list of violations (empty = pass). Only the body before the
    '## Appendix' heading is linted for numbers; refs are checked everywhere."""
    problems = []
    body = report.split("\n## Appendix", 1)[0]
    clean = strip_exempt(body)
    for ln, line in enumerate(clean.splitlines(), 1):
        for seg in line.split("|"):
            pending = None
            for m in TOKEN_RE.finditer(seg):
                if m.group(1):
                    pending = None
                else:
                    if pending is not None:
                        problems.append(f"line {ln}: number {pending!r} has no reference before next number")
                    pending = m.group(2)
            if pending is not None:
                problems.append(f"line {ln}: number {pending!r} has no reference")
    for m in REF_RE.finditer(report):
        if m.group(0) not in ref_index:
            problems.append(f"unknown reference {m.group(0)}")
    return problems


URL_RE = re.compile(r"https?://[^\s)|`>\]]+")


def urls_in(text: str) -> set[str]:
    return {u.rstrip(".,") for u in URL_RE.findall(text)}
