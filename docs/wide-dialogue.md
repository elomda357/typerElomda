# Reviewing dialogue shape in TypeR

Use the same command and licensed inputs as a normal run, adding `--wide-dialogue` for the second export. Use separate output directories. The switch leaves default jobs unchanged. No reference artwork is needed at runtime.

## What changed

The initial post-fit recommendation sometimes created a narrow block. Retrying at a smaller size could make this worse. Other short lines kept their original size despite a generous margin. Absolute letter sizes from a different chapter are a poor target when its balloon dimensions and translation lengths differ.

For each isolated, untextured speech balloon with a verified post-fit first choice, the optional pass requests Studio's first suggestion for up to four heights (100%, 78%, 58%, 40%) at the same width. These are alternative suggestion inputs only. Studio measures the actual point-text candidate against the original contour and margin. The search uses up to seven size trials per height and preserves the baseline if the score does not improve. The lower bound keeps at least 91% of the baseline size and respects the configured minimum. The score rewards readability, usable width, balanced line lengths and free vertical space. The targets are heuristics, not a requirement that every balloon reach a particular ratio.

The host still computes line breaks, letter metrics, rendering and final center. Connected bodies, non-dialogue, textured regions and unresolved first choices keep their existing handling. Scripts, masks and artwork are independent of this option. A partial proof remains partial.

## How to check a run

- Inspect `fit.wideDialogue` in each page's `native.json` for initial lines, starting size, count of probes and selected height. The ordinary `fit.attempts` records the initial first-choice pass. The winning candidate and final clearance appear in `fit.candidates` and `fit.finalSlack`.
- Compare word order, names, breaks, margins and punctuation on identical source crops. Check for a very short final line and for unnecessary shrinkage on dense dialogue. Use the same image decoder, profile, detector and page order across the comparison.
- Use `src.review.compare` for fresh exports. It verifies matching, font settings, wording, PSD structure, dimensions, final fit, and changes outside the masks' containing bodies. It exports paired crops for human review.
- For style references from another work, compare distributions of ink width and height relative to each interior. Do not treat the reference as aligned ground truth. Screen out decorative art, unusual masks and connected bodies when measuring independent bubbles. Keep exact same-script comparisons separate.
- Run `python -m unittest discover -s . -v` with `TEST_TYPER`, `TEST_ELECTRON` and `TEST_KOREAN_FONT` set to the appropriate local paths. The integration test checks bounded native selection, wording, physical clearance and exclusion of connected dialogue.
