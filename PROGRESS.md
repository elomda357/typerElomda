# Engineering checkpoints

## 2026-12-14 · Repository and Linux preflight

- Authenticated clone was empty. GitHub contents returned 404, refs returned 409, no branches, commits, tags, LFS objects or releases were available. V1 returned 404. No previous implementation was found.
- The repository is public. Keep application, artwork, fonts, scripts and local outputs outside version control. An empty baseline allows review on a dedicated branch.
- Debian 13 amd64, cgroup quota 2 CPUs and 8 GiB, about 7.5 GiB free initially. No GPU device observed. No shell CPU time limit reported. Session lifetime unknown.
- Python 3.12, Node 24, Tesseract 5.5 and Fontconfig available. Downloaded Xvfb, Korean Tesseract data and Nanum fonts through Debian into a user workspace. Local sockets require approval in this Cloud environment.
- Native TypeR work and visual acceptance are blocked on the actual package, original profile, licensed fonts and raw chapter. No sample export or native results yet.

To resume, check the authorized repository with `git fetch origin --tags`, `git lfs pull` and `gh release list`. Verify assets and licensing before launching the application.
