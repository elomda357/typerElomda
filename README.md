# TypeR Studio automation for Linux

**Partial implementation.** The CLI runs local Korean detection, translation matching diagnostics, asset checks and a read-only Electron probe. It cannot yet edit or export a chapter. The upstream repository contained no TypeR package, original raw pages, profile or fonts at the last check. See [progress](PROGRESS.md) and [test evidence](docs/QA.md).

## Install

Use Debian 13 amd64 with Python 3.11 or newer. Run from this directory as an ordinary user. The system installer uses sudo to install Debian dependencies.

```sh
scripts/install.sh --system
scripts/launch.sh --doctor
scripts/test.sh
```

On an unprivileged Debian 13 host with Python venv support, APT, GTK, NSS, X11 libraries, Xauth, Fontconfig and Tesseract already installed, use `scripts/install.sh --local`. This downloads Xvfb, Korean OCR data and a test font into the ignored .cache directory. The launch and test scripts set their paths. Plain `scripts/install.sh` only installs the pinned Python requirements into .venv and checks dependencies.

The test font is only for generated Korean images. Tests using Korean OCR need `TEST_KOREAN_FONT` pointing to NanumGothic.ttf if it isn't in the default location. To exercise CDP, set `TEST_ELECTRON` to a trusted standalone Electron binary before running the tests. The integration tests skip when prerequisites are absent. The probe test opens the window in tests/electron. No external LLM, bot or API is used by the detection CLI.

## Inputs and inspection

Keep licensed assets in a private directory outside version control. Supply an original package and valid license before investigating automation support. Example paths below are placeholders. The original binary is never installed by these scripts.

```sh
scripts/launch.sh --doctor --deb private/TypeR-Studio-amd64.deb \
  --input private/01.zip --translation private/sample.txt \
  --profile private/profile.json --fonts private/fonts.zip
```

The doctor reports package metadata, candidate entry points, hashes, page sizes, script counts and PostScript names. Repeat `--expect-font NAME` to fail on missing exact variants. The profile check only verifies nonempty JSON and records the original hash. It does not validate settings against a TypeR schema. Fontconfig inventory cannot establish renderer font use.

When permitted by the application license, launch a trusted installed executable with `scripts/launch.sh --probe /path/to/executable --fonts private/fonts.zip --timeout 30`. It starts an isolated Xvfb display, supplies a temporary Fontconfig directory and connects to one local page via the application's ephemeral DevTools port. Run in a trusted single-user environment. The bridge requires support for a private user-data directory and a file, app or typer renderer URL scheme. It reads window property descriptors and counts canvas elements. A missing property tells us nothing about functions scoped inside modules. The probe makes no editor calls. Never disable sandboxing or expose DevTools over the network.

## Detect and inspect

```sh
scripts/launch.sh --detect-only --input private/01.zip \
  --translation private/sample.txt --output output --debug
```

Input may be a single PNG, JPEG or WebP, a directory or a ZIP. Files are sorted naturally, with script pages numbered from one. Output must be outside the input directory. Omit the translation to inspect detection alone. Use `--resume output/job-EXAMPLE` with a trusted previous job to reuse completed diagnostics when source, entries, detector settings, debug mode and file hashes agree. Start fresh after changing OCR models or libraries.

Each private job includes run.log and qa.json. Each page has matching.json with original pixel coordinates, provisional matches, review issues and OCR evidence, plus overlay.png. Blue traces an inferred body. Green labels show proposals and red labels indicate unassigned regions. Debug mode adds full-size **raw** body crops. These files may contain licensed material. Keep them private.

`config/markers.json` maps markers to a category and profile prefix. Use `--markers path.json` to replace it. Page headers use `Page 1`. Unmarked lines directly following an entry continue that entry. Blank lines close it. Lines beginning with ## are ignored. A //: continuation inherits the previous style on its page and gets its own entry. The supplied translation is kept separately from public source history.

`--config path.json` overrides selected settings in config/detection.json. Detection analyzes overlapping tiles, groups OCR lines by inferred contour and separates narrow connections using interior distances. A second local contrast pass seeks lettering over artwork. All image operations serve detection, synthetic testing or QA. Reading order is row-based, left to right, then down. Assignment requires compatible counts, confidence, category and continuation relationships. Ambiguity can withhold all proposals on a page. Outside text remains unresolved. OCR confidence measures recognition, not translation correctness.

| Exit | Meaning |
| --- | --- |
| 0 | Requested diagnostic completed |
| 2 | Invalid arguments or input validation failure |
| 3 | Detection completed with unresolved script or region issues |
| 4 | Runtime, decoding, dependency or probe failure |
| 5 | Editing requested but the native driver is unavailable |

The full command accepts `--input`, `--translation`, `--profile`, `--fonts` and `--output` without `--detect-only`. It currently stops after diagnostics with status 5 for valid inputs. No substitute cleaning, text rendering, resizing or typesetting is performed.

## Limits and troubleshooting

- Keep jobs below 2,000 files, 1 GiB of selected uncompressed data and 60 million pixels per page. Animated images and EXIF rotations are rejected. Cap CPU, RAM, job duration and disk usage at the worker level. Per-call OCR timeouts and per-tile candidate limits are configurable. Use a new job after cancellation.
- A missing kor entry means the Korean trained data is unavailable. Run the doctor using the launch script to include local settings. Font inspection requires fc-scan.
- Resolve any Git LFS pointers through authorized Git LFS access. Validate ZIP integrity and filenames. Directory symlinks, encrypted ZIPs and traversal paths are rejected.
- If Electron startup fails, check installed dependencies, Xvfb and Xauth, local socket privileges and supported launch switches. A multi-window application needs explicit target selection work. Do not bypass access controls.
- The detector can miss small text, open contours, very long bodies, low contrast text, punctuation and artwork-dependent arrangements. It can misread decorative text or a panel frame. No automatic editing decision should be based solely on these proposals. See [remaining integration work](docs/QA.md).
