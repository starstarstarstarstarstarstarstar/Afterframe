Owner: do not open the clips, the contact sheets or the source pages before the test — reading this page is safe.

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
