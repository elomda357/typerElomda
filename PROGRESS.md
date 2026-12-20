# Engineering checkpoints

## Optional wide dialogue review

All 41 automated tests passed with Studio, standalone Electron and Korean fonts enabled. Run `python -m unittest discover -s . -v` after setting the three variables documented in the layout guide.

Implemented `--wide-dialogue` on the development branch. The original post-fit pass could shrink text around an overly tall first recommendation. The new option tests the first Studio suggestion at multiple frame heights, checks each one on the real contour, and keeps the prior choice when a better candidate cannot be verified. See [wide dialogue](docs/wide-dialogue.md).

The style reference and the test chapter are different stories. Compared the exact same test script and original images before and after, using the same private detector and profile adapter as the previous proof. The eight-page Studio 0.1.11 run took 150.272 seconds before compression and delivery. All 93 text layers reopened and no changed pixels were found outside the proposed regions. Native masks did not change. The proof remains partial because five captions over artwork are still protected.

- Of 93 placements, 40 changed line breaks, 20 increased in size, 23 decreased and 50 retained their size. The 81 normal and italic blocks used 389 lines instead of 441. Median ink width relative to the body went from 61% to 70%, median height from 53% to 45%. Geometry is a proxy for style, not an assessment of semantic quality.
- Remaining concerns include very short lines beside foreground art, long translations in small balloons and protected outside lettering. A style reference cannot supply matching coordinates or license a replacement typeface.
- The CLI option is independent of the private test adapter. The public detector is not validated on arbitrary Chinese chapters. Keep private files and licensed fonts separate. For an equivalent run on other material use the normal command plus `--wide-dialogue` and review before and after exports.

## Phase 3 · Post-fit layout and deployment

Resumed at 8bafa51. Studio 0.1.11 ran under Xvfb on the same raw Chapter 172 images, DOCX, staged presets and fonts. The first layout pilot took 173.802 s. After enabling automatic host alignment on individual balloons and pre-cleaning color estimation, a fresh run took **176.783 s** wall time, including native exports and automated QA. This excludes private asset bootstrap, manual review, optional compression and network transfer. The previous run took 206.397 s. Every placement was visually checked in contact sheets. Full-resolution comparison crops are available privately.

- 129 candidate regions, 128 of 130 entries placed, 12 full-resolution PNGs and 12 PSDs reopened in Studio. Each text layer passed wording, font, size, hard-break and position checks. There were no pixel changes outside matched contours. Two protected effects are unchanged on page 8 entry 5 and page 10 entry 10. The CLI returned partial status 3. No Adobe Photoshop session was available.
- All 125 eligible layers used the first recommendation from a fresh native TextShapeR pass at fitted size. Six needed between one and four units of reduction. 25 arrangements changed. Two title layers and an outside note retain their original flow. Some first choices separate a phrase, including page 2 entry 2. The user's first-choice preference takes precedence over earlier ranking.
- Studio ran alignTextLayerToSelection last. 91 placements used an opened selection, 37 used an explicit individual body target including five safety retries. 42 moved at least one pixel on one axis. Native gradient overlays on three layers and five solid ink estimates were used. Source scans do not encode original editable effects. Stroke and glow detection was tested separately with synthetic controls, and those controls also passed native PSD round-trip checks.
- Private release assets verified by digest. A library rebuild found 2,491 unique PostScript names. Automatic staging from the full export matched the six reference presets and faces. The local Discord subprocess test matched the page 6 PNG byte for byte. The 40-test suite passed in 34.524 s with Studio, Electron and optional Discord dependencies. Ruff, notebook cell compilation and JavaScript syntax checks passed.
- The optional Discord gateway and Colab entry points share one Linux worker. Hosted Colab, Discord login, live slash command registration and the separate Google OAuth uploader require the owner's credentials and runtime. They have not been tested end-to-end. The agent connector verified all 24 page files on Drive. The private chapter has a separate comparison ZIP and inspection archive.
- Follow the [Arabic guide](docs/تشغيل.md) to run or deploy. The Linux worker writes an optional verified solid 7z and a delivery manifest. Use the independent compression notebook to create one archive inside Drive if the connector rejects large uploads. Keep credentials and proprietary assets outside source control.

## Phase 2 · Real chapter retest · 2026-12-16 UTC

The updated controller processed the original 12 pages from scratch under Xvfb with Studio 0.1.11, two virtual CPUs and 8 GiB. The original DOCX, font archive and JSON export were staged again. The command took **206.397 seconds** against a 600-second target. The first Phase 2 run took 215.399 seconds. The previous chapter proof took 448.803 seconds. Including the additional comparison crops, verified archives and three comparison books brings the final time to 270.345 seconds. One-time font staging added 7.118 seconds. These timings exclude human review, tests, report writing and delivery.

- Local geometry and matching yielded 129 regions. Studio cleaned and placed 128 of 130 script entries. Page 8 entry 5 and page 10 entry 10 remain untouched over detailed artwork. The controller reported partial status and exit code 3. Do not publish as a complete translation.
- Native TextShapeR supplied 328 alternatives for 125 eligible layers. The controller evaluated 191, accepting 104 first choices, 15 second choices and 6 third choices. Two titles and one outlined note used the earlier path. Line breaks changed on 104 entries. Sizes grew on 108, shrank on 14 and stayed unchanged on 6.
- Native fitting primitives were orchestrated by the controller. No independent Auto Fit command was verified. The harmonization pass reported 127 reads. The controller restored fitted parameters on 65 layers. Studio independently reopened every PSD and validated all 128 text layers. Adobe Photoshop was not tested.
- All dimensions, wording, font identities and masks matched their reference checks. Zero pixels changed outside the matched contours compared with the Studio decode. All 128 placements were visually reviewed. Eight changed crops were rechecked after the last sizing adjustment, and the other 120 were byte-identical. Review short line groupings and size differences between connected shouts before publication.
- All 31 tests passed in 35.002 seconds with native integration enabled. Full job data, overlays and crops remain private. No runtime LLM or remote detector was used.

To reproduce, follow the [chapter instructions](README.md) in a fresh output directory without --resume, then run the [comparison commands](docs/phase2.md). Keep the earlier job for comparison only. The adapter depends on the tested preview panel implementation. Revalidate it before changing Studio versions.

## Phase 1 private proof · 2026-12-15 UTC

A single unattended run on the actual 12-page chapter took 448.803 seconds. All 12 PNGs and PSDs exported and 128 of 130 entries were placed. Two effects stay in Korean. Exit 3 and the partial status are intentional. The final 28-test suite passed in 28.936 seconds, including the two-page isolated proof and packaging regression. Ruff and node syntax checks passed. See [chapter evidence](docs/chapter-proof.md) and the [CLI instructions](README.md). The PR remains in draft pending safe artwork reconstruction. The private deliverables are outside Git.

## Earlier checkpoints · 2026-12-15 UTC

The original application has been retrieved and launched. The native pipeline, reproducible fixture generator, tests and documentation are on the GitHub feature branch. Earlier access issues below are historical. See [QA](docs/QA.md) for the completed four-page run and [README](README.md) for reproduction commands. Real-chapter validation has started. The four private draft assets passed SHA-256 verification. The DOCX produced 130 entries on 12 pages. Page 1 completed in 26.732 seconds with six TypeR text layers, exact external faces, a full-resolution PNG, PSD reopen and zero changes outside the proposed balloon contours relative to the native JPEG decode. Other pages are under review.

The tested source milestone is 2705f41. All 21 tests passed with actual Studio enabled. A further network-detector repeat lost its Cloud executor connection after reaching the fourth page, so its final output is unconfirmed. The earlier 28.786-second network run and 7.024-second local-detection run completed. The application package, raw images, fonts and binary outputs are excluded from public history.

To resume, fetch the feature branch, run the installer and preparation scripts in the README, then run the fixture generator or supply the authorized original assets. Inspect the exported comparison crops and the job-level QA report before delivery.


## 2026-12-14 · Repository and Linux preflight

- Authenticated clone was empty. GitHub contents returned 404, refs returned 409, no branches, commits, tags, LFS objects or releases were available. V1 returned 404. No previous implementation was found.
- The repository is public. Keep application, artwork, fonts, scripts and local outputs outside version control. An empty baseline allows review on a dedicated branch.
- Debian 13 amd64, cgroup quota 2 CPUs and 8 GiB, about 7.5 GiB free initially. No GPU device observed. No shell CPU time limit reported. Session lifetime unknown.
- Python 3.12, Node 24, Tesseract 5.5 and Fontconfig available. Downloaded Xvfb, Korean Tesseract data and Nanum fonts through Debian into a user workspace. Local sockets require approval in this Cloud environment.
- Native TypeR work and visual acceptance are blocked on the actual package, original profile, licensed fonts and raw chapter. No sample export or native results yet.

To resume, check the authorized repository with `git fetch origin --tags`, `git lfs pull` and `gh release list`. Verify assets and licensing before launching the application.

## Translation parsing and display

- Xvfb with X authentication passed xdpyinfo. Korean OCR data enumerated successfully.
- Three parser tests passed. The separate private fixture returned 11 entries with 8 linked to 7. This verifies parsing only. The supplied translation stays outside public history.
- Git push of the empty baseline was denied (403). Awaiting connector repository selection and retry authorization. Commits remain local.

## Electron transport

- Standalone Electron 41.0.2, verified with the npm distribution checksum, opened an isolated sandboxed test renderer on Xvfb. The loopback CDP probe saw one canvas, no TypeR globals, and the session directory was cleaned. Test passed in 1.243 seconds.
- This is a test window only. No TypeR executable or verified editing interface is available. The bridge supports discovery only. No guessed methods are called.

## Detection assistance

- Tested tiled Korean Tesseract OCR, contour analysis, distance-based connected body separation, reading order, conservative proposals and review flags on generated graphics.
- Initial OCR missed the colored background lettering. A second adaptive contrast analysis pass recovered the location. The 720 × 2640 synthetic strip produced four enclosed proposals and one outside region flagged for review. OCR text on the background was inaccurate. No pixels cleaned or typeset.
- Seven parser/detector tests passed with Korean data, excluding the separately exercised Electron test. Real manhwa detection accuracy is unknown.

## 2026-12-15 · CLI, validation and diagnostics

- Diagnostic CLI accepts images, directories and ZIP chapters. Added private jobs with integrity-checked detection resume, JSON reports, raw inspection crops and overlays. Added Fontconfig inventory and Debian package preflight. Profile validation is structural JSON only.
- Inspected the synthetic overlay. The first row is ordered left to right and the lower connected pair have their own boundaries. The outside lettering has a review label and unreliable OCR. No actual chapter has been seen.
- 13 tests passed with Korean data. Electron was excluded from this run. The two-page ZIP test reported four proposals on each page, preserved the input checksum and produced ten raw crops. Non-detection mode exits 5 with export false.

## Export validation utilities

- A second synthetic image passed tests for vertical Hangul, a colored rectangle and white text on a dark ellipse. These cases do not establish performance on manhwa.
- Tested dimension rejection, out-of-boundary pixel change counts, full-resolution comparison crops and byte-preserving PNG ZIP packaging with synthetic inputs. These helpers await actual TypeR exports.

## Installation and job safeguards

- Tested scripts/install.sh --local on Debian 13 with existing X11 libraries, xauth, Tesseract and Fontconfig. APT reported a system cache cleanup permission warning. User-local downloads, extraction and dependency checks succeeded. The privileged --system path was not run.
- Added explicit checks for required PostScript names, protected directory inputs from recursive output and improved handling of incomplete cache metadata.
- All 18 tests passed together in 3.063 s, including the standalone Electron 41.0.2 and Tesseract 5.5.0 integrations. Ruff checks passed. No TypeR tests ran.

## Latest checkpoint

Read README.md for installation, detection and troubleshooting. See docs/QA.md for the measured results and unresolved native requirements. Run `scripts/launch.sh --doctor`, then `TEST_ELECTRON=/path/to/standalone/electron scripts/test.sh` to repeat the integrated checks. The branch is local. No remote push or pull request succeeded. A Git bundle and a source archive accompany the delivery.

## GitHub restored and original application launched

- The connector now has write permission. Both the empty main baseline and the original nine-commit feature branch were pushed. The authenticated GitHub release list now exposes V1 as a draft. The binary remains private and the release was left unchanged.
- Verified the 107189140-byte amd64 package against GitHub SHA-256 71ee3fcaf59e9da5d12e4d9e41af233fdbc78b9018daf0965336f84c29f29160. Its Debian version is 0.1.11. Extracted to a private directory and launched opt/TypeR-Studio/typer-studio on isolated Xvfb. Used the live renderer, without modifying the package.
- On generated inputs only, the renderer exposed TypeRPhotoshop.host.smartPasteCommit, bubbleBodyAt, TypeRTextMask, TypeRHarmonize and TypeRPSD. Verified Smart Paste layer creation, native wrapping and centering, plain color fill, native detector response, harmonization, PNG and PSD bytes during interactive integration. The native detection endpoint is external. First content-aware cleaning test on a white bubble copied nearby artwork, so plain areas need native fill instead. Connected bodies need recentering after harmonization.

## First complete native synthetic run

- The headless CLI processed an original two-page ZIP with seven translations, no supplied coordinates and built-in WildjessNormal. Native Temizle returned six and three detections, grouped into five and three areas. The outside lettering on page one was preserved. All seven proposals became TypeR text layers. Native harmonization read seven and resized two. Runtime 18.781 seconds. PNGs, layered PSD files and a chapter ZIP were generated. No changes outside the proposed bodies were found. All seven before/after crops were visually inspected. No visible Korean remnants in these flat-color tests.
- First unattended launch got stuck at the optional tutorial. Added automatic Skip on the welcome screen. Native profile mapping is still unverified. Sample manhwa quality remains untested.

## Four-page native chapter and PSD readback

- Added a generated gradient and a striped test. The first content-aware attempt interrupted stripes. The driver now supplies a bounded source area to TypeRInpaint.inpaint, and forwards only the native result to TypeR's clean layer. TypeR also recognized a gradient and provided its own fill pixels.
- Four-page runs passed with local detection (7.024 seconds) and native network detection (28.786 seconds). All nine translations were verified by reopening all four PSDs in TypeR. The engine reported seven harmonization reads and two size changes. Two extra rectangular backgrounds retained the default size. No pixels outside the matched bodies changed.
- Exported a temporary style via the application UI to identify the JSON profile structure. No real user profile is available yet.

## External font and style preparation

- Used Studio's export dialog to create a temporary style JSON and verified the styles, prefixes and textProps schema. The driver applies the corresponding exported layer properties, while preserving the original JSON file. Exact face checks use Fontconfig, TypeRFonts.ensure, live layer styles and PSD readback. An external NanumGothic ZIP passed a separate four-entry test with size 28, horizontal scale 90 and leading 1.1.
- The full 21-test run passed in 13.978 seconds, with the TypeR chapter, TypeR profile, Korean OCR and Electron tests all enabled. No licensed production sample, font or user profile has been tested.

## Private chapter trial · 2026-12-15

All 12 real pages have private native PNG and PSD proofs. New code finds connected lobes, clips the detector to exact contours, computes an interior target for native optical placement and limits size increases to the imported style. The page 2 seam regression and page 4 text overflow have passed on rerun. Both title lines on page 7 were detected and typeset with the supplied white Cadre style. The first textured inpaint trial copied bright pixels inside the masks. That trial was rejected on visual inspection. Remaining work includes improving selection of donor pixels and handling uncertain outside text. Partial proofs retain unassigned indices and exit 3. Four new local balloon tests passed. No real page has been sent to an external detector.

## 128 of 130 entries placed on the private chapter

Page-isolated proof exports completed on all twelve pages. Native mask growth, plain fill or inpainting, Smart Paste, native glyph layout and centering, per-page harmonization, PNG and PSD export and PSD reopen all ran in Studio. Six exact faces were verified. The final dark donor mask removed the white fragments in the earlier candidate. Page 9 has a clean isolated note. A wider native frame fixed a stranded question mark on page 12. Page 8 entry 5 and page 10 entry 10 remain on the artwork and must be reviewed. The earlier sample with eleven lines is separate and still unavailable.

The private deliverables include twelve PNGs, twelve PSDs, 128 paired inspection crops, overlays, logs, JSON reports and a comparison PDF. SHA-256 and ZIP integrity checks passed. Per-page runtimes of the selected proofs total 601.084 seconds, including jobs run concurrently. A new combined detection pass reproduced the same 128 proposals. The isolated end-to-end rerun is in progress. The last regression run passed 26 tests in 16.091 seconds before the batch refactor.

## Phase 2 • transport and masking

Profiled the original pipeline on a 15-entry real page under Xvfb. The profiled
run took 39.879 s, with 20.801 s cumulative in bridge upload/download calls.
After switching to CDP local file inputs, typed-array encoding, larger uncompressed
frames and bounded native mask work, the same invocation took 23.001 s without
the profiler. PNG, PSD and native layer record hashes matched exactly. This is
a single-page diagnostic. Full chapter timing and typography validation follow.

## Phase 2 • native layout pilot

Connected the live TextShapeR preview module and TypeRHarmonize geometry to
Smart Paste. The chapter 172 reference pilots passed native PSD readback.
The longer question took four native lines. A short shout grew from 37 to 70.
The adapter now reconciles implied size with nominal size before measurement,
bounds candidate trials and verifies final line breaks, glyph clearance and
reopened PSD size. The complete chapter run and cross-version inspection are
still in progress. Exports remain private.

## Phase 2 • first full retest

From a fresh raw ZIP and DOCX, the first run took 215.399 seconds externally
and 215.043 seconds in the controller. The earlier proof took 448.803 seconds.
The original archive was extracted again and the six staged fonts and style
selection matched the earlier staging exactly. The four asset hashes match
the private release inputs. All 12 editable PSDs reopened, 128 placements
were verified, and no changes occurred outside proposed contours. Two artwork
entries remained in Korean. The initial 30 tests passed with native tests
enabled. Inspection of all 128 entries led to a further sparse-dialogue probe
and a penalty for unnecessary stacks of single words. A new complete run is
required for those changes. See docs/phase2.md for controls and evidence.

### Horizontal Korean proofs and style recovery

Added an opt-in letter-band detector for horizontal, reversed and outlined
dialogue, a gap search for handwritten notes, DOCX page dividers, Teacher
prefixes and colour measurements. Studio creates the actual effects, text
and exports. On the chapter 58 tests the first proof clipped a detached word.
The row expansion correction removed it. Native exports and editable readback
were exercised page by page, including the system panel and the glowing line.
The uninterrupted nine-page pass took 265.631 seconds on the test host.
It used the private Teacher folder, seven faces and page isolation. The run
produced 117 editable layers. Two subsequent unattended page runs from raw
inputs improved the shaded speech keyline and the gold note. The selected
exports retained all 117 layers with a first-ranked fit, including 15 notes,
13 two-stop gradients, two glows and two inferred strokes. Effect counts can
overlap. Native PSD readback passed. All 46 tests passed with Studio and
Electron available. The full run timing excludes additional trials and uploads.
The current code has not been timed again as a single job after those revisions.

Outstanding visual risks include the ornament behind the gold note, shaded
balloon texture, small notes on art and translucent panels. The detector
assumes horizontal lettering and a single reading column. It cannot verify
semantics from count equality. QA boundaries in this mode are local envelopes.
Review the README horizontal lettering example. The shared worker still uses
the earlier balloon-only options, so the new mode must be wired and tested
separately in the worker, Colab and the optional Discord client. No private
chapter assets or credentials are included in this repository.
