Owner: do not open the clips, the contact sheets or the source pages before the test — reading this page is safe.

# Second pass (step 42): the same rule, later windows and the large files

**Count over both passes: 0 USABLE, 0 UNSURE, 36 OUT, 3 not probed (39 listed). 0 of the OUT clips fail only on resolution.**
(36 OUT = 25 from the first pass + 11 new ones; 3 not probed = p06, p27, p32.) This is a count from the fixed rule applied
to everything reachable inside this step's caps, not a statement that 16 usable places do not exist.

## Branch the count selects today
PREREG section 16 (additions of 2026-11-11), verbatim: "`N360` < 16: P is not an arm. V, X and A run on the 12 two-pass
captures of the Nerfbusters set ... 4 places per arm, AFTER the sealed TEST run and with the frozen pipeline" and "P is then
shown on min(`N360`, 4) places after the other sittings and reported as opinion only, or as "P: not testable" when `N360` = 0."
With `N360` = 0 today: **the 360 arm is dropped from the four-arm test, the V/X/A test runs on the Nerfbusters captures, and
P is reported as "not testable".** Nothing is decided here beyond that sentence.

## Coverage change, stated plainly
- Step 32 measured line 3 only in the first 75 s of each file and skipped every file above 3 GB.
- This pass measures line 3 on up to three fixed windows of 90 s (starting at 10, 45 and 80 percent of the duration; a file
  under 5 minutes gets one window, the whole file), fetched by HTTP byte range from the original file, and stops at the first
  window that passes lines 1 to 3. Lines 1 and 2 come from the original file's header. Lines 3 to 5 were measured on the
  original file itself (no smaller copy was used). The windows were fixed before any clip was opened. New CLI option:
  `python -m afterframe.study.places probe URL_OR_FILE --out DIR --windows [--line12-from SRC]`.
- Step 32's line-3 verdicts that changed because of the later windows: **0 of the 2 re-measured** (p08 and p09 are still OUT
  at line 3 over all three windows). 13 further line-3 verdicts of step 32 were **not** re-measured, see "Still unvetted".
- No clip passed lines 1 to 3 and then passed line 4: 7 clips passed lines 1 to 3 on a later or the first window and every one
  was then ruled out at line 4 by eye (see below).

## Table of this pass (ids and neutral names only)
Windows: start second and longest travelling take inside it. All files are CC BY-SA 4.0 from one author's channel copy
in the Internet Archive ("author B" of the first pass). Size is the host's size of the original file.

| id | neutral name | resolution | file MB | windows probed (start s : longest take s) | verdict | first failing line |
|---|---|---|---|---|---|---|
| p08 | themed shopping village (re-measured) | 5760x2880 | 2317 | 59:21, 266:11, 473:23 | OUT | line 3 |
| p09 | robotics showroom (re-measured) | 5760x2880 | 1713 | 52:43, 234:15, 416:24 | OUT | line 3 |
| p28 | not looked at | 3840x2160 | 3373 | none (header fails line 1) | OUT | line 1 |
| p29 | convention hall crowd | 5760x2880 | 4080 | 99:48 | OUT | line 4 |
| p30 | outdoor fair crowd | 5760x2880 | 3543 | 100:29, 449:62 | OUT | line 4 |
| p31 | not looked at | 3840x2160 | 4865 | none (header fails line 1) | OUT | line 1 |
| p32 | not probed | 5760x2880 (host listing) | 2956 | none: the host answered the header request with an error once | NOT PROBED | n/a |
| p33 | hardware shop interior | 5760x2880 | 7458 | 158:59 | OUT | line 4 |
| p34 | market stalls and shops | 5760x2880 | 3450 | 75:89 | OUT | line 4 |
| p35 | not looked at | 5760x2880 | 4434 | 94:25, 425:37, 756:33 | OUT | line 3 |
| p36 | workshop interior | 5760x2880 | 4549 | 149:39, 671:34, 1192:50 | OUT | line 4 |
| p37 | shopping mall interior | 5760x2880 | 3059 | 76:88 | OUT | line 4 |
| p38 | not looked at | 5760x2880 | 3508 | 115:31, 517:6, 920:0 | OUT | line 3 |
| p39 | supermarket aisles | 5760x2880 | 4204 | 98:52 | OUT | line 4 |

What the seven contact sheets (8 frames each, forward view plus the full frame) showed: in every one the person holding the
camera is in view most of the time, with the lens at chest or hip height and tilted, in a crowd or a shop. Same reading as
step 32's line-4 outs. Two of them (p37 mall, p39 supermarket) are the closest calls: a place with aisles and floors, but the
holder is beside the lens in most frames; they were ruled out for consistency with the first pass, and a different reader
could rule them in. Line 5 (overlay) was fine on all seven. No sheet was opened for p28, p31, p35, p38 (they fail earlier).

## Usable places
None. There is no resolution, size or take length to report for a usable clip.

## Still unvetted (numbers)
- **Commons files refused: 7 re-measurements and 2 retries not made.** The host answered every request for p01 to p05, p22,
  p23 and for the retries of p06 and p27 with HTTP 429 (too many requests; a plain header request an hour earlier had
  succeeded). Per the rule a refusal ends the file: not retried in another form. p01 to p05, p22, p23 keep their first-pass
  verdict (OUT at line 3 on the first 75 s); p06 and p27 stay "not probed".
- **Not re-windowed because of the cap: 6** (p10, p14, p16, p17, p18, p19: first-pass OUT at line 3 on the first
  75 s, unchanged; a driver was still working through them at the cap, so any later result is not in this document).
- **Large files:** 12 files above 3 GB by author B were found in the Internet Archive and attempted: 2 fail line 1 (16:9),
  1 not probed (error on header), 9 measured. The "8 items by author D, 11 to 34 GB" named in the first pass could **not be
  identified**: step 32 did not save the list and no search of this pass returned 8 open-licence 360 videos of that size
  (the three hosts' items of that size found were not 360 footage). They remain **unvetted: unknown how many exist**.
- Remaining items of author B in the Internet Archive (about 48 under 3 GB): not vetted, after the cap. How many of them
  would be usable is **unknown**; all 12 of this author's clips seen on a sheet in two passes failed line 4, which is a
  pattern in this one author's way of filming, not a measurement of the others.
- No further host was searched. Sign-in and stream-only hosts remain out of scope. How many usable places they hold: **unknown**.

## Limits of this pass
- Three windows of 90 s can still miss a 45 s travelling take that lies between them (they cover at most 270 s of a file).
  A window starts at the nearest earlier key frame, so its true start can be up to a few seconds before the stated one.
- The travel measure is unchanged (one reader's threshold fixed on synthetic clips) and cannot separate travel from
  heavy swinging. Lines 4 and 5 are one reader's eye on 8 frames.

# First pass (step 32)

# Study places: which 360 clips can be used (step 32)

**Result: 0 USABLE, 0 UNSURE, 25 OUT (probed); 2 candidates could not be probed. 0 of the 25 failed only on resolution.**
So the count the user test needs (16 places) is **not met, and the fallback minimum (12) is not met either.**

## Branch the count selects
- Fewer than 16 usable places: the arm P (360 video) is reported descriptively, or as "not testable".
- The V/X/A fallback design needs at least 12 places and a multiple of 3 (`docs/STUDY.md`). 0 is below 12, and fewer than 4 places
  per arm is "not testable".
- **Selected branch today: the user test is not testable from the places found so far.** This is a count from a fixed rule
  applied to a search that was cut short (see "Not searched / not vetted"), not a statement that 16 places do not exist.

## The rule (fixed before any clip was opened)
A clip is USABLE, OUT (first failing line) or UNSURE. 1 full sphere, one eye, equirectangular 2:1 (tolerance widened to
8%, see Limits) · 2 at least 3840 x 1920 · 3 one continuous take of at least 45 s in which the camera travels · 4 a place,
not an event whose content is a crowd or stage (by eye) · 5 no burned-in overlay beyond a corner (by eye).

## Table (ids and neutral names only; no links, no pictures)
Longest take = longest travelling segment inside the first 75 s of the downloaded part. Line 4 / 5 were read from the contact
sheet only for clips that passed lines 1 to 3. Author letters stand for one person each; the names are in the git-ignored
`runs/study/places/sources.tsv`.

| id | neutral name | licence | author | resolution | file MB | longest take (s) | verdict | first failing line |
|---|---|---|---|---|---|---|---|---|
| p01 | mountain trail huts (NZ) | CC BY-SA 3.0 | Commons uploader | 4096x2048 | 869 | 8.0 | OUT | line 3 |
| p02 | memorial plaza and mausoleum (TR) | CC BY 3.0 | Commons uploader | 3840x2048 | 291 | 22.0 | OUT | line 3 |
| p03 | mountain summit ridge (SI) | CC BY 3.0 | Commons uploader | 3840x1920 | 304 | 39.0 | OUT | line 3 |
| p04 | lighthouse headland (AU) | CC BY 3.0 | Commons uploader | 7680x3840 | 2470 | 40.0 | OUT | line 3 |
| p05 | city streets (US) | CC BY 3.0 | Commons uploader | 4096x2048 | 2225 | 28.0 | OUT | line 3 |
| p06 | train interior | CC BY 3.0 | Commons uploader |  | 201 | n/a | NOT PROBED | download returned an error page |
| p07 | department store and street (JP) | CC BY-SA 4.0 | B | 5760x2880 | 2517 | 74.0 | OUT | line 4 |
| p08 | themed shopping village (TH) | CC BY-SA 4.0 | B | 5760x2880 | 2317 | 30.0 | OUT | line 3 |
| p09 | robotics showroom (JP) | CC BY-SA 4.0 | B | 5760x2880 | 1713 | 18.0 | OUT | line 3 |
| p10 | themed cafe (TH) | CC BY-SA 4.0 | B | 5760x2880 | 2652 | 9.0 | OUT | line 3 |
| p11 | sculpture workshop and lane (CN) | CC BY-SA 4.0 | B | 5760x2880 | 2646 | 74.0 | OUT | line 4 |
| p12 | city alleys and street (CN) | CC BY-SA 4.0 | B | 5760x2880 | 2833 | 74.0 | OUT | line 4 |
| p13 | palace grounds paths (CN) | CC BY 3.0 | B | 5760x2880 | 2754 | 73.0 | OUT | line 4 |
| p14 | animal cafe (JP) | CC BY 3.0 | B | 5760x2880 | 1454 | 33.0 | OUT | line 3 |
| p15 | night market and pier (TH) | CC BY-SA 4.0 | B | 5760x2880 | 2575 | 74.0 | OUT | line 4 |
| p16 | weekend market (TH) | CC BY-SA 4.0 | B | 3840x1920 | 1043 | 33.0 | OUT | line 3 |
| p17 | cafe (TH) | CC BY-SA 4.0 | B | 3840x1920 | 436 | 35.0 | OUT | line 3 |
| p18 | aircraft hangar (RU) | CC BY 3.0 | C | 3840x1920 | 88 | 1.0 | OUT | line 3 |
| p19 | city walk (CN) | CC BY-SA 4.0 | B | 5760x2880 | 2917 | 38.0 | OUT | line 3 |
| p20 | reconstructed fort tour (US) | public domain | NPS | 1920x1080 | 191 | 9.0 | OUT | line 1 |
| p21 | visitor centre tour (US) | public domain | NPS | 1920x1080 | 166 | 0.0 | OUT | line 1 |
| p22 | sailing yacht on a strait (UK) | CC BY 3.0 | Commons uploader | 3840x1920 | 2625 | 0.0 | OUT | line 3 |
| p23 | city streets (US) | CC BY 3.0 | Commons uploader | 3840x1920 | 2606 | 21.0 | OUT | line 3 |
| p24 | march past a building (SE) | CC BY-SA 4.0 | Commons uploader | 1920x960 | 40 | 1.0 | OUT | line 2 |
| p25 | singing group (SE) | CC BY-SA 4.0 | Commons uploader | 1920x960 | 14 | 0.0 | OUT | line 2 |
| p26 | march on a square (SE) | CC BY-SA 4.0 | Commons uploader | 1920x960 | 119 | 0.0 | OUT | line 2 |
| p27 | conference clip | CC BY 3.0 | Commons uploader |  | 103 | n/a | NOT PROBED | download returned an error page |

## What decided most clips
- **Line 3 (travel and 45 s)** removed 15 of 25 (first failing line): edited montages with cuts, short takes, a static camera on a boat, a talk.
  Because only the first 75 s of long files were analysed, "OUT at line 3" means "no 45 s travelling take in the first 75 s".
  Norah Head (lighthouse headland) is the nearest miss: a 40 s travelling take against the 45 s bar.
- **Line 4 (a place, not a person)** removed 5 of the 25 (all by author B): the person holding the camera is the subject and
  the camera is held at the chest, tilted. Only the sheet decided this. The other clips by the same author that failed line 3
  were not checked on line 4.
- **Line 1** removed the two (first failing line) 1920x1080 public-domain park-service tours (flat 16:9, not a sphere).
- **Line 2** removed three 1920x960 clips, but each also fails line 3, so none counts as "only resolution".
- p02 (memorial plaza) also carries a burned-in banner along the bottom (a likely line 5 fail), seen on its sheet.

## Not vetted
- **Over 3 GB, skipped for size, not vetted:** 8 items by author D (5760x2880, 11 to 34 GB each) and about 10 others between
  3.06 and 7.5 GB. They are not "OUT", they are unknown. Author D's clips are the likeliest to be high quality.
- **Not queued, decided from the page alone** (not downloaded): 58 further Commons 360-category files (events, flights, space
  and lab animations, protests, vehicles, under 45 s, flat 16:9, 1280x720). These are page-level OUT at line N with the other
  lines unchecked; none can be called "only resolution".
- **About 60 other items by author B** exist in the Internet Archive under the same licences; 12 were vetted here.
- **Not searched at all:** sign-in or stream-only hosts (YouTube, Vimeo, Facebook, Flickr video). How many usable places they
  hold is **unknown**; the rule forbade ripping streams, so this step cannot add them.
- p06 and p27: the host returned an error page for the ranged request (3,520 bytes each); not retried, so not probed.

## Limits
- The 75 s prefix window and the travel measure (rotation-compensated parallax; threshold 2.0 px fixed on synthetic clips).
  The measure cannot separate travel from heavy camera swinging: a helmet-camera clip (p03) rests on its sheet, not on the number.
- Aspect tolerance for "2:1" was widened from 0.04 to 0.16 (8%) before any real clip was probed, because 3840x2048 is a common
  padded size. Only p02 (aspect 1.875) depended on it, and it fails line 3 either way; every other probed clip is exactly 2:1 or 1.778.
- Lines 4 and 5 are by eye, by one reader, on 8 frames per clip.

## The question to ask the owner (after the test)
"Have you ever been to any of these places?" It stays unanswerable until at least 12 places exist.

Bytes downloaded this step: 7,306,353,216 (cap 20 GB; 2 of those files are error pages).
