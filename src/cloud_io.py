"""Separate unauthenticated public inputs from owner-only Google Drive uploads."""

import json
import mimetypes
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit, parse_qs
import requests
from .assets import IMAGES, MAX_BYTES, digest, natural

BASE = "https://www.googleapis.com/drive/v3/files"
SCOPES = ["https://www.googleapis.com/auth/drive.file"]
FOLDER = "application/vnd.google-apps.folder"


def public_ref(url):
    u = urlsplit(url)
    if u.scheme != "https" or u.netloc not in {"drive.google.com", "docs.google.com"}:
        raise ValueError("Supply an HTTPS Google Drive or Docs URL")
    parts = u.path.strip("/").split("/")
    if u.netloc == "docs.google.com" and parts[:2] == ["document", "d"]:
        kind, ident = "doc", parts[2] if len(parts) > 2 else ""
    elif "folders" in parts and u.netloc == "drive.google.com":
        kind, ident = "folder", (parts + [""])[parts.index("folders") + 1]
    elif parts[:2] == ["file", "d"] and u.netloc == "drive.google.com":
        kind, ident = "file", parts[2] if len(parts) > 2 else ""
    else:
        kind, ident = "file", parse_qs(u.query).get("id", [""])[0]
    if not re.fullmatch("[a-zA-Z0-9_-]{10,170}", ident):
        raise ValueError("Invalid Google file ID")
    return kind, ident


def public_get(path, params, stream=False):
    # No owner OAuth token is ever sent to the input endpoint.
    r = requests.get(
        BASE + path,
        params=params,
        headers={"X-Goog-Api-Key": os.environ["DRIVE_PUBLIC_KEY"]},
        timeout=(10, 90),
        stream=stream,
        allow_redirects=False,
    )
    if r.status_code != 200:
        r.close()
        raise ValueError(
            "Google could not open this public link. Check sharing, API key and download limits."
        )
    return r


def save_body(r, path, limit):
    size = 0
    with r, path.open("xb") as out:
        for data in r.iter_content(256 * 1024):
            size += len(data)
            if size > limit:
                raise ValueError("Download exceeds limit")
            out.write(data)
    if not size:
        raise ValueError("Empty input")
    return size


def download(url, base, script=False):
    kind, ident = public_ref(url)
    if kind == "doc":
        if not script:
            raise ValueError("Raw chapter requires a ZIP or folder")
        target = base.with_suffix(".docx")
        r = requests.get(
            "https://docs.google.com/document/d/" + ident + "/export",
            params={"format": "docx"},
            stream=True,
            timeout=60,
        )
        if r.status_code != 200 or "text/html" in r.headers.get("Content-Type", ""):
            r.close()
            raise ValueError("Public document export failed")
        save_body(r, target, 16 << 20)
        return target
    limit = 16 << 20 if script else MAX_BYTES
    if kind == "folder":
        if script:
            raise ValueError("Use a single translation file")
        base.mkdir()
        token = None
        images = []
        for _ in range(10):
            page = public_get(
                "",
                {
                    "q": f"'{ident}' in parents and trashed=false",
                    "fields": "nextPageToken,files(id,name,mimeType,size)",
                    "pageSize": 100,
                    "pageToken": token,
                },
            ).json()
            for entry in page["files"]:
                if entry["mimeType"] == FOLDER:
                    raise ValueError("Use a flat page folder")
                if Path(entry["name"]).suffix.lower() in IMAGES:
                    images.append(entry)
            token = page.get("nextPageToken")
            if not token:
                break
        if (
            token
            or not 0 < len(images) <= 200
            or len({f["name"].casefold() for f in images}) != len(images)
        ):
            raise ValueError("Expected 1–200 uniquely named pages")
        for n, entry in enumerate(sorted(images, key=lambda f: natural(f["name"])), 1):
            path = base / (f"{n:04}" + Path(entry["name"]).suffix.lower())
            limit -= save_body(
                public_get("/" + entry["id"], {"alt": "media"}, True), path, limit
            )
        return base
    meta = public_get("/" + ident, {"fields": "name,size,mimeType"}).json()
    ext = Path(meta["name"]).suffix.lower()
    if ext not in ({".txt", ".docx"} if script else {".zip"}):
        raise ValueError("Wrong linked file type")
    path = base.with_suffix(ext)
    save_body(public_get("/" + ident, {"alt": "media"}, True), path, limit)
    return path


def authorize(client, dest):
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(client), SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)
    with dest.open("x") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(creds.to_json())


def session(token):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession

    return AuthorizedSession(Credentials.from_authorized_user_file(str(token), SCOPES))


def folder(http, name, parent=None):
    data = {"name": name, "mimeType": FOLDER}
    if parent:
        data["parents"] = [parent]
    r = http.post(
        BASE, json=data, params={"fields": "id,webViewLink,shared"}, timeout=45
    )
    r.raise_for_status()
    result = r.json()
    if result.get("shared", True):
        raise ValueError("Expected private Drive folder")
    return result


def upload(http, path, parent):
    total = path.stat().st_size
    r = http.post(
        "https://www.googleapis.com/upload/drive/v3/files",
        params={"uploadType": "resumable", "fields": "id"},
        json={"name": path.name, "parents": [parent]},
        headers={
            "X-Upload-Content-Length": str(total),
            "X-Upload-Content-Type": mimetypes.guess_type(path.name)[0]
            or "application/octet-stream",
        },
        timeout=45,
    )
    r.raise_for_status()
    url = r.headers["Location"]
    if urlsplit(url).scheme != "https" or urlsplit(url).netloc != "www.googleapis.com":
        raise ValueError("Unexpected Drive endpoint")
    offset = errors = 0
    probe = False
    with path.open("rb") as f:
        while True:
            f.seek(offset)
            data = b"" if probe else f.read(8 << 20)
            header = "*" if probe else f"{offset}-{offset + len(data) - 1}"
            try:
                reply = http.put(
                    url,
                    data=data,
                    headers={"Content-Range": f"bytes {header}/{total}"},
                    timeout=120,
                    allow_redirects=False,
                )
                if reply.status_code in (200, 201):
                    break
                if reply.status_code == 308:
                    new = (
                        int(reply.headers["Range"].split("-")[-1]) + 1
                        if "Range" in reply.headers
                        else 0
                    )
                    if new < offset or new >= total:
                        raise ValueError("Invalid Drive offset")
                    if new == offset and not probe:
                        raise requests.Timeout()
                    if new > offset:
                        errors = 0
                    offset = new
                    probe = False
                    continue
                if reply.status_code in (429, 500, 502, 503, 504):
                    raise requests.Timeout()
                raise ValueError("Drive rejected upload")
            except (requests.Timeout, requests.ConnectionError):
                errors += 1
                if errors > 4:
                    raise
                probe = True
                time.sleep(2**errors)
    meta = http.get(
        BASE + "/" + reply.json()["id"],
        params={"fields": "name,parents,size,sha256Checksum,shared,webViewLink"},
        timeout=45,
    )
    meta.raise_for_status()
    m = meta.json()
    if (
        m["name"] != path.name
        or parent not in m["parents"]
        or int(m["size"]) != total
        or m["shared"]
        or m["sha256Checksum"] != digest(path)
    ):
        raise ValueError("Drive verification failed")
    return m["webViewLink"]


def publish(http, root, title):
    manifest = json.loads((root / "manifest.json").read_text())
    paths = [root / "manifest.json"]
    for rel, sha in manifest["sha256"].items():
        p = root / rel
        if (
            not p.resolve().is_relative_to(root.resolve())
            or p.is_symlink()
            or digest(p) != sha
        ):
            raise ValueError("Invalid local delivery")
        paths.append(p)
    parent = folder(http, title)
    subs = {k: folder(http, k, parent["id"])["id"] for k in ["PNG", "PSD", "QA"]}
    for p in paths:
        upload(http, p, subs[p.parent.name] if p.parent != root else parent["id"])
    return parent["webViewLink"]


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--client", type=Path, required=True)
    p.add_argument("--token", type=Path, required=True)
    a = p.parse_args()
    authorize(a.client, a.token)
