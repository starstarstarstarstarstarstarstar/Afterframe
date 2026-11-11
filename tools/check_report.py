#!/usr/bin/env python3
"""Report checker (step 45). Refuses a written report in which a number, a label or a picture does not trace to a
row of a score table. Syntax and rules: docs/REPORT_FORMAT.md.  Standard library only; opens only the files named on
the command line (report, tables, manifests, PREREG, the pictures the report links) and nothing else.

Exit: 0 clean | 1 report refused (every finding printed) | 2 bad command line or unreadable table | 3 no report file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path

FORBIDDEN = ("runs/study/places", "runs/sfm_all/Church")
SET_BY_NAME = {"dev": "DEV", "val": "VAL", "test": "TEST", "moving": "moving-DEV"}
SETS = {"DEV", "VAL", "TEST", "moving-DEV"}
CLAIM_WORDS = ("better", "works", "beats", "outperforms", "improves")
UNIT_SUFFIX = (("_db", "dB"), ("_deg", "deg"), ("_pct", "%"), ("_percent", "%"))
UNIT_LEAF = {"psnr": "dB"}
KNOWN_UNITS = r"dB|°|degrees|degree|deg|%|scenes|scene|images|image|px|fps|seconds|second|steps|step|σ|×|x|s|resamples|views|cameras|bands|band|seeds|seed|runs"

DATE = r"\d{4}-\d{2}-\d{2}"
TIME = r"\d{1,2}:\d{2}(?::\d{2})?"
NUM = r"(?<![\w.])[-−+]?\d+(?:,\d{3})*(?:\.\d+)*"
TOKEN = re.compile(rf"(?P<date>(?<![\w.]){DATE}(?!\d))|(?P<time>(?<![\w.]){TIME}(?!\d))|(?P<num>{NUM})(?![\d])")
UNIT_AFTER = re.compile(rf"^\s{{0,1}}(?P<u>{KNOWN_UNITS})(?![A-Za-z])", re.I)
GAP_OK = re.compile(rf"^\s*(?:{KNOWN_UNITS})?\s*$", re.I)
REF_WORDS = r"(?:sections?|§|steps?|slots?|tables?|figures?|fig\.|rules?|rows?|items?|lines?|pages?|gates?|parts?|chapters?|appendix|bands?)"
REF_BEFORE = re.compile(rf"{REF_WORDS}\s*(?:\d+(?:\.\d+)?\s*(?:,|and|&|or|-|–|/)\s*)*$", re.I)
COMMENT = re.compile(r"<!--\s*(?P<k>[nlcrt])\s+(?P<a>[^>]*?)\s*-->")
TRIGGER = re.compile(r"\b(held-out results?|sealed|final|test)\b", re.I)
TEST_DESCRIBES = re.compile(r"^\s+(?:images?|cameras?|views?|photos?|poses?|split|frames?)\b", re.I)
NEGATION = re.compile(r"\b(?:not|no|never)\s+(?:a\s+|an\s+|any\s+|the\s+)?$", re.I)
RANGE_SENT = re.compile(r"\b(?:stays?|remains?|holds?)\s+true\b|\bexplorable\s+range\b|\bexplorable\s+up\s+to\b", re.I)
IMG_MD = re.compile(r"!\[[^\]]*\]\((?P<p>[^)\s]+)(?:\s+\"[^\"]*\")?\)")
IMG_HTML = re.compile(r"<img\b[^>]*?\bsrc\s*=\s*[\"'](?P<p>[^\"']+)[\"']", re.I)


class Finding:
    def __init__(self, path, line, code, msg):
        self.path, self.line, self.code, self.msg = path, line, code, msg

    def __str__(self):
        return f"{self.path}:{self.line}: {self.code} {self.msg}"


class Bad(Exception):
    """exit 2"""


# ------------------------------------------------------------------------------------------------ tables
def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _split_path(s: str) -> list[str]:
    out, cur, depth = [], "", 0
    for ch in s:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "." and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


_SEG = re.compile(r"^(?P<name>[^\[\]]*)(?P<sels>(?:\[[^\]]*\])*)$")


def resolve(node, path: str):
    """Walk `path` (dotted names; `[i]` index or `[key=value]` selector). Returns (ok, value_or_reason)."""
    for seg in _split_path(path):
        m = _SEG.match(seg)
        if not m or (not m["name"] and not m["sels"]):
            return False, f"bad path segment {seg!r}"
        if m["name"]:
            if not isinstance(node, dict) or m["name"] not in node:
                return False, f"no key {m['name']!r}"
            node = node[m["name"]]
        for sel in re.findall(r"\[([^\]]*)\]", m["sels"]):
            if not isinstance(node, list):
                return False, f"[{sel}] applied to a non-list"
            if re.fullmatch(r"-?\d+", sel):
                i = int(sel)
                if not -len(node) <= i < len(node):
                    return False, f"index {i} out of range ({len(node)} items)"
                node = node[i]
            elif "=" in sel:
                k, v = sel.split("=", 1)
                hit = [e for e in node if isinstance(e, dict) and str(e.get(k)) == v]
                if len(hit) != 1:
                    return False, f"selector [{sel}] matches {len(hit)} rows"
                node = hit[0]
            else:
                return False, f"bad selector [{sel}]"
    return True, node


class Table:
    def __init__(self, name, path):
        self.name, self.path = name, Path(path)
        try:
            self.data = json.loads(self.path.read_text())
        except (OSError, ValueError) as e:
            raise Bad(f"table {name}: cannot read {path}: {e}")
        if not isinstance(self.data, dict):
            raise Bad(f"table {name}: top level is not an object")
        s = self.data.get("set") or SET_BY_NAME.get(name.lower())
        if s not in SETS:
            raise Bad(f"table {name}: no 'set' field and the name is not one of {sorted(SET_BY_NAME)}")
        if self.data.get("set") and SET_BY_NAME.get(name.lower()) and SET_BY_NAME[name.lower()] != self.data["set"]:
            raise Bad(f"table {name}: its set is {self.data['set']} but the name says {SET_BY_NAME[name.lower()]}")
        self.set = s
        self.units = self.data.get("units") if isinstance(self.data.get("units"), dict) else {}

    def unit_of(self, field: str):
        leaf = re.sub(r"\[.*?\]", "", _split_path(field)[-1])
        if leaf in self.units:
            return self.units[leaf]
        if leaf in UNIT_LEAF:
            return UNIT_LEAF[leaf]
        for suf, u in UNIT_SUFFIX:
            if leaf.endswith(suf):
                return u
        return None


def comparison_label(node):
    """(is_comparison, label or None, incomplete?, underpowered?) for a row node."""
    if not isinstance(node, dict):
        return False, None, False, False
    v = node.get("verdict", "__none__")
    status = str(node.get("status", ""))
    if v == "__none__" and status not in ("incomplete", "underpowered"):
        return False, None, False, False
    label = v.get("verdict") if isinstance(v, dict) else (v if isinstance(v, str) else None)
    incomplete = status == "incomplete" or (label is None and status.startswith("incomplete"))
    if label is None and incomplete:
        label = "incomplete"
    under = status == "underpowered" or (isinstance(label, str) and label.startswith("underpowered"))
    if isinstance(v, dict) and v.get("underpowered") and not under:
        under = True
    return True, label, incomplete, under


# ------------------------------------------------------------------------------------------------ PREREG
class Prereg:
    def __init__(self, path):
        try:
            self.text = Path(path).read_text()
        except OSError as e:
            raise Bad(f"PREREG unreadable: {path}: {e}")
        self.sections: dict[str, str] = {}
        cur, buf = None, []
        for ln in self.text.splitlines():
            m = re.match(r"^##\s+(\d+)\.\s", ln)
            if m:
                if cur is not None:
                    self.sections[cur] = "\n".join(buf)
                cur, buf = m.group(1), []
            elif cur is not None:
                buf.append(ln)
        if cur is not None:
            self.sections[cur] = "\n".join(buf)
        self.labels = self._labels()
        m = re.search(r"^\s*[*_]*camera[- ]path ids?[*_]*\s*:\s*(.+)$", self.text, re.I | re.M)
        self.path_ids = {x.strip(" `*_") for x in re.split(r"[,;]", m.group(1)) if x.strip(" `*_")} if m else None

    def _labels(self):
        """The section 10 labels, read from the verdict table's last column (never re-typed here)."""
        body = self.sections.get("10", "")
        out = []
        for ln in body.splitlines():
            if not re.match(r"^\|\s*\d+\s*\|", ln):
                continue
            cell = ln.strip().strip("|").split("|")[-1]
            found = re.findall(r"`([^`]+)`", cell) or re.findall(r"\*\*([^*]+)\*\*", cell) or [cell.strip()]
            out += [f.strip() for f in found if f.strip()]
        extra = [f"underpowered: {x}" for x in out] + ["underpowered: candidate ahead"]
        return sorted(set(out + extra), key=lambda s: -len(s))

    def threshold_tokens(self, sec: str):
        body = self.sections.get(sec)
        if body is None:
            return None
        out = []
        for m in re.finditer(NUM, body):
            val = _val(m.group(0))
            u = UNIT_AFTER.match(body[m.end():m.end() + 14])
            out.append((val, _canon_unit(u["u"]) if u else ""))
        return out


def _val(tok: str) -> Decimal:
    return Decimal(tok.replace("−", "-").replace(",", "").lstrip("+"))


def _canon_unit(u: str) -> str:
    u = u.lower()
    if u in ("°", "deg", "degree", "degrees"):
        return "deg"
    if u in ("db",):
        return "dB"
    return u.rstrip("s") if u not in ("s", "ms") else u


# ------------------------------------------------------------------------------------------------ report parsing
def blank_code(text: str, links: bool = True) -> str:
    """Fenced blocks (``` or ~~~ lines) and inline `code` spans, bare URLs and the (path) of links become spaces."""
    out, fenced, fence = [], False, ""
    for ln in text.split("\n"):
        m = re.match(r"^\s*(```+|~~~+)", ln)
        if m:
            if not fenced:
                fenced, fence = True, m.group(1)[:3]
            elif m.group(1).startswith(fence):
                fenced = False
            out.append(" " * len(ln))
            continue
        if fenced:
            out.append(" " * len(ln))
            continue
        ln = re.sub(r"`[^`\n]*`", lambda mm: " " * len(mm.group(0)), ln)
        ln = re.sub(r"https?://[^\s)>\]]+", lambda mm: " " * len(mm.group(0)), ln)
        if links:
            ln = re.sub(r"(?<=\])\([^)\s]*\)", lambda mm: " " * len(mm.group(0)), ln)
        out.append(ln)
    return "\n".join(out)


def units_of_text(clean: str):
    """(start, end) of paragraphs / list items / table rows / headings."""
    spans, pos, start = [], 0, None
    lines = clean.split("\n")
    for ln in lines:
        end = pos + len(ln)
        blank = not ln.strip()
        own = bool(re.match(r"^\s*(\||#|[-*+]\s|\d+[.)]\s)", ln)) and not ln.startswith("    ")
        if blank or own:
            if start is not None:
                spans.append((start, pos - 1))
                start = None
            if not blank:
                if ln.lstrip().startswith(("|", "#")):
                    spans.append((pos, end))
                else:
                    start = pos
        elif start is None:
            start = pos
        pos = end + 1
    if start is not None:
        spans.append((start, len(clean)))
    return spans


def sentences(clean: str, a: int, b: int):
    seg = clean[a:b]
    if seg.lstrip().startswith(("|", "#")):
        return [(a, b)]
    out, s = [], 0
    for m in re.finditer(r"(?<=[.!?])(?=\s+[A-Z\"(\[*_<])", seg):
        out.append((a + s, a + m.end()))
        s = m.end()
    out.append((a + s, b))
    return [(x, y) for x, y in out if y > x]


def decimals_of(tok: str) -> int:
    t = tok.replace(",", "")
    return len(t.split(".")[1]) if "." in t else 0


def fmt_exp(value, d: int) -> Decimal:
    q = Decimal(str(float(value))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_EVEN)
    return q + 0 if q == 0 else q  # -0.0 is written 0.0 (the sign rule, docs/REPORT_FORMAT.md)


# ------------------------------------------------------------------------------------------------ the checker
class Checker:
    def __init__(self, tables, manifests, prereg, sealed_manifest_sha):
        self.tables, self.prereg, self.sealed_sha = tables, prereg, sealed_manifest_sha
        self.man = {}  # path string / resolved path -> (sha, path_id or None)
        self.man_dirs = manifests
        for name, mp in manifests.items():
            base = Path(mp).parent
            try:
                lines = Path(mp).read_text().splitlines()
            except OSError as e:
                raise Bad(f"manifest {name}: cannot read {mp}: {e}")
            for ln in lines:
                if not ln.strip() or ln.lstrip().startswith("#"):
                    continue
                parts = ln.split()
                if len(parts) < 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
                    raise Bad(f"manifest {name}: unreadable line {ln[:60]!r}")
                rec = (parts[0], parts[2] if len(parts) > 2 else None)
                self.man[parts[1]] = rec
                self.man[str((base / parts[1]).resolve())] = rec

    # ---- one file
    def check(self, rpath: Path):
        F, rows = [], []
        text = rpath.read_text()
        clean_code = blank_code(text)
        cites = [(m.start(), m.end(), m["k"], m["a"].split()) for m in COMMENT.finditer(clean_code)]
        clean = COMMENT.sub(lambda m: " " * len(m.group(0)), clean_code)
        # blank other HTML comments (not citations) so they never hide or add numbers
        clean = re.sub(r"<!--.*?-->", lambda m: " " * len(m.group(0)), clean, flags=re.S)
        line_of = lambda off: text.count("\n", 0, off) + 1
        add = lambda off, code, msg: F.append(Finding(str(rpath), line_of(off), code, msg))

        toks = []
        for m in TOKEN.finditer(clean):
            if m["date"]:
                rows.append((line_of(m.start()), m.group(0), "date"))
            elif m["time"]:
                rows.append((line_of(m.start()), m.group(0), "date"))
            else:
                toks.append(m)
        used, cite_for, dangling = set(), {}, []
        for ci, (cs, ce, k, args) in enumerate(cites):
            best = None
            for m in toks:
                if m.end() <= cs and id(m) not in used:
                    best = m
            ok = best is not None and GAP_OK.match(clean[best.end():cs]) is not None and "\n" not in clean[best.end():cs]
            if ok:
                used.add(id(best))
                cite_for[id(best)] = (cs, k, args)
            else:
                dangling.append((cs, k, args))
        for cs, k, args in dangling:
            if k == "l":
                continue
            add(cs, "R3", f"citation <!--{k} {' '.join(args)}--> is attached to no number or label")

        # sentences
        sents = []
        for a, b in units_of_text(clean):
            sents += sentences(clean, a, b)
        sent_of = {}
        for si, (a, b) in enumerate(sents):
            for m in toks:
                if a <= m.start() < b:
                    sent_of[id(m)] = si
        r10_flag = set()
        handled_cites = set()

        for si, (a, b) in enumerate(sents):
            S = clean[a:b]
            scites = [(cs, k, args) for (cs, ce, k, args) in cites if a <= cs <= b]
            comp, tables_cited = [], []
            # --- label cites
            label_spans = []
            for cs, k, args in scites:
                if k != "l":
                    continue
                if len(args) != 2:
                    add(cs, "R3", "label citation needs: l TABLE ROW")
                    continue
                t = self.tables.get(args[0])
                if t is None:
                    add(cs, "R3", f"no table named {args[0]!r} on the command line")
                    continue
                tables_cited.append(t)
                ok, node = resolve(t.data, args[1])
                if not ok:
                    add(cs, "R3", f"{args[0]} {args[1]}: {node}")
                    continue
                isc, label, inc, under = comparison_label(node)
                if not isc or label is None:
                    add(cs, "R3", f"{args[0]} {args[1]} holds no label (null / pending / not a comparison)")
                    continue
                comp.append((label, inc, under, args))
                before = clean[a:cs].rstrip()
                found = next((lab for lab in self.prereg.labels + ["incomplete"] if before.lower().endswith(lab.lower())), None)
                if found is None:
                    add(cs, "R6", f"no label stands before <!--l {args[0]} {args[1]}-->; the table says {label!r}")
                else:
                    label_spans.append((a + len(before) - len(found), a + len(before)))
                    if found.lower() != label.lower():
                        add(cs, "R6", f"text says {found!r} but {args[0]} {args[1]} says {label!r}")
                handled_cites.add(cs)
            # --- number cites
            for m in toks:
                if sent_of.get(id(m)) != si:
                    continue
                tok = m.group(0)
                cls = None
                if id(m) in cite_for:
                    cs, k, args = cite_for[id(m)]
                    handled_cites.add(cs)
                    cls = self._number_cite(m, clean, cs, k, args, add, comp, tables_cited, rows, rpath, line_of)
                if cls is None:
                    cls = self._exempt(m, clean, S, a)
                if cls is None:
                    cls = "uncited"
                rows.append((line_of(m.start()), tok, cls))
            # --- sentence-level rules
            row_wide = clean[a:b]
            kinds = {t.set for t in tables_cited}
            if tables_cited:
                for t in tables_cited:
                    if t.set == "TEST" and not (self.sealed_sha and t.data.get("manifest_sha256") == self.sealed_sha):
                        add(a, "R5", f"TEST table {t.name} cited without a matching sealed manifest (--sealed-manifest hash must equal the table's manifest_sha256)")
                if kinds - {"TEST"}:
                    for m in TRIGGER.finditer(row_wide):
                        w = m.group(0).lower()
                        if w == "test":
                            if TEST_DESCRIBES.match(row_wide[m.end():]):
                                continue
                        if NEGATION.search(row_wide[:m.start()]):
                            continue
                        add(a + m.start(), "R5", f"{'/'.join(sorted(kinds - {'TEST'}))} number described as {m.group(0)!r}")
                        break
            comp = list({(c[3][0], c[3][1]): c for c in comp}.values())
            if comp:
                low = row_wide.lower()
                for label, inc, under, args in comp:
                    if inc and "incomplete" not in low:
                        add(a, "R7", f"{args[0]} {args[1]} is incomplete: the word 'incomplete' must stand in the same sentence")
                    if under and "underpowered" not in low:
                        add(a, "R7", f"{args[0]} {args[1]} is underpowered: the word 'underpowered' must stand in the same sentence")
                labels_ok = {c[0].lower() for c in comp}
                taken = list(label_spans)
                for lab in self.prereg.labels:
                    for m in re.finditer(rf"(?<![\w-]){re.escape(lab)}(?![\w-])", row_wide, re.I):
                        sp = (a + m.start(), a + m.end())
                        if any(sp[0] < e and s < sp[1] for s, e in taken):
                            continue
                        taken.append(sp)
                        if m.group(0).lower() not in labels_ok:
                            add(sp[0], "R6", f"label {m.group(0)!r} in the sentence; the cited row says {sorted(labels_ok)}")
            else:
                for w in CLAIM_WORDS:
                    m = re.search(rf"\b{w}\b", row_wide, re.I)
                    if m:
                        add(a + m.start(), "R6", f"claim without a row: {w!r} in a sentence with no comparison citation")
                        break
            # --- range sentence (R10)
            if RANGE_SENT.search(row_wide):
                has_r = any(k == "r" for _, k, _ in scites)
                if not has_r:
                    add(a, "R10", "explorable-range sentence without a range citation (<!--r TABLE table2.range-->)")
                    r10_flag.add(si)
        # uncited numbers inside an R10-flagged sentence are the same finding: drop their R2
        final_rows = []
        for ln, tok, cls in rows:
            final_rows.append((ln, tok, cls))
        # R2 findings from rows
        r10_lines = set()
        for si in r10_flag:
            a, b = sents[si]
            r10_lines.update(range(line_of(a), line_of(b) + 1))
        for ln, tok, cls in final_rows:
            if cls == "uncited" and ln not in r10_lines:
                F.append(Finding(str(rpath), ln, "R2", f"uncited number {tok!r} (cite it or use an exempt class: docs/REPORT_FORMAT.md)"))
        # pictures
        with_links = blank_code(text, links=False)
        for m in list(IMG_MD.finditer(with_links)) + list(IMG_HTML.finditer(with_links)):
            self._picture(m["p"], rpath, line_of(m.start()), F)
        F.sort(key=lambda f: (f.line, f.code))
        return F, final_rows

    # ---- helpers
    def _exempt(self, m, clean, S, a):
        s = m.start()
        line_start = clean.rfind("\n", 0, s) + 1
        pre = clean[line_start:s]
        if re.match(r"^\s*(?:#+\s+)?$", pre) and re.match(r"^[.)]\s", clean[m.end():m.end() + 2]):
            return "structure"
        if REF_BEFORE.search(clean[max(line_start, s - 60):s]):
            return "reference"
        if m.group(0).startswith("§"):
            return "reference"
        return None

    def _number_cite(self, m, clean, cs, k, args, add, comp, tables_cited, rows, rpath, line_of):
        tok = m.group(0)
        off = m.start()
        shown = decimals_of(tok)
        u = UNIT_AFTER.match(clean[m.end():m.end() + 80].lstrip(" ")[:14])
        text_unit = _canon_unit(u["u"]) if u and _canon_unit(u["u"]) in ("dB", "deg", "%") else None
        if k == "t":
            if len(args) != 1 or not args[0].isdigit():
                add(off, "R3", "threshold citation needs: t SECTION")
                return "cite-failed"
            vals = self.prereg.threshold_tokens(args[0])
            if vals is None:
                add(off, "R3", f"PREREG has no section {args[0]}")
                return "cite-failed"
            want = (_val(tok), _canon_unit(u["u"]) if u else "")
            if want not in vals:
                same_unit = sorted({str(v) for v, un in vals if un == want[1]})
                add(off, "R9", f"threshold {tok}{' ' + u['u'] if u else ''} is not in PREREG section {args[0]}; it holds {same_unit[:8]} for that unit")
            return "threshold"
        if k == "r":
            return self._range_cite(m, tok, text_unit, args, add, tables_cited, off)
        if k not in ("n", "c"):
            add(off, "R3", f"a {k!r} citation does not stand after a number")
            return "cite-failed"
        need = 4 if k == "n" else 3
        if len(args) != need:
            add(off, "R3", "number citation needs: n TABLE ROW FIELD DECIMALS" if k == "n" else "count citation needs: c TABLE ROW FIELD")
            return "cite-failed"
        t = self.tables.get(args[0])
        if t is None:
            add(off, "R3", f"no table named {args[0]!r} on the command line")
            return "cite-failed"
        tables_cited.append(t)
        ok, node = resolve(t.data, args[1])
        if not ok:
            add(off, "R3", f"{args[0]} {args[1]}: {node}")
            return "cite-failed"
        ok, val = resolve(node, args[2])
        if not ok:
            add(off, "R3", f"{args[0]} {args[1]} {args[2]}: {val}")
            return "cite-failed"
        if isinstance(val, bool) or not isinstance(val, (int, float)) or (isinstance(val, float) and not math.isfinite(val)):
            add(off, "R3", f"{args[0]} {args[1]} {args[2]} is {val!r}: not a number, it cannot be cited as one")
            return "cite-failed"
        isc, label, inc, under = comparison_label(node)
        if isc:
            comp.append((label, inc, under, args))
        if k == "c":
            if not isinstance(val, int) or "." in tok:
                add(off, "R3", f"count citation needs an integer field and an integer in the text ({args[2]} = {val!r})")
                return "cite-failed"
            D = 0
        else:
            if not re.fullmatch(r"\d{1,2}", args[3]):
                add(off, "R3", f"decimals must be a small integer, got {args[3]!r}")
                return "cite-failed"
            D = int(args[3])
        tu = t.unit_of(args[2])
        if tu and (text_unit or "") != _canon_unit(tu):
            add(off, "R1", f"{tok} is cited with unit {text_unit or 'none'!r} but the table field {args[2]} is in {tu}")
            return "cited"
        expected = fmt_exp(val, D)
        textv = _val(tok)
        neg_zero = tok.replace("−", "-").lstrip().startswith("-") and textv == 0
        if shown == D and textv == expected and not neg_zero:
            return "cited-count" if k == "c" else "cited"
        unit = Decimal(1).scaleb(-min(shown, D))
        diff = abs(textv - Decimal(str(float(val))))
        code = "R4" if diff <= 2 * unit else "R1"
        if neg_zero:
            code = "R4"
        why = f"cited {tok}, table {args[0]} {args[1]} {args[2]} = {val!r}, rounded half-even to {D} decimals = {expected}"
        if shown != D:
            why += f" (text shows {shown} decimals)"
        add(off, code, why)
        return "cited"

    def _range_cite(self, m, tok, text_unit, args, add, tables_cited, off):
        if len(args) != 2:
            add(off, "R10", "range citation needs: r TABLE ROW (the table2.range node)")
            return "cite-failed"
        t = self.tables.get(args[0])
        if t is None:
            add(off, "R10", f"no table named {args[0]!r} on the command line")
            return "cite-failed"
        tables_cited.append(t)
        ok, node = resolve(t.data, args[1])
        if not ok:
            add(off, "R10", f"{args[0]} {args[1]}: {node}")
            return "cite-failed"
        parent_path = ".".join(_split_path(args[1])[:-1])
        ok2, parent = resolve(t.data, parent_path) if parent_path else (False, None)
        if not isinstance(node, dict) or "widest" not in node or not ok2 or not isinstance(parent, dict):
            add(off, "R10", f"{args[1]} is not a section 12 range node (needs 'widest' and a parent holding 'bands')")
            return "cite-failed"
        widest = node["widest"]
        if widest is None or not node.get("tested"):
            add(off, "R10", f"the table holds no tested range ({node.get('sentence')!r}): it cannot be cited as a range")
            return "cite-failed"
        n_scored = parent.get("n_scored_scenes", 0)
        band = next((b for b in parent.get("bands", []) if b.get("band") == widest), None)
        if n_scored < 3 or band is None or band.get("n_scenes", 0) < 3:
            add(off, "R10", f"a range from fewer than 3 scenes cannot be cited as a range (scored scenes {n_scored}, band {widest} scenes {band and band.get('n_scenes')})")
            return "cite-failed"
        mm = re.fullmatch(r"(\d+)-(\d+)", str(widest))
        if not mm:
            add(off, "R10", f"band {widest!r} has no upper edge to quote")
            return "cite-failed"
        if text_unit != "deg" or "." in tok or int(tok) != int(mm.group(2)):
            add(off, "R10", f"range quoted as {tok}{' ' + text_unit if text_unit else ''}; the table's widest band is {widest}, whose edge is {mm.group(2)} degrees")
        return "cited-range"

    def _picture(self, p, rpath, line, F):
        def bad(msg):
            F.append(Finding(str(rpath), line, "R8", msg))
        if any(f in p.replace("\\", "/") for f in FORBIDDEN):
            return bad(f"picture {p}: refused to open (forbidden folder)")
        if re.match(r"^[a-z]+://", p):
            return bad(f"picture {p}: remote pictures cannot be checked")
        full = (rpath.parent / p).resolve()
        if any(f in str(full) for f in FORBIDDEN):
            return bad(f"picture {p}: refused to open (forbidden folder)")
        if not full.is_file():
            return bad(f"picture {p}: file not found")
        rec = self.man.get(str(full)) or self.man.get(p)
        if rec is None:
            return bad(f"picture {p}: not listed in any --manifest")
        sha = _sha256(full)
        if sha != rec[0]:
            return bad(f"picture {p}: sha256 on disk {sha[:16]}... differs from the manifest {rec[0][:16]}...")
        if self.prereg.path_ids is None:
            return bad(f"picture {p}: PREREG fixes no camera-path id list yet (Gap): a picture with no path id is refused")
        if rec[1] is None or rec[1] not in self.prereg.path_ids:
            return bad(f"picture {p}: manifest path id {rec[1]!r} is not in PREREG's list {sorted(self.prereg.path_ids)}")


# ------------------------------------------------------------------------------------------------ CLI
def _kv(items, what):
    out = {}
    for it in items or []:
        if "=" not in it:
            raise Bad(f"--{what} needs NAME=PATH, got {it!r}")
        k, v = it.split("=", 1)
        if not k or not v:
            raise Bad(f"--{what} needs NAME=PATH, got {it!r}")
        out[k] = v
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("reports", nargs="+")
    ap.add_argument("--table", action="append", default=[], metavar="NAME=PATH")
    ap.add_argument("--manifest", action="append", default=[], metavar="NAME=PATH")
    ap.add_argument("--sealed-manifest", default=None, metavar="PATH")
    ap.add_argument("--prereg", default=str(Path(__file__).resolve().parents[1] / "docs" / "PREREG.md"))
    ap.add_argument("--list", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    missing = [r for r in a.reports if not Path(r).is_file()]
    if missing:
        for r in missing:
            print(f"NO REPORT: {r} does not exist")
        return 3
    try:
        tables = {k: Table(k, v) for k, v in _kv(a.table, "table").items()}
        prereg = Prereg(a.prereg)
        sealed = None
        if a.sealed_manifest:
            try:
                sealed = _sha256(Path(a.sealed_manifest))
            except OSError as e:
                raise Bad(f"sealed manifest unreadable: {e}")
        ck = Checker(tables, _kv(a.manifest, "manifest"), prereg, sealed)
    except Bad as e:
        print(f"BAD INPUT: {e}")
        return 2
    findings, allrows = [], []
    for r in a.reports:
        try:
            f, rows = ck.check(Path(r))
        except (OSError, UnicodeDecodeError) as e:
            print(f"BAD INPUT: cannot read report {r}: {e}")
            return 2
        findings += f
        allrows += [(r, *x) for x in rows]
    if a.list:
        for r, ln, tok, cls in sorted(allrows, key=lambda x: (x[0], x[1])):
            print(f"{r}:{ln}: {tok}  [{cls}]")
        print(f"{sum(1 for x in allrows if x[3] == 'uncited')} uncited")
    for f in findings:
        print(f)
    print(f"{len(allrows)} numbers checked")
    if findings:
        print(f"REFUSED: {len(findings)} findings")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
