"""Select a set of existing Studio styles by ID and stage just their local faces."""

from argparse import ArgumentParser
import json
from pathlib import Path
import shutil
import subprocess
from .assets import FONTS, check, digest, profile_data


def folder_styles(document, folder, prefixes):
    folders = [f for f in document["folders"] if f.get("name") == folder]
    if len(folders) != 1 or not folders[0].get("id"):
        raise ValueError("expected one Studio folder named " + folder)
    local = [s for s in document["styles"] if s.get("folder") == folders[0]["id"]]
    ids = set()
    for prefix in prefixes:
        matches = [s for s in local if prefix in s.get("prefixes", [])]
        if len(matches) != 1:
            raise ValueError(f"expected exactly one style in {folder} for {prefix}")
        ids.add(matches[0]["id"])
    return sorted(ids)


def select(profile, directory, ids, output):
    document = profile_data(profile)
    if not isinstance(document, dict) or not isinstance(document.get("styles"), list):
        raise ValueError("expected a Studio style export")
    styles = [s for s in document["styles"] if s.get("id") in ids]
    if len(styles) != len(set(ids)) or {s["id"] for s in styles} != set(ids):
        raise ValueError("missing or ambiguous style ID")
    document["styles"] = styles
    wanted = {
        run["textStyle"]["fontPostScriptName"]
        for s in styles
        for run in s["textProps"]["layerText"]["textStyleRange"]
    }
    paths = sorted(
        p
        for p in directory.rglob("*")
        if not p.is_symlink() and p.is_file() and p.suffix.lower() in FONTS
    )
    found = {}
    for start in range(0, len(paths), 64):
        batch = paths[start : start + 64]
        if any(any(c in str(p) for c in "\n\r\t") for p in batch):
            raise ValueError("font filenames must not contain tabs or newlines")
        allowed = {p.resolve() for p in batch}
        result = subprocess.run(
            ["fc-scan", "--format", "%{postscriptname}\\t%{file}\\n", *sorted(allowed)],
            text=True,
            capture_output=True,
            timeout=60,
        )
        for line in result.stdout.splitlines():
            name, _, location = line.partition("\t")
            if name not in wanted:
                continue
            path = Path(location)
            if path not in allowed:
                raise ValueError("unexpected font location")
            if name in found and digest(found[name]) != digest(path):
                raise ValueError("different files claim the same face " + name)
            found[name] = check(path)
    if missing := wanted - found.keys():
        raise ValueError("missing faces " + ", ".join(sorted(missing)))
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    faces = output / "faces"
    faces.mkdir()
    for i, p in enumerate(sorted(set(found.values()))):
        shutil.copyfile(p, faces / f"{i:04}{p.suffix}")
    (output / "profile.json").write_text(
        json.dumps(document, ensure_ascii=False), encoding="utf-8"
    )
    return sorted(found)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("font_directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("ids", nargs="+")
    parser.add_argument(
        "--folder", help="Use exact prefixes as ids within this Studio folder"
    )
    args = parser.parse_args()
    try:
        if args.folder:
            args.ids = folder_styles(profile_data(args.profile), args.folder, args.ids)
        print(
            json.dumps(select(args.profile, args.font_directory, args.ids, args.output))
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        parser.error(str(error))
