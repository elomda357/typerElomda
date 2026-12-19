# Source from project root. Keep dependencies scoped to the job.
base="$PWD/.cache/debian/local/usr"
if [[ -x "$base/bin/Xvfb" ]]; then
    export PATH="$base/bin:$PATH"
    export TESSDATA_PREFIX="$base/share/tesseract-ocr/5/tessdata"
    export TEST_KOREAN_FONT="$base/share/fonts/truetype/nanum/NanumGothic.ttf"
elif [[ -f /usr/share/fonts/truetype/nanum/NanumGothic.ttf ]]; then
    export TEST_KOREAN_FONT="${TEST_KOREAN_FONT:-/usr/share/fonts/truetype/nanum/NanumGothic.ttf}"
fi
