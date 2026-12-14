"""Generate disposable OCR inputs. No TypeR or licensed chapter assets involved."""

import os
from PIL import Image, ImageDraw, ImageFont


def page():
    font = ImageFont.truetype(os.environ["TEST_KOREAN_FONT"], 32)
    image = Image.new("RGB", (720, 2640), "#899dc2")
    draw = ImageDraw.Draw(image)
    for x, y, text in [
        (515, 145, "안녕하세요"),
        (180, 180, "반갑습니다"),
        (370, 1920, "좋은 아침"),
        (375, 2110, "감사합니다"),
    ]:
        draw.ellipse(
            (x - 145, y - 100, x + 145, y + 100), fill="white", outline="black", width=3
        )
    draw.ellipse((228, 1823, 512, 2017), fill="white")
    for x, y, text in [
        (515, 145, "안녕하세요"),
        (180, 180, "반갑습니다"),
        (370, 1920, "좋은 아침"),
        (375, 2110, "감사합니다"),
    ]:
        draw.text((x, y), text, font=font, fill="black", anchor="mm")
    draw.text((480, 850), "두근두근", font=font, fill="black", anchor="mm")
    return image
