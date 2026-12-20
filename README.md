# TypeR Studio automation on Linux

This CLI drives the original TypeR Studio desktop application under Xvfb. It matches English entries to Korean text regions, cleans only matched areas and exports full-resolution PNGs, an ordered ZIP and layered PSDs. **Real-chapter proof available privately.** The Phase 2 run processed all 12 pages in 206.397 seconds and placed 128 of 130 entries. Studio reopened all 12 PSDs and verified the 128 editable text layers. Two effects over artwork require review. See [QA](docs/QA.md) and [development checkpoints](PROGRESS.md).

## Phase 3

[Arabic setup guide](docs/تشغيل.md) · [Colab notebook](colab/TypeR.ipynb) · [Compress existing Drive PSDs](colab/CompressPSD.ipynb) · [Development brief](docs/PHASE3-PROMPT.md)

The new run took 176.783 seconds on the same original 12 pages with 128 editable placements and two protected effects. The Studio 0.1.11 host regenerated TextShapeR suggestions at the fitted size on 125 layers. The first recommendation fit on 119 immediately and on six after a reduction. Center runs last. The in-process layer and the reopened PSD must agree in position within 1.5 pixels per axis.

- Add `--wide-dialogue` to compare first-choice TextShapeR layouts at several frame heights after fitting. This is optional. It requires auto fit, auto shape, prefer-native-default-shape and post-fit-shape. Use it when text often stacks into narrow columns in roomy speech balloons. See [layout review](docs/wide-dialogue.md).
- Use `--no-post-fit-shape` to retain the earlier ranking. The final first-choice pass also requires auto shape and prefer-native-default-shape. It runs after harmonization, using the original wording, selected chamber and current font metrics. A bounded retry lowers the trial size by one unit and regenerates suggestions. A recorded review reason identifies an unsafe first shape.
- Use `--no-final-center` to disable the additional host alignment command. Independent chambers and non-dialogue use explicit placements. For single bubbles the host can open the balloon to remove the tail. A failed or unsafe movement is retried at the verified body target.
- Use `--no-source-effects` to keep the original profile policy. Estimation samples pre-cleaning pixels and can transfer a flat fill, a two-stop vertical gradient, a distinct outer stroke or a soft halo. Read appearance and center in each native.json for evidence. Neutral or ambiguous regions use the profile. Flattened scans do not contain original layer settings. Angled and multi-stop gradients, mixed effects and low-contrast halos may require manual review. Studio performs the rendering. The transfer does not create an editable mask from a flattened source.
- To repeat the Phase 2 order, disable all three switches. Current PSD readback still checks positions.
- Use `python -m src.workflow --help` from the project environment for a private indexed library, optional job-specific fonts, chapter folders and 7z. Supply a fresh work directory. The archive is optional and is extracted for per-page hash checks. An archive error is recorded in manifest.json. Use `python -m src.delivery JOB NEW_FOLDER` to package an existing verified job. The upload client uses resumable 8 MiB writes to Drive. It requires a separate desktop OAuth grant. The agent's connector is not available to a standalone bot.
- The Discord client is optional. Install requirements-discord.txt separately. The owner-only /typeset and /status commands work in a single configured guild. Keep the worker on a Linux host where sandboxed Electron works. See [setup](docs/تشغيل.md) for secrets, minimal permissions, safe deployment and the input contract.

## Phase 2 baseline

Native TextShapeR candidate selection and adaptive native fitting are enabled for
bubbles and rectangles. See [controls, execution evidence and comparison tools](docs/phase2.md).
Use the same chapter command below. No additional runtime dependency is required.

## Install on Debian 13 amd64

Use an ordinary user with Python 3.11 or newer. Run these commands from the project root. The system installation option uses sudo for Debian dependencies.

```sh
scripts/install.sh --system
scripts/prepare-typer.sh
TYPER=private/dist/opt/TypeR-Studio/typer-studio
scripts/launch.sh --doctor
scripts/launch.sh --probe "$TYPER"
```

On an unprivileged Debian host with APT, Python venv support, X11 libraries, Xauth, GTK, NSS, Tesseract and Fontconfig, use `scripts/install.sh --local`. This installs Xvfb, Korean OCR data and NanumGothic for testing under .cache. Plain `scripts/install.sh` sets up Python only. The launcher selects local tools when available.

Use TypeR only where authorized. No proprietary application binary is committed here. The preparation script needs GitHub CLI access to the V1 asset, or accepts `scripts/prepare-typer.sh /path/to/TypeR-Studio-amd64.deb`. It verifies the known SHA-256 and extracts locally without running package maintainer scripts. The tested package metadata says 0.1.11. Use a fresh private/dist when changing builds. No GitHub, Codex, ChatGPT or LLM dependency is needed at runtime.

## Run a long chapter with DOCX and a multi-folder export

Use the style IDs in your authorized JSON, one style for each required prefix. The examples below use shell variables for paths and style IDs. The private trial used a multi-folder export with 638 styles. A local staging tool selects exact existing styles, keeps their text properties and finds matching PostScript names. The tool fails if different font files claim the same requested name. Keep your source files in a private folder.

If using a trusted 7z font collection, install the Debian 7zip package and extract the relevant formats into a fresh private folder first. ZIP files and directories of already selected faces work directly with the CLI.

```sh
7z e "$FONT_ARCHIVE" -oprivate/font-library -aou '-ir!*.ttf' '-ir!*.otf' '-ir!*.ttc'
.venv/bin/python -m src.stage "$EXPORT_JSON" private/font-library private/chosen \
  "$NORMAL" "$ITALIC" "$SHOUT" "$NOTE" "$STRESS" "$TITLE"
scripts/launch.sh --typer "$TYPER" --input "$CHAPTER_ZIP" \
  --translation "$DOCX" --profile private/chosen/profile.json \
  --fonts private/chosen/faces --output output --debug --timeout 200 \
  --balloons-only --light-on-dark --outlined-notes --isolate-pages --proof
```

- The parser accepts UTF-8 text and DOCX paragraphs, including split Word runs, `===P1 dn` headers and the `[title]` directive. The default mappings include `$$:` for stress, `CT:` for the C style and `SFX:` for review. Change the marker file for other profiles.
- `--balloons-only` uses local ink and contour geometry on light and dark balloons. Its score measures centering in the detected body. It does not recognize the language or verify the semantic translation. It can find pairs of title lines between centered ornaments on a black card. Rows are ordered by ink height. Use the normal OCR path for mixed page layouts.
- `--light-on-dark` explicitly changes dark-balloon text to white. It retains the profile face, size and scales. `--outlined-notes` tries a single isolated ST note between known balloons. Ambiguous detections require review.
- `--proof` permits partial exports when the matching rules can isolate the unresolved entries. For a single missing region on a page with connected pairs, only assignments shared by all compatible alignments are used. Unsupported display lettering stays untouched. The process returns 3 with proof.zip if any entries remain. Add `--preserve-textures` to exclude textured inpainting candidates. A page with zero proposals blocks the batch.
- `--isolate-pages` starts a fresh renderer per page to limit memory. Native harmonization is per page in this mode. Without this flag the renderer holds all documents for joint harmonization. `--page 3` selects a single source page with its matching script section.
- The local JSON records the original and harmonized size, selected layer size, face, lines, bounds and mask method. The profile is the baseline for shaping and fitting. The bridge preserves a validated fit across the native harmonization pass. JPEG and WebP comparisons use a native PNG decode before any edit. Pixel equality outside proposed regions is a useful check, though it cannot certify details inside them.

## Run a generated chapter

The fixture creates four original synthetic images and nine script entries. Location data is inferred from the images.

```sh
source scripts/env.sh
.venv/bin/python -m tests.make_chapter private/demo
scripts/launch.sh --typer "$TYPER" --studio-defaults \
  --input private/demo/raw.zip --translation private/demo/script.txt \
  --output output --debug --timeout 70
```

**Network and privacy.** By default Tesseract Korean OCR and geometric analysis locate candidate regions locally. TypeR performs mask analysis, cleaning, inpainting, layout, harmonization and export. Add `--temizle` to use the native network detector for text masks. That flag sends page imagery to the service configured by Studio, observed at `temizle.saficizgi.com`. Use it only for authorized content. Provider availability, quotas and account requirements may change. Studio itself can check for updates, so local detection does not guarantee network isolation.

## Run with external styles

Keep licensed assets and outputs private. Substitute your own paths.

```sh
scripts/launch.sh --doctor --input private/chapter.zip \
  --translation private/script.txt --profile private/profile.json --fonts private/fonts.zip

scripts/launch.sh --typer "$TYPER" --input private/chapter.zip \
  --translation private/script.txt --profile private/profile.json \
  --fonts private/fonts.zip --output output --debug --timeout 90
```

- Input can be a PNG, JPEG or WebP, a directory or a ZIP. Files sort naturally. Keep output outside the input directory. Standard editing requires a complete assignment on every page. Empty pages currently require review.
- The doctor checks files, JSON structure, PostScript names, dimensions and script counts. Repeat `--expect-font NAME` for exact font requirements. Editing checks the style schema, uses temporary Fontconfig isolation, loads faces through TypeR and checks each exported PSD in Studio.
- Supported JSON files contain Studio's styles array, unique prefixes, textProps.layerText, one text style run and one paragraph run. The driver passes layer properties and enabled stroke data to Smart Paste. It does not import global settings. Multi-run styles, point-text overrides and dynamic page-width presets are unsupported. Punctuation presets, synthetic styling and stroke fidelity need further verification. The explicit `--studio-defaults` test option cannot be combined with profiles or fonts.
- Use `--markers path.json` to replace config/markers.json. Headers use `Page 1`. Unmarked lines immediately following an entry continue it. Blank lines close an entry. Lines beginning with ## are ignored. A //: continuation inherits the preceding style and requests its own connected body.
- Use `--config path.json` to override detector settings. The provisional `--frame-width` default of 0.76 controls the initial fraction of the inferred body width given to TypeR. Studio handles actual line wrapping and glyph centering. The driver recenters each connected entry in its own body after native harmonization.

## Diagnostics and recovery

Use `--detect-only --input ... --translation ... --output ... --debug` for local diagnostics without Studio. Omit the translation to inspect detection alone. Use `--resume output/job-EXAMPLE` with a trusted prior job to reuse integrity-checked diagnostics. Editing always starts a fresh session. Start fresh after changing OCR models.

Each private job has qa.json and run.log. Successful runs produce chapter.zip. Each edited page has matching.json, overlay.png, native.json, edited.png, editable.psd and a comparison folder with a preview, full-size side-by-side crops and changed-pixel counts. Matching files describe the pre-edit stage. Native records and job QA describe the export. Debug mode adds raw crops. Blue outlines show bodies, green indicates proposals and red means unassigned. Review even successful jobs.

| Exit | Meaning |
| --- | --- |
| 0 | Requested diagnostic or validated export completed |
| 2 | Argument or input validation failure |
| 3 | Unresolved assignments or a detection-only review flag |
| 4 | Runtime, service, renderer, decoding or QA failure |
| 5 | Editing requested without a TypeR executable |

The input limits are 2,000 files, 1 GiB of selected uncompressed data and 60 million pixels per page. Native harmonization keeps chapter documents in memory. Enforce CPU, RAM, disk and wall-clock limits at the server. Keep the debugging port local on a trusted single-user host. Retain sandboxing. Interrupted jobs may have partial files. Accept only an exported job with a verified ZIP.

## Tests and troubleshooting

Run `TEST_TYPER="$TYPER" scripts/test.sh`. Set TEST_ELECTRON to a separate trusted Electron binary to include the generic transport test. Missing prerequisites cause affected tests to skip. The chapter regression test uses local detection. Native network detection was verified separately.

- If kor is unavailable, use the launch script to select local Tesseract data. For missing fonts, inspect exact PostScript variants with the doctor.
- Obtain actual Git LFS objects for pointer files. Directory symlinks, unsafe ZIP paths, encrypted members, rotated EXIF inputs and animations are rejected.
- On startup failure, check package digest, shared libraries, Xauth, virtual display and loopback permissions. Upstream updates may change renderer interfaces.
- Outside lettering is normally preserved. Isolated outlined ST notes are opt-in. OT placement, open outlines and effects over complex art require review. No substitute editing engine runs on failure.

## Private review packages

After rendering, use the job path printed by the launcher and a new private destination.

```sh
.venv/bin/python -m src.pack output/job-EXAMPLE private/review
```

This verifies the PNG hashes, PSD headers and crop inventory, then creates separate layered and QA ZIPs in the destination. The PNG archive stays in the original job. Partial jobs return 3 and use the proof prefix. QA ZIPs contain script text and imagery. Keep them private.

See [the 12-page trial](docs/chapter-proof.md) for measured results and rejection criteria.

### Horizontal Korean lettering with a Studio style folder

This proof mode targets long, single-column chapters. Supply a private Studio
installation, the original Studio export, a directory containing the exact
licensed faces, the original pages, and the translation. The optional
`--folder` argument to the staging command resolves prefixes **inside one
named folder** and rejects missing or ambiguous choices. Use a new staging
directory each time. The first command below uses the Teacher example.

```bash
source scripts/env.sh
.venv/bin/python -m src.stage TypeR_Export.json ./licensed-faces ./staged \
  --folder teacher '"":' '():' '::' '[]:' 'ST:' '$$:' '<>:'
.venv/bin/python main.py --input raw.zip --translation script.docx \
  --markers config/teacher.json --profile staged/profile.json \
  --fonts staged/faces --typer "$TYPER_BIN" --output output \
  --letter-bands 800 --proof --isolate-pages --wide-dialogue \
  --light-on-dark --min-scale .4 --timeout 180
```

The analysis width is a tuning parameter. It should put the ordinary Korean
lettering near 35–45 pixels in height. The raw files and exports retain their
full dimensions. Use a different markers file if your Studio prefixes differ.
The controller measures horizontal rows and outside notes, orders single-column
dialogue, estimates ink colours and passes the original profile and geometry
to Studio. The default automatic effects are estimates from flattened artwork.
Disable with `--no-source-effects`. Coloured keylines and glow radii use
heuristics. The controller uses no LLM or hosted recognition service in this mode.

Studio performs the mask dilation, area classification, cleaning, Smart Paste,
native layout, TextShapeR suggestions, fitting trials, harmonization, final
Center and export. Center uses a supplied local placement from the row
envelope when the native body is unreliable. The rectangular overlay is a
working envelope, not a segmentation of each balloon outline. Page isolation
runs harmonization separately per page. The PSD is re-opened in Studio for
text, face, size, position and supported effect checks. It is not a Photoshop
compatibility test.

Review comparison crops and `matching.json` before publication. This heuristic
can misread artwork, angled lettering, transparent gradients, detached dots
and side-by-side panels even if counts match. Notes are only sought between
two primary entries. An ambiguous gap remains unassigned. Missing primary
groups stop the edit. Partial exports return status 3. The CLI never requires
a list of coordinates. The original detection path remains the default.
