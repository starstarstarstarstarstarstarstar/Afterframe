# How a report must cite (read by `tools/check_report.py`)

Plain meaning: every figure in a report carries an invisible tag naming the table row it was copied from. A script re-reads the table and refuses the report if a figure, unit, rounding, label word, set word or picture does not match. There is no "ignore" marker.

## 1. The five tags (HTML comments, so a rendered page shows nothing)
Put the tag directly after the number, or after its unit (`dB`, `degrees`, `%`, ...).
- number: `21.77 dB<!--n dev table1.rows[scene=garden] a1.refined 2-->` (table, row, field, decimals shown)
- count: `8<!--c dev table2 n_scored_scenes-->` (integer field, written as an integer)
- label: `better<!--l dev rehearsals[0]-->` (the label text just before the tag must equal the row's `verdict`, or `incomplete`)
- threshold: `0.5 dB<!--t 10-->` (this value and unit must stand in PREREG section 10)
- range: `30 degrees<!--r dev table2.range-->` (upper edge of the table's `widest` band)

## 2. ROW / FIELD paths
Dotted names into the table JSON. `name[3]` = list item 3 (negative allowed). `name[key=value]` = the one list item whose `key` prints equal to `value`; zero or several matches is an error (R3). A field path starts inside the row (`a1.refined`, `verdict.gain_db`). No spaces inside a path.

## 3. Exempt number classes (the checker verifies each itself)
- date or time: `2026-11-11`, `16:40` (recognised by pattern).
- reference: a number after section(s), step(s), slot(s), table, figure, row, rule, gate, part, page, line, band, appendix or `§`, also in lists ("sections 10, 12 and 19"). Identifiers glued to letters (`S9`, `A1`, `N1x4`) are not numbers at all.
- threshold: tagged `t SECTION`; verified by finding the same value with the same unit in that PREREG section (R9 if not).
- count: tagged `c`; verified against an integer table field.
- a leading list number (`1.`) or heading number (`## 3.`): structure.
Every other number is R2 (uncited). Reword a number you do not want to cite as a word.

## 4. What is skipped
Fenced code: every line from a line starting ``` (or ~~~) to the next such line, fences included. Inline code between single backticks on one line. Bare `http(s)://` URLs and the `(target)` of a Markdown link. Other HTML comments. Numbers in any of these are not seen.

## 5. Rounding and the sign rule
The shown value is the table value rounded half-even to D decimals and shown with exactly D decimals: 21.7683 is `21.77` (D=2) or `21.8` (D=1). `21.78` or `21.7` is R4 (within two units of the last shown place); further off is R1. Sign rule: a negative value that rounds to zero is written `0.0`, never `-0.0` (-0.049 with D=1 may be `0.0`; with D=2 it must be `-0.05`). Units are checked where the table gives one (see 9): the field must be followed by that unit, else R1. Null, NaN, a string such as "pending", or a missing field cannot be cited as a number (R3).

## 6. R5, the set word
Window = the sentence holding the tag (a sentence ends at . ! ? before a capital letter), or the whole line of a table row. If it cites a DEV, VAL or moving-DEV table and contains `test`, `sealed`, `final` or `held-out result(s)`, it is refused. Not refused: `test` directly before images, cameras, views, photos, poses, split or frames, and a word preceded by not/no/never (+ a/an/any/the). Accepted false alarm: "a test of the viewer is next" in the same sentence is refused, reword it. A TEST table may be cited only if `--sealed-manifest` is given and its sha256 equals the table's `manifest_sha256`.

## 7. R6, R7, R10
- R6: a section 10 label (read from PREREG's table, plus `underpowered: ` forms) in a sentence with a comparison tag must equal that row's label; better / works / beats / outperforms / improves in a sentence with no comparison tag is "claim without a row". A comparison row is one holding `verdict` or status incomplete/underpowered.
- R7: a row that is incomplete or underpowered may be cited only in a sentence containing that word.
- R10: a sentence with "stays true", "remains true", "holds true", "explorable range" or "explorable up to" needs an `r` tag; the number must be the widest band's upper edge in degrees, the range `tested`, at least 3 scored scenes and 3 scenes behind that band.

## 8. Pictures (R8)
Every `![](path)` or `<img src>` must be listed in a `--manifest NAME=PATH` file: lines `<sha256>  <path>  <path-id>` (path relative to the manifest or as written; `#` comments allowed), with the same sha256 as the file on disk, and a path-id from the PREREG line `Camera path ids: a, b, c`. If PREREG has no such line every picture is refused. Paths under runs/study/places or runs/sfm_all/Church are refused unopened.

## 9. What a table file must carry
JSON object. `"set"`: DEV, VAL, TEST or moving-DEV (if absent, the `--table` name must be dev, val, test or moving; a clash is exit 2). Optional `"units"`: {field-name: unit}; units are also inferred from field names ending `_db`, `_deg`, `_pct` and from `psnr`. A TEST table also needs `"manifest_sha256"`. Range node: `table2.range` with `widest` and `tested`, sibling `n_scored_scenes` and `bands` with `n_scenes`.

## 10. Command line and exit codes
`python3 tools/check_report.py REPORT.md [more reports] --table NAME=PATH [--table ...] [--manifest NAME=PATH] [--sealed-manifest PATH] [--prereg docs/PREREG.md] [--list]`
Exit 0 clean; 1 refused (every finding printed as `file:line: Rn message`); 2 bad command line or unreadable table/PREREG/manifest; 3 a report file does not exist. The last lines are `N numbers checked` and `OK` or `REFUSED: n findings`. `--list` first prints each number with its class and `N uncited`.

## 11. Worked example (passes, exit 0)
`table.json`:
```
{"set": "DEV", "units": {"gain_db": "dB"}, "cmp": {"verdict": {"verdict": "better"}, "gain_db": 0.6213, "n_primary": 8}}
```
`report.md`:
```
# Example report

The gain is 0.62 dB<!--n dev cmp gain_db 2--> over 8<!--c dev cmp n_primary--> scenes.
The comparison is better<!--l dev cmp--> than the baseline.
The bar is 0.5 dB<!--t 10-->, written on 2026-11-11, see section 10.
```
Command (from the repo root, with the real PREREG, whose section 10 holds 0.5 dB):
`python3 tools/check_report.py report.md --table dev=table.json --prereg docs/PREREG.md` prints `5 numbers checked` and `OK`, exit 0.

Written by the step that built the checker (commit `6ac0f0d`); the worked example is re-run whenever this page changes.
