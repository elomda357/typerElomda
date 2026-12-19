#!/usr/bin/env bash
# Extract only the authenticated, tested package. No maintainer scripts are run.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
mkdir -p private
deb="${1:-private/TypeR-Studio-amd64.deb}"
if [[ ! -f "$deb" && $# -eq 0 ]]; then
  gh api -H 'Accept: application/octet-stream' repos/elomda357/typerElomda/releases/assets/882341751 > private/typer.part
  deb=private/typer.part
fi
hash=71ee3fcaf59e9da5d12e4d9e41af233fdbc78b9018daf0965336f84c29f29160
[[ "$(sha256sum -- "$deb" | cut -d' ' -f1)" == "$hash" ]] || { echo "Unexpected TypeR package digest" >&2; exit 2; }
if [[ "$deb" == private/typer.part ]]; then
  mv "$deb" private/TypeR-Studio-amd64.deb
  deb=private/TypeR-Studio-amd64.deb
fi
if [[ ! -e private/dist ]]; then
  temp="$(mktemp -d private/unpack-XXXXXXXX)"
  dpkg-deb -x "$deb" "$temp"
  mv -T "$temp" private/dist
fi
exe=private/dist/opt/TypeR-Studio/typer-studio
test -x "$exe"
echo "$exe"
