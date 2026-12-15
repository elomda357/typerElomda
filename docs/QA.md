# Verification report · 2026-12-15 UTC

## Acceptance decision

**Incomplete.** No native TypeR function ran. There is no edited sample, chapter ZIP, PSD or editable project. No comparison with prior outputs was possible.

The authenticated clone of elomda357/typerElomda was empty. There were no branches, tags, commits or Git LFS pointers. GitHub returned 409 for refs, an empty releases list and 404 for V1. A later check still showed size zero. Both supplied screenshots show the release creation form. The original Debian package, raw chapter, typography profile, licensed fonts and previous implementation remain unavailable. The repository is public. GitHub rejected the initial baseline push with HTTP 403. Cloud's access check identified a missing repository selection for the connector.

| Requested sample measurement | Observed |
| --- | --- |
| English entries parsed | 11, including entry 8 linked to 7 |
| Raw dimensions and detection count | Unknown |
| Entries with verified location | 0 of 11 |
| Cleaned and typeset | 0 and 0 |
| Entries still awaiting assignment | 11 |
| Export dimensions and processing time | No run |
| Visual inspection | No raw or edited page available |

The reported 800 × 15000 dimensions and profile settings are unverified. All visual criteria remain open, including the residual lettering checks at the ash and “Now...” entries, SFX preservation and connected dialogue alignment.

## Completed and tested

All 18 tests passed together in 3.063 seconds on Debian 13 amd64, Python 3.12.14, Tesseract 5.5.0, Xvfb and standalone Electron 41.0.2. The host allowed two CPU equivalents, 8 GiB of memory and initially about 7.5 GiB of disk. No GPU device was observed. No shell CPU cutoff was reported. A cloud session deadline was unavailable. Approved commands were needed for networking and local sockets. Rootless Debian setup succeeded. No credentials are required by the local tests.

- The Electron smoke test connected to a sandboxed test window over loopback CDP, verified one canvas and absent TypeR globals and removed the session directory. The npm Electron downloader initially failed to connect. The official archive was downloaded through the configured proxy and verified against the npm package checksum.
- The private supplied translation parsed correctly. Separate tests exercised comments, markers, page boundaries, multiline entries, Unicode and connected relationships.
- The generated 720 × 2640 test strip produced five regions, four proposals and one outside region held for review. Detection took 0.861 seconds in the recorded single-page CLI run. The overlay was visually inspected. It showed separate connected bodies and the intended left-to-right order. The initial pass missed the outside lettering. Contrast analysis recovered its location with unreliable OCR. No source artwork was used.
- Another generated image exercised a colored rectangular box, vertical Hangul and light text on a dark ellipse. A two-page synthetic ZIP retained its checksum. Tests covered input ordering, invalid inputs, resuming and damaged cache detection.
- Comparison and packaging helpers in src/validation.py were tested on synthetic PNGs. They verify dimensions, count changes outside proposed boundaries, save full-resolution side-by-side crops and previews, and preserve PNG bytes in ZIP archives. They cannot establish native provenance or visual quality.
- The Debian inspection utility was exercised on the Xvfb package. Fontconfig scanned NanumGothic and the missing-variant check failed as expected.

## Partial, untested and blocked work

The privileged Debian installer was written but untested. Detection and matching are provisional. Real manhwa performance, outside text classification, complex panels, thought and shouting distinctions, and native font selection are unverified. No native integration is claimed for any of the following leads.

| Capability | Evidence still needed |
| --- | --- |
| Native detection and masking | Identify local models or service requirements and verify TypeRTextMask behavior |
| Bubble bodies and optical alignment | Verify bubbleBodyAt and autoAlignLayers context, geometry and glyph bounds |
| Cleaning and inpainting | Confirm native masks follow original lettering and preserve boundaries and artwork |
| Smart Paste, line breaks and harmonization | Verify smartPasteCommit, TypeRBreaks and Harmonize with the actual profile and exact fonts |
| Rendering, PNG, project and PSD | Exercise supported save paths and verify original dimensions and layer fidelity |

No lead has a confirmed signature or even confirmed existence in the target version. External authentication, model, CPU and GPU requirements remain unknown. No proprietary assets were redistributed. Discord work was deferred.

## Resume

1. Confirm connector access and fetch the current remote before publishing any local checkpoint. If upstream now has its own history, integrate the feature commits on a branch based on that history and preserve existing work.
2. Obtain access to the authorized, preferably private, asset location. Check releases, LFS and script versions. Run the doctor commands in the README and verify package origin and license.
3. Exercise the read-only probe, then confirm permitted application interfaces in a disposable project. Verify native detection first. Use local detection assistance only where needed. Implement and test the native editing driver before enabling export.
4. Run the original sample. Require 11 verified assignments and matching native layers. Compare every crop with the raw image, review changed pixels outside matched bodies, check fonts and inspect the complete page. Record timing and any defects, then repeat after fixes.
