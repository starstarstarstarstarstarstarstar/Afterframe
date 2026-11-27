# Session card archive

Old state blocks moved out of `CLAUDE.md` verbatim, newest batch first. Not loaded into context; grep it.

<!-- archived 2026-11-20 05:59Z by card-trim.py -->

## Current state (2026-11-16 20:10 — STOPPED AT THE OWNER'S WORD: at 20:05 the owner wrote "stop what you are doing and tell me the results of the run today". The helper was stopped, the hourly loop cancelled (it was cron `ded50f42`), the GPU queue is empty, the repaint service is off, only the owner's viewer (5391) listens. DO NOT RESUME WORK UNTIL THE OWNER SAYS SO. X44's compute had finished: arm Z (sheets frozen, the rest re-fitted for 2,000 steps) passes both fold lines against both references and the look; nothing of it is merged)
- **The owner was given a summary of the day at 20:10** (in the chat): the flat ceiling re-fit result with the test link `http://localhost:5391/?bundle=x44_room_Z`; one wall sheet built, a second wall failed twice, window wall and floor not worth a sheet; the AI layer (taught views do not spread; the live repaint is clean and invents; a viewer error that overstated the AI share fixed; the viewer's own repaint mode merged); and that the real model away from the filmed path is as smeared as before. Open with the owner: whether `x44_room_Z` looks as clean as today's sheets bundle; grey or cream wall; whether the AI repaint is worth keeping; whether to resume.
- **X44 in one paragraph** (`LOG.md` "X44 record"; lane `runs/investigate/34-sheet-finetune/`: `readings.json`, `known/`, `LOOK_lead.txt`, `look/lead_sheet_1..3.jpg`, room models and bundles under `room/`; score root `runs/rvv/ft44`): on fold leave4 the ceiling composite costs -1.001 dB on the path; with the sheet's rows frozen and the rest re-fitted, Z stands at -0.158 dB [-0.372, +0.029] against the unmodified model and -0.250 [-0.357, -0.149] against the re-fitted unmodified model; off the path -0.094 and -0.040; all four lines hold. A (everything free) scores the same and mottles the ceiling (the look) with LPIPS against it: not offered. Refinement on (the tool as it stood) is 0.17 dB worse on the path. 6,000 steps cost 0.1 dB off the path against 2,000.
- **If the owner says continue, in this order:** (1) review `34-sheet-finetune/scripts/readings.py` (the per-view mean over seeds, then the route's bootstrap) and look at Z at full size at the other eleven poses (`look/*__Z.png` beside `*__plain.png`); (2) merge `sheet-finetune` (worktree `.pq/wt/sheet-ft`, 20548d8) by the protocol (`premerge.py sheet-finetune`); (3) if the owner likes `x44_room_Z`: export it under a proper name beside the other bundles and give the walking link with it (a self bundle for it: `tools/guess_self_bundle.py`, its own cam-depth file from `python -m afterframe.guess.render_views cam-depth --model runs/investigate/34-sheet-finetune/room/Z/model --out FILE`); (4) wall 0's fold reading (never run: `LOG.md` line 2924) with the same frozen re-fit; (5) the taught guess faded out with distance; floaters removed before the repaint.
- **The owner's links** (viewer up on 5391; `localhost`, not 127.0.0.1): the re-fitted flat-ceiling room = `http://localhost:5391/?bundle=x44_room_Z` (beside today's `?bundle=owner_room4_all3_ceil4_wall0_b2c3`; the rejected arm is `?bundle=x44_room_A`); walking with the repaint = `...?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_repaint_b2c3&repaint=1` (needs `bash tools/guess_repaint.sh start`; the service is OFF); the four taught views = `...&guess=owner_room4_guess_sheets_owner4` and `...?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4`. Default bundle unchanged (`owner_room4_all3`).
- **To turn the hourly loop back on** (only the owner): `/loop 1h see progress and continue it`.


<!-- archived 2026-11-20 05:46Z by card-trim.py -->

## Current state (2026-11-16 18:54 — X43 DONE AND MERGED (main cf906fa): the viewer has its own "repaint when the camera rests" mode (no second model, a readout that says what is on screen); with the REAL service it gives the stand-in's pictures to the last bit at the eight test poses; the owner's walking link now uses it; X44 (does a short re-fit on the photos alone remove the flat ceiling's 1.0 dB cost on held-out on-path views, and does the sheet stay clean?) IS WITH A SONNET EXECUTOR; this session's context is very large: CONTINUE IN A NEW SESSION from this card)
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen". No answer yet to anything sent today (eight pictures, the links; open question: grey or cream wall). Default bundle unchanged (`owner_room4_all3`).
- **The owner's links:** walking = `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_repaint_b2c3&repaint=1` (X = marking, R = repaint off, G = layer off; needs the repaint service; the old stand-in link `...&guess=guess_fixture_identity_b2c3_ply&repaint=1` still works and shows the same pictures); the four taught views = `...&guess=owner_room4_guess_sheets_owner4` and `...?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4`. The repaint service at 18:54: running pid 3891119 port 5392 (job 20261116-233346-69204b); it ends itself after 30 idle minutes and HOLDS THE GPU QUEUE (CPU jobs too) while up. X44's queue jobs wait behind it and then hold the queue for about an hour: **when `gpuq.py status` shows nothing of X44 running or pending, start the service again for the owner** (`bash tools/guess_repaint.sh start`). Stop it only when `tail -n 3 runs/guess/repaint/requests.jsonl` shows no request of the owner's (today every request was a check of mine).
- **X43 in one paragraph** (`LOG.md` "X43 record"; lane `runs/investigate/33-self-repaint/`): a guess bundle whose `scene.json` says `"self": true` holds no pieces; made by `tools/guess_self_bundle.py` (the room's: `runs/guess/owner_room4/self_b2c3/bundle`, served as `owner_room4_repaint_b2c3`); checks `tools/shot_guess_self.mjs` (red on main's old code, green on the branch, the older suite green). S7 with the real service: the same six poses shown and two withheld (5.5, 6.6 of 255), shares 73 / 52 / 71 / 73 / 51 / 67 %, 0.0000 of 255 against the stand-in's screenshots; without `&repaint=1` the page equals the plain page exactly. Not tested: frame rate beyond the display's cap. What the repaint is and is not: the X42 record (clean, and not the room where the model is smeared).
- **X44 is with a Sonnet executor since 18:54** (design `LOG.md` "## X44", committed before any run; brief and checkpoints `runs/investigate/34-sheet-finetune/BRIEF.md`, `HANDBACK.md`; worktree `.pq/wt/sheet-ft`, branch `sheet-finetune`; score root `runs/rvv/ft44`; its two test links `viewer/public/x44_room_A`, `x44_room_Z`). Arms on fold leave4, three seeds each: N (the unmodified model re-fitted), A (the ceiling composite re-fitted, everything free), Z (the same with the sheet and its backing frozen); 2,000 steps, no refinement, the parent's thin and needle penalties kept. **When it hands back: LOOK at `34-sheet-finetune/look/overview.jpg` and the pose sheets (today's sheets bundle | A | Z on the full room model) and write the look into `34-sheet-finetune/LOOK_lead.txt` BEFORE opening `RESULT.md` or `readings.json`.** Then: `known/*.json` (K1 to K6), the note's rules (an arm holds a line when the interval's LOWER end is not below it: off the path -0.3, on the path -0.5, against BOTH the unmodified model and N), the record, the review of the trainer diff (`--no-refine`, `--freeze-mask`, thin from step 0 in a fine-tune), the merge by the protocol (`premerge.py sheet-finetune`). A bundle is offered to the owner only if an arm passes the fold AND the look; nothing is called better.
- **If the session died:** `cat runs/investigate/34-sheet-finetune/HANDBACK.md`; `/home/star/Projects/Afterframe/.venv/bin/python -I tools/gpuq.py status`; `ls runs/investigate/34-sheet-finetune/fold/models 2>/dev/null`; `ss -ltnp | grep -E ":539[0-9]"` (5391 = the owner's viewer, 5392 = the repaint service; nothing else should listen).
- **After X44, in this order:** (1) if no arm passes: the exposure explanation of the sheet's cost (a score with one colour fit per region); (2) a taught guess faded out with the distance to its taught views; (3) from X42's look: remove the model's dark floaters BEFORE the repaint (X26's clean-up, or the guess picture as input where one exists) and see whether the invention at windows drops; (4) wall 0's fold reading was never run (`LOG.md` line 2924): the room bundle's wall sheet has no held-out number.


<!-- archived 2026-11-17 01:10Z by card-trim.py -->

## Current state (2026-11-16 18:33 — X42 DONE AND MERGED (main 92a1b27): the stop-and-repaint of the faithful picture, scored on fold leave4 and looked at beside the photos: on average slightly closer off the path in pixel terms, further wherever the model is good, and NOT the room at smeared views (clock erased, a staircase for a window): TOLD TO THE OWNER with a picture at 18:32; the viewer's gate line stays; X41 step 3 (the guess-path fix) is merged since 18:10; X43 (the viewer mode) IS WITH A SONNET EXECUTOR; the repaint service is up for the owner)
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen". No answer yet to anything sent today (seven pictures, the links). Default bundle unchanged.
- **The owner's links** (addresses unchanged): walking = `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=guess_fixture_identity_b2c3_ply&repaint=1` (a stand-in until X43 lands; needs the repaint service); the four taught views = `...&guess=owner_room4_guess_sheets_owner4` and `...?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4`. The repaint service: running pid 3891119 port 5392 (job 20261116-233346-69204b); it ends itself after 30 idle minutes and HOLDS THE GPU QUEUE (CPU jobs too) while up: `bash tools/guess_repaint.sh status` before any queue job; stop it (`... stop`) only when `tail -n 3 runs/guess/repaint/requests.jsonl` shows no request of the owner's.
- **X42 in one paragraph** (`LOG.md` "X42 record"; report `runs/guess/owner_room4/jobs/repaintF_report2/report/`; gate `runs/investigate/32-repaint-faithful/gate_f/RESULT.md`; look `31-guess-on-sheets/LOOK_lead.txt` "X42, R6"): DESCRIPTIVE (the file route's known answer missed its LPIPS line; ruling on file). Repaint minus the model's own picture: off the path +0.301 dB raw [+0.037, +0.519] (closer at 157 of 200), in the gaps -1.919 dB (closer at 0 of 112), sign change near 24 dB of the model's own quality. The existing gate line (the viewer's 7.77) withholds all 24 gap views with reliability 0 and beats both "always" and "never" for this input: it stays. As an input the faithful picture is as good as the guess picture by PSNR. The score cannot see a missing clock; my eye cannot see the damage to a good picture: neither alone supports "works".
- **X43 is with a Sonnet executor since 18:17** (design `LOG.md` "## X43"; brief and checkpoints `runs/investigate/33-self-repaint/BRIEF.md`, `HANDBACK.md`; worktree `.pq/wt/guess-self`, branch `viewer-guess-self` cut from 5b8867c; its test servers use 5394, 5395, 5397). When it hands back: check its proof files, LOOK at its pictures, review the diff of `viewer/src/guess.ts`, merge by the protocol (`premerge.py viewer-guess-self`), then S7 myself: the real service at the eight poses against `31-guess-on-sheets/fileFix/real_repaint_A` (two runs of the stand-in were identical to the last bit, so any difference is the mode's), make the self bundle for `owner_room4_all3_ceil4_wall0_b2c3` (`tools/guess_self_bundle.py`, cam-depth file `runs/guess/owner_room4/sheets_b2c3/cam_depth.json`), link it under `viewer/public`, look, then give the owner the new link in place of the stand-in.
- **If the session died:** `cat runs/investigate/33-self-repaint/HANDBACK.md`; `ss -ltnp | grep -E ":539[0-9]"` (5391 = the owner's viewer, 5392 = the repaint service; anything on 5394 / 5395 / 5397 is the X43 executor's and has a pidfile in its lane); `gpuq.py status`.
- **After X43, in this order:** (1) the fine-tune of the sheet composite on the photos alone (the faithful lane: the composite stood 1.68 dB under the plain model at the filmed cameras; a note first); (2) a taught guess faded out with the distance to its taught views; (3) open idea from X42's look: the repaint turns the model's dark floaters into objects, so removing floaters BEFORE the repaint (the clean-up of X26, or the guess picture as input where one exists) may cut the invention at windows.


<!-- archived 2026-11-16 23:54Z by card-trim.py -->

## Current state (2026-11-16 18:14 — X41 STEP 3 DONE AND MERGED (main 1e58e36): the viewer reads a guess the way it read the faithful model (same kind of file, same precision); a do-nothing guess reads 0 changed pixels exactly; the owner's two taught links work without the hand-set key; test viewers stopped; X42 (the repaint of the faithful picture scored on fold leave4) IS RUNNING under a Sonnet executor (its jobs hold the GPU queue); the owner's repaint service has ended itself; NEXT = X42's look and reading, then X43 (the viewer mode))
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen". No answer yet to anything sent today. Default bundle unchanged.
- **The owner's links** (unchanged addresses; AI parts labelled, nothing called better): walking = `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=guess_fixture_identity_b2c3_ply&repaint=1` (a stand-in until X43; while moving its readout now says 0 % / "no pixel changed", still under the word "guess"; the repaint needs `bash tools/guess_repaint.sh start`, which is a GPU queue job and waits behind X42's jobs); the four taught views = `...&guess=owner_room4_guess_sheets_owner4` (sheet start) and `...?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4` (plain start).
- **X41 step 3** (`LOG.md` "record 1", "record 2"; lane `runs/investigate/31-guess-on-sheets/fileFix/`): both causes found (file kind, precision); fix 8485567 on `viewer-guess-file`, merged by the protocol. NOT run: the suite's `--repaint-known` part (it compares against viewer copies older than the faithful path's change of defaults). The real repaint service WAS re-checked on the fixed code at 18:29 (eight poses, twice: shown at six, withheld at two as before; two runs identical to the last bit; `fileFix/real_repaint_A`, `_B`); the service is up again for the owner since 18:24 (queue job `20261116-232401-38652c`, ends itself after 30 idle minutes: check `bash tools/guess_repaint.sh status` before any GPU job).
- **X42 stopped at a failed known answer and was ruled on** (18:29; `LOG.md` "X42, the lead's ruling", `32-repaint-faithful/known/lead_ruling_x42_f1file.json`): the 8-bit file route misses its LPIPS line (0.00215 against 0.002; PSNR lines held), as on 14 November; the gate stays failed, the tables are DESCRIPTIVE, a file-against-file form is added; the executor was resumed to add `--lead-ruling` to `report-f`, re-run the report into `jobs/repaintF_report2`, then R5.
- **X42** (`LOG.md` "## X42"; brief and checkpoints in `runs/investigate/32-repaint-faithful/`: `BRIEF.md`, `HANDBACK.md`; code on branch `guess-repaint-f` in `.pq/wt/guess-repaint-f`, commit fd91b2d at the first checkpoint): jobs `repaintF_*` under `runs/guess/owner_room4/jobs/`. **When it hands back: LOOK at `32-repaint-faithful/look/sheet_look.jpg` and write the look into `31-guess-on-sheets/LOOK_lead.txt` BEFORE opening `RESULT.md`, `readings_f.json` or `gate_f/RESULT.md`.** Then apply the note's rules, write the record, merge the branch by the protocol (`premerge.py guess-repaint-f`).
- **X42's look is written** (18:17, before any score existed: `31-guess-on-sheets/LOOK_lead.txt` "X42, R6"): where the fold's model is smeared, the repaint of its picture reads like a photo of A room like this one: the wall clock is erased in all five such views, a window gains a dark object, a staircase or a vent box, furniture is replaced; where the model is good it is a mild sharpening. The owner has NOT been told yet: tell it with the numbers and a three-row picture (photo | model | repaint).
- **X43 is with a second Sonnet executor since 18:17** (brief and checkpoints: `runs/investigate/33-self-repaint/BRIEF.md`, `HANDBACK.md`; worktree `.pq/wt/guess-self`, branch `viewer-guess-self`; its test servers use ports 5394, 5395, 5397 and must be free again at its hand-back). S7 (the real repaint service at the eight poses) is the lead's, after the merge.
- **X43** (`LOG.md` "## X43", design note 5fd5700, no code): a guess bundle marked `"self": true` = no second model, main.ts's direct draw while moving, the repaint of the faithful picture at rest, a truthful readout. Build in a worktree cut from main after X42's branch is merged or beside it (it touches `viewer/src/guess.ts` only); test viewer on its own port as in step 3 (`fileFix/green.vite.config.mjs` is the pattern; fixtures by `tools/guess_fixtures_self.py`).
- **If the session died:** `cat runs/investigate/32-repaint-faithful/HANDBACK.md`; `gpuq.py status`; `ls runs/guess/owner_room4/jobs/ | grep repaintF`; nothing else of mine runs (`ss -ltnp | grep -E ":539[0-9]"` shows 5391 only).
- **After X43:** the fine-tune of the sheet composite on the photos alone (the faithful lane: it stood 1.68 dB under the plain model at the filmed cameras); a taught guess faded out with the distance to its taught views.


<!-- archived 2026-11-16 23:35Z by card-trim.py -->

## Current state (2026-11-16 18:00 — X41 STEP 3 IN PROGRESS: both causes of the guess-path difference are known (the kind of file AND the precision setting: with both the same, identical pieces give exactly the faithful picture, 0 of 255 at eight poses); the code fix is WRITTEN on branch `viewer-guess-file` (worktree `.pq/wt/guess-file`), NOT committed, NOT merged, its browser suite is running; X42 (the repaint of the faithful picture scored on fold leave4) is with a Sonnet executor; TWO TEST VIEWERS ARE UP on 5394 and 5395 (stop them by their pid files when done))
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen". No answer yet to anything sent today. Default bundle unchanged. The owner's links are in the 17:40 block below (best for walking: the fixture link with `&repaint=1`); until the fix is merged, `&ext=1` at the end of an AI-layer link removes the last small difference.
- **X41 step 3** (`LOG.md` "## X41 step 3" note a9811e3, "record 1"): K0 passed (0.0000 of 255 at eight poses with `&ext=1`). The fix in the worktree: `viewer/src/guess.ts` (`fileKind`, `guessFile`; the guess mesh follows the faithful mesh's kind of file and `extSplats`; a readout line when the kinds differ), `tools/shot_guess.mjs` (checks `fileRule`, `selfFiles`, `fileKinds`; `selfRaw` now on a fixture that names no file), `tools/guess_fixture.py`, new `tools/guess_fixtures_self.py` + `tests/test_guess_fixtures_self.py` (10 passed); `tsc --noEmit` clean.
  - **Running** (background command of this session): the suite against main's code on 5395 (RED, expected to fail the new checks), then against the branch on 5394 (GREEN): `runs/investigate/31-guess-on-sheets/fileFix/red.json`, `green.json`, `*.rc`, `suite_times.txt`.
  - **Then:** read both; LOOK at `fileFix/green_shots/`; commit the branch; `python3 ~/.claude/skills/afterframe-merge/premerge.py viewer-guess-file` and the merge protocol. The owner's viewer is a vite dev server on main's files, so the merge changes it at once: re-shoot the owner's four views (`31-guess-on-sheets/shot_gonly.mjs`), take the hand-set `"file"` keys out of the two taught bundles again (originals in `scene.json.before_file_ply`), write the record, tell the owner.
  - **The two test viewers:** pids in `fileFix/green.vite.pid` (5394, the branch) and `fileFix/red.vite.pid` (5395, main's code); stop each with `kill $(cat FILE)` after checking `ss -ltnp | grep -E ":539[45]"` shows that pid. Never touch 5391.
- **X42** (`LOG.md` "## X42", 0bc4c33): brief `runs/investigate/32-repaint-faithful/BRIEF.md`; the executor checkpoints into `HANDBACK.md` there; code in `.pq/wt/guess-repaint-f` (branch `guess-repaint-f`); its GPU jobs wait behind the owner's repaint service. **LOOK at `32-repaint-faithful/look/sheet_look.jpg` and write the look BEFORE opening `RESULT.md`.** Then the merge protocol for that branch.
- **If the session died:** `cat runs/investigate/31-guess-on-sheets/fileFix/*.rc`; `ss -ltnp | grep -E ":539[45]"`; `cat runs/investigate/32-repaint-faithful/HANDBACK.md`; `gpuq.py status`; `bash tools/guess_repaint.sh status`. Nothing of step 3's code is committed: `git -C .pq/wt/guess-file status --short`.
- **After these:** the viewer mode (`repaint=1` with no guess model = the faithful picture while moving, its repaint at rest, a truthful readout), with X42's gate reading deciding where it withholds; then a taught guess faded out with the distance to its taught views.


<!-- archived 2026-11-16 23:17Z by card-trim.py -->

## Current state (2026-11-16 17:40 — X41 STEPS 2 AND 2b DONE: (1) FOUND AND WORKED AROUND A VIEWER ERROR: the guess path reads `scene.spz` (compressed) while the faithful path reads `scene.ply`; that alone speckled the constructed ceiling and made identical pieces read 52 to 54 % "AI-generated"; the owner's two taught bundles now carry `"file": "scene.ply"` (copies kept), verified at the owner's four views; (2) the live repaint of the FAITHFUL picture works through a fixture (6 of 8 never-taught poses, no speckle); the repaint service is up for the owner (ends itself after 30 idle minutes); NEXT = the code fix and the viewer mode, in the order of the last bullet; nothing else is running)
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen"; (15 Nov) "why cant we just extroplated the 3d object from one side". No answer yet to anything sent today. Default bundle unchanged.
- **The owner's links today, all AI parts labelled, nothing called better:**
  - Best for walking: `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=guess_fixture_identity_b2c3_ply&repaint=1` = the real model while moving, the AI repaint about a second after stopping (needs `bash tools/guess_repaint.sh start`). It is a FIXTURE: the readout says "AI guess ... 2 to 4 %" while moving, which is false for it; told to the owner.
  - The four taught views (clean while moving near them): `...?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_guess_sheets_owner4` (sheet start) and `...?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4` (plain start, on the default bundle); keys G, X; add `&repaint=1` for the repaint at rest.
- **What the owner was told and later corrected:** the "coloured speckle away from the taught views" was the compressed file, not the AI (corrected 17:40); the AI-made percentages before 17:40 were 1 to 12 points too high; the plain-against-sheet difference was overstated from scorer renders (corrected 17:07).
- **Before any GPU job:** `bash tools/guess_repaint.sh status`; if up, `tail -n 3 runs/guess/repaint/requests.jsonl`; stop it (`bash tools/guess_repaint.sh stop`) only when the owner is not using it.
- **Today's findings in one place** (`LOG.md` "X40 record 1" to "X41 step 2b record"; looks in `runs/investigate/31-guess-on-sheets/LOOK_lead.txt`): teaching cleans a saved view in about 90 GPU-seconds and does not reach beyond it; the live repaint is shown at 6 of 8 never-taught poses and reads like a photo there (0.6 s per picture), with either input; every repaint scored against real photos (fold leave4) had a guess model's picture as input and was closer to the truth only where the model's picture was poor (under 24 dB: +0.30 dB; above: -0.40 to -1.06 dB); two guesses of the same smear differ, which marks invention; the repaint proxy is not a ranking of looks.
- **If the session died:** everything above is recorded and committed; `gpuq.py status`; the repaint service as above; start at the next bullet.
- **NEXT, in this order (nothing started):** (1) the code fix by the merge protocol in a worktree: `viewer/src/guess.ts` line 225 reads the same kind of file as the faithful mesh (`main.ts` line 250 shows the existence check), `afterframe/guess/export_guess.py` names the file, a test with an identity fixture and a stated share; then remove the hand-set `file` keys or keep them, say which. (2) A viewer mode: `repaint=1` with no guess model = the faithful picture while moving, its repaint at rest, a truthful readout; today the fixture `runs/guess/owner_room4/fixture_identity_b2c3_ply` stands in. (3) Score the repaint with the faithful picture as input on fold leave4 (`tools/guess_repaint_eval.py` only puts that arm on sheets today) and check the 7.77 line for that input, before calling it the recommended way. (4) The 1.5-of-255 residual between the two drawing paths. (5) Later: a taught guess faded out with the distance to its taught views (the stations are in the run's `plan.json`, not in the bundle); the fine-tune of the sheet composite on photos alone.
- **Owner's links (faithful, unchanged):** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream, the rule's pick) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.


<!-- archived 2026-11-16 23:02Z by card-trim.py -->

## Current state (2026-11-16 17:17 — X41 STEP 1 DONE AND SENT: the live repaint on rest was shown at 6 of the 8 never-taught poses and each of the six reads like a photo; at 2 the viewer withheld it (its own 7.77 rule) and kept the guess model; the owner has the link and one picture; THE REPAINT SERVICE IS UP for the owner since 17:15 (queue job `20261116-221514-b30caf`; it ends itself after 30 idle minutes and HOLDS THE GPU QUEUE until then); NEXT = the X41 design note (what to read and decide is in the last bullet); nothing else is running)
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen"; (15 Nov) "why cant we just extroplated the 3d object from one side". No answer yet to anything sent today (five pictures, three links, the grey-or-cream wall). Default bundle unchanged.
- **What the owner has, all as AI-made, nothing called better:** (1) taught guess, sheet start: `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_guess_sheets_owner4` (G = guess, X = marking); (2) taught guess, plain start, on the default bundle: `...?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4`; (3) live repaint: link (1) plus `&repaint=1`, with `bash tools/guess_repaint.sh start`. Told: a taught guess only cleans its four views (press G away from them); the repaint is per stop, unverified, sometimes further from the truth than the model in the held-out tests, and does not hold while moving.
- **Before any GPU job:** `bash tools/guess_repaint.sh status`; if it is up, `tail -n 3 runs/guess/repaint/requests.jsonl` (times of the last requests): stop it (`bash tools/guess_repaint.sh stop`) only when the owner is not using it; never by any other means.
- **Today's findings** (`LOG.md`: "X40 record 1", "X40 control record 1" + addendum, "X41 step 0 record", "X41 step 1 record"; my looks in `runs/investigate/31-guess-on-sheets/LOOK_lead.txt`; pictures under that lane):
  - Teaching (346 GPU-seconds for four views) makes the owner's four views clean; it does not reach beyond them (midpoints barely cleaner, 60-degree turns the same or worse, a coloured speckle on the constructed ceiling); it cannot cover a walk.
  - Sheet start against plain start: close in the owner's viewer (the sheet start has the clearer ceiling at C and crisper mounts; the plain start no curved line at B). The scorer's check renders overstated it; corrected to the owner.
  - The repaint proxy is not a ranking of looks (it disagreed with my look at B); two taught models disagree where content is invented.
  - The live repaint: 6 of 8 shown, 0.6 s per picture in the service, 3.3 to 3.8 s from page load; its INPUT is the guess model's picture (`viewer/src/guess.ts`), and while moving the viewer shows that guess model.
  - At the filmed cameras the sheet line stood 1.68 dB under the plain line before teaching and 0.26 dB after (photos plus pseudo-views).
- **If the session died:** `gpuq.py status`; the repaint service's state as above; everything of today is recorded and committed; start at the next bullet.
- **X41 design note, to write next (nothing written):** the combination wanted is the faithful picture while moving, the repaint at rest, a taught guess only near its taught views. Read first: `docs/research/GUESS_LAYER.md` sections 4, 4b, 4c (what was measured against real photos on fold leave4: where the repaint is closer and where further; what picture was its input there) and the top comments of `viewer/src/guess.ts`. Decide between (a) a guess bundle that IS the faithful model (does `afterframe.guess.export_guess` allow a run with no rounds?) and (b) a viewer option (no guess model while moving; a taught guess faded out with the distance to its taught views). A change of the repaint's input needs its own check on fold leave4 with `tools/guess_repaint_eval.py` before the owner gets a new link. Open ideas beside it: a fine-tune of the sheet composite on the photos alone (the faithful lane); the disagreement of two taught models as a stronger marking.
- **Owner's links (faithful, unchanged):** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream, the rule's pick) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.


<!-- archived 2026-11-16 22:41Z by card-trim.py -->

## Current state (2026-11-16 17:09 — X40, ITS CONTROL AND X41 STEP 0 ARE DONE AND SENT: the taught guess is clean AT the owner's four views (two versions, both linked) and does NOT reach beyond them (half-way to the next view or 60 degrees round: no cleaner, the constructed ceiling speckled); X41 STEP 1 (the live repaint on rest at the same eight never-taught poses, look only) is with a background executor (lane `runs/investigate/31-guess-on-sheets/repaint_between/`, checkpoint `HANDBACK.md` there; note `LOG.md` "## X41 step 1"); NEXT = when it hands back: check its proof files, LOOK at `repaint_between/sheet_mid.jpg` and `sheet_turn.jpg` beside step 0's, write the look, record, tell the owner with one picture; make sure the repaint service is stopped (`bash tools/guess_repaint.sh status`))
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen"; (15 Nov) "why cant we just extroplated the 3d object from one side". Wall 0's two colourings (sent 14:42) are unanswered. Default bundle unchanged. No answer yet to anything sent today.
- **What the owner has** (sent 16:53 and 17:07, everything as AI-made, nothing called better): `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_guess_sheets_owner4` (taught from the sheet composite) and `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4` (taught from the plain model, on the default bundle); keys G (guess on or off) and X (marking). Told: the guess only cleans the four taught views, so press G away from them; details I could not check (three ceiling fixtures and a curved line at B; a chair, a wooden piece and a cable at A).
- **Findings** (`LOG.md` "X40 record 1", "X40 control record 1" and its addendum, "X41 step 0 record"; my looks, each written before its numbers, in `31-guess-on-sheets/LOOK_lead.txt`):
  - Taught from the sheet composite, 346 GPU-seconds for four views: the repaint proxy fell 33 to 54 % at the four views, 36 of 36 never-trained poses lower, worse by over 1 dB at 39 of 1,200 filmed cameras.
  - Control, taught from the plain model: in the OWNER'S VIEWER the two are close (the sheet start has the clearer ceiling at C and crisper lamp mounts; the plain start has no curved line at B). The check renders (scorer) had shown spikes and a veil the browser does not draw: my first look overstated the difference and an interim message repeated it; corrected with the second send.
  - The proxy and my look disagreed at B (3.63 plain against 4.07 sheets): the proxy counts what a repaint would change, not what looks better.
  - Two taught models disagree where content is invented (A's bottom right, the chair by the door, B's fixtures).
  - Reach (step 0, eight never-taught poses in the viewer): midpoints barely cleaner; 60-degree turns the same or worse; the guess adds a coloured speckle to the constructed ceiling where it was not taught. Teaching cannot cover a walk.
  - At the filmed cameras the sheet line stood 1.68 dB under the plain line before teaching and 0.26 dB under after (6,000 steps on photos and pseudo-views).
- **X41 step 1, how it runs:** ONE queue job starts the repaint service inside itself (`tools/guess_repaint.sh start --inside-queue-job`; a plain `start` would hold the queue and the screenshot job would wait behind it), loads `?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_guess_sheets_owner4&repaint=1&pose=...` at the eight poses of `31-guess-on-sheets/POSES_between.txt`, pictures with the marking on and off, then stops the service. Falsified if fewer than four of eight are cleaner by my look.
- **If the session died:** `gpuq.py status`; `bash tools/guess_repaint.sh status` (stop it if it is up and nothing uses it); read `31-guess-on-sheets/repaint_between/HANDBACK.md`; the note is the spec; the earlier repaint screenshots of 14 Nov and their script are under `runs/guess/owner_room4/shots_real_repaint/` and `.pq/pq-20261114-guess/` (use Bash there, not Read).
- **After that (X41 design, nothing written):** if the repaint is clean where the camera rests: tell the owner how to use it (`bash tools/guess_repaint.sh start`, add `&repaint=1`; it is a queue job, so stop it before any training); a viewer change that fades a TAUGHT guess out with the distance to its taught views (today any guess shows wherever r is 0); open ideas: a fine-tune of the sheet composite on the photos alone (could take the ceiling sheet past the on-path line it failed; could also re-smear it), and the disagreement of two taught models as a stronger marking.
- **Owner's links (faithful, unchanged):** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream, the rule's pick) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.


<!-- archived 2026-11-16 22:18Z by card-trim.py -->

## Current state (2026-11-16 16:53 — X40 DONE AND SENT: the guess layer taught at the owner's four saved views from the sheet composite is clean at all four (repaint proxy -33 to -54 %, 36 of 36 never-trained poses lower, worse by over 1 dB at 39 of 1,200 filmed cameras); one new defect (a crisp curved line on the ceiling at B); two browser sheets and the link went to the owner at about 16:53 as AI-made; the CONTROL (the same views taught from the plain model, queue job `x40_teach_plain_owner4`, queued 16:52) is RUNNING; NEXT = when it ends: LOOK FIRST (plain beside sheets at A, B, C, D), write the look, then read `result.json`, apply the rule in `LOG.md` "X40 control"; after that a design note for X41 = the walk BETWEEN taught views)
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen"; (15 Nov) "why cant we just extroplated the 3d object from one side". Wall 0's two colourings (sent 14:42) are unanswered. Default bundle unchanged.
- **X40 result** (`LOG.md` "X40 record 1", f69c66d; lane `runs/investigate/31-guess-on-sheets/`, output `runs/guess/owner_room4/teach/sheets_owner4/`): 346 GPU-seconds for the four views. My look, written before the numbers (`LOOK_lead.txt`, `look/pair_A_C.jpg`, `look/pair_B_D.jpg`): couch, television, bookshelf, door at A and cabinets, fridge, stove at C have clean edges; the constructed ceiling and wall stay flat. Proxy composite -> taught: A 7.93 -> 3.66, B 6.10 -> 4.07, C 6.82 -> 4.25, D 4.91 -> 3.19. Damage at the filmed cameras: mean +1.08 dB against the composite (the fine-tune wins back part of the sheets' cost on the photos; not a gain of the guess). In the viewer 87 / 91 / 78 / 80 % of the view is marked AI-made.
- **Not verified, told to the owner:** at B three round ceiling fixtures (top right) and the curved line; at A the white chair by the door, a wooden piece and a cable at the bottom right. The proxy says "clean", never "the room".
- **Owner's guess link:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_guess_sheets_owner4` (G = guess on or off, X = marking; link `viewer/public/owner_room4_guess_sheets_owner4`).
- **The control** (note `LOG.md` "X40 control", written before its render): script `31-guess-on-sheets/job_teach_plain.sh`, exit code in `job_teach_plain.rc`, output `runs/guess/owner_room4/teach/plain_owner4/`. Pictures: `check/taught/v<k>_t<NN>.png` of both runs side by side (the saved view is the file whose name matches `v\d_t\d+.png`; build as `look/pair_*.jpg` was built). Rule: plain start's ceiling (B, D) or right wall (A) visibly worse at two or more views = the sheet composite stays the base; no difference worth naming at three or more = offer the guess on the default bundle too (`ln -s "$PWD/runs/guess/owner_room4/teach/plain_owner4/bundle" viewer/public/owner_room4_guess_plain_owner4`, then `?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4`). Browser shots: `31-guess-on-sheets/shots_guess.sh` (edit the bundle and guess names and the output folder; it refuses an existing folder).
- **If the session died:** `gpuq.py status`; `cat runs/investigate/31-guess-on-sheets/job_teach_plain.rc`; the tool resumes from its `done/` markers when the same command is submitted again.
- **X41, the idea (nothing written or built):** the teach tool cleans a saved view in about 90 GPU-seconds, but only that view and the route to it; a walk passes between them. To weigh in the note: a set of taught views that covers the room at the heights the owner walks (cost and damage grow with the count); the live repaint on rest (`tools/guess_repaint.sh start`, `&repaint=1`: any resting view, not while moving); teaching whatever views the owner saves with P. Read `docs/research/GUESS_LAYER.md` G4 and G5 first (routes aimed at views against blind routes).
- **Owner's links (faithful, unchanged):** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream, the rule's pick) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.

## Current state (2026-11-16 16:36 — X40 IS RUNNING: the merged guess-layer teach tool, unchanged, on the owner's four saved views, started from the sheet composite (queue job `x40_teach_sheets_owner4`, script `runs/investigate/31-guess-on-sheets/job_teach.sh`, output `runs/guess/owner_room4/teach/sheets_owner4/`; note `LOG.md` "## X40", 3eef669, readings and predictions fixed before any render); NEXT = when it ends: LOOK FIRST (composite beside taught at A, B, C, D: `teach/sheets_owner4/check/`), write the look down, THEN read `result.json` (the proxy, the never-trained poses, the damage count); if it holds, link the bundle and send the owner pictures with what it erased or invented named)
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen". Wall 0's two colourings (sent 14:42) are unanswered. Default bundle unchanged.
- **Why X40:** the sheet line is finished at the owner's views (block below); what is left there is furniture and cabinets (45 and 47 % of A and C on no flat surface). The guess layer (`docs/research/GUESS_LAYER.md`, merged 14 Nov) is the project's tool for that: a separate model taught with Difix3D+ repaints (research-only licence), shown only beyond the reliable distance, every AI-made pixel marked. The owner's four views of 15 Nov were never taught and it was never started from a model with the sheets.
- **How it runs:** `GUESS_F` = `GUESS_START` = `28-walls/b2/models/w0_C3/model` (ceiling + wall 0, grey colouring), its own `runs/guess/owner_room4/sheets_b2c3/cam_depth.json`, bundle `owner_room4_all3_ceil4_wall0_b2c3`, name `sheets_owner4`, views `31-guess-on-sheets/VIEWS_owner4.txt`. Three rounds of 2,000 steps, nothing tuned. G6 took 508 GPU-seconds for three views; expect 15 to 40 minutes.
- **After it ends** (the tool prints the link line): `ln -s "$PWD/runs/guess/owner_room4/teach/sheets_owner4/bundle" viewer/public/owner_room4_guess_sheets_owner4`, then `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_guess_sheets_owner4` (keys G and X: the guess and its marking); browser shots by page loads with `runs/investigate/12-recipe-fullsize/viewer_pair/shot_pair.mjs` or the guess run's own shot script (`runs/guess/owner_room4/shots_real_*`).
- **Evidence rule for a guess:** no photo exists at a taught view: pictures looked at, the repaint proxy, never-trained poses, the damage check. Never "better", never in a faithful table.
- **If the session died:** `gpuq.py status`; `cat runs/investigate/31-guess-on-sheets/job_teach.rc`; the tool resumes from its `done/` markers when the same command is submitted again.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream, the rule's pick) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.


<!-- archived 2026-11-16 22:10Z by card-trim.py -->

## Current state (2026-11-16 15:51 — THE SHEET LINE IS FINISHED AT THE OWNER'S FOUR VIEWS: ceiling built (X34), wall 0 built twice and with the owner in two colourings (X36 record 3), wall 1 cannot take a sheet (record 3), the window wall has too little bare wall (X39 record 1, 7ff9985: stopped before its build by my ruling), the floor is 0 to 3 % of the views (X38); nothing is running; NEXT = the furniture and cabinets, which are 45 and 47 % of views A and C: read `docs/research/OFFPATH_CAUSES.md` and `docs/LANDSCAPE.md` FIRST, then write a design note (X40) before any build; or act on the owner's answer if one comes)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Sent 14:42: wall 0's second build in two colourings (grey `..._wall0_b2c3`, cream `..._wall0_b2`); 14:55: the tinted census picture. No answer yet. Default bundle unchanged.
- **X39 in one line:** the window wall's region is 15.6 % of view A but its bare wall is a thin frame round the windows: 1,624 sheet cells after the rules (9 % of the wall's grid = 1.4 % of view A; 2.6 % with the fronted rule repaired). No build, no bundle. Files: `28-walls/x39/` (`HANDBACK_x39.md`, `known/`, `look/masks_spread.jpg`, `look/w6/rules_panel.png`, `known/lead_ruling_x39_stop.json`).
- **Kept from X39 for later:** the NEAR rule (cells that cameras within 1.0 of the plane see leave the footprint; `through.py`, `make_texture5.py --rules ...,near`; known answers pass); a planes-file option (`X39_PLANES`, `WALL_LANE` environment variables); the finding that FRONTED means "hidden from afar" on a far wall (58 % of the window wall's fronted cells; 3 % of wall 0's): not repaired, the repair is written in the record.
- **Not spent:** the held-out reading of wall 0's second build and a review (it cannot earn "better": it sits on the ceiling sheet, which failed the on-path line at -1.00 dB).
- **For X40, what is known going in:** `30-sheet-census/views/all_b2c3_classes.jpg` shows what is on no flat surface (couch, table, television corner, cabinets, fridge, island, staircase); `OFFPATH_CAUSES.md` lists 2DGS and PGSR as open and not tried, and Difix as scored; longer training helps on the path and costs off it (X24 part B); the piece-size limit opened holes (X28); the clean-up filter changed nothing visible (X26). Do not re-derive these: read the records.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream, the rule's pick) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.


<!-- archived 2026-11-16 21:56Z by card-trim.py -->

## Current state (2026-11-16 15:39 — X39 IS BUILDING: the window end wall's sheet with the NEAR rule (note `LOG.md` "## X39", a7c47e0, written before any tool or number; one background builder, lane `runs/investigate/28-walls/x39/`, checkpoint `x39/HANDBACK_x39.md`; stage 1, NO export); NEXT = when it returns: check its known answers (`x39/known/*.json`), LOOK at `x39/look/masks_spread.jpg`, the rules panel, the previews at A (every arm) and the rows of frames 401 and 681, read the table with the diluted reading, run my own composite check, and only then export beside the others and send it with its cost)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Wall 0's second build was sent at 14:42 in two colourings (grey `..._wall0_b2c3`, cream `..._wall0_b2`); no answer yet, so X39 builds on the rule's arm `28-walls/b2/models/w0/model`. Default bundle unchanged.
- **The plane** (`28-walls/x39/plane_lead.json`): n = X37's x axis, D = 6.28, vertical; two sources agree (sparse points of the wall's layer: median 6.278, rms 0.071; depth layer's back 6.16 to 6.38). Error said: offset 0.06, angle 1 degree.
- **Who sees it:** 43 of 240 sampled photos; 38 from 8 to 20 units; frames 401, 406 (under 0.5, picture's edge) and 681 to 691 (0.5 to 1.0, the desk nook = this wall's bay end).
- **NEAR rule (new, fixed in the note):** a cell with 30 or more crossing rays from cameras within 1.0 of the plane leaves the footprint (grown two cells). Known answers: wall 0 unchanged by it; a planted near camera.
- **Extra reading fixed in the note:** the 60-photo mean dilutes (few photos see this wall), so a candidate also needs the mean over the photos whose mask holds 1 % or more under 1.0 dB, none over 3.0, and frames 401 and 681 each under 1.0.
- **Predictions** are in the note (near cells at the bay end; sheet 8,000 to 16,000 cells; under 0.4 dB on the 60 photos; C0 a different tint again).
- **If the session died:** read `x39/HANDBACK_x39.md` (it lists each step's command and proof file); `gpuq.py status`; the builder's brief is in the session transcript, and the note is the spec. Export afterwards: `bash 28-walls/jobs/export_walls.sh <model dir> <name>` through the queue after writing `28-walls/known/lead_looked_<name>.json`; shots as `28-walls/jobs/shots_b2c3.sh` (edit the three bundle names).
- **Census behind this** (`LOG.md` "## X38 census"): floor 0 to 3 % of the owner's views; furniture and cabinets 45 to 47 % of A and C (no sheet reaches them: the larger open question, read `docs/research/OFFPATH_CAUSES.md` first).
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream, the rule's pick) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.

## Current state (2026-11-16 14:55 — X38 CENSUS DONE (`LOG.md` "## X38 census", 57d570c; lane `runs/investigate/30-sheet-census/`): of the flat surfaces left, only the WINDOW END WALL is both a sizeable part of the owner's views (16 % of A, 6 % of C and D) and seen only from afar; the floor is 0 to 3 % of those views; nearly half of A and C is furniture and cabinets, which no sheet reaches; nothing is running; NEXT = a design note (X39) for the window end wall's sheet BEFORE any build, unless the owner answers the two-colouring question or redirects first)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Wall 0's second build was sent at 14:42 in two colourings (grey `..._wall0_b2c3`, cream `..._wall0_b2`); no answer yet. Default bundle unchanged.
- **Camera distances** (`census.py`, all 1,200 cameras): floor nearest 1.66; ceiling nearest 0.89 (488 within 1.0); wall 0 nearest 1.22; wall 1 254 within 0.5. Window end wall (+x, the layer's back at x about 6.25 to 6.3 in X37's frame): 78 cameras within 0.5 but none of them looks at it; the 248 that look toward it are all beyond 2.0 (median 9.7). Kitchen end wall (-x, about -7.1): nearest 2.65, in none of the owner's four views. Bay back walls (X37 stretches 5, 6): nearest 1.1 and 1.0, under 3 % of any view.
- **What the views are made of** (`view_surfaces.py`, default -> ceiling + wall 0 sheets; "on no flat surface"): A 71 -> 45 %, B 37 -> 23, C 50 -> 47, D 56 -> 23. Pictures `30-sheet-census/views/all_b2c3_classes.jpg` (looked at): the remainder is couch, table, television corner, cabinets, fridge, island, the staircase.
- **X39, what the note must fix before a build:** the plane (the back of the wall-labelled depth layer, or a line fit to it; known answer on a planted end wall; say how wrong it may be: wall 0's television stretch works with the model's surface 0.17 in front); count the cameras that SEE the wall from under 1.0 (expect none); the rules of addendum 4 unchanged (windows, the door and the poster are not plain: hole cells; anything fronted or open leaves the footprint); base = the wall 0 arm the owner picks (same geometry in both; absent an answer the rule's candidate `28-walls/b2/models/w0/model`); stop line 1.0 dB against its base; predictions; no export before the look. Tools: `28-walls/scripts/` (`through.py`, `make_texture5.py`, `ceil_tune5.py`), jobs `28-walls/b2/jobs/`; the mask step needs the new plane in a planes file.
- **Not spent:** the held-out reading of wall 0's second build and a review (it cannot earn "better": it sits on the ceiling sheet, which failed the on-path line at -1.00 dB).
- **The larger question, not started:** the furniture and cabinets (45 to 47 % of A and C). Read `docs/research/OFFPATH_CAUSES.md` first (2DGS and PGSR are listed there as open and not tried; Difix was scored).
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream, the rule's pick) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.


<!-- archived 2026-11-16 20:51Z by card-trim.py -->

## Current state (2026-11-16 14:46 — X36 SECOND BUILD DONE, LOOKED AT, RECORDED (`LOG.md` "X36 record 3", 79c0d62): wall 0 is cleaner and cheaper and is EXPORTED IN TWO COLOURINGS beside the others, both sent to the owner as a pilot with their cost (not called better); wall 1 is STOPPED AGAIN (2.7 dB) and gets no third build in this form; nothing is running; NEXT = the fold reading of wall 0's second build on held-out photos (lines 0.3 / 0.5) and an independent review, unless the owner answers first)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Default bundle unchanged. The owner has not answered either wall pilot yet.
- **Wall 0, second build** (`28-walls/b2/`, base `all3_ceil4/model`, 60 training photos): sheet 15,183 cells (first build 19,068; cabinets, furniture and dark objects are left as the model has them). Static 1.067, C0 0.914, C1 0.801, C3 0.688 dB, none stopped (arm for arm 0.24 to 0.32 less than the first build). Wild cells 2.5 % before the repair, 0 after (first build 9.8 %). The violet tint at C is gone. My independent check passes (`28-walls/lead/open/check_composite.py`).
- **Two bundles, same geometry** (1,023,894 pieces): `owner_room4_all3_ceil4_wall0_b2` = C0, the rule's candidate (one colour per cell): 0.91 dB, 1.78 with the ceiling against the default; at A the wall is a pale cream with a green cast. `owner_room4_all3_ceil4_wall0_b2c3` = C3 (colour varies with direction), NOT the candidate: 0.69 dB, 1.56 with the ceiling; at A the wall is grey like the room, with a lighter patch near its top right. Written beside the candidate by `ceil_tune5.py write --lead-alternative RULING` (`28-walls/known/lead_ruling_b2_wall0_alt_C3.json`; job `b2/jobs/b2_write_alt.sh`). Browser sheets: `28-walls/sheets_all3_ceil4_wall0_b2c3/pair_A_C0_C3.jpg`, `sheet_A_C.jpg` (sent), `sheet_B_D.jpg`; `sheets_all3_ceil4_wall0_b2/` (default | first build | second build).
- **Look rule:** A better, C and D unchanged: NOT passed with one wall. Both are pilots.
- **Wall 1, second build:** static 3.193, C0 2.937, C1 2.863, C3 2.691, all stopped (first build 4.8 to 5.0). The bays are no longer closed (frame 681: 19.3 -> 3.0 dB) but the cost is broad (41 of 60 photos over 1 dB) and equal for C0 and C3 on the worst photos. The filmed path runs along this wall: its cameras stand a median of 1.01 from the plane (wall 0: 3.30, none under 1.23), 14 of 60 within 0.5, 3 behind it; cost 3.3 to 3.6 dB within 1.0 against 1.6 beyond 2.0. Not measured: which part (sheet, backing, hole rule) draws the dark column at 441 to 481 and the white slab over the door at 741 (`b2/look/w1/worst/stack5.jpg`).
- **If a wall is tried again:** count the cameras' distances to its plane first (the command is in record 3's wall 1 item: cameras from a bundle's `scene.json`, plane from `28-walls/planes.json`); an ablation of the static composite on wall 1 (no hole rule; no backing over hole cells; sheet only) would say which rule costs what, and needs a small script on `ceil_tune5.py`'s `compose4`.
- **Fold reading, how:** as X34 record 3 did for the ceiling (the fold's ceiling composite as base, the wall route on the fold's training photos only, then the frozen scoring route); not set up for walls yet.
- **Open:** the plane on the television stretch (the model's surface stands 0.17 in front of it there); end walls and the bays' own walls (no plane source: X37 parked); stock walls on the owner's word; the exporter's "up" rule; the hourly loop `ded50f42`.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream wall, the rule's pick) · `...=owner_room4_all3_ceil4_wall0` (first build) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.


<!-- archived 2026-11-16 20:39Z by card-trim.py -->

## Current state (2026-11-16 14:08 — X36 FIRST BUILD DONE AND LOOKED AT: wall 0 has a candidate (C3, 0.93 dB against its base, 1.80 dB with the ceiling; flat right wall at view A; a violet tint at C; 9.8 % wild cells) and is EXPORTED as a pilot (`owner_room4_all3_ceil4_wall0`, sent to the owner with cost and flaws, not called better); wall 1 is STOPPED (4.8 dB: its sheet and backing closed the stairwell and the desk nook); SECOND BUILD of both walls under `LOG.md` "X36 addendum 4" is RUNNING (workflow task `w3w4b8clm`, run `wf_588e45d0-e72`, stages Rules then Build2, tree `28-walls/b2/`); NEXT = when it returns: check its known answers, LOOK at `b2/look/w0`, `w1`, `final` (A first; frame 681's row for wall 1), run my own check that no sheet or backing piece lies over an open or fronted cell, then export `owner_room4_all3_ceil4_walls2`, browser shots, the offer with its cost, the fold reading (0.3 / 0.5), a review)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Default bundle unchanged.
- **First build** (`LOG.md` "X36 record 1", "record 2"; commits 14cae91, 82d60fb). Wall 0: static 1.102, C0 1.234, C1 1.085 stopped; C3 0.928 the candidate; wall region 35.15 -> 29.06 dB; worst photo 5.6 dB (frame 1461). Looks: A the smeared right wall becomes flat and plain; C a violet tint under the kitchen cabinets; B, D unchanged; on the filmed path the wall is mottled and the clock's numerals thinner (`look/w0/worst/stack6.jpg`). Browser sheets `28-walls/sheets_all3_ceil4_wall0/sheet_A_C.jpg`, `sheet_B_D.jpg` agree with the previews.
- **Why wall 1 failed** (`28-walls/lead/open/through.py`, `map_w1.png`): 23 % of its footprint (7,803 cells) is OPEN: over half the rays crossing the plane there end more than 0.15 behind it (the stairwell above the banister, the desk nook: the floor plan's two bays). The sheet, the backing and the hole rule (17,332 pieces) closed them: frame 681 lost 19 dB. Wall 0 has no open cell, but 13.4 % of its sheet cells are FRONTED (over half the rays end more than 0.30 in front: cabinets, furniture) and 1,587 are DARK things that passed as plain wall (74 % of its wild cells).
- **Addendum 4, the second build's rules:** open (grown two cells), fronted and unknown cells leave the footprint (no sheet, no backing, no removal); dark cells (texture luminance under 0.25) become hole cells; wild trained cells are repaired after training (both readings in the table); everything else as before. Lines sit in measured valleys. Predictions are in the addendum.
- **Correction:** wall 0's sparse points lie on the KITCHEN stretch (clock, rack, blind: x -7 to -1), not the television stretch as the 13:40 block said; the bare television stretch is where the plane is an extrapolation. The room's walls are white; the grey and cream in the textures are exposure.
- **If the session died:** `gpuq.py status`; `28-walls/HANDBACK_rules.md`, `HANDBACK_build2.md`, `b2/known/*.json` (each has "pass"); resume the workflow with its script path and run id (earlier copies of the script: `.before_addendum1` to `4`; finished stages replay). Export: `bash 28-walls/jobs/export_walls.sh <model dir> <name>` through the queue, after writing `28-walls/known/lead_looked_<name>.json`; shots: `jobs/shots_walls.sh <name>`.
- **Open:** the plane on the television stretch (extrapolated); end walls and the bays' own walls (no plane source: X37 parked, `docs/research/X37_NOTE.md`); stock walls on the owner's word; the exporter's "up" rule; the hourly loop `ded50f42`.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0` (pilot, first wall) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.


<!-- archived 2026-11-16 19:55Z by card-trim.py -->

## Current state (2026-11-16 13:40 — X36 TWO-WALL PILOT RESUMED: the builder had STOPPED at 22:54 on 15 Nov at a tripwire on wall 0 and nothing ran until 13:33 on 16 Nov; looked at, ruled to continue (`LOG.md` "X36 addendum 3", 06aba85); wall 0's sheet training is RUNNING (queue job `x36_w0_tune`) and the builder is resumed as workflow task `wsiqx86ha` (same run `wf_588e45d0-e72`); X37 (wall stretches from rendered depth) is PARKED after two failed runs (record 1, e58c5eb); NEXT = when the builder returns, LOOK per wall before any export: face-on panels (first the "distance in front of the plane" panel), previews at the four views (A first), wild cells, islands; above all whether flat things ON a wall (the kitchen clock, the canvases, the world map) survive the hole rule)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Default bundle unchanged. Nothing new to walk yet.
- **Where the build stands** (`28-walls/HANDBACK_walls.md`): the wall route is built and every known answer passes (the ceiling sent through it reproduces X34's textures array for array, 62,326 sheet cells, 40,889 trained). Wall 0: 34,869 footprint cells, 19,068 sheet cells (55 %), 12,693 trained, 15,801 hole cells, 18,496 pieces removed (share rule 5,662, behind-the-plane rule 13,191, hole rule 3,929). Wall 1: texture only (15,254 sheet cells of 34,280).
- **The tripwire and the ruling** (`28-walls/lead/far_removed.py`): 120 of the share rule's 5,662 removals on wall 0 (2.12 %, line 1 % by count) lie more than 0.5 behind the plane. They are the wall's own large deep pieces: 107 stand 0.5 to 1.0 behind, together 0.63 % of the share rule's removed weight and 0.04 % of the model's; nothing was filmed behind wall 0. Ruling file `known/lead_ruling_addendum1_wall0.json` (the gate json stays false); `jobs/wall_tune.sh` accepts it; wall 1's tripwire is by WEIGHT (2 %), fixed before its number (`jobs/wall_prep.sh`; both originals kept as `*.before_addendum3`).
- **Textures looked at** (`wall0/texture2/texture.png`, `wall0/texture4/mask.png`, `wall1/texture2/texture.png`): wall 0 is two stretches with a gap: the television half (grey) and the kitchen half (cream; the clock's dots and hands are sharp; two windows); the wire rack and the plant in front of the wall come out smeared and are hole cells, as are the clock's dots and the window frames. The two halves differ in colour (seen, not explained). Wall 1: a wide plain stretch with a door and an opening; the staircase side is speckled (few votes), dark streaks at the other end.
- **Along the wall** (`28-walls/lead/along_wall.py`, `along_wall.json`): wall 0's sparse points lie almost all on the television half (216 to 561 per unit of length at x -7 to -1; 3 to 29 on the kitchen half), so the plane on the kitchen half is an extrapolation: wall pieces there sit 0.04 to 0.11 behind it, the rendered depth 0.04 to 0.19 in front. The sharp clock says the plane is within about 0.05 there. THE RISK TO LOOK FOR: over hole cells the hole rule removes pieces more than 0.10 behind the plane (more than 0.03 if large); things flat on the wall could go with them and leave a plain backing.
- **X37 parked** (`docs/research/X37_NOTE.md` record 1): both runs stopped at their known answers. What holds: rendered depth at wall pixels draws every wall of the room; a line finder returns the long walls; sequential RANSAC with a removal band is the wrong tool for short walls; NO source places a wall to 0.03 units (0.05 at best). A new plane source needs a new note.
- **Prepared, not run:** `28-walls/jobs/export_walls.sh MODEL_DIR NAME` (refuses without `known/lead_looked_<NAME>.json`, which I write only after the look; output `runs/make/owner_room4/<NAME>`, link `viewer/public/owner_room4_<NAME>`), `jobs/shots_walls.sh NAME` (default | `_ceil4` | the wall bundle at the four views). Then: the offer with its cost, the fold reading (lines 0.3 and 0.5), a review.
- **If the session died:** `gpuq.py status`; `28-walls/HANDBACK_walls.md`; `wall0/tune/`, `wall0/tables/onpath.json`, `models/w<k>/model`, `look/w<k>/`; resume the workflow with its script path and run id (the wall stage's brief carries item 9 = addendum 3; earlier copies `.before_addendum1`, `2`, `3`; finished stages replay).
- **Owner's links:** unchanged (`http://localhost:5391/?bundle=owner_room4_all3_ceil4`, `..._stock_ceil4`).


<!-- archived 2026-11-16 19:48Z by card-trim.py -->

## Current state (2026-11-15 22:42 — X36 TWO-WALL PILOT IS BUILDING (workflow task `w1xwlc50l`, run `wf_588e45d0-e72`, the walls stage: route known answers, then wall 0 and wall 1 on `all3_ceil4/model`, stage 1, NO export); masks and their review are read and LOOKED AT; addendum 2 (2e5af09, applied ee81503) moved wall 1's plane 0.04 back and bounded rule A2; X37 (every wall stretch from the model's rendered depth, note `docs/research/X37_NOTE.md`) failed two known answers on its first run and is in its SECOND run under its addendum 1 (1c0f3e2; background agent, CPU only); NEXT = when the walls stage returns: per wall the face-on panels (new panel: how far in front of the plane the replaced matter stood), the wild cells, the previews at the four views A first, the count of share-rule removals more than 0.5 behind, wall 1's cost on frames 401 to 461; only then an export)
- **Asked** (owner, 21:52, unchanged): walls like the ceiling; continue. Default bundle unchanged. Nothing new to walk yet.
- **Which walls** (`28-walls/masks/look/spread16.jpg`, looked at): wall 0 = the long wall behind the television running on into the kitchen (cabinets, a window, the clock): the smeared right wall at the owner's view A (0.197 of that picture); wall 1 = the wall with the two dark canvases, the world map, a door and the staircase: the left wall at D (0.114). The two hold about half of the wall weight at A and four tenths at D (`order.json`). The masks sit on painted wall; labels keep furniture out. 54.8 % of wall-labelled pixels go to the two walls; 44 % belong to walls not found yet.
- **Review 1** (`28-walls/review1/REVIEW1.md`): planes, groups, masks all reproduced by the reviewer's own code; NOT OK on rule A2 only (its geometric test puts frames 401 to 470 on the far side of wall 1's face, inside the plane's thickness). Ruling (addendum 2): accepted as written; wall 1's masks carry no pixel on frames 401 to 470 (set by me, `masks/w1/index.json` key `lead_addendum2`); the builder asserts it and prints wall 1's cost on frames 401, 421, 441, 461 apart (over 1.0 dB: wall 1 has no candidate). Wall 1's D 1.5034 -> 1.5434 on three readings (`planes.json`; earlier files `planes_addendum1.json`, `planes_raw.json`; first masks `masks_d1503/`). The reviewer's absolute 0.10 depth limit was not taken (reason in the addendum).
- **The floor plan** (`28-walls/lead/topdown/topdown_wall_depth.png`): the model's rendered depth at wall pixels draws the whole room: 13.3 long, 4.3 to 5.4 wide, both end walls, two bays, a box on wall 0. Sparse points only find what hangs on a wall. Rendered depth gives LINES and ends but not offsets (a surface renders as a layer 0.05 to 0.07 thick, 0.01 to 0.06 in front of the truth: X37's K3); offsets come from the wall-class pieces.
- **X37** (`runs/investigate/29-wall-segments/`; first run's picture `28-walls/lead/topdown/x37_first_run_stretches.png`): real walls all found, plus haze lines in front of walls, run-on ends and a doubled end wall. Second run: ends from occupied cells, removal 0.50 in front / 0.15 behind, wall-and-layer rule, offsets from wall pieces, a second planted room that must pass first time, the floor as the offset's blind check. Checkpoint `HANDBACK_segments.md`, result `RESULT.md`. No sheet is built on a stretch before the pilot has been looked at.
- **If the session died:** `gpuq.py status`; `28-walls/HANDBACK_walls.md` (the builder's checkpoint), `28-walls/look/w0/`, `look/w1/`, `models/w<k>/model`; resume the workflow with its script path and run id (finished stages replay). X37: read its `RESULT.md`; the executor can be re-briefed from the note and its addendum.
- **After stage 1 (mine):** as in the block below (export script, browser shots default | `_ceil4` | `_ceil4_walls`, the offer with its cost, fold reading, review).
- **Owner's links:** unchanged (`...?bundle=owner_room4_all3_ceil4`, `..._stock_ceil4`).


<!-- archived 2026-11-16 19:07Z by card-trim.py -->

## Current state (2026-11-15 22:17 — X36 WALL SHEETS: the finder returned six planes that are THREE walls (the two long walls and a partition; no end wall); addendum 1 (ada22bd) merges them (wall 0 = slabs 0, 3, 5; wall 1 = slabs 1, 2; wall 4 not buildable), changes the camera-side test (behind = more than 0.15 units) and rules on the depth step's planted check; the workflow was STOPPED by me before any mask and RELAUNCHED on the merged planes (task `wz0u1i1zd`, same run id `wf_588e45d0-e72`): depth -> masks -> review -> the two pilot walls, stage 1, NO export; X34 is CLOSED (record 4, bb3cb7b); NEXT = when the workflow returns, LOOK at `28-walls/masks/look/` (which real walls are 0 and 1), `review1/REVIEW1.md`, then per wall the face-on panels and the four views (A first) before any export)
- **Asked** (owner, 21:52, unchanged): "the ceiling looks great now, can you do the same to the walls? continue what you were doing". The default bundle is unchanged.
- **X34 closed** (`LOG.md` "X34 record 4", bb3cb7b): seed check: C1 three-seed means 1.027 dB (default) and 1.054 dB (stock) against the 1.0 line: C1 stays stopped, no `_c1` bundle; C3 stays the candidate (0.722 mean on default). The "constructed, not a filmed surface: ..." line is SEEN in the browser on `_ceil4` and `_stock_ceil4`, absent on the default (`26-ceiling-pixels/sheets5_label/`). The exporter's `constructed_labels` reads `config['constructed']` (a list) as well as `config['ceil']['label']` (tests pass): ready for the wall export.
- **X36 addendum 1** (`LOG.md` after the X36 note, ada22bd; `28-walls/lead/`: `diag_planes.txt`, `merge_planes.py`, `merge_planes.txt`, `k1_size.py`, `planes_under300.json`): `planes_raw.json` = the finder's output; `planes.json` = merged (keys `same_wall_as`, `camera_side_share_margin`, `buildable`; `addendum1.buildable_ids` = [0, 1]). Wall 0: 666 inliers, the back of a layer of wall-labelled points up to 0.45 deep in front of it. Wall 1: 613 inliers, one noisy sheet (5 to 95 %: -0.17 to +0.13), the staircase runs along it; its 70 "behind" cameras are frames 401 to 470 standing in the plane 3.3 units beyond its end. No end wall: the next candidates (keep line 100, points away from the kept planes) all run the long way. The depth step's planted check read 0.99 % near because its planted pieces were big (scale 0.15): rendered depth blends piece CENTRES; it now plants scale 0.02.
- **Running:** workflow task `wz0u1i1zd` (run `wf_588e45d0-e72`; script `~/.claude/projects/-home-star-Projects-Afterframe/b48ccdfb-2ceb-4793-9871-f68def444acb/workflows/scripts/x36-wall-sheets-stage1-wf_588e45d0-e72.js`, the pre-addendum copy beside it as `.before_addendum1`; planes and audit are cached, depth restarted at 22:15). It stops early and returns when depth, masks or the review fail. Agents die with the session; checkpoints `28-walls/HANDBACK_<task>.md`; resume with the script path and the run id.
- **After stage 1 (mine):** the looks; an export script for `owner_room4_all3_ceil4_walls` (model folder `28-walls/models/w<k>/model` -> `afterframe.export.bundle --rebuild-splats --frame-max-side 1914 --frame-quality 92`, link in `viewer/public/`, as `26-ceiling-pixels/jobs5/export.sh` does); browser shots default | `_ceil4` | `_ceil4_walls` at the four views (`jobs5/shots.sh` form); the offer with its cost; the fold reading (lines 0.3 and 0.5); a review. The share rule's removals more than 0.5 behind a wall are counted by the builder: look at that count before any export.
- **Open:** the end walls (a different point source is needed: a note first); the label-masked colour rule for the bright patch at the ceiling's edge (note first; decide after the walls' wild-cell counts); stock walls on the owner's word; the exporter's "up" rule.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4` (judged "great" by the owner; shown with their cost); the others unchanged. Branches not merged and the Kervyxa worker: unchanged.


<!-- archived 2026-11-16 03:42Z by card-trim.py -->

## Current state (2026-11-15 21:57 — the OWNER walked the X34 bundles and wrote "the ceiling looks great now, can you do the same to the walls? continue what you were doing" (21:52); X34's fold reading and review are IN and RECORDED (023f282): on the path -1.00 dB (default) and -1.71 dB (stock) on held-out photos, off the path nothing measurable, review OK with four corrections: NOT better by the rules, shown with its cost; X36 = WALL SHEETS, note written (0861776), RUNNING as workflow `wf_588e45d0-e72` (planes, code audit, depth scale -> masks -> review -> the first two walls, stage 1, NO export); also in the queue: X34's seed check of the arms at the stop line (`tables5/onpath_<model>_seeds.json`) and the browser check of the new on-screen "constructed" label (`sheets5_label/`); NEXT = read the workflow's result, LOOK at `runs/investigate/28-walls/` pictures (planes top-down, mask overlays, then per wall face-on panels and the four views, A first) before any export)
- **Asked** (owner, 21:52): walls like the ceiling, and continue. The default bundle is unchanged (the owner did not ask for a change and did not say which bundle they walked). Sent 21:37: `sheets5/owner_pair_default.jpg`, `owner_pair_stock.jpg`, `owner_known_flaw.jpg` and both links.
- **X34 closed** (`LOG.md` "X34 record 3", 023f282): fold `fold5/RESULT.md`: `ceil5` off the path -0.088 dB [-0.172, -0.022], on the path -1.001 [-1.447, -0.626] (the 0.5 line FAILS); `stock_ceil5` -0.008 and -1.707 [-2.298, -1.151]; LPIPS flat. Review `review5/REVIEW5.md`: everything reproduces; corrections accepted (0.171 dB not 0.21 for the candidate; one-seed differences not established; K8's first run passed on alpha; the label was only in `config.json`). What it means: a cleaner-looking completion on an assumed plane, not a more faithful reconstruction.
- **On-screen label** (0861776): the exporter writes `constructed` (a list of labels) into `scene.json` (`afterframe/export/bundle.py` `constructed_labels`, test `tests/test_export_constructed.py`, 5 tests pass with the frames tests; tsc clean); the viewer prints "constructed, not a filmed surface: ..." under the range line (`viewer/src/main.ts`); the three sheet bundles (`all3_ceil`, `all3_ceil4`, `all3_stock_ceil4`) got the key added in place (backups `scene.json.before_constructed`). NOT yet verified in the browser: job `x34_shots_label` -> `26-ceiling-pixels/sheets5_label/shots.json` (the status text per bundle) and a look at one shot. The tool's `write` puts the label under `config['ceil']['label']`; X36's builder writes `config['constructed']` (a list): `constructed_labels` must learn to read that list before the wall export.
- **X34 addendum 2, seed check** (declared in 023f282; `jobs5/seeds.sh`, exit codes in `jobs5/seeds_<model>.rc`): C1 with seeds 1 and 2 on both models, C3 on default; an arm within 0.05 dB of the 1.0 line is read on the three-seed mean; mean not over 1.0 -> C1 becomes that model's candidate (more even at B: C3 has a yellowish cast there), exported as `owner_room4_all3_ceil4_c1` beside the C3 bundle and shown with its cost; over -> stays stopped, the owner is told.
- **X36** (`LOG.md` "## X36", 0861776; lane `runs/investigate/28-walls/`): a wall = a ceiling turned on its side; new: planes by RANSAC on wall-labelled sparse points (known answer: the finder recovers the ceiling plane), pixel-to-wall assignment by the model's rendered depth (scale measured on ceiling pixels first), walls one after another on `all3_ceil4/model`; one bound added (no piece more than 0.5 units behind a wall is removed by the plane rules); route known answer: the ceiling through the wall route reproduces 62,326 sheet cells and 40,889 trained; stop per wall 1.0 dB against its own base; export name `owner_room4_all3_ceil4_walls`; look rule: better at two or more of A, C, D, not worse at B, no new holes. Predictions recorded.
- **Running:** workflow task `wxm6e9zdq` (run `wf_588e45d0-e72`; script `~/.claude/projects/-home-star-Projects-Afterframe/b48ccdfb-2ceb-4793-9871-f68def444acb/workflows/scripts/x36-wall-sheets-stage1-wf_588e45d0-e72.js`; six Sonnet agents; it stops early and returns when planes, depth, masks or the review fail); a background waiter for the seed and label jobs. Agents die with the session; their checkpoints are `28-walls/HANDBACK_<task>.md`.
- **If the session died:** `gpuq.py status`; read `28-walls/HANDBACK_*.md`, `28-walls/review1/REVIEW1.md`; the workflow can be resumed with its script path and run id (finished agents are cached). After stage 1: my looks, then `constructed_labels` reads `config['constructed']`, export, browser shots (default | `_ceil4` | `_ceil4_walls`), the offer with the cost, the fold reading, a review.
- **Open:** the label-masked colour rule for the bright patch at the ceiling's edge (note first); stock walls on the owner's word; the exporter's "up" rule.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4` (shown with their cost; judged "great" by the owner); the others unchanged (the blocks below). Branches not merged and the Kervyxa worker: unchanged.


<!-- archived 2026-11-16 03:25Z by card-trim.py -->

## Current state (2026-11-15 21:37 — X34's candidates (`owner_room4_all3_ceil4`, `owner_room4_all3_stock_ceil4`) PASS the look rule in the browser at the owner's four views (clean plane, no black halos) and were SHOWN to the owner with their cost (0.74 / 0.88 dB on training photos) and one known flaw (a bright streaked patch at the ceiling's edge above the door by the world map), NOT as better; RUNNING: the fold reading of both candidates (`26-ceiling-pixels/fold5/`) and an independent review (`review5/REVIEW5.md`); NEXT = read the review, then the fold (LOOK at `fold5/look/` BEFORE opening `fold5/RESULT.md`), write X34's closing record with the word the rules allow, then the on-screen label and the label-masked colour rule for the wild patch (a note first))
- **Asked** (owner): unchanged (a ceiling "cleaner and not smeared"; "the smeared streaks and the thin needle spikes and the holes"; loop ticks "see progress and continue it"). Sent 21:37: `sheets5/owner_pair_default.jpg`, `owner_pair_stock.jpg`, `owner_known_flaw.jpg` and both links, captioned "I am not calling it better yet". No answer yet; nothing waits on one. The default is unchanged; my earlier recommendation of stock is withdrawn to "walk both `_ceil4` bundles and choose" (X35 and the browser look: stock is crisper near the path and carries needle streaks the current recipe does not).
- **X34 records** (`LOG.md`): record 2 part 1 (ea9a8ed: G2 tables, known answers, previews), part 2 (8f7e24d: exports, browser shots, the look rule passes for both; default against stock), part 3 (this commit: the wild cells seen from the room; cause not established; shown to the owner).
- **The wild patch:** default 48 trained cells in the wing (n15 40, texture spread 0.004), stock 390; the unmodified models hold almost no pieces near the plane there. My reading: the colour loss runs over the whole picture, so the sheet is trained toward wall and door-frame content where the wall's pieces do not cover it. To test (note first): a sheet cell's colour takes its gradient only from ceiling-labelled pixels.
- **Running** (background agents die with the session; checkpoints survive): (1) the fold reader: `fold5/HANDBACK_FOLD.md` (no scores there; steps 1 to 3 done at 21:34), scores only in `fold5/RESULT.md`, root `runs/rvv/ceil5`, candidates `ceil5` and `stock_ceil5`, look pictures by changed-pixel share; (2) the reviewer: `review5/REVIEW5.md` (nine checks: exported composites against the design, removal rules and trained set recomputed, the on-path table re-rendered, K8's validity, wild cells, bundles and the missing on-screen label, the records' wording).
- **If the session died:** `gpuq.py status`; read `review5/REVIEW5.md` and `fold5/HANDBACK_FOLD.md`. Fold lines (X33's route): 0.3 dB off the path, 0.5 dB on it; "better" needs the look rule AND both lines; a candidate that fails a line stays shown with its cost. Fold reader's brief = X33's eight steps (`fold3/HANDBACK_FOLD.md`) with `scripts/ceil_tune5.py`, geometry G2, n15 minimum 6.
- **Open after X34:** the on-screen label (the viewer shows nothing that says the ceiling is constructed; the label is only in `model/config.json`); the label-masked colour rule; a wall design (needs its own measured scale: X35 record); the exporter's "up" rule.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4` (shown, not called better); the others unchanged (the blocks below). Branches not merged and the Kervyxa worker: unchanged.


<!-- archived 2026-11-16 02:57Z by card-trim.py -->

## Current state (2026-11-15 21:29 — X34 geometry G2 BUILT, previews LOOKED AT and RECORDED (ea9a8ed): the full backing closes the black slits; candidate C3 on BOTH models (on-path cost 0.736 dB default, 0.881 dB stock); both EXPORTED beside the others (`owner_room4_all3_ceil4`, `owner_room4_all3_stock_ceil4`; exit 0, 1,000,309 and 988,072 pieces, full-size frames); RUNNING: browser shots of the owner's four views (`26-ceiling-pixels/sheets5/`), renders that look at the wild-cell clusters (`look5/wild_views/`), the fold reading of both candidates (`fold5/`); X35 census DONE and recorded (ea9208e); NEXT = LOOK at `sheets5/` (D's lamp mounts first: does the browser draw the backing?), apply the look rule, look at the wild views, THEN show the owner the pictures and links with the cost stated (never "better" before the look rule AND both fold lines hold), then read `fold5/RESULT.md` (pictures first), then a review)
- **Asked** (owner): unchanged (a ceiling "cleaner and not smeared"; "the smeared streaks and the thin needle spikes and the holes"; loop ticks "see progress and continue it"). Sent 21:01: the G1 preview sheet with the halos named as my error. The default decision is stated, not answered; nothing waits on it.
- **X34 record 2 part 1** (`LOG.md`, ea9a8ed): K8 (a planted hole seen from 10 to 90 degrees) passes with the full backing (alpha 0.98 or more) and fails with G1's (0.00 to 0.13 at 10 to 30 degrees); costs default S0 1.137, C0 1.501, C1 1.007 (stopped by 0.007), C3 0.736; stock C3 0.881 (the only stock arm under the line); backing only (G2a-C3) 0.692; wild cells 106 of 40,889 trained (0.26 %) on default, 467 (1.14 %) on stock, clustered in one small WING at the sheet's left edge (white, orange, yellow flecks in the top-down picture; not in any of the four saved views); islands A 26.3 / B 17.2 / C 4.3 / D 7.0 % of the zone; alpha under one half 0 / 0.23 / 0 / 0 %. Previews: halos at D gone, clean plane at all four views on both models.
- **X35 record** (`LOG.md`, ea9208e; lane `runs/investigate/27-surface-census/`, per-piece classes `class_default.npz`, `class_stock.npz`): on the default model the oversized pieces (64 px and more) WERE the ceiling (5.6 / 16.4 / 26.9 / 46.8 % of the picture at A / B / C / D, under 3.2 % with the sheet); the stock model keeps big wall pieces (17.6 / 9.3 / 7.4 / 9.6 % left with the sheet). Reading by the fixed rule "mixed"; my predictions were wrong. The smear left on the walls at A and D is wall-class pieces of 8 to 64 px: the 64 px line does not describe it. For the default decision: stock is 0.7 to 0.9 dB truer on the path, the current recipe draws far fewer oversized pieces at A and B: both go to the owner.
- **Running** (background agents die with the session; checkpoints survive): (1) queue job `x34_shots5` -> `sheets5/` (exit code in `jobs5/shots.rc`; bundles today's default, `_ceil`, `_ceil4`, stock, `_stock_ceil4`); (2) the builder, resumed: `look5/wild_views/` (straight-up and walking views of each wild cluster, unmodified | G1 | G2); (3) the fold reader: `fold5/HANDBACK_FOLD.md` (no scores there), scores only in `fold5/RESULT.md`, scoring root `runs/rvv/ceil5`, candidates `ceil5` (on the current-recipe fold model) and `stock_ceil5` (on the stock fold model), look pictures chosen by changed-pixel share.
- **If the session died:** `gpuq.py status`; if `sheets5/` is missing: `bash runs/investigate/26-ceiling-pixels/jobs5/shots.sh` through the queue (it refuses when `sheets5/` exists). Look rule (X30's): better at two or more of B, C, D, not worse at A, no new holes. The offer rule (X34 note): a candidate that passes the look rule and fails a fold line is shown with its cost, never as better; the default changes only on the owner's word. Fold reader's brief = X33's eight steps (`fold3/HANDBACK_FOLD.md`) with `scripts/ceil_tune5.py`, geometry G2, n15 minimum 6, two candidates. After the fold: an independent review of X34 (tool, tables, exports), then the session card and the wiki.
- **Open after X34:** a wall design needs its own measured scale first (what makes a wall-class region smeared when its pieces are 8 to 64 px); the wild wing (is the plane wrong there, or the label?); the exporter's "up" rule.
- **Owner's links:** new, NOT yet offered: `http://localhost:5391/?bundle=owner_room4_all3_ceil4` and `...=owner_room4_all3_stock_ceil4`; the others unchanged (the blocks below). Branches not merged and the Kervyxa worker: unchanged.

## Current state (2026-11-15 21:01 — X34 stage 1 (geometry G1) READ, LOOKED AT and RECORDED (1feb77f): the support rule works, the islands shrink, but the hole-only backing leaves BLACK SLITS round the lamp mounts at shallow views (D): nothing exported; the corrected geometry G2 (addendum 1: a FULL backing layer + an untrained two-cell margin) is BUILDING (resumed builder, stage 1b, NO export); the snap photo's frames were upgraded to full size in 14 existing bundles (7216ccc); NEXT = read the builder's hand-back (`runs/investigate/26-ceiling-pixels/HANDBACK5.md`), LOOK at `look5/` (top-down first, then all four views, A first, and the lamp mounts at D), then export the candidate, shoot it in the browser, then fold reading and review)
- **Asked** (owner): unchanged (a ceiling "cleaner and not smeared"; "the smeared streaks and the thin needle spikes and the holes"; loop ticks "see progress and continue it"). Sent 21:01: `26-ceiling-pixels/look4/default/lead_BCD_unmod_x33_g1c3.jpg` (previews B, C, D: today | X33 | G1), captioned as previews with the halos at D named as my error. The default decision (stock recommended) is stated, not answered; nothing waits on it.
- **X34 record 1** (`LOG.md`, 1feb77f): known answers pass; sheet 62,326 cells, trained 45,402; on-path cost default C3 0.907 dB (the only arm under the 1.0 line; C0 1.608, C1 1.151), stock every arm stopped (C3 1.050); X33's geometry with the support rule only 0.728 (the rule is free on the path); wild cells 0.08 % on X33's cells, 0.80 % on G1's trained cells (rim cells the margin used to exclude); islands A 27.0 / B 17.3 / C 8.3 / D 8.1 % of the zone (X33 36.0 / 26.5 / 18.4 / 24.3); zone pixels with alpha under one half 0.19 / 0.50 / 0.34 / 0.91 %. Look: A's black band gone; B and C cleaner; **D: black ragged halos round two lamp mounts** (a ray rising through a hole reaches the backing's height 0.10 / tan(e) further along: 19 cells at 10 degrees).
- **X34 addendum 1 = G2** (same commit, declared before any G2 number): backing on EVERY footprint cell; cells within two cells of a non-sheet cell are not trained (extended); arms G2 x C0, C1, C3 on both models, G2a-C3 (backing only) for information; new known answers K8 (a planted hole seen at 10 to 90 degrees; G1's backing must FAIL it at 10 and 20), K9 (trained set = erosion and n15), K10 (G1 reproduced bit for bit); predictions recorded (alpha under one half below 0.2 % at each view; wild under 0.2 %; default C3 0.75 to 0.90; stock C3 0.90 to 1.05).
- **Running:** the X34 builder, resumed (background agent, dies with the session; checkpoint `26-ceiling-pixels/HANDBACK5.md`; new folders `tune5/`, `tables5/`, `look5/`, `known5/`, `islands5/`, `jobs5/`; the tool is `scripts/ceil_tune4.py` extended, or a copy `ceil_tune5.py`; G1's copy `ceil_tune4.py.g1`).
- **If the session died:** `gpuq.py status`; read `HANDBACK5.md`; the brief = addendum 1 plus the outputs of stage 1 in the `*5/` folders. After the look: export `owner_room4_all3_ceil4` (and `..._stock_ceil4` if the stock model has a candidate) beside the others with the note's label, browser shots after `26-ceiling-pixels/jobs3/shots.sh` (today's default, `_ceil`, the candidate), the look rule (better at two or more of B, C, D, not worse at A, no new holes), the fold reading by X33's route (`fold3/HANDBACK_FOLD.md`), a review. A candidate that passes the look rule and fails a fold line is shown with its cost, never as better.
- **Snap photos** (`LOG.md` "X23 follow-up", 7216ccc): 14 bundles now serve frames of up to 1,914 px at quality 92 (old sets kept as `frames.q85_1297`, undo in `runs/make/owner_room4/FRAMES_UPGRADE.md`); in the browser 40 dB before, 49 dB after.
- **Owner's links, branches not merged, the Kervyxa worker:** unchanged (the blocks below).


<!-- archived 2026-11-16 02:37Z by card-trim.py -->

## Current state (2026-11-15 20:30 — X19b CLOSED: STOCK CONFIRMED at full size (both readings); X33 CLOSED (worse at A, its on-path fold line fails at -0.79 dB) and its two flaws measured by a census; X34 note written (f7bdf36), its builder is RUNNING (stage 1: tool, arms, tables, previews, census; NO export); NEXT = read the builder's hand-back (`runs/investigate/26-ceiling-pixels/HANDBACK4.md`), LOOK at the top-down pictures and the previews at all four views (A first), then export the candidate, shoot it in the browser, then fold reading and review)
- **Asked** (owner): unchanged. Said to the owner 20:13: stock confirmed, with the recommendation to make `owner_room4_all3_stock` the default "if you agree"; no answer yet, the default is unchanged, nothing waits on it.
- **X19b record** (`LOG.md`, c3457e7): on the path the current recipe is 0.726 / 0.804 / 0.876 dB below stock on the three folds (upper ends of the intervals below -0.45; at full resolution 0.685 / 0.762 / 0.824); off the path +0.580 [+0.225, +1.021] on leave4, -0.328 and +0.325 (through 0) on the other two. Reading: "Stock confirmed at full size". `OFFPATH_CAUSES.md` item 4 and `PROGRAM.md` item 4 updated. Packet `14-recipe-fullsize-b/close/`.
- **X33 record 2 part 2** (2162117): fold, off the path -0.055 dB [-0.109, -0.013], on the path -0.787 [-1.419, -0.347] (the 0.5 line fails). Census (`26-ceiling-pixels/islands/part1.json`, `part2.json`, `angles.json`, `cell_angles.npz`): islands are 18 to 36 % of the ceiling zone at the owner's views, 81 to 86 % of their weight in pieces over 0.10 units, at C and D three quarters of it more than 0.03 above the plane in the holes; wild cells are cells never seen at 15 degrees or more (n15 = 0: 18.5 % wild; n15 >= 20: 0.09 %). No photo sees any ceiling cell above 30 degrees.
- **X34** (`LOG.md` "## X34", f7bdf36): no margin; colours trained only on cells with n15 >= photos / 60, the rest by smooth extension; a plain backing 0.10 above the plane in the holes; in the holes, pieces more than 0.10 above the plane, or more than 0.03 above and larger than 0.10, are removed; arms G1 x C0, C1, C3 on the default AND the stock model (G0-C3 for information); stop line 1.0 dB; candidate = least view dependence under the line; the offer rule is CHANGED (a candidate that passes the look rule but fails a fold line is shown with its cost, never as better; the owner may overturn).
- **Running:** the X34 builder (background agent, dies with the session; checkpoint `26-ceiling-pixels/HANDBACK4.md`; new files only: `scripts/ceil_tune4.py`, `texture4/`, `share4/`, `tune4/`, `tables4/`, `look4/`, `known4/`, `jobs4/`, `islands4/`). Stage 1 ends without export.
- **If the session died:** `gpuq.py status`; read `HANDBACK4.md`. The brief = the X34 note plus known answers K1 to K7 (n15 equals `cell_angles.npz`; a planted ratio is extended; the backing alone gives alpha of 0.97 or more; planted pieces of each hole class; untrained cells do not move; X33's C3 reproduced; `write` refuses a stopped arm). After the look: export `owner_room4_all3_ceil4` and `owner_room4_all3_stock_ceil4` beside the others (label in the note), browser shots after the pattern of `26-ceiling-pixels/jobs3/shots.sh` (today's default, `_ceil`, the candidate), the fold reading by X33's route (`fold3/HANDBACK_FOLD.md` is the recipe), a review.
- **Owner's links, branches not merged, the Kervyxa worker:** unchanged (the blocks below).


<!-- archived 2026-11-16 02:29Z by card-trim.py -->

## Current state (2026-11-15 19:45 — X33's candidate bundle `owner_room4_all3_ceil` is BUILT and LOOKED AT in the browser: NOT offered (worse at A: a black band = the trained colours of badly supported sheet cells; every fixture sits in a ragged island); its seed check passed; X32's fold reading recorded (on the path -2.72 dB, its line fails); the exporter writes full-size frames (f4dee7b); NEXT = read the census (`runs/investigate/26-ceiling-pixels/islands/`), the X33 fold reading (`fold3/RESULT.md`, pictures first) and the X19b packet (`runs/investigate/14-recipe-fullsize-b/close/RECORD_B_PACKET.md`, pictures first), then write the next ceiling note (X34) BEFORE any arm runs)
- **Asked** (owner): unchanged (a ceiling "cleaner and not smeared"; "the smeared streaks and the thin needle spikes and the holes"; "why cant we just extroplated the 3d object from one side"). Loop ticks since. Sent 19:45: `26-ceiling-pixels/sheets3/pair_B_ceiling.jpg` and `pairs_A_C_D.jpg` (browser, today's bundle beside the candidate) with the reading "not offered as better yet".
- **X33 record 2 part 1** (`LOG.md`, cb886ae): B and D better (smear and streaks gone, one flat surface), C undecided, **A worse** (black band top left, a larger dark blob above the fan, flecks): the offer rule fails at A. The band is in C0, C1, C3 and not in S0 (`sheets3/offline_A_top_by_arm.jpg`): trained colours. Top-down (`lead/topdown_trained_C0.png`, tool `lead/topdown_trained.py`): black and white swirls in three zones where few photos voted; 1,985 of 53,926 cells wild (3.7 %); by votes: under 60: 11 to 30 % wild; 60 to 120: 4 to 6 %; 120 to 200: 0.9 %; 200 and more: 0.0 %. The blob and flecks at A are in S0 too: the holes round fixtures. Why a cell with a sane texture colour trains to black: not established (the census, part 2).
- **X33 addenda 2 and 3** (c61e192, 91b55df): the review reproduces everything (three wording corrections); seeds 0.718 / 0.705 / 0.700 dB: the stop margin is real.
- **X32 addendum 4** (91b55df): fold, off the path -0.115 dB [-0.207, -0.035] (holds), on the path -2.715 [-3.680, -1.806] (FAILS), LPIPS +0.0138. The frozen route fits one colour transform per view, where a sheet costs far more than in the two-region table (S0 3.30 against 1.16 dB, C3 0.84 against 0.72, same photos). On record before X33's fold is opened: its on-path line fails, -0.8 to -1.3 dB.
- **Exporter** (f4dee7b): pipeline bundles write the snap photo's frames up to 1,914 px at JPEG quality 92 (`--frame-quality`; 38 tests pass). Existing bundles are unchanged until rebuilt.
- **Running** (background agents die with the session; checkpoints survive): (1) census `26-ceiling-pixels/islands/HANDBACK.md` (what the islands at the four views and the three largest wild patches are made of; no design); (2) X33 fold reading `fold3/HANDBACK_FOLD.md`, scores only in `fold3/RESULT.md`; (3) X19b closing packet `14-recipe-fullsize-b/close/` (numbers under its separator line; `verdict_stdout.txt` is there); (4) X32's review (`review3/REVIEW3.md`, jobs `x32rev_*`).
- **If the session died:** `gpuq.py status`. Census brief: part 1 = per view the ceiling zone, the island pixels (kept pieces carry half the weight or more), those pieces by footprint (sheet cell / plain cell lost to the margin / non-plain / outside) x height from the plane x size, and the dark marks at A; part 2 = the three largest wild patches: how many training photos see each, what the label says there, crops photo | label | unmodified | C0. X19b: `bash runs/investigate/14-recipe-fullsize-b/submit_full_b.sh verdict`, the full-resolution job, pictures with `12-recipe-fullsize/sheet_pair.py`, pictures before numbers.
- **X34, to write after the census and before any arm:** on the table: sheet cells need support as well as plainness (120 votes keeps 37,326 of the 53,926 cells before the margin); what is kept in the holes round fixtures; fold lines stated for the route's own fit, with a measured scale. Nothing from X33 is offered; the default changes only on the owner's word.
- **Owner's links:** as in the block below, plus `http://localhost:5391/?bundle=owner_room4_all3_ceil` (exists, NOT offered as better). Not merged and the Kervyxa worker: unchanged.


<!-- archived 2026-11-16 01:30Z by card-trim.py -->

## Current state (2026-11-15 19:21 — the viewer now loads the UNCOMPRESSED file by default (X23 record 2: the browser lost 2.87 dB on the filmed path, 2.22 dB of it the compressed file; arm B2 adopted, merged to main 1948267, verified on the owner's address); X32 STOPPED (-1.41 / -1.91 dB, no bundle); X33 (ceiling sheet only on plain cells, colours trained from the photos) has a CANDIDATE for the default model (C3, 0.72 dB on the filmed views; previews at the owner's views B and D show one clean ceiling plane); every arm of the 90,000-step model is stopped; NEXT = when `runs/make/owner_room4/all3_ceil/DONE` exists: browser shots at the owner's four views (old default beside `owner_room4_all3_ceil`), LOOK, then read the fold agent's `26-ceiling-pixels/fold3/RESULT.md` (lines: off the path not lower by more than 0.3 dB, on the path not by more than 0.5 dB) and the review `review4/REVIEW4.md`, then the offer rule)
- **Asked** (owner): unchanged (11:55 the ceiling "cleaner and not smeared", "the smeared streaks and the thin needle spikes and the holes"; 15:55 "why cant we just extroplated the 3d object from one side"). Loop ticks since.
- **X23 record 2 + adoption** (`LOG.md` "X23 record 2" 76255b1, addendum 4a6b62d, "X23 adoption" f1a9bef): G = 2.87 dB; B2 (`file=ply&ext=1`) gives 2.05 dB back and passes (a) to (e); the library's centre rule costs nothing measurable (B5 +0.06); off the path every renderer reads the same 17.4 dB. Viewer change on main: default `scene.ply` + full-precision centres, `?file=spz&ext=0` = the old behaviour, fallback to `scene.spz`, the study page unchanged. The owner's address reports `scene.ply`, no error (`13-viewer-parity/adopt_b2/verify_5391b/`). **That server listens on `localhost` (IPv6) only: use `http://localhost:5391`, never 127.0.0.1.** Lane server 5397 stopped. STILL TO DO from that record: full-size frames in new exports (`afterframe/cli.py` `FRAME_MAX_SIDE` 1297 -> the photos' size; `afterframe/export/frames.py` `QUALITY` 85 -> 92; snap photo +9.31 dB, bundle 350 -> 549 MB; a bounded change with tests).
- **X32** (`LOG.md` "X32 record 1" parts 1 and 2, 0b4c169, 46909bf): stopped for both models, no bundle. The zone split (`lead/zones.py`) put 62 % of the default model's loss in the 30-pixel strip round fixtures and the wall line; unfitted, the sheet's one exposure is visibly darker or lighter than the room. Its fold stage (workflow `wf_984db07c-fd3`, `fold2/HANDBACK_FOLD.md`, then `fold2/RESULT.md`, review `review3/REVIEW3.md`) is still running: read after the pictures, record as an addendum.
- **X33** (`LOG.md` "## X33" 6376308, addendum 1 b0f1c3c, record 1 94edb21; lane `runs/investigate/26-ceiling-pixels/`): sheet cells = plain texture cells two cells short of anything else (`lead/plain.py`, `texture3/`: 53,926 of 72,062); one setting tau 0.7, A 0.06; the sheet's colours trained 6,000 steps with everything else frozen (`scripts/ceil_tune.py`: tune / onpath / look / views / swing / write / known; jobs `jobs3/*.sh`; known answers pass). Default: S0 1.16 and C0 1.37 STOPPED, C1 0.91, **C3 0.72 = candidate**; 90,000 steps: all four stopped (C3 1.14), no bundle. 75 % of C3's remaining loss is the plain interior (36.7 -> 29.2 dB): hypothesis in the record (exposure depends on where the camera looks; only held-out views can say which picture is nearer the room). Convergence still falling for C1 and C3 (an added longer arm would need an addendum BEFORE it runs).
- **Running:** queue jobs `x33_export_default` (writes `runs/make/owner_room4/all3_ceil/{model,bundle}`, links `viewer/public/owner_room4_all3_ceil`; label "ceiling: flat sheet on an assumed plane, colours trained from the photos") and `x33_after_stock90k` (pictures); two background agents (die with the session; their checkpoints survive): the X33 fold reading (`26-ceiling-pixels/fold3/HANDBACK_FOLD.md`, scores only in `fold3/RESULT.md`) and the X33 review (`review4/REVIEW4.md`). X19b's last low job is running; then `submit_full_b.sh verdict`.
- **If the session died:** `gpuq.py status`; browser shots: `node runs/investigate/12-recipe-fullsize/viewer_pair/shot_pair.mjs OUT http://localhost:5391 owner_room4_all3,owner_room4_all3_ceil "$(cat runs/investigate/18-owner-views/poses.txt)" ""` inside a queue job through `agent-screen exec` (the old default for comparison needs `file=spz&ext=0` only if yesterday's look is wanted); if the fold agent died, its brief is: plain mask from `fold2/texture`, share, `ceil_tune.py tune --arm C3` on the fold model, write the composite (the stop is ignored on the fold, said in the X32 note), score by the frozen route as `fold2/` did, pictures first.
- **Offer rule** (X30's, kept): better at two or more of B, C, D, not worse at A, no new holes, and the fold lines; the default changes only on the owner's word. Sent to the owner so far: previews only.
- **Follow-ups noted, not started:** fixtures sit in ragged islands of the model's own pieces (the excluded cells): the next thing to clean; the exporter's "up" rule (check first: mean camera up from the solve is 0.50 degrees off the floor, the bundle's 1.59); walls and floor with the same tools; the two research briefs (`runs/investigate/25-priors/`).
- **Outside the project, by my command:** one marker file `~/.cache/huggingface/hub/version.txt` (1 byte, 16:36), told to the owner.
- **Owner's links:** every bundle now draws from its uncompressed file: `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean`, `_stock_clean`; add `&file=spz&ext=0` for yesterday's picture. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` a27162f. Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.


<!-- archived 2026-11-16 00:21Z by card-trim.py -->

## Current state (2026-11-15 17:50 — X31 STOPPED at its on-path line (the photo-pixel ceiling sheet cost 1.86 dB (default) and 2.04 dB (90,000 steps) on the filmed views against a line of 1.0; no bundle): the plane stands (four estimates within 0.03; the plane procedure itself repeats only to 0.02) but the texture was blended with hard seams and the removal rule took the lamp cords; X32 (058defe: every vote under smooth weights, per-photo exposure solved jointly, removal only where the photo agrees with the texture; lines unchanged) is RUNNING; the new texture has been LOOKED AT (`LOG.md` "X32 look 1", 6bcc14e: no hard arcs, soft diagonal bands remain at the living-room end; per-photo gains span 0.68 to 1.61; one clip keeps a 20 % falloff from the photo's centre to its corner); NEXT = read `runs/investigate/26-ceiling-pixels/tables2/onpath_<model>.json` (stop line 1.0 dB), then LOOK at `look2/` and `sheets2/`, and only then the fold numbers)
- **Asked** (owner): unchanged from the block below (11:55 the ceiling "cleaner and not smeared", "the smeared streaks and the thin needle spikes and the holes"; 15:55 "why cant we just extroplated the 3d object from one side"). Loop ticks since ("see progress and continue it").
- **X31** (`LOG.md` "X31 record 1", 058defe): the texture's own test reads "the photos agree on this plane" (vote spread lowest at +0.02 from the plane, range 5.9 % of the mean). REVIEWED (`review2/REVIEW2.md`, `LOG.md` "X31 addendum 1", a456631): the showcase half reproduces (the stop holds with the best setting too, 1.66 dB); that texture test does NOT locate the height (on a fixed cell set the spread falls steadily over the whole range: "a fifth estimate" is withdrawn); the plane procedure gives 2.889 to 2.911 over RANSAC seeds. On the path, 60 training photos, two-region fit: default 33.17 to 31.31 (-1.86 dB), 90,000 steps 34.92 to 32.88 (-2.04): STOP for both, by the rule. The loss is the ceiling region itself (36.6 to 27.6 dB; alone it explains -1.43 of the -1.86). LOOKED AT `look/onpath_frame_00901.jpg`, `look/onpath_frame_00501.jpg`: hard grey patches and arcs in the sheet, the pendant lamps without cords, the vent smeared. Cause in the tool (`scripts/ceil_build.py`): each cell kept only its 24 steepest photos (the set switches along arcs) with one round of exposure correction; "replaceable" meant "ceiling-labelled pixel", and labels made at 512 x 512 do not resolve cords.
- **X32** (`LOG.md` "## X32", 058defe; same lane): T1 every vote, its weight fading to zero at each photo's border and mask edge; T2 one log-gain per photo and channel solved jointly (Huber corner 0.10); T3 textured = three photos or more and spread 0.10 or less; R1 replaceable needs |photo - texture| of A or less (A 0.06, 0.12); eight settings; stop line 1.0 dB unchanged; the fold composite is scored whether or not the fold's own on-path line holds (said before data). New known answers KG (planted gains), KR (a planted cord).
- **Running** (workflows die with the session; queue jobs survive): X32 = task `wtl8l86s2`, run `wf_984db07c-fd3` (showcase builder, then fold reading, then reviewer; checkpoints `26-ceiling-pixels/HANDBACK3.md`, `fold2/HANDBACK_FOLD.md`, `review3/REVIEW3.md`; script: the session scratchpad's `x32_seamless.js`). X31's workflow `wd5otf246` is still in its fold stage and review (`fold/HANDBACK_FOLD.md`; `fold/RESULT.md` only if the fold's own stop does not fire; `review2/REVIEW2.md`): read them, an addendum only if they touch the table. Queue: X23's page leave4 B6 and the snap; then X19b's low jobs.
- **The fold's plane EXISTS** (`LOG.md` "X32 addendum 2", a456631; `26-ceiling-pixels/fold2/plane/plane_p_tracks.json`, tool `lead/fold_plane_tracks.py`): X31's fold stage had stopped with "no plane" through my fallback ("projects inside the photo", no occlusion test); the review showed the fold's 35,759 points ARE the joint solve's points (same coordinates, renumbered ids: my id comparison in addendum 1 was wrong), so the plane procedure runs as written with the joint solve's observation lists restricted to the fold's 344 training photos: ceiling 2.9086 above the fold's floor (seed of median height over seeds 1 to 11; 2.893 to 2.912), 140 points within 0.04 (line 100), cameras 1.73 to 2.03 above the floor. P-vis (occlusion-tested observations, a background agent: `26-ceiling-pixels/pvis/REPORT.md`, `fold2/plane/plane_pvis.json`) is now only a cross-check (heights within 0.03, floor normals within 1 degree, else STOP for the fold). The texture plane test has NO stop on the fold (it failed to locate the known plane on the showcase): recorded as information. X32's fold builder starts with stale step-3 instructions: `fold2/READ_FIRST_FROM_THE_LEAD.md` and the two addenda tell it to use the plane file; if it ignores them and stops with "no plane", edit step 3 in the scratchpad's `x32_seamless.js` and resume the run (`resumeFromRunId: wf_984db07c-fd3`).
- **X23 record 2:** all fourteen pages and the snap are done; the score job `v2_rec_score` (`20261115-230110-8124e6`, normal) is queued. When `runs/investigate/13-viewer-parity/score_record2/verdict.json` exists: submit `bash runs/investigate/13-viewer-parity/jobs/rec_score_add3.sh` through the queue (normal), then gates, verdict, the look, `serve_lane.sh stop` (the order is in `CLAUDE.archive.md`, grep `submit_rec2.sh score`).
- **If the session died:** `gpuq.py status`; `26-ceiling-pixels/HANDBACK3.md` says what exists (`scripts/ceil_build2.py`, `known2/x32_known.json`, `texture2/texture.npz` + `side_by_side.png` + `seams.json`, `share2/`, `tables2/onpath_<model>.json`, `look2/onpath_<model>_<stem>.jpg`, the two `_ceil` model folders if not stopped, `sheets2/view_*.png`); continue by the X32 note's steps (the builders' instructions are in the script); keep the order of looking above; write "X32 record 1".
- **If X32 stops at the on-path line too:** the limit named in its note applies (one colour per cell cannot follow each photo's exposure). Then: a constrained fine-tune (the sheet's geometry frozen on the plane, its colours trained; needs an opt-in trainer flag) or a plane depth target through the trainer's `--depth-inv`; a new pre-data note first.
- **Follow-ups noted, not started:** (1) the exporter's "up" rule (`afterframe/export/upright.py`, U1 = mean camera up) is 1.59 degrees off the floor here: a floor-plane rule would level the walk. CHECK FIRST: the mean camera up over the 1,200 training photos computed from the solve is only 0.50 degrees from the floor (`lead/p_scale.py`, full set), so find out which cameras or transform the bundle's `up` comes from before changing the rule. (2) Walls and floor with the same tools. (3) The two research briefs (`runs/investigate/25-priors/`); licences to verify first. (4) X23 record 2 scoring when its pages are done (`bash runs/investigate/13-viewer-parity/jobs/submit_rec2.sh score`, then `rec_score_add3.sh`); X19b's close (`submit_full_b.sh verdict`).
- **Outside the project, by my command:** one marker file `~/.cache/huggingface/hub/version.txt` (1 byte, 16:36) written when I imported an old library version in `third_party/envs/difix` without the project's cache variables; left in place, told to the owner.
- **Owner's links** unchanged, nothing new offered: `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean`, `_stock_clean`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` e6504fb · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` a27162f. Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.


<!-- archived 2026-11-15 23:15Z by card-trim.py -->

## Current state (2026-11-15 17:04 — the ceiling's plane is FOUND, and the bundle's "up" is 1.59 degrees off the room's vertical (that tilt had smeared every height census today); X30 ended at its own gate (two lines I set by guess failed while four estimates agree within 0.03); X31 (the same build, openly exploratory on the plane, 9adc4d1) is RUNNING: ceiling from photo pixels on the plane parallel to the floor at 2.892 above it; NEXT = read X31's texture-against-height test and LOOK at `runs/investigate/26-ceiling-pixels/texture/texture.png`, then its on-path table, then LOOK at `sheets/` BEFORE any fold score)
- **Asked** (owner): 11:55 the ceiling "cleaner and not smeared", most bothered by "the smeared streaks and the thin needle spikes and the holes"; 15:55 "i mean why cant we just extroplated the 3d object from one side i feel like there is enough info for to fill the blanks". Loop ticks since ("see progress and continue it").
- **What the room is** (seen for the first time in `26-ceiling-pixels/look/masks_sheet.jpg`): an open living room and kitchen, white ceiling with a ceiling fan, three pendant lamps, recessed lights, vents, a staircase.
- **Measured today, along the FLOOR'S NORMAL** (`LOG.md` "X30 record 1", e6c2638; `26-ceiling-pixels/lead/diag_gate.py`, `diag_axis.py`, `floor_plane.json`): floor = 696 floor-labelled sparse points within 0.03 (half-thickness 0.017, no bend over 12 x 9 units); its normal is **1.59 degrees from the bundle's `up`** (= mean camera up); cameras 1.82 above the floor; **ceiling = 2.892 above the floor**, parallel to it (177 ceiling-labelled points within 0.03, slope 0.19 degrees); room height 2.89 units. The default model's filmed-view ceiling is a layer centred at 2.95 (38 % of the upper training weight within 0.05); the 90,000-step stock model has NO ceiling layer (flat from 2.5 to 3.2, 7 % beyond 3.3). **Withdrawn:** X26's "floor" (it was 0.63 above the floor), X29 step 0's "slab 0.3 thick" (mostly the tilted axis), "no re-arrangement keeps the filmed views" (X29's planes were 1.59 degrees off the ceiling; its stop stands for the plane tested; review OK).
- **X30** (`LOG.md` "## X30", "addendum 1", "record 1", "record 2"): segmenter `openmmlab/upernet-convnext-base` @ 13a9c410 (card `license: mit`) in `third_party/envs/seg`; 1,200 masks in `26-ceiling-pixels/masks/showcase/` (LOOKED AT: good). Gate: A 182 points against a line of 200; B flat (wrong axis, narrow baselines); corrected B2 peaks at 2.866 with a contrast of 0.012 to 0.015 against a line of 0.02: **not confirmed, X30 ends at its gate.** Its phase-1 workflow (task `wu5s0lu63`) may still be finishing (per-piece share, review): read `26-ceiling-pixels/HANDBACK.md`, `review/REVIEW.md`; commit `docs/PINS_SEG.md` when it exists and reads right.
- **X31** (`LOG.md` "## X31", 9adc4d1): X30's build (cells 0.03, median of photo pixels, removal by replaceable share tau or above the plane, a sheet of flat pieces, settings by the lowest tau within 0.2 dB, two-region colour fit) on the plane by procedure P; readings: texture spread against height (minimum more than 0.03 from the plane = STOP), on-path stop at 1.0 dB, the look first, fold guard (`runs/rvv/ceil1`), offer rule. Bundles to come: `owner_room4_all3_ceil`, `owner_room4_all3_stock90k_ceil` (beside the others; label "ceiling: photo pixels on an assumed plane").
- **Running** (workflows die with the session; queue jobs survive): X31 = task `wd5otf246`, run `wf_c05121de-b5b` (showcase builder → fold builder → reviewer; checkpoints `26-ceiling-pixels/HANDBACK2.md`, `fold/HANDBACK_FOLD.md`, `review2/REVIEW2.md`; its script: the session scratchpad's `x30_phase2.js`). Queue: X23's leave4 pages B2..B6 and the snap; then X19b's low jobs.
- **If the session died:** `gpuq.py status`; `26-ceiling-pixels/HANDBACK2.md` says what exists (`scripts/ceil_build.py`, `texture/texture.npz` + `texture.png` + `spread_vs_height.json`, `tables/onpath_<model>.json`, `known/phase2_known.json`, the two `_ceil` model folders with `ceil_stats.json`, `sheets/view_*.png`, `look/onpath_*.jpg`); continue by the X31 note's steps; LOOK before any fold score; write "X31 record 1".
- **Follow-ups noted, not started:** (1) the exporter's "up" rule (`afterframe/export/upright.py`, rule U1 = mean camera up) is 1.59 degrees off here: a floor-plane rule from floor-labelled points would level the walk (over the 9-unit room the eye drifts 0.26 units against the floor). (2) Walls and floor with the same tools. (3) The two research briefs (`runs/investigate/25-priors/`): normal priors in training; TRELLIS v1 / G4Splat for completion; licences to verify first. (4) X23 record 2 scoring when its pages are done; X19b's close.
- **Owner's links** unchanged, nothing new offered yet: `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean`, `_stock_clean`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` e6504fb · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` a27162f. Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.


<!-- archived 2026-11-15 22:54Z by card-trim.py -->

## Current state (2026-11-15 16:43 — X29 STOPPED by its own rule (moving the model's ceiling pieces onto a plane costs 8.9 dB on the filmed views: no bundle); X28 CLOSED (not offered); X30 DESIGNED (58d5ae5): build the ceiling again from the photos' own pixels on a plane the photos choose; its PHASE 1 (masks + two plane estimates, a gate, no model changed) is RUNNING; NEXT = when phase 1 hands back, LOOK at `runs/investigate/26-ceiling-pixels/look/masks_sheet.jpg`, read the gate case, then launch phase 2 by the note)
- **Asked** (owner): 11:55 the ceiling "cleaner and not smeared", most bothered by "the smeared streaks and the thin needle spikes and the holes"; 15:55, verbatim: "i mean why cant we just extroplated the 3d object from one side i feel like there is enough info for to fill the blanks" (answered: shape rules → learned surface direction → generated fill, each labelled; memory note updated). Loop ticks otherwise.
- **X28 CLOSED** (`LOG.md` "X28 record 1" 41026a8, "record 2" 953a4c4): limit 2 % / 1 % against the same code at 5 %, fold leave4, colour-fitted, one seed: off the path -0.901 / -1.629 dB, on -0.199 / -0.480; holes at three of the owner's four views; review OK. `owner_room4_all3_cap1` on disk, NOT offered; branch `rvv-size-cap` a27162f not merged.
- **X29 STOPPED** (`LOG.md` "X29 record 1", 58d5ae5; lane `runs/investigate/24-ceiling/`): flattening at +1.10 costs -8.91 dB whole picture / -15.84 dB upper region at 60 training photos (default), -9.41 / -16.61 (90,000 steps); the stop line was 1.0 dB: no export, no look, no fold. Why (measured): even with ONE filming camera, where every moved piece keeps its outline exactly, the picture changes to 21 to 28 dB (the semi-transparent pieces' order changes); ceiling pieces are filmed at about 19 degrees of elevation from 3.5 units away. The model's ceiling is a blend of camera-facing sheets 0.3 units thick (+1.05 to +1.35), not surface elements. **I do not know the ceiling's height** (+1.12 in the earlier block was the densest layer again; the solve's features stop at about +1.35). X29's workflow (task `wsxezwtw0`) may still be finishing its hand-back and review (`24-ceiling/review/REVIEW.md`): read it; an addendum only if it finds a defect touching the table. If it queued a fold job (`x29_fold*`), cancel it while pending: the experiment is over.
- **X30** (`LOG.md` "## X30", 58d5ae5; lane `runs/investigate/26-ceiling-pixels/`): segmenter `openmmlab/upernet-convnext-base` @ 13a9c410 (card `license: mit`, safetensors only) in its own env `third_party/envs/seg` (`docs/PINS_SEG.md`, to be committed by the lead once written) marks ceiling pixels in training photos; plane estimate A = sparse points seen on ceiling pixels, B = ceiling-mask overlap through horizontal planes +0.90 to +1.60; **gate fixed in the note** (A: 200 points and half-thickness 0.03; B: peak 0.02 above the curve at ±0.10; agree within 0.05; else STOP "the photos do not pin the ceiling"). Phase 2 (after the gate and MY look at the mask overlays): texture cells 0.03 by median of photo pixels, remove pieces by weight share tau, a sheet of flat pieces, settings chosen on 60 training photos, stop at -1.0 dB colour-fitted on the path, bundles `owner_room4_all3_ceil` / `_stock90k_ceil` beside the others, the look first, fold guard in `runs/rvv/ceil1`.
- **Running** (workflows die with the session; queue jobs survive): X30 phase 1 = task `wu5s0lu63`, run `wf_21615362-bb8` (builder then reviewer; checkpoint `26-ceiling-pixels/HANDBACK.md`). Queue: X23's pages all3 B4..B6, leave4 B2..B6, the snap; then X19b's low jobs.
- **If the session died:** `gpuq.py status`; `26-ceiling-pixels/HANDBACK.md` says what exists (`masks/showcase/*.png` + `index.json`, `plane/plane_a.json`, `plane/plane_b.json` + `.png`, `share/share_<model>.npz`, `look/`); finish phase 1 by the note's step list (the workflow script is in the session's `workflows/scripts/x30-phase1-*.js`), LOOK at the overlays, apply the gate to the letter, write "X30 record 1", then build phase 2 from the note.
- **Research briefs on disk** (web research by sub-agents; every licence line is the fetch tool's summary: VERIFY on the primary page before any download): `runs/investigate/25-priors/normals/BRIEF.md` (permissive single-photo normal models: Lotus-D v1-1, Marigold normals, MoGe-2; DN-Splatter is Apache-2.0 on gsplat; gsplat 1.5.3 has `render_mode="RGB+ED"` + `depth_to_normal`, no normal loss; published support on another trajectory +0.35 to +0.93 dB) and `runs/investigate/25-priors/completion/BRIEF.md` (object level: TRELLIS v1 MIT, 16 GB, no pose or scale; scene level: G4Splat Apache-2.0 with plane-guided inpainting, tested at 5 to 9 views; SAM 3D needs 32 GB). The trainer already has `--depth-inv ALIGNED.npz` (absolute inverse-depth loss on pixels with a value) and `--init-ckpt`: a plane depth target needs no trainer change.
- **X23 record 2:** unchanged (pages queued; `jobs/rec_score_add3.sh` after the record's own `score`). **Owner's links** unchanged, nothing new offered: `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean`, `_stock_clean`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` e6504fb · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` a27162f. Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.


<!-- archived 2026-11-15 22:05Z by card-trim.py -->

## Current state (2026-11-15 15:52 — X28's LOOK is in and it is NEGATIVE (the 1 % size limit opens holes at three of the owner's four views and turns smear into mottle: not offered); a CORRECTION: X26's flat-surface censuses measured a mid-height plane, not the ceiling; X29 (slide the model's ceiling slab onto one plane along each piece's line of sight, height chosen by a sweep against the training photos) is DESIGNED (0eb40ee) and its build-and-review workflow is RUNNING; NEXT = when X29 hands back, read its sweep and on-path cost, then LOOK at `runs/investigate/24-ceiling/sheets/` BEFORE any fold score)
- **Asked** (owner, about 11:55): the ceiling "cleaner and not smeared"; most bothered by "the smeared streaks and the thin needle spikes and the holes". Loop ticks since ("see progress and continue it").
- **X28 CLOSED** (`LOG.md` "X28 record 1" 41026a8 = counts and the look; "X28 record 2" 953a4c4 = fold guard, census, review OK): the limit shrank the big pieces and the trainer added none (showcase 902,943 pieces against 877,006; summed disc area -38 % at c1). Near-black share, default against new: A 0.9 / 2.2 %, B 0.0 / 11.6 %, C 4.5 / 6.0 %, D 0.1 / 3.8 %. Fold leave4, colour-fitted, against the same code at 5 %: limit 2 % off the path -0.901 dB [-1.517, -0.276], on -0.199; limit 1 % off -1.629 [-2.584, -0.521], on -0.480 (one seed). `owner_room4_all3_cap1` stays on disk, NOT offered; branch `rvv-size-cap` a27162f not merged.
- **Owner, 15:55** (verbatim): "i mean why cant we just extroplated the 3d object from one side i feel like there is enough info for to fill the blanks". Answered (shape rules → learned surface direction → generated fill, each labelled). Two background web-research briefs were started at 16:16 (they die with the session; partial files survive): `runs/investigate/25-priors/normals/BRIEF.md` (single-photo surface-normal models and how splat training uses them, licences, memory) and `runs/investigate/25-priors/completion/BRIEF.md` (models that complete unseen object sides, scene-level completion, licences, memory). Read them, VERIFY the licence of anything chosen on its primary page, then design; nothing is downloaded before that.
- **Correction** (`LOG.md` "## X29"): X26's two censuses found a plane 0.26 to 0.37 units above the mean camera and called it the ceiling; the ceiling is 1.1 to 1.3 above (the room is about 2.3 units tall, not 1.08). "No flat ceiling in the pieces or the sparse points" is WITHDRAWN for the ceiling. Measured now (`runs/investigate/24-ceiling/where_is_ceiling.json`): only 721 of 82,261 sparse points lie above +1.0; in the default bundle the upper matter is a SLAB: 20 % within 0.05 of a plane at +1.12, 50 % more than 0.10 above it.
- **X29** (`LOG.md` "## X29", 0eb40ee; lane `runs/investigate/24-ceiling/`): FLATTEN(h) moves each slab piece along the ray from its mean filming camera onto one plane and lays it flat with the outline it had from that camera; h swept +0.95 to +1.30 against 60 TRAINING photos; stop if the on-path cost exceeds 1.0 dB; two bundles BESIDE the others (`owner_room4_all3_flat`, `owner_room4_all3_stock90k_flat`), labelled "ceiling assumed flat"; fold guard on the stored cur seed-0 model (root `runs/rvv/flat1`). No training. An ASSUMPTION, said so in the note.
- **Running** (both workflows die with the session; queue jobs survive): X29 = task `wsxezwtw0`, run `wf_f8a329a5-4bb` (builder then reviewer; checkpoint `24-ceiling/HANDBACK.md`; its short jobs go at high priority). X28 = task `w1yp3y3ha`. Queue behind them: X23's all3 pages B1..B6, leave4 pages B2..B6, the snap; then X19b's low jobs.
- **If the session died:** `gpuq.py status`; `24-ceiling/HANDBACK.md` says what is done (tool `scripts/flatten.py`, `known/known.json`, `sweep/sweep_<model>.json`, `flatten_stats.json` in each new model folder); when the two `_flat` bundles are linked, shoot the owner's four views as in X28 (`node runs/investigate/12-recipe-fullsize/viewer_pair/shot_pair.mjs OUT http://localhost:5391 owner_room4_all3,owner_room4_all3_flat,owner_room4_all3_stock90k,owner_room4_all3_stock90k_flat "$(cat runs/investigate/18-owner-views/poses.txt)" ""`, never while a `v2_rec_all3_*` job runs), LOOK, write the look, then the fold numbers.
- **X23 record 2:** unchanged from the 14:3x block below (all pages and the snap are queued; `jobs/rec_score_add3.sh` for the added arms after the record's own `score`).
- **Owner's links** (unchanged; nothing new is offered yet): `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean`, `_stock_clean`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` e6504fb · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` a27162f (the option works; its use did not). Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.


<!-- archived 2026-11-15 21:44Z by card-trim.py -->

## Current state (2026-11-15 14:13 — X27 CLOSED (the browser's centre rule in the scorer: off the path +0.02 / +0.16 dB, ON the path -0.6 to -0.8 dB; review OK; nothing adopted); the browser side measured (the 512-pixel radius cut keeps the veil out; a smaller cut trades smear for holes); X23 has two added arms (addendum 3) and its held-out pages are queued; X28 (a tighter size limit in training: 2 % and 1 % against 5 %) is DESIGNED (4132f0a) and its build-and-review workflow is RUNNING; NEXT = when X28 hands back, LOOK at `runs/investigate/23-size-cap/sheets/` and write the look BEFORE opening `fold/RESULT.md`)
- **Asked** (owner, about 11:55): the ceiling "cleaner and not smeared"; most bothered by "the smeared streaks and the thin needle spikes and the holes". Loop ticks since ("see progress and continue it").
- **X27 result** (`LOG.md` "X27 result", bd2a066; lane `runs/investigate/20-viewer-clip/`, review `review/REVIEW.md` OK): the centre rule applied in the lane scorer, colour-fitted: stock leave4 off the path +0.016 [-0.053, +0.108], s90 +0.160 [+0.083, +0.292], on the path -0.613 and -0.784 (leave2: -0.338 off, -0.839 on). R1 does not hold, R2 "between" (part B's -0.587 was not reproduced in this whole-picture scorer: X27 says nothing about part B), R3 fails. My null was count-matched, not weight-matched. The off-path tables are not materially about pieces the browser drops; on the path the scorer credits 0.6 to 0.8 dB at the picture's edges to pieces the browser's default does not draw.
- **Browser side** (same record; lane `runs/investigate/21-viewer-params/`; branch `viewer-clip` 46b023f, opt-in `?clipxy=` `?maxr=`, not merged; its server on 5398 is STOPPED): centre rule off alone changes little (35 to 42 dB from the default); both limits off = a flat veil; with every limit lifted the browser is still not the scorer (gsplat clamps far-off-axis pieces at 1.3, the library drops them at 1.4). A radius cut of 256 / 128 / 64 pixels: smear unchanged, then blotches and black gaps: not offered.
- **X23 record 2** (`LOG.md` "X23 addendum 3", 0e0ebdb; `13-viewer-parity/ORCH_NOTES.md` last section): added arms B5 = B0 + `clipxy=3` and B6 = B3 + `clipxy=1000` (branch `viewer-parity` e6504fb; the default arm is bit-identical to record 2's B0 at five poses). All eleven missing pages and the snap are IN THE QUEUE (checked 14:34): leave4 B1 ran first; then X28's seven jobs; then all3 B1..B6 (`20261115-19183*`, `-19184*`); then leave4 B2..B6 and the snap (`20261115-193342-*`); nothing needs re-queueing by hand (`13-viewer-parity/ORCH_NOTES.md`, last two sections, has the reasons; `jobs/requeue_all3_after_x28.sh` and `rec_shots_page.sh` skip or refuse what exists). Added-arms scorer ready: `jobs/rec_score_add3.sh` (`scripts/score_add3.py` = `score.py` with the two arm-list lines changed), run after the record's own `score`. Then: `submit_rec2.sh snap`, `score` (B0..B4, unchanged script), the added arms by a copy of `scripts/score.py` with only the arm list changed, gates, criterion (d) overlap check, LOOK for (e), `serve_lane.sh stop`. Seen before the pages (browser against browser, no photo): B5 is 43 to 58 dB from B0 at five fold poses, so I expect "it does not".
- **X28** (`LOG.md` "## X28", 4132f0a; step 0 lane `runs/investigate/22-top-pieces/`): in the scoring renderer the veil at the owner's far views is about 100 big discs, but the BROWSER never draws them (its centre rule), so no render-time rule is proposed (two were tried: "eye inside the piece" does nothing; "extent along the line of sight" clears the scorer's veil and adds nothing in the browser). Under the browser's rule the owner's ceiling views are carried by several hundred ceiling-height pieces; in the default bundle pieces of 2 to 5 % of the scene scale carry 85 / 51 / 75 % of the picture at B / C / D and the heaviest sit AT the recipe's 5 % limit (0.32 units). Experiment: the limit at 2 % and 1 % (new option `--needle-big`, branch `rvv-size-cap`, worktree `.pq/wt/size-cap`), fold leave4 pilot (c5 / c2 / c1, seed 0, frozen route into `runs/rvv/cap1`) and a showcase bundle `owner_room4_all3_cap1` BESIDE the others.
- **Running** (workflow task `w1yp3y3ha`, run `wf_903e55e8-916`, builder then reviewer, both die with the session; the queue jobs survive): lane `runs/investigate/23-size-cap/` (`HANDBACK.md` = checkpoint, `jobs/`, `models/fold/`, `fold/RESULT.md`, `census/`, `shots/`, `sheets/`, `review/REVIEW.md`). X28's builder committed the option (`rvv-size-cap` a27162f, 8 unit tests pass) and submitted its seven jobs at 14:18 (`23-size-cap/JOBS_SUBMITTED`). X19b's low-priority jobs follow everything.
- **If the session died:** `gpuq.py status`; read `23-size-cap/HANDBACK.md` (its checklist says what is done; the job scripts are in `jobs/`); when `runs/make/owner_room4/all3_cap1/DONE` exists and `23-size-cap/sheets/` holds the four owner views: LOOK (default | limit 1 % | stock 90,000 steps), write what is seen for the ceiling smear, needles, holes and view A in `LOG.md` BEFORE reading `fold/RESULT.md`; then the fold guard (off the path not lower by more than 0.3 dB, on the path not by more than 0.5 dB, one seed = a pilot), the review, and the link for the owner only if the note's rule holds.
- **Owner's links** (unchanged): `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean` (T switches tidy), `_stock_clean`. The default stays the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` e6504fb · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` (being built). Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.


<!-- archived 2026-11-15 20:52Z by card-trim.py -->

## Current state (2026-11-15 13:25 — X26's clean-up LOOKED AT: it shortens needle spikes at the lamp mounts and leaves the smear, the ceiling and the holes as they were; the smear is the room's own large pieces, not stray matter; NEW and more important: the SCORER draws matter the BROWSER never shows (8 % of the off-path picture at 30,000 steps, 19 % at 90,000), so X27 (the browser's cut applied in the scorer) is RUNNING; NEXT = read X27 and its review, read X26's fold numbers, then resubmit X23)
- **Asked** (owner, about 11:55): a ceiling "cleaner and not smeared"; most bothered by "the smeared streaks and the thin needle spikes and the holes". Loop ticks since. Sent to the owner 13:15: `19-clean-export/look_early/owner_sheet_clean_tidy.png` (their four views: as walked · cleaned · cleaned with tidy on) with the links below.
- **X26, the look** (`LOG.md` "X26 record 2, part 1", 2fcb278; written before any off-path number): `owner_room4_all3_stock90k_r1` and `..._clean` built (481,356 never-drawn pieces dropped, 73,869 squeezed; matches the review's reference). Dropping never-drawn pieces changes 0.1 to 0.2 % of the pixels at the owner's views: invisible. The squeeze changes about 1 %: the needle starburst at the lamp mounts is smaller (clear at D), smear / ceiling / holes unchanged, one new band of glitter at B. Tidy (T key) on the cleaned bundle calms the ceiling at B, C, D and wipes part of the couch and table at A and a real object at the standing pose `couch`: a switch, not a default.
- **What the owner's views are made of** (`LOG.md` "X26 follow-up result", 16df528; `19-clean-export/smear/`): B is NOT high up: it is a quarter of a unit above the floor looking 48 degrees up; C and D are 0.8 to 0.9 units above the cameras. 94 to 99 % of the picture's weight is pieces drawn by 200 or more training photos; 42 / 84 / 68 / 78 % (A / B / C / D) is pieces with an on-screen standard deviation of 64 pixels or more. No "was it filmed" rule can remove the smear without removing the ceiling and walls from the filmed views.
- **Scorer against browser** (same record): at B and C the scoring renderer's picture and the browser's screenshot differ by more than 10 dB (the scorer draws a veil). The viewer's library (Spark 2.4.0 defaults, `main.ts` sets neither) drops every piece centred more than 40 % outside the view (`clipXY` 1.4) and cuts pieces at a 512-pixel radius. Cameras-only count at leave4's held-out views (`smear/fold_bigpieces.json`): such pieces carry 7.7 % of the off-path picture for stock at 30,000 steps and 18.6 % for s90 (79 of 200 views above 20 %); 4.4 % and 5.0 % on the path. **X24 part B's "longer training costs 0.59 dB off the path" may be partly a statement about pieces the browser drops.**
- **Ceiling (WITHDRAWN 15 Nov 15:5x: the census measured a mid-height plane, not the ceiling; see X29):** neither the model's pieces nor the camera solve's sparse points hold a flat ceiling (`LOG.md` "X26 census 2 result", 9cc14b6: 1,344 points on the best plane, half-thickness 0.032 units; rule 2,000 and 0.0162).
- **Running** (both die with the session): (1) workflow task `w41ge215s`: job `x26_showcase30` (`20261115-180518-14f424`, high) → `owner_room4_all3_stock_clean`, then the five-bundle shots (`19-clean-export/shots/`, `sheets/`); and the off-path check of the clean-up (`19-clean-export/fold/RESULT.md`, root `runs/rvv/clean1`, job `x26_fold_score`). (2) workflow task `wbjty191n` = X27 (`LOG.md` "## X27", 9733ab7; lane `runs/investigate/20-viewer-clip/`: `HANDBACK.md`, `known/`, `RESULT.md`, `sheets/`, then `review/REVIEW.md`).
- **If the session died:** `gpuq.py status`; X26: look at `19-clean-export/sheets/` for the 30,000-step pair, THEN read `fold/RESULT.md`, write record 2 part 2. X27: read `20-viewer-clip/HANDBACK.md`; if no `RESULT.md`, the tool is `scripts/clip_score.py` (a copy of X8's `7-tricks/scripts/tricks.py` plus the per-view cut); readings R1 to R3 are in the note; LOOK at `sheets/` before believing a number.
- **Then:** X23 record 2 resubmit, now the most important measurement (`bash runs/investigate/13-viewer-parity/jobs/submit_rec2.sh shots`, then `snap`, `score`; no screenshots or small jobs while an all3 page runs; steps in the 11:07 block) · X19b closes when its low-priority jobs end.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_stock90k_clean` (T switches tidy) · `...&tidy=1` · unchanged: `owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`. The default stays the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` (1e37b7c) · `rvv-train-len` (2d734df). Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.


<!-- archived 2026-11-15 19:15Z by card-trim.py -->

## Current state (2026-11-15 12:51 — X24 part B READ: longer training COSTS off the path (-0.59 dB) while it gains on it; X26's tool PASSED its known answers, the held-out gate (arm R2b) and its review (one defect, fixed); the cleaned bundles are being EXPORTED and the off-path check of the clean-up is RUNNING (workflow `wf_a3365e41-9dd`); NEXT = LOOK at the owner's four views in the cleaned bundles and write what is seen BEFORE opening the off-path numbers, then give the owner the links)
- **Asked** (owner, about 11:55, after walking `owner_room4_all3_stock90k`): the ceiling "cleaner and not smeared"; "what bother me the most is the smeared streaks and the thin needle spikes and the holes". Since then loop ticks "see progress and continue it".
- **X24 part B** (`LOG.md` "X24 part B result", a0d1f8d): stock at 90,000 steps against 30,000 on fold leave4: off the path colour-fitted -0.587 dB [-0.785, -0.426], on the path +0.771 [+0.586, +0.949]:
  "Longer training costs off the path" by the fixed rule; the stretched schedule -0.411 (no statement). The 90,000-step bundle is better where the camera went and worse away from it; the owner called
  it "kinda cleaner"; the default stays their call.
- **X26 so far** (`LOG.md` "X26 record 1", 053f653; lane `runs/investigate/19-clean-export/`): 45.4 % of the 90,000-step showcase model's pieces were never drawn in a training photo. Gate on 150 photos
  never trained on: R1 0.000 dB, R2a 0.000, R2b -0.021 dB (worst photo -0.155): all pass, so the clean-up is R2b (drop never-drawn pieces, then squeeze depth extent seen from one side only; 73,869 pieces).
  Review: one defect (`showcase.sh` used the bundle's rounded evidence), fixed 12:47 (`--evidence-cache`; old file kept as `showcase.sh.before_fix`). Flat ceiling, floor, walls: NOT supported by the
  model's pieces (ceiling 3.2 % thick against the rule's 1.5 %).
- **Running now** (workflow task `w41ge215s`, dies with the session): (1) job `x26_showcase` (`20261115-174753-27fdb0`, high) → bundles `owner_room4_all3_stock90k_r1` and `..._stock90k_clean`; then
  `scripts/showcase30.sh` → `owner_room4_all3_stock_clean`; then the owner's four views in five bundles (`19-clean-export/shots/`, sheets `19-clean-export/sheets/view_*.png`, `crop_*.png`). (2) the
  clean-up on both leave4 fold models (stock at 30,000 steps, and s90) through the frozen route of part B: `19-clean-export/fold/RESULT.md` (stub `fold/HANDBACK.md`), scoring root `runs/rvv/clean1`.
- **If the session died:** `gpuq.py status`; when `runs/make/owner_room4/all3_stock90k_clean/DONE` exists, check `model/filter_stats.json` against `review/show_compare.json` (evidence computed, about
  481,356 never drawn, about 73,869 squeezed); shoot with `node runs/investigate/12-recipe-fullsize/viewer_pair/shot_pair.mjs OUT http://localhost:5391 <bundles, comma-separated>
  "$(cat runs/investigate/18-owner-views/poses.txt)" ""`; LOOK and write what is seen for spikes, streaks, holes and ceiling BEFORE reading `fold/RESULT.md`.
- **Then:** links and pictures to the owner (the default is their call) · X26 record 2 · X23 record 2 resubmit once X26's GPU work is done (`bash runs/investigate/13-viewer-parity/jobs/submit_rec2.sh shots`,
  then `snap`, then `score`; steps in the 11:07 block) · X19b closes when its low-priority jobs end (`submit_full_b.sh verdict`, the full-resolution job, pictures).
- **Unchanged:** viewer links `owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` (1e37b7c) ·
  `rvv-train-len` (2d734df). Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.

## Current state (2026-11-15 12:13 — the OWNER WALKED the 90,000-step bundle and named what bothers them (smeared ceiling, streaks, thin needle spikes, holes, fog; worst looking down from near the ceiling); X26 (clean-up of matter the footage never constrained, no retraining) is DESIGNED (4c5b9cf) and its workflow is RUNNING; X23's nine remaining jobs are CANCELLED and must be resubmitted after X26; part B's score job is queued; NEXT = read the X26 workflow's hand-back, LOOK at its sheets, give the owner the links)
- **Asked** (owner, about 11:55, after walking `owner_room4_all3_stock90k`): "it looks kinda cleaner"; "the ceiling needs to be cleaner and not smeared"; "there still alot of streaks and fogginess"; "the walk
  breakdowns when I look down form the ceiling"; "what bother me the most is the smeared streaks and the thin needle spikes and the holes". Their four saved views: `runs/investigate/18-owner-views/poses.txt`.
- **Seen at those views** (`runs/investigate/18-owner-views/owner_views_3bundles.png`, `owner_views_modes.png`, sent to the owner): the current-recipe bundle has fewer thin spikes and is softer and greyer; the
  90,000-step stock bundle is crispest and has the most spikes around the ceiling lamps; the ceiling is a smear in all three. `&tidy=1` (key T) clears much of the ceiling smear at two of the four views;
  `mode=clean` tears holes; `mode=honest` greys most of the picture. The viewer draws no haze of its own at default settings: the fog is the bundle's pieces.
- **X26** (`docs/research/LOG.md` "## X26"; lane `runs/investigate/19-clean-export/`; workflow run `wf_574f9e37-2ae`, task `wj2253wzn`, dies with the session): arms R1 (drop pieces never drawn in a training
  photo: 45.4 % of the 90,000-step bundle by its own evidence file), R2a / R2b (squeeze depth extent that every camera saw end-on). Order: known answers → gate on X24's A90 against its 150 held photos
  (within 0.10 dB, no photo worse by 0.5 dB) → independent review → bundles `owner_room4_all3_stock90k_r1` and `..._clean` BESIDE the others → the owner's four views shot as walked
  (`19-clean-export/sheets/owner_views_clean.png`). THEN, by me: LOOK and write what I see BEFORE any off-path number; the same filter on the leave4 fold's stock model scored off the path; links to the owner.
  If the session died: read `19-clean-export/HANDBACK.md`, `known/known.json`, `gate/gate.json`, `review/REVIEW.md`; `scripts/showcase.sh` is ONE queue job (`--priority high`, not small).
  Flat-surface census (measurement only): `19-clean-export/planes/planes.json`. Records pass on what was tried before: `runs/investigate/18-owner-views/levers_map.json`.
- **X23 record 2: NINE JOBS CANCELLED at 12:11** (eight pages + snap; page leave4 B0 ran alone; page all3 B0 is from 11:01) so that X26's render jobs do not overlap the all3 pages' frame-rate reads. Resubmit when
  X26's GPU work is done: `bash runs/investigate/13-viewer-parity/jobs/submit_rec2.sh shots`, then `snap`, then `score` when ten `shots/record2/*/*/shots.json` exist (`ORCH_NOTES.md`, last section).
  No viewer screenshots and no small GPU jobs while an all3 page runs.
- **X24 part B:** both trainings done (12:06:59); `x24_partb_score` (queue `20261115-170659-fed73f`) is queued at normal priority; then `bash runs/investigate/16-train-length/submit_x24.sh partb_known`,
  `partb_verdict`. X19b's low-priority jobs follow.


<!-- archived 2026-11-15 18:27Z by card-trim.py -->

## Current state (2026-11-15 11:39 — X25 CLOSED: no blank position in any showcase bundle (1,200 filmed frames and 1,197 midpoints each); the blank stretches belong to X24's two test models only; the 90,000-step showcase bundle is BUILT and was looked at in the viewer: a little crisper near the path, no better off it, so NO default advice before part B reads; record: `docs/research/LOG.md` "X25" (amendment 1, records 1 and 2, 4f9b4c7) and "X24 addendum"; NEXT = part B's verdict, then X23 record 2, then X19b)
- **Asked** (owner): loop ticks "see progress and continue it" (last at 11:33). Standing: "no limit, keep going dont stop".
- **X25** (`runs/investigate/17-blank-census/`; rule amended before any count, cd4cb2f): the first rule (neighbouring frames as the reference) failed its own known
  answers: this clip's consecutive frames differ by 18 to 21 dB in a sound model. New rule: three models at the SAME camera, plus the photo at filmed frames;
  it found 58 of 58 photo-truth blank cases on X24's models and misnamed no sound one. Census: BLANK 0 in `all3`, `all3_stock`, `all3_stock90k`; lowest filmed
  frame against its photo 25.2 / 25.3 / 27.2 dB. `all3` (the default) is about 3 dB under stock on frames 1258 to 1279 by BRIGHTNESS (looked at), not by geometry.
- **X24's blank stretches, corrected:** A30 is under 18 dB on 22 filmed frames in a row (1486 to 1507), A30b on 36 (401 to 436), trained frames included; A90 and
  the three showcase bundles on none: 2 of 4 thirty-thousand-step models. Cause by a deletion test with pictures: a cloud of a few thousand small pieces close to
  the camera path (silencing 3,083 of 844,027 pieces takes A30's stretch from 13.4 to 23.9 dB); large pieces play no part.
- **90,000-step showcase bundle:** `http://localhost:5391/?bundle=owner_room4_all3_stock90k` (1,060,406 pieces, beside the others). Viewer pictures at the four
  saved poses against `_stock` (`runs/investigate/16-train-length/viewer_pair90k/`, sent to the owner): `saved2` (near the path) a little crisper; `couch`, `p3`,
  `p4` (off the path) not better, `p3` hazier. The measured +1.56 dB (+1.1 dB on sound views) is for views ON the filmed path.
- **Queue now:** `x24_s90` (running since about 11:35) → `x24_s90s` → X23's nine pages + snap (ids `20261115-160639-*`) → X19b low (ids `20261115-132549-*`).
  Watchers (die with the session): `btgbjtf1s` part B (submits `submit_x24.sh partb_score`), `bz11v2166` X23 (submits `submit_rec2.sh score`), `bke8cfuc5` X19b.
- **Part B close** (`runs/investigate/16-train-length/`): `bash submit_x24.sh partb_score` if the watcher is gone, then `partb_known`, `partb_verdict`. A statement only
  if the off-path colour-fitted difference is under -0.5 dB with the interval's upper end under 0 (base stock seed 0). My prediction, written before the viewer
  pictures: s90 -0.15, s90s -0.2, no statement 0.75. Then tell the owner which bundle the numbers and the pictures favour; the default stays the owner's call.
- **X23 record 2 and X19b:** steps unchanged, in the 11:07 block below (X23: `score_record2/gates.json`, criterion (d) overlap check, `verdict.json`, LOOK and write
  criterion (e) before naming an arm, snap score, then `serve_lane.sh stop`; X19b: `submit_full_b.sh verdict`, the full-resolution job, pictures).
- **Candidate, not designed:** removing pieces that sit close to where a camera stood. X25's deletion test supports it; X24's held-out photos in those stretches are
  used up, so a design needs a distance rule fixed in advance and the benchmark folds as held-out data.
- **Unchanged:** the default bundle is the owner's call (links: `owner_room4_all3` default, `_stock`, `_range`, now `_stock90k`). Not merged: `rvv-imp-reset` d9ca802 ·
  `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` (1e37b7c) · `rvv-train-len` (2d734df). Kervyxa worker's database over quota since 14 Nov 06:15: the owner's
  decision, never touch the worker. This session is very long (the context-cost hook asks for a fresh one); this card and `LOG.md` carry everything.


<!-- archived 2026-11-15 17:53Z by card-trim.py -->

## Current state (2026-11-15 11:07 — X24 part A READ: LONGER HELPS, +1.56 dB at 90,000 steps on photos never trained on, and the 30,000-step models have blank-screen views the long ones do not; X20 stage 2 READ: no depth admitted, X20 ended; the 90,000-step showcase build and part B are QUEUED ahead of X23's nine remaining pages; record: `docs/research/LOG.md` "X24 part A result" (5c5a0db), "X20 stage 2 result" (f2df823), "X23" addendum 2 (4b872e5); NEXT = check the new bundle in the viewer when its watcher reports, then part B's verdict, then X23's score)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **X24 part A** (150 held photos, whole picture, full size): A30 33.06 dB · A30b (seed 1) 33.15 · A90 34.62 (+1.56 [+0.86, +2.65], SSIM +0.011, LPIPS -0.016) ·
  A90s 34.52 (+1.46). LONGER HELPS, winner A90. Per view: each 30,000-step model has a stretch of BLANK held-out views in a different place per seed (A30
  frames 1489 to 1505 down to 4.6 dB; A30b frames 401 to 433 down to 8.4 dB); the 90,000-step models have none (lowest 30.1 / 27.8). On the 142 sound views
  A90 is +1.11 dB. Pieces are not the lever (A90 +28 %, A90s -15 %, the same gain). Pictures looked at (`sheet/sheet.png`; the two worst views from the
  trainers' renders; both sent to the owner 11:10). Whether the two 30,000-step showcase bundles have blank stretches of their own is NOT measured yet.
- **Follow-ups queued 11:05** (normal priority, in this order after X23's page all3 B0, which was running): `make_all3_stock90k`
  (`runs/make/owner_room4/job_stock90k_showcase.sh`; bundle `owner_room4_all3_stock90k` BESIDE the others; watcher `buylr7em6`) → `x24_s90` → `x24_s90s`
  (part B; watcher `btgbjtf1s` then runs `submit_x24.sh partb_score`). When the bundle exists: open `http://localhost:5391/?bundle=owner_room4_all3_stock90k`
  with playwright (`.pq/pq-20261113-rvv/steps/viewer_check/shot.mjs`), same-pose pictures against `_stock` (tool of X19:
  `runs/investigate/12-recipe-fullsize/viewer_pair/`), LOOK, then give the owner the link; the default stays the owner's call. Part B close:
  `submit_x24.sh partb_known`, `partb_verdict`. To design before running: a count of blank views between filmed frames in the three showcase bundles.
- **X20: ENDED** by its kill criterion. Pre-screen (19 s): C0 42.8 % / 69.5 % within 2 % / 5 % of the oracle's depth, C1 29.8 / 55.0, C2 34.6 / 58.3,
  C3 30.5 / 56.9, against doors of 85.25 % or 68.40 % + 98.64 %; no held-out score was run. The real-pixel route is closed for this capture by the depth alone
  (`OFFPATH_CAUSES.md` section 6 item 3, section 8 item 2).
- **X23 record 2:** page all3 B0 ran first (11:01); the other nine pages + snap were re-queued behind the X24 follow-ups (ids `20261115-160639-*`;
  `runs/investigate/13-viewer-parity/ORCH_NOTES.md`, last two sections). Watcher `bz11v2166` submits `submit_rec2.sh score` when all ten
  `shots/record2/*/*/shots.json` exist and prints the gates' pass list. Then, in order: `score_record2/gates.json` (`fail` empty), the queue-record check
  for a job overlapping an all3 page (criterion (d)), `verdict.json`, LOOK at `sheet_<arm>.png` and write criterion (e) BEFORE naming an arm, the snap
  score in `snap2/`; record; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop` at the very end (lane server 5397, never 5391).
  My prediction: B0 against the gsplat render 35 dB, G 0.3 dB; PARITY HOLDS 0.40, neither 0.45, VIEWER LOSES 0.15.
- **X19b:** two more trainings done (stock and current, seed 1; stock seed 2 ran in a gap); the rest wait at low priority (watcher `bke8cfuc5`). Close:
  `submit_full_b.sh verdict`, the full-resolution job (`fullres_b/fullres_job_b.sh`), the driver on `runs/rvv/full2_fr`, pictures. Note for its reading: X24
  says 30,000-step models at full size are undertrained; X19b compares recipes at 30,000 steps by design.
- **Fast evaluator: on main** (bd28d33). **Kervyxa worker's database over quota since 14 Nov 06:15** (reported 08:53; not this project's doing; never touch the worker).
- **Unchanged:** the three viewer links; the default is the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) ·
  `viewer-parity` (1e37b7c) · `rvv-train-len` (2d734df).


<!-- archived 2026-11-15 16:40Z by card-trim.py -->

## Current state (2026-11-15 09:31 — X24 (training length) and X20 stage 2 (pre-screen) are QUEUED after their reviews and pre-data commits; X23's capture defect is explained and repaired (failed reads, not black renders), its independent review is running, the record is shot again only after an addendum; the fast evaluator is on main; X19b's block runs at low priority behind everything; record: `docs/research/LOG.md` "X24", "X20 stage 2", "X23" (bullet "Record run 1 is VOID"); NEXT = on each watcher: read, record, queue the next step)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **Queue order** (priority, then submission): X24 `x24_a30`, `x24_a90`, `x24_a90s`, `x24_a30b` (normal, 09:29) → `x20s2_prescreen1` (normal, 09:30) →
  `x24_score` (submitted by a watcher when the four are DONE) → X23's ten pages + snap → X19b's remaining jobs (low, ids `20261115-132549-*`). Small/high jobs of the X23 reviewer run beside.
- **X24** (note d3baef1; second review OK): watcher `btpcuf83j` submits the ONE scoring job when the four trainings are DONE and reports its end. Then:
  `bash runs/investigate/16-train-length/submit_x24.sh reading` (the label of record), `... sheet`, LOOK at `sheet/sheet.png`, record. LONGER HELPS → one more
  showcase bundle BESIDE the others (copy of `runs/make/owner_room4/job_stock_showcase.sh` with the winning arm's training; new bundle name) and part B;
  SMALL → part B (`partb_train`, `partb_score`, `partb_known`, `partb_verdict`); NOT THE LEVER → recorded. My prediction: A90 +0.6 dB, A90s +1.0, LONGER HELPS 0.60.
  Decided before data: part B against stock seed 0 alone; the scoring job runs even if the cap refuses it (recorded as an overrun).
- **X20 stage 2** (note acc5b84; lane reviews OK): watcher `bseysjteg` runs the note's step-2 checks when the pre-screen ends
  (`/tmp/claude-1000/-home-star-Projects-Afterframe/b48ccdfb-2ceb-4793-9871-f68def444acb/scratchpad/x20s2_step2.py <job id>`). Admitted candidate →
  `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh score`, then `verdict`, LOOK at `score1/pic_off_{5,12,20}.png`. None admitted (my prediction, 97 %) →
  X20 ends: record in `LOG.md` and `OFFPATH_CAUSES.md` section 8 item 2 with each candidate's strict within-2 % / 5 % against the doors.
- **X23:** cause shown by an on/off experiment (60 of 60 reads): the splat library's sort holds a pixel-pack buffer while it waits on the GPU; a `readPixels`
  in that window fails and returns zeros. The canvas was never black. Record 1 is void as a whole (stale sort order at its timing; its frame-rate reads failed
  too). Repair on branch `viewer-parity` 1e37b7c (test hooks only) + driver `scripts/parity_shots2.mjs`: 210 real poses, 0 black, 0 failed, 210 of 210 late
  reads identical. On screen after a camera jump: no black frames (0 of 720); the previous view's draw order shows for about 0.15 to 1.5 s.
  Independent review OK (`review/REVIEW_FIX.md`); addendum 2 committed 4b872e5 BEFORE any picture of record 2. **Record 2 goes in right after X24's score
  job is queued** (watcher `belyqt9ll` runs `submit_rec2.sh shots` and `snap` then; the first submission of 09:43 was cancelled while pending so that X24's
  score does not wait behind ten pages: `runs/investigate/13-viewer-parity/ORCH_NOTES.md`, last section). If the watcher is gone: submit both by hand once
  `x24_score` is in the queue. The same watcher submits
  `submit_rec2.sh score` when all ten `shots/record2/*/*/shots.json` exist and prints the gates' pass list. Then, in this order: `score_record2/gates.json`
  (`fail` empty), check the queue records for a small job overlapping an all3 page (criterion (d)), `verdict.json`, LOOK at `sheet_<arm>.png` and write
  criterion (e) BEFORE naming an arm, the snap score in `snap2/`; record; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop` at the very end
  (lane server 5397, never 5391). A page killed at its timeout: move its folder aside, log it, shoot that page once more (addendum 2).
  My prediction: B0 against the gsplat render 35 dB, G 0.3 dB; PARITY HOLDS 0.40, neither 0.45, VIEWER LOSES 0.15.
- **X19b:** route check passed (`known2c`: KNOWN ANSWERS PASS, 0 dB); the one-seed pair is NOT read. Watcher `bke8cfuc5` reports the end of the block; then
  `submit_full_b.sh verdict`, the full-resolution job (`fullres_b/fullres_job_b.sh`), the driver on `runs/rvv/full2_fr`, pictures.
- **Fast evaluator: on main** (bd28d33; `.pq/pq-20261113-rvv/steps/FAST.landed.md`): `SCORE_JOBS=2 REUSE_NULLS=<scored fold's score folder> tools/rvv_baseline.sh ...`.
- **LOOK, not this project's doing:** the Kervyxa production worker's database refuses every query ("exceeded the quota", Neon) since 2026-11-14 06:15 EST;
  the status script's "lower this project's load" line is about that. Reported to the owner 08:53; never touch the worker.
- **Unchanged:** the three viewer links; the default is the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) ·
  `viewer-parity` (1e37b7c) · `rvv-train-len` (2d734df).


<!-- archived 2026-11-15 16:09Z by card-trim.py -->

## Current state (2026-11-15 08:07 — X23 (viewer parity) record run 1 is VOID by its own gate: the browser capture wrote all-black pictures at 129 of 800 poses, no reading was printed; a fix-and-review workflow repairs the capture before the record is shot again; the fast path LANDED on main (bd28d33); X19b's 13 remaining jobs are queued at low priority since 08:25; X20 stage 2 and X24 still in preparation; record: `docs/research/LOG.md` "X23", bullet "Record run 1 is VOID" (ac5dc45); NEXT = read the capture fix's hand-back and review, write the addendum, shoot the record again)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **X23:** `score_record/gates.json` has `fail = ["KA4b"]`; the first read after a camera change is black at 19 to 86 poses per page on the real bundles (rare on the
  fixtures), and two black reads in a row were accepted. Cause not established (the hook renders and reads in one step, so the splat library drew nothing).
  Workflow `we1uhfgbm` (builder, then independent reviewer, both opus): `runs/investigate/13-viewer-parity/HANDBACK_FIX.md`, `review/REVIEW_FIX.md`. It may use
  browser-against-browser quantities only; it prepares per-page record jobs under 900 s (`submit_rec2.sh`, target `shots/record2/`) and does NOT shoot the record.
  When it returns OK: write the addendum into `LOG.md` (X23) BEFORE any shot of record: the cause, the repaired rule, the new gates, and what was already seen
  (the alignment gate printed PSNR(B0, R_ply) 32.7 to 34.6 dB at 13 on-path views). Then `submit_rec2.sh shots`, `snap`, `score`; gates, verdict, LOOK at the
  sheets, write criterion (e) before naming an arm; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop` at the very end (lane server 5397, pid 1857767; never 5391).
  It also answers for the owner whether the frames ON SCREEN go black after a camera jump.
- **Fast path: LANDED on main (08:51, bd28d33).** Proof: `cmp_rec2_fullA` JITTER (LPIPS leaves only, at most 1.8e-7), `cmp_fullA_fullB` EXACT; pre-merge items
  507935b; 331 tests passed on the merged tree; smokes and seals ok (`.pq/pq-20261113-rvv/steps/FAST.landed.md`). Use: `SCORE_JOBS=2 REUSE_NULLS=<scored fold's
  score folder> tools/rvv_baseline.sh ...` (off by default; any difference is a loud refusal, exit 5). Full fold: 806 s with two jobs, 594 s with nulls reused.
  The frozen evaluator of record still runs from the pin `.pq/wt/pin-eval-b` (bb660df).
- **LOOK, not this project's doing: the Kervyxa production worker's database refuses every query** ("Your account or project has exceeded the quota", Neon) since
  2026-11-14 06:15 EST, about 337 errors an hour; unit active, pid 5592, 0 restarts. The status script prints "lower this project's load first": the cause is the
  database quota, not load. Reported to the owner 08:51; never touch the worker.
- **X19b: the 13 remaining jobs are QUEUED at LOW priority since 08:25** (ids `20261115-132549-*`; the launcher's priority is now `${PRIO:-normal}`, a scheduling
  change only, noted in `runs/investigate/14-recipe-fullsize-b/ORCH_NOTES.md`): they fill the card, and any lane's normal or high job goes ahead of those not
  started. t1 was 495 s, 851,126 pieces, `verify/t1_ok.json` PASS. Watchers: `bngq46z0k` runs `submit_full_b.sh known2c` after the first scoring job;
  `bke8cfuc5` reports the end of the block. Close: `verdict`, the full-resolution job (`fullres_b/fullres_job_b.sh`), the driver on `runs/rvv/full2_fr`, pictures.
- **X20 stage 2** (workflow `wqlfif922`) and **X24** (workflow `wfpwss8uu`): as in the block below; X24's builder was PARTIAL at 07:54 (known-answer job), no review yet;
  stage 2 has C1 ready (plane fill poor), C2 inference done, the pre-screen tool in progress.
- **Unchanged:** the three viewer links (`?bundle=owner_room4_all3` default, `_stock`, `_range`); the default is the owner's call. Not merged: `rvv-imp-reset`
  d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` · `rvv-train-len`.


<!-- archived 2026-11-15 14:31Z by card-trim.py -->

## Current state (2026-11-15 07:04 — X20 stage 1 (depth curve) READ: gate OPEN; X21 READ: the footage ceiling holds on frames never trained on (+14.4 dB raw); X23 (viewer parity) is RUNNING in the queue; X20 stage 2 and X24 (training length at the showcase setting) are being prepared by workflows; X19b and the fast path are in their second reviews; record: `docs/research/LOG.md` "X20 stage 1 result", "X21 result", "X23"; NEXT = read X23 when its watcher reports, launch X19b once its second review says OK)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **X20 stage 1** (ce34835; leave4, X18's 25 off-path views, the oracle depth made wrong on purpose; 0.20 GPU-hours): real photo pixels keep +1.5 dB
  colour-fitted with a smooth depth error up to 2 % (+1.56 [+0.99, +2.13]) or the oracle on three quarters of the picture (+1.51 [+0.84, +2.14]); under the
  pass mark at half of the picture and at 4 %; pixel-level noise fails on the look. Pass profile: 85 % of pixels within 2 % of the oracle's depth, or 68 %
  within 2 % with 99 % within 5 %; on disk: 38 to 50 % within 2 %.
- **X21** (d9f05b5; all gates pass, three pictures looked at): every second frame of the left-out clip added, scored on its other frames: +14.4 dB raw /
  +12.0 colour-fitted on observed pixels [+10.3, +13.7]; the training-set premium is 0.24 to 0.34 dB; the old "+13.2" sentences in `OFFPATH_CAUSES.md` are
  replaced. **Side reading:** 100 more photos at a fixed 30,000 steps cost 0.58 dB [0.44, 0.74] on the other clips' filmed path. The showcase builds have
  1,200 photos at 30,000 steps (25 passes per photo; folds 87) and training length was never varied: that is X24.
- **X23 viewer parity** (note 351843b, second review OK): jobs `v1_rec_refs`, `v1_rec_shots`, `v1_rec_snap` queued 07:01; a watcher queues `v1_rec_score`
  when refs and shots are done. Then: `runs/investigate/13-viewer-parity/score_record/gates.json` (`fail` must be empty), `verdict.json`, LOOK at
  `sheet_<arm>.png` and write criterion (e) BEFORE naming an arm, `snap/score_record.json`; record; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop`
  (lane server on 5397, node pid 1857767; never 5391). An arm becomes the default only on the owner's word.
- **X20 stage 2** (workflow `wqlfif922`, `runs/investigate/15-depth-stage2/`; fixed before data in the workflow's brief): candidates C0 (the fold model's own
  depth at its training cameras, median vote), C1 (stereo cleaned + planes), C2 (stereo + posed MapAnything), C3 (C1 then C0); pre-screen at the 25 off-path
  cameras, depth only, missing = not within: door 1 within-2 % >= 0.8525; door 2 within-2 % >= 0.6840 AND within-5 % >= 0.9864 (door 2 widens the stage-1
  note's sentence; the note says so); only admitted candidates are scored. When it ends: read hand-backs and reviews, add my prediction, commit
  `PREDATA_NOTE.md`, `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh prescreen`, then `score`. Owner's figure: `runs/investigate/13-depth/figure/x20_curve.png`.
- **X24 training length** (workflow `wfpwss8uu`, `runs/investigate/16-train-length/`; design fixed in the brief): stock, full size, 1,050 of the 1,200 photos
  (every 8th held out), arms 30,000 steps, 90,000 same schedule, 90,000 with the schedule stretched x3 (new flag on branch `rvv-train-len`, worktree
  `.pq/wt/train-len`, not merged), a second seed of 30,000. LONGER HELPS = +0.5 dB whole-picture PSNR on the 150 held-out frames, interval above 0, more
  than twice the seed pair, LPIPS and SSIM not worse; NOT THE LEVER = both under +0.2. Then one more showcase bundle BESIDE the others; part B (fold
  leave4, frozen evaluator) reads what longer training does off the path. When it ends: add my prediction, commit the note, `submit_x24.sh a30`, `a90`, `a90s`, `a30b`.
- **X19b** (workflow `wozb3kxjp`; fix round done 06:45, second review running): once OK: add my prediction, commit `runs/investigate/14-recipe-fullsize-b/PREDATA_NOTE.md`
  into `LOG.md`, `bash runs/investigate/14-recipe-fullsize-b/submit_full_b.sh t1`, check it, then `rest`; close with `known2c`, `verdict`, the
  full-resolution score. Its photo-set check failed by its letter on 1 of 48 frames (0.1013 against 0.1 px); the set was accepted on a second tool's
  reading (0.036 px): a decision, not a pass. If X24's note is ready before `rest` is submitted, queue X24's trainings first (they are shorter).
- **Fast path** (workflow `w1gj2ners`, branch `rvv-eval-fast`): second fix round; then the full-fold proof job from `RD/steps/FAST.fix.handback.md`; merge only after it.
- **Unchanged:** both showcase bundles are in the viewer (`?bundle=owner_room4_all3` the default, `?bundle=owner_room4_all3_stock`, and the range band
  `?bundle=owner_room4_all3_range`); the default is the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `rvv-eval-fast` · `viewer-parity`.


<!-- archived 2026-11-15 13:07Z by card-trim.py -->

## Current state (2026-11-15 06:40 — X19 is CLOSED: MIXED by the readings fixed before data; BOTH showcase bundles are in the viewer and the default is the owner's call; two defects of the run were found and recorded before its verdict was read; X20 and X21 run in the queue, X22 closed on its CPU gate, X19b and the viewer-parity check are being prepared; record: `docs/research/LOG.md` "X19" to "X22"; NEXT = read X20 and X21, then commit and launch X19b and the viewer-parity run once their reviews say OK)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; about 04:20 "have we learned anything?"; the hourly loop "see progress and continue it".
- **X19 result** (current recipe minus stock, full-size models, three folds; known answers at 0 dB): off the path +0.25 dB [+0.01, +0.50] on three seeds
  of leave4 (inside twice the seed noise of 0.30; +0.37 and +0.06 on the other folds, intervals through 0); on the filmed path -0.66 dB [-0.85, -0.50] on
  leave4, -0.31 and -0.45 at FULL RESOLUTION (-0.37 / -0.15 / -0.24 through the evaluator's x2 route). Driver: "underpowered: no difference"; RVV not
  larger. Six pictures looked at: no visible off-path difference; the on-path one is too small to see at reduced size.
- **Links for the owner:** `http://localhost:5391/?bundle=owner_room4_all3` (current recipe, unchanged default) · `http://localhost:5391/?bundle=owner_room4_all3_stock`
  (stock, built 06:35, 860,059 pieces). Same-pose pictures: `runs/investigate/12-recipe-fullsize/viewer_pair/pair_all3_vs_stock/pairs_a.png`, `pairs_b.png`
  (near the path alike; pulled back, the recipe shows smooth veils and stock more structure with more streaks). The default changes only on the owner's word.
- **Two defects of X19, both logged before the verdict** (5c8eff6, c5b5d70): (1) the x2 route scores full-size models against benchmark-size photos that
  are not rescalings of the full-size ones: a ceiling near 35 to 36 dB on the path, about half of an on-path difference printed; a reviewed
  full-resolution scorer (`runs/investigate/12-recipe-fullsize/fullres/`, root `runs/rvv/full1_fr`) gives the figures above. (2) The fold trainings combined
  a fold scene with the full-size photo folder: their camera is 0.157 % and half a pixel off (the showcase builds are NOT affected). X19b repeats the
  run with the photo set rebuilt at exactly twice the benchmark camera (`runs/investigate/14-recipe-fullsize-b/`).
- **Design panel** (five proposals, three judges; `runs/investigate/13-next/proposals/`): viewer parity 22.5 of 30, depth sensitivity curve 19.5,
  surface-aligned splats 17, public-scene benchmark 9.5, moving-scene lane 8. Started: **X20** depth curve (note b841e98, job `x20_full1` queued 06:34)
  · **X21** the "+13.2 dB with the left-out clip" headline restated on frames not trained on (note 47c0dbd, training queued 06:34) · **X22** shingle
  gate: FAILED on the CPU, the surface-aligned training is not run (278f06e) · viewer parity + a second bundle link with the measured range
  (`runs/investigate/13-viewer-parity/`, branch `viewer-parity` in `.pq/wt/viewer-parity`; its note is in a fix round).
- **Running in this session** (they die with it; their files stay): workflows `wu3wguoyu` (lanes), `wozb3kxjp` (X19b preparation), `w1gj2ners`
  (fast-path fixes on `rvv-eval-fast`, hand-backs `RD/steps/FAST.fix.handback.md`, `FAST.review2.md`; no merge); watchers that run the declared
  readings when the jobs end (X20: `bash runs/investigate/13-depth/scripts/submit_curve.sh verdict`; X21: `cd runs/investigate/13-next/ceiling && bash
  scripts/submit.sh score`, then `reading`).
- **To do, in order:** (1) X20: verdict, look at `job_full1/pic_off_{5,12,20}.png`, record. (2) X21: reading, look at two renders, restate the headline
  in `OFFPATH_CAUSES.md`. (3) X19b: read `runs/investigate/14-recipe-fullsize-b/HANDBACK.md` and its review, commit `PREDATA_NOTE.md` to the log,
  launch. (4) Viewer parity: the same with `runs/investigate/13-viewer-parity/`. (5) Fast path: full-fold proof job from its hand-back, merge only after it.
- **GPU:** X19 used 4 h 18 min of queue time for its job list plus 39 min (full-resolution score) and about 10 min (showcase); the owner's viewer on
  port 5391 was read, never restarted. Orchestrator notes: `runs/investigate/12-recipe-fullsize/ORCH_NOTES.md`.
- **Not merged (unchanged):** `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (a pilot, never to be merged) · `rvv-eval-fast` (14cdba9 plus tonight's fix commits) · new `viewer-parity`.

## Current state (2026-11-15 04:35 — X19: nine of ten trainings done, the tenth and then the scoring of record follow (end about 06:10); a DEFECT of the full-size scoring route was found BEFORE any score of record: a perfect full-size model reads only about 35 dB on the path through `x2`; a full-resolution on-path scorer and two more lanes are being built by workflows; record: `docs/research/LOG.md` "X19", last bullet (5c8eff6); NEXT = when scoring is done: `submit_full.sh verdict`, then the full-resolution score, both read by the same driver)
- **Asked** (owner, about 04:15 and 04:20): "no limit, keep going dont stop" and "have we learned anything?".
- **Pointer** (leave4, seed 0, route-check root; one seed, NOT a verdict): recipe minus stock +0.57 dB off the path, -0.38 dB on it, -0.72 dB at gap views
  (`runs/investigate/12-recipe-fullsize/pointer_full1c/pointer.py`). The note forbids stopping on this pair, not reading it; all jobs run on.
- **Defect:** the full-size photo reduced 2 x 2 reads 34.9 dB against the benchmark-size photo of the same frame (11 on-path views; an offset of one
  full-size pixel explains part: 34.3 to 36.4 dB on 6 photos). Both full-size arms read 2.4 to 2.7 dB below their benchmark-size counterparts on the
  path, so on-path differences at full size are compressed (0.38 dB printed, about 1 dB if the errors add). `runs/investigate/12-recipe-fullsize/route_ceiling/`.
- **Declared before any full-resolution score** (5c8eff6): the readings stay by the letter; a supplementary on-path score at full resolution (root
  `runs/rvv/full1_fr`, same driver, same rule, known answers K1 to K3); the stock showcase is built in every case, as a second bundle.
- **Running (workflows of this session; they die with it, their files stay):** `w9946l1ag` full-resolution scorer + photo-offset measurement +
  independent review (`runs/investigate/12-recipe-fullsize/fullres/HANDBACK.md`, `route_ceiling/OFFSET.md`) · `weduuotch` design panel for the next
  experiments (`runs/investigate/13-next/proposals/`) · `w1gj2ners` fast-path fixes on `rvv-eval-fast` + re-review (`RD/steps/FAST.fix.handback.md`; no merge).
- **To close X19:** the steps of the block below, plus: after `verdict`, submit the full-resolution job (line in `fullres/HANDBACK.md`, only if its
  review says OK), run the driver on `runs/rvv/full1_fr`, report both readings side by side; submit the showcase build; pictures; records.


<!-- archived 2026-11-15 11:55Z by card-trim.py -->

## Current state (2026-11-15 01:39 — X19 is LAUNCHED and runs detached in the GPU queue: current recipe against stock at FULL size (1914 x 1074) on the three folds, 10 trainings + 4 scoring jobs, expected end about 06:40 (re-projected 02:21); NO full-size score is read yet; route-check known answers PASS at 0 dB; record: `docs/research/LOG.md` "X19" (pre-data note 4929e83); NEXT = close it by the readings fixed there: `bash runs/investigate/12-recipe-fullsize/submit_full.sh status`, then `known1c`, then `verdict`)
- **Asked** (owner, 15 November about 01:00, after the X18 report): "i want you to continue, dont stop" plus an hourly loop in the session (cron `7 * * * *`, "see
  progress and continue it"; it dies with the session, the queue does not).
- **Design, fixed before data** (4929e83): `stock` = `train_gsplat`; `cur` = `train_a2 --thin 1.0 --needle 1.0 --depth-inv <the fold's clean depth>`; code pinned
  at 2063dc2, 30,000 steps, photos `runs/make/owner_room4/prepared_full/images`; leave4 seeds 0, 1, 2, leave2 and leave3 seed 0. Scoring: frozen evaluator
  bb660df, arm form `NAME=RUN,x2`, known-answer arms `bstock` and `bcur` in every scoring job; verdict by X15's driver.
- **Readings for the default:** "stock confirmed" = the driver does not label the current recipe better or ahead AND the on-path guard fails on all three
  folds · "recipe holds" = better or ahead on leave4 AND on-path loss at most 0.5 dB on every fold · anything else "mixed". No early stop. The default
  changes only on the owner's word.
- **State at 01:39:** first training (stock, leave4, seed 0) done: 578 s, 3.76 GiB, 862,422 pieces, trained size confirmed by the evaluator's own checks.
  Second training running; 12 jobs pending in order (route-check scoring `full1c` third in line, the three scoring jobs of record `full1` last).
- **To close** (`runs/investigate/12-recipe-fullsize/`: `submit_full.sh`, `LEDGER.md`, `HANDBACK.md`): (1) when `score full1c leave4` is done:
  `bash submit_full.sh known1c` (stored figures must come back to 0.01 dB; if not, cancel my PENDING jobs and record the cause). (2) when the three `full1`
  scoring jobs are done: `bash submit_full.sh verdict`, read by the readings above, look at renders, record in `LOG.md`, `OFFPATH_CAUSES.md` section 8
  item 4, `PROGRAM.md` item 4. (3) on "stock confirmed" or "mixed": submit the prepared showcase build (below), check both bundles in the viewer.
- **Prepared, NOT submitted:** `runs/make/owner_room4/job_stock_showcase.sh` (all 1,200 photos with the stock recipe, linked as `owner_room4_all3_stock`
  BESIDE `owner_room4_all3`; `CHECK=1 bash …` passes; submit line: `.venv/bin/python -I tools/gpuq.py submit --name x19_showcase_stock --cwd
  /home/star/Projects/Afterframe --timeout 3600 --priority normal -- bash runs/make/owner_room4/job_stock_showcase.sh`) ·
  `runs/investigate/12-recipe-fullsize/viewer_pair/shot_pair.mjs` (the same poses on two bundles; tried on `owner_room4_all3`, both pictures looked at).
- **GPU:** the card is shared with the owner's own programs and jobs run about 1.5 times slower; cap restated before any score (02:34, `LOG.md`): the
  fixed job list and 9 hours of queue time (was 6); about 1.2 hours used at 02:34; owner's viewer on port 5391 untouched.
- **Not merged (unchanged):** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9 · `rvv-pilot-reset` 6506cb1 (a pilot, never to be merged).
- **Next (take 1):** (1) Close X19 as above: the one step here that can change what the viewer shows. (2) Only with a new design written first, and a
  measurement only: real pixels that keep the splat's own depth and take stereo where both agree (X18 caps it at about +0.5 dB colour-fitted on the
  stereo pixels). (3) The owner's scribble clip + couch arc, if filmed.


<!-- archived 2026-11-15 11:42Z by card-trim.py -->

## Current state (2026-11-15 00:25 — real pixels through the stereo maps are MEASURED against held-out photos (X18): IN BETWEEN by the rule fixed before data: +0.21 dB colour-fitted [-0.42, +0.79] and -0.59 raw off the path, 2 dB BELOW the model on it; no render path follows; record: `docs/research/LOG.md` "X18"; NEXT = recipe against stock at full size, in a FRESH session)
- **Asked** (owner, 14 November about 22:36, after the X14 report): "Do what u would do" = the recommended reprojection test. Design committed before the tool
  existed (d044e98), two amendments before any score (503be71, e0992fe), launch note (824cab5), then one scored run and the result.
- **By the rule** (leave4, 25 off-path + 11 on-path views, lane scorer, model seed 0): stereo with the model's depth elsewhere +0.207 dB colour-fitted
  [-0.424, +0.792], raw -0.589, on 87 % of the picture, LPIPS 0.499 against the model's 0.452, on-path -1.99 dB. Stereo with single-photo depth elsewhere
  -0.030 / -0.725, on-path -3.12. The same run reproduces the oracle's +2.047 / +0.560 and the splat's own depth at +0.110 / -0.514 exactly. None of
  2,000 resamplings reaches +1 dB. Not DEAD by the letter (the first arm is above 0).
- **What it means:** off the path stereo carries real pixels no better than the splat's own depth does (+0.10 dB [-0.34, +0.60] between them); on the
  path it is 4.2 dB worse. Where the carried depth is within 2 % of the oracle's (43 % of the claimed pixels) the gain is +1.20 dB colour-fitted: the
  route is open only for a depth that is right on most of the picture, and none on disk is.
- **Found on the way** (training cameras and synthetic scenes, before any score): the tool's known answers stopped the first form twice. The 13 November
  "front surface" rule reads the near tail of a merged cloud (worth 1.3 dB off the path and 4 dB on it); a median vote of the 96 nearest photos replaced
  it. Asking 5 video frames to agree kept 92 % of the values: neighbours share their errors. Three of my first known answers tested the method, not the tool.
- **Files** (`runs/investigate/11-stereo-reproj/`, git-ignored): `scripts/realpixel_stereo.py`, `stereo_lib.py` (`confirm_stereo`, `MedianSurface`),
  `verdict.py`, `test_synthetic.py` · `job_full1/realpixel.json`, `pic_off_{5,12,20}.png` (5 and 20 looked at) · `verdict_full1/verdict.json` ·
  `review/REVIEW.md` (independent review: OK) · `HANDBACK.md`, `HARVEST.md`.
- **GPU:** 851 s for the lane (cap 900). Queue idle, nothing of mine on the card, owner's viewer on port 5391 untouched (checked 00:25). The owner's own
  program was on the card during the run.
- **Not merged (unchanged):** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9 · `rvv-pilot-reset` 6506cb1 (a pilot, never to be merged).
- **Next (take 1), in a fresh session:** (1) Recipe against stock at full size on the three folds, then the owner decides the default (stock is 0.63 to
  0.74 dB better on the filmed path and not worse off it): the one step here that changes what the viewer shows. (2) Only with a new design written
  first, and a measurement only: real pixels that keep the splat's own depth and take stereo where both agree; today's evidence caps it at about +0.5 dB
  colour-fitted on the stereo pixels. (3) The owner's scribble clip + couch arc, if filmed.


<!-- archived 2026-11-15 09:36Z by card-trim.py -->

## Current state (2026-11-14 21:17 — the stereo-depth adequacy check is RUN: IN BETWEEN by the rule fixed before data (stereo has a value on 47.4 % of the picture and is 2.60 % off the reference; bar 2 %; single-photo maps 2.95 %); record: `docs/research/LOG.md` "X14 run"; NEXT = the owner's call on ONE new measurement the rule does not call for: real pixels through these stereo maps, scored against held-out photos)
- **Asked** (owner, about 20:00): "Run the stereo-depth adequacy check from footage already on disk". Job `mvs_pm_leave4` (queue id
  `20261115-010651-9733c8`): COLMAP 4.2.1 patch-match on the 344 training photos of fold leave4, 640 wide: exit 0, 344 of 344 maps, **2,978 GPU-s**.
  Pre-data note, amendment and result were committed in that order (30641ca, 08a7440, 10689b4), then the challenge.
- **By the rule:** coverage 0.4736 (bar 0.40), pooled median error 2.603 % (bar 2 %; single-photo maps 2.949 %, read again in the same run):
  neither ADEQUATE nor DEAD. A second measurement by an agent that never saw the prepared scripts: equal to five digits.
- **Found before any stereo figure was read:** the prepared scorer counted errors of 200 % or more twice (two reviewers, independently). One
  line corrected and recorded first; as prepared it reads 2.608 %, the same verdict.
- **What three skeptics left standing:** robustly not ADEQUATE (no draw of 2,000 block resamplings at or under 2 %). At 327,764 sparse-point
  pairs stereo is 0.90 % off, the rule's reference 1.55 %, single-photo 4.11 %: at textured pixels it is the most accurate depth on disk. It
  has NO value on flat surfaces (coverage 2 % in the flattest tenth of pixels, 79 % in the most textured), and 17 % of its own pixels are more
  than 10 % off the reference, mostly at the fringes of its holes. On the same pixels single-photo reads 2.72 %: stereo's lead there is 0.12
  points [-0.27, +0.02].
- **Withdrawn:** my first reading "the 2 % bar measured mostly the reference". Stereo against the reference is 1.45 % at sparse-point pixels
  and 4.11 % more than 20 pixels from any; nothing on disk says whose error that is.
- **Files** (under `runs/investigate/8-mvs/`, git-ignored): maps `workspace/stereo/depth_maps/` · `out/mvs_inv.npz`, `out/hybrid_inv.npz`,
  `out/adequacy.json` · check tools `verify/s1_remeasure`, `verify/s3_sparse`, `verify/s5_sheet` (sheets looked at:
  `verify/s5_sheet/geometric/sheet_1.png`, `sheet_2.png`) · skeptics `verify/redteam/` · re-run everything: `verify/run_all_after_job.sh`.
- **GPU:** queue idle, no job of mine running, owner's viewer on port 5391 untouched (checked 21:16).
- **Outside this project:** `kervyxa-verifier-worker` still logs "exceeded the quota" from its database (56 such lines in 10 minutes at 20:04);
  only its journal was read, nothing was touched.
- **Not merged (unchanged):** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9 · `rvv-pilot-reset` 6506cb1 (a pilot, never to be merged).
- **Next (take 1), in a fresh session:** (1) The owner's call, a NEW step the rule does not call for: real pixels through the stereo maps on
  leave4, scored against held-out photos with the lane scorer behind the oracle figure (model 20.06 dB, oracle depth 22.11 dB colour-fitted;
  `runs/investigate/4-alternatives/`); arms: stereo + the model's depth elsewhere, stereo + single-photo elsewhere; bar as in
  `docs/research/OFFPATH_CAUSES.md` section 8 item 2 (+1 dB off-path, raw and colour-fitted of one sign); design before data; no new stereo
  job. It is a measurement: nothing changes in the viewer until a new render path exists. (2) Recipe against stock at full size on the three
  folds, then the owner decides the default (stock is 0.63 to 0.74 dB better on the filmed path). (3) The owner's scribble clip + couch arc, if filmed.


<!-- archived 2026-11-15 06:44Z by card-trim.py -->

## Current state (2026-11-14 19:30 — RUN pq-20261114-guess is CLOSED: the labelled guess layer is built, measured and merged (main 6ebc94b + docs); close-out at the top of `docs/research/GUESS_LAYER.md`; the loop is stopped; NEXT = the faithful program, in a FRESH session: `docs/research/PROGRAM.md` "Next experiments")
- **What exists for the owner:** the guess layer in the viewer (`&guess=owner_room4_guess_taught`, keys G / X; every AI-made pixel marked magenta, the share
  printed) · repaint on rest (`bash tools/guess_repaint.sh start`, `&repaint=1`, key R; shown only where the faithful model has no say, and near the filmed
  path only if it changes the picture by at least 7.77 of 255) · the teach tool for views saved with key P (`tools/guess_teach.sh`; three lines in
  `docs/research/GUESS_LAYER.md` section 7). Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"): never in the faithful bundle,
  tables, verdict or RVV. Research-only licence: nothing of it can ship.
- **What the photos say** (fold leave4, held-out views, against the plain model): guess model +0.36 dB colour-fitted [+0.19, +0.46], raw +0.05; repaint on
  rest +0.78 dB colour-fitted [+0.43, +1.12], raw +0.12; a guess helps when made for the view being looked at, not when made blind in advance; no form is
  closer in raw colour by more than 0.12 dB; the gate +0.245 dB [+0.051, +0.640] on views with reliability 0.
- **Failed or abandoned:** blind route models (G5) · repair with more photo steps (G7) · the first repaint rule (blend by reliability, 0.39 dB worse
  beside the path). **Not done:** G8 "a rule in space" · the gate on a taught model against photos (about 400 GPU-s) · a second room.
- **GPU:** 8,922 s of the run's 10,800 used. Queue idle, no Python process on the card, no test server of mine running, owner's viewer on port 5391 (checked 19:27).
- **Link (couch view, taught guess):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9 · `rvv-pilot-reset` 6506cb1 (a pilot, never to be merged). Worktrees of merged branches remain under `.pq/wt/`.
- **Outside this project, seen in the status script all day:** `kervyxa-verifier-worker` logs "Your account or project has exceeded the quota" from its
  database (167 such lines in 30 minutes at 18:47); the unit is active; only its journal was read, nothing was touched.
- **Next (take 1), in a fresh session:** (1) From footage on disk: the stereo-depth adequacy check (`runs/investigate/8-mvs/`, about 35 GPU-minutes, rule
  fixed; `docs/research/OFFPATH_CAUSES.md` section 8), a measurement that gates the real-pixel hybrid renderer. (2) The owner's scribble clip + couch arc,
  if filmed: measures the reliable volume directly. (3) Recipe against stock at full size on the three folds, then the owner decides the default.


<!-- archived 2026-11-15 05:26Z by card-trim.py -->

## Current state (2026-11-14 19:27 — RUN pq-20261114-guess: G2e is DONE and the repaint gate is MERGED with a stated domain (main 6ebc94b + the docs / card commit): with `&repaint=1` a repaint of a resting view is shown only if it changes the picture by at least 7.77 of 255, and the gate acts only near the filmed path (kappa <= 0.373) in a window at least 1280 wide; NEXT = the close-out of the guess run, in a FRESH session; START HERE: `docs/research/GUESS_LAYER.md` section 4e and section 0)
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each to a number plus
  pictures looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G2e (19:12 to 19:27).** Design and rule 19:12, before any reading: the gate's domain (kappa <= 0.373 AND drawing buffer at least 1.25 times the
  service's work size) and a confirmation judged on DECISIONS at window sizes not measured before. One service session, 134 GPU-s, both bundles, 17
  stations: 1600 wide D1 15 of 15, D2 6 of 6, D3 34 of 34; 3840 wide 15 of 15, 6 of 6, 33 of 34 (the one change of side lies outside the domain).
  Rule held -> implemented by a Sonnet executor (browser check 10 of 21 before, 21 of 21 after), independent review MERGE
  (`.pq/pq-20261114-guess/steps/REVIEW_G2E.md`), merge protocol, **21 of 21 on the live viewer**, screenshot looked at
  (`.pq/pq-20261114-guess/steps/G2E_scratch/live_near.png`).
- **Limits to say with the gate:** a small gain on one fold (+0.245 dB [+0.051, +0.640], mostly 24 views in gaps of the filmed path); the line is a
  conversion with residual SD 0.50; 3840 wide reads about 0.3 high (highest reading of a view the gate exists for: 7.33, line 7.77); never tested
  against photos on a model taught on repaints; the kappa scope is post hoc with respect to G2c.
- **Viewer switches:** `&repaint=1` (gate on inside its domain) · `&repaint_min=X` moves the line, 0 = every repaint shown · `&repaint=band` = the first
  rule, no gate. `repaint.state().gate` says which case the last answer was.
- **GPU:** 8,922 s of the run's 10,800 used. Queue idle, repaint service stopped, my test servers stopped by PID, owner's viewer on port 5391 (checked 19:26).
- **Link (couch view, taught guess; add `&repaint=1` and `bash tools/guess_repaint.sh start` for repaint on rest; the couch view lies outside the gate's domain, so its repaint is shown):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9. Worktree `.pq/wt/guess-repaint-gate` remains (its branch is merged).
- **Next (take 1):** (1) Close-out of the guess run, in a fresh session (this one is large): one page that says what the guess layer is, what is
  merged (G1 model and marking, G2 repaint on rest with the r = 0 rule and the gate, G6 teach tool), what was measured against photos, what failed
  (G5 blind routes, G7 repair), what was NOT done (G8 "a rule in space"; the gate on a taught model against photos); wiki; the owner's
  how-to in three commands. (2) Then back to the faithful program: `docs/research/PROGRAM.md` "Next experiments" 1 to 4.


<!-- archived 2026-11-15 02:18Z by card-trim.py -->

## Current state (2026-11-14 19:08 — RUN pq-20261114-guess: G2d is MEASURED; the gate's line in the browser's units is 7.77 and the conversion is tight, but the reading is 0.54 higher in a 1024-wide window, which broke the bound set in advance: the gate is STILL NOT merged; the viewer on main is unchanged; NEXT = one confirmation judged on decisions, then merge with a stated domain or drop, then close-out; START HERE: `docs/research/GUESS_LAYER.md` section 4d, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G2d")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each to a number plus
  pictures looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G2d (18:56 to 19:08; main = b88400d + the docs / card commit; NO tracked code changed).** Question: what browser reading is the fold's line 6.791,
  and does it depend on the window? Design, rule and a scope amendment (the gate may withhold only where kappa <= 0.373, the fold's tested range; the
  couch view, 0.697, lies beyond) at 18:56, before any value. One real-service session, 178 GPU-s, the batch side from stored files.
  **Service = batch tool exactly** (0.00000 apart at six stored renders; the fold's 40 pictures -0.0031). **Browser against stored value**, 56 pairs at G6's
  check stations on the start and the taught bundle: +0.931 on average (SD 0.516; start +0.942, taught +0.920), w = 0.557 + 1.063 b, residual SD 0.503:
  **line 7.77**, 55 of 56 pairs on the same side. **Window size** (11 stations, against 1280 wide): 1920 -0.052, 2560 +0.102, **1024 +0.539**
  (bound 0.30): step 4 fails -> NOT merged by the pre-set rule. Post hoc: no station changes side of the line at any size; inside the gate's
  scope the offset is +0.72 (a line fitted there alone: 7.42), beyond it +1.55. Pictures looked at
  (`runs/guess/owner_room4/g2d_calib/sheet_crops.png`): the same view, softer and a little brighter in the browser.
- **Gate branch unchanged:** `guess-repaint-gate` 3cf703f (line 6.79 in batch units, no scope by kappa yet). To merge it needs: line 7.77, the kappa scope,
  the window domain, the review's two small notes (`.pq/pq-20261114-guess/steps/REVIEW_G2C.md`), tsc, the stand-in browser check, a review, the merge protocol.
- **Tools of this step** (all under `.pq/pq-20261114-guess/`): `bin/g2d_prep.py` (station pose texts, camera check) · `bin/g2d_post.py` (stored pictures
  to the service) · `steps/G2D_scratch/calib_probe.mjs` (browser at stations; saves the posted picture and the answer) · `bin/g2d_run.sh` · `bin/g2d_fit.py`.
- **GPU:** 8,788 s of the run's 10,800 used. Queue idle, repaint service stopped, branch viewer (5464) stopped by PID, owner's viewer on port 5391 (checked 19:05).
- **Link (couch view, taught guess; add `&repaint=1` and `bash tools/guess_repaint.sh start` for repaint on rest):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `guess-repaint-gate` 3cf703f (worktree `.pq/wt/guess-repaint-gate`) · `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9.
- **Next (take 1):** (1) The gate's last step. Design BEFORE data: domain = kappa <= 0.373 AND drawing buffer at least 1.25 times the work size (outside
  it: today's rule); line 7.77; confirmation on readings not yet taken: taught bundle, window sizes not yet measured (for example 1440 x 810,
  1600 x 900, 3840 x 2160; 1100 x 619 and 800 x 450 as outside-domain controls), the stations not used in part S; judged on DECISIONS: the side of the
  line equals the side at 1280 x 720 and every station at or below 5.02 (stored value) stays below the line; about 170 GPU-s of 2,012 left. Pass ->
  implement on the branch, review, merge protocol, live check. Fail -> the gate is dropped (branch kept, documented). (2) Close-out: wiki, unmerged
  branches listed, G8 "a rule in space" named as not done.


<!-- archived 2026-11-15 00:28Z by card-trim.py -->

## Current state (2026-11-14 18:45 — RUN pq-20261114-guess: G2c is MEASURED; the gate that reads the picture is BUILT ON A BRANCH and NOT merged (on the fold it beats today's rule by 0.25 dB, but the browser reads about 1.7 of 255 higher than the batch route its line was fitted on); the viewer on main is unchanged; NEXT = put the line in the browser's units, then merge or drop; START HERE: `docs/research/GUESS_LAYER.md` section 4c, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G2c")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each to a number plus
  pictures looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G2c (18:20 to 18:45; main = a484ed8 + the docs / card commit; NO tracked code changed on main).** Question: is there a quantity the viewer can compute
  without a photo that says where the repaint helps? Design, rule and one amendment 18:20 to 18:21, before any value; fold leave4, the 199 test views with
  r = 0 (175 off-path, 24 gap), files on disk, no GPU. Quantity: mean |P - G|, how much the repaint changes the guess picture, of 255. It separates the
  views where the repaint is closer to the photo (area under the curve 0.943; kappa 0.608; gap views 4.29 to 5.02, off-path 4.96 to 12.52). Gate fitted
  on the other time blocks, against today's rule: **+0.245 dB [+0.051, +0.640]** raw, +0.014 colour-fitted, LPIPS -0.0000; against "never repaint"
  +0.340 dB [+0.076, +0.595] colour-fitted; oracle ceiling +0.266. Rule fired: "show the repaint only if it changes the picture by at least 6.79".
  Narrow: nearly all of it is the 24 gap views (repaint 1.485 dB worse than a 28.32 dB guess picture); on the 175 off-path views alone
  +0.075 dB [-0.002, +0.229] raw and -0.074 colour-fitted. Pictures looked at (`runs/guess/owner_room4/g2c_gate/sheet_gate.jpg`): lowest change = four
  like pictures; highest = a smear against a clean room that is not this room. Independent review (`.pq/pq-20261114-guess/steps/REVIEW_G2C.md`):
  numbers reproduced, harsher split +0.239 dB [+0.042, +0.644], PASS-WITH-FIXES.
- **Gate on a branch, NOT merged:** `guess-repaint-gate` 3cf703f (`viewer/src/guess.ts`; `&repaint_min=X`, 0 = no gate; readout "AI repaint not shown: it
  would change this picture by only X of 255"). Browser check `.pq/pq-20261114-guess/steps/G2C_scratch/t_g2c.mjs`: 6 of 20 before, 20 of 20 on the
  branch. Real service (71 GPU-s, predictions first): start bundle at the couch view 12.12 -> shown; taught bundle there 6.48 -> withheld; beside
  frame_00440 5.47 and 5.75 -> withheld.
- **Why not merged:** (1) the browser reads +1.70 and +1.74 of 255 against the batch route at the same pose and model (10.42 and 4.74 in G6); the line
  6.79 is in batch units, and in the browser the gap views it exists for would stay below it by less than 0.1 at the top of their range (still withheld, with no margin left). Likely cause, read from the code, not
  tested: the browser's renderer draws a slightly different picture. (2) At the couch view on the taught bundle the gate withholds a repaint that looks
  crisper (`steps/G2C_scratch/real/V2.png` against `V2all.png`); no photo exists there, and the fold has no taught model to test the gate on.
- **GPU:** 8,610 s of the run's 10,800 used. Queue idle, no Python process on the card, my three test servers stopped by PID, viewer on port 5391 (checked 18:43).
- **Link (couch view, taught guess; add `&repaint=1` and `bash tools/guess_repaint.sh start` for repaint on rest):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `guess-repaint-gate` 3cf703f (worktree `.pq/wt/guess-repaint-gate`) · `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9.
- **Next (take 1):** (1) Put the gate's line in the browser's units: about a dozen poses from just outside the band to far away, the start and the taught
  bundle, each through both routes (browser + real service: `steps/G2C_scratch/real_probe.mjs`; batch: the check render and proxy of
  `afterframe/guess/teach.py`); conversion rule and the scatter that forbids a conversion written before the data; about 150 to 250 GPU-s of 2,190 left;
  then merge with the converted line (plus the review's two small notes) or drop the gate. (2) Optional, small expected size: G8 "a rule in space".
  (3) Close-out: wiki, unmerged branches listed.


<!-- archived 2026-11-15 00:10Z by card-trim.py -->

## Current state (2026-11-14 18:15 — RUN pq-20261114-guess: G2b is MEASURED and MERGED: with repaint on rest the viewer showed a picture 0.39 dB worse than the plain one beside the path; by the pre-set rule it now repaints only where the reliability is 0; NEXT = a repaint gate that reads the picture, not the camera position; START HERE: `docs/research/GUESS_LAYER.md` section 4b, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G2b")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each to a number plus
  pictures looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G2b (17:40 to 18:12; main = 01dc23e + the docs / card commit).** Question: G2 scored the repaint ALONE at the 112 gap views (-1.955 dB); what did the
  viewer SHOW there (r F + (1 - r) P, r = the reliability)? Design and rule 17:40, before any blended picture; four file arms from G2's stored pictures;
  frozen evaluator; one queue job, 215 GPU-s (planned on the CPU: about 20 s per view there). Shown with the repaint against the plain picture:
  **-0.394 dB [-0.796, -0.014]**; the guess layer without the repaint: +0.182 dB. The rule (73 views with 0 < r < 1): "repaint only where r = 0" against
  the first rule **+0.351 dB [+0.014, +0.963]**, LPIPS +0.0020 [-0.0066, +0.0108] -> fired, NARROWLY: median -0.010 dB, better at 31 of 73 views; the 48
  gap views say +0.602 dB, the 25 off-path views -0.129 dB (LPIPS 0.018 worse). Pictures looked at (`runs/guess/owner_room4/g2b_blend/sheet_zoom.jpg`):
  beside the path the repaint adds error along nearly every object edge; at a far view it scores HIGHER than the smear while the real wall clock is gone.
- **Viewer (merged, `viewer/src/guess.ts`):** `&repaint=1` asks for and shows a repaint only where r = 0; in the band the readout says "not used this
  close to the filmed path"; `&repaint=band` = the first rule, for comparison. Browser check `.pq/pq-20261114-guess/steps/G2B_scratch/t_g2b.mjs`
  (real bundles, the service's fake mode): 9 of 24 before the change, 28 of 28 after, also on the live viewer after the merge. Independent review
  (`.pq/pq-20261114-guess/steps/REVIEW_G2B.md`): the rule's numbers reproduced with its own code, 48 rebuilt pictures byte-identical, no viewer defect;
  two wording fixes and one readout nit taken; verdict on the fix commit: MERGE.
- **What G2b says:** the repaint helps where the plain picture is poor (below about 24 dB: better at 14 of 15 views) and hurts where it is good. The
  reliability value is computed from the camera position alone and cannot tell: 30.3 dB at gap views and 22.7 dB at off-path views in the same band; at
  the 24 gap views with r = 0 the plain model scores 27.8 dB and the repaint, still shown there, is 1.5 dB worse than the guess model.
- **GPU:** 8,539 s of the run's 10,800 used. Queue idle, no Python process on the card, the two test servers stopped by PID, viewer on port 5391 (checked 18:12).
- **Link (couch view, taught guess; add `&repaint=1` and `bash tools/guess_repaint.sh start` for repaint on rest):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9. Worktrees of merged branches remain under `.pq/wt/` (now also `guess-repaint-zero`).
- **Next (take 1):** (1) A repaint gate that reads the picture: from files on disk (fold leave4: F, G, P and scores exist for all 398 test views), no
  GPU, prediction first: does a quantity the viewer can compute without a photo (the share of the view the marking flags, the faithful picture's own
  not-filmed share) separate the views where the repaint helps, judged on time blocks it was not fitted on? If one does, gate the repaint by it and
  verify in the viewer. (2) Optional, small expected size: G8 "a rule in space". (3) Close-out: wiki, unmerged branches listed.


<!-- archived 2026-11-14 23:46Z by card-trim.py -->

## Current state (2026-11-14 17:35 — RUN pq-20261114-guess: G7 "repair with more photo steps" is MEASURED and FAILED (abandoned); the taught bundle from G6 stays the guess link; NEXT = G8, a rule in space; START HERE: `docs/research/GUESS_LAYER.md` sections 5d and 5e, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G7")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each to a number plus
  pictures looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G7 (17:05 to 17:32; main = d71e296 + the docs / card commit; no tracked code changed).** Question: G6's taught guess model is more than 1 dB below the
  faithful model at 213 of 1,200 filmed cameras; can a round with more photo steps repair that? Looked at first (`runs/guess/owner_room4/g7_look/`): the
  taught bundle shows a whitish haze in the viewer beside frame_00401 and 00682; the first guess model's 14 dB veil at frame_00438 to 00449 does NOT
  show beside the path. Design 17:13, independent review (no blocker, seven should-fix points taken), two amendments 17:22, all before any G7 model.
  Arms from G6's taught model, 2,000 steps: U one more round · R photo steps only on the 213 cameras, repaints kept · P those cameras, photos only.
  **All three fail the rule** (`g7_repair/verdict.txt`, 361 GPU-s): cameras more than 1 dB below faithful 213 -> U 240, R 844, P 836. R and P repair
  the list (+2.97 / +3.36 dB, 10 and 7 left) and wreck the rest (-3.4 dB, 834 and 829 newly damaged); P also loses the couch (proxy 4.74 -> 7.62).
  Beside the list cameras, where the viewer shows the guess: +0.10 / +0.24 dB only. Pictures looked at: dark smoky streaks at untrained cameras in R
  and P; the haze beside frame_00682 is still there. Nearly every prediction was outside.
- **What G7 says:** more photo visits fit the trained POSE, they do not clear the space; this model forgets a camera it is not shown (3.4 dB in one
  round); the repaints must stay in training; and PSNR at filmed poses is a weak stand-in for what the viewer shows beside the path.
- **G6 stands** (block below): the taught bundle is the guess link; the couch view is a clean, marked couch.
- **GPU:** 8,324 s of the run's 10,800 used. Queue idle, no Python process on the card (checked 17:34).
- **Link (couch view, taught guess):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9. Worktrees of merged branches remain under `.pq/wt/`.
- **Real photos beside the path (lookup 17:36, fold leave4, 112 held-out gap views):** route guess model +0.138 dB raw against the plain model, first guess
  model +0.309 dB, route against first guess -0.171 dB: a guess model is not worse than the plain model there; the haze is real to the eye, small against photos.
- **Next (take 1):** (1) The repaint on rest at gap views (-1.955 dB there; the viewer blends some in at 72 of 112): score the BLENDED picture the viewer
  shows against the photos from files on disk (no GPU; prediction first); if worse than the plain picture, stop the viewer repainting there and verify in the
  viewer. (2) Optional, small expected size: G8 "a rule in space" (remove a guess model's pieces from space the filmed cameras saw as empty; no training).
  (3) Close-out.

## Current state (2026-11-14 17:05 — RUN pq-20261114-guess: G6 "teach saved views" is MEASURED and merged, the taught bundle is the guess link; NEXT = G7: guess models are worse than the faithful model at one filmed camera in five; START HERE: `docs/research/GUESS_LAYER.md` section 5d, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G6")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each brought to a number
  plus pictures that were looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G6 (job done 16:47, recorded 17:05; main = d2ec5c7 + the docs / card commit):** `tools/guess_teach.sh [--dry-run] NAME VIEWS.txt` (+ `afterframe/guess/teach.py`,
  25 tests): the pose text key P writes -> a route from the nearest filmed camera that sees the subject -> the whole-room guess model taught it in three rounds
  (settings of G3 to G5, nothing tuned). Three independent reviews before any GPU time (one real design fault, the anchor rule, fixed by Amendment 1 before any
  render). One queue job, 508 GPU-s, three views: the owner's couch view plus two RULE-MADE step-back views that turned out easy; the second saved view stands on a
  filmed camera and was skipped by the rule.
  Proxy (change a fresh repaint makes, of 255; faithful / start guess / taught): couch 10.85 / 10.42 / **4.74** · v3 6.87 / 6.33 / 4.36 · v4 5.83 / 5.37 / 4.10;
  taught below start at 26 of 27 never-trained poses. Real viewer: couch view 87 % marked, 50.9 fps, no service running. Pictures looked at: a clean sectional
  couch where the start and the faithful model are a smear; G3 and G6 paint different things where nobody filmed. The proxy is partly circular and says nothing
  about the room. Predictions: P1 outside at v4 (-23.7 % against -25 %), P4 outside (wrong sign), the rest inside; no flag raised -> the taught bundle is the link.
- **Damage at the 1,200 filmed cameras.** Taught against the START guess model: mean +0.291 dB, 48 cameras lose more than 1 dB (46 of them within one unit of a
  taught route), worst -2.86 dB. **Against the FAITHFUL model (post-hoc, 17:01): the taught model is more than 1 dB worse at 213 cameras (17.8 %), the start model
  at 228; the start bundle `owner_room4_guess` is 13 to 14 dB worse at frame_00438 to 00449 (a number, not looked at yet); the taught model is back at the
  faithful level there.** Likely cause, read from the trainer, not tested: each repaint is visited 14 to 42 times in a round, each photo about once.
- **GPU:** 7,953 s of the run's 10,800 used. Queue idle, repaint service stopped, no Python process on the card, viewer on port 5391 (checked 17:02).
- **Link (couch view, TAUGHT guess; add `&repaint=1` and `bash tools/guess_repaint.sh start` for repaint on rest):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
  Still linked for comparison: `owner_room4_guess` (G1, the start), `owner_room4_guess_route` (G3 pilot).
- **Teach your own views:** key P in the viewer copies the address; one address per line in a file; then the three commands in `docs/research/GUESS_LAYER.md` section 7.
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9. Worktrees of merged branches remain under `.pq/wt/` (`guess-teach`, `guess-repaint-{svc,eval,view}`).
- **Next (take 1):** (1) G7 "do not damage what was filmed": look at frame_00438 to 00449 (start bundle) and 00401 to 00406 / 00681 to 00686 (taught) in the viewer
  just beside the path; fix a training rule and a prediction before data; one teach run with it (about 510 GPU-s of the 2,847 left), judged on damage against the
  FAITHFUL model over all filmed cameras and on the couch view staying clean; basis `.pq/pq-20261114-guess/bin/g7_damage_predictors.py`. (2) Stop the repaint
  blending in at gap views, or score the blend. (3) Close-out: wiki, unmerged branches listed.


<!-- archived 2026-11-14 23:15Z by card-trim.py -->

## Current state (2026-11-14 15:45 — RUN pq-20261114-guess: all five forms of the labelled AI guess are MEASURED; blind route models failed (G5); repaint on rest is merged, live and measured (G2); START HERE: `docs/research/GUESS_LAYER.md` section 0, then `.pq/pq-20261114-guess/LOG_DRAFT.md`)
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"): one step per iteration, each brought to a number plus pictures that were
  looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **Same 200 held-out views of fold leave4, against the plain model (PSNR raw | colour-fitted | LPIPS colour-fitted):**
  G1 near-path guess model +0.05 | +0.36 [+0.19, +0.46] | -0.008 · G2 repaint on rest +0.12 [-0.08, +0.29] | +0.78 [+0.43, +1.12] | -0.014 ·
  G4 routes aimed at the test camera spots (pose-leaky) -0.26 | +0.97 [+0.47, +1.37] | -0.037 · G5 blind routes with 111 / 504 repaints
  -0.32 [-0.50, -0.18] / -0.29 [-0.47, -0.07] | +0.33 / +0.25 | -0.010 / -0.011.
  **Reading:** a guess helps when it is made FOR the view being looked at; made blind in advance it does not. No form gains more than 0.12 dB in raw
  colour, and every form that cleans the picture erases small real things (the wall clock, the decals).
- **G5 (done 15:39):** routes drawn by rule and seed from the TRAINING cameras alone; design and prediction before data; independent leak review clean
  (317 draws replayed, poses equal to 4e-15; one blocker in the report code, fixed before any render); flags (a) and (c) raised; sheet looked at: the
  blind models look like the plain model with the black void greyed. Caveat written before data: the free-space test keeps blind cameras away from
  where the left-out clip stood, so this says "this rule at this budget fails", not why. **Decision: no blind whole-room route bundle.**
- **G2 merged (main = 46b1bc2 + the docs / card commit):** service `tools/guess_repaint.sh start|stop|status` (a job of the GPU queue, never pauses
  it), viewer `?guess=NAME&repaint=1` (key R), scoring `tools/guess_repaint_eval.py`; 151 guess tests passed, `tsc` clean. Live with the real service:
  the couch view is repainted 818 ms after the camera stops, 93 % marked, 56.9 fps; nothing is sent on the filmed path. Measured (989 GPU-s): numbers
  above; the report printed NO READING by its own rule (its 8-bit file check missed the LPIPS tolerance, 0.0022 to 0.0026 against 0.002; the rule was
  left alone, the numbers are descriptive) and flag (a) is raised (LPIPS -0.0136 short of the -0.015 line): the switch stays an experiment. It hurts
  where the plain model is good: gap views -1.95 dB raw, on the path -4.92 dB (never shown).
- **Seen, not fixed:** the viewer blends some repaint in at 72 of 112 gap views (the repaint alone is about 2 dB worse there; the blend was not scored) ·
  toggling only the marking sends the same picture again · G3's route model lost 2.26 dB at one of four filmed cameras (all-camera check not run).
- **GPU:** 7,445 s of the run's 10,800 used. Queue idle, repaint service stopped, no Python process on the card (checked 15:42).
- **Link (couch view: route guess, plus repaint on rest once `bash tools/guess_repaint.sh start` runs):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_route&repaint=1&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9. Merged branches `guess-repaint-{svc,eval,view}` still have worktrees under `.pq/wt/`.
- **Next (take 1):** (1) G6 "teach saved views": routes to the views the owner saves in the viewer, distilled into the whole-room guess model and
  shown there (G4 is the measured basis: +1.07 dB colour-fitted at aimed views, +0.86 at unaimed views of the same area); verify at the couch view
  and two more far views, measure the damage over ALL filmed cameras in the same job. (2) Stop the repaint blending in at gap views, or score the
  blend. (3) Close-out: `LOG_DRAFT.md` into `docs/research/LOG.md`, wiki log.


<!-- archived 2026-11-14 22:17Z by card-trim.py -->

## Current state (2026-11-14 13:50 — RUN pq-20261114-guess IN PROGRESS: the owner-requested, labelled AI guess layer; three forms exist, the ROUTE form is the strong one; START HERE: `docs/research/GUESS_LAYER.md`, then `.pq/pq-20261114-guess/LOG_DRAFT.md`)
- **Owner, 2026-11-14 about 11:00: "add a guess layer and point out where its ai gen"; about 13:40: "i want you to /loop on what you will do next"**
  (a self-paced loop: one recommended step per iteration, each brought to a number plus pictures that were looked at). Rule change for this purpose
  only: generated content may be shown as a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
  Generator = Difix3D+ (research-only: private evaluation, never shipped; `docs/PINS_DIFIX.md` 1d addendum, commit 9b3acec).
- **Merged (main = 60a6293 + the docs / card commit):** `afterframe/guess/` (virtual cameras, renders, export with lineage check), `tools/guess_chain.sh`,
  `tools/guess_{share,report}.py`, trainer switches `--init-ckpt --pseudo-*` (default OFF), viewer layer `viewer/src/guess.ts` (`?guess=NAME`; keys G layer,
  X marking; shown = r F + (1 - r) G with r from the distance to the filmed path; magenta stripes where the shown picture differs from F). 160 tests passed,
  `tsc` clean, the default link draws identical frames. Bundles linked: `owner_room4_guess` (G1, 693,416 pieces), `owner_room4_guess_route` (G3, 713,474).
- **G1, a guess model distilled near the filmed path (fold leave4, against `cur@s0`, 200 off-path views, frozen evaluator):** raw +0.046 dB [-0.056, +0.157],
  colour-fitted +0.362 [+0.192, +0.463], LPIPS -0.0077; reading "(d) looks closer, not verified". Pictures: far views and the couch view stay smeared.
- **G2, repaint on rest (the same AI on the picture on screen when the camera stops), NOT merged yet:** service branch `guess-repaint-svc` 66f0930
  (returns the batch tool's picture exactly, 0/255, 1,263 ms; starts as a job of the GPU queue, never pauses it); viewer hook `guess-repaint-view` 9913925
  and scoring scripts `guess-repaint-eval` 8b29538 (`.pq/pq-20261114-guess/bin/submit_repaint.sh` p1..p4, not run) are under independent review.
  Pictures along the couch walk: the repaint reads as a clean couch (`runs/guess/owner_room4/diag/couch_repaint/sheet_couch_repaint.jpg`).
- **G3, route pilot (379 GPU-seconds): the guess model taught the walk from a filmed camera to the couch view in three small steps.** Its OWN picture is a
  clean couch at poses it never trained on, no popping; proxy (change a fresh repaint makes, of 255) 4.75 against 7.67 (G1) and 8.38 (faithful); one of four
  filmed cameras lost 2.26 dB; live in the viewer at 56 fps, 90 % of the couch view marked. One walk only. No truth exists there: pictures and a proxy.
- **G4, route models MEASURED on fold leave4 (routes end at held-out camera POSES of half the time blocks, never a photo; label "plausible, unverified;
  pose-leaky"; design and prediction fixed before data, leak review RUN):** against the plain model, at the 38 targeted views PSNR raw -0.24 dB,
  colour-fitted +1.07 dB, LPIPS -0.041; at the 69 far views with no route pose within 0.10 units -0.33 / +0.88 / -0.034; on the path -0.10 dB raw; G1 on
  the same groups +0.29 to +0.42 dB colour-fitted. Sheet looked at: structure in place where the plain model is smear; colours off; THE WALL CLOCK IS ERASED.
  Reading: closer in structure and to the eye, not in raw colour; it deletes small real things. `runs/guess/owner_room4/g4_route/report/`.
- **GPU:** 5,040 s of the run's 10,800 used (14:33). **Incident:** a test left two real repaint servers on the card 13:13 to 13:24; stopped by PID after checking
  their command lines; the fixed wrapper cannot do that (a plain start only submits a queue job).
- **Link (couch view, route guess):** `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_route&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Next (take 1):** (1) G5: generic routes that do NOT use held-out poses, measured on leave4 (is the gain there without the leak?); then the same recipe
  for the whole room in the viewer. (2) G2: after the reviews, merge
  service + hook + scripts, live check in the viewer with the real service, run p1..p4. (3) Check the route model's side effect over ALL filmed cameras.
  (4) Close-out: move `LOG_DRAFT.md` entries into `docs/research/LOG.md`, wiki log, unmerged branches listed.


<!-- archived 2026-11-14 20:44Z by card-trim.py -->

## Current state (2026-11-14 05:25 — RUN pq-20261113-rvv CLOSED: off-path causes measured, Reliable View Volume frozen and tracked, two candidates judged independently and NEITHER passed; START HERE: `docs/research/OFFPATH_CAUSES.md` section 0)
- **Read first:** `docs/research/OFFPATH_CAUSES.md` (summary · causes · the official table in section 4 · failures · top three · both verdicts · next hypothesis) ·
  `PROGRAM.md` (benchmark, commands, leader, next experiments) · `BASELINE.md` (generated tables) · `LOG.md` (every experiment with the prediction written
  before its data). Run ledger: `.pq/pq-20261113-rvv/` (`HANDOFF.md` newest first). Everything below is official (frozen evaluator `bb660df`) and "one room: descriptive".
- **The finding:** on the filmed path about 35 dB, on a left-out clip 19 to 21 dB. The reliable volume is a thin tube: kappa* 0.023 to 0.028 (move about 2 to 3 %
  of the distance to what you look at), RVV 0.033 units^3 for stock and 0.052 for the current recipe, 0.16 to 0.26 % of what the footage could cover. No software
  arm at fixed footage moved the off-path score by more than 0.81 dB on one seed (0.33 dB on three); the left-out clip's own photos are worth +13.2 / +18.7 dB
  (lane pointer). Footage is the lever.
- **Judged by an independent agent under rules fixed before the scores, both NOT adopted:** (0) a working opacity reset (found: gsplat 1.5.3 never fires its
  own, `strategy/default.py:195`): +0.291 dB [+0.133, +0.465] on three seeds, `underpowered: no difference`, `RVV NOT LARGER`; branch `rvv-imp-reset` (d9ca802)
  unmerged (it does give 19-24 % fewer pieces and 8-15 % faster training). (2) per-photo exposure (`--exposure`): pilot +0.811 dB on seed 0, then +0.326 dB
  [+0.109, +0.544] on three seeds, seeds 1 and 2 alone +0.084 dB, leave2 -0.386 dB; `no difference`, `RVV NOT LARGER`. Pictures of both were looked at by the
  judge and by me: tone and one black void change, no content is recovered.
- **Our recipe against stock (binding run, three seeds each):** off the path -0.017 dB [-0.201, +0.196] = no difference; ON the path 0.63 to 0.74 dB WORSE on
  every fold; `RVV NOT LARGER`. Owner decision open: go back to stock, or keep thin / needle / depth guidance for a stated reason.
- **Also cut by official numbers (leave4, seed 0):** MCMC -0.78 dB · constant depth weight +0.25 dB at -0.50 dB on-path · a depth target even at oracle level
  +0.82 dB colour-fitted / +0.25 raw (under the 1 dB bar). Leak control (all-points start + joint depth maps): +0.41 colour-fitted / -0.01 raw.
- **Power of this benchmark:** seed noise SD 0.13 to 0.29 dB; two seeds of ONE recipe differ by 0.435 dB [+0.196, +0.626]; leave4's off-path views are 6 time
  blocks, so "better" cannot print on this room and a pass can only come through "RVV LARGER". Raw and colour-fitted scores disagree in sign for four of nine arms.
- **Merged this run (main = ff58e0b + the close-out docs commit):** the evaluator `afterframe/eval/{holdout,rvv,bench,holdout_verdict}.py`, `tools/rvv_baseline.sh`,
  `docs/RVV_PREREG.md` (frozen at df06373), `docs/research/`. **Not merged:** `rvv-imp-reset` (d9ca802) · `rvv-eval-fast` (14cdba9: lossless scoring fast path;
  independent review = FIX FIRST, reused do-nothing scores are accepted after the cameras moved; six fixes in `.pq/pq-20261113-rvv/steps/FAST.review.handback.md`).
- **Not done:** the stereo-depth adequacy check (prepared in `runs/investigate/8-mvs/`, cancelled unstarted: 9.65 h of the 10 h GPU cap were used) · the full-size
  confirmation pair and the public-scene check (no candidate passed) · a mask control that passes. Worktree `.pq/wt/pin-eval` is dirty (the card-trim hook edited
  its CLAUDE.md): harmless, never score from it (`pin-eval-b` scores, `pin-eval2` runs the verdict driver, `pin-recipe` trains).
- **Viewer:** unchanged; checked 04:16 (`owner_room4_all3` loads at 58 fps, H toggles raw / honest; `.pq/pq-20261113-rvv/steps/viewer_check/`).
- **Next (take 1):** (1) the owner films one free "scribble" clip that is never trained, plus the couch arc; rebuild; RVV before and after (measures the volume
  directly and the footage lever per minute). (2) Stereo adequacy check (about 35 GPU-min by the plan's estimate), which gates real-pixel hybrid rendering.
  (3) The recipe-against-stock decision. (4) The six fast-path fixes, re-review, merge. (5) A second room; three seeds per arm as the default.


<!-- archived 2026-11-14 19:39Z by card-trim.py -->

## Current state (2026-11-13 20:55 — RUN pq-20261113-rvv IN PROGRESS: why the picture breaks off the path → a tracked Reliable View Volume → the best faithful fix; START HERE: `.pq/pq-20261113-rvv/HANDOFF.md`)
- **Owner brief (about 19:40) + approved plan:** run ledger `.pq/pq-20261113-rvv/` (`PLAN.md`, `HANDOFF.md` newest first, `LOG_DRAFT.md` = predictions written
  before data). T0 19:51; deadline 07:51 on 2026-11-14; GPU cap 10 h. **Owner at 20:38: "be efficient with token use and update custom skills accordingly"**
  (the Fable usage limit had killed six of seven agents: 1.5M tokens, zero hand-backs). Lean mode since: at most 3 short agents on Sonnet / Opus, checkpoint
  file first; skills `afterframe-brief` (Token rules), `afterframe-status` (`jobs.sh`), `cheap`, `delegate-economically` patched; memory entry written.
- **Committed:** the 31 uncommitted recipe paths as six commits, main = `2063dc2` (R0); fast gate green in a clean worktree (`.pq/wt/pin-recipe`).
  Reproduction from R0: leave4 at full size 17.63 dB against the stored 17.69 (tolerance 0.3).
- **Found:** gsplat 1.5.3 never fires its opacity reset (`strategy/default.py:195`, operator precedence), so no build here ever had one. A pilot switch
  (worktree `.pq/wt/pilot-reset`, `6506cb1`, not merged) makes it fire (largest opacity 1.00 -> 0.01 at step 3000). Its effect on the picture: NOT measured yet.
- **Frozen fold inputs** `runs/rvv/owner_room4/` (checked by an independent agent: no defect): per fold 344 training photos and 398 test views (200 of the
  left-out clip, 112 inside removed gap runs, 86 on-path even frames); start points seen by at least 2 training photos (35,642 / 27,512 / 35,759 of 82,261);
  depth maps inferred again from training photos only (`depth_clean/`, `INPUTS_v2.json`).
- **Pointers from the five research lanes (CPU pilots and tiny smokes on the OLD leaky builds; not verdicts; `runs/investigate/<lane>/HARVEST.md`):** camera
  error cleared at block level (rolling shutter at most 0.2 px, clip nudge no gain, joint-solve leak at most 0.62 dB) · off-path stray matter sits at the
  surface depth of the training views (81 % / 99 %) · depth maps are 4.3 % off (the all-photo build 1.7 %) and the model follows them · carving as built
  deletes 38 % of true surface · real-pixel reprojection with those maps loses to the splat by 2.6 dB · the room's masks are not yet validated by an
  independent depth source · a fold carries about 5.5 independent samples of 200.
- **In the GPU queue (survives the session; `bash ~/.claude/skills/afterframe-status/jobs.sh`):** stock on the three folds, then the current recipe on the
  three folds, the reset pilot, two more seeds, the leak controls.
- **Not done:** the evaluator is not merged (E1 `afterframe/eval/holdout.py` uncommitted in `.pq/wt/rvv-eval`; E2 `rvv.py` + `docs/RVV_PREREG.md` being
  written in `.pq/wt/rvv-rvv`); no score on the new folds, no RVV number, no decision, no candidate, no report. Nothing of the investigation is committed
  besides R0.
- **Next:** the top block of `.pq/pq-20261113-rvv/HANDOFF.md` (lean plan: diagnostics as training arms on fold leave4, one independent check per decision).


<!-- archived 2026-11-14 18:46Z by card-trim.py -->

## Current state (2026-11-13 18:10 — COUCH-ONLY BUILD: trained on the 129 photos that show the couch; the streaky mass goes, the couch is not fixed; START HERE in a FRESH session, then 17:45)
- **Owner, about 17:46: "i just want to work with what we have, just pull up images that have the couch in it and train on it".** Done in-session. Everything in `runs/make/owner_compare/_couch/`.
- **Which photos have the couch (new `runs/make/owner_tools/couch_photos.py`):** couch = the surface frame 605 shows (635 of the 1,187 pieces of the view's "foreground" rectangle, 47 % of its weight;
  the rest is the streaky mass: with the full list no camera shows more than 48 % un-hidden, my first version selected 0 photos). A photo counts when at least half of that surface is in the picture
  and not hidden (model depth, tolerance 1.05). Clip 1 / 2 / 3 / 4: in the picture 112 / 284 / 114 / 130; **not hidden 0 / 129 / 0 / 0** (best photo shows 21 / 100 / 6 / 2 %).
  The 129 are frames 516 to 646 of clip 2, one sweep: fan 29.1 deg, 45.2 to 69.1 deg from the owner's view, nearest 2.32 units. All 129 were already in the all3 build.
  Contact sheet LOOKED AT (`sheet_couch_photos.jpg`): every one shows the brown sectional with the box on the seat.
- **Build `runs/make/owner_room4/couch/` (`job_couch.sh`, queue job `20261113-224934-f724ff`, exit 0):** the all3 recipe (30,000 steps, seed 0, thin 1, needle 1, depth guidance), list
  `prepared_full/lists/train_couch.txt`; 398,852 pieces (all3: 877,006), 890 s, 2.0 GiB. Bundle linked as `owner_room4_couch`; link with the owner's view carried over by `pose_transfer.py`:
  `http://localhost:5391/?bundle=owner_room4_couch&pose=-0.1062%2C0.8852%2C-4.8479%2C1.2385%2C-0.6714%2Cf` (the viewer serves its scene.json, HTTP 200; NOT opened in the browser by me).
- **Comparison, same cameras for both builds (new `couch_compare.py`; drawn with the training renderer at 1280 x 720, 60 deg): LOOKED AT `sheet_couch_compare.jpg` and `pair_couch_compare.jpg`.**
  Stops 0 and 1: both clean. From stop 2 on, the current build grows the white streaky mass at the lower right; the couch-only build has NO such mass, it has black emptiness there instead
  (solid 0.96 0.94 0.90 0.86 0.84 0.80 over the six stops, 0.49 at the owner's view; all3: 0.98 to 0.99, 0.93). The couch itself is not cleaner: back and arm read as a shape, the surface is a
  mottled, streaky brown, the seat darker and holed; walls speckled; the kitchen and the right 40 % of the owner's view are gone (not in those photos). No photo exists from that side, so no score.
- **Reading (mine):** the streaky mass is made of pieces the OTHER photos put there (the couch photos alone do not make it); the couch surface off its 29 deg fan stays rough either way.
  Focus does not replace missing directions. What the viewer's fade does on all3 (15:40 / 16:15 blocks) is the cheap form of the same clean-up.
- **Next:** unchanged: the couch arc from the view's side. With what exists: try the fade (`&tidy=1`) on all3 against the couch-only build at the owner's view. Nothing committed.


<!-- archived 2026-11-14 10:25Z by card-trim.py -->

## Current state (2026-11-13 17:45 — DIFIX SCORED AGAINST THE TRUTH on the two leave-one-clip-out builds: a little closer off the path, clearly worse on filmed positions; START HERE in a FRESH session)
- **Clock note:** the blocks below carry times 1 to 1.75 hours ahead of their files' dates (the "17:50" block's Difix files are dated 15:54 to 16:06, `walk_probe.py` 15:38; this session's status script printed 16:34 at its start). This block is the newest; its time is the machine's clock.
- **Owner: "run it on the two builds where a whole clip was held out, and check whether the repainted views are closer to the real held-out photos than the plain 3D is."** Done in-session.
  Full record: `docs/PINS_DIFIX.md` section 10. Everything in `runs/make/owner_compare/_difix/holdout/` (`scores.txt`, `scores.json`, `sheets/`). Sheets and table were sent to the owner.
- **Rule written before any score** (header of `runs/make/owner_tools/difix_holdout_score.py`): CLOSER needs the PSNR interval above 0, a gain of 0.5 dB, LPIPS not against, and not more than
  0.5 dB worse on training cameras. Known answers hit: held-out PSNR 17.6868 / 9.2410 dB = the builds' own `metrics.json`.
- **Held-out cameras, 200 per build, at 1280 x 720 (plus = closer):** clip 4 left out (plain 17.69 dB, LPIPS 0.464): no reference +0.36 dB [+0.18, +0.53], LPIPS -0.038; with the nearest training
  photo as reference +0.22 dB [+0.05, +0.39], LPIPS -0.048 (200 of 200 cameras closer by LPIPS). Clip 2 left out (plain 9.24 dB, mostly white fog): +0.58 dB [+0.30, +0.94] / +0.73 dB [+0.48, +1.03],
  LPIPS -0.011 (no clear difference) / -0.035. Blur control: +0.05 / +0.01 dB with LPIPS worse, so the gain is not smoothing. At the card's 1024 x 576: the same picture (+0.22 to +0.81 dB).
- **Training cameras, 40 per build (plain 34.07 / 33.85 dB):** no reference -3.87 / -3.84 dB (0 and 1 of 40 closer), LPIPS worse; with reference -1.94 / -1.60 dB (2 and 5 of 40 closer), LPIPS better.
- **A real photo handed in as if it were a render comes back 31.0 dB (no reference) / 33.0 to 33.7 dB (reference) from itself:** that is the model's ceiling; our filmed-position renders sit at 34 dB, above it.
- **Verdict by the rule: MIXED for all four Difix arms in both builds** (off the path closer on both measures but small; fails the training-camera condition by 1.1 to 3.4 dB).
  Scale: the gap between filmed positions and the clip-4 held-out views is 34.07 - 17.69 = 16.4 dB; the repaint closes 0.2 to 0.4 dB of it.
- **LOOKED AT (mine): `leave4_spread_a/b`, `leave4_extremes`, `leave4_controls`, `leave2_spread_a`.** Repaints are far cleaner and read as a room; content is not more right: the wall clock vanishes or
  becomes dots; with a reference the model pastes in racks, a door frame, clutter from that photo; on the fog views it draws a white room of invented white furniture. Numbers and pictures agree.
  NOT looked at: `leave2_spread_b`, `leave2_extremes`, `leave2_controls`.
- **Limits:** one scene, two left-out clips (each one continuous sweep); reference picked by nearest camera pose (7.7 to 77.1 deg away with clip 4 left out), a pick by shared content was not tried;
  all pixels counted (no "observed" mask). `difix_ref_576` ran on the memory-saving decode after an out-of-memory at 17:23 (the owner's other programs held about 7.5 GiB of the card).
- **New tools (`runs/make/owner_tools/`):** `difix_holdout_prep.py`, `difix_holdout_score.py`, `difix_holdout_sheet.py`, `difix_holdout_job.sh`; `difix_run.py` gained `--list` and `--skip-existing`.
- **Next:** the owner films the couch arc (17:05 block) and we rebuild: today's result says repainting recovers about 2 % of the off-path gap, footage is the lever with evidence. Not worth doing now:
  NVIDIA Fixer (Docker, the owner's install) unless a cheap sign appears that a repair model can pass the training-camera condition. Nothing committed.


<!-- archived 2026-11-14 01:52Z by card-trim.py -->

## Current state (2026-11-13 17:50 — DIFIX3D+ run on the couch view (research-only comparator): looks like a couch WITH a reference photo, invents per reference; START HERE in a FRESH session, then 17:05)
- **Owner, 17:20: "would a diffusion model help us?" then "run difix3d+ on the couch view".** Done by a fresh agent; its hand-back is the
  source for everything here except the couch sheet, which I LOOKED AT myself. Full record: `docs/PINS_DIFIX.md` + `docs/requirements.difix.lock.txt` (untracked).
- **Installed:** clone `third_party/difix3d` @ `c76edc595586e16732c91ddee82f3a6d83a8a9cc`; env `third_party/envs/difix` (Python 3.11.15, torch 2.14.1+cu130,
  diffusers 0.25.1, transformers 4.38.0, peft 0.9.0); weights `nvidia/difix` @ `2b0c6fb` and `nvidia/difix_ref` @ `d483055`, 10.33 GB in
  `third_party/cache/hf/hub/`; `.venv` untouched. **Licence: NVIDIA License 3.3, non-commercial; model cards "research and development /
  non-commercial use only": comparator only, never in a bundle or the viewer.** No remote code run (pipeline built from the clone's classes;
  VAE weights load strict). Scripts `owner_tools/difix_env.sh`, `difix_fetch.py`, `difix_run.py`, `difix_sheet.py`.
- **Known answer:** the repo's bundled example gives a sane picture; the repo ships no expected output to compare with.
- **Runs:** prompt "remove degradation", 1 step, timestep 199, at 1280 x 720; 1.26 to 1.79 s per picture, peak 10.1 to 10.7 GiB allocated.
  Inputs: the owner's couch view (`_noise/probe/direct_all.png`), walk stop 5, walk stop 0 (control); arms: no reference, references
  frame 605 / 515 / 622. Outputs and sheets in `runs/make/owner_compare/_difix/` (`sheet_couch.jpg`, `sheet_controls.jpg`, `res576/sheet_all.jpg`).
- **Couch sheet, LOOKED AT (mine):** no reference: the streaks go but the couch becomes a flat brown surface with straight seams, not a couch.
  With any reference photo: a recognisable brown sectional with cushions, the room reads as real; desk, monitors and plant stay in place.
  **The three references give three different couches / rooms** (grey cloth on the seat with 605 and 622, a clean seat and a red flat thing
  with 515; the pink box turns into crumpled wrappers; the bright blob is kept as a glowing light). No photo exists from this viewpoint, so
  "right couch or not" cannot be said. Agent only (not looked at by me): `sheet_controls.jpg`, `res576/` (at 1024 x 576 the invention differs again).
- **Control (walk stop 0, a filmed position):** the model changes the picture by 6.91 (no reference) / 7.61 / 8.08 / 8.06 of 255
  (run-to-run floor 0.006 to 0.012); the good top half alone 5.47 to 7.18, brightened by about +1.6 to +4. It does not leave a good render alone.
- **Next (the honest test):** run it on the leave-one-clip-out builds (`owner_room4/leave4`, `leave2`), where real held-out photos exist, and
  score closer / not closer to the photo beside the plain render (PSNR and LPIPS, good pixels and bad pixels apart). Then decide whether
  NVIDIA Fixer (the model card names it as the commercially usable successor; needs Docker, the owner's install) is worth it. Nothing committed.


<!-- archived 2026-11-13 23:53Z by card-trim.py -->

## Current state (2026-11-13 17:05 — CAMERA WALK done: the couch seat holds; what breaks is narrow-fan pieces seen 56 deg off; START HERE in a FRESH session, then 16:40)
- **Owner, 16:45: "do the camera walk and figure out why the couch breaks".** New `owner_tools/walk_probe.py OUT BUNDLE FRAME POSES PROBE NAME [STOPS]`:
  from a filmed camera to the saved view in equal steps, always aimed at the thing; three rows (the model, colour fixed at degree 0, the
  layer the filmed camera draws alone) and five numbers per stop. Run: frame 605 -> the owner's view, 6 stops, `_noise/walk/walk_sheet.jpg`.
- **LOOKED AT the sheet:** the couch seat stays a clean seat at all six stops. Rows 1 and 2 are the same picture. What grows stop by stop is
  a grey-white streaky mass at the lower right (the side the camera moves to), which ends up covering the near part of the couch.
- **Numbers, stop 0 -> 5 (angle against the filmed camera 0 -> 49.9 deg, distance 2.26 -> 2.60 units):** share of the picture in the box that
  comes from the filmed layer 97 -> 91 %; the layer alone 100 -> 98 % solid; seen from behind 0 % at every stop; direction-dependent colour
  4.1 to 7.0 of 255. So NOT holes, NOT the back of a shell, NOT colour (and, 16:40: not depth scatter, not needles).
- **The owner's own couch rectangle (their look direction, not mine):** only 58 % of its weight is the layer frame 605 draws. Of everything
  drawn there: never drawn by a filmed camera 0 %; seen from behind 5 %; **same side but over 20 deg outside the filmed fan 90 %** (filmed
  fan median 32 deg, the view 56 deg from the mean filmed direction, pieces 0.078 units = 3 x the usual size); inside the fan 5 % (fan 131 deg).
- **Reading (the last step is an inference, not a test):** the couch area was filmed across about 32 deg of directions (one pass of clip 2
  at 2.1 units; clips 3 / 4 from over 6 units on the same side); the island top, which looks right from all round, has a fan of 129 deg.
  No build has tested whether widening the fan fixes it: that needs footage from the other side.
- **Next:** the owner films the couch in an arc from the view's side (about 20 s) -> rebuild -> rerun `walk_probe.py` (bar: the lower-right
  mass gone at stops 3 to 5). Software candidate, untested: fade narrow-fan pieces harder near the eye. Nothing committed.

## Current state (2026-11-13 16:40 — the owner meant the COUCH (the brown smear): filmed, built as one thin layer, cause of the streaks NOT found; START HERE, then 16:15)
- **Owner, 16:20: "i was talking about the couch".** In the 16:15 block the couch is the rectangle called "foreground" (I took it for a plain
  floor: wrong). Same view, same folder `runs/make/owner_compare/_noise/`.
- **The couch IS in the videos, LOOKED AT (`probe/onpath_foreground.jpg`, clip 2 frames 635 / 605 / 515 / 575):** a brown sectional couch with
  cushions, a patterned pillow, a rug with a skateboard; photo and model from the same camera agree, 36.3 to 42.0 dB. Cameras with at least
  half of its pieces in the picture (no hiding test), clip 1 (every 2nd) / 2 / 3 / 4: 61 / 245 / 112 / 131, nearest 2.19 / 2.14 / 6.81 / 6.28 units.
- **Ruled out (new `owner_tools/depth_spread.py`: blend-weighted depth and depth squared from a filmed camera):** the couch is NOT a cloud
  along the line of sight: spread 0.052 / 0.053 units (frames 605 / 515) = 1.0 of its pieces' size, 94 % of its pieces solid; control,
  the desk: 0.045 units = 1.4 piece sizes, 73 % solid. **Ruled out too:** needle shapes: longest / middle axis median 2.3 (desk 2.4, whole
  scene 3.8), 16 % of the weight over 4 (desk 32 %).
- **Measured and still standing:** the view sees the couch from 48 deg off the nearest direction any camera had it in the picture, from
  0.26 units above the highest camera, 2.60 units away; 1,187 pieces twice the usual size (0.053 against 0.026 units); the fabric is nearly
  plain (photo sharpness 6 to 10 in the crops, the desk's 118 to 124).
- **NOT found: what makes the streaks from that side.** Untested candidates: colour of the pieces at directions nobody filmed (try `&sh=0`),
  seeing a side of the couch no clip filmed, a layer that is thin but shaped wrongly. **Next = the decisive look:** step the camera from
  frame 605's spot to the owner's view (5 or 6 stops, `shot_at_camera.mjs` + teleport) with `sh=0` beside the default, and LOOK where it
  breaks. Nothing committed.

## Current state (2026-11-13 16:15 — the owner's NOISY VIEW explained: the space was filmed, the VIEW is far off the path; START HERE in a FRESH session, then 15:40)
- **Owner, about 15:50: "are we really missing information on this space? look all the vids ... figure out why this is noise"**, view
  `?bundle=owner_room4_all3&tidy=0&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf&fov=photo` (the desk corner with two monitors).
  Everything in `runs/make/owner_compare/_noise/` (`view_everything_drawn.png`, `probe/`, `tidy1/view_as_seen.png`).
- **The view, LOOKED AT:** desk, monitors and plant recognisable in the distance; brown smear across the middle, streaks right and below.
  It stands 1.98 units = 135.8 camera steps from the nearest filmed camera (frame 622, clip 2; clip 1 2.99, clip 3 2.82, clip 4 6.98),
  0.26 units ABOVE the highest filmed camera (heights along up: cameras -0.25 to 0.17, the view 0.43), looking 41 deg down.
- **The space IS in the videos, LOOKED AT (`probe/onpath_desk.jpg`, frames 707 / 623 / 653 / 593 of clip 2):** photo and model from the same
  camera are the same desk, 33.6 to 35.4 dB. Cameras with at least half of the desk's pieces in the picture (no hiding test), clip 1 (every
  2nd) / 2 / 3 / 4: 45 / 117 / 89 / 106, nearest 2.94 / 2.04 / 7.45 / 7.11 units. The view asks 0.36 of the detail filmed there.
- **Why it is noise = the direction, not missing footage.** Angle at each spot between the view and the nearest camera that has it in the
  picture: desk 24 deg, foreground 48, right 33, pile (pink thing) 66. Direction range the cameras saw each from (centre test, median):
  desk 15 deg, foreground 18, right 21, pile 5. Foreground = 1,187 pieces twice the usual size over a plain surface (photo sharpness 6 to 10).
  Right = 259 pieces 9 x the usual size (0.226 against 0.026 units), no camera of clip 2 has them, nearest that draws them 8.73 units away,
  and the view magnifies them 2.33 x beyond anything filmed. Clip 1 was only checked by geometry: it is not in this build.
- **Fade on (`&tidy=1`), LOOKED AT:** the streaks right and below dissolve into flat haze (picture 45.28 of 255 from fade-off); the desk and
  plant stay; the brown smear left of centre stays, dimmer. The link I gave the owner at 15:40 had `tidy=0`, so they flew with the fade off.
- **Next:** (1) the owner films the desk corner from two more sides and from close (the fix with evidence: every clip saw it from one side);
  (2) or test what software can do for a 24 to 66 deg step aside: this is the plan's off-path question, candidates A6 (generated repair, not
  run) and stronger depth guidance; (3) viewer loads the unpacked file (15:40 block). Nothing committed.


<!-- archived 2026-11-13 21:11Z by card-trim.py -->

## Current state (2026-11-13 15:40 — WHERE THE BLUR IS: not photo -> 3D on the filmed path (half a pixel); the site's packed file costs colour; START HERE in a FRESH session, then 14:55)
- **Owner, about 15:05: "can we make an algo to counter the blur from photo to 3d? ... the stove is clear in this photo"** (pasted a video frame).
  The frame is `frame_00915.jpg` (clip 3 = `IMG_1055.MOV`; camera index 514 in the three-clip bundles; thumbnail correlation 0.90).
- **New tool `owner_tools/photo_vs_model.py`** (known answer printed every run: a photo blurred by sigma 1.5 and moved (+1.50, -0.70) px reads back
  as 1.48 / (+1.62, -0.63) and 1.49 / (+1.51, -0.74)). ONE picture: photo beside the model drawn from the photo's own camera, per rectangle.
  ALL: every STEP-th camera on an 8 x 4 grid of windows: whole-camera offset, the part every camera of a clip shares (lens), blur sigma.
- **Frame 915 on `owner_room4_all3`, LOOKED AT (`owner_compare/_blur/f915_all3/crop_stove.jpg`, `pair.jpg`):** the 3D stove is the photo's stove,
  slightly softer. Whole picture 34.9 dB. Stove: 36.6 dB, model sharpness 0.59 of the photo, = the photo blurred by sigma 0.49 px, offset
  (-0.07, +0.14) px. Island: 31.6 dB, 0.60, 0.49 px. Microwave: 35.5 dB, 0.54, 0.51 px. **Stove and island are reproduced equally well here.**
- **120 cameras (every 10th of 1,200; `_blur/all_all3/shift.json`), clips 2 / 3 / 4:** blur sigma median 0.48 / 0.55 / 0.57 px (p90 0.67 / 0.80 /
  0.83); a whole camera off by median 0.08 / 0.07 / 0.11 px (p90 0.18 / 0.16 / 0.29); lens part median 0.08 px, worst window 0.59 px (a corner).
  So the cameras solved on half-size pictures are NOT a blur source, and photo -> 3D on the filmed path costs about half a pixel.
- **The site at that spot, LOOKED AT (`_blur/site_all3/cam_514_photofov.png`):** stove, microwave, fridge, cabinets, island all clear; the ceiling
  has yellow / purple blotches the direct render does not have. New tools `owner_tools/shot_at_camera.mjs` (stand on filmed camera I, photo
  overlay off; computes yaw / pitch itself because `state()` holds the pre-snap angles while snapped), `site_arms.mjs`, `site_vs_model.py`.
- **Site against the model drawn directly at the same view (`_blur/arms_all3/`, 1280 x 720, 60 deg; shot-to-shot floor 0.00):** the packed
  `scene.spz` drawn with the TRAINING rasteriser is already 3.96 of 255 from the model (stove 2.01, ceiling 3.85); the site 4.90 (2.66, 4.50).
  `haze=0` no change, `ext=1` 4.88, twice the pixel density 4.95. **So about four fifths of the site's loss is the packing (217 MB -> 19.6 MB),
  not the browser renderer.** Untried fix: let the viewer load `scene.ply` (`viewer/src/main.ts:227` loads `scene.spz` only).
- **CORRECTION (mine):** "stove side sharpness 30 against island 245" compared two different things (a dark, plain stove against a bright,
  cluttered island), so it does not show the stove is worse built. The fair measure (model against its own photo) is 0.59 against 0.60.
  "Software is exhausted, only new footage helps" was too strong and is withdrawn.
- **Still not explained:** why the stove side looks soft from the owner's saved view 4. Measured only: view 4 is 3.40 units from those pieces
  (nearest filmed camera 1.30), at least 9.4 deg from any filmed camera's direction (no hiding test, so a lower bound); island top 2.86 /
  1.19 units, 4.1 deg. No picture of the stove from between frame 915's spot and view 4 has been made.
- **Asked the owner for:** the address of a view where the stove looks blurry to THEM in `owner_room4_all3` (P key copies it).
  Link given: `http://localhost:5391/?bundle=owner_room4_all3&tidy=0&pose=0.6003%2C-0.0573%2C-0.6852%2C-0.6881%2C-0.1083%2Cf&fov=photo`.
- **Next:** (1) viewer loads the unpacked file, scored with `site_arms.mjs` + `site_vs_model.py` (bar: under the packed file's 3.96);
  (2) walk the camera from frame 915's spot to view 4 in steps and LOOK where the stove degrades. Nothing committed.

## Current state (2026-11-13 14:55 — both sharpness builds READ: no gain on the stove side; recommendation given = capture guidance; then 14:13)
- **`owner_room4_all3`** (three same-day clips, ALL 1,200 pictures): 877,006 pieces, 912 s, peak 8.7 GiB. **`owner_room4_all3_mcmc`**
  (`--mcmc --cap 2000000`): 2,000,000 pieces, 1,701 s, peak 10.3 GiB. Both linked in `viewer/public/`; neither opened in the browser.
- **LOOKED AT (`owner_compare/_clear/clear_sheet.jpg`, direct renders, views 4 / 2):** the stove side is equally soft in all three columns;
  the 2,000,000-piece build adds streaks low left by the stairs and a dark blob top left in view 2. Sharpness at view 4, three clips / all
  1,200 / 2,000,000 pieces: stove rectangle 30 / 36 / 25, island top 245 / 242 / 260, whole 71 / 69 / 76; view 2 whole 57 / 60 / 64.
  No run-to-run noise floor measured for these, so read as "no gain", with the picture agreeing.
- `clip_agree.py`, clips 2 / 3 / 4: all 1,200: median 32.7 / 33.2 / 32.7 dB, model sharpness / photo 0.73 / 0.54 / 0.54; 2,000,000 pieces:
  33.1 / 33.8 / 33.4 dB, 0.68 / 0.54 / 0.54 (600 pictures: 32.8 / 33.0 / 33.1 dB, 0.72 / 0.53 / 0.58). 0 % under 25 dB everywhere.
- **So twice the pictures and 2.3 x the pieces did not sharpen the stove side:** the footage is the remaining lever with evidence behind it.
- **The kitchen cannot be walked:** every `owner_room4*` bundle has `walk: false` ("the dominant surface lies below only 24 to 36 % of the
  path cameras (need 50 %)", floor-patch strength 0.25 to 0.27), so the viewer starts flying. The floor was barely filmed.
- **Owner pasted a five-system vision** (core / capture guidance / scene understanding / game layer / generated extension, plus a test agent)
  and asked what to work on next. **Recommended: capture guidance as one closed loop on the kitchen** (a "film this next" map and shot list
  -> the owner films about a minute: stove / fridge side from half the distance, and the floor -> rebuild -> same views, same numbers).
  Awaiting the owner's go. Parts that exist: `owner_tools/coverage_map.py` (direction range only; last run on the single-clip scene),
  `onpath_region.py` (detail filmed per piece), `clip_agree.py`, `evidence.bin`. GPU queue empty after 14:50. Nothing committed.

## Current state (2026-11-13 14:13 — COMBINED fade rule built (evidence x aim on the evidence fan); two sharpness builds queued; START HERE in a FRESH session, then 13:56)
- **Owner, about 14:00: "do ... can we make [everything else] clear the same way you did with the island? you combine the rules too".**
- **Combined rule, scored on the same five hold-outs (`_rating/eval6.txt`), J = catch - damage:** mean of the four off-path runs / the two corner-clip
  runs / next to the path: evidence alone +0.277 / +0.310 / +0.010 · old pair (centre soft x aim) +0.192 / +0.307 / -0.086 · evidence x aim on the
  old range +0.294 / +0.339 / +0.003 · **evidence x aim on the weighted fan +0.322 / +0.385 / +0.011** (adopted by the rule fixed beforehand: beats
  evidence alone off the path, no worse near it, beats the simpler variant by more than 0.02). Spearman (error against share faded per pixel):
  +0.47 / +0.23 / +0.48 / +0.37: **the plan's 0.5 bar is still NOT met**, so the fade stays an opt-in style.
- **Built:** `evidence.bin` is now 6 bytes per piece (looks code, misfit, fan degrees, mean direction x y z; `fan_angle_deg`, `unpack_fan`; the 2-byte
  form still loads). Viewer with `?tidy=1`: evidence fade x the aim rule reading the evidence fan + direction (`A.evFan`); `?fade=old` = older pair.
  `tests/test_export_evidence.py` 7 tests; with the two other export test files 21 passed; `tsc` exit 0.
  Evidence rewritten for `full_build/bundle` and `three_build/bundle` (median fan 48 / 47 deg).
- **In the browser, `owner_room4_full&tidy=1`, LOOKED AT (`_rating/comb_v4/ev.png`):** floor and island sides solid, **the junk patch low left is gone**
  (soft haze in its place); stove side unchanged. Picture 3.61 / 10.47 / 4.72 of 255 from fade-off at views 4 / 3 / 2. With a black backdrop
  (`&haze=0`) the viewer equals a direct render of the formula to the noise floor (4.56 against 4.65; `owner_tools/ev_render.py`).
- **Why the island is clear and the stove side is not, same-day clips only (`three_v2`, `onpath_region.py`):** island top: nearest camera that draws it
  1.14 units away, best filmed detail 767 px per unit, photo sharpness 25 to 41 in the crops, model 57 to 81 % of the photo. Stove side: 2.02 units,
  433 px per unit, photo sharpness 15 to 20, model 31 to 66 %. The island was filmed from about half the distance with about twice the sharpness.
- **RESUME HERE after a `/clear` (14:28):** `owner_room4_all3` finished building (exit 0, linked); `owner_room4_all3_mcmc` was still training.
  Neither has been looked at. When `tools/gpuq.py status` shows both done: `bash runs/make/owner_room4/after_clear.sh` (safe to rerun: renders,
  per-clip scores, sharpness table, `owner_compare/_clear/clear_sheet.jpg`), then LOOK at the sheet against the three-clip column and report
  to the owner whether either build sharpens the stove side. Owner was told: the island is clear because it was filmed from half the distance
  with twice the sharpness; filming the stove / fridge side the same way is the fix with evidence behind it.
- **Queued 14:04 (`job_clear.sh`), NOT read yet:** `owner_room4_all3` (three same-day clips, ALL 1,200 pictures) and `owner_room4_all3_mcmc`
  (same + `--mcmc --cap 2000000`); a background step renders views 4 / 2, runs `clip_agree.py`, writes `owner_compare/_clear/clear_sheet.jpg`.
  Compare against `owner_room4_three` (600 pictures, 868,041 pieces; stove rectangle sharpness 30, island 245 at view 4).

## Current state (2026-11-13 13:56 — FADE OFF BY DEFAULT; new EVIDENCE rating built, scored on held-out photos, in exporter + viewer; then 12:50)
- **Owner, about 13:15: "turn fade off for default and do deep research on how to design the rating properly and implement the rating system".**
- **Fade off by default (`viewer/src/main.ts`):** `?tidy=1` or the T key turns it on (the base layer follows it). Browser: new default = the earlier
  fade-off shot (0.000 of 255), `?tidy=1&fade=old` = the earlier default (0.000). `tsc` exit 0.
- **Research (web, sourced brief in the session; wiki log has the gist):** published per-piece ratings are sums or maxima of blending weight
  (LightGaussian, RadSplat) or Fisher scores (PUP 3D-GS, FisherRF); none is a centre test, none measures view-angle spread, none was tested on
  "rear layer of a real surface against junk". Protocol to use: held-out photos, error against rating (Spearman, sparsification, catch / damage).
- **Bench: `runs/make/owner_tools/rating_eval.py OUT.json NEAR_RUN OFF_RUN...`** (run with `PYTHONPATH=.`). Per hold-out run: every candidate rating
  from the TRAIN cameras; on the held-out photos GOOD pixels (error <= 2.2 of 255) and BAD (>= 11.6) (median / 95th percentile of the near-path
  run `owner_holdout/depth/every8`); **catch** = share of the weight on BAD pixels the fade removes, **damage** = same on GOOD, **J = catch - damage**.
  Five hold-outs: `owner_holdout/depth/{every8,gap,end}` (clip 1, half size) and NEW `owner_room4/leave4`, `leave2` (one corner clip held out,
  full size, 400 train / 200 test pictures; `job_leave_clip.sh K`). Results: `owner_compare/_rating/eval5.txt` / `.json`.
- **Today's rating (centre test), fade as the viewer applied it (soft x aim):** J gap +0.07, end +0.08, leave4 +0.32, leave2 +0.29, near path -0.09;
  it removes 30 to 91 % of the held-out picture. Camera-count variants (drawn >= 1 px, share shown, weight against own best, effective cameras):
  no better near the path (best +0.19). **Direction range does help FAR off the path** (weighted fan x aim: leave4 +0.39, leave2 +0.35) and hurts near it.
- **NEW rating = evidence (`afterframe/export/evidence.py`, `evidence.bin`, 2 bytes per piece, beside the unchanged `support.bin`):**
  `looks_sr` = sum over train cameras of blending weight / focal^2 (steradians; 0 = never drawn) and `misfit` = error of the TRAINING photos where the
  piece is drawn. Viewer: footprint the piece asks for now (`footprint_sr`, same unit) -> share = footprint / (looks + footprint); fully drawn up to
  `EV_SHARE[0]`, gone at `[1]`; replaces soft + aim when the bundle has the file (`?fade=old`, `?ev=lo,hi`). `bundle.py` writes it (`--no-evidence` skips).
  **Limits (0.1, 0.4) by a rule fixed beforehand** (best mean J on leave4 + leave2: 0.31; not negative on gap / end): J gap +0.39, end +0.10,
  leave4 +0.26, leave2 +0.36, near path +0.01; mean of the four off-path runs 0.28 against 0.19 for today's.
  **Plan's bar (Spearman >= 0.5 with held-out error) is NOT met:** share +0.45 / +0.18 / +0.36 / +0.57 (gap / end / leave4 / leave2); `misfit` alone
  +0.51 near path, +0.42 / +0.37 / +0.29 / -0.05. So the fade stays a style, off by default; honest mode still reads `support.bin`.
  Caveat: only 1 to 3 % of the corner-clip hold-outs' pixels are GOOD, so damage there rests on few pixels.
- **In the browser, `owner_room4_full` + `&tidy=1`, LOOKED AT (`_rating/final_v4/ev.png`, `final_v3/ev.png`):** floor and island sides stay solid
  (picture 3.00 / 3.83 of 255 from fade-off at views 4 / 2; the old fade: 12.07 / 12.04); the junk patch low left is dimmer, not gone; at view 3
  (eye inside the ceiling's pieces) the fog turns into ragged streaks (9.00 from fade-off): not better there. Viewer = direct render of the formula
  (`owner_tools/ev_render.py`) within 7.0 of 255 (floor 4.65; the viewer's backdrop is haze, the render's black). Evidence written for
  `owner_room4/full_build/bundle` and `three_build/bundle` (20 s each; 20.7 % / 19.6 % of pieces are never drawn by any train camera).
- **Tests:** `tests/test_export_evidence.py` 5 new (packing, footprint known answers, one piece alone = its footprint, hidden behind opaque / half
  see-through, misfit = photo error); with `test_export_support.py` + `test_export_bundle_meta.py`: 19 passed.
- **Next candidates:** evidence fade x aim rule on the weighted fan (best far off the path) scored on the same five runs · `misfit` as a second factor ·
  honest mode on evidence (owner's call: it changes what "not filmed" means) · the softness (more pieces, all 1,200 same-day pictures).
- **Nothing committed.** New / changed repo files: `afterframe/export/evidence.py`, `tests/test_export_evidence.py`, `afterframe/export/bundle.py`, `viewer/src/main.ts`.


<!-- archived 2026-11-13 19:52Z by card-trim.py -->

## Current state (2026-11-13 12:50 — both confirming tests READ; then 12:20 for the measurements)
- **Floor: cause CONFIRMED, fix NOT found.** `owner_room4_full_drawn` (rating = cameras that draw a piece with >= 1 px; job took 6 s) with the fade ON,
  LOOKED AT (`_room4_full_tidy/v4_drawn/default.png`): floor solid; picture within 1.37 / 0.91 / 1.23 of 255 of the fade-off picture at views 4 / 3 / 2
  (old default: 12.07 / 8.19 / 12.04); the fade removes 0 to 1 % of the floor rectangles (was 26 to 55 %). **Control FAILED:** the low-left blob is
  back (fade removes 23 % of it, was 86 %). The 1 px rule is too lenient at full size: it equals switching the fade off, and it marks 57 % of
  all pieces weak (tiny ones, 1.1 % of the filmed weight) while un-hiding junk. Whole-scene number for the CURRENT rating: the soft rule removes
  pieces carrying 22 % of the weight the filmed cameras themselves draw. In today's numbers the direction range of the DRAWING cameras separates
  blob (39 to 72 deg) from floor / island side (111 to 180 deg): one blob, one view, NOT tuned into a rule.
  **Next for this:** design the rating on several junk patches and several good surfaces (candidates: share shown, direction range of drawing
  cameras, centre test OR drawn test); it changes `afterframe/export/support.py` = the honesty layer's input, so the owner decides.
- **Stove side: the day-old clip explains the dark streaks, NOT the softness.** `owner_room4_three` (first clip left out: 600 pictures, 868,041
  pieces, 801 s, 5.3 GiB), LOOKED AT (`four_vs_three.jpg`, `three_v4_browser/tidy0.png`): fridge, wall above the counter, upper cabinets and
  microwave are clean and recognisable, the black streaks are gone; things on the counter and the stove front are as soft as before.
  Sharpness in the stove rectangle at view 4 (direct render): 32 with four clips, 30 with three (no gain; no seed-to-seed noise floor measured).
  Clips 2 / 3 / 4 against their own pictures: median 32.8 / 33.0 / 33.1 dB (with clip 1 in: 31.8 / 31.7 / 31.2), 0 % under 25 dB;
  model sharpness / photo 0.72 / 0.53 / 0.58 (was 0.77 / 0.61 / 0.56: no gain). The blob low left is in both builds.
  **Still open for the softness:** the model is softer than its own training photos everywhere (0.5 to 0.8 of the photo), the photos of that side are
  darker and softer than the island's (photo sharpness 15 to 17 against 26 to 40 in the crops), piece count FELL to 868 k with fewer pictures,
  600 of 1,200 same-day pictures used. Untried: lower grow threshold / `--mcmc --cap`, all 1,200 pictures, `--exposure`.
- **Owner's links (view 4):** three clips, fade off: `http://localhost:5391/?bundle=owner_room4_three&pose=-2.6286%2C-1.5163%2C3.7190%2C2.4802%2C-0.5503%2Cf&tidy=0` ·
  four clips: `bundle=owner_room4_full` · re-rated: `bundle=owner_room4_full_drawn` (fade on). The default (fade on) still erases floor in `_full` and `_three`.
- **Base layer:** `base` -> `base_fine` also in `owner_room4_depth` (12:48, same cloud file, that bundle NOT looked at; built 12:31, 1,115,450 pieces, not judged).
- **New tools (`runs/make/owner_tools/`, git-ignored):** `fade_probe.py`, `hidden_probe.py`, `drawn_probe.py`, `onpath_region.py`, `clip_agree.py`,
  `support_drawn.py`; jobs `owner_room4/job_support_drawn.sh`, `job_three_build.sh`. Run with `PYTHONPATH=.`. GPU queue empty at 12:48. Nothing committed.

## Current state (2026-11-13 12:20 — WHY the floor and stove side smear: two causes found and measured; then 12:00)
- **Owner, 12:04: "why the stove side and floor smear, beginning with the viewer's fading rule switched off".** All on `owner_room4_full`,
  the owner's saved views 2 / 3 / 4; pictures and numbers in `runs/make/owner_compare/_room4_full_tidy/`.
- **Fade off (`&tidy=0`), LOOKED AT (`v4/`, `v3/`, `v2/` `default.png` against `tidy0.png`):** the floor around the island is a solid dark floor
  and the island's side panels are there; with the fade on both dissolve into grey haze. The stove side stays soft either way.
  Split (`v4_split/`): the SOFT rule alone gives the default picture (2.39 of 255 from it); the aim rule alone keeps most of the floor.
- **FLOOR = the viewer hides real pieces (rating bug).** `owner_tools/fade_probe.py` (direct render = browser shot to 4.65 of 255; fade scale 12.07):
  the soft rule removes 34 % (floor left of the island), 26 % (aisle), 55 % (foreground) of the drawn weight; island top 14 %, stove side 18 %.
  Those pieces are rated "0 cameras, 0 deg" in `support.bin`, yet `drawn_probe.py` (100 of 800 cameras) finds them DRAWN by a median 11 to 42
  of 100 cameras over 111 to 180 deg, like their neighbours rated strong; none is drawn by no camera. `hidden_probe.py`: their centres sit
  6 to 8 % behind the drawn depth even in the best camera, about 0.10 units (2.5 spacings) under the top floor layer: a second layer the cameras
  do see through the first. `support.py`'s centre-depth test calls that layer hidden (its own docstring for `compute_contribution` says so).
  **Control:** the bright blob low left in view 4 is rightly faded (shown 7 to 16 % in filmed pictures, range 39 to 72 deg; aim rule removes 86 %).
- **STOVE SIDE = the scene is wrong there; first clip against the other three.** Clip 1 was filmed 2026-11-12 09:44, clips 2 to 4 on
  2026-11-13 10:07 to 10:09 (`ffprobe`). LOOKED AT (`clip1_vs_new/sheet.jpg`, `v4_probe/onpath_stove_side.jpg`): on the 12th a foil tray of
  food is on the stove and other things stand by the toaster; on the 13th the stove top is bare. Clip 1's frames there are also motion-blurred.
  `clip_agree.py` (model against its OWN training pictures, 50 cameras per clip): clip 1 median 29.3 dB, p10 24.5, 18 % under 25 dB,
  model sharpness 0.39 of the photo; clips 2 / 3 / 4: 31.8 / 31.7 / 31.2 dB, p10 30.0 / 30.3 / 26.8, 0 / 0 / 2 % under 25, 0.77 / 0.61 / 0.56.
  7 of the 8 worst cameras are clip 1's. Brightness photo / model is 0.99 to 1.005 in every clip (no brightness gap in this measure).
  Not a detail limit: view 4 asks 0.22 of the best filmed detail there (`onpath_region.py`).
- **View 3's fogged right third:** the eye is 0.27 units (6.7 spacings) from 16 big pieces (51 spacings from the nearest filmed camera): the saved
  spot sits in the ceiling's pieces. Not the floor / stove question.
- **QUEUED 12:16 (ids in `runs/make/owner_room4/jobid_*`), both fixed before any result:**
  1. `owner_room4_support_drawn` (`owner_tools/support_drawn.py`): hard-link copy of the bundle rated by cameras that DRAW each piece
     (>= 1 px of weight, `compute_contribution`'s existing definition) -> `owner_room4_full_drawn`. Read: floor at views 2 / 3 / 4 with the fade ON;
     the blob must still fade.
  2. `owner_room4_three_build` (`job_three_build.sh`): the full-size recipe with clip 1's 200 pictures left out (600 of 800) -> `owner_room4_three`.
     Read: stove side at the same views (same coordinates), `clip_agree.py` for clips 2 to 4.
- **Base layer made opt-in (mine, 12:20):** `owner_room4_cloud_fuse` wrote the fine-cloud layer as `base` into `owner_room4` (12:05) and
  `owner_room4_full` (12:16); LOOKED AT (`v2_base/`, `v4_base/`): dark and bright blobs over well-built surfaces, 23.91 of 255 from the picture
  before. Renamed to `base_fine` in both `scene.json` (`&basev=fine` shows it); default equals the earlier picture again (0.000).
  `owner_room4_depth` (building) will write its own `base`: rename it the same way before judging.

## Current state (2026-11-13 12:00 — `owner_room4_full` built and LOOKED AT; then 11:43 / 11:25 / 11:15)
- **`owner_room4_full` (four clips, 800 full-size 1914 x 1074 pictures, `--thin 1.0 --needle 1.0 --depth-inv`):** 30,000 steps, 901 s, peak 6.8 GiB,
  **1,130,479 pieces (the half-size quick build ended at 1,138,488: full-size pictures did NOT add pieces)**, bundle linked, 59.5 fps.
- **LOOKED AT beside the quick build (`owner_compare/_room4_full/v4_sheet.jpg`, `v4_zoom.jpg`; views carried with a median 0.9-spacing fit error):**
  walls and the stair-rail side are cleaner (fewer dark streaks: depth guidance); **the island is readable in both and about equally sharp**
  (skillet, sink, tap, bottles, towel); **the stove / counter side on the right and the floor in the foreground are still smeared in both.**
  Variance of the Laplacian quick -> full: view 2 273 -> 272, view 3 285 -> 353, view 4 469 -> 496 (small). Views 2 and 3 sheets made, not looked at.
- **So the two fixes did different amounts:** more clips = the large gain (island from smear to readable); full-size pictures + depth = a small gain.
  **Untested suspects for the remaining softness / smear:** the piece count did not grow with picture size (densification settings; try a lower
  grow threshold or `--mcmc --cap` with a higher cap), 800 of 1,599 pictures used, the viewer's tidy fade on the right side (compare `&tidy=0`),
  brightness differences between the wide-lens clips and the first clip (`--exposure`), and no clump probe has been run on any four-clip scene.
- **Queue at 12:00:** `owner_room4_cloud_fuse` running (fine cloud, then base layers into `owner_room4` and `owner_room4_full`), then
  `owner_room4_depth_build` (-> `owner_room4_depth`, writes its own base layer). Nothing else armed; no waiter scripts running.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_full&pose=-2.6286%2C-1.5163%2C3.7190%2C2.4802%2C-0.5503%2Cf` (view 4) ·
  `...&pose=-4.4249%2C-1.5201%2C3.6144%2C2.3352%2C-0.1615%2Cf` (view 3) · same poses work with `bundle=owner_room4`.
- **Uncommitted (owner has not asked):** everything since 2026-11-12, incl. `depth_fuse` (region colour, per-photo lens, check points), `depth_align`
  (local field, fit points, `tracks_of`), `base_layer`, viewer `?basev=`, `owner_tools/{prepare_full,pose_transfer}.py`, `judge_scene.sh`, `base_versions.mjs`.

## Current state (2026-11-13 11:43 — full-size build failed on a depth-fit bug, FIXED and resubmitted; START HERE, then 11:25 / 11:15)
- **11:31: `owner_room4_full_build`, `_depth_build`, `_cloud_fuse` all failed at once** ("no reliable map of a training photo"; fuse exit 7; nothing
  written, no bundle touched). **Cause (mine):** a several-source `prepared` scene is written with cameras and points only (no photo-to-point
  records), so `depth_align.visible_points` found 0 points per photo and marked all 1,599 unreliable. The first quick scene was not affected.
- **Fix (uncommitted):** `depth_align.tracks_of(scene, rec)`: when the scene records no matches, read WHICH points each photo saw from the scene's own
  `sfm/sparse/0` (same names, poses, points); `visible_points(..., seen=)`; `depth_fuse`'s known-answer check uses it too. Single-clip default
  path re-run: still identical to `aligned_all.npz`. 22 tests in the two depth files pass.
- **Four-clip depth fit now:** 1,585 of 1,599 photos reliable (2 too few points, 3 scale out of band, 9 held-back error over 10 %), 1,217 points per
  photo, held-back median error 4.00 % (scale + offset) and 2.98 % with the field (better in 1,577 photos).
- **Resubmitted 11:41, in this order (ids in `runs/make/owner_room4/jobid_*`):** `owner_room4_full_build` (training, 800 full-size pictures, depth
  guidance) -> `owner_room4_cloud_fuse` (fine cloud + base layers, 4,000,000, into every bundle that exists then) -> `owner_room4_depth_build`
  (writes its own base layer). No waiter scripts are left running.
- **Then:** `bash runs/make/owner_tools/judge_scene.sh owner_room4_full runs/make/owner_room4/full_build/bundle runs/make/owner_compare/_room4_full`
  and LOOK at it beside `_room4/` (same three views); read `full_build/model/metrics.json` (`peak_vram_gib`, pieces).

## Current state (2026-11-13 11:25 — FIRST FOUR-CLIP SCENE LOOKED AT: the island reads; START HERE, then 11:15)
- **Owner, 11:18: "it still looks garbage"** (about the link to the OLD single-clip scene `owner_land1_thin4`; true there).
- **`owner_room4` first quick build (half-size pictures, `make --thin 1.0`, no depth guidance, no base layer yet):** trained 494 s, 1,138,488 pieces,
  peak 4.0 GiB, wiring check passed (margins 10.7 to 20.3 dB); bundle done 11:22; 59 to 60 fps.
- **LOOKED AT (`owner_compare/_room4/v4_sheet.jpg`, `v3_sheet.jpg`; `owner_tools/judge_scene.sh NAME BUNDLE OUT` = pose transfer + shots):**
  from the owner's views 4 and 3 **the island is a recognisable island**: white worktop, sink, tap, spray bottle, towel roll, skillet, chairs,
  the stair rail, the map on the wall, pendant lamps. In the old scene the same views are a smear. **Still wrong:** the floor in the foreground and
  the right side (stove, counters) are smeared with dark streaks; fog where the eye is close to a wall (right third of view 3); streaks by the rail.
  The views are carried over approximately: the two camera solves differ by a median 1.8 camera spacings (p90 4.3, max 5.3) after the best fit.
  View 2 shot, sheet not looked at. No clump probe run yet (`blocked_probe.py` + `multi_split.py`).
- **Carried views in the new scene:** v4 `?bundle=owner_room4&pose=-2.6289%2C-1.5165%2C3.7194%2C2.4802%2C-0.5501%2Cf` ·
  v3 `...pose=-4.4255%2C-1.5203%2C3.6147%2C2.3352%2C-0.1614%2Cf` · v2 `...pose=-2.5374%2C-0.2862%2C2.3587%2C1.9638%2C-0.1782%2Cf`.
- **Still to come, detached (see 11:15):** depth maps + fits -> `owner_room4_full` (full-size + depth guidance) -> `owner_room4_depth` -> fine cloud
  -> base layers into every bundle. Judge each with `judge_scene.sh`; compare `owner_room4_full` against `owner_room4` at the same three views.


<!-- archived 2026-11-13 17:21Z by card-trim.py -->

## Current state (2026-11-13 11:15 — FINER CLOUD built and measured; four-clip cameras done, builds running DETACHED; START HERE, then 10:45)
- **Owner, 10:55: "what could we do to increase spatial fidelity of the cloud" -> "do that"** (local depth correction + tighter agreement, then every pixel).
- **Built, uncommitted, opt-in (defaults unchanged: `depth_align` with no flags reproduces `aligned_all.npz` exactly):**
  - `depth_align --local` (`fit_local`, `read_field`, `local_field`): after scale + offset, a smooth correction field per photo (8 x 5 control
    values, smooth 0.3, ridge 0.1, clip 0.8 to 1.25; all fixed before any number). `--fit-points even|odd` fits on half the camera solve's
    points; `depth_fuse --check-points odd|even` checks the cloud on the other half (an untouched known answer).
  - First clip, held-back points (never in the fit): **median depth error 3.71 % -> 2.60 %, better in 386 of 392 photos.**
  - Agreement rule by a rule set before the number (3 % x 2.60 / 3.71, to the nearest 0.5 %) = **2 %**.
- **Cloud arms on the first clip, all scored on 14,829 ODD points the fit never saw (`owner_land1_depth/fine/job_arms.sh`):**
  `a0` so far (3 %, every 2nd pixel, cell 0.25): 4.53 M points, off the surface 0.262 % of depth (median), worst tenth 2.22 %, 76.4 % of points have cloud within 1 spacing
  `a1` + correction: 4.13 M, 0.257 %, 1.80 %, 79.9 % · `a2` + 2 %: 3.99 M, 0.246 %, 1.85 %, 79.2 % · `a4` 1 % (NOT the rule's value): 3.58 M, 0.262 %, 1.99 %, 77.7 % (too strict: loses)
  **`a3` = a2 + every pixel + cell 0.125: 20.47 M points, 0.175 %, 1.80 %, 81.4 %.**
- **Production form (`job_fuse_fine.sh` -> `fused_fine.npz`, maps fitted on all points, region colour, 32 cells = 4 spacings):** 20,336,316 points.
  Bundle `owner_land1_thin4`: **`base` = fine (2,494,719 splats, cell 0.0299, budget 4,000,000, 19.9 MB)**, `base_region` = the 10:25 layer
  (`&basev=region`), `base_dot`, `base_mean`. Browser: default equals the fine shot (0.000), `&basev=region` equals the earlier default (0.000); 56 to 59 fps.
- **LOOKED AT (`owner_compare/_cloud_fine/v4_sheet.jpg`, `v4_zoom.jpg` = clouds drawn directly; `_base_fine/v4_sheet.jpg` = viewer):** drawn directly the
  fine cloud is visibly crisper (stove, door, window, far room, edges), with some new small holes; in the viewer the gain is modest (right side
  clearer, left wall slightly patchier: smaller dots do not bridge sparse spots); **the island top is still unreadable in both** (first clip only).
- **Tests 11:12:** eleven CPU files 89 passed + 1 skipped (2 new in `test_recon_depth_align.py`), `tsc` exit 0.
- **Four-clip cameras DONE 11:11 (56 min): 1,599 of 1,600 frames in ONE scene (399 / 400 / 400 / 400), reprojection 0.70 px.** The three new
  clips are WIDE-lens (focal 438 px against 820 at 960 px width). Full-size twin written: `prepared_full/` 1914 x 1074, 1,599 pictures,
  train list 800; full picture reduced against the half-size one: shift 0.1 to 0.5 half-size pixels, match 0.93 to 0.97.
- **Running / armed, all detached:** `make_owner_room4_model` (half size, started 11:13) -> bundle -> `owner_room4` -> `job_cloud.sh` (REWRITTEN: maps +
  `aligned.npz` for the trainer + `aligned_local.npz` for the cloud) · `after_cloud2.sh` -> `job_full_build.sh` (`owner_room4_full`) + `job_depth_build.sh`
  (`owner_room4_depth`) · `after_all.sh` -> `job_cloud_fuse.sh` (fine settings, every 2nd photo, every pixel) -> base layers (4,000,000) into every bundle.
- **NOT judged yet: any four-clip picture.** Use `pose_transfer.py`, `base_versions.mjs`, `blocked_probe.py` + `multi_split.py`.
- **Trap 11:12 (cost 2 minutes of GPU idle):** a waiter that loops on `pgrep -f PATTERN` is kept alive by ANY process whose command line contains
  PATTERN, including my own background shells that mention it. Wait on FILES, not on `pgrep -f`; never put a waiter's pattern in another command's text.

## Current state (2026-11-13 10:45 — owner's bar restated; HALF-SIZE training found; full-size four-clip build armed; START HERE, then 10:25)
- **Owner, 10:35 / 10:38 (angry, and right):** the island was filmed several times in the new clips; no separate clip per object; "stop here"
  was NOT an instruction to stop. **The bar: every space that was FILMED must look clear when stepping off the path. Spaces not filmed do not matter.**
- **Found 10:41: every owner scene so far was trained on 960 x 540 pictures** (`make` default `--long-side 1600` halves a 1920 px clip:
  a quarter of the phone's pixels; `--long-side 1920` keeps it whole). A direct cause of softness everywhere, on the path too.
- **Overnight hold-out rows read (`holdout_table.py --against depth`):** `sh1` (colour cap) 30.83 / 18.11 / 15.17 dB and `sharp` (sharp frames only)
  29.92 / 15.02 / 15.48 (every8 / gap / end) are both worse than `depth` (32.35 / 19.45 / 17.29) on every split; neither is kept. `depth` stays the recipe.
- **Four-clip camera search (`runs/make/owner_room4`, started 10:15):** at 10:44 1,203 of 1,600 frames in ONE scene (clip 1: 182, clip 2: 397,
  clip 3: 399, clip 4: 226 so far), in a long global adjustment; still running, nothing final.
- **Armed behind it, all detached (logs in the run folder):**
  1. `after_cameras.sh`: `make --thin 1.0` (half-size model + bundle) -> `viewer/public/owner_room4` -> `job_cloud.sh` (depth maps, fit, cloud by region) -> base layer.
  2. `after_cloud2.sh` (replaced `after_cloud.sh`): `owner_tools/prepare_full.py` (NEW: full-size twin of the solved scene from
     `frames_full/`, same 1,600 picks at 1920 x 1080, lens scaled x2; train list = every 2nd placed picture per clip, fixed before any result)
     -> queue `job_full_build.sh` (full size + `--thin 1.0 --needle 1.0 --depth-inv`) -> `owner_room4_full`; then `job_depth_build.sh`
     (same recipe, half size, for the comparison) -> `owner_room4_depth`. `prepare_full.py` prints its own known answers; NOT run yet.
- **To judge (nothing judged yet):** `owner_tools/pose_transfer.py OLD_BUNDLE NEW_BUNDLE NAME VIEW.json...` carries the owner's saved views into
  the new scene (tested old-on-old: error 1e-14 spacings); `base_versions.mjs` for shots; `blocked_probe.py` + `multi_split.py` for clumps
  (the two-clip scene of 11-12 failed that way). Full-size pictures on the card: about 6 MB each, so watch `peak_vram_gib`.
- **Trap hit 10:43:** `pgrep -f NAME` + `kill` in one command killed the command's own shell (exit 144); the stale waiter did die. Kill by a PID read in a SEPARATE command.

## Current state (2026-11-13 10:25 — colour by REGION built and looked at; four-clip scene building DETACHED; START HERE, then 22:55)
- **Owner, 10:10: "i prefer grain and I took 3 new videos of the room from each corner and pick the best photo per region instead of per dot".**
- **Colour by region: built, uncommitted, opt-in.** `depth_fuse --color region` (`color_by_region`, after the `best` cloud): space cut into
  cubes of `REGION_CELLS` 16 cloud cells (4 camera spacings); every photo scores every region (sum over the region's points it SEES, depth
  within 3 %, of cos(normal, line to camera) / depth^2); a region's choice also counts `REGION_SHARE` 0.5 x its 6 neighbours' scores; best
  `REGION_TOP` 4 photos kept; each point takes the pixel of the first of them that sees it, else its old colour. Positions untouched.
  All three settings fixed before any picture. Cloud file gains `rank`, `photo`. Also: `fuse` / CLI take ONE LENS PER PHOTO (several clips).
  - Clip (`runs/make/owner_land1_depth/job_fuse_region.sh`, small lane) -> `fused_region.npz`: 9,240 regions; **80.7 % of points take
    their region's first photo**, 6.0 / 2.9 / 1.8 % the 2nd / 3rd / 4th, 8.6 % keep the old colour; 387 of 392 photos are some region's
    first; touching regions with the same first photo: 33.6 %.
  - Bundle `owner_land1_thin4`: `base` = region (default, 1,307,647 splats), `base_dot` = last night's per-dot best (`base_dot.ply`
    byte-identical to last night's `base.ply`), `base_mean`. Viewer: `?basev=NAME` draws `scene.base_NAME` (`dot`, `mean`); `tsc` exit 0.
  - **LOOKED AT (`runs/make/owner_compare/_base_region/v4_sheet.jpg`, `v4_zoom.jpg`, `v3_sheet.jpg`; `owner_tools/base_versions.mjs`):**
    the speckle on the big left wall and floor is mostly gone against per dot, edges stay crisper than the mean; mottled patches remain where
    regions change photo; **the island top is still an unreadable smear in all three** (no photo of this clip looked down on it).
    Browser: `&basev=dot` equals last night's shot (0.000); region vs dot 6.43 / 4.09 / 4.37 of 255 at views 4 / 3 / 2. No sharpness number claimed.
- **Tests 10:23:** last night's eleven CPU files, 87 passed + 1 skipped with the GPU hidden (3 new in `test_recon_depth_fuse.py`: one photo
  per region with a per-dot control arm; hidden-point + own-lens with a wrong-lens control arm; one lens per photo = one lens for all).
  `tests/test_cand_table.py::test_manifest_from_real_job_lists_equals_todays_garden_manifest` FAILS when the whole folder is run (benchmark
  manifest against `runs/` job lists; no file of this work touches it; not investigated).
- **The three new clips** (`~/Downloads/IMG_1054/1055/1056.MOV`, copied to `data/owner/corners/`; 25 s living room, 29 s INTO the kitchen
  LOOKING DOWN ON THE ISLAND, 16 s dining end + island from above; landscape, wide lens; sheet `owner_compare/38_corner_clips_frames.jpg`,
  looked at). Treated as build footage (the owner brought them for this), NOT the sealed pass B.
- **Four-clip scene, running DETACHED (survives the session):** `runs/make/owner_room4/` = first clip + the three, 400 frames each (1,600).
  `cameras.sh` (joint camera search, started 10:15, log `detached.log`) -> `after_cameras.sh` (waits, log `after_cameras.log`): `make ... --thin 1.0`
  (model + bundle through the GPU queue) -> link `viewer/public/owner_room4` -> `job_cloud.sh` (queue: depth maps -> fit -> cloud by region,
  into `depth/`) -> base layer (1,500,000). **Nothing of it read yet.** To read: `make.json` cameras `per_source` (placed per clip),
  `after_cameras.log`, then `blocked_probe.py` + `multi_split.py` (the two-clip scene of 11-12 FAILED with opaque clumps: check for them),
  then LOOK in the viewer: `http://localhost:5391/?bundle=owner_room4`. No depth guidance in this build (`make` has no switch for it).
- **Still open from last night:** picture job for the `fused` rows (needs the owner's word) · overnight recipe ladder (no go given) ·
  hold-out table and sheets 36 / 37 / 38 not on the comparison page · three-view / five-camera check not rerun at 1.3 million points.

## Current state (2026-11-12 22:55 — base layer coloured from the ONE BEST LOOK per point: built, a trade of blur for grain; START HERE, then 22:42 / 22:35)
- **Owner, 22:44: "do it"** (colour the base from the single best photo per point instead of the mean of about 22). Built, uncommitted, opt-in:
  - `depth_fuse --color best` (`fuse(color=)`, `merge_grid(quality=)`): a kept point keeps its OWN photo's pixel; a grid cube takes the colour of
    the member with the highest quality = cos(normal, line to its camera) / depth^2; the cloud file gains `quality`. Positions and keep rule
    unchanged. Rule fixed before looking. `base_layer.thin_cloud(quality=)` picks the same way when thinning; `--name` writes a second layer.
  - Clip (`runs/make/owner_land1_depth/job_fuse_best.sh`, small lane) -> `fused_best.npz`: 4,527,288 points, **positions identical to
    `fused.npz` (max difference 0.0)**, 62.67 % kept, colours differ by a mean 20.2 of 255.
  - Bundle `owner_land1_thin4` now holds `base` (best look, 1,307,647 splats, 11.3 MB) and `base_mean` (mean colours, same points, 11.0 MB).
    Viewer: `?basev=mean` draws `base_mean` (`tsc` exit 0). Checked in a browser: `&basev=mean` equals the earlier mean-colour shot (0.0),
    the default equals the best-colour shot (0.0), the two differ by 10.44 of 255; 58 fps.
- **Result at the owner's fourth view, LOOKED AT (`_owner_view/v4/base_best/compare.jpg`):** variance of the Laplacian 342.7 -> 372.9, mean
  horizontal step 2.69 -> 3.09. **But the picture shows GRAIN, not readable detail:** neighbouring cubes take different photos, so walls
  and the worktop are speckled light / dark; colours on the island are more distinct, nothing on it became readable. The numbers count the grain
  as sharpness, so they do not support "sharper". Not "fixed". Which version reads better is the owner's call (B = layer off, `&basev=mean`).
- **Tests 22:54:** eleven CPU files, 84 passed + 1 skipped with the GPU hidden (3 new: 2 in `test_recon_depth_fuse.py`, 1 in `test_export_base_layer.py`).
- **Not rerun at 1.3 million points:** the three-view sheet and the five-filmed-camera identity check of 22:35 (strength is still 0 at a filmed
  camera by construction). `runs/make/owner_tools/base_shots.mjs OUT owner_land1_thin4` reruns both.
- **If grain is the complaint next:** pick the best PHOTO per region rather than per cube (neighbouring cubes then share a photo), or blend the
  two best looks; flat discs along the normals for the blob edges. The island seen from above stays unreadable without footage from above.

## Current state (2026-11-12 22:42 — owner's FOURTH view: "still blurry"; read this block first, then 22:35)
- **Owner:** `...&pose=-0.5019%2C-2.3912%2C6.8535%2C-3.3597%2C-0.5428%2Cf` "still blurry". Stored `runs/make/owner_compare/_owner_view/v4/`.
  The view: 26.5 spacings from the nearest filmed camera (`frame_00151.jpg`, aimed 108 deg away), **18.5 spacings ABOVE camera height
  (the cameras' heights span 3.5), looking 31 deg DOWN onto the island**; 135 filmed cameras aim within 30 deg of it, the nearest 44.9 spacings away.
- **Two causes, LOOKED AT (`v4/view_as_seen.png`, `v4/cull_facing.jpg`, `v4/base_1p5m/view_as_seen.png`):**
  1. Mine: the base layer was thinned to 460,212 points (cell 0.78 spacings). The full cloud (4,527,288 points) drawn from the same spot has
     visibly cleaner walls, floor and far room. **Rebuilt the bundle's base with `--max-points 1500000`: 1,307,647 points, cell 0.0382
     (half a spacing), `base.spz` 11.0 MB; 57.9 fps (2,358,851 splats, GPU also training).** Left wall and floor cleaner, fewer blobs. This budget
     was changed AFTER looking at view 4 (the module default stays 500,000). The three-view / five-camera check of 22:35 was NOT rerun at this size.
  2. Not mine: the island's top and the things on it are a smear in the splat scene (sharp fragments over a blur) AND in the full cloud
     (grey-white streaks). No setting tried tonight makes that sharp: the phone never looked down on it, the worktop is white and shiny, and the
     cloud's colour is the mean of about 22 photos.
- **Next candidates (none built):** base colour from the ONE best photo per point at full photo size with every depth pixel (`depth_fuse` change;
  targets the blur on well-seen surfaces) · flat discs along the normals · a 30-second clip filmed from above the island (the only fix for this view).


<!-- archived 2026-11-13 15:44Z by card-trim.py -->

## Current state (2026-11-12 22:35 — BASE LAYER built in the viewer (plan step 5); START HERE in a fresh session, then 22:27 / 22:16)
- **Owner, 22:28: "build the base layer in the viewer".** Built, uncommitted, opt-in per bundle, never in `?study=1`:
  - Export `afterframe/export/base_layer.py` (+ `tests/test_export_base_layer.py`, 3 tests, CPU):
    `python -m afterframe.export.base_layer --cloud FUSED.npz --bundle BUNDLE [--max-points 500000]` (CPU, about 1 min): cloud thinned on a
    grid (2x its cell, then 1.25x coarser until under the budget) -> plain round splats (radius 0.6 x 3-neighbour distance, opacity 0.95)
    -> `base.ply`, `base.spz`, `base_normal.bin` (3 bytes per splat, `pack_dirs`), `scene.json` `base` {...}. Budget fixed before any picture.
    Done for `owner_land1_thin4`: **460,212 base splats**, cell 0.0597 (0.78 spacings), `base.spz` 4.0 MB; old `scene.json` kept as `scene.json.before_base`.
  - Viewer `viewer/src/main.ts` (`tsc` exit 0): second `SplatMesh` with its own modifier: each base splat is pushed `BASE_BACK` = 1 spacing
    away from the eye along its own line of sight (so scene pieces on the same surface draw in front; the base shows where they have faded);
    not drawn when its normal faces away from the eye (`BASE_FACING` [0, 0.2] on the cosine) or within `BASE_NEAR` [3, 6] spacings; strength =
    the tidy style's (max of the two fades), `visible = false` at 0. `?base=0` / key **B** off; `T` off turns it off too. Settings fixed before looking.
- **Checked in a browser, LOOKED AT (`runs/make/owner_tools/base_shots.mjs` -> `runs/make/owner_compare/_base/`, sheet `37_base_layer_three_views.jpg`):**
  - Five filmed cameras (0, 100, 200, 300, 391): layer off against on **max pixel difference 0.0** (strength 0 there).
  - Share of the picture that is not haze, off -> on: view 1 77.7 -> 73.4 % · **view 2 35.9 -> 61.6 %** · **view 3 22.4 -> 38.0 %**.
    (The measure counts pixels unlike the haze colour, so a pale wall reads as haze: it undercounts, most in view 1.)
  - Views 2 and 3: the island worktop is one continuous surface under the tap / towel roll / statue (those stay sharp in front), island side,
    floor and far cabinets filled. Soft, blotchy, round blobs along the cloud's edges. View 1: more solid (worktop slab) but blurrier overall: a wash.
  - 60 fps with the layer on (1,051,204 + 460,212 splats; capped by the screen; GPU also training). Base order check 0.003 units.
- **Tests 22:34:** eleven CPU files, 82 passed (79 + 3 new). GPU test files last run 22:14 (19 passed, 1 skipped), before this step (no trainer change since).
- **Known limits / next:** blob edges and softness (try a finer grid or flat discs along the normals: new settings, fix before looking);
  view 1 needs a look at what the base covers; other bundles need `base_layer` run (and `support_dir`); comparison page has no section for
  36 / 37 yet; picture job for the `fused` rows still unsubmitted; overnight recipe ladder proposed, not launched.

## Current state (2026-11-12 22:27 — owner's THIRD saved view: the data is there, the viewer does not draw it; read this block first, then 22:16)
- **Owner, 22:20:** `...&pose=-3.2761%2C-2.9167%2C7.9699%2C2.7888%2C-0.1510%2Cf` "we have footage of this but still ends with a lot of blanks ...
  the place that I am in was in frame before, so it should have generated spatial data". Stored: `runs/make/owner_compare/_owner_view/v3/`
  (`view.json`, `view_as_seen.png`, `view_everything_drawn.png`; export check error 0). **The owner is right (measured, pictures LOOKED AT):**
  - The spot: 55.4 spacings from the nearest filmed camera (`frame_00165.jpg`, aimed 80 deg away), 22 spacings above camera height, 120 from the
    path's middle. **It was inside the picture in 73 of 392 frames**, from 87 to 210 spacings away (median 161); in 49 of them the photo's own
    depth surface is within 10 % of the spot, in 24 the photo looked past it, in 0 it was hidden.
  - Within 20 spacings of the spot: splat scene 4,352 pieces (seen by a median 80 cameras, but over a median 13 deg of directions, so the
    tidy style counts them as not pinned and fades them) against **44,277 fused-cloud points (median 36 agreeing photos)**.
  - Picture not haze as the owner sees it: 22.4 %; splat pieces filmed over 60 deg or more: 17 %.
  - **Fused cloud from the same spot** (`runs/make/owner_tools/cloud_view_cull.py`, new): every point = 98 % covered and USELESS (a beige wall:
    the eye stands behind a surface filmed from the other side); only surfaces FACING the eye and not within 5 spacings = **50 % covered,
    worktop one continuous slab, left wall continuous, far room readable, soft** (`v3/cull_facing.jpg`). Right third still a near blur.
  - Loosening the viewer's pinned bar (`&aimp=5,15`): 22.4 % -> 38.8 % not haze, but what appears is smeared shards
    (`v3/aimp_5_15/view_as_seen.png`): NOT the fix.
- **So: plan step 5 (base layer `base.spz` = the fused cloud, drawn where splat pieces are faded) is the fix for "blanks where we have
  footage", and it needs a facing rule (normal against the eye) and a near cut.** Not built. Cloud start in training (step 4) did not help.
- Also asked 22:17: an overnight loop. Proposed, NOT launched (no go given): recipe ladder of 7 rungs x 3 splits on top of `depth`
  (seed repeat for the noise floor, depth weight end 0.1 and 1.0, `--exposure`, `--aa`, `--mcmc --cap 2400000`, `--thin 3.0`), keep bar
  +0.5 dB on both hard splits, then stack + full build. The picture job (`job_fused_pictures.sh`) is still not submitted.

## Current state (2026-11-12 22:16 — the three `fused` rows are READ; the cloud start does not earn its place; read this block first, then 20:57)
- **Hold-out table (49 hidden frames per row, dB; `holdout_table.py --against solid` / `--against depth`):**
  `solid` every8 31.39 · gap 18.17 · end 15.16
  `depth` every8 32.35 (+0.95, interval +0.68 to +1.25, 43 of 49) · gap 19.45 (+1.28, +1.08 to +1.52, 49 of 49) · end 17.29 (+2.13, +1.82 to +2.42, 49 of 49)
  `fused` every8 32.75 · gap 19.63 · end 17.24; **against `depth`: every8 +0.41 (+0.10 to +0.76, 32 of 49) · gap +0.18 (+0.01 to +0.35, 38 of 49) ·
  end -0.04 (-0.14 to +0.05, 24 of 49).**
- **Cost of the cloud start:** `fused` ends at 2,772,103 / 2,765,805 / 2,666,973 pieces against `depth` 2,394,219 / 2,413,512 / 2,322,086
  (x1.16 / 1.15 / 1.15) and trains 1308 / 1123 / 1237 s against 827 / 900 / 794 s. The small gains are not clean of "more pieces".
- **Keep rule (gap AND end better, every8 not worse, pictures agree):** `depth` against `solid`: numbers pass on all three splits.
  `--init-points` on top of `depth`: FAILS (`end` not better; `gap` interval touches 0). Not a kept step as built.
- **Pictures LOOKED AT: `gap` only** (`runs/make/owner_compare/36_holdout_gap_solid_depth_fused.jpg`, 5 frames): `depth` and `fused` are both
  cleaner than `solid` (door edges straight, stove readable at 5 spacings, no pale smear over it); `fused` cannot be told from `depth`;
  **the island worktop seen from the untrained stretch (22 to 33 spacings) is a white smear in all three**, statue broken, towel roll gone.
- **NOT done (the owner stopped the job at 22:13; do not submit without their word):** `end` / `every8` sheets and the two saved views
  from the `every8` models with nothing hidden: `bash runs/make/owner_holdout/job_fused_pictures.sh` through gpuq `--small` (writes
  `runs/make/owner_compare/_fused/`). So the plan's own test (worktop coherent at the saved views, aim rule OFF) is unanswered for
  `depth` and `fused`; the `gap` sheet says no. Table not yet on the page (`<!--HOLDOUT-->`, section U).
- **GPU test files 22:14 (`gpu_tests_a2`, exit 0):** 19 passed, 1 skipped (`tests/test_recon_a2.py` + `tests/test_methods_a2.py`), with the day's trainer changes.
- **Queue now:** `sharp_gap` running, then `sharp_{end,every8}`, `sh1_{gap,end,every8}`. Full-build script from the cloud prepared, NOT queued:
  `runs/make/owner_land1_fused/job.sh` (drop `--init-points --init-max` from it for a depth-only full build).
- **Open question the rows raise:** the cloud start was sampled to 1,000,000 points with stock round start splats; untried: every cloud
  point, flat splats along the cloud's normals, or a count cap so the piece count stays equal. Each is a new setting to fix BEFORE a score.

## Current state (2026-11-12 20:57 — training FROM the fused cloud is built; `fused` rows queued, NOT read yet; read this block first, then 20:47 / 20:40)
- **Owner, 20:50: "build training from the fused cloud (train_a2 --init-points)".** Plan step 4, build half: done, uncommitted, opt-in, NOT preregistered.
- **`train_a2 --init-points FUSED.npz [--init-max N]`** (`load_init_points`, `train(..., init=)`; recorded in `a2_switches` with the
  counts): the cloud's points (all, or a seeded random sample of N) are ADDED to the camera solve's points, one start splat each,
  stock sizing. Added, not "instead of" (the plan's wording): the cloud has holes (23 % of the solve's points lie more than one
  camera spacing from any cloud point), and this way the only change against the `depth` row is extra start points.
  **Leak guard:** refused when any photo that made the cloud is not a training photo. Run on the real files: the all-frames
  cloud with the `gap` lists -> "49 of the 392 photos ... not training photos (first: frame_00173.jpg)", exit 1, nothing trained.
- **Tests 20:56:** 3 new in `tests/test_recon_a2.py` (red first, then green); ten CPU files 79 passed; 9 CPU-only trainer tests passed.
  GPU test files not rerun yet (`gpu_tests_a2` is in the queue).
- **Smoke on the clip (small lane, 400 steps, `smoke_fused_init`):** `gap` cloud from its 340 reliable TRAINING photos = 3,757,214
  points (60.0 % of pixels kept; solve's points: 0.0158 units off its surface, 73.5 % within one spacing); start = 200,000 sampled
  + 30,739 solve points = 230,739; ran, switches recorded. A smoke, not a score.
- **Row recipe `fused` (`runs/make/owner_holdout/job_fused.sh SPLIT fused`, which calls `job_cloud.sh SPLIT`: maps -> fit -> cloud,
  each from the split's training frames only, kept in `depthmaps/SPLIT/`):** `--thin 1.0 --needle 1.0 --depth-inv` +
  `--init-points --init-max 1000000`. The 1,000,000 was fixed at 20:55 before any `fused` score: baseline rows END at 2.23 to
  2.41 million pieces. **Read each row's final piece count (`model/metrics.json`) beside its score: a gain must not be "more pieces".**
- **Queue, reordered 20:55 (normal lane):** `depth_end` (running) -> `depth_every8` -> `fused_{gap,end,every8}` -> `gpu_tests_a2` ->
  `sharp_*` -> `sh1_*` (those seven were cancelled and re-queued behind the fused rows; same commands; ids in `jobid_*`).
- **To read (keep rule unchanged):** `holdout_table.py --against solid` and `--against depth` · `holdout_sheet.py OUT.jpg gap solid depth fused`
  (GPU, LOOK AT it) · both saved views with the aim rule OFF from the `every8` models (`view_render.py`) · if kept: full build
  (cloud = `runs/make/owner_land1_depth/fused.npz`, all frames) -> bundle -> `support_dir` -> viewer.

## Current state (2026-11-12 20:47 — first depth-guided hold-out row landed; read this, then the 20:40 block)
- **`depth/gap` (trainer `--depth-inv`, frames 173-221 never trained on): 19.45 dB against `solid/gap` 18.17 dB = +1.28 dB
  (95 % interval +1.08 to +1.52), better on 49 of 49 frames; abs diff 21.15 -> 18.01.** New baseline row: `solid/end` 15.16 dB.
- **No verdict yet (keep rule):** `depth/end` running, `depth/every8` pending (it must not be worse), and the `gap` pictures have NOT
  been looked at (`holdout_sheet.py OUT.jpg gap solid depth`, GPU). Queue after those: `sharp_*`, `gpu_tests_a2`, `sh1_*`.
- Everything else as in the 20:40 block; next build is still `train_a2 --init-points fused.npz`.

## Current state (2026-11-12 20:40 — plan step 3 DONE: fused depth cloud built and drawn at both saved views; read this block first, then 20:25)
- **Owner, 20:27: "build the fused depth cloud, then draw it at your two saved views".** Plan = `/home/star/.claude/plans/synthetic-sparking-kite.md`, step 3 + tile D6.
- **Built (uncommitted, opt-in, NOT preregistered): `afterframe/recon/depth_fuse.py` + `tests/test_recon_depth_fuse.py` (11 tests, CPU).**
  Every 2nd pixel of every reliable photo's fitted map -> a point; kept if 2 or more photos standing elsewhere (lines of sight meet at
  5 deg or more) have their own depth there within 3 %, AND more photos agree than see past it (their depth more than 10 % deeper;
  the see-past half is an addition to the plan's wording, against the smear between an edge and the wall behind); the point moves to
  the mean of the agreeing photos' positions and colours; merge on a grid of spacing / 4. Settings fixed before any picture.
  `python -m afterframe.recon.depth_fuse --scene SFM --aligned ALIGNED.npz --out fused.npz [--list TRAIN.txt] [--control RAW.npz]`.
- **Run on the clip (`runs/make/owner_land1_depth/job_fuse.sh`, small lane, 60 s, peak 1626 MiB) -> `fused.npz`, `fused_raw.npz`
  (do-nothing arm), `fused_check.txt`:** 392 photos, 14,924,616 pixels, 62.7 % kept (26.4 % too few agree, 11.0 % seen past),
  4,527,288 points, median 22 agreeing photos, 89 % with 5 or more. Known answer (29,665 sparse points of the camera solve): median
  0.0147 units off the cloud's surface (0.26 % of their depth), but 23 % lie more than one camera spacing from any cloud point
  (do-nothing arm: 6 %): **the rule also removed real surface.**
- **Drawn, LOOKED AT (sheet 35, page section X; `runs/make/owner_tools/cloud_view.py`, full-size tiles in `owner_compare/_cloud/`):**
  both views show ONE solid room: island + worktop a continuous slab with a clean front edge, walls and window in place; the
  do-nothing arm is a wall of fog. Picture covered 85 % / 66 % (pinned splat pieces 35 % / 19 %). NOT sharp: soft and lumpy up close,
  nothing on the island readable, the tap gone, holes in the back wall; worktop-band points within 0.03 units of the best flat plane
  45 % / 39 % (splat pinned pieces 22 % / 23 %, do-nothing 27 % / 25 %). Decision rule of step 0: D6 is coherent as a shape -> the
  pictures do pin the worktop, steps 4 and 5 stand; the cloud is a base, not a replacement.
- **Tests 20:34:** ten CPU files, 79 passed (68 + 11 new). Page: 37 pictures load, 0 failed requests.
- **Next (plan steps 2, 4, 5):** read the hold-out rows (`holdout_table.py --against solid`; `holdout_depth_gap` running, 9 pending) ·
  `train_a2 --init-points fused.npz` + test, per-split clouds with `--list` (training frames only), rows `fused` in the normal lane ·
  base layer `base.spz`. Open question for step 5: a finer grid / every pixel for close-ups (not tried: settings were fixed first).


<!-- archived 2026-11-13 03:27Z by card-trim.py -->

## Current state (2026-11-12 20:25 — NEW APPROVED PLAN, steps 0 and 1 done; START HERE in a fresh session)
- **Owner, 20:12, second saved view** (`...&pose=-1.7169%2C-0.6867%2C4.5688%2C-3.8652%2C-0.1608%2Cf`, stored as
  `runs/make/owner_compare/_owner_view/view2.json`): "major blanks ... the model is missing the counter top ... not combining pictures to
  construct an actual proper spatial image". **Plan approved 20:14: `/home/star/.claude/plans/synthetic-sparking-kite.md`
  ("one solid, coherent scene from all angles"); it replaces the 19:00 plan, whose leftovers are listed at its end.**
- **The owner was right (measured):** the 20:10 aim rule drew only 5 % / 3 % of the worktop-height pieces at the two saved views,
  although they were filmed over a median 67 / 68 deg.
- **Step 0 done, LOOKED AT (sheet 33, `runs/make/owner_tools/view_diag.py`):** with only pieces filmed over 60 deg or more drawn, the
  things on the island are sharp from the far side; plain colours and rounded shapes change nothing -> the smear is the UNPINNED pieces
  in front. But the flat worktop itself is patches, not a surface: pinned pieces cover 35 % / 19 % of the picture, and only 18 % / 16 %
  of the pinned band pieces sit within 0.03 units of the commonest height. Tile D6 (fused cloud) not made yet: it needs step 3.
- **Step 1 done (viewer, uncommitted, `tsc` exit 0):** the aim fade now applies only to unpinned pieces (`AIM_PINNED_DEG = [30, 60]`,
  `?aimp=lo,hi`). Worktop band drawn 5 % -> 90 % and 3 % -> 90 %; everything in view 53 % -> 64 % and 47 % -> 61 %; five filmed cameras
  pixel-identical (0.0); LOOKED AT (sheet 34, page section W): objects back and sharp, the worktop surface still smeared patches,
  much haze left in view 2. Not "fixed": the plan's test is a coherent worktop with the rule OFF.
- **Next, in this order (plan steps 2 to 5):** read the hold-out rows (`holdout_table.py --against solid`; queue: `solid_end`,
  `depth_*`, `sharp_*`, `gpu_tests_a2`, `sh1_*`, all normal lane) · build `afterframe/recon/depth_fuse.py` (+ tests) and draw the cloud
  at both saved views (tile D6) · `train_a2 --init-points` and the `fused` hold-out rows · base layer `base.spz` in the viewer.

## Current state (2026-11-12 20:10 — tidy style is now AIM-AWARE; depth rows re-queued; read this block first, then 20:00 / 19:40 / 19:30)
- **Owner, 19:57: "ok go fix it"** (the tidy style did nothing at the saved view because it only measured distance from the path).
- **Built (uncommitted, `tsc` exit 0):**
  - Export: `compute_support(..., return_dir=True)` also returns each splat's mean filmed direction; `pack_dirs` / `unpack_dirs`; the
    bundle step writes **`support_dir.bin`** (3 bytes per splat, `round(127 v) + 128`, same order as `scene.ply`; `support.bin` untouched).
    Existing bundle: `python -m afterframe.export.support_dir --run RUN --bundle BUNDLE` (GPU, 17 s, about 4.5 GiB: too big for the
    small lane). Done for `owner_land1_thin4`: recomputed coverage differs from its `support.bin` in 9 of 2,102,408 bytes, by 1.
  - Viewer `viewer/src/main.ts`: `dirTex`, `aimU`, `eyeU`, `syncAim`; a splat seen from more than half its spread + `AIM_MARGIN_DEG`
    ([20, 45]) off its mean filmed direction fades out; strength 0 up to pose cost 0.5 and full at 2 (`AIM_COST`; cost = the F key's:
    spacings + degrees / 10); backdrop haze follows the stronger of the two fades; `mesh.enableViewToObject = true`.
    Switches: `?aim=0..1`, `?aimm=lo,hi`; `T` / `?tidy=0` turn all of it off; a bundle without the file behaves as before.
- **Checked, LOOKED AT (sheets 31, 32, page section V; 34 pictures load):** owner's view: smeared foreground and hanging blobs gone,
  the band filmed from about that direction stays, roughly half the picture is haze; dark share 7.7 % -> 1.7 %; 59 to 60 fps.
  Five filmed cameras: 5.9 before and after, pixel-identical (0.000). Four stand-back views: little change. No off-path NUMBER for
  this style (it hides, it does not add). Margins looked at: [10,30], [20,45], [40,70]; default kept, set on one clip.
- **Tests 20:06:** nine CPU files (export support / bundle meta / cli make / make fast / depth align / shape / sources / ply / budget):
  68 tests, 0 failed; `test_export_support` has 2 new tests. GPU test files still queued (`gpu_tests_a2`).
- **Queue mistake, fixed:** the depth rows were submitted at `high`, whose timeout is capped at 900 s, so `holdout_depth_gap` was cut off
  (exit -15) and the `high` `holdout_depth_end` will be too. Everything is re-queued in the normal lane: `solid_end` ->
  `depth_{gap,end,every8}` -> `sharp_*` -> `gpu_tests_a2` -> `sh1_*`. **`high` is for jobs under 15 minutes only.**
  Depth maps for `gap` exist (340 of 343 photos reliable, 3.59 % median on held-back points) and are reused.
- **Next:** read `depth` against `solid` when the rows land (first about 21:00); other bundles need `support_dir` before the aim-aware
  style works on them; owner decisions unchanged (commit, defaults, replay mode, AI fill or re-film).

## Current state (2026-11-12 20:00 — the owner's bad view is now a fixed test view; read this block first, then 19:40 and 19:30)
- **Owner pasted the view (19:50):** `http://localhost:5391/?bundle=owner_land1_thin4&pose=2.3468%2C-0.4757%2C4.1239%2C-2.1825%2C-0.2609%2Cf`.
  Reproduced and LOOKED AT (`runs/make/owner_tools/owner_view.mjs` -> `runs/make/owner_compare/_owner_view/{view.json,view_as_seen.png,
  view_everything_drawn.png}`; export check on filmed camera 120: position and aim error 0).
- **What that view is (measured):** 0.80 camera spacings from filmed camera `frame_00118.jpg`, i.e. ON the path, but aimed 116.6 deg
  away from that camera's aim; none of the 23 filmed cameras within 15 spacings aims within 97 deg of it; the closest aim anywhere is
  `frame_00167.jpg` (3.6 deg off), 46 spacings away. The viewer's explore view is 91 deg wide against the phone's 60 x 36 deg.
  **The tidy style was at strength 0 there: it keys on distance from the path only, not on the aim. Design gap, not yet fixed.**
- **Rendering that view from any trained model:** `runs/make/owner_tools/view_render.py OUT.jpg _owner_view/view.json [--ref PNG]
  LABEL=RUN_DIR ...` (GPU). Check: direct render of the full model against the browser screenshot of the same scene, same framing,
  8.6 of 255 apart (path line and packing included), LOOKED AT (`_owner_view/check_thin4.jpg`).
- **Baseline rows so far (`solid`):** every8 31.39 dB · gap 18.17 dB (by distance to the nearest trained camera: 0-2 spacings 27.04,
  2-6 21.36, 6-12 19.57, 12 and up 16.50 dB; mean abs diff median 24.5). `end` still queued behind the three depth rows.
- **Next builds, in order:** (1) read `depth` against `solid` (table + `holdout_sheet.py` + `view_render.py` with the `every8` pair, which
  is closest to a full model); (2) make the tidy style aim-aware: export each splat's mean filmed direction (`afterframe/export/support.py`
  already computes it in its spread pass) to a NEW file beside `support.bin`, fade a splat when the ray onto it is outside the range it
  was filmed from; (3) the rest of plan step 1.

## Current state (2026-11-12 19:40 — depth guidance built and queued; read this block first, then the 19:30 block)
- **Owner, 19:27: "keep going, build the depth guidance next".** Built (uncommitted, opt-in, NOT preregistered):
  - `afterframe/recon/depth_align.py`: fits each photo's depth map to the camera solve's sparse points, one scale + offset per photo in
    INVERSE depth (the reference Gaussian-splatting code's form), by robust least squares (ours), and marks a photo not reliable
    (10 or fewer points, flat, scale outside 0.2x to 5x the median, or over 10 % off on held-back points; bar set before any score).
    **Known-answer check on the clip (MapAnything maps on disk, fit on every second point, checked on the others): 3.71 % median
    depth error, worst tenth 6.50 %, 392 of 392 reliable** (the reference's median / spread matching: 4.97 %, 11.13 %, 49 photos over 10 %).
  - `train_a2 --depth-inv ALIGNED.npz [--depth-inv-weight 1.0 --depth-inv-final 0.01]`: L1 between rendered and map inverse depth, weight
    falling geometrically 1.0 -> 0.01 (`inverse_depth_render`, `depth_inv_weight`, `depth_inv_loss`, `DepthInv`; in `a2_switches`).
    Also `--sh-max N` (`sh_degree_at`). The older `--depth-prior` (correlation form) is untouched.
  - Tests: `tests/test_recon_depth_align.py` (4, CPU) + 5 new in `tests/test_recon_a2.py`; 12 selected passed at 19:36 (one on the GPU).
    400-step smoke run of the full trainer path with the term: ran, switches recorded.
- **Depth hold-out rows queued at HIGH priority** (`runs/make/owner_holdout/job_depth.sh SPLIT TAG`): MapAnything maps from the split's
  TRAINING frames only (`depthmaps/SPLIT/`, so no test picture feeds them) -> fit -> baseline recipe + `--depth-inv` -> score.
  Queue order now: `holdout_solid_gap` (running) · `holdout_depth_{gap,end,every8}` · `holdout_solid_end` · `holdout_sharp_*` ·
  `gpu_tests_a2` · `holdout_sh1_*`. **First row read: `solid/every8` 31.39 dB, mean abs diff median 3.8 (49 frames, 1.1 spacings).**
- **To read the rows:** `PYTHONPATH=$PWD .venv/bin/python runs/make/owner_tools/holdout_table.py --against solid` (paired per-frame
  difference with a 95 % interval) and `runs/make/owner_tools/holdout_sheet.py OUT.jpg SPLIT solid depth` (GPU, pictures to LOOK AT).
  Keep rule: `gap` / `end` better, `every8` not worse, pictures agree. Then put the table at `<!--HOLDOUT-->` in page section U.
- **Other depth source if this one does not help:** `.venv-da3` exists (DA3-BASE, Apache; `docs/PINS_DA3.md`, `afterframe/poses/ff_da3.py`);
  its maps would go through the same `depth_align` check first. Research brief (19:24): reference recipe uses Depth Anything V2 Large
  (non-commercial weights); evidence that capping colour terms helps off-path views is weak (one sparse-view paper).

## Current state (2026-11-12 19:30 — plan "sharp and readable off the path": step 0 built, hold-out runs queued; read this block first)
- **Owner, about 19:00, with a second screenshot: off the path the middle block is "trash ... blurry and unreadable" although it was
  filmed "in 360".** Approved plan: `/home/star/.claude/plans/synthetic-sparking-kite.md` (step 0 measure, step 1 five fidelity runs,
  step 2 second clip, step 3 owner decisions). All new behaviour opt-in.
- **Step 0.1, viewer (uncommitted, `tsc` exit 0): key `P` writes the view into `?pose=` and copies the address; `?pose=` is loaded on
  start** (`snap,I` or `x,y,z,yaw,pitch,w|f`; not in the study viewer). Checked in a browser (`runs/make/owner_tools/pose_check.mjs`,
  `owner_compare/_pose`): reopened view 0.00007 units off, picture 0.129 of 255 from the saved one (same page twice: 0.000), LOOKED AT.
  **Still needed from the owner: the address of the bad view (press P) and which scene it was.**
- **Step 0.3, coverage (`runs/make/owner_tools/coverage_map.py` with the system `python3`, `loop_coverage.py`; page section U):**
  camera POSITIONS go 353 deg round the middle of the path's loop, but that middle was inside the picture in 75 of 392 frames (19 %),
  all from one 44-deg wedge; aim-to-middle angle median 72 deg. Solid splats inside the loop by height against the cameras:
  0.3 to 1 unit below: spread median 85 deg (46.6 % over 90) · within 0.3: 64 deg · more than 1 unit below: 17 deg (36.0 % under 10).
  **This corrects the plan's "a pass-by, not a 360 orbit": the owner did walk round it; the camera looked along the walk.**
- **Step 0.2 / 0.4, hold-out score (`runs/make/owner_tools/holdout_lists.py`, `holdout.py`, `holdout_table.py`; data in
  `runs/make/owner_holdout/`):** three splits of the 392 frames, 49 test frames each: `every8` (off-path ratio 1.12, the guard) ·
  `gap` (frames 173-221 never trained on, ratio 17.83) · `end` (frames 352-400, ratio 5.23). Rows = `TAG/SPLIT/holdout.json`
  (per frame: abs diff 0..255, PSNR, spacings and angle to the nearest TRAINED camera). Table: `holdout_table.py --against solid`.
- **GPU queue (normal lane, `tools/gpuq.py`), in order:** `holdout_solid_{every8,gap,end}` (baseline = `--thin 1.0 --needle 1.0`) ·
  `holdout_sharp_{gap,end,every8}` (step 1.1: same recipe, training frames under half the median sharpness left out: bar 213.7,
  62 to 74 of 343 dropped; `lists_sharp/`, bar fixed before any score) · `gpu_tests_a2` (the GPU test files, once). About 16 min each.
  New rows: `bash runs/make/owner_holdout/job2.sh LISTS_DIR SPLIT TAG [trainer flags]` through gpuq.
- **Running in the background of this session:** a researcher agent (depth-prior form and model, colour-term cap; steps 1.3 / 1.4).
- **Keep rule (plan):** a step counts only if `gap` / `end` improve and `every8` does not get worse, AND the looked-at view agrees.
- **Next:** read the six rows · step 1.2 full size + `--aa` (needs a fair comparison across the two camera solves) · 1.3 depth guide ·
  1.4 colour cap · 1.5 packing loss · step 2 two-clip clumps.


<!-- archived 2026-11-13 01:04Z by card-trim.py -->

## Current state (2026-11-12 18:50 — tidy style now fades to a HAZE of the scene's colour, not to black; read this block first)
- **Owner, about 18:45, with a screenshot of a 1,500,000-splat (fog-like, `make`-built) scene: "there still a lot of black".** Cause: the
  tidy style faded weakly seen splats into a BLACK backdrop; in a scene whose surfaces are fog-like that leaves everything half
  see-through and sooty. Measured on `owner_land1` at three stand-back views: share of the picture darker than 30 of 255 =
  46 %, 60 %, 66 %.
- **Fix (viewer, uncommitted, `tsc` exit 0):** the backdrop goes from black (strength 0, at a filmed camera) to the scene's own
  average colour (opacity-weighted mean of a 4,000-splat sample; strength 1). Same three views: 0.7 %, 0.8 %, 0.4 % dark. LOOKED AT
  (sheet 30): no black; the well-filmed middle stays, the rest dissolves into light haze and looks washed out rather than sooty.
  At the five filmed cameras the picture is unchanged (5.9 with and without, `owner_land1_thin4`). `?haze=0` keeps black;
  `T` / `?tidy=0` still turn the whole style off. One flat colour: nothing is invented, and view "honest" is untouched.
- **Honest limits:** the haze hides the black, it does not add the missing room; fog-like builds lose more to the fade than the
  solid-wall build (`owner_land1_thin4`), so solid walls + tidy is the better pair. Constants still set on one clip.

## Current state (2026-11-12 18:30 — multi-source MODELS read: clip + photos holds, two clips together does NOT; read this block first)
- **The queue drained at 18:20; every owner build is done.** Per-source check = `blocked_probe.py` (trained model against each of its
  own pictures, 0 to 255) split by `multi_split.py`; pictures LOOKED AT (sheet 29, page section T).
  - **Clip + 57 stand-in photos (`owner_multi_stills`): holds.** Clip cameras median 3.3 (p90 4.3, max 6.4), photo cameras median 3.3
    (p90 4.7, max 6.2), 0 blocked cameras; in the viewer a clip camera 6.1 and a photo camera 5.8 from its own picture, and the
    pictures agree. Limit of the claim: the photos are cut from the SAME clip (same light, same moment), not independent photos.
  - **Two clips together (`owner_multi_two`): FAILS as a scene.** Cameras joined (649 of 800) but the model has opaque clumps:
    median 5.6, p90 10.4, max 51.0; 33 of 649 cameras have over 20 % of their picture covered by something nearer than a tenth of
    their median depth; first clip 5.2 median (alone 3.3), upright clip 6.5 (p90 19.5). Viewer: 15.0, 8.4, 6.4, 34.2, 9.9 at five
    cameras; blurred clumps over a third to a half of three of them. Cause NOT diagnosed. Untried: `--exposure` (the clips differ in
    brightness), dropping the upright clip's 1.78x blow-up (turn instead of crop), `--thin`.
- **Three bugs found by these scenes, fixed (uncommitted):** (1) `afterframe/export/support.py` spread pass asked for 4.84 GiB in one
  allocation at 649 cameras and the bundle job died: its chunk now shrinks with the camera count (`SPREAD_BUDGET`), same answer
  (test added); the 649-camera bundle then built. (2) `make` re-reported a failed bundle job for ever instead of submitting a new
  one, even with `--force`: `run_bundle_stage` now resubmits after a recorded failure (test added). (3) the viewer snapped every
  camera with the FIRST camera's lens: a photo camera read 40.1 from its own picture, 5.8 with each camera's own `K` (`fovOf`).
- **Other builds, five standard cameras in the viewer (new draw order; first build 5.4):** `owner_land1_one` 7.7 · `owner_land1_fast2`
  7.6 · `owner_land1_thin3` (thin + exposure) 8.1 · `owner_land1_thin4` 5.9. The one-search and fast builds are trained on the
  cameras stage's own undistorted pictures while this score compares with the first build's frames, so 7.6 / 7.7 is NOT yet a fair
  quality reading (both also come out darker: -3.4 / -3.8). Training alone took 612 s (one search) and 625 s (fast) against the
  first build's 375 s model stage; not explained. NOT read: fast2 beside the quick pan (frames 310, 340), `owner_land1_n50` / `_n100`
  (bundles exist, not linked), any stand-back view of these.
- **Tests at 18:28:** nine CPU test files passed (the eight of 17:41 + `test_export_support`), `tsc` exit 0. GPU tests NOT rerun today.
- **Uncommitted, all of today:** multi-source intake · `--needle` / shape limit inside `--thin` · viewer: draw order, per-camera lens,
  tidy style, pixel density · support memory fix · bundle-retry fix. **Owner's open decisions:** commit · tidy style as default
  (walk it, key T) · study viewer's draw order · solid walls as default · replay mode (recommended 17:25, no answer yet).

## Current state (2026-11-12 18:06 — "tidy" viewer style: white blobs and fringe gone off the path, at the price of more black)
- **Owner, 17:50: "just fix the white blobs and noise ... at least clean them up or put it in a style where noise is less apparent"**
  (and: "I still feel like the vid I gave was sufficient", so no re-filming was proposed).
- **Cause of the white blobs measured in the viewer** (`runs/make/owner_tools/rule_probe.mjs`, retrained scene `owner_land1_thin4`,
  stand-back view from frame 352, blob = pixels over 240 in the crop x 870-1030, y 180-270): 1,247 px with everything drawn ·
  hidden completely when splats seen from under 10 deg of direction spread are not drawn (364 px at 8 deg) · the NUMBER of cameras
  makes no difference (1,160 px left when splats seen by fewer than 8 cameras are hidden). So they are pieces many cameras saw,
  all from almost the same direction: their distance was never pinned down. (Not clipped-white clusters near the path: the large
  bright clusters in the model sit 40 to 82 spacings away, at the far walls.)
- **Built (viewer, uncommitted, `tsc` exit 0): the "tidy" style, default outside `?study=1`.** As the viewer leaves the filmed path
  (starts 1 camera spacing off, full at 4) splats fade out by direction spread (0 at 10 deg, full at 14) and by camera count (0 at
  2, full at 5) into the black background; AT a filmed camera the strength is 0. `T` key or `?tidy=0` turns it off; test switches
  `?soft=0..1`, `?sh=0..3`. Constants `SOFT_SPREAD_DEG`, `SOFT_VIEWS`, `TIDY_SPACINGS` in `viewer/src/main.ts`, set on this ONE clip.
- **Checked, LOOKED AT (sheet 28, page section S):** five filmed cameras 5.9 with and without the style (identical row in
  `bright_split.py`) · blob 1,247 -> 0 px in the measured view; in the four stand-back views the blob is gone in three and a small
  fragment is left in the fourth; the spiky fringe is gone in all four · price: in the measured view the share of the picture
  darker than 8 of 255 goes 7.7 % -> 30 %: near cabinets, near wall and floor that were only seen at a glancing angle drop out,
  with jagged edges. The middle of the room stays. A trade, not a pure gain; no off-path number exists.
- **Tried and dropped:** plain colours off the path (no view-dependent terms): colourfulness 12.31 -> 12.15, blob unchanged. The
  existing "clean" view (under 3 cameras or under 5 deg): removes the fringe, keeps the blob (1,127 px).
- **Still open from earlier today:** multi-source models (queue; `wait_queue.sh` waiter) NOT read · replay mode recommended, not
  started · owner decisions: commit · study viewer's draw order · solid walls as the default.

## Current state (2026-11-12 17:45 — walls: streaks fixed in the viewer, long spikes removed by a length limit that is now part of `--thin`)
- **Both spike experiments read, LOOKED AT (sheet 27, page section R).** Same scene, same stand-back spots (4.6 / 14.3 and 3.9 / 6.6
  spacings from the nearest camera):

  | scene | splats longer than a tenth of the scene scale | longest | all 392 filmed cameras, median (`probe.json`) | viewer, five cameras |
  |---|---|---|---|---|
  | thin run 2 (solid walls) | 814 | 78.1 | 3.73 | 6.0 |
  | `owner_land1_thin2_trim` (limit applied after training) | 0 | 0.41 | 4.44 | 6.4 |
  | `owner_land1_thin4` (`--thin 1.0 --needle 1.0`) | 10 | 2.63 | 3.75 | 5.9 |

  Trim: spikes gone in all four views; on the path +0.68 median, 72 cameras worse by more than 1.0, none by more than 3.0.
  Retrain: no camera worse by more than 1.0 (max +0.72); the LONG spikes are gone, a fringe of SHORT spikes is left along the top
  (pieces within the limit: up to 0.41 units long at ratio 10), the two white blobs beside the window are smaller, not gone;
  695 splats still over the limit (10 by more than 2x). Training 989 s against 766 s for thin run 2 (cause not isolated; the
  limit sorted 2.3 M rows every step, since replaced by max / min, not re-timed). No off-path NUMBER exists (no held-out photos
  off the path), so this is "looked at", not "works".
- **Wired in (uncommitted): `make --thin W` now also trains with the limit** (`cli.THIN_NEEDLE = 1.0`, in the model stage key, so an
  old `--thin` build counts as stale). Tests at 17:41: the eight CPU test files (the seven of 15:36 + `test_recon_shape`) all passed, 69 tests, `tsc` exit 0.
  GPU tests (`test_recon_a2`) NOT rerun today.
- **Next for the walls, if pursued:** tighten the limit for the short fringe (ratio 10 -> 4, or size cap 5 % -> 2 %: one 16-minute run
  each, tuned on one clip) · the white blobs are a different fault (bright patches in front of the window; not long, not thin).
- **Owner asked 17:25 "what are we lacking that make this true braindance and what can we achieve right now".** Answered with a gap
  table. Facts checked: the viewer has no timeline / playback / sound / headset code; `frames.json` has a time per frame and the
  bundle a camera per frame; both clips carry AAC stereo plus a 4-channel track this ffmpeg lists as "unknown". Recommended:
  REPLAY MODE in the viewer (play / pause / scrub along the filmed path with the clip's sound, step out and back in). Not started:
  the owner has not said yes.
- **Queue at 17:40:** `make_clip_plus_stills_model` running; then `owner_land1_one`, `two_clips`, `owner_land1_fast2`, the n50 / n100
  bundles. `owner_land1_thin3` finished (not read). Waiter `wait_queue.sh` (this session) fires when all are done; the 15:45 block's
  "When they are done" list is still the plan, with `runs/make/owner_tools/multi_split.py PROBE.json RUN_DIR` for the per-source split.

## Current state (2026-11-12 17:15 — "fix the walls": the pastel streaks were the viewer's drawing order, fixed; spikes being worked on)
- **Owner, 16:55: "fix the walls".** Read as: solid walls WITHOUT the pastel streaks on the path and without the spikes / blobs off it.
- **Cause of the streaks found and fixed (viewer, uncommitted, `tsc` exit 0):** the trainer blends splats in order of depth along
  the view axis; the browser library's default orders by distance from the eye (`sortRadial: true`). `viewer/src/main.ts` now
  passes `sortRadial: false` outside `?study=1` (`?sort=radial|z` overrides; the study viewer is unchanged, the owner decides).
  Five cameras against the real frame (`bright_split.py`), before -> now: first build 6.3 -> 5.4 · solid walls (thin run 2)
  8.6 -> 6.0 · full size 6.5 -> 5.8 · full size + solid walls 8.7 -> 6.3. LOOKED AT (sheet 25): streaks gone, number and picture
  agree. `?ext=1` (full-precision splat centres in the library, twice the splat memory) gives a further 0.2 and stays opt-in.
  NOT checked: whether turning on the spot flickers more with the trainer's order (the library says radial is steadier).
- **So the 16:47 verdict below is corrected:** the solid-wall rule costs 0.5 to 0.6 on the path, not 2.2 (page sections P, Q).
- **Where the rest of the on-path loss sits (`runs/make/owner_compare/_attr`, direct renders, five cameras):** trained model 2.9
  (first) / 3.7 (solid) -> packed file drawn by the trainer's rasteriser 4.5 / 5.5 -> browser 5.4 / 6.0. So packing costs 1.6 to
  1.8 (it drops splats under 1 px of total contribution, 47 % kept, and the file format rounds), the browser now only 0.5 to 0.9.
- **Off the path the new order changes little (sheet 26): the spikes and white blobs are in the scene.** Measured in thin run 2:
  814 splats longer than a tenth of the scene scale, the longest 78 units in a room about 10 across, all opaque; the library
  prunes oversized splats only during the first 15,000 of the 30,000 steps. 48,363 of 2,273,154 splats are over the new shape
  limit (first build 35,321).
- **Built (uncommitted): `afterframe/recon/shape.py`** (limit: longest axis at most max(10 x middle axis, 1 % of the scene scale),
  no axis over 5 %; `needle_loss`, `trim`), `train_a2 --needle W` (opt-in, recorded in `a2_switches`), `tests/test_recon_shape.py`
  (6 passed; 68 passed across the CPU files at 17:12). NOT yet wired into `make`.
- **Two experiments queued at NORMAL priority (in front of the owner's own low-lane builds; no benchmark job is waiting):**
  `runs/make/owner_land1_thin2_trim` (the limit applied to thin run 2 AFTER training, then packed; viewer name
  `owner_land1_thin2_trim`; `probe.json` = all 392 filmed cameras against the untrimmed model) and `runs/make/owner_land1_thin4`
  (thin run 2 retrained with `--thin 1.0 --needle 1.0`; viewer name `owner_land1_thin4`). Background waiters of this session
  take pairs + stand-back pictures into `runs/make/owner_compare/_walls/{z_trim,zb_trim,z_thin4,zb_thin4}`; if the session is
  gone: `shot_pairs.mjs` / `shot_back.mjs` by hand ("0,15,30", frames 352 and 50), compare with `_walls/zb_thin2`.

## Current state (2026-11-12 16:47 — full size + solid walls read; verdict corrected in the 17:15 block)
- **`owner_land1_full_thin` finished 16:43, LOOKED AT (sheets 23, 24; page section P):** on the path the viewer picture is 8.7 from the
  real frame against 6.5 for plain full size (`bright_split.py`, five cameras; thin run 2 8.6, first build 6.3), and the picture
  agrees (pastel streaks on plain walls, counter, fridge). Standing back it looks like thin run 2, not better (its stand-back spots
  are near, not identical: own camera solve, 5.2 / 13.5 and 4.0 / 5.8 spacings from the nearest camera). So full size does not
  buy back the solid-wall rule's on-path cost: not a candidate for the quality setting.
- **Queue at 16:45:** the benchmark's low-lane jobs are no longer listed as pending; `make_owner_land1_n50_model` running, then n100,
  `owner_land1_thin3`, `clip_plus_stills`, `owner_land1_one`, `two_clips`, `owner_land1_fast2` (each `make` then queues its bundle).
- **Ready for the multi-source read:** `runs/make/owner_tools/multi_split.py PROBE.json RUN_DIR` splits `blocked_probe.py` rows by
  source. The 15:45 block's "When they are done" list is still the plan.


<!-- archived 2026-11-12 23:06Z by card-trim.py -->

## Current state (2026-11-12 15:45 — multi-clip + photo intake built and camera-checked)
- **Owner, 14:50: "keep improving on the current spatial model and processing and build the multiclip and photo intake".**
- **Built (uncommitted), 62 tests passed in 7 CPU test files at 15:36, `tsc` exit 0 (GPU tests NOT rerun: a benchmark job was on the card):**
  - `tools/afterframe make SOURCE [SOURCE ...] --out DIR`: each source is a clip or a folder of photos of the SAME place. One video alone
    is the old path with the old keys. Code: `afterframe/ingest/sources.py` (new: `extract_sources`, `extract_photos`, `prepare_sources`,
    `CanvasMap`, `weak_frames`), `afterframe/poses/sfm.py` (`run_sfm(groups=, pairs=, pairing="list")`, `source_pairs`, `MAX_LISTED` 1600,
    `MAX_PAIRS` 120,000; the default call is unchanged), `afterframe/cli.py`, tests `tests/test_ingest_sources.py`.
  - Rules: a camera per source (photo folder: one per picture size / lens) · every picture written at the FIRST source's size, other
    shapes scaled to cover it and cropped around the centre (share kept is recorded; warning under 60 %) · up to 400 pictures every
    pair is matched, above that the pair net (inside a clip next 20 frames, inside a folder every pair, every 8th frame + every photo
    tied across everything) · `--max-frames` is per clip, 1,600 pictures in all, 400 photos per folder · the model is trained on that
    ONE camera result (no second baseline-style search).
  - HEIC photos: read through a separate helper environment `third_party/envs/heif` (pillow-heif 1.8.1, `docs/PINS_HEIF.md`); without it
    one refusal sentence. ffmpeg is NOT a fallback (it ignored the stored turn of a synthetic file). No real iPhone HEIC tested.
  - New `make` switches, all opt-in: `--one-search` (train on the cameras stage's result), `--exposure`, `--thin WEIGHT` (both use the A2
    trainer and imply one search). `--fast` now leaves out frames resting on under 15 % of the median point count
    (`FAST_MIN_POINTS_SHARE`, set on this ONE clip).
  - Viewer: draws at the screen's own pixel density (capped at 2) outside `?study=1`; checked on a simulated 2x screen (canvas 2576 x 1340).
- **Camera checks on real footage (CPU only; everything under `runs/make/owner_multi/`, scripts `multi_try.py`, `multi_stills_cmp.py`,
  `multi_reproj.py` in `runs/make/owner_tools/`, run with `PYTHONPATH=$PWD`):**
  1. The sideways clip cut into two "sources" (`half_net`, pair net, 8,711 pairs): 399 of 400 placed in 220.7 s; against the trusted
     one-camera result centre error median 0.7 % of the path, max 1.6 %; rotation median 0.32 deg, max 0.60 deg; the two lenses came out
     as 815.88 and 815.27 px (one-camera result 816.54).
  2. Clip + a folder of 57 stand-in photos (4:3 middles of full-size frames of the same clip; `clip_plus_stills`): 389 of 397 placed
     (clip 334 / 340, photos 55 / 57). Each photo against the trusted camera of the same frame: centre median 0.54 %, max 1.32 %;
     rotation median 0.10 deg, max 0.53 deg. Photo lens 1,627.99 px against 2 x 815.67 = 1,631.34 (0.2 % apart). Fit keeps 74.5 %.
  3. The two clips on disk together (`two_clips`: `land1/IMG_1053.MOV` first, `passA/IMG_1052.MOV` second, 400 frames each, net 20,336
     pairs, 647 s): **649 of 800 in ONE scene: sideways clip 391 / 400, the upright clip 258 / 400 (alone its best piece was 204).**
     Lenses 814.6 and 815.0 px. Left-over pieces of 2, 11, 30, 52, 27 frames. The upright clip keeps only 31 % of each picture
     (upright into a sideways frame), scaled 1.78x.
  4. Written picture against written camera (`reproj.json` in each run): medians 0.48 px (clips), 0.43 px (photos), 0.87 px (the upright
     clip at 1.78x); camera file and fit identical.
- **Fast mode, cause of the ghosts measured:** against the trusted cameras the all-at-once result is up to 7.85 % of the path and 9.8 deg
  off on the frames beside the quick pan (318-326, 335-337); the 18 shared frames under 150 points hold every frame over 1.16 %.
  With the 15 % rule (`runs/make/owner_land1_fast2`): 374 of 400 kept, frames 312-337 left out, camera search 131 s. Model queued.
- **NOT done, so no "works" claim for the intake yet:** no multi-source MODEL has been trained or looked at (the claim gate has the
  camera numbers only). Limits known now: a source filmed the other way round is cropped to about a third (turning it instead needs
  the per-picture turn carried into the bundle's "up" estimate and the frame display) · the viewer scales its padding with the first
  camera's focal only · brightness differences between sources untested.
- **In flight, all LOW lane behind the benchmark's jobs, all detached (setsid) and linking themselves into `viewer/public/` when done**
  (`detached.log` + `make.json` in each folder; at 15:38 `ref_seed_noise_garden_s1` was running, `make_make_model` next):
  `owner_land1_full_thin` (job `20261112-190428-1ee26e`; waiter of the old session, else `after_job.sh` + `shot_back.mjs` by hand) ·
  `runs/make/owner_land1_n50`, `..._n100` · `owner_land1_thin3` (`20261112-201128-0d448b`, `--exposure --thin 1.0`, links itself) ·
  `runs/make/owner_multi/clip_plus_stills` -> viewer name `owner_multi_stills` · `runs/make/owner_multi/two_clips` -> `owner_multi_two` ·
  `runs/make/owner_land1_fast2` -> `owner_land1_fast2` · `runs/make/owner_land1_one` (`--one-search` on the first build's own frames and
  cameras) -> `owner_land1_one`.
- **When they are done (next session):** per-camera error by source: `blocked_probe.py OUT.json runs/make/owner_multi/<run>/model/model`
  (GPU, small) and split the rows by `frames/frames.json` `source` (photos / second clip must not be worse than the first clip's
  frames) · pictures: `shot_pairs.mjs` / `shot_back.mjs` with the new viewer names, LOOK · fast2 against sheet 18 (frames 326, 330
  are no longer trained on: compare 310 and 340) · `owner_land1_one` against `owner_land1_c1` (same cameras stage, 392 s less work).
- **Owner's open decisions (unchanged + new):** commit · keep the viewer fix · solid walls · full size as the quality setting ·
  re-film · NEW: whether to turn sideways sources instead of cropping (needed before an upright clip or upright photos are useful).

## Current state (2026-11-12 12:35 — every owner-clip run is read)
- **Page:** `runs/make/owner_compare/index.html`, sections A-N, 22 pictures (checked). Viewer names live on port 5391: `owner_land1_c1`
  (first build, the reference), `owner_land1_thin2`, `owner_land1_fast`, `owner_land1_full`. All pictures below use the FIXED viewer
  drawing; the reference shots are `runs/make/owner_land1_c1/shots_pad` (five cameras: mean absolute difference 6.3 by
  `bright_split.py`, 6.8 by the 1280 x 720 crop).
- **Thin run 2 (`runs/make/owner_land1_thin2`, `--thin 1.0` with the saturating penalty, no exposure), LOOKED AT (sheets 19, 20):**
  blocked cameras 0 of 392 (run 1: 13) · thickness median 1.6 % near anchors, 1.5 % on plain surfaces (first build 22.0 %) · depth
  against SfM points median 1.4 %, 7.4 % over 10 % off (first build 7.6 % / 36.5 %) · direct render against the real frame median 3.7
  (first 3.2). In the viewer on the path it is WORSE: 8.6 against 6.3 (pastel / yellow mottling on plain surfaces). Off the path the
  pictures are NOT better: camera B equal at 0 / 10 / 20 spacings; camera A at 10 spacings worse (that position is behind a wall:
  the foggy wall showed the room through it, the solid one does not). **Number and picture disagree, so no "works" claim.** The
  sideways-shift test walks through walls; a fair off-path test (hold out part of the path, or positions the collision grid allows)
  does not exist yet. The owner was given both links to walk.
- **Fast mode (`runs/make/owner_land1_fast`), LOOKED AT (sheet 18): not ready as a default.** Own work 10 + 132 + 661 + 28 s = 13.9 min
  against 9 + 364 + 392 + 382 + 16 s = 19.4 min (training 661 s against 382 s: at least the first 114 s lost to a GPU pytest of
  mine on the same card, the rest unexplained). Five standard cameras 7.5 against 6.8. Beside the quick pan it is worse: frame 326
  15.8 against 4.2 with ghost content from the next stretch, frame 330 14.3. Cause measured: the global mapper placed all 400
  frames, frame 327 on 5 points, 326 on 44, 328 on 39 (median 995); the incremental mapper had left 327-334 out. Next step if
  pursued: in fast mode drop frames that see too few points and re-solve, OR keep only the safe half (one camera search with the
  exhaustive + incremental result: 756 -> 364 s, cameras as before); either needs one run and a look.
- **Packing is NOT slow:** the bundle job's own time is 16 s (first build) and 28 s (fast), from its log's first and last write; the
  755 / 820 s in `make.json` are queue wait. (The contribution-order bundle of thin run 2 took 3 min beside two other GPU users.)
- **Full size (`runs/make/owner_land1_full`, bundle `owner_land1_full_c1`), LOOKED AT (sheet 21): visibly sharper on the path**
  (reflections, edges, leaves), 6.4 against 6.8; cost 14 + 1,714 + 1,359 + 961 s = 67 min of own work, 383 of 400 frames placed.
- **Attribution, exposure-only build (`runs/make/owner_land1_exp`, diag read 12:37):** thickness median 12.2 % near anchors, 11.7 % on
  plain surfaces (first build 22.0 %, thin run 2 1.5 %). So the exposure model alone removes about half of the fog (part of the
  fog was the scene absorbing frame-to-frame brightness changes), without helping the match to the frames (9.9 against 7.9, old drawing).
- **Viewer sharpness on a high-density screen (owner asked 13:20 with a screenshot):** the viewer draws at pixel ratio 1 whatever
  the screen is (`main.ts`: `Number(q.get("pr") || 1)`), so on a 2x screen the picture is drawn at half size and stretched.
  `&pr=2` checked with a simulated 2x screen (canvas 1288 x 670 -> 2576 x 1340, crops LOOKED AT: clearly crisper). Not changed
  in code: making it follow `devicePixelRatio` outside `?study=1` is a one-line change the owner has not asked for yet (it moves fps).
  It does not add detail far from the filmed path; that view stays smeared in every build.
- **Stand-back test (owner, 13:30: "that location was recorded already in a past frame"), sheet 22 LOOKED AT, page section O:**
  new `runs/make/owner_tools/shot_back.mjs` flies backwards from named training cameras (frames 352 and 50; 17 and 34 spacings
  back = 4.6 and 14.4 spacings from the nearest filmed camera; same poses in `owner_land1_c1` and `owner_land1_thin2`). This is
  the fair off-path test the sideways shift was not. Reading: the middle of the room holds in both; thin run 2 has less milky fog
  and walls that read as surfaces (clearest at 34 back from frame 50), plus new bright needles near the top and two white blobs.
  A modest visible gain, no number yet (a holdout score for it does not exist).
- **In flight, LOW lane behind the benchmark jobs:** `owner_land1_full_thin` `20261112-190428-1ee26e` (1920 x 1080 + `--thin 1.0`,
  `runs/make/owner_land1_full_thin/job.sh`); a background waiter links it as `owner_land1_full_thin` and takes pairs, walk and
  stand-back pictures. If the session is gone: `after_job.sh` then `shot_back.mjs` by hand, compare with sheets 21 and 22.
- **Owner asked 13:50 whether several videos of the same place, combined, would help.** Answered yes (expected, NOT measured here).
  Facts checked: `make` takes ONE clip (`cli.py` `add_argument("clip")`), the camera search caps at 400 frames (`MAX_EXHAUSTIVE`),
  and `docs/CAPTURE.md` reserves the off-path clips (side-step, kneeling) as pass B = the sealed TEST footage that stays on the
  phone until the freeze. So extra TRAINING clips must be filmed as their own clips (not pass B), and a multi-clip scene is a
  separate, labelled showcase, not the one-clip benchmark entry. To build if the owner films them: multi-clip ingest in `make`
  (frames named per clip, neighbour pairs inside each clip + a net of pairs across clips, one camera if same lens and size),
  `--exposure` becomes relevant (brightness differs between clips). Not started.
- **Owner asked 13:55 "what about pictures?"** Facts checked: the CLI has only `make` (video in) and the hidden `_train`; no
  photo-folder command, though the pieces (`run_sfm` on a folder, trainers, bundle) run on photo sets (the benchmark scenes are
  125-311 photos). `pillow_heif` is NOT installed, so HEIC photos cannot be read (phone setting "Most Compatible" = JPEG, or add a
  converter). `run_sfm` uses ONE shared camera (`CameraMode.SINGLE`), so mixing photos with video frames needs a camera per
  source. The owner's clip is 1920 x 1080 h264 from an iPhone 16 Pro Max (ffprobe), so filming in 4K is an untried lever.
  Suggested build for a fresh session: ONE intake that takes several clips and/or photo folders, a camera per source. Not started.
- **Owner asked 14:35 "do we really need 100s of pictures?" Measured on the same clip, default camera search:** 400 frames ->
  392 placed (364 s) · 100 frames -> 60 placed (36 s) · 50 frames -> 26 placed (14.6 s). Thinning a pan breaks the overlap between
  neighbours, so the count cannot be cut freely; planned photos are a kinder case and were not tested. Both thinned builds run
  DETACHED (setsid, not tied to a session) with `--priority low`: `runs/make/owner_land1_n100`, `runs/make/owner_land1_n50`
  (`detached.log`, `make.json` in each). When done: link the bundles, `shot_pairs.mjs` + `shot_back.mjs`, LOOK, compare with
  `owner_land1_c1`. Ledger note used in the answer: the feed-forward camera candidate met its camera bar on 24 photos (0.79 deg
  median) but its wiring-check picture was 20.13 dB against 26.04 dB for the baseline.
- **Depth guide:** built, not run, input failed its check (see the 11:36 block). **Full-size "clean" job:** cancelled, not resubmitted.
- **GPU queue at 12:34:** no owner-clip job left; the benchmark's low-lane jobs from last night started running (`a2_courtyard_on_path`).
  Do NOT put owner-clip jobs in front of them again without the owner saying so (told the owner at 12:21 that the benchmark is
  starved: 56 of 71 steps done, 13 blocked mostly on these jobs, PREREG still DRAFT, 0 of 22 arms scored).
- **Uncommitted (owner not asked again):** as listed in the 11:22 block plus `--depth-prior`, `THIN_SATURATE`, `FAST_CAMERAS` (global
  mapper), `raster_mode` + the viewer drawing fix (`viewer/src/main.ts`, ON by default). Tests at 12:04: `test_recon_a2` +
  `test_methods_a2` 11 passed 1 skipped; fast / cli / sfm / video / a1 31 passed; bundle meta passed; `tsc` exit 0.
- **Owner's open decisions:** commit · keep the viewer fix (recommended) · whether solid walls are worth their on-path cost after
  walking both scenes · full size as the quality setting for a final scene · re-film (slower pan, sideways steps, second height).


<!-- archived 2026-11-12 17:35Z by card-trim.py -->

## Current state (2026-11-12 11:36 — thin / brightness / speed results READ)
- **Thin run 1 (`runs/make/owner_land1_thin`, `--exposure --thin 1.0`), LOOKED AT (sheets 13, 14, now on the page as section H):**
  thickness median 22.0 % -> 1.3 %, depth against SfM points 7.6 % -> 1.3 %. BUT `blocked_probe.py` (new, `runs/make/owner_tools/`,
  result `runs/make/owner_compare/blocked_probe.json`): 13 of 392 TRAINING cameras have over 20 % of the picture nearer than a tenth
  of the first build's depth (frames 43-50 fully: 2,212 opaque splats 1-2 % of the scene depth in front of the lens); first build 0,
  exposure build 0. Direct render against the real frame, median over 392 cameras: first 3.2, exposure 7.0, thin 7.7 (the last two
  include the per-photo colour offsets, which the checkpoint does not store). Plain doors also show new yellow smears.
  Cause (reasoned, then acted on): var(z)/mean(z)^2 of an almost opaque near clump over a far wall is about 19, and the cheapest
  way down is to make the clump fully opaque; at W = 1 that out-votes the photos.
- **Fix built (uncommitted): the penalty saturates per ray**, `THIN_SATURATE = 0.1` in `train_a2.py` (r / (1 + r / 0.1)); test
  extended (`tests/test_recon_a2.py`: trap case under the cap, opacity pull 0.0003; the "far > 20 x near" line became "> 8 x",
  11.9 measured). `tests/test_recon_a2.py` + `test_methods_a2.py`: 9 passed, 1 skipped.
  **Thin run 2 in flight:** `runs/make/owner_land1_thin2` (`--thin 1.0` ONLY, no exposure, so the first build is the clean
  comparison), chain `runs/make/owner_tools/thin2_chain.sh` (background task of this session): train (high lane,
  `20261112-163320-f14d0c`) -> bundle -> link `owner_land1_thin2` + pictures -> `blocked_probe.py` -> `offpath_diag.py` on thin2
  and on the exposure run -> `bright_cmp.py`. If the session is gone: read `runs/make/owner_land1_thin2/{train_jobid,jobid}` and
  run the remaining lines of the chain by hand. **Judge by:** blocked cameras (0 wanted), thickness median (22.0 % first build),
  pairs on the path (mean absolute difference 7.9 first build), off-path pictures at 10 and 20 spacings. Then sheet + page section.
- **BRIGHTNESS BUG FOUND 11:50: it is the viewer, not the training (page section K, sheets 16 + 17 LOOKED AT).** Same five cameras,
  0-255, bright third of the real frame: direct render of the model -0.6 · the packed `scene.spz` decoded and drawn by the trainer's
  rasteriser -0.9 · browser viewer -7.1. Cause: Spark's default `blurAmount 0.3` (blur WITH an opacity cut) is for anti-aliased-trained
  scenes; ours are classic. Fix in `viewer/src/main.ts` (uncommitted, ON by default for every bundle): `preBlurAmount` instead, scaled
  by (screen focal / training focal)^2 (`syncPad`), mode from scene.json `raster` (new key written by `bundle.py: raster_mode`, test
  in `tests/test_export_bundle_meta.py`; a bundle without the key = classic, correct for all 13 linked bundles), `?blur=aa` = the old
  drawing, `?blur=fixed` = classic with a fixed 0.3. After: bright third -3.5, mean absolute difference 7.6 -> 6.3; the dark streaks
  in bright areas are gone in the pictures; new minor dark specks on one plain surface in the wide view. The control (`?blur=aa`)
  reproduces the old numbers exactly. NOT explained: the remaining -2.9 against the direct render. Ruled out by measurement and
  removed again: the library's 0..1 colour packing (`splatEncoding`), the splat cut-off (`maxStdDev` 3 and 3.33).
  Tools: `direct_render.py`, `direct_render_spz.py`, `bright_split.py LABEL=SHOTS_DIR ...` (needs `runs/make/owner_compare/_direct`).
  **Consequences:** every picture taken before 11:45 (page sections A-J, all `shots/` folders) used the old drawing; the fair
  first-build reference for new pictures is `runs/make/owner_land1_c1/shots_pad`, NOT `.../shots` (the thin2 chain's last line
  compares against the old one: recompute). The study viewer (`?study=1`) draws with the fix too.
- **Exposure (page section I, sheet 15 LOOKED AT): the exposure model did NOT help.** `bright_cmp.py`, viewer pairs at five cameras:
  mean absolute difference 7.9 (first build) -> 9.9, bright third -6.9 -> -9.8. The dark part of the bright third is the streaks
  inside the windows (blinds), present in both builds. So `--exposure` was dropped from the pending full-size "clean" job
  (now `--mcmc --cap 1500000` only, requeued `20261112-163435-c232f3` behind the fast run; waiter = background task of this session).
  (The owner's "brightness bug" turned out to be the viewer, see the bullet above.)
- **Speed (page section J): `make --fast` now = neighbour pairs + the GLOBAL mapper + one camera search** (`FAST_CAMERAS` in `cli.py`,
  `prepare_frames(mapper=)`; tests 31 passed). `runs/make/owner_speed/speed_try.json` on the 392 rectified frames: neighbour pairs
  with the incremental mapper 382 placed, 5 % of cameras over 9.9 % of the path off; with the global mapper 392 placed, 0.10 % median,
  0.26 % p95, 152 s. Real run `runs/make/owner_land1_fast` (started 11:29:37): cameras stage 132 s (extract 13, match 10, map 107),
  400 of 400 placed (slow: 364 s, 392 placed, then a second search of 392 s), reprojection 0.644 px, focal 816.4. Against the slow
  cameras: median 0.37 % of the path, 0.34 deg; 11 cameras over 1 % (frames 322-326 and 335: beside frames 327-334, which only
  the fast search placed). Model job `20261112-163200-f9b967` pending; the `make` is a background task of this session. **Owed:**
  minutes clip-to-viewer from its `make.json`, pictures (include frames 322-335 through `NAMES=`), LOOK, then say which search was
  right beside the gap.
- **Full size:** `make_owner_land1_full_model` `20261112-155632-712684` was at step 14,000 at 11:35; its waiter packs and pictures it
  (`owner_land1_full`). Not looked at yet.
- Page `runs/make/owner_compare/index.html`: sections A-K, 18 pictures, checked with `page_check.mjs` (fixed to use playwright-core).
- **12:05 thin run 2 RESTARTED:** the high-lane job died at the cap (exit -15, about step 27,500). `thin2_chain.sh` runs again as a
  background task: training `20261112-170120-d36b2e` in the normal lane behind `make_owner_land1_fast_model` and
  `make_owner_land1_full_bundle`. Nothing of thin run 2 has been read yet.
- **Depth guide built 12:00, NOT run (uncommitted, opt-in):** `train_a2 --depth-prior FILE.npz [--depth-weight 0.2]` = 1 - weighted
  Pearson correlation between rendered depth and a feed-forward depth map of the same training photo (`depth_prior_loss`,
  `DepthPrior`, `depth_moments` shared with `--thin`); tests `test_depth_prior_loss_known_answers`, `test_depth_prior_file`;
  `tests/test_recon_a2.py` + `test_methods_a2.py`: 11 passed, 1 skipped (GPU tests included, 12:04).
  Maps made: `runs/make/owner_land1_depth/ff.npz` (MapAnything, 392 frames, chunks of 128, 28.5 s, peak 15.04 GiB; `job.sh` there).
  **Known-answer check FAILED for this clip:** against 45,180 SfM points in 40 cameras, one scale per picture: median 5.2 % off,
  27.4 % over 10 % off, per-picture correlation median 0.913, worst 0.206. Thin run 1 had 1.3 % (first build 7.6 %). The model's
  confidence is flat (median 1.0000, 95th percentile 1.12) and does not separate good from bad (4.6 % against 5.3 %), so the
  1 - 1/conf weight would use about 9 % of the pixels: switch to a uniform weight before any run. Verdict: do not spend GPU on it
  unless thin run 2 fails on plain walls; a better depth source (e.g. the DA3 adapter `ff_da3.py`, no environment built) would
  have to pass the same check first.
- **GPU note (11:56):** thin run 2 trains at about 31 steps/s even alone on the card (the first thin run: 39 to 42; the saturated
  rule leaves more overlap to draw), so the high lane's 900 s cap will probably kill it near step 28,000 (`gpuq cancel` only
  works on pending jobs; the process was NOT killed by hand). `thin2_chain.sh` now submits the training in the NORMAL lane with
  `--timeout 3600`: if `runs/make/owner_land1_thin2/model/ckpt.pt` is missing, just run `bash runs/make/owner_tools/thin2_chain.sh`
  again. Do not take browser screenshots or run small-lane jobs while a timed training runs.
- **Full-size "clean" job (`--mcmc --cap 1500000`, 1920 x 1080): CANCELLED while pending at 11:56** so it does not sit in front of
  the fast scene's bundle and thin run 2. Resubmit `bash runs/make/owner_land1_clean/job.sh` (normal lane, `--timeout 7200`) once
  the fast run's `make` has finished, then `after_job.sh` for the pictures. Lowest priority of everything queued.
- The benchmark's low-lane jobs from last night (`a2_courtyard_*`, `a3_*`, `a5_*`, `ref_seed_noise_garden_s1`, `make_make_model`)
  are still pending behind this work.

## Current state (2026-11-12 11:22 — HANDOFF of the owner-clip work: read this block first; the 10:40 block went to the archive)
- **The owner's sideways clip** `data/owner/land1/IMG_1053.MOV`. Everything shown to the owner is on ONE local page:
  `runs/make/owner_compare/index.html` (sheets 1-12; never publish it, private footage). Helper scripts (copied out of the session
  scratchpad): `runs/make/owner_tools/` (`shot_pairs.mjs` same-camera pairs, `shot_walk.mjs`, `sheetx.py`, `bright_cmp.py`,
  `offpath_diag.py`, `contrib_probe.py`, `speed_try.py`, `after_job.sh`, `thin_chain.sh`; playwright at `/tmp/claude-1000/pw`).
- **Findings so far (each LOOKED AT):** (1) sideways clip: 392 of 400 frames placed, on the path the scene matches the real frame
  (`runs/make/owner_land1`, viewer `?bundle=owner_land1`). (2) black blobs = the viewer's 60 deg view against the footage's 36.6 deg:
  `&fov=photo` shows none. (3) new packing rule (`--order contribution`): bundle 1,023,398 or 629,312 splats instead of 1.5M with no
  visible loss on the path; it does NOT clean the wide view. (4) hiding "weak" splats in the viewer eats walls. (5) exposure drifts
  by a factor up to 1.37 across the clip; bright third of the picture 7 levels darker than the real frame. (6) off the path the scene
  breaks because plain walls are fog (thickness 22 % of the distance); see the 11:08 block. (7) time: 33 min per clip, two thirds
  is camera search done twice; see the 11:15 block.
- **Uncommitted code (owner has not been asked to commit; all defaults unchanged, all opt-in):** `afterframe/cli.py` (`--long-side`,
  `--fast`), `afterframe/poses/sfm.py` (`pairing="video"`, `video_pairs`), `afterframe/ingest/video.py` (pass-through),
  `afterframe/export/support.py` + `bundle.py` (`compute_contribution`, `--order contribution`, `--min-contribution`),
  `afterframe/recon/train_a2.py` (`--thin`), `viewer/src/main.ts` (`?fov=`, view `clean`), tests in `tests/test_export_support.py`,
  `tests/test_recon_a2.py`, new `tests/test_make_fast.py`. Last runs: 20 + 9 (1 skipped) + 30 passed, `tsc` exit 0.
- **In flight at 11:20 (each has a background waiter in the old session; if that session is gone, do the "after" by hand:
  `bash runs/make/owner_tools/after_job.sh JOBID_FILE BUNDLE_DIR VIEWER_NAME SHOTS_DIR` after fixing its `SP=` line):**
  - `owner_land1_thin` (exposure + `--thin 1.0`): trained and bundled; its thickness measurement was running. RESULT NOT READ YET:
    `runs/make/owner_land1_thin/{model,bundle,shots}`, diag log = queue log of `owner_land1_thin_diag`.
  - `owner_land1_exposure` `20261112-155227-07a453` (exposure only): running at 11:18 -> `runs/make/owner_land1_exp`. Then run
    `offpath_diag.py` on it too (the chain skipped it).
  - `make_owner_land1_full_model` `20261112-155632-712684` (1920 x 1080 stock) and `owner_land1_clean` `20261112-155644-013513`
    (1920 x 1080 + mcmc + exposure): pending -> `runs/make/owner_land1_full{,_c1}`, `runs/make/owner_land1_clean`.
  - CPU: `speed_try.py` comparison of fast camera searches -> `runs/make/owner_speed/speed_try.json` (slow: over 8 min on its first
    variant at 11:18). Then the real `make --fast` run (command in the 11:15 block).
- **Owed to the owner, in order:** thin result (thickness number + off-path pictures + on-path check) · brightness result
  (`bright_cmp.py`: bright third -6.9, mean absolute difference 7.9 to beat) · fast-mode proof (frames placed, poses, minutes) ·
  full-size pictures. Tell them plainly when something did not help.
- **Their open decisions:** commit the changes · make `&fov=photo`, the contribution packing (floor 10 px) and `--fast` the defaults for
  phone clips · re-film with sideways steps, a second height, locked exposure (the only cure for unfilmed space).

## Current state (2026-11-12 11:15 — owner: "optimize the speed of the processing, it's kind of slow"; time budget measured, a matching test running)
- **Where the time went, `runs/make/owner_land1/make.json` (31 s clip, 400 frames at 960 x 540; clip to viewer 09:51:55 -> 10:25:15 = 33 min):**
  frames 9 s · camera search 364 s (extract 17, match 197, map 148; 8 threads, `cli.py:192`) · the baseline's OWN camera search again
  392 s (`stage_model_cameras`, 16 threads) · training 382 s · bundle stage 755 s wall (queue wait included, the job's own time is not
  recorded: `started` is None in the queue record). At 1920 x 1080: 1,714 s (match 1,162) + 1,359 s = 51 min of camera search before
  training, and it placed fewer frames (383 against 392).
- **Levers, largest first (none built; every one must stay OPT-IN for `make`, the benchmark's A1 defaults are preregistered):**
  1. match neighbours instead of every pair: 79,800 pairs for 400 frames now. TEST RUNNING (CPU, background, `speed_try.py` in the
     scratchpad -> `runs/make/owner_speed/speed_try.json`): sequential overlap 20 · the same plus all pairs over every 8th frame ·
     that with `mapper="global"` (an option `run_sfm` already has); each compared with the baseline's cameras (position residual in % of
     the path extent, rotation in deg, frames placed, seconds). Last night sequential-only shattered the UPRIGHT clip (19 %): judge
     on placed frames, not on speed alone.
  2. one camera search instead of two: stage `cameras` solves RADIAL on the raw frames and rectifies; the model stage then solves
     PINHOLE again on the rectified frames. Poses and 3D points of the first are valid for the second (only the intrinsics change):
     write the baseline's `sfm/` from the first result. Saves 392 s here, 1,359 s at full size. Needs `a1.sfm_matches` to accept it.
  3. camera search at half size, training at full size (scale f, cx, cy by the factor): removes the 4.7x camera cost of `--long-side 1920`.
  4. fewer frames for the search (150 = 11,175 pairs) and register the rest against the result.
  5. record the bundle job's own seconds, then look inside it (support + contribution + collision + frames + spz).
  Not the bottleneck: training (382 s of about 1,150 s of work).
- **Owner, 11:10: "Do that" (= read the matching test; if the fast cameras agree, build it in and remove the duplicate search).**
  BUILT 11:13, uncommitted, default path untouched: `make --fast` = (a) `run_sfm(pairing="video")`: each frame with its next 20 + every
  pair among each 8th frame (`video_pairs`, 8,918 pairs for 400 frames against 79,800), 16 threads for the cameras stage; (b) the model
  stage skips the baseline's second camera search and `_train --fast` trains the stock trainer on `out/prepared` (already a pinhole
  scene written by `prepare_frames`). Stage keys change only when `fast` is set. Tests: new `tests/test_make_fast.py` (3) +
  `test_cli_make.py`, `test_poses_sfm.py`, `test_ingest_video.py`, `test_methods_a1.py`: 30 passed.
  **NOT yet shown on real footage:** the comparison test (`speed_try.py`, rerun 11:10 after a hook fix) was still on its first variant
  at 11:13. When `runs/make/owner_speed/speed_try.json` exists: read frames placed, seconds, position / rotation residual against
  the baseline for `seq20`, `hybrid20_8` (= what `--fast` uses), `hybrid20_8_global`. Then the real run:
  `tools/afterframe make data/owner/land1/IMG_1053.MOV --out runs/make/owner_land1_fast --max-frames 400 --seed 0 --fast`
  (do not start it while the comparison test holds the CPU: the timing is the point), compare `make.json` seconds with
  `owner_land1`, link, pictures, `bright_cmp.py`, LOOK. If hybrid loses frames or the poses disagree, say so and keep exhaustive.

## Current state (2026-11-12 11:08 — owner: "the space falls apart further from the path, can we improve it, do research"; diagnosis + research done, first fix queued)
- **Diagnosis, measured on `runs/make/owner_land1/model/model` (job `20261112-155939-bd2a0f`, script `offpath_diag.py` in the scratchpad;
  sheet `runs/make/owner_compare/11_sideways_offpath_diagnosis.jpg`, LOOKED AT 11:00):**
  - the scene is FOG, not surfaces: std of depth along a ray = median 22.0 % of the distance (85.7 % of pixels over 10 %, 39 % over
    25 %), the same near SfM points and away from them; the thickness map is white on plain walls, dark on textured objects.
    Caveat: a std is pulled up by faint far-away splats; read it with the map, not alone.
  - rendered depth against the SfM points seen by the same camera (45,147 points, 40 cameras): median 7.6 % off, 36.5 % over 10 % off.
  - only 33.7 % of the picture is within 12 px of an SfM point (the rest has no geometric anchor).
  - view-dependent colour is NOT the cause: off-path renders with SH degree 0 and 3 look the same.
  - a camera moved 10 spacings sideways still holds; at 20 it can end up inside a wall's haze and the picture is gone.
- **Research (subagent, 21 tool uses, sources read; its ranking is its own inference):** no benchmark measures any fix on off-path views
  of a casual indoor video. Best supported: (1) depth loss, Pearson (scale-free), weighted by the estimator's confidence, weight 0.2
  (DN-Splatter, Apache-2.0, github.com/maturk/dn-splatter; Pi-GS arXiv 2602.03327), with depth from a MULTI-VIEW model (MapAnything is
  installed; its npz already holds `depth conf` per frame); (2) dense initialisation from the feed-forward point map (Pi-GS: 1.01M points
  against 1,028 from COLMAP on one scene; EDGS, CVPR 2026); (3) MCMC + opacity / scale L1 0.01. Caveats it found: the EUVS benchmark
  (arXiv 2412.05256, abstract) says geometry fixes do not solve LARGE view changes; ViewExtrapolator (2411.14208, search summary) says depth
  regularisation barely helps where nothing was observed; StableGS (2503.18458) says distortion losses do not remove 3DGS floaters;
  Nerfbusters' protocol (train on one path, test on another) is the one to copy. Generative repair (Difix3D+, NVIDIA research-only
  licence) hallucinates. Not verified by it: SH degree, pose refinement, which depth estimator is best indoors, most licences.
- **First fix, built and queued:** `train_a2 --thin W` (uncommitted; NOT a preregistered switch, default 0 = unchanged loop): from step
  3000 adds W x mean over the picture of var(z) / mean(z)^2 along each ray (second render per step). Known-answer test added
  (`tests/test_recon_a2.py`: one Gaussian 0, two layers grow with their gap, gradient pulls them together); `tests/test_recon_a2.py` +
  `test_methods_a2.py`: 9 passed, 1 skipped (not the new one). Job `owner_land1_thin_train` `20261112-160409-54e58a` (HIGH lane, 900 s
  cap: if the log ends without "thin trained", resubmit `runs/make/owner_land1_thin/train.sh` as normal): 960 x 540, `--exposure --thin 1.0`.
  Background `thin_chain.sh`: bundle (`runs/make/owner_land1_thin/bundle.sh`), link `owner_land1_thin`, pictures, then `offpath_diag.py`
  on the `exp` and `thin` runs (if `exp` was not finished it is skipped: run it by hand).
  **Judge by:** thickness median (22.0 % now), depth against SfM points (7.6 %), `bright_cmp.py` / the pairs on the path (must not get
  worse), and the off-path pictures at 10 and 20 spacings. W = 1.0 is a first guess, not tuned.
- **Next builds if thin helps or not (none started):** (a) depth prior: run MapAnything on the 392 frames (last night's tool wrote
  `runs/make/owner_passA_ff/ff.npz` with `depth conf`; find its command in the queue log of `owner_ff_cameras150`), add a Pearson depth
  loss weighted by `conf` to `train_a2`, mask windows / mirror by low confidence; (b) dense initial points from the same point maps;
  (c) the 2DGS trainer `train_a5` exists but its checkpoints are refused by the bundle (no viewer path yet).
  Honest ceiling: none of this fills space the phone never saw.


<!-- archived 2026-11-12 16:10Z by card-trim.py -->

## Current state (2026-11-12 10:40 — the SIDEWAYS clip works; two causes of blobs / blur found and measured; three jobs still to come)
- Owner, 10:00: "still raw and blurry, black edged, hella noise, is it fixable … I added a horizontally shot video in Downloads".
  Clip: `data/owner/land1/IMG_1053.MOV` (1920 x 1080, 31.3 s, 940 frames, daylight). Comparison page for the owner:
  `runs/make/owner_compare/index.html` (9 sheets; scripts `sheet.py`, `sheet2.py`, `sheetx.py`, `shot_walk.mjs`, `shot_pairs.mjs`,
  `contrib_probe.py` in the session scratchpad `/tmp/claude-1000/-home-star-Projects-Afterframe/e7253500-…/scratchpad/`).
- **First build `runs/make/owner_land1`** (400 frames at 960 x 540, stock, 30,000 steps): 392 of 400 frames placed (upright clip 214 of
  400), training wall 382 s, 2,164,783 splats, wiring pass. Viewer `?bundle=owner_land1`. **LOOKED AT 10:27-10:33:**
  - at five filmed cameras, the scene drawn from the SAME camera matches the real frame across the whole picture (smears only on
    window blinds, the mirror, the fridge door). NOTE: `shot_bundle.mjs` "photo / render" pairs are NOT like for like (its teleport
    keeps the start direction); use `shot_pairs.mjs` (snap, then `setPhotoAlpha(0)`).
  - wide view (60 deg): whole room recognisable, dark blobs along the top, smears at the sides. At the footage's own angle
    (`&fov=photo`, 36.6 deg): no blobs, close to the video at the start, softer further off the path. 45 deg: a thin band of blobs.
- **Cause 1 (viewer):** it explores at 60 deg up-down, the frames cover 36.6. New, uncommitted, `viewer/src/main.ts` (tsc exit 0):
  `?fov=photo | 20..100` (STUDY keeps 60) and a view `clean` (key C, `?mode=clean`: weak splats not drawn, empty space grey).
  `clean` is NOT a win: with the honest rule, or views < 3, or views < 1, it removes the blobs AND eats walls and floor (sheets 5, 8).
- **Cause 2 (packing), measured by job `20261112-153434-99e41b`:** of 2,164,783 trained splats 519,227 (24.0 %) were never drawn by any
  training camera and 1,141,385 (52.7 %) total under 1 pixel over all 392 photos. The bundle rule "largest 1.5M by opacity x volume" keeps
  712,312 of those and drops 664,783 others, 104,988 of them drawn (>= 10 px): on-path picture against the full model PSNR median
  33.2 dB, worst 26.6. Keeping "contribution >= 1 px" instead: 1,023,398 splats, median 64.8 dB, worst 56.8.
  New, uncommitted: `export/support.py` `compute_contribution` (exact: gradient of a ones-colour render) + `--order contribution
  --min-contribution` in `support` and `bundle` (defaults unchanged); 2 new known-answer tests; `tests/test_export_support.py`,
  `test_export_bundle_meta.py`, `test_export_budget.py` 20 passed. The `--small` lane is too small for a bundle (held 11.5 GB).
- **Repack LOOKED AT 10:50 (`runs/make/owner_land1_c1`, 1,023,398 splats, viewer `?bundle=owner_land1_c1`; sheets 9, 10): the number and
  the eye only half agree.** On the path, actual-pixel crops of old and new packing look the same (new marginally smoother on a door
  panel). Wide view: the mottled blobs along the top became plain black, the side smears stayed. So the new rule makes the bundle a
  third smaller at no visible cost; it does NOT clean the wide view. The 10:40 message to the owner said it "should remove the stray
  blobs": corrected to the owner at 10:52. Queued: floors 10 px and 50 px (`20261112-155021-bbce59`, `runs/make/owner_land1_c{10,50}`).
- Seen in the crops: where a real frame has blown-out windows the scene shows streaky blinds (other frames exposed them differently):
  the exposure switch of the cleaner training is aimed at exactly this.
- **Owner, 10:51: "Fix the brightness bug too".** Read as the exposure problem just described to them (not asked back). Measured on
  `runs/make/owner_land1/model/sfm` (the same 16,631 points in different frames, 387 frames): per-frame brightness offset 5-95 pct
  spread 0.17 stops (factor 1.12), full range -0.16 to +0.30 stops (factor 1.37). Scene against real frame at five cameras
  (`bright_cmp.py` on `shot_pairs` pictures): brightest third of the picture 3 to 10 levels (of 255) darker in the scene. Frames use
  the full 0-255 range (the clip is `tv` range, converted correctly): no range bug in ingest.
  **Queued `owner_land1_exposure` (`20261112-155227-07a453`, `runs/make/owner_land1_exp/job.sh`):** the first build with ONE change,
  `train_a2 --exposure`; a background command links `owner_land1_exp` and takes `p*`, `wphoto_*`, `w60_*`. Then: `bright_cmp.py` on
  its shots against `owner_land1_c1` (same packing), window crops, LOOK, tell the owner.
- Also new, uncommitted: `make --long-side N` (default 1600 = PREREG section 8; `tests/test_cli_make.py` 6 passed).
- **Queued at 10:57, in this order (normal lane; a low benchmark job `a3_chain_every8` was running; never kill it).** Each has a
  background waiter in this session that links the bundle into the viewer and takes pictures (`after_job.sh` in the scratchpad:
  `p1..p5_photo/render` at the frames named in `runs/make/owner_compare/pair_frames.txt`, `wphoto_*`, `w60_*`). If the session is
  gone, do that by hand, then LOOK, add sheets to `runs/make/owner_compare/` and tell the owner:
  1. `owner_land1_cx_bundles` `20261112-155021-bbce59`: repacks with floors 10 px and 50 px -> `runs/make/owner_land1_c{10,50}`.
  2. `owner_land1_exposure` `20261112-155227-07a453`: the brightness fix alone at 960 x 540 -> `runs/make/owner_land1_exp` (viewer name
     `owner_land1_exp`). Judge with `bright_cmp.py` (baseline: bright third -6.9, mean absolute difference 7.9 for `owner_land1_c1`).
  3. `make_owner_land1_full_model` `20261112-155632-712684`: stock at 1920 x 1080 (cameras: 383 of 400 placed, baseline 383 of 383,
     camera search 1,714 s + 1,359 s). The waiter finishes `make`, then packs with the new rule -> `runs/make/owner_land1_full_c1`
     (viewer name `owner_land1_full`).
  4. `owner_land1_clean` `20261112-155644-013513`: 1920 x 1080 + `train_a2 --mcmc --cap 1500000 --exposure`, packed with the new rule
     -> `runs/make/owner_land1_clean` (viewer name `owner_land1_clean`).
- **For the owner to decide:** make the new packing rule and the footage-angle view the DEFAULT for phone clips (both change what the
  study viewer shows unless kept out of STUDY); commit the three uncommitted changes.

## Current state (2026-11-12 09:58 — the owner had not SEEN the before / after; a local comparison page now exists)
- The owner asked "what was the finished product, I didn't see the before and after". Built from the saved screenshots (no new
  training): `runs/make/owner_compare/{index.html,1_before_after.png,2_after_vs_real_photo.png,3_middle_pieces.png}`; the sheet
  script is in the session scratchpad (`sheet.py`, PIL, run with `.venv/bin/python -I`). All three sheets LOOKED AT 09:50.
- What they show (same reading as 00:25 / 01:02): first scene against best scene at the same three spots, no visible gain,
  the after scene has MORE smear on the flanks at the start; honest view flags 69.3 % then 74.5 %. The scene matches the real
  frame only inside the upright filmed strip. Piece 1 weak, piece 2 recognisable near its path. Told to the owner as
  "there is no improved version to show".
- The four scenes still load from the viewer on port 5391 (`?bundle=owner_passA | owner_stitch | owner_piece1 | owner_piece2`,
  each answered 200 at 09:55).
- **Slip, told to the owner:** `firefox --new-window …` from the agent shell did NOT open on the agent screen: the owner's own
  Firefox was running on the real desktop (pid 1890527, `DISPLAY=:0`) and took the request over. Never launch `firefox` to
  show a page. The chrome-devtools MCP failed too ("Could not find Google Chrome executable … /opt/google/chrome/chrome");
  `viewer/` has no playwright: a headless check worked with `createRequire('/home/star/Projects/Solmaze/')`.
- Nothing else changed: no executor running, the "Not written" list of the 23:35 block stands.

## Current state (2026-11-11 23:10 — why the owner's clip looks bad: four pipeline losses measured; a 400-frame camera run started)
- The owner asked how to improve the result WITHOUT re-filming. Measured on `runs/make/owner_passA` (numbers only):
  - frames written at **540 x 960** from a 1080 x 1920 clip (`frames.json` `reduction_factor` 2: the "long side <= 1600 by a
    whole factor" rule halves every 1080p phone clip); the model trained at 537 x 957, a quarter of the pixels.
  - 150 of 1,202 decoded frames picked; **80 of 150 got no camera** (files 30-107 = 7.9 s to 28.4 s, and 141-142). 30 of those
    80 are at least as sharp as the median placed frame (medians 170.5 placed, 92.3 lost): blur is not the whole reason.
    COLMAP built a SECOND piece (`prepared/sfm/models/1`: 16 frames, files 74-92, 447 points) that `poses/sfm.py` drops.
  - 4,571 starting points (the aloe test clip: 54,317, `docs/VIDEO_INGEST.md`).
  - one frame covers 36.4 deg horizontally (60.7 vertically); the viewer explores at 60 deg vertical (`main.ts:10`), about
    91 deg horizontally on a 16:9 window: about two thirds of the screen width at a filmed position was outside that frame.
  - camera search = SIFT + exhaustive on CPU (`poses/sfm.py:62-78`); the installed pycolmap also has ALIKED, LightGlue and a
    sequential matcher (unused). The stock trainer has no camera refinement and no exposure model.
- **Started 23:08 (CPU only):** `tools/afterframe make data/owner/passA/IMG_1052.MOV --out runs/make/owner_passA_f400
  --max-frames 400 --seed 0 --stage cameras`. Read `frames_placed` in `runs/make/owner_passA_f400/make.json`.
- **Order proposed to the owner (nothing built, nothing decided):** (1) cameras for the lost half: 400 frames, then
  ALIKED + LightGlue, then MapAnything cameras for frames still unplaced; (2) full-resolution frames in `make` (the PREREG
  section 8 rule is the owner's to change before the freeze); (3) viewer / bundle: cull long thin splats and low-support
  splats, never draw black for "nothing here"; (4) the A2 switches + camera refinement + a depth prior on this clip;
  (5) blur-aware training; (6) generative repair last (it invents).
- The session scratchpad of the 22:35 / 22:50 screenshots is gone: `shot_owner.mjs` and `shot_owner_honest.mjs` must be rewritten.
- Executors 55c / 52f / 61: as in the 22:55 block (at 23:01 52f's report had verification lines while its STATE said running).

## Current state (2026-11-12 00:30 — the clip iteration reached its stop rule; one last job is queued: the two middle pieces as SEPARATE scenes)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **Result of the stitched job** (`20261112-042838-3ef5f4`, exit 0; `runs/make/owner_passA_stitch/{sfm/stitch.json,model,bundle,shots}`):
  the gate REJECTED both middle pieces (68 frames: rotation residual median 15.8 deg, leave-half-out scale 3.14 / 0.63 ·
  61 frames: 26.5 deg, scale 9.35 / 2.67), so the two methods disagree about the middle of the clip and nothing says which
  is right. Only the main piece went in: **214 of 400 frames (53.5 %)**, the same two stretches as the first scene (clip
  frames 0-85 and 272-399 of 400: the first 8.6 s and the last 12.8 s), three times denser. 30,000 steps, 1,431,676 splats,
  training wall 1,518.9 s. Main piece's own fit: rotation residual median 2.17 deg, leave-half-out position 2.5-4.0 % of the
  path extent, scale 1.019 / 0.995.
- **LOOKED AT (00:25), first scene against new at the same three spots** (same physical distance: 22.9 spacings in the new
  scene = 10 in the old): no visible gain. Start view: the filmed strip is as recognisable, the flanks carry MORE smears.
  About 1 m forward: about the same, the upper part slightly cleaner. About 1 m aside: streaks on black in both. At three
  filmed cameras the render matches the real photo inside the filmed portrait strip; the flanks are smears. Honest view flags
  74.5 % (first scene 69.3 %). Viewer: `http://localhost:5391/?bundle=owner_stitch`.
- **Correction owed and given to the owner:** the "2.7 m forward" of the 22:55 report was in the first scene's own units,
  which are not metres; by MapAnything's metric estimate the move was about 1.0 m (first-to-last camera 4.09 m).
- **Stop rule reached** (two rounds in a row under +5 points of connected coverage: 51 -> 52-53.5 -> 53.5). Told to the owner.
- **DONE 00:58, LOOKED AT 01:02 — the two middle pieces as separate scenes** (job exit 0; `runs/make/owner_passA_pieces/piece{1,2}/{model,bundle,shots}`;
  viewer `?bundle=owner_piece1`, `?bundle=owner_piece2`): piece1 (68 frames, 868,632 splats, honest view flags 64.1 %): on its
  filmed path partly recognisable but much blurrier than the photo, a few steps on only a pale haze: WEAK. piece2 (61 frames,
  1,351,504 splats, 73.7 %): at its first camera and 5 steps forward recognisable and fairly sharp; at its middle camera
  mostly smeared: MIXED. Neither connects to the main scene. **The clip iteration is finished; the owner was told.** What
  would still be untried: pose refinement during training from the feed-forward cameras (a build, uncertain on blurred frames).
- (history) the job as it was queued: `20261112-052637-8d2912`
  `owner_pieces_chain` (normal priority; script `runs/make/owner_passA_pieces/job.sh`) trains and bundles the two middle
  pieces as their own scenes: `piece1` (68 frames, clip frames 93-160 of 400), `piece2` (61 frames, 189-249). When done:
  `ln -sfn $PWD/runs/make/owner_passA_pieces/pieceK/bundle viewer/public/owner_pieceK`, screenshots with the scratchpad
  `shot_bundle.mjs` (run it from `viewer/`, args: out dir, bundle name, spacings), LOOK, tell the owner. piece2's scale
  against MapAnything was 0.0067 (the camera may be turning on the spot there): expect a flat, fragile scene; say what is seen.
- Everything else as the 23:35 block below (55c / 52f / 61 recorded, 52f merged; not written: 52i, A3m chain, 55d, 52h).

## Current state (2026-11-11 23:35 — the owner wants the SAME clip iterated "until diminishing returns"; 55c / 52f / 61 are done and recorded; no executor running)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **THE TASK IN HAND (owner, 23:00: "can't we just reiterate on this clip", "iterate on the processing until there is diminishing
  returns").** Stop rule told to the owner: score = share of the clip's frames in ONE connected scene; stop after two rounds
  in a row that add under 5 points; then train once on the best and LOOK. The orchestrator does this itself (private footage).
  - Rounds so far (camera finding only; outputs under `runs/make/owner_tries/`, scripts in the session scratchpad
    `sfm_try.py`, `sfm_try_pinhole.py`, `show_try.py`, `cmp_cams.py`, `stitch.py`):
    150 frames stock: 70 placed (47 %), a second piece of 16 dropped · **400 frames stock** (`runs/make/owner_passA_f400`):
    pieces 204 / 59 / 57 / 2, best 51 % · 400 + sturdier features (affine shape, DSP, guided matching; `r2a`): pieces
    208 / 63 / 61 / 26, best 52 % · 400 + looser acceptance (`r2b`): 31 % (shatters into 18 pieces) · all 1,202 frames,
    neighbours only (`r3`): best 19 % (225), 977 placed in 15 pieces. Reading: feature matching cannot bridge the blurred
    stretches however many frames it gets; the pieces themselves hold 80-90 % of the clip.
  - MapAnything on the 150 picked frames, one pass, offline (`runs/make/owner_passA_ff/ff.npz`): placed 150 of 150. Against
    COLMAP on the 70 shared frames: position residual median 2.9 % of the path extent, **rotation median 7.2 deg (over the
    5 deg bar): NOT trained on directly.** Used only to place pieces against each other.
  - `stitch.py` (dry run on the 150-frame data): per piece, rotation from the chordal mean of orientations, scale + shift
    from centres. The 70-frame piece: rotation residual median 2.25 deg; fit on one half in time, predict the other: position
    median 2.4 % of the extent, rotation 1.0 deg, scale ratio 1.006. The 16-frame piece is degenerate (scale ratio -25 / +42).
    **Gate fixed at 23:30 before the real run:** rotation residual median <= 5 deg, leave-half-out scale in [0.8, 1.25] and
    position median <= 5 %, both ways; else the piece is left out.
  - **QUEUED: job `20261112-042838-3ef5f4` `owner_stitch_chain`** (normal priority, behind `a1dev_bicycle_on_path_s0`;
    script `runs/make/owner_passA_stitch/job.sh`): MapAnything on 150 of the 400 frames -> stitch the pieces of `r4`
    (sturdier features + the stock PINHOLE camera; falls back to the stock 400-frame pieces if `r4.out` is not valid) ->
    30,000 steps -> bundle `runs/make/owner_passA_stitch/bundle`. Read `…/stitch.out`, `…/sfm/stitch.json` and the queue log.
  - **Then:** link the bundle as `viewer/public/owner_stitch`, screenshots with the scratchpad scripts (raw + honest, same
    three positions), LOOK, tell the owner what changed against the first scene. Next lever if it helps: frames not in any
    piece could be added with a pose refinement during training; if it does not help, say so and stop (that IS the answer).
  - Privacy as before: no picture or description of the place outside this project folder.
- **Recorded this stretch:** **55c** `d1022ba` done (arm A loads from the study server: `/players/a/app/`, `/bundles/<id>/`;
  precheck 36 loads 0 failed; OPEN: X is turned 66.2 deg against V and A because the shipped viewer drops the camera's roll,
  fix = re-export X's ply rotated; A shows one leftover line "range: not measured yet"; before a sitting run
  `npm --prefix viewer run build:study`) · **52f** `b30b95a` done, MERGED to main (fast-forward after merging main into the
  branch; tests rerun in the worktree and on main, exit 0; `{seed}` is now the method seed, the run draw is `{run_seed}`) ·
  **61** `f9e4d82` done with findings (AnySplat: B1 PASS on 41 photos only, median 3.726 deg; B2 3 of 6 MISSED; fx / fy ratio
  1.38 unexplained; VGGT-1B was NOT fetched; the mapanything env freeze hash before != after, unexplained).
- **Not written:** 52i (real stage commands + `sealed_recipe.json` + `mipnerf360_extra` source rule) · A3m chain · 55d (X's roll;
  the leftover line in A) · 52h. Three executor slots free.
- **For the owner:** as the 22:55 list below, plus: whether AnySplat becomes a candidate of its own.


<!-- archived 2026-11-12 06:00Z by card-trim.py -->

## Current state (2026-11-11 22:55 — 55b recorded: arm A of the user test cannot load; three executors running: 55c, 52f, 61)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **Running (all sonnet, dispatched 22:44, cap 23:44; no hand-back by 23:59 = TaskStop + BLOCKED "cap: no verdict"):**
  - **55c** (main; port 5398): arm A served by the study server itself (`/players/a/app/` from `viewer/dist-study`,
    `/bundles/<id>/`), the viewer posts ready / error / stop_key in study mode (`study=1`) and hides its readout; X forwards
    the stop key; why X does not start at the clip's first camera. On hand-back LOOK at `runs/study/prep/aloe/shots/{A,X}.png`.
  - **52f** (worktree `.pq/wt/pq44`, branch `pq52-sealed-recipe`, fast-forwarded to `5547d5f`): NARROWED to the driver side:
    one chain stage per (scene, method, seed), seeds from the frozen recipe's `seeds` field, per-seed failure markers,
    exit code 41 = "own cameras failed" -> `<run>/camera_failures.json`, tokens `{seed}` `{render_dir}` `{runs}`,
    `meta_core` seed, `docs/SEALED_RUN.md:139`. Made-up stages only. Merge with `afterframe-merge` (run its tests on MAIN too).
  - **61** (main; GPU through the queue): AnySplat (MIT tag; comparator only) in `third_party/envs/anysplat`; every run-time
    fetch listed BEFORE the first run, source code never fetched by the package, jobs offline; B1 on garden.
- **55b recorded done-with-findings** (`0c4997d`; its five pictures were looked at): V 12/12 and X 12/12 load, **A 0/12**
  (`prep.VIEWER_URL` = `http://127.0.0.1:5391/`, a dev server that answers on `localhost` only; and the explore page hears
  its own origin only while the viewer posts nothing). X does not start at the clip's first camera. The readout strip of
  the viewer would be on the participant's screen. Cost of preparing one place: 1,369.97 s (x 12 = 4.57 h, a lower bound:
  7,000-step rehearsal model). The "stop screen is dark, not red" line is NOT a defect: the brief's word was wrong (the
  page shown after a stop is the app's own, dark by design; `explore.html`'s `#300` layer is under it).
- **The owner's clip, second look (22:50):** three more pictures in `runs/make/owner_passA/shots/` (`6_`, `7_`, `8_…_honest.png`,
  state in `shots_honest.json`): the honest view flags **69.3 %** of the splats as "not filmed" (`fadedShare` 0.6925). At the
  first filmed camera it turns most of the picture grey, INCLUDING parts the raw view shows correctly, and it leaves black
  streaks at one side untouched; 10 spacings forward it keeps a smeared region as "filmed". So on this clip the layer is
  neither a clean mask of the bad parts nor harmless: a finding, no number (no held-out photo of this place exists).
  The one-off scripts are in the session scratchpad (`shot_owner.mjs`, `shot_owner_honest.mjs`); `tools/shot_viewer.mjs`
  still cannot reach the 15:09 server (it answers on `localhost`, not `127.0.0.1`).
- **PREREG §11 (draft, `656e8de`, 22:45):** in the sealed TEST run a method's seeds are fixed in the frozen recipe (A1
  [0,1,2]; the VAL-selected candidate [0,1,2]; a method that rides along [0] with the `one seed:` label); no stage chooses
  seeds from a score, because the renders are hashed once before scoring. FOR THE OWNER to accept or change.
- **Not written:** **52i** (after 52f): `sealed_recipe.json` + the four REAL stage commands + a source rule for set
  `mipnerf360_extra` (`registry.py:225`, `normalise.py:265`) · the **A3m chain** (hash check of the DINOv2 hub folder +
  offline first) · **52h** rehearsal on ONE DEV scene, then ONE opus re-review before the freeze.
- **For the owner (added now):** the seeds rule above · whether X must start at the clip's first camera (55c reports why
  it does not) · re-film (landscape, light, half speed, no bare wall filling the frame) and whether the 40 s clip was pass A.
- **Seals at 22:38:** 0 tags · PREREG DRAFT · 0 freeze / sealed lines · 0 sealed run folders · 23 pool names, 0 on disk ·
  extra zip absent · production journal 0 bad lines in 30 min.

### Next (in order) — supersedes every list below
1. Hand-backs of 55c, 52f, 61: `pq_record.py --check NN`, look at every picture, record; merge 52f (`afterframe-merge`).
2. Write and dispatch 52i; then the A3m chain brief; then 52h.
3. `cat runs/ref_noise/garden/result.txt` when it exists -> ONE of the two sentences in `docs/REF_NOISE.md`.
4. Standing follow-ups: as item 5 of the 22:30 list below. Then **12**: DEV table, PREREG slots, outside audit, freeze = G1.

## Current state (2026-11-11 22:30 — the owner's first clip is in the pipeline; the first cloned-repository candidate passes its camera check; 52d / 59b / 52g on main; 55b running)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **THE OWNER'S CLIP (first own footage, arrived 22:20):** `data/owner/passA/IMG_1052.MOV` (copied unchanged from `~/Downloads`,
  sha256 `aa7db3da…7942`; 40.07 s, 1080 x 1920 PORTRAIT, 30 fps, SDR). The owner said only "check downloads for .mov": it was
  TREATED AS PASS A and the owner was told so (if it was meant as pass B it is no longer unseen).
  - `tools/afterframe make data/owner/passA/IMG_1052.MOV --out runs/make/owner_passA --steps 30000 --seed 0 --max-frames 150`
    (rerun the SAME line to go on): frames 150 kept, two warnings (sharpness 0.30 of the sharpest tenth, line 0.5; portrait) ·
    cameras **70 of 150 placed** (picked-frame indices 0-28, 107-139, 142-149: the middle 21 s lost; the frames there pass close
    to bare white walls and are motion-blurred) · the baseline's own search 69 of 70 · model job `20261112-032305-be68bc`
    (high priority) RUNNING at 22:28.
  - **Result (22:35, LOOKED at):** model done (30,000 steps, 1,447,606 splats, peak 2.34 GiB, wiring check passed: 34-39 dB on
    trained frames, NOT a quality number), bundle done (`scene.spz` 30 MB); 6.8 min of recorded work for 0.67 min of footage.
    Linked as `viewer/public/owner_passA` (untracked); the owner opens `http://localhost:5391/?bundle=owner_passA` (the vite
    server from 15:09, pid 2326387, answers on `localhost` only, NOT on 127.0.0.1: `tools/shot_viewer.mjs` cannot reach it;
    the one-off script used is in the session scratchpad). Five screenshots in `runs/make/owner_passA/shots/` (raw view):
    at the first filmed camera the filmed portrait strip is recognisable and sharp, with smears and black to both sides of
    it; 10 camera spacings forward (2.7 m, 5.8 spacings from the nearest filmed camera) it is smeared and dark; 10 spacings
    aside (14.6 from any filmed camera) only streaks on black. The viewer says `canWalk: false` ("No floor was filmed here:
    flying"). No number exists for this scene: that needs held-out photos (pass B, after the freeze). The honest view (H) was
    not looked at.
  - **Privacy:** the clip shows the owner's home. No picture or description of it in the wiki, a report, a commit or any outside
    service; executors are told to stay out of `data/owner/` and `runs/make/owner_passA` unless a brief needs it.
  - The owner was advised to re-film: landscape, every light on or daylight, half the walking speed, never a bare wall filling
    the frame. Pass B and the tape sheet still stay on the phone until the freeze hash is reported.
- **On main** (HEAD `01240dd`):
  - 52d (`d339cc7`, merged by fast-forward `c0db452`): `registry.dev_only(name, tool)`; no folder glued from a scene name
    (guard test `tests/test_sealed_place_guard.py`, 8 allow-list groups). Two orchestrator fixes were needed on the combined code:
    the guard lists one line of 59b's table (`<scene>/<method>` is a LABEL in a refusal, not a path; `e06d383`), and
    `dev_table.refuse_non_dev` now refuses a TEST id for every row BEFORE `reg.dev()` reads a DEV scene's state file (`01240dd`;
    two 52d tests failed ONLY on the main checkout, where `runs/sfm_all/Barn/gate.json` exists: the worktree has no `runs/`, so
    a "refuses before any file is opened" test proves less there). Open: `afterframe/ingest/checks.py` (9 lines) and
    `tools/bundle_budget.sh`, `tools/ref_capped_chain.sh` are unguarded (listed in the guard, with the reason).
  - 59b (`b8c4157`): sealed table + converter follow PREREG on seeds (`a1` {0,1,2}; scene value = mean over seeds; failed seed =
    floor; one-seed candidate labelled `one seed: …`) and on a scene with no counting image (absent and listed; a hole still
    refuses). 81 tests pass (rerun by the orchestrator). It changed one assertion in `tests/test_sealed_gates.py` (not on its list).
  - 52g (`9d3fd3d`): `tools/fetch_partial_zip.py` has no command line; layout-blind reader for `mipnerf360_extra` (made-up zips only).
  - 60 (`6543cff`): **MapAnything, Apache checkpoint ("A3m")**, the first candidate built from a cloned repository:
    `third_party/map-anything` (commit in `docs/PINS_MAPANYTHING.md`), env `third_party/envs/mapanything`,
    `afterframe/poses/ff_mapanything.py` writes the same .npz as `ff_da3.py`. Garden, 161 training photos, one pass (19.1 s,
    16.65 GiB): B1 rotation median 1.516 deg, max 3.65 (bar 5, PASS) · B2 6 of 6 (DA3: 4 of 6) · B3 intrinsics ratio 0.9285.
    One scene, camera checks only, no model trained, no verdict. The B2 picture was looked at and agrees.
    **OPEN before any chain:** its package fetched DINOv2 source (branch main, unpinned, 4.6 MB) through `torch.hub` at run time
    into `third_party/cache/torch/hub/` (content hash in `docs/PINS_MAPANYTHING.md`): a chain must check that hash and run
    offline. K8 (the two existing environments untouched) is shown by file times, not by before / after freezes. Its B1
    reference is A1's `sector` folder (161 photos); `docs/A3.md`'s B1 row is 24 photos.
  - PREREG §13 (draft; `dbbdc0f`, `e44a1dc`): A3m named as a candidate of its own, at 22:24, before it trained a model or had a
    score; it enters no table before the hub source is hash-checked and its runs are offline.
- **Running:** **55b** (sonnet, main, started 22:24, cap 23:24; ports 5398 / 5391): the rest of step 55's rehearsal on the
  prepared place aloe (`place aloe: ready` since 22:20): rehearsal manifest, precheck 3 loads per arm, one screenshot per arm,
  cost table, the stop screen on a real place. On its hand-back LOOK at its PNGs under `runs/study/prep/aloe/shots/`; put no
  picture or description of aloe anywhere. art's model job `…f64eb2` is still pending (low priority).
- **Not written (all three executor slots but one are free):**
  - **52f** (now unblocked): `sealed_recipe.json` + the four REAL stage commands. Must include: per-seed failure markers
    `<set/scene>:<method>:<seed>` in the driver's chain stage (today seedless: the table refuses them) · `"seed"` in
    `run_dev.meta_core` (`run_dev.py:215`) · which stage decides a candidate's seeds 1 and 2 · a source rule for set
    `mipnerf360_extra` (`registry.py:225` and `normalise.py:265` raise "layout never read") · a separate
    one-entry-per-failed-camera-run record (NOT step 47's patch) · fix the stale `docs/SEALED_RUN.md:139`.
  - **A3m chain** (a copy of A3's, only the camera model swapped; hash check + offline first) · **61** AnySplat (MIT) in its own
    environment, with the lessons of step 60 (run-time fetches: set `TORCH_HOME` / `HF_HUB_OFFLINE`, list every `torch.hub` /
    `from_pretrained` call BEFORE the first run) · **52h** rehearsal on ONE DEV scene, then ONE opus re-review before the freeze.
- **For the owner to decide (nothing here was decided for them):** every item of the 22:08 and 21:15 blocks, plus: A3m as a
  candidate of its own (one more comparison against A1) · the unrequested DINOv2 fetch (inside the project, hashed) · whether
  the 40 s clip was pass A · `check_report.py` cannot trace a `one seed:` label (printed untagged).
- **Seals at 22:28:** 0 git tags · PREREG "DRAFT — not frozen" · 0 `freeze` / `sealed_*` ledger lines · 0 sealed run folders ·
  23 TEST-pool names, 0 on disk · `360_extra_scenes.zip` absent.
- **Machine at 22:28:** load 11.1 of 32 threads · `afterframe-gpuq` and `kervyxa-verifier-worker` active; production journal 0
  bad lines in 30 min · queue 1 running (`make_owner_passA_model`), 48 pending · the 59b executor was stopped by the
  orchestrator after its hand-back (leftover timers kept re-sending its report).

### Next (in order) — supersedes every list below
1. The owner's clip: finish `make`, open it in the viewer, LOOK, report to the owner (see above).
2. 55b's hand-back: `pq_record.py --check 55b`, look at its PNGs, record.
3. Write and dispatch 52f; then the A3m chain brief and 61 (AnySplat); then 52h.
4. `cat runs/ref_noise/garden/result.txt` when it exists → ONE of the two sentences in `docs/REF_NOISE.md`.
5. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM`) · frame-rate bench · bundle budget →
   slot S9 · uncited numbers (482 / 82) · an own-camera A1 courtyard model · `codex` audit on a scrubbed export · full pytest
   sweep once at queue end (run it on the MAIN checkout: data-dependent tests prove less in the worktree).
6. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.


<!-- archived 2026-11-12 03:29Z by card-trim.py -->

## Earlier state (2026-11-11 22:08 — renders-to-files scoring, the score-file glue and the pre-draw check are on main; three executors running: 59b, 52d, 52g)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **On main** (HEAD `b176b2f`, fast-forward 21:57):
  - 52b (`723bef9`): renders are written as 16-bit PNG files and hashed; scoring reads files only and loads no model
    (`afterframe/eval/render_files.py`; `run_dev --render-only --renders-out DIR` / `--from-renders DIR`). Largest PSNR
    difference against the old in-memory path 0.000212 dB (bar 0.001, not moved).
  - 52c (`d634e97`): `afterframe/sealed/score_file.py` (scorer's `scores.json` → the table's `score.json`) and
    `driver.finish` → table → report → `tools/check_report.py`; a failed finish is exit 32.
  - 52e (`d55c28a`): a preflight before the draw (exit 31, nothing drawn, nothing written); each stage gets an environment
    built from the short list `ENV_KEEP` (names kept / set / dropped in `<run>/env.json`, a dropped value written nowhere);
    gate G3 refuses an untracked `.py` / `.pth` in the launching checkout (exit 13).
  - 55 (`1f686bf`): `afterframe/study/prep.py` (`place`, `manifest`), 14 tests; BLOCKED "job queued" (see below).
- **Running (sonnet; cap 60 min; no hand-back 15 min after the cap = TaskStop + `pq_record.py NN blocked "cap: no verdict"`):**
  - **59b** main, started 21:55: the sealed table and the converter follow PREREG (draft) on seeds (`a1` needs {0,1,2}; a
    scene's value = mean over seeds; a failed seed counts as the floor) and on a scene with no counting image (absent from
    that number and listed; a hole still refuses). Its uncommitted files in main:
    `afterframe/sealed/{driver,report,score_file,table}.py`, `tests/test_sealed_{score_file,table,seeds}.py` — do not touch.
  - **52d** worktree `.pq/wt/pq44` (branch `pq52-sealed-recipe`, `5324a2a` at 22:01, dirty), started 21:57:
    `registry.dev_only(name, tool)` and no folder glued from a scene name. Edit nothing in that worktree while it runs.
  - **60** main, started 22:12 (cap 23:12): the FIRST candidate built from a cloned repository (MapAnything, Apache checkpoint, "A3m"):
    clone `third_party/map-anything`, environment `third_party/envs/mapanything`, `afterframe/poses/ff_mapanything.py` writing
    the same .npz as `ff_da3.py`, then A3's known answer B1 on garden through the GPU queue. Nothing trained, nothing scored.
    Plain downloads only (clone, packages, one checkpoint). It may hand back BLOCKED "job queued".
- **Done since the 22:08 block was written:** 52g (`9d3fd3d`): `tools/fetch_partial_zip.py` has no command line any more (any
  arguments: one REFUSED line, exit 2; checked by hand); `fetch_mipnerf360_extra` finds a scene's folder by exact name at depth
  <= 1 and refuses when it is not unique; the role check comes before any reader is made; 46 tests pass (rerun by the
  orchestrator). Open: `afterframe/ingest/registry.py:225` and `normalise.py:265` still raise "layout never read" for that set
  (a drawn extra scene would be fetched but not scored: a line for 52f); `docs/SEALED_RUN.md:139` is stale (fix after 52d
  merges); `fetch_nerfbusters` leaves `_extract` behind when a scene folder already exists.
- **After 52d hands back:** `git -C .pq/wt/pq44 merge --no-edit main`, touched tests there,
  `python3 ~/.claude/skills/afterframe-merge/premerge.py pq52-sealed-recipe`, fast-forward main, import + refusal smokes,
  status SEALS. The worktree has no `viewer/node_modules` (git-ignored): `tests/test_study_prep.py` fails there with
  FileNotFoundError unless a temporary link to main's `viewer/node_modules` is made, and removed after the run.
- **Step 55 resume:** when gpuq jobs `20261112-023841-04e590` (aloe bundle) and `…f64eb2` (art model) are done, run the
  commands in `steps/55.report.md` (X cut, entry, precheck, 3 screenshots, the 12-place manifest). Look at the pictures;
  put no picture or description of aloe / art into a reply, a report or the wiki.
- **Not written:** 52f (`sealed_recipe.json` + the four REAL stage commands; take 59b's Gaps: per-seed failure markers, the
  seed in `meta`, which stage decides a candidate's seeds 1 and 2; a separate one-entry-per-failed-camera-run record, NOT
  step 47's patch) · 52h (a real-recipe rehearsal on ONE DEV scene, then ONE opus re-review before the freeze).
- **For the owner to decide (nothing here was decided for them):** every item of the 21:15 block, plus: 52b's seal is
  "hash the files, then score the hashed files" (GPU renders are not bit-identical; 16-bit rounding could flip a pixel whose
  alpha is near 0.5) · the finish runs the launching checkout's code · 52e's preflight checks only `{code}/` tokens · an
  untracked `.py` in the checkout stops a real launch (exit 13) · 55: the aloe clip is 26.5 s against the 180 s explore
  clock, and there is no recognition item for aloe / art.
- **Still missing from the owner:** pass A footage of a place per `docs/CAPTURE.md` · optional: `hf auth login`; a Google
  sign-in for the Tanks and Temples laser pack. (The permission rule is no longer missing: see "Gotchas".)
- **Seals at 22:01:** 0 git tags · PREREG "DRAFT — not frozen" · 0 `freeze` / `sealed_*` ledger lines · 0 sealed run folders ·
  23 TEST-pool names, 0 on disk · `360_extra_scenes.zip` absent.
- **Machine at 22:01:** load 11.7 of 32 threads · GPU 6,759 MiB, 95% · `afterframe-gpuq` and `kervyxa-verifier-worker` active,
  `afterframe-sfm-fleet2` inactive; production journal 0 bad lines in 30 min · queue 1 running (`refgeom_bonsai`), 53 pending ·
  garden reference seed-noise result (step 58): no file yet.

### Next (in order) — supersedes every list below
1. Hand-backs of 59b, 52d, 60: `pq_record.py --check NN`, read `steps/NN.report.md`, record. 52d: the merge protocol above.
2. Write 52f (after 59b + 52d are on main) and dispatch it; then 52h.
2b. Candidates from cloned repositories, one own environment each, in this order: 60 MapAnything-Apache (running) → name the
   entrant "A3m" in PREREG §13 (draft) BEFORE it has a score, then its chain (copy of A3's, only the camera model swapped) ·
   61 AnySplat (MIT; not written) · then Shape of Motion (moving lane), an A7 wildcard, Fixer (its README wants docker: not
   installed). The plan gives each candidate 3 hours of integration; past that it is logged "unsupported here" with the error.
3. Step 55 resume · `cat runs/ref_noise/garden/result.txt` when it exists → ONE of the two sentences in `docs/REF_NOISE.md`.
4. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM`) · frame-rate bench when the card is
   idle · bundle budget → slot S9 · uncited numbers (482 / 82) · an own-camera A1 courtyard model for the geometry instrument ·
   `codex` audit on a scrubbed export · full pytest sweep once at queue end.
5. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

## Earlier state (2026-11-11 21:15 — the sealed-scene folder rule and the user-test stop screen are on main; three executors running: 55, 52b, 52c)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **On main since 20:46** (HEAD `b7eafc4`): step 52 ONE folder rule `registry.place(name, kind)` (fast-forward, merge `edfe468`; after it
  `run_dev --name eth3d/kicker` and `--name nosuchscene` print `REFUSED: … is not a registered DEV/VAL scene`, exit 2, nothing written) ·
  step 57 user-test stop screen (`50e6356`; its six pictures were looked at and agree with the report) · `756cc7b` test K8 of the geometry
  instrument no longer reads the live `runs/` folder (it failed in a checkout without `runs/`; both answers are now pinned) ·
  `docs/RUN_DEV.md` identity repeats (`b7eafc4`).
- **Running (sonnet; no hand-back by the stop line = TaskStop + `pq_record.py NN blocked "cap: no verdict"`):**
  - **55** "prepare one place" by one command, main, port 5398, started 21:01, stop line 22:16. Its uncommitted files in main:
    `afterframe/study/prep.py`, `tests/test_study_prep.py`, `docs/STUDY_PREP.md` — do not touch. On its hand-back: look at its pictures,
    and put NO picture or description of aloe / art into a reply, a report or the wiki (the owner is the test's only participant).
  - **52b** renders written to files and hashed before a scoring stage that loads no model; worktree `.pq/wt/pq44`, branch
    `pq52-sealed-recipe` (`ecf27b3` at 21:11, dirty), started 21:01, stop line 22:16. Edit nothing in that worktree while it runs.
  - **52c** the scorer's `scores.json` → the sealed table's `score.json` (`afterframe/sealed/score_file.py`), and `driver.finish` →
    table → report → `tools/check_report.py`; main, made-up scores only, started 21:12, stop line 22:27. New exit code 32 = failed finish.
- **After 52b hands back:** merge main into the branch inside the worktree, touched tests there,
  `python3 ~/.claude/skills/afterframe-merge/premerge.py pq52-sealed-recipe` (smoke line needs `--out <scratch>`), fast-forward main,
  import + refusal smokes, status SEALS. 52b and 52c touch different files (52c: `afterframe/sealed/driver.py`, `score_file.py`, sealed tests).
- **Sealed recipe, what is still not written:** 52d (R3 in the pure path helpers + the name-built folders listed in `steps/52.report.md`) ·
  52e (the four stage commands with the render stage before the manifest, preflight, scrubbed environment) · 52f (fetch loose ends + a
  real-recipe rehearsal on one DEV scene) · then ONE opus re-review of the 44b door fixes before the freeze.
- **For the owner to decide (nothing here was decided for them):** PREREG §4 (draft) says a scene with no counting image is "absent from
  that number and listed", while the sealed table refuses such a scene's score file ("no number is computed around a hole") — 52c pins the
  converter and reports the mismatch · step 59's report drops the freeze sha / rerun / drawn-list lines the old skeleton had (52c moves
  them to `RUN_RECORD.md`) · step 57: Ctrl+Shift+P is Firefox's private-window key; no stop path from `x.html` / the A viewer; no
  "try again" button; it edited `log.py` and `players/common.js` outside its list · everything listed for the owner in the 20:46 block.
- **Seals at 21:11:** 0 git tags · PREREG "DRAFT — not frozen" · 0 `freeze` / `sealed_*` ledger lines · 0 sealed run folders · 23 TEST-pool
  names, 0 on disk · `360_extra_scenes.zip` absent.
- **Machine at 21:11:** load 28.6 of 32 threads · GPU 8,668 MiB, 98% · `afterframe-sfm-fleet2` finished at 21:00 (Result=success, now
  inactive) · `afterframe-gpuq` and `kervyxa-verifier-worker` active; production journal 0 bad lines in 30 min · queue 1 running
  (`dev_kitchen_oracle`), 56 pending · garden reference seed-noise result (step 58): no file yet.

### Next (in order) — supersedes every list below
1. Hand-backs of 55, 52b, 52c: `pq_record.py --check NN`, read `steps/NN.report.md`, look at every named picture, record. 52b: the merge
   protocol above. Then write 52d (worktree) and 52e; one slot may take the camera-record patch below.
2. **Do NOT apply step 47's proposed `afterframe/poses/sfm.py:97` patch as written** (checked 21:14). It would write an `sfm.json` with 0
   registered images after ONE run that found no reconstruction, and the floor rule's E1 (`afterframe/eval/floor_dev.py`; PREREG §4 draft,
   case (a): fewer than 3 photos placed) would then accept that single run, where case (b) demands "no reconstruction … in two separate
   runs". If a permanent record is wanted it is a SEPARATE file (one entry per failed run) that only E3 reads; design it inside 52e, where
   the sealed run's camera stage and its retry are written. Fleet2 is idle, so nothing else blocks it.
3. `cat runs/ref_noise/garden/result.txt` when it exists → ONE of the two sentences in `docs/REF_NOISE.md`.
4. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM`) · frame-rate bench when the card is idle ·
   bundle budget → slot S9 · uncited numbers (482 / 82) · an own-camera A1 courtyard model for the geometry instrument · `codex` audit on a
   scrubbed export · full pytest sweep once at queue end (the slow batch-B files were not rerun after the step 57 re-merge).
5. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

## Earlier state (2026-11-11 20:46 — four run-helper skills exist; steps 52 / 53 / 54 / 56 / 59 done, 58 waits on a queued job, 57 running; the step 52 branch is tested but NOT yet on main)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **Skills written this session** (`~/.claude/skills/afterframe-{status,record,brief,merge}/`, see "Resume protocol"): use them instead of
  hand-typed checks. `<run>/WATCH.txt` lists queued result files; the status prints their last lines.
- **Step 52 (ONE folder rule, `registry.place(name, kind)`) is on branch `pq52-sealed-recipe`** (worktree `.pq/wt/pq44`, `d6dc05c` = main
  merged in, clean). Merged-tree tests: batch A exit 0; batch B (`test_eval_run_dev`, `test_eval_floor_dev`, `test_geometry`,
  `test_moving_methods`, `test_ref_state`, `test_eval_dev_table`) still running at 20:45. **Not fast-forwarded.** If this session ended first:
  `python3 ~/.claude/skills/afterframe-merge/premerge.py pq52-sealed-recipe` and follow its protocol from step 2.
- **New numbers since 20:15** (all DEV, descriptive, one scene each, no verdict):
  - 54 geometry instrument, courtyard: the laser scored as its own method F 0.9724 / 0.9997 / 1.0000 at 1 / 2 / 5 cm (bar 0.99 at 5 cm);
    the all-images model F 0.0226 / 0.0508 / 0.1328: a finding, nothing tuned; no second check yet separates model from instrument.
  - 56 "not filmed" signal v2, garden half B: V3+V4 Spearman -0.725 (texture-free -0.645) against the fixed -0.5 line; it tracks
    "how wrong", not "never filmed"; S5 is decorative on garden (`docs/HONESTY_V2_DEV.md`).
  - 53 viewer: "up" and ground from evidence; aloe `walk: false` → fly mode with a notice; the snap check still FAILS (0.35 dB).
  - Identity repeats (same program, on-path): 0.00399 / 0.004167 / 0.014005 / 0.011918 dB — the on-path identity FAIL (0.01179, bar 0.01)
    is no larger than what one program shows against itself. Verdict not rewritten, bar not moved (`docs/RUN_DEV.md`, edit uncommitted).
  - 58: aloe prints "not scoreable: no reference geometry"; its chain ended `REFUSED: capped reference not trusted` (queue log `…7f0fc1`);
    garden seed-noise job `20261112-013213-38045e` pending → `cat runs/ref_noise/garden/result.txt`, then ONE of the two sentences in `docs/REF_NOISE.md`.
  - 59 sealed TEST table + report skeleton on main (`72db4c6`), tested on made-up scores only.
- **Running:** 57 user-test stop screen (sonnet, started 20:38, cap 21:38, stop line 21:53, port 5397). Its uncommitted files in main
  (`afterframe/study/`, `study/web/`, `tests/test_study_stop.py`, `tools/shot_stop.mjs`) are its own — do not touch.
- **Briefs waiting:** 55 (main, port 5398, after the 52 merge) · 52b (worktree, after the merge; it LISTS what step 59's `score.json` lacks,
  changes no schema). **Not written:** 52c (stage commands, preflight, scrubbed environment, the `score.json` writer, `driver.finish` →
  `table.main` / `report.main`, R3 in the pure path helpers, the name-built folders listed in `steps/52.report.md`) · 52d.
- **Decided by the orchestrator since 20:15 (the owner may overturn each):** step 44's tests on the pure helpers stay, R3 enforced at
  `registry.place` and the CLI mains · S4 `_open_` in PREREG = no verdict label in the TEST table · the table reads `state.txt`, then `state.json`.
- **Seals at 20:42:** 0 git tags · PREREG "DRAFT — not frozen" · 0 `freeze` / `sealed_*` ledger lines · 0 sealed run folders · 23 TEST-pool
  names, 0 on disk · `360_extra_scenes.zip` absent.
- **Machine at 20:42:** load 115 of 32 threads (the heaviest processes belong to another project's session at nice 0; this project's run
  at nice 10–19) · GPU 15,979 MiB, 96% · three units active · production journal 0 bad lines in 30 min · queue 1 running, 59 pending.

### Next (in order) — supersedes every list below
1. Land 52 (skill `afterframe-merge`), then commit this card and `docs/RUN_DEV.md` by explicit path.
2. Dispatch 55 (main) and 52b (worktree) with `afterframe-brief`; on 57's hand-back `afterframe-record` (look at its pictures first).
3. After 52b: write 52c and 52d. An independent re-review of the 44b door fixes is still owed before the freeze.
4. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM`) · `afterframe/poses/sfm.py:97` when fleet2 is
   idle · frame-rate bench when the card is idle · bundle budget → slot S9 · uncited numbers (482 / 82) · an own-camera A1 courtyard model for
   the geometry instrument · `codex` audit on a scrubbed export · full pytest sweep once at queue end.
5. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

## Earlier state (2026-11-11 20:15 — sealed-TEST door is on main; first OFF-path baseline number exists (one scene); three executors running; sealed recipe being wired on a branch)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps, `STATE.json`, `QUEUE.md` (steps 01–59), `prompts/NN.txt` = briefs.
- **What exists as a number:** baseline A1 on its own cameras, garden (DEV), one seed: OFF-path 21.92 dB against 15.75 for the
  best do-nothing baseline; ON-path 28.27 (n=24) (`a458e71`, `docs/RESULTS_DEV.md`, `docs/DEV_TABLE.md`: 2 of 22 arms scored).
  Descriptive only: one scene, one seed, no verdict. **What does not exist:** a second scene, any candidate compared, any
  VAL / TEST number. PREREG is still a DRAFT (0 git tags).
- **The TEST door is on `main`** (`7dac254`, fast-forward at 20:01, after an opus review said FIX FIRST with 6 findings and
  step 44b fixed them: 32 tests, 14 of 14 mutations killed). It opens only for code running from the run folder's clean clone
  of THIS repository at the freeze commit, for a scene this run's seed drew (recomputed from the ledger). Rule b4 decided
  STRICT (after a `sealed_refused` line the run is shut; a rerun is a new logged folder) — the owner may overturn.
  Its stated limit: a process with the owner's file permissions can forge a whole frozen repository, and the door does not
  stop a download tool that is not `tools/fetch_data.py`. An independent re-review of the 44b fixes is still owed before the freeze.
- **Capped reference check on garden: FAIL** (0.2317 dB against the 0.10 line fixed before the run; `0dab55c`,
  `docs/REF_CAPPED.md`). By PREREG §3 (draft) aloe is "not scoreable: no reference geometry". The line is not moved; only the
  owner may overturn the rule, before the freeze.
- **Running at 20:15** (sonnet; no report by the cap = stop it, record BLOCKED "cap: no verdict"): **53** viewer walk mode
  (cap 20:59, port 5396) · **54** geometry against the courtyard laser (cap 20:59) · **56** "not filmed" signal v2 on garden
  (cap 21:13). Their uncommitted files in the main checkout (`viewer/`, `afterframe/export/`, `afterframe/eval/honesty2.py`,
  `tools/shot_viewer.mjs`, tests) are theirs — do not touch.
- **Briefs written, not dispatched (three executors at most):** **58** reference repeatability on garden · **57** user-test
  stop screen + sitting lock (port 5397) · **55** "prepare one place" by one command (port 5398; only after 53 reports) ·
  **52** sealed recipe part 1, ONE folder rule (worktree, below) · **59** sealed TEST table + report skeleton (main, new
  files only). **Not written:** 52b renders to files + scoring from files · 52c stage commands, preflight, scrubbed
  environment · 52d fetch loose ends + a real-recipe rehearsal on one DEV scene.
- **Worktree `.pq/wt/pq44`** now holds branch `pq52-sealed-recipe` (cut from main `4a14fff`, `.venv` is a symlink to main's).
  One executor at a time there. Merge to main only after its touched tests pass on main's tree and the nine modules import
  (the protocol used for the door). `isolation: worktree` cuts from `~/Projects` here — never use it.
- **PREREG draft additions since 19:00 (the owner may overturn each):** §15 geometry measures and the 5 mm thinning
  (`6edcad4`, `afcc333`) · §16 a stop after exploring has started, and what V / X / A are built from on a two-pass capture
  (`ab6a184`, `763fd12`) · §17 the four camera path ids a report picture may carry (`4a14fff`).
- **Machine at 20:12:** load 60.6 of 32 threads · GPU 12,160 MiB, 91% · `afterframe-gpuq`, `afterframe-sfm-fleet2`,
  `kervyxa-verifier-worker` active; 0 timeout / error / failed / unreachable production-journal lines since 20:00 ·
  queue: 1 running (`rundev_noise_on_path_r2`), 62 pending.
- Everything under "Waiting on the owner" in the 19:00 block still stands (that block is now in `CLAUDE.archive.md`: `grep -n -A14 "Waiting on the owner" CLAUDE.archive.md`). VAL rule unchanged: Church = only
  `cat runs/sfm_all/Church/result.txt`; `runs/study/places/` never opened.

### Next (in order) — supersedes the lists in the blocks below
1. On each report (53, 54, 56): `steps/NN.report.md` has a non-empty "Verification"; LOOK at the pictures it names; record
   in QUEUE / STATE / HANDOFF (at its 120-line cap: replace, do not append) / API. Then dispatch, as slots free: 52 (in the
   worktree), 58, 57, 59, and 55 after 53.
2. After 52: merge main into the branch inside the worktree, touched tests there, fast-forward main, import smoke; then
   write 52b, 52c, 52d from the "Draft plan" in HANDOFF / QUEUE rows.
3. `tail -1 runs/rundev_check/garden_identity_repeat{2,3,4}/on_path/noise.txt` (no file yet at 20:12) → three numbers into
   `docs/RUN_DEV.md`; the identity FAIL line is not rewritten. Confirm the aloe chain ended `REFUSED: capped reference not trusted`.
4. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM` through gpuq; logs end
   `CAND DONE`) · `afterframe/poses/sfm.py:97` only when fleet2 is idle · frame-rate bench when the card is idle · bundle
   budget → slot S9 · uncited numbers (482 / 82) · `codex` audit on a scrubbed export · full pytest sweep once at queue end.
5. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.


<!-- archived 2026-11-12 01:13Z by card-trim.py -->

## Current state (2026-11-11 19:00 — first baseline number exists (on-path only); off-path training re-running; sealed-TEST door built on a branch, under review; one executor running)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps (and "orchestrator notes 18:40"), `STATE.json`, `QUEUE.md` (steps 01–52).
- **What exists as a number:** baseline A1 on its own cameras, garden (DEV), ON-path: 28.27 dB (n=24). `docs/DEV_TABLE.md`:
  1 of 22 arms scored. **What does not exist:** A1 OFF-path on any scene (the number the project is steered by), any
  candidate compared, any VAL / TEST number. PREREG is still a DRAFT (not frozen).
- **Why off-path is late:** garden's first off-path training died out of memory beside 3,694 MiB of other processes (five
  of them this session's executors' test runs). PREREG §4 draft rule (`423bd3e`): above 3,072 MiB of listed company = the
  machine's failure, re-run, not counted. Re-run `a1_garden_sector` (`20261111-223141-063600`) was on the card at 19:00;
  `a1_score_sector` (`…-12d1bc`) follows. §20 (`e198e51`) discloses that the message's list undercounts (about 4,490 and
  5,210 MiB unnamed in the two failures seen); the line is not moved. Its identity check: PASS (0.00026 dB against 0.01).
- **Running at 19:00:** step **50** capped all-images trainer for the evaluator (sonnet, since 18:28, waits on
  `k3_capped_gate` [high]; no verdict by 19:43 = stop it, record BLOCKED "cap: no verdict") · an opus reviewer attacking
  branch `pq44-test-door` (read-only; answers `MERGE AS IS` / `FIX FIRST` / `REDESIGN`).
- **Step 44, the TEST door: built, NOT merged.** Branch `pq44-test-door` `68597f0`, worktree `.pq/wt/pq44` (cut from
  `42706cc`; tests there run with main's `.venv/bin/python`). A sealed scene opens only on evidence: frozen PREREG + tag +
  clean tree, this run's draw record in the ledger, a real pool name. No flag. **Do not merge until the review is answered
  AND the touched tests pass on main's tree** — the branch edits `registry.py`, `sfm_dev.py`, `refgeom_scene.py`,
  `run_dev.py`, which ~66 queued jobs and `afterframe-sfm-fleet2` import. Sealed part 2b (step 52: recipe commands,
  `sealed_table`, `Camera path ids:` line, report skeleton) is not written and goes on that branch. A first attempt landed
  in a worktree of `~/Projects` (wrong repo, nothing written); `isolation: worktree` cuts from the parent repo here —
  make the worktree by hand with `git worktree add`.
- **Done since 16:40:** 29 sealed driver, gates G1–G6, rehearsal (`a1b691d`; real tree: `REFUSED G1`) · 35 `afterframe make`
  (`56c7117`; walk mode goes black on a downward-looking clip) · 37 A5, 41 A3, 39 moving lane: built, jobs queued · 38 bundle
  budget (`dcb33a4`: the shipped 1.5M rule loses 6.05 dB on garden; frame rate VOID, card shared) · 40 floor tool (`6b2b15f`) ·
  42 360 places, second pass (`70bc34a`: **0 usable of 36** → section 16: "P: not testable", V / X / A on the 12 two-pass
  captures after the sealed run) · 43 + 51 candidate table (`087b8b3`, `490d8b4`; every arm pending) · 45 report checker +
  `docs/REPORT_FORMAT.md` (`6ac0f0d`, `0a1ff96`; refuses RESULTS_DEV with 482 uncited numbers, HONESTY_DEV with 82) ·
  46 user-test items, sitting lock, scripted pre-check (`82d929d`) · 47 failures recorded as failures (`350c6ad`) ·
  48 candidates on a second DEV scene, courtyard, by one command (`713fd0a`; 6 jobs queued, scoring goes through an
  untested shim) · 50 capped trainer built, jobs queued (`f73b360`).
- **Findings that are not verdicts:** `run_dev` identity on garden ON-path FAILS by 0.0018 dB over a 0.01 bar fixed
  before the run (`5ca6315`; one same-path repeat differed by 0.0040; three repeats queued; the FAIL line is not
  rewritten) · moving lane, two third-party-copy DyCheck scenes: showing the nearest moment's frame scores BELOW the
  mean-colour floor on both, per-frame depth re-projection above it; "ignore motion" baseline still queued (`fef741b`).
- **PREREG draft additions the owner may overturn** (each dated before the number it governs): §1 / §4 / §13 sealed-walk
  details, "produces no model", commercial-use reading (`2d44a02`) · §13 one entrant per candidate (`a708d4c`) · §4
  out-of-memory rule (`423bd3e`) · §3 capped all-images model, 6,000,000 ceiling chosen knowing both counts (`ad5982d`) ·
  §16 user-test branches (`21f520a`) · API.md "orchestrator notes 18:40": A3's one-time gate job does not count toward a
  scene's 60 GPU minutes; minutes compared to 2 decimals.
- **Executor contract additions:** a step runs only its own test files (full sweep once, at queue end) · never signal a
  test run, not even your own (the permission system refused such kills in this session and in three executors) · a run
  that does not need the card starts with `CUDA_VISIBLE_DEVICES=` · hand-off block → `API.md`, one entry in `HANDOFF.md`.
- **Machine at 19:00:** load 31.5 of 32 threads · GPU 19,912 MiB, 100% · `afterframe-gpuq` (CPUQuota 800%, CPUWeight 20),
  `afterframe-sfm-fleet2`, `kervyxa-verifier-worker` active; 0 timeout / error / failed production-journal lines since
  18:47 (one database-unreachable line at 17:18, the same message as 18 lines in the 09:00 hour) · ~66 jobs pending.
- **Church (VAL): `result.txt` says "USABLE yes". Read only `cat runs/sfm_all/Church/result.txt`.** Same for every VAL scene.
  `runs/study/places/`: never open (owner and this session stay blind).
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around; `docs/CANDIDATES.md` section 4) · the authors' DyCheck
  release (owner's Google Drive) · Tanks and Temples laser ground truth (sign-in; Caterpillar 403) · leftover full-suite
  pytest runs the permission system would not let anyone here stop (check `pgrep -af "pytest tests"`) · `study/web/explore.html`
  needs a "stop after ready" report (outside step 46's edit list) · the outside `codex` audit sends the evaluator code
  to another vendor (approved in the plan; to be run on a scrubbed export without the card, `.pq/` or `runs/`) ·
  one `reg afterframe … 5391` line in `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no Chrome.

### Next (in order) — supersedes the lists in the blocks below
1. Reviewer's answer on `pq44-test-door` → fixes by a new executor IN `.pq/wt/pq44`, re-test, import smoke on main's tree;
   merge only then; then write and dispatch step 52 on that branch.
2. When `a1_garden_sector` + `a1_score_sector` finish: read `runs/a1/garden/sector/seed0/scores.json`, LOOK at a strip,
   rebuild the table (`CUDA_VISIBLE_DEVICES= taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.dev_table
   --manifest runs/a1/manifest.tsv --out runs/dev_table`), commit `docs/RESULTS_DEV.md` + `docs/DEV_TABLE.md`. Then
   `tail -1 runs/rundev_check/garden_identity_repeat{2,3,4}/on_path/noise.txt` → three numbers into `docs/RUN_DEV.md`.
3. Step 50's report → the garden known-answer check decides whether aloe may use the capped model (PREREG §3).
4. Step 47 / 48 follow-ups: `afterframe/poses/sfm.py:97` patch only when fleet2 is idle · a first training failure stays
   "pending" → re-submit once · courtyard candidate logs must end `CAND DONE`; a job that exits 3 "waiting for A1" is
   resubmitted (`bash tools/cand_scene.sh CAND courtyard ARM` through gpuq) · `failure_cause` must print the unnamed
   memory share (PREREG §20).
5. Later: viewer round 3 (walk mode, `explore.html` stop-after-ready) · frame-rate bench when the card is idle · bundle
   budget on other DEV scenes → slot S9 · step 49 early `codex` audit on a scrubbed export · remaining submit lines in
   `docs/A1_DEV.md` when fleet2 ends · full pytest sweep once at queue end · **12**: DEV table over every usable DEV
   scene, fill S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

## Current state (2026-11-11 16:40 — six executors running; A5 built, user-test players built, 0 usable 360 places so far; no baseline number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps, `STATE.json` = step status, `QUEUE.md` = the step table (01–42).
- **Still true: no number for the baseline A1 on its OWN cameras, no candidate compared, PREREG is a DRAFT (not frozen),
  no VAL/TEST number, no moving-scene number.**
- **Running at 16:40** (sonnet executors; their uncommitted files are theirs — do not touch; no verdict 75 minutes after
  dispatch = stop it and record BLOCKED "cap: no verdict"): **35** `afterframe make CLIP --out DIR` (16:08) · **39** moving
  lane (15:59) · **41** candidate A3 via Depth Anything 3 in `.venv-da3` (15:59) · **40** a failed A1 scored as the floor
  (16:20) · **42** 360 places, second pass (16:27; `runs/study/places/` = the real test places: **never open — the owner must
  stay blind, and so does the session that talks to the owner**) · **29** sealed run part 1: draw, gates G1–G6, hashes,
  rehearsal on DEV names only (16:34; `afterframe/sealed/`, `tools/sealed_run.sh`).
- **Brief written, not dispatched:** **38** bundle fidelity (`prompts/38.txt`; dispatch when 35 reports; it applies PREREG
  slot S9, it does not shape it). **Not written:** sealed run part 2 + `tools/check_report.py` (after 29) · a candidate table
  (A2 / A3 / A5 against A1 with the section 10 verdict; must implement slot S2: colour against colour for A5) · the study
  app's "had you seen this place before?" item and scripted pre-check · 12 outside audit + freeze (gate G1).
- **Done since the 16:00 block** — 25 viewer round 2, BLOCKED at the cap (`920dcf8`: snap bar FAIL at 0.35 dB against 2;
  grey treatment passes 1 of 3 poses; frame rate not decidable, the card was shared) · 31 DEV table builder (`017b9fc`;
  0 of 22 arms scored) · 32 360 places (`bb5c3f7`: 25 probed, 0 usable — a search cut short) · 34 study players (`41e9b34`;
  0 outside requests of 129; dropped frames 1.3–10.4% under load; arm A unchecked in the explore screen, port 5391 down) ·
  37 candidate A5 flat-disc splats (`e8f3deb`; wiring check B4 MISSED 2.48 against 3, bar not moved; no camera gradient).
- **PREREG draft additions the owner may overturn** (each written before the number it governs): section 12 a band behind
  fewer than 3 scenes ends the walk (`9dd60dd`) · section 16 the user-test branches by count of usable 360 places, and the
  fallback on the 12 two-pass captures after the sealed run (`21f520a`) · section 19 S2: a method without a camera gradient
  is headlined on "colour" and compared with A1's colour score; S9: the rule that picks the bundle's splat budget
  (0.5 dB / 60 fps) (`8f39f99`). Earlier: sections 11, 14, 21, 22.
- **CPU caps on this project's units** (set after load spikes at 15:30, 16:20, 16:37 — peak load 88 of 32 threads with 29%
  idle): `afterframe-gpuq` CPUQuota 800% + CPUWeight 20 (persistent drop-in under `~/.config/systemd/user.control/`),
  `afterframe-sfm-fleet` 400%, `afterframe-sfm-fleet2` 800%, both CPUWeight 20 (runtime). `kervyxa-verifier-worker` active,
  0 timeout / error journal lines in every check (last 16:37). Camera estimation always `taskset -c 0-7 nice -n 10`.
- **GPU queue:** ~60 jobs, 15–20 hours; high lane (≤ 900 s) exists for instruments. Never pause it to make room.
- **Church is VAL: read only `cat runs/sfm_all/Church/result.txt`.** Same rule for every VAL scene.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around; `docs/CANDIDATES.md` section 4 says what it unlocks) ·
  the authors' DyCheck release (owner's Google Drive) · Tanks and Temples laser ground truth (sign-in; Caterpillar 403) ·
  one `reg afterframe … 5391` line was added to `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no Chrome.

### Next (in order) — supersedes the lists in the blocks below
1. For each report (29, 35, 39, 40, 41, 42): `steps/NN.report.md` has a non-empty "Verification"; LOOK at the pictures it
   names (never anything under `runs/study/places/`); record it in QUEUE / STATE / HANDOFF / API. 35 → dispatch 38.
   42 → the count and the PREREG section 16 branch. 29 → write part 2. 40 → its section 4 wording proposal.
2. When the A1 garden jobs finish: `tail -1 runs/a1/garden/null_identity/{every8,sector}/result.txt` (must say PASS), then
   `.venv/bin/python -m afterframe.eval.run_scene --cameras own --score-only --split sector --seed 0 --out
   runs/a1/garden/sector/seed0`, look at a strip, commit `docs/RESULTS_DEV.md`, refresh the DEV table
   (`taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.dev_table --manifest runs/a1/manifest.tsv --out runs/dev_table`).
3. When `afterframe-sfm-fleet2` ends: the remaining submit lines in `docs/A1_DEV.md`; masks for aloe / art / courtyard-alt.
4. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit with `codex`, freeze = gate G1.
   Only then VAL (4 scenes: the only possible label is "underpowered").

## Current state (2026-11-11 16:00 — seven executors running; candidates A2 built, A3 / A5 building; moving lane started; no baseline number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps, `STATE.json` = step status, `QUEUE.md` = the step table (01–41).
- **Still true: no number for the baseline A1 on its OWN cameras (its first garden training was on the GPU at 15:59), no
  candidate compared, PREREG is a DRAFT (not frozen), no VAL/TEST number, no moving-scene number.**
- **Running at 16:00** (sonnet executors; their files are uncommitted until each reports — do not touch them; no verdict
  75 minutes after dispatch = stop it and record BLOCKED "cap: no verdict"):
  **25** viewer round 2 (15:07; `viewer/`, `afterframe/export/`, `tools/shot_viewer.mjs`, `tools/viewer_check.py`) ·
  **31** DEV table builder (15:53; `afterframe/eval/dev_table.py`, `docs/DEV_TABLE.md`) ·
  **32** study places (15:28; `afterframe/study/places.py`; `runs/study/places/` = the real test places: **never open — the
  owner must stay blind, and so does the session that talks to the owner**) ·
  **34** user-test players (15:45; `afterframe/study/players/`, `study/web/`, `afterframe/study/server.py`) ·
  **37** candidate A5, flat-disc splats with the installed `rasterization_2dgs` (15:59; `afterframe/recon/train_a5.py`,
  `afterframe/methods/a5.py`) · **39** moving-scene lane on paper-windmill + block (15:59; `afterframe/moving/`; those two
  scenes get NO registry row) · **41** candidate A3, cameras from Depth Anything 3 in its own environment `.venv-da3`
  (15:59; `afterframe/poses/ff_da3.py`, `ff_to_sfm.py`, `afterframe/methods/a3.py`).
  A reply of BLOCKED ("jobs queued") is the expected result for 37 / 39 / 41: their trainings sit behind ~60 queued jobs.
- **Briefs written, not dispatched:** **35** `afterframe make CLIP --out DIR` (dispatch when 25 reports).
  **Not written:** 38 bundle fidelity against the export budget (after 25) · 40 a failed A1 scored as the floor (after 31) ·
  29 `tools/sealed_run.sh` + `tools/check_report.py` (after 31) · 12 outside audit + freeze (gate G1).
- **Done since the last block** — 26 honesty instrument (`17ce08a`, `docs/HONESTY_DEV.md`) · 27 candidate A2 = stock +
  switches, built, 9 ablation jobs queued (`d8e2249`, `docs/A2.md`; only a 2,000-step wiring check exists) · 28 `run_dev`,
  one scoring path for every DEV scene, refuses a non-DEV name with exit 2 (`bc13c6a`) · 30 A1 on every DEV scene: own
  cameras by registry name, chains queued (`390b75c`, `docs/A1_DEV.md`) · 33 moving-scene data: two scenes of a THIRD-PARTY
  copy of DyCheck fetched by byte range, reader + camera check (`b1a67a2`, `docs/MOVING_DATA.md`) · 36 which candidates
  exist as packages (`c770cf0`, `docs/CANDIDATES.md`: 13 of 22 rows exist only as source repositories) · PREREG draft
  edits `ea43c74`, `ee3e65e`, `68a746d`.
- **Two findings on garden (one DEV scene, not verdicts):** the viewer's "not filmed" layer is **decorative** — it does
  not track real error (Spearman −0.019 against a 0.5 line; it greys out the sky strip, not the unseen fence and ground),
  though it lowers the false-claim rate from 0.976 to 0.779. And **the bundle the viewer ships (1.5M of 8.04M splats)
  scores 15.69 dB on the primary mask against 21.77 for the model that was scored** — what a person sees is about 6 dB
  worse than the table says. PREREG draft section 22 ("what ships is what is scored") and open slot S9 answer this.
- **PREREG draft decisions the owner may overturn:** section 14 wording (the 0.5 line is not moved) · section 21 the
  moving-scene protocol, written before any moving number · section 22 + slot S9 · section 11 seed-scene order wording.
- **Stage 2 entrants that can exist here without a cloned-repo build:** A1, A2, A3 (Depth Anything 3 from PyPI, Apache
  checkpoints only), A5 (2D splats inside the installed gsplat). A4, A6, A7 and the learned moving-scene methods are
  "unsupported here — owner permission pending" (`docs/CANDIDATES.md` section 4 says what each would unlock).
- **GPU queue at 15:59:** running `a1_garden_every8`; pending normal: `a1_garden_sector`, the A1 identity / score / report
  jobs, aloe, `reg_Church`, art and courtyard masks, two `rundev_identity_*`; pending low: ~45 (six all-image trainings →
  six mask jobs → Barn → ten `a1dev_*` → nine `a2_*` → `mvs_garden` → eleven diagnostics). 15–20 hours of work.
- **Units (all user-level):** `afterframe-gpuq` · `afterframe-sfm-fleet` (capped at 4 cores; on bonsai sector since 15:54) ·
  `afterframe-sfm-fleet2` (waits for fleet 1, then own cameras for the remaining DEV scenes at 8 cores).
  Load average 25 of 32 threads at 15:58; the production service's journal had 0 timeout / error lines since 15:30.
  At 15:30 one executor's camera run used 14 cores (load 53) — camera estimation now always runs `taskset -c 0-7 nice -n 10`.
- **Church is VAL: read only `cat runs/sfm_all/Church/result.txt`.** Same rule for every VAL scene.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around) · the authors' DyCheck release needs the owner's
  Google Drive via rclone (a third-party copy is in use, labelled so) · Tanks and Temples laser ground truth is behind a
  sign-in; Caterpillar returned 403 · the 16 user-test places (step 32 is vetting clips so the owner never sees them) ·
  one `reg afterframe … 5391` line was added to `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no Chrome.

### Next (in order) — supersedes the lists in the blocks below
1. For each report: `steps/NN.report.md` has a non-empty "Verification"; LOOK at the pictures it names; record it in
   QUEUE / STATE / HANDOFF / API. 25 → dispatch 35, write 38. 31 → write 40 and 29. 32 → PREREG section 16 branch by the
   count of usable places. 34 → section 16 wording for a player that fails to load.
2. When the A1 garden jobs finish: `tail -1 runs/a1/garden/null_identity/{every8,sector}/result.txt` (must say PASS), then
   `.venv/bin/python -m afterframe.eval.run_scene --cameras own --score-only --split sector --seed 0 --out
   runs/a1/garden/sector/seed0`, look at a strip, commit `docs/RESULTS_DEV.md`. Then
   `tail -1 runs/rundev_check/garden_identity/{on_path,off_path}/result.txt`.
3. When `afterframe-sfm-fleet2` ends: the remaining submit lines in `docs/A1_DEV.md`. Masks for aloe / art / courtyard-alt →
   tables + pictures. `mvs_garden` → the two untested `depth_mvs compare` jobs.
4. **12**: DEV table over every usable DEV scene (builder from 31), fill PREREG S1–S5, S7, S9, outside audit with `codex`,
   freeze = gate G1. Only then VAL (4 scenes: the only possible label is "underpowered").


<!-- archived 2026-11-11 21:01Z by card-trim.py -->

## Earlier state (2026-11-11 15:10 — first off-path table on garden; baseline A1 queued; three executors running; no baseline number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps, `STATE.json` = step status, `QUEUE.md` = the step table (01–30).
- **The first off-path table exists (step 09, `docs/RESULTS_DEV.md`) — ONE scene, ONE seed, the weakest masks (oracle depth),
  reference cameras (a diagnostic, not the baseline).** Garden, primary mask (sector arm, observed, novelty ≥ 15°, 23 photos):
  stock 21.77 dB (22.20 with the camera nudge) · best do-nothing baseline (nearest frame through depth, ×4) 16.13 · oracle
  ceiling 28.54 · on-path guard 28.27. The stock pipeline presents 97.6% of never-filmed pixels as if filmed.
- **Still true: no number for the baseline A1 (stock on its OWN cameras), no candidate compared, PREREG is a DRAFT (not
  frozen), no VAL/TEST number.**
- **Running, dispatched 15:08** (sonnet executors; their files are uncommitted until each reports — do not touch them):
  **25** viewer round 2 (`viewer/`, `afterframe/export/`) · **26** does the "not filmed" signal track real error
  (`afterframe/eval/honesty.py`) · **27** Stage 2 candidate A2 = stock + switches (`afterframe/recon/train_a2.py`,
  `afterframe/methods/a2.py`, `tools/a2_chain.sh`). Each waits on one short high-priority GPU job; a reply of BLOCKED
  ("job queued") means: send it the job's outcome so it can finish.
- **Also running, dispatched 15:19:** **28** one scoring path for every usable DEV scene (`afterframe/eval/run_dev.py`,
  registry-driven; today's scorer only reads Mip-NeRF 360 folders). **Brief written, not dispatched (cap of 4 executors):**
  **30** the baseline A1 on every DEV scene (`prompts/30.txt`: own cameras by registry name, one chain per scene and arm).
- **Blocked on queued jobs, code committed:** 14 A1 on garden (7 jobs, list `runs/a1/garden/jobs.tsv`) · 23 masks for aloe
  and courtyard's second depth source (art's training finished 15:07, its mask job is pending) · 20 Church (VAL).
- **Church is VAL: read only `cat runs/sfm_all/Church/result.txt` (PASS/FAIL lines). Never open its logs, json or images
  before the freeze.** Same rule for every VAL scene.
- **Done since the last block** — 09 nulls + first table (`f2159d7`) · 21 video clip → chosen frames + lens estimate
  (`a40093c`; its one check missed: rotation 1.36° against a 1° line, cause open; no real phone clip tested) · 22 user-test
  design + analysis (`55a4a29`) · 24 user-test app (`3de596e`; the four arm players and the 16 places are NOT built) ·
  20 Barn (DEV) cameras: 410 of 410 photos placed, usable (`8da5d7b`) · 23 courtyard laser masks (`d3c3376`) · PREREG draft
  edits (`82d7cc5`, `929f646`, `e2ea265`).
- **Usable scenes (registry):** DEV = 7 Mip-NeRF 360 + courtyard, aloe, art, Barn · VAL = delivery_area, car, century,
  flowers (4 scenes: the only possible VAL label is "underpowered"). electro is out. Church pending.
- **Rules written after seeing data, both disclosed in PREREG section 20:** the laser see-through rule was fixed after
  courtyard's (DEV) unfiltered masks had been looked at (`e2ea265`; laser scenes lose about a third of pixels as unknown);
  step 16's report once printed three VAL check statistics.
- **GPU queue changes (this project's own queue, `tools/gpuq.py`):** a job declared "small" held 7.13 GiB and the aloe
  training beside it died out of memory → the queue now stops a small job above 3072 MiB (`727dc7d`); a third priority
  `high` for jobs under 15 minutes (`93dcc86`). The worker was restarted onto this code at 15:07 between two jobs (nothing
  was interrupted). aloe was re-queued.
- **GPU queue at 15:08:** running `dev_courtyard_oracle`; 37 pending = 1 high, 12 normal (art / courtyard masks, the seven
  A1 jobs, aloe, Church), 24 low (six all-image trainings → six mask jobs → `mvs_garden` → eleven diagnostics). Roughly
  15 hours of work.
- **Own cameras fleet** (`afterframe-sfm-fleet`): 10 of 16 done; capped at 4 cores at runtime because another project's
  tests timed out under load earlier (load 17 of 32 threads at 15:08 — raise the cap only while no executor is running).
- **Viewer, seen by eye (step 17, 7,000-step model):** layout matches the photo; the "not filmed" fade is nearly invisible;
  the snap-alignment shift control FAILS (worst 1.31 dB against a 2 dB bar — the bar stands); frame rate unknown. Step 25
  re-measures all three on the 30,000-step model.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around) · DyCheck needs the owner's Google Drive via rclone ·
  Tanks and Temples laser ground truth is behind a sign-in; Caterpillar returned 403 · ~20 candidate 360° clips need
  watching · one `reg afterframe … 5391` line was added to `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no
  Chrome (executors use playwright in the agent screen).

### Next (in order) — supersedes the lists in the blocks below
1. When 25 / 26 / 27 report: check each `steps/NN.report.md` has a non-empty "Verification" and LOOK at the pictures it
   names. 26 → move its proposed wording into PREREG section 14. 27 → its garden ablation only means anything after A1's
   numbers exist.
2. When the A1 jobs finish: `tail -1 runs/a1/garden/null_identity/{every8,sector}/result.txt` (must say PASS), then
   `.venv/bin/python -m afterframe.eval.run_scene --cameras own --score-only --split sector --seed 0 --out
   runs/a1/garden/sector/seed0`, look at a strip, commit `docs/RESULTS_DEV.md`.
3. When `refgeom_art` / `refgeom_aloe` / `refgeom_courtyard_alt` end `REFGEOM DONE <name>`: tables + pictures for aloe and
   art, courtyard laser-against-oracle agreement. When `mvs_garden` finishes: the two untested `depth_mvs compare` jobs.
4. Write and dispatch **12** (masks + A1 on every usable DEV scene, DEV table, fill PREREG S1–S5 and S7, outside audit
   with `codex`, freeze = gate G1). Then **29** `tools/sealed_run.sh` + `tools/check_report.py` (rehearsed on DEV names
   only), `afterframe make`, the user-test arm players and place-prep tool.

## Earlier state (2026-11-11 14:20 — Stage 1: four executors running; masks, ingest and viewer done on garden; no off-path number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures of finished steps, `STATE.json` = step status, `QUEUE.md` = the step table (01–22).
- **Still true: no off-path number exists, no null baseline scored, PREREG is a DRAFT (not frozen), no VAL/TEST number.**
- **Running at 14:20** (sonnet executors; their files are uncommitted until each reports — do not touch them):
  **09** nulls + first off-path table on garden (`afterframe/eval/{curves,nulls,run_scene}.py`; 13:47) ·
  **20** reference cameras for Tanks and Temples Barn (DEV) and Church (VAL) (`afterframe/poses/register_all.py`,
  `afterframe/ingest/tnt_scene.py`, two rows of `registry.py`; 14:17) · **21** video clip → chosen frames + lens estimate
  (`afterframe/ingest/video.py`; 14:07) · **22** user-test design, question generator, analysis (`afterframe/study/`; 14:17).
- **Church is VAL: read its result only with `cat runs/sfm_all/Church/result.txt` (PASS/FAIL lines). Never open its logs
  or images before the freeze.** Same rule for every VAL scene: mechanical ingest + PASS/FAIL, nothing else.
- **Done since the last block** — 07 observed/novelty masks on garden (`2e02e1e`; depth = the oracle model, the weakest
  rung) · 16 + 19 scene registry, ingest, acceptance checks (`2772a1c`, `8f2552b`) · 17 viewer: walk + collision, snap to
  a real photo, bundle command (`1cca8ef`; screenshots looked at) · 18 queue lanes (`bd9369a`) · PREREG draft edits
  (`bdade73`, `d87bccb`, `567120a`, `0e74de3`): one depth source per scene, the scene-acceptance rule, the rule for a
  scene that ships no cameras, and three disclosures in section 20.
- **Usable scenes (registry):** DEV = 7 Mip-NeRF 360 + courtyard, aloe, art · VAL = delivery_area, car, century, flowers.
  **electro (VAL) failed the fixed acceptance rule and is out** — with 4 VAL scenes the only possible VAL label is
  "underpowered: candidate ahead". Barn / Church have no cameras until step 20 reports.
- **A rule was broken once** (disclosed in PREREG section 20): step 16's report printed three VAL check statistics
  where only PASS/FAIL was allowed. No VAL image was viewed; nothing was trained or scored.
- **Viewer, seen by eye:** layout matches the photo; the "not filmed" fade is nearly invisible (still unconfirmed);
  the snap-alignment shift control FAILS (worst 1.31 dB against a 2 dB bar — the bar stands; re-check on a 30k bundle);
  frame-rate readings are not credible while the card is shared (unknown).
- **GPU queue at 14:18:** running `offpath_garden_every8` (step 09); pending normal `offpath_garden_sector`, `reg_Barn`;
  pending low, in this order: six all-image trainings → six mask jobs (`runs/dev/refgeom_jobs.tsv`) → `mvs_garden` →
  eleven diagnostics. `runs/dev/manifest.tsv` lists them.
- **Own cameras fleet** (`afterframe-sfm-fleet`, transient user unit): 9 of 16 done at 14:18. It is CPU-capped at
  runtime (8 cores since 14:19, after another project's tests timed out at load 60–100 earlier).
- **Orchestrator actions on this machine to know about:** stopped one of this project's own stereo jobs (13:37, re-queued
  low) · stopped this project's leftover viewer dev server pid 427169 (port 5391 is free) · cancelled and re-queued its
  own pending low jobs to change their order.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around) · DyCheck needs the owner's Google Drive via
  rclone · Tanks and Temples laser ground truth is behind a sign-in; Caterpillar returned 403 · ~20 candidate 360°
  clips need watching · one `reg afterframe … 5391` line was added to `~/.local/bin/dev-server.sh` · chrome-devtools MCP
  finds no Chrome (executors use playwright in the agent screen).

### Next (in order) — supersedes the lists in the blocks below
1. When 09 reports: check `steps/09.report.md` has a non-empty "Verification", read the table, look at a strip picture,
   then dispatch **14** (A1 on its own cameras; `prompts/14.txt` ready).
2. When 21 reports: fill PREREG slot S8 (lens wording). When 20 reports: record Barn; Church = PASS/FAIL only.
   When 22 reports: move its proposed wording into PREREG section 16.
3. When the six `refgeom_<scene>` jobs finish: check each log ends `REFGEOM DONE <scene>`. When `mvs_garden` finishes
   (186 files in `runs/refgeom/garden/depth_mvs`): run the two `depth_mvs compare` jobs (untested function).
4. Write and dispatch **12** (masks + A1 on every usable DEV scene, DEV table, fill PREREG S1–S5 and S7, outside audit
   with `codex`, freeze = gate G1). Then: `afterframe make` (video front half + A1 + bundle), Stage 2 brief A2, the
   user-test web app, `tools/sealed_run.sh`, `tools/check_report.py`.

## Earlier state (2026-11-11 13:40 — Stage 1: three executors running, 20 GPU jobs queued, no off-path number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** `.pq/pq-20261111-stages/HANDOFF.md` is the freshest record
  (APIs, commands, numbers); `STATE.json` = step status; `QUEUE.md` = the step table (01–18).
- **Still true: no off-path number exists, no null baseline scored, PREREG is a DRAFT (not frozen), no VAL/TEST number.**
- **Running at 13:40** (sonnet executors; their files are uncommitted until each reports — do not touch
  `afterframe/eval/refgeom*.py`, `afterframe/recon/render_depth.py`, `afterframe/ingest/`, `afterframe/eval/scene_splits.py`,
  `afterframe/export/`, `viewer/`): **07** observed mask + novelty angle on garden (started 12:56) · **16** scene registry
  + ingest for ETH3D / Nerfbusters (13:24) · **17** viewer proper: walk + collision, snap to a real photo (13:40).
- **GPU queue** (`afterframe-gpuq`, restarted 13:32 on the new code, commit `bd9369a`): `--priority low`, `--small` lane,
  `pause`/`resume`. Queued low: 18 reference-camera trainings of the Mip-NeRF 360 DEV scenes (`runs/dev/manifest.tsv`,
  submitted 13:33 by `runs/dev/submit_ref_trainings.sh`) + the garden stereo job (id in `runs/mvs/garden/job_id`).
  `gpuq.py cancel` works on PENDING jobs only.
- **13:37 — the orchestrator stopped one of this project's own jobs**: step 11's stereo run (normal priority, ~2 h, 5 min
  in, 24 complete depth maps, none truncated) was holding the queue in front of step 07's two scoring jobs. It was
  stopped by its own process group (SIGTERM, queue child pid 1636645) and re-queued low. No other process was touched.
- **Own cameras for six more scenes**: transient user unit `afterframe-sfm-fleet` (started 13:22, `runs/sfm/fleet.sh`,
  log `runs/sfm/fleet.out`; done marker `runs/sfm/<scene>/<split>/sfm.json`). At 13:39 stump ×2 and bicycle every8 were
  done. It drove the load average to ~83 and another project's tests timed out, so at 13:39 it was capped to 16 cores
  (`CPUQuota=1600%`, runtime only).
- **Done since the last block** — 02 calibration PASS (garden 27.372 dB vs published 27.32; bonsai 32.199 vs 32.06;
  `68eaf0f`) · 10 viewer spike (`caf9b22`; the "not filmed" fade has NOT been confirmed by eye) · 13 own cameras on
  garden, 161/161 registered (`3cf7f5a`; the reference is COLMAP on the same photos, so agreement was expected) ·
  15 Nerfbusters DEV/VAL scenes by byte range + Tanks and Temples Barn/Church images (`ea091b1`) · eval-code review
  (17 findings) fixed (`5ae4d64`) · 18 queue lanes (`bd9369a`) · 11 COLMAP CUDA from conda-forge + stereo depth reader
  (`4b3f1f1`; the stereo run and the mask-agreement comparison are NOT done) · 08 closed (`9fa22d5`): pose-nudge
  learning rate 0.001 recovers 101.6% of a 0.5° camera error and 101.2% of a 2° one (bar 80%); picture looked at.
  **The nudge adds 0.131 dB even on reference cameras** — it is applied to every method and the un-nudged score is
  printed beside it. The rate was chosen on garden only.
- **Sets on disk:** DEV = 7 Mip-NeRF 360 + courtyard + aloe, art + Barn (no cameras yet) · VAL = delivery_area, electro,
  car, century, flowers + Church (no cameras yet) · TEST pool = 23 names, none on disk.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit and it was not worked around) · DyCheck needs the owner's Google Drive
  via rclone · Tanks and Temples laser ground truth is behind a sign-in and Caterpillar returned 403 (VAL there =
  Church only) · ~20 candidate 360° clips need watching · step 10 added one `reg afterframe … 5391` line to
  `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no Chrome (executors use playwright in the agent screen).

### Next (in order) — supersedes the lists in the blocks below
1. When 07 reports: check `steps/07.report.md` has a non-empty "Verification", then dispatch **09** (nulls + band curves
   + first off-path table on garden; brief + addendum ready), then **14** (A1 on its own cameras; brief + addendum ready).
2. When 16 reports: fill PREREG open item S6 (which Nerfbusters pass trains) from its cited source; add the undistortion
   wording to PREREG §8. When 17 reports: look at its screenshots before recording it.
3. When the stereo job finishes (186 files in `runs/refgeom/garden/depth_mvs`): run the two `depth_mvs compare` jobs
   (HANDOFF "step 11") — the compare function is untested.
4. Write and dispatch **12** (DEV table over all DEV scenes + frozen PREREG = gate G1); then a step for Tanks and Temples
   reference cameras; then Stage 2 briefs.

## Earlier state (2026-11-11 12:38 — Stage 1 mid-flight: four executors running, data split fixed)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** `.pq/pq-20261111-stages/HANDOFF.md` is the freshest
  record; `STATE.json` says which steps are done; `QUEUE.md` is the step table (01–15 so far).
- **Running at 12:38** (sonnet executors): 02 calibration (garden 30k-step job in the GPU queue), 08 frame alignment
  + methods interface, 10 export + browser viewer spike, 13 camera estimation from training images only.
  Their files are uncommitted in the tree until each one reports — do not touch `afterframe/{methods,export,poses}/`,
  `afterframe/eval/align.py`, `viewer/` by hand.
- **Done since the last block:** `canonical_split` (commit `75b371f`) — the only source of split lists; "sector"
  holds out one arc of camera directions whose start is a hash of the scene name (garden: 161 train / 24 test in
  both kinds, zero training cameras inside the held-out arc). Step 06 (commit `d2c0ec6`): `docs/DATA_SPLIT.md`,
  `tools/fetch_data.py`, ETH3D courtyard (DEV) + delivery_area, electro (VAL) on disk with laser scans.
- **Sets today:** DEV = 7 Mip-NeRF 360 + courtyard · VAL = 2 scenes · TEST pool = 23 names, none on disk.
- **Queued, briefs written:** 07 (observed mask + novelty angle; starts when 02 reports), 09 (nulls + first
  off-path table; needs 07 + 08), 11 (second depth source), 15 (Nerfbusters DEV/VAL scenes by byte range so no
  pool image touches the disk, + Tanks and Temples DEV/VAL image sets). **Not written:** 14 (pipeline on its own
  cameras, scored beside reference-camera stock), 12 (DEV table + `docs/PREREG.md` → gate G1).
- **Still true:** no off-path number exists, no null baseline scored, no PREREG, no viewer verified by eye.
- **Waiting on the owner (nothing here blocks the queue):** the permission rule for cloned-repo builds (below);
  DyCheck needs the owner's Google Drive via rclone; Tanks and Temples laser ground truth is behind a sign-in;
  ~20 candidate 360° clips need watching to confirm 16 walkthroughs for the user test.

### Next (in order) — supersedes the list in the block below
1. Record each running step when it reports (check `steps/NN.report.md` has a non-empty "Verification"); dispatch
   07 after 02, 15 into the next free slot, 11 once 07 has submitted its oracle job, 09 after 07 + 08.
2. Write and dispatch 14 (own cameras end to end) and 12 (DEV table over all DEV scenes + frozen PREREG = G1).
3. Stage 2 bake-off briefs (A2 upward), then G2. An independent review of the evaluation code before the freeze.

## Earlier state (2026-11-11 12:25 — G0 passed, Stage 1 running from a prompt queue)
- **Work is driven by a prompt queue**: run dir `.pq/pq-20261111-stages/` (git-ignored). `QUEUE.md` = the step
  table, `STATE.json` = which steps are done, `HANDOFF.md` = what each step left for the next (APIs, commands,
  numbers), `prompts/NN.txt` = the briefs, `steps/NN.report.md` = each step's evidence. Resume with
  `/prompt-queue --resume pq-20261111-stages`. **Read `HANDOFF.md` before anything else — it is fresher than this card.**
- **G0 PASSED** (commit `6ed04f9`): our own trainer `afterframe/recon/train_gsplat.py` on the gsplat 1.5.3
  API + loader `afterframe/ingest/colmap_scene.py`. Garden, `images_4`, 7000 steps, every 8th image held out
  (24 views): PSNR 25.94 dB · SSIM 0.805 · LPIPS-vgg 0.236 (`runs/g0_garden/metrics.json`).
  This is a 7k-step run, not yet compared with a published score — that is queue step 02.
- **Eval core** (commit `8b0378b`): `afterframe/eval/{metrics,calibrate,bootstrap,splits}.py`.
  Finding: a masked perceptual score (LPIPS) is contaminated by pixels outside the mask (up to 58%); masked
  PSNR is not. Decision: LPIPS/SSIM are always computed on a composite — method pixels inside the mask, the
  real photo outside.
- **GPU job queue** (commit `7b68176`): `tools/gpuq.py`; user unit `afterframe-gpuq` **installed, enabled,
  active** (`~/.config/systemd/user/afterframe-gpuq.service`). All GPU work goes through it:
  `ID=$(.venv/bin/python tools/gpuq.py submit --name X -- .venv/bin/python -m …)`, then `… gpuq.py wait $ID`.
  It refuses to start a job while another process holds > 4 GB of VRAM (seen in tests only, not live).
- **Dispatched 12:17–12:22, results not in yet:** step 02 (calibration vs published score, garden 30k),
  step 05 (`docs/LANDSCAPE.md` + `docs/CAPTURE.md`), step 10 (export + browser viewer spike with Spark).
  Briefs written and waiting: 06 (scene sets + downloads), 07 (observed mask + novelty angle), 08 (frame
  alignment + capped test-camera refinement).
- **Not done:** no off-path number exists. No null baseline scored. No PREREG. No viewer verified. No method
  bake-off. Only one scene (garden) has ever been trained.
- **Permission rule for cloned-repo builds: NOT applied.** The owner said to add it; the classifier refused
  the edit to `~/.claude/settings.json` (2026-11-11 12:08) and it was not worked around. The owner can apply
  it by hand (the `jq` line is in the wiki page). Until then repo-only candidates stay
  "unsupported here — owner permission pending".

### Next (in order)
1. Collect steps 02 / 05 / 10; dispatch 07 + 08 (GPU via queue) and 06 (downloads).
2. Write and dispatch 09 (nulls + band curves, first off-path table on garden), 11 (second depth source),
   12 (DEV table over all DEV scenes + `docs/PREREG.md` → gate G1).
3. Stage 2 bake-off (A1 must estimate its own cameras from training images only), then G2.

## Earlier state (2026-11-11 — Stage 0 checkpoint)
- Own git repo (`git init` inside this folder; branch `main`). One commit: the Stage 0 checkpoint.
- **Environment works**: `.venv` (uv, Python 3.11.15), torch 2.14.1+cu130, **gsplat 1.5.3 from PyPI**
  (compiles its GPU code on first use against system `nvcc` 13.0 / gcc 15.2.1 — 71.7 s, then cached).
  `tools/env_check.py` prints `OK` (fixed-seed render mean 0.1460).
- **pycolmap 4.2.1 is a CPU-only wheel** (`has_cuda False`): camera estimation works, dense depth does not.
- **Mip-NeRF 360 unpacked**: 7 scenes in `data/mipnerf360/` (bicycle 194 images, bonsai 292, counter 240,
  garden 185, kitchen 279, room 311, stump 125), all load through pycolmap. Zip md5 verified.
- **Nothing trained, nothing scored, no viewer, no systemd units installed.** No number in this
  project exists yet except the environment check.
- **Blocked on the owner (does not block G0/G1):** the permission classifier refused building code from
  a cloned outside repo (gsplat `main`). Most Stage 2 / Stage 4 candidates exist only as such repos —
  see "Gotchas".

### Next (in order)
1. **G0** — write `afterframe/recon/train_gsplat.py`: our own minimal trainer on the gsplat 1.5.3
   library API (pycolmap loader, L1 + D-SSIM loss, `DefaultStrategy` densification, every-8th-frame
   hold-out). Train `garden` at `images_4`, render the held-out views, print PSNR / SSIM / LPIPS from
   torchmetrics. Read `third_party/gsplat/examples/simple_trainer.py` for reference; do not run it.
2. Calibration: reproduce one published gsplat Mip-NeRF 360 score within ±0.3 dB (look the published
   number up — do not quote it from memory).
3. `tools/gpuq.py` serial GPU queue as `systemd --user` unit `afterframe-gpuq`.
4. Stage 1: `afterframe/eval/` + `docs/PREREG.md` (frozen before any VAL/TEST number).
5. `docs/LANDSCAPE.md`, `docs/CAPTURE.md` (the owner's filming protocol).


