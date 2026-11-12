"""The TEST report skeleton (step 59): the numbers come from the table (`afterframe.sealed.table.build`), every one carries the
tag `tools/check_report.py` re-reads (docs/REPORT_FORMAT.md), the words that need a person are left out.

    python -m afterframe.sealed.report --run RUN_DIR --out RUN_DIR/docs/TEST_REPORT.md
    python3 tools/check_report.py TEST_REPORT.md --table test=OUT_DIR/test_table.json --sealed-manifest RUN_DIR/renders.sha256 \
        --prereg RUN_DIR/code/docs/PREREG.md

It writes where it is told (the run folder), never into docs/. It embeds no picture. A picture may enter a report only by one of the
camera path ids of PREREG section 17 (showcase, strip-p25, strip-p50, strip-p75) and a manifest line; this skeleton has none.
The words better / beats / works / improves appear in it only as a verdict label copied from a table row, under its tag.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from afterframe.eval import bootstrap as B
from afterframe.eval import dev_table as D
from afterframe.sealed import table as T

T_NAME = "test"        # the --table name the checker is given


def _code(s) -> str:
    """Free text goes in inline code: the checker does not read numbers there (docs/REPORT_FORMAT.md section 4)."""
    return "`" + re.sub(r"[`\r\n]+", " ", str(s)).strip() + "`"


def n(path_row, field, v, d=2) -> str:
    return f"{v:.{d}f}<!--n {T_NAME} {path_row} {field} {d}-->"


def row_path(m, kind):
    return f"{kind}[candidate={m}]"


def render(t: dict) -> str:
    sha = hashlib.sha256(json.dumps(t, indent=1, sort_keys=True).encode()).hexdigest()
    L = []
    if t["rehearsal"]:
        L += ["REHEARSAL: made-up data, not a result.", ""]
    L += ["# TEST report (skeleton)", "",
          "Written by `afterframe.sealed.report` from score files. Every figure carries a hidden tag naming the row of the table it was "
          "copied from; `tools/check_report.py` refuses a figure that does not match. The words that need a person are not here.",
          f"<!-- table json sha256 {sha} -->", ""]
    L += ["## The run", ""]
    if t["seed"] is not None:
        L.append(f"- Seed typed by the owner: {t['seed']}<!--c {T_NAME} run seed-->.")
    L += [f"- Scenes drawn: {t['n_initial']}<!--c {T_NAME} run n_initial-->; scored: {t['n_scored_scenes']}<!--c {T_NAME} run n_scored_scenes-->.",
          "- Scenes in the scored list: " + ", ".join(_code(s) for s in t["scenes"]) + ".",
          f"- The renders are hashed in `renders.sha256` (sha256 {_code(t['manifest_sha256'])}); that hash is the table's `manifest_sha256`.", ""]
    L += [f"- Seeds run per method (a scene's value is the mean over a method's seeds, a failed seed counting as the floor, PREREG sections 4, 5, 11): "
          + _code(T.seeds_sentence(t)) + "."]
    for k in ("primary", "guard"):
        if t["absent"][k]:
            L += [f"- {_code(T.absent_sentence(k, t['absent'][k]))}; those scenes are in no mean, difference, resampling or scene count of that number."]
    L += [""]
    if t["underpowered"]:
        if t["n_scored_scenes"] < B.MIN_SCENES:
            L += [f"**UNDERPOWERED.** {t['n_scored_scenes']}<!--c {T_NAME} run n_scored_scenes--> scored scenes is fewer than "
                  f"{B.MIN_SCENES} scenes<!--t 10-->: every label below is prefixed underpowered and the top label is never printed.", ""]
        else:
            L += [f"**UNDERPOWERED.** {t['n_behind']['primary']}<!--c {T_NAME} run n_behind_primary--> scenes behind the primary number and "
                  f"{t['n_behind']['guard']}<!--c {T_NAME} run n_behind_guard--> behind the guard: fewer than {B.MIN_SCENES} scenes<!--t 10--> "
                  f"behind one of them, so every label below is prefixed underpowered and the top label is never printed.", ""]
    L += ["## Scenes replaced", ""]
    L += [f"- {_code(str(r['failed'][0]) + '/' + str(r['failed'][1]))} replaced by " +
          (_code(f"{r['replacement'][0]}/{r['replacement'][1]}") if r["replacement"] else "nothing") + f", reason {_code(r['reason'])}."
          for r in t["replacements"]] or ["- None."]
    L += ["", "A scene that failed and was replaced is in no number below.", "", "## Methods that failed a scene, scored as the floor", ""]
    L += [f"- {_code(k)}: {_code(v)}; this method's slot on that scene holds the floor's own numbers (PREREG section 4)."
          for k, v in sorted(t["method_failed"].items())] or ["- None."]
    # table
    cols = t["nulls"] + t["methods"]
    L += ["", "## Off-path primary number per scene, dB", "", "| scene | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for s in t["scenes"]:
        cells = []
        for m in cols:
            r = next((x for x in t["rows"] if x["scene"] == s and x["method"] == m and x["mask"] == D.PRIMARY), None)
            if r is None:
                cells.append("not scored")
            elif r["psnr"] is None:
                cells.append("absent")
            else:
                cells.append(f"{r['psnr']:.2f} dB<!--n {T_NAME} rows[id={r['id']}] psnr 2-->" + ("" if r["source"] == "scored" else " (floor, method failed)"))
        L.append(f"| {_code(s)} | " + " | ".join(cells) + " |")
    # verdicts
    L += ["", "## Verdict against A1", "",
          f"The bars are those of PREREG section 10: a gain of at least {B.MIN_GAIN_DB:g} dB<!--t 10-->, an on-path loss of at most "
          f"{B.ONPATH_MAX_LOSS_DB:g} dB<!--t 10-->, and at least {B.MIN_SCENES} scenes<!--t 10-->. They are imported from the verdict code, not retyped.", ""]
    for c in t["comparisons"]:
        p = row_path(c["candidate"], "comparisons")
        if c["verdict"] is None:
            L.append(f"- {c['candidate']}: no label is given; the table's status for it is {_code(c['status'])} (incomplete: not every scene has a score for both methods, "
                     f"or the seed noise S4 is still open).")
            continue
        v = c["verdict"]
        # a one-seed candidate's label carries the prefix (D6): the checker only knows the section 10 labels, so that label is printed untagged
        lab = f"{c['label']}." if c["one_seed"] else f"{v['verdict']}<!--l {T_NAME} {p}-->."
        L.append(f"- {c['candidate']} against A1: {lab} " + ("Underpowered, gain " if v["underpowered"] else "Gain ") + f"{n(p, 'verdict.gain_db', v['gain_db'])} dB, "
                 f"interval lower bound {n(p, 'verdict.interval[0]', v['interval'][0])} dB, behind {v['n_scenes']['primary']}<!--c {T_NAME} {p} verdict.n_scenes.primary--> scenes; "
                 f"on-path change {n(p, 'guard_diff_db', c['guard_diff_db'])} dB.")
        L.append(f"  Parts that fail: " + (", ".join(c["failed_parts"]) if c["failed_parts"] else "none") + "." +
                 (" Scored as the floor on: " + ", ".join(_code(s) for s in c["floor_scenes"]) + "." if c["floor_scenes"] else ""))
    # range
    L += ["", "## How far off the filmed path", ""]
    for r in t["ranges"]:
        rg, p = r["range"], f"ranges[method={r['method']}]"
        widest = rg.get("widest")
        m = re.fullmatch(r"(\d+)-(\d+)", str(widest)) if widest else None
        band = next((b for b in r["bands"] if b["band"] == widest), None)
        if m and rg.get("tested") and r["n_scored_scenes"] >= 3 and band and band["n_scenes"] >= 3:
            L.append(f"- {r['method']}: the explorable range is {m.group(2)} degrees<!--r {T_NAME} {p}.range-->.")
        else:
            L.append("- " + T.range_sentence(r["method"], rg, _code))
    L += ["", "## What this does not show", "",
          "- Only the scenes drawn by the owner's seed; nothing about any other place.",
          "- Only pixels the cameras did observe are scored; unobserved pixels are never credited as reconstruction.",
          "- One capture per scene; the seeds each method ran are in the seeds line above and nothing was run beyond them; the seed noise is the "
          "DEV-fixed value of slot S4, not measured here.",
          "- Nothing about whether a person finds the result usable; the user test is a separate record.",
          "- A scene that failed and was replaced says something about that dataset's download or reference cameras, not about any method.", ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m afterframe.sealed.report")
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True, help="the report file, inside the run folder (never docs/)")
    a = ap.parse_args(argv)
    try:
        t = T.build(a.run)
    except (T.Refusal, ValueError) as e:
        print(getattr(e, "line", f"REFUSED: {e}"), file=sys.stderr)
        return T.EXIT_REFUSED
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    T.write_atomic(out, render(t))
    print(f"wrote {out}")
    return T.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
