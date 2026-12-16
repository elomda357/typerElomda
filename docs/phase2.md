# Native shaping and fitting in Studio 0.1.11

## Run

The long chapter example in the README enables Phase 2 by default. Stage the
original export and fonts, then run without --resume for a clean benchmark.
No LLM or remote detection is needed. Use the same Studio build and authorized
assets. This adapter depends on a particular same-origin panel implementation.
It is not a supported public SDK. An incompatible preview module stops a shaping
job with an error.

| Option | Default | Effect |
| --- | --- | --- |
| --auto-shape | on | Use live TextShapeR candidates in bubbles and rectangles |
| --auto-fit | on | Search safe native sizes on those layers |
| --shape-candidate-limit | 3 | Use the first 1, 2 or 3 alternatives returned by Studio |
| --prefer-native-default-shape | on | Stop if the native first shape fits well at the baseline or larger |
| --style-specific-fit | on | Separate emphasis and sparse dialogue policies |
| --normal-max-scale | 1.24 | Ordinary dialogue upper ratio |
| --sparse-max-scale | 1.66 | Additional room for short, unconnected replies with exceptional clearance |
| --shout-max-scale | 1.90 | Shouting upper ratio |
| --min-scale | 0.70 | Lower search bound |
| --qa-crops | on | Write paired raw and edited crops and page preview |
| --debug | off | Also write independent pre-edit raw crops |

Use --no-auto-fit, --no-auto-shape, --no-style-specific-fit,
--no-prefer-native-default-shape or --no-qa-crops to disable a switch.
The normal ceiling and sparse ceiling are separate. Set both to 1 to
prevent enlargement of unaccented dialogue. With both shaping and fitting
disabled, the earlier paragraph and harmonization policy applies. With
shaping alone, unsafe candidates are rejected at the default size. Fitting
alone retains the native paragraph engine. PSD export, readback, native
wording, body and pixel checks always run. Private proof packaging requires
--qa-crops. A proof that holds out entries returns exit code 3.

## What Studio actually does

The original bridge committed a paragraph frame without asking the panel for
shapes. The Studio panel exposed inlineTextShapeR and smartPaste as enabled
and textShapeRBubbleAware as disabled on a fresh profile. The Smart Paste host
accepts precomputed sessions. It does not call the suggestion widget simply
because a session was committed. No separate callable autoShape or autoFit
switch was verified. The implementation integrates the following operations.

1. Open the job-local files in Studio using a hidden file input selected by the
   local CDP client. Read the exact PostScript faces and original text properties.
   Keep the nominal profile size and scale values. Align implied size to the
   nominal value for trial layers to match the Smart Paste conversion.
2. Detect locally, obtain Studio body evidence, and clean using the existing
   native mask, fill and inpainting path. Native dilation and area extraction
   work on a bounded rectangle with surrounding pixels. Results map back to
   original page coordinates.
3. Access the module already loaded by the live TextShapeR preview in the
   panel frame. The read-only lookup tests for capabilities on the React
   component. No application file is patched. Call generateTextShapeRVariants
   with the balanced profile, a limit up to three, no new hyphens and calibration
   from visibleWidth and Studio layout. The panel's native ranker returns
   ordered, deduplicated strings. Keep the first when geometry and balance
   pass. Never split words or generate alternate wording in the controller.
4. Supply getCurrentSelectionShape with 21 samples when the native selection
   agrees with the detected body. A joined selection can describe both lobes.
   In that case use each lobe's dimensions and contour separately. Convert
   contour intersections to horizontal runs and use TypeRHarmonize.core.roomAt,
   narrowest and capsOf for usable clearance at the measured ink bands.
5. Evaluate transient native layers with newTextLayer, harmonized and layoutLayer.
   The controller searches at most eight bisection steps per candidate plus
   baseline and one optional sparse-body probe. Native ink metrics include
   asymmetric overhangs. Reject overflow, wording changes and detached punctuation.
   Among viable options consider native order, balance, isolated words, aspect,
   optical clearance and readable size. The source of language grouping is
   TextShapeR. This is deterministic orchestration of native fitting primitives.
   The controller does not implement a compositor.
6. Commit the selected string as editable point text with explicit Studio breaks
   through smartPasteCommit and centredOn. If no candidate works, test ordinary
   Studio paragraph layout and record rank 0. If that fails, stop. Keep titles
   and outside notes on their existing native path.
7. Run TypeRHarmonize.run once per batch. A stored fitted parameter set protects
   the selected shape and size when this pass changes text parameters. Recenter
   a displaced fitted layer only if necessary. Recheck ink bands and line
   sequences. Export via exportImage and TypeRPSD.write. Load the saved PSD
   through a separate file input in Studio and compare text, hard breaks, face
   and nominal size. This checks Studio round-trip behavior, not Adobe Photoshop.

## Evidence and comparison

The job's qa.json includes stage elapsed seconds and nested renderer_ms timings.
Do not add renderer timings to wall time. The center timer includes final
geometry validation and the evaluation timer includes transient fitting. Each
page's native.json records native scores, candidate lines, widths, final sizes,
clearance and whether the fitted parameters needed restoring. The controller
score and the native score are separate. A higher controller score is preferred.
A selectionProfile value of false still uses contour clearance.

For private comparisons use two trusted job directories with the same source
images and region assignments. Run these from the repository root.

```sh
.venv/bin/python -m src.review "$PREVIOUS" "$JOB" "$REVIEW" --label Chapter-172
.venv/bin/python -m pip install reportlab==4.4.9
.venv/bin/python scripts/compare.py "$REVIEW" --label Chapter-172
```

The optional book generator also needs Debian fonts-dejavu-core. These reports
only read native outputs. The shape and fit books show changed entries, including
changes that warrant human review. Candidate lists show transcribed line breaks.
A slash represents a break. The QA ZIP contains original-to-result inspection
pairs and full-size overlays. The comparison directory contains old-to-new
pairs. Delivery archives include every page even when safe proof mode holds
out an effect. Check the status and unassigned list before publishing.
