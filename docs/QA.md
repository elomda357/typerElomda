# Native TypeR verification · 2026-12-15 UTC

**Historical synthetic run.** A later real chapter trial is covered in [the private asset test report](chapter-proof.md). The earlier 11-entry script passed parsing only. No claim is made about real manhwa matching, the reported 800 × 15000 size or the ash and “Now...” regions.

## Runtime

The original V1 draft asset was retrieved with authorized GitHub access and left unpublished. Debian metadata identified TypeR Studio 0.1.11 amd64. Size was 107189140 bytes. Verified SHA-256 was `71ee3fcaf59e9da5d12e4d9e41af233fdbc78b9018daf0965336f84c29f29160`. The application was extracted privately and ran with normal Electron sandboxing on Xvfb. No binary modifications or redistribution were needed.

The host was Debian 13 amd64 with a two-CPU quota, 8 GiB memory and no dedicated GPU device observed. Rootless setup succeeded. Privileged installation was not tested. Python 3.12.14 and Tesseract 5.5.0 were used. The separate Electron transport smoke test used Electron 41.0.2.

## Recorded four-page run

The fixture generator created a ZIP and script with nine entries. It supplied no coordinates to the editing process. Local OCR and contour analysis proposed the reading order and groups. TypeR's external detector produced 13 detections grouped into 10 areas by native mask analysis. Nine areas were assigned, one outside sound effect was preserved and flagged for review. No script entry was left unmatched.

| Page | Original and exported size | Detector count | Grouped areas | Cleaned | Typeset | Text layers reopened |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 720 × 2640 | 6 | 5 | 4 | 4 | 4 |
| 2 | 600 × 1100 | 3 | 3 | 3 | 3 | 3 |
| 3 | 640 × 540 | 2 | 1 | 1 | 1 | 1 |
| 4 | 640 × 540 | 2 | 1 | 1 | 1 | 1 |

The native detector run completed in 28.786 s. A second configuration using local detection assistance completed in 7.024 s. Each generated four full-resolution PNGs, four layered PSDs and an ordered ZIP. Reopening each PSD in Studio verified text, font and count. PNG comparisons found zero changed pixels outside proposed bodies on every page.

These results describe the completed run at the inpainting and PSD readback milestone. The 21-test regression suite also passed after adding external styles, in 13.978 seconds with zero skips. The suite includes a complete local-detection TypeR chapter and a separate external-profile run.

### PNG hashes for the recorded native detector run

| Page | SHA-256 |
| --- | --- |
| 1 | `4c8b5758124df98763c43608b78e3522a0ddfe6c9e20c2d1984bd70b54ead6e2` |
| 2 | `42172e8bb7a925fb29726ee0d01217b56cf84024d33e44bec2d132fa028bb2b9` |
| 3 | `e51c7a63e0a3b73f1d53aa54f5e406f60e5d74afe14fa9a1b35884c36ac175f3` |
| 4 | `1e39c6bc5490376174a2c517c2be1bb101b605bc4025938fdab9d3c61804b1c6` |

## Native execution evidence

- The bridge waited for the real typer: renderer, dismissed optional first-run onboarding and opened pages via TypeRPhotoshop.ops.openBlob.
- TypeRTextMask.detect returned network masks from Temizle on synthetic pages. TypeRTextMask.areasOf and dilate analyzed the matched lettering. TypeRPhotoshop.bubbleBodyAt identified interiors. Color changes can split a gradient into strips, so the driver checks both edges against the detected rectangle. A native wand selection provided matching bounds for the textured rectangle.
- TypeRPhotoshop.ops.fillPlain applied native solid or gradient fill pixels. Early content-aware fills copied a border and broke stripe continuity. The final textured test used TypeRInpaint.inpaint with a restricted local sampling area and sent the native result to the clean layer. No hand retouching was performed.
- TypeRPhotoshop.host.smartPasteCapture and smartPasteCommit created one editable layer per entry. TypeR's paragraph layout, layoutLayer and centredOn provided line wrapping, glyph bounds and positioning. The adapter supplies an initial paragraph frame and target body. It does not recreate the full interactive panel's style-selection logic.
- TypeRHarmonize.run processed all documents together. It reported seven reads and two size changes. Both connected entries ended at size 36 from the application's default 38. The gradient and patterned rectangles retained their initial size. A native recentering pass resolved movement toward the connected neck.
- TypeRApp.exportImage wrote image/png to a private file, and TypeRPSD.write generated the editable documents. PSD is the verified editable format. No separate proprietary project format has been established.

## Visual and profile checks

All nine synthetic before/after crops were inspected. The connected entries occupied different bodies. No obvious residual Hangul or damaged outlines were visible in the inspected matches. Light text on a dark background, the gradient and the final stripe fill looked intact at the tested sizes. These examples have simple artificial backgrounds. Pixel comparisons cannot rule out damage inside arbitrary real-art bubbles.

A separate test used Studio's own temporary JSON export with a test style updated to use a NanumGothic font ZIP. All four test entries reopened with the correct font. Live properties showed size 28, 90% horizontal scale, 100% vertical scale and leading 1.1. This synthetic test alone did not address the intended six styles, stroke and capitalization fidelity, punctuation variants or real font availability.

## Outstanding validation

The subsequent chapter trial is documented in [chapter-proof.md](chapter-proof.md). The original eleven-line sample remains a separate test. Confirm script order, preserve SFX, check residual pixels in every body and compare against any authorized reference pages. Test larger chapters for memory usage. Ambiguous bodies, unusual art, outside-text assignments, mixed style runs and dynamic presets remain limitations. The network detector may be rate limited or unavailable. No Discord integration was implemented.
