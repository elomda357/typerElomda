"""Split an ordered PNG or PSD chapter ZIP into standalone page groups."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED


def group(archive, pages):
    if pages < 1:
        raise ValueError("positive page count required")
    with ZipFile(archive) as source:
        members = source.namelist()
        suffix = Path(members[0]).suffix if members else ""
        if suffix not in (".png", ".psd") or members != [
            f"{i:04}{suffix}" for i in range(1, len(members) + 1)
        ]:
            raise ValueError("expected a numbered page ZIP in reading order")
        codec = ZIP_DEFLATED if suffix == ".psd" else ZIP_STORED
        for i in range(0, len(members), pages):
            names = members[i : i + pages]
            path = archive.with_name(
                f"{archive.stem}-{i + 1:02}-{i + len(names):02}.zip"
            )
            digests = {}
            with ZipFile(path, "x", codec) as z:
                for name in names:
                    data = source.read(name)
                    digests[name] = hashlib.sha256(data).digest()
                    z.writestr(name, data)
            with ZipFile(path) as check:
                if check.namelist() != names or any(
                    hashlib.sha256(check.read(name)).digest() != digests[name]
                    for name in names
                ):
                    raise ValueError(f"verification failed for {path.name}")
            yield path


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("pages", type=int)
    a = p.parse_args()
    for path in group(a.archive, a.pages):
        print(path, path.stat().st_size, flush=True)
