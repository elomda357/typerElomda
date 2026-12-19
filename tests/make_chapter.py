"""Create an original test ZIP. No third-party chapter or translation included."""

from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile
from .synthetic import page, mixed_page, gradient_page


def build(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with ZipFile(folder / "raw.zip", "w") as archive:
        for n, create in enumerate(
            [page, mixed_page, gradient_page, lambda: gradient_page(True)], 1
        ):
            buf = BytesIO()
            create().save(buf, "PNG")
            archive.writestr(f"{n}.png", buf.getvalue())
    (folder / "script.txt").write_text("""Page 1
B: Good to see you!
B: Welcome home.
B: We have so much to do.
//: Let us go.

Page 2
[]: What a beautiful day!
B: See you soon!
B: Here we go.

Page 3
[]: A bright morning.

Page 4
[]: What a day!
""")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
