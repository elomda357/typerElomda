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


def mixed_page():
    im = Image.new("RGB", (600, 1100), "#5686a1")
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(os.environ["TEST_KOREAN_FONT"], 32)
    d.rectangle((10, 10, 430, 155), "#ffdc9f", outline="black", width=4)
    d.text((220, 80), "오늘은 날씨가 좋아요", font=font, fill="black", anchor="mm")
    d.ellipse((390, 220, 560, 650), fill="white", outline="black", width=3)
    for i, ch in enumerate("안녕하세요"):
        d.text((475, 340 + 40 * i), ch, font=font, fill="black", anchor="mm")
    d.ellipse((70, 760, 450, 1040), fill="#363265", outline="black", width=3)
    d.text((250, 890), "반갑습니다", font=font, fill="white", anchor="mm")
    return im
