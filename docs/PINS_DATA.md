# PINS_DATA — downloaded dataset archives (step 06, 2026-11-11)

Server size = `Content-Length` of a HEAD request, equal to the bytes on disk; ETH3D publishes no checksum, so md5 is of our own
download (a record, not a verification against the source). Files: `data/eth3d/_dl/` (git-ignored), unpacked to `data/eth3d/<scene>/<scene>/`.
Licence of the ETH3D data: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 (text on https://www.eth3d.net/datasets, read directly).

| archive URL | bytes | md5 |
|---|---|---|
| https://www.eth3d.net/data/courtyard_dslr_undistorted.7z | 500990569 | 294953c8444e0142370bbd6ff98d6961 |
| https://www.eth3d.net/data/courtyard_scan_clean.7z | 304294338 | e914245f006821ac26946ee538be95a4 |
| https://www.eth3d.net/data/courtyard_dslr_scan_eval.7z | 182151847 | 38b7b36160cfc2a4fd44f46da7999dd3 |
| https://www.eth3d.net/data/delivery_area_dslr_undistorted.7z | 478076254 | 32c2a2f65d6aa208207d51bcdff07a36 |
| https://www.eth3d.net/data/delivery_area_scan_clean.7z | 381363091 | 50eab5f2c9bba37d2dbc3bc7be0c39d5 |
| https://www.eth3d.net/data/delivery_area_dslr_scan_eval.7z | 122553428 | 22d2dc3aebabc4f3a9404e726f3f7433 |
| https://www.eth3d.net/data/electro_dslr_undistorted.7z | 514345623 | 3d1be0409418d975a8f27c85c37765ba |
| https://www.eth3d.net/data/electro_scan_clean.7z | 496762607 | e616ea84847e3a17306aa3479b2e7888 |
| https://www.eth3d.net/data/electro_dslr_scan_eval.7z | 250703286 | 1b4c58652a932b2f8640b48471acddea |

Total archives 3,231,241,043 B; data/eth3d = 7.8 GB unpacked. Tool dependency added to the venv: `py7zr` (PyPI).
Not downloaded (roles in docs/DATA_SPLIT.md): Nerfbusters (12,615,372,356 B, Drive id 1X6qq46M7FGMR_X0fHt9TBlFzmFwSpodi),
Tanks and Temples (Barn.zip 527,282,655 B seen by HEAD), Mip-NeRF 360 extra (4,488,140,217 B), DyCheck iPhone (Drive, login).
