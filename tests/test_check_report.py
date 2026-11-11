"""Known answers for tools/check_report.py (step 45). Every table, report and picture here is made up, written to a
temporary folder in the real schemas (afterframe/eval/dev_table.py table.json; afterframe/sealed/manifest.py renders.sha256)."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "check_report.py"

PREREG = """# PREREG (made up)
## 10. Verdict
| # | Condition | Label |
|---|---|---|
| 1 | within noise | no difference |
| 2 | ahead, gain >= 0.5 dB | **better** |
| 3 | guard fails | `mixed (on-path guard)`, `mixed (LPIPS guard)` or `mixed (on-path guard, LPIPS guard)` |
| 4 | upper < 0 | worse |
| 5 | else | no difference |
Edges: a gain of exactly 0.5 dB passes. A band needs 3 scenes.
## 12. Explorable range
A band behind fewer than 3 scenes ends the walk. The 95% interval is used.
## 17. Pictures
Camera path ids: showcase-v1, strip-p25, strip-p50, strip-p75
"""

TABLE = {
    "set": "DEV",
    "units": {"refined": "dB", "raw": "dB", "gain_db": "dB"},
    "table1": {"rows": [{"scene": "garden", "off_status": "scored", "a1": {"refined": 21.7683, "raw": 21.9}},
                        {"scene": "stump", "off_status": "scored", "a1": {"refined": -0.049}}],
               "mean": {"n_scenes": 8, "diff": {"mean": 0.62, "lo": 0.12, "hi": 1.1, "n": 8}}},
    "table2": {"bands": [{"band": "0-5", "n_scenes": 8, "too_few": False},
                         {"band": "5-15", "n_scenes": 8, "too_few": False},
                         {"band": "15-30", "n_scenes": 8, "too_few": False},
                         {"band": "30-60", "n_scenes": 2, "too_few": True}],
               "n_scored_scenes": 8,
               "range": {"sentence": "A1 beats the best null up to the 15-30 band", "widest": "15-30", "tested": True}},
    "rehearsals": [
        {"name": "oracle against A1", "gain_db": 6.5, "n_primary": 8,
         "verdict": {"verdict": "better", "gain_db": 6.5, "underpowered": False}},
        {"name": "null against A1", "gain_db": 2.5, "n_primary": 3,
         "verdict": {"verdict": "underpowered: candidate ahead", "gain_db": 2.5, "underpowered": True}},
        {"name": "pending", "status": "incomplete", "verdict": None},
    ],
}

K1 = """# Made-up report

The primary score of garden is 21.77 dB<!--n dev table1.rows[scene=garden] a1.refined 2--> and 21.8<!--n dev table1.rows[scene=garden] a1.refined 1--> dB with one decimal.
Stump is 0.0<!--n dev table1.rows[scene=stump] a1.refined 1--> dB, see the sign rule.

The oracle against A1 is better<!--l dev rehearsals[0]--> by 6.50 dB<!--n dev rehearsals[0] gain_db 2-->, over 8<!--c dev rehearsals[0] n_primary--> scenes.
The second comparison is underpowered: candidate ahead<!--l dev rehearsals[1]-->, 2.50 dB<!--n dev rehearsals[1] gain_db 2--> on 3<!--c dev rehearsals[1] n_primary--> scenes.
The third comparison is incomplete<!--l dev rehearsals[2]--> because a scene is pending.

A1 stays true to 30 degrees<!--r dev table2.range--> on DEV scenes.
The gain bar is 0.5 dB<!--t 10--> and the band walk needs 3 scenes<!--t 12-->.
This was written on 2026-11-11 and follows section 10 and slot S9 and step 45.

| scene | score |
|---|---|
| garden | 21.77<!--n dev table1.rows[scene=garden] a1.refined 2--> dB |

![showcase strip](pic.png)

```
python tools/check_report.py 12345 --flag 99
```
Run `afterframe make 4000` for the rest.

1. First item with no number.
2. Second item about 8<!--c dev table2 n_scored_scenes--> scored scenes.
""" + "\n".join(f"Filler line {'' if i else ''}without any figure." for i in range(8)) + "\n"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@pytest.fixture()
def env(tmp_path):
    (tmp_path / "pic.png").write_bytes(b"\x89PNG made up picture bytes")
    (tmp_path / "table.json").write_text(json.dumps(TABLE))
    (tmp_path / "PREREG.md").write_text(PREREG)
    (tmp_path / "pics.sha256").write_text(f"{sha((tmp_path / 'pic.png').read_bytes())}  pic.png  showcase-v1\n")
    return tmp_path


def run(env, report_text, *extra, name="report.md", list_=False, manifest=True):
    rp = env / name
    rp.write_text(report_text)
    cmd = [sys.executable, str(TOOL), str(rp), "--table", f"dev={env / 'table.json'}", "--prereg", str(env / "PREREG.md")]
    if manifest:
        cmd += ["--manifest", f"pics={env / 'pics.sha256'}"]
    if list_:
        cmd.append("--list")
    cmd += list(extra)
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout


def codes(out):
    return sorted(ln.split(": ", 1)[1].split()[0] for ln in out.splitlines() if ": R" in ln and ln.split(": ", 1)[1].startswith("R"))


def test_k1_clean(env):
    rc, out = run(env, K1, list_=True)
    assert rc == 0, out
    assert "0 uncited" in out and "OK" in out


# each planted wrong report: (old text, new text, expected codes)
PLANTS = {
    "R1": ("21.77 dB<!--n dev table1.rows[scene=garden] a1.refined 2--> and", "31.77 dB<!--n dev table1.rows[scene=garden] a1.refined 2--> and", ["R1"]),
    "R2": ("Second item about", "Second item with 14 images about", ["R2"]),
    "R3": ("gain_db 2--> on 3", "gain_db 2--> on 3", None),  # built in test_r3_*
    "R4": ("| garden | 21.77<!--n dev table1.rows[scene=garden] a1.refined 2--> dB |", "| garden | 21.78<!--n dev table1.rows[scene=garden] a1.refined 2--> dB |", ["R4"]),
    "R5": ("dB, see the sign rule.", "dB, a held-out result.", ["R5"]),
    "R6": ("The oracle against A1 is better<!--l dev rehearsals[0]-->", "The oracle against A1 is worse<!--l dev rehearsals[0]-->", ["R6"]),
    "R7": ("The second comparison is underpowered: candidate ahead<!--l dev rehearsals[1]-->, 2.50", "The second comparison gives 2.50", ["R7"]),
    "R9": ("The gain bar is 0.5 dB<!--t 10-->", "The gain bar is 0.4 dB<!--t 10-->", ["R9"]),
    "R10": ("A1 stays true to 30 degrees<!--r dev table2.range-->", "A1 stays true to 45 degrees", ["R10"]),
}


@pytest.mark.parametrize("key", ["R1", "R2", "R4", "R5", "R6", "R7", "R9", "R10"])
def test_k2_each_planted_alone(env, key):
    old, new, want = PLANTS[key]
    assert old in K1, key
    rc, out = run(env, K1.replace(old, new, 1))
    assert rc == 1, out
    assert codes(out) == want, out


def test_r1_message_has_file_line_and_both_values(env):
    old, new, _ = PLANTS["R1"]
    rc, out = run(env, K1.replace(old, new, 1))
    line = next(ln for ln in out.splitlines() if " R1 " in ln)
    assert line.startswith(str(env / "report.md") + ":3: R1")
    assert "31.77" in line and "21.7683" in line and "21.77" in line


def test_r3_missing_table_row_field_and_null(env):
    base = "Score 21.77 dB<!--n %s-->.\n"
    for cite in ["nope table1.rows[scene=garden] a1.refined 2", "dev table1.rows[scene=nothere] a1.refined 2",
                 "dev table1.rows[scene=garden] a1.nothing 2", "dev rehearsals[0] verdict 2"]:
        rc, out = run(env, base % cite)
        assert rc == 1 and codes(out) == ["R3"], (cite, out)
    t = json.loads((env / "table.json").read_text())
    t["table1"]["rows"][0]["a1"]["refined"] = None
    t["table1"]["rows"][1]["a1"]["refined"] = float("nan")
    t["rehearsals"][2]["gain_db"] = "pending"
    (env / "table.json").write_text(json.dumps(t))
    for cite in ["dev table1.rows[scene=garden] a1.refined 2", "dev table1.rows[scene=stump] a1.refined 2",
                 "dev rehearsals[2] gain_db 2"]:
        rc, out = run(env, base % cite)
        assert rc == 1 and codes(out) == ["R3"], (cite, out)


def test_r4_rounding_cases(env):
    one = lambda text, d: run(env, f"Value {text} dB<!--n dev table1.rows[scene=garden] a1.refined {d}-->.\n")
    assert one("21.77", 2)[0] == 0 and one("21.8", 1)[0] == 0
    assert codes(one("21.78", 2)[1]) == ["R4"]
    assert codes(one("21.7", 1)[1]) == ["R4"]
    assert codes(one("21.7", 2)[1]) == ["R4"]  # wrong number of decimals shown
    rc, out = run(env, "Stump is 0.0 dB<!--n dev table1.rows[scene=stump] a1.refined 1-->.\n")
    assert rc == 0, out  # -0.049 -> "0.0" (|x| < half a unit)
    assert codes(run(env, "Stump is -0.0 dB<!--n dev table1.rows[scene=stump] a1.refined 1-->.\n")[1]) == ["R4"]
    assert codes(run(env, "Stump is 0.0 dB<!--n dev table1.rows[scene=stump] a1.refined 2-->.\n")[1]) == ["R4"]  # -0.05 expected


def test_unit_is_part_of_the_check(env):
    rc, out = run(env, "Score 21.77<!--n dev table1.rows[scene=garden] a1.refined 2--> degrees.\n")
    assert rc == 1 and codes(out) == ["R1"] and "unit" in out
    rc, out = run(env, "Score 21.77<!--n dev table1.rows[scene=garden] a1.refined 2-->.\n")
    assert rc == 1 and codes(out) == ["R1"]


def test_r5_false_alarm_fixed_and_accepted(env):
    cite = "<!--n dev table1.rows[scene=garden] a1.refined 2-->"
    # fixed false alarm: 'test images' describes the images, not the number
    assert run(env, f"Garden scores 21.77 dB{cite} on the off-path test images.\n")[0] == 0
    # fixed false alarm: a negation
    assert run(env, f"Garden scores 21.77 dB{cite}; this is not a test result.\n")[0] == 0
    # accepted false alarm: any other 'test' in the sentence is refused, even when it is innocent
    rc, out = run(env, f"Garden scores 21.77 dB{cite}, and a test of the viewer is next.\n")
    assert rc == 1 and codes(out) == ["R5"]
    rc, out = run(env, f"The final 21.77 dB{cite}.\n")
    assert codes(out) == ["R5"]
    # a table row is one window
    rc, out = run(env, f"| garden | 21.77 dB{cite} | sealed |\n")
    assert codes(out) == ["R5"]
    # the next sentence is not in the window
    assert run(env, f"Garden scores 21.77 dB{cite}. The sealed run comes later.\n")[0] == 0


def test_r5_test_table_needs_matching_sealed_manifest(env):
    t = dict(TABLE, set="TEST")
    t["manifest_sha256"] = sha(b"sealed manifest bytes")
    (env / "test_table.json").write_text(json.dumps(t))
    (env / "renders.sha256").write_bytes(b"sealed manifest bytes")
    (env / "other.sha256").write_bytes(b"something else")
    rp = env / "r.md"
    rp.write_text("The sealed score is 21.77 dB<!--n test table1.rows[scene=garden] a1.refined 2-->.\n")
    base = [sys.executable, str(TOOL), str(rp), "--table", f"test={env / 'test_table.json'}", "--prereg", str(env / "PREREG.md")]
    ok = subprocess.run(base + ["--sealed-manifest", str(env / "renders.sha256")], capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout
    for extra in ([], ["--sealed-manifest", str(env / "other.sha256")]):
        bad = subprocess.run(base + extra, capture_output=True, text=True)
        assert bad.returncode == 1 and codes(bad.stdout) == ["R5"], bad.stdout


def test_r6_claim_without_a_row_and_label_variants(env):
    rc, out = run(env, "Afterframe works and beats everything.\n")
    assert rc == 1 and codes(out) == ["R6"] and "claim without a row" in out
    # a bare label word in the same sentence as a comparison citation must be the table's label
    rc, out = run(env, "The oracle gain is 6.50 dB<!--n dev rehearsals[0] gain_db 2--> and it is worse.\n")
    assert codes(out) == ["R6"]
    assert run(env, "The oracle gain is 6.50 dB<!--n dev rehearsals[0] gain_db 2--> and it is better.\n")[0] == 0
    # 'better' where the table says "underpowered: candidate ahead"
    rc, out = run(env, "The gain of 2.50 dB<!--n dev rehearsals[1] gain_db 2--> is underpowered but better.\n")
    assert codes(out) == ["R6"]


def test_r7_incomplete(env):
    rc, out = run(env, "The pending comparison is done<!--l dev rehearsals[2]-->.\n")
    assert rc == 1 and "R7" in codes(out)


def test_r8_pictures(env):
    k = lambda: run(env, "![x](pic.png)\n")
    assert k()[0] == 0
    (env / "pic.png").write_bytes(b"changed on disk")
    rc, out = k()
    assert rc == 1 and codes(out) == ["R8"] and "sha256" in out
    (env / "pic.png").write_bytes(b"\x89PNG made up picture bytes")
    assert run(env, "![x](pic.png)\n", manifest=False)[0] == 1
    (env / "pics.sha256").write_text(f"{sha((env / 'pic.png').read_bytes())}  pic.png\n")
    rc, out = k()
    assert rc == 1 and "path id" in out
    (env / "pics.sha256").write_text(f"{sha((env / 'pic.png').read_bytes())}  pic.png  hand-picked\n")
    rc, out = k()
    assert rc == 1 and "not in PREREG's list" in out
    (env / "pics.sha256").write_text(f"{sha((env / 'pic.png').read_bytes())}  pic.png  showcase-v1\n")
    (env / "PREREG.md").write_text(PREREG.replace("Camera path ids: showcase-v1, strip-p25, strip-p50, strip-p75\n", ""))
    rc, out = k()
    assert rc == 1 and "fixes no camera-path id list" in out  # fails closed
    rc, out = run(env, "![x](runs/study/places/p01/a.png)\n")
    assert rc == 1 and "forbidden" in out


def test_r10_range_rules(env):
    t = json.loads((env / "table.json").read_text())
    t["table2"]["n_scored_scenes"] = 2
    (env / "table.json").write_text(json.dumps(t))
    rc, out = run(env, "A1 stays true to 30 degrees<!--r dev table2.range-->.\n")
    assert rc == 1 and codes(out) == ["R10"] and "fewer than 3" in out
    t["table2"]["n_scored_scenes"] = 8
    (env / "table.json").write_text(json.dumps(t))
    rc, out = run(env, "A1 stays true to 15 degrees<!--r dev table2.range-->.\n")
    assert codes(out) == ["R10"]  # the edge is 30, not 15


def test_k3_all_ten_at_once(env):
    text = K1
    for key in ("R1", "R2", "R4", "R5", "R6", "R7", "R9", "R10"):
        old, new, _ = PLANTS[key]
        text = text.replace(old, new, 1)
    text = text.replace("The third comparison is incomplete<!--l dev rehearsals[2]-->", "The third comparison is done<!--l dev rehearsals[2]-->", 1)
    text += "Score 5.00 dB<!--n dev table1.rows[scene=nothere] a1.refined 2-->.\n"
    text += "\n![y](pic.png)\n"
    (env / "pics.sha256").write_text(f"{sha(b'other')}  pic.png  showcase-v1\n")
    rc, out = run(env, text)
    assert rc == 1, out
    got = codes(out)
    for c in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10"):
        assert c in got, (c, out)
    assert len(got) >= 10


def test_k4_prose_only(env):
    rc, out = run(env, "Nothing here has a figure. It is only words.\n")
    assert rc == 0 and "0 numbers checked" in out


def test_exempt_classes_and_code(env):
    rc, out = run(env, "Dates 2026-11-11 and 16:40 are fine, so are section 10, sections 12 and 17, S9, N1x4, A1 and step 45.\n"
                       "`afterframe 77 --n 88` and a fence\n```\nnumbers 123 456\n```\nare skipped.\n", list_=True)
    assert rc == 0, out
    assert "[uncited]" not in out
    rc, out = run(env, "Seed 7 is a number.\n")
    assert rc == 1 and codes(out) == ["R2"]


def test_exit_codes(env):
    assert run(env, "x\n", name="a.md")[0] == 0
    p = subprocess.run([sys.executable, str(TOOL), str(env / "missing.md"), "--prereg", str(env / "PREREG.md")], capture_output=True, text=True)
    assert p.returncode == 3 and "NO REPORT" in p.stdout
    (env / "bad.json").write_text("{not json")
    p = subprocess.run([sys.executable, str(TOOL), str(env / "table.json"), "--table", f"dev={env / 'bad.json'}", "--prereg", str(env / "PREREG.md")],
                       capture_output=True, text=True)
    assert p.returncode == 2
    p = subprocess.run([sys.executable, str(TOOL), str(env / "table.json"), "--table", "nonsense"], capture_output=True, text=True)
    assert p.returncode == 2
    p = subprocess.run([sys.executable, str(TOOL)], capture_output=True, text=True)
    assert p.returncode == 2


def test_no_ignore_marker(env):
    rc, out = run(env, "Seed 7 <!-- ignore --> and <!--n dev table1 x 1-->\n")
    assert rc == 1 and "R2" in codes(out)
