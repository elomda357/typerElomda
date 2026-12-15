# TypeR Studio automation on Linux

This CLI drives the original TypeR Studio desktop application under Xvfb. It matches English entries to Korean text regions, cleans only matched areas and exports full-resolution PNGs, an ordered ZIP and layered PSDs. **Tested on synthetic chapters only.** Real manhwa quality and the intended typography profile still need validation. See [QA](docs/QA.md) and [development checkpoints](PROGRESS.md).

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

- Input can be a PNG, JPEG or WebP, a directory or a ZIP. Files sort naturally. Keep output outside the input directory. Editing requires a complete assignment on every page. Empty pages currently require review.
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
- Outside lettering is preserved and flagged. ST and OT placement, complex layouts, open outlines and real artwork remain unverified. No substitute editing engine runs on failure.
