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


def gradient_page(textured=False):
    im = Image.new("RGB", (640, 540), "#69827d")
    draw = ImageDraw.Draw(im)
    draw.rectangle((32, 30, 608, 508), fill="black")
    for x in range(36, 605):
        draw.line((x, 34, x, 504), fill=(150 + x // 6, 180 + x // 9, 255 - x // 6))
    if textured:
        draw.rectangle((36, 34, 604, 504), fill=(215, 215, 238))
        for y in range(110, 420, 14):
            draw.line((82, y, 554, y), fill=(187, 187, 210), width=6)
    draw.text(
        (315, 265),
        "좋은 아침입니다",
        font=ImageFont.truetype(os.environ["TEST_KOREAN_FONT"], 42),
        fill="black",
        anchor="mm",
    )
    return im
