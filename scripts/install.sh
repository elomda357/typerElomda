#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in
  --system)
    # Run as an ordinary user on a Debian host with sudo.
    sudo apt-get update
    sudo apt-get install -y python3-venv python3-pip xvfb xauth fontconfig tesseract-ocr \
      tesseract-ocr-kor fonts-nanum libgtk-3-0 libnss3 libasound2t64
    ;;
  --local)
    # Debian 13 with X11 libraries, xauth, Python, Fontconfig and Tesseract already present.
    mkdir -p .cache/debian/{packages,lists/partial,local}
    (
      cd .cache/debian/packages
      options=(-o "Dir::State::lists=$PWD/../lists" -o Acquire::Languages=none)
      apt-get "${options[@]}" update
      apt-get "${options[@]}" download xvfb tesseract-ocr-kor fonts-nanum
      for pkg in xvfb_*deb tesseract-ocr-kor_*deb fonts-nanum_*deb; do
        dpkg-deb -x "$pkg" ../local
      done
    )
    ;;
  "") ;;
  *) echo "usage: scripts/install.sh [--system|--local]" >&2; exit 2 ;;
esac
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
scripts/launch.sh --doctor
