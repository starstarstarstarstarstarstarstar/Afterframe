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
