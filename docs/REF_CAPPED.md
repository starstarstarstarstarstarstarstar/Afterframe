# Capped all-images model (step 50)

Implements PREREG section 3, paragraph "When the evaluator's all-images model does not fit the card" (commits ad5982d / ac58f97).
No number of that paragraph is changed here: cap 6,000,000 splats; lines 0.10 dB / 0.10 dB / 2 photos.

## Files
| file | what |
|---|---|
| `afterframe/recon/train_ref_capped.py` | the stock `train_gsplat.train()` / `evaluate()`, called unchanged; only the strategy class they build is swapped for a subclass of gsplat's `DefaultStrategy` whose `_grow_gs` returns `(0, 0)` without calling the parent when the count is `>= --max-splats`. Pruning, opacity reset, learning rates, loss, image order: stock. Output = stock layout + `capped_reference.json` {max_splats, peak_splats, final_splats, first_step_at_cap, growth_calls, blocked_calls}. |
| `afterframe/eval/capped_ref_check.py` | the known-answer check (CPU only). Constants `PRIMARY_MAX_DB`, `GUARD_MAX_DB`, `PHOTO_COUNT_MAX`. |
| `tools/ref_capped_chain.sh` | `garden-check` and `scene NAME` (see below). |
| `tests/test_ref_capped.py` | K1, K2, K4, K5. |

## Decisions
- A growth step that starts below the cap may end above it (one step can add up to about the current count). `peak_splats` records the real peak; the gate is "starts with N or more", as written.
- The uncapped garden all-images model whose masks exist is `runs/oracle_garden` (lists `runs/dev/garden/lists/all.txt` / `none.txt`, images_4, 30,000 steps, seed 0; 8,019,292 splats). `runs/dev/garden/ref_O_s0` is the sector-split diagnostic, not an all-images model; the brief's wording was read as "same settings as the all-images model". The capped garden run therefore uses the all-images list.
- Scored renders (the SAME on both mask sets): the stock pipeline on reference cameras = `runs/dev/garden/ref_O_s0/renders/test` (sector, primary) and `runs/calib_garden_30k/renders/test` (every8, guard), raw (no colour fit, no pose nudge), the trainer's own PNGs. Primary = sector split, observed and novelty >= 15 deg, per-photo PSNR capped at 60, mean over photos that count (>= 2 % of pixels). Guard = every8 split, band 0-5. Both ways of counting follow `afterframe.eval.curves`. The paired difference on photos counting under both sets is printed beside the primary diff, with no line.
- Class for "share of pixels given the same class": unobserved / unknown / band 0-5 / 5-15 / 15-30 / 30-60 / 60+. No line.
- Sanity of the scorer on real files (uncapped masks against themselves, written to a scratch folder, never to `runs/capped_check/`): primary 21.769 dB (step 09 printed 21.77), guard 28.264 dB (step 09: 28.27), photos counting 23, same-class share 1.0000.

## Chain
```
tools/ref_capped_chain.sh garden-check    # capped garden model -> runs/dev/garden/ref_capped_s0 ; masks -> runs/refgeom_capped/garden/{every8,sector}/ (never runs/refgeom/) ; check -> runs/capped_check/garden/{result.txt,result.json}
tools/ref_capped_chain.sh scene NAME      # registry first (non-DEV/unusable: exit 2, nothing opened) ; capped model -> runs/dev/NAME/ref_capped_s0 ;
                                          # masks into runs/refgeom_capped/NAME/ ONLY IF runs/capped_check/garden/result.txt ends in "CAPPED REF CHECK PASS", else "REFUSED: capped reference not trusted" (exit 3)
REFCAP_DRYRUN=1 ...                       # prints the training command instead of running it (no GPU)
```
A scene's capped masks carry `capped_reference.json` beside them. If the check fails, the scene is "not scoreable: no reference geometry" (PREREG section 3); nothing here is retried with another cap.
The check prints on its last line `CAPPED REF CHECK PASS` or `CAPPED REF CHECK FAIL <lines that tripped>`.

## Result of the garden check (2026-11-11 19:40, job `20261111-233229-c704fe`, 1,830 s, peak 12,958 MiB): FAIL
Read from `runs/capped_check/garden/result.txt` and `result.json`; the three lines were fixed in PREREG section 3
at 18:21, before a capped model existed.

| what | uncapped masks | capped masks | moved by | line | |
|---|---|---|---|---|---|
| primary (>= 15 deg, sector split, the same stock renders on reference cameras, raw) | 21.769 dB | 22.000 dB | 0.232 dB | 0.10 | **tripped** |
| on-path guard (every-8th, band 0-5 deg) | 28.264 dB | 28.311 dB | 0.047 dB | 0.10 | held |
| test photos counting in the >= 15 deg mask | 23 | 23 | 0 | 2 | held |
| share of pixels given the same class by both mask sets | sector 0.879 · every-8th 0.927 | | | none | printed only |

The capped garden model: ceiling 6,000,000, peak 6,074,353, final 6,040,922 splats, at the ceiling from step 8,000
(80 growth calls, 64 of them blocked). The uncapped one has 8,019,292.

**What follows, by the rule as written:** the capped reference is not trusted. aloe, whose uncapped all-images
model ran out of memory by its own size, is **not scoreable: no reference geometry** — out for every method and
every do-nothing baseline alike. Nothing is retried with another ceiling and the 0.10 dB line is not moved.
aloe's capped training (`20261111-233229-7f0fc1`) had already started when the check ended; the queue cancels only
pending jobs and a running one is not signalled, so it runs to its end and the chain then prints
`REFUSED: capped reference not trusted` (exit 3). No mask is built from it.

**What this does not say.** The check compares one uncapped model with one capped model. How far the primary
number moves between two UNCAPPED all-images models that differ only in their seed has not been measured, so it
is not known whether 0.232 dB is the cap or ordinary run-to-run difference of the reference itself. That
measurement is worth having for every scene's numbers (it is the reference's own uncertainty); it cannot bring
aloe back, because the line was fixed before the run. PREREG is still a draft: only the owner may overturn the
rule, before the freeze.
