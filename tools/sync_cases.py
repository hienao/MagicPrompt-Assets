"""One foreground run for Orca. Requires Python 3.9+ and Pillow with WebP."""
import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.request
import urllib.error
from PIL import Image, ImageOps

REPO = "freestylefly/awesome-gpt-image-2"
HOME = f"https://github.com/{REPO}"
TREE = f"https://api.github.com/repos/{REPO}/git/trees/main?recursive=1"
RAW = f"https://raw.githubusercontent.com/{REPO}"
CACHE = Path.home() / "Library/Application Support/MagicPrompt/awesome-gpt-image-2"
MB = 1024 * 1024
RIGHTS = {
    "repository": HOME, "license": HOME + "/blob/main/LICENSE",
    "notice": HOME + "/blob/main/docs/disclaimer.md",
    "usage": "Repository MIT. Third-party prompts and images retain original rights. "
             "Private study only. Verify source terms before reuse. Images resized to WebP."
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def check(condition, message="invalid upstream data"):
    if not condition:
        raise ValueError(message)


def fetch(url, limit):
    for attempt in range(3):
        try:
            return request_once(url, limit)
        except urllib.error.HTTPError:
            raise
        except OSError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def request_once(url, limit):
    request = urllib.request.Request(url, headers={"User-Agent": "MagicPrompt/1.1"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=20) as response:
        check(response.status == 200 and response.url == url)
        data = response.read(limit + 1)
        check(0 < len(data) <= limit, "response too large or empty")
        return data


def atomic(file, data):
    temp = file.with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(file)


def blob(data, info):
    check(len(data) == info["size"])
    check(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == info["sha"],
          "Git blob mismatch")
    return data


def cases(doc, tree):
    rows = doc["cases"]
    check(doc["repository"] == HOME and 0 < len(rows) == doc["totalCases"] <= 1500)
    result = {}
    for item in rows:
        n = item["id"]
        check(type(n) is int and 0 < n <= 9999999 and n not in result)
        for field, limit in (("title", 200), ("prompt", 16000), ("sourceLabel", 200),
                             ("category", 100)):
            value = item[field]
            check(isinstance(value, str) and value.strip() and len(value) <= limit and "\0" not in value)
        check(re.fullmatch(rf"/images/case{n}\.(jpg|jpeg|png|webp)", item["image"]))
        check(item["githubUrl"] in [f"{HOME}/blob/main/docs/gallery-part-{p}.md#case-{n}" for p in (1, 2)])
        check(item["sourceUrl"] == "" or re.fullmatch(
            r"https://(x\.com|github\.com|opennana\.com)/[A-Za-z0-9_./-]{1,400}", item["sourceUrl"]))
        image = tree["data" + item["image"]]
        check(0 < image["size"] <= 6 * MB and re.fullmatch("[0-9a-f]{40}", image["sha"]))
        result[n] = {k: item[k] for k in (
            "id", "title", "category", "prompt", "sourceLabel", "sourceUrl", "githubUrl", "image"
        )} | {"blob": image["sha"], "preview": image["sha"] + ".webp"}
    return result


def thumbnail(data):
    out = io.BytesIO()
    with Image.open(io.BytesIO(data), formats=("JPEG", "WEBP", "PNG")) as im:
        check(max(im.size) <= 8192 and im.width * im.height <= 32000000 and getattr(im, "n_frames", 1) == 1)
        im.thumbnail((480, 480))
        ImageOps.exif_transpose(im).convert("RGB").save(out, "WEBP", quality=78)
    check(0 < out.tell() <= 160 * 1024)
    return out.getvalue()


def sync(limit, backfill):
    index = CACHE / "index.json"
    old = json.loads(index.read_bytes()) if index.exists() else {"cases": []}
    saved = {row["id"]: row for row in old["cases"]}
    doc = json.loads(fetch(TREE, 2 * MB))
    revision = doc["sha"]
    check(doc["truncated"] is False and re.fullmatch("[a-f0-9]{40}", revision))
    tree = {o["path"]: o for o in doc["tree"] if o["type"] == "blob" and o["mode"] == "100644"}

    def read(path):
        return blob(fetch(f"{RAW}/{revision}/{path}", tree[path]["size"]), tree[path])

    info = tree["data/cases.json"]
    check(0 < info["size"] <= 4 * MB)
    source = CACHE / "cases.json"
    if source.is_file() and source.stat().st_size == info["size"]:
        try:
            raw = blob(source.read_bytes(), info)
        except ValueError:
            raw = read("data/cases.json")
    else:
        raw = read("data/cases.json")
    rows = cases(json.loads(raw), tree)
    ids = sorted(rows, reverse=True)
    floor = old.get("floor", ids[:limit][-1])
    atomic(source, raw)
    atomic(CACHE / "blobs.json", json.dumps({n: row["blob"] for n, row in rows.items()}).encode())
    downloaded = changed = errors = used = attempts = 0
    for n in ids:
        row = rows[n]
        if n < floor and not backfill and n not in saved:
            continue
        preview = CACHE / row["preview"]
        existing = saved.get(n, {})
        valid = (preview.is_file() and preview.stat().st_size <= 160 * 1024 and
                 hashlib.sha256(preview.read_bytes()).hexdigest() == existing.get("digest"))
        if not valid:
            path = "data" + row["image"]
            if attempts >= limit or used + tree[path]["size"] > 12 * MB:
                break
            used += tree[path]["size"]
            attempts += 1
            time.sleep(0.25)
            try:
                atomic(preview, thumbnail(read(path)))
                downloaded += 1
            except Exception as error:
                errors += 1
                print(f"case {n}: {error}", file=sys.stderr)
                if errors >= 3:
                    break
                continue
        row["digest"] = hashlib.sha256(preview.read_bytes()).hexdigest()
        if existing != row:
            saved[n] = row
            changed += 1
        floor = min(floor, n)
    records = [saved[n] for n in ids if n in saved]
    check(records, "no verified pairs, rerun to retry")
    state = dict(RIGHTS, revision=revision, floor=floor, cases=records)
    atomic(index, json.dumps(state, ensure_ascii=False, indent=2).encode())
    keep = {r["preview"] for r in records}
    for file in CACHE.glob("*.webp"):
        if file.name not in keep and re.fullmatch(r"[a-f0-9]{40}\.webp", file.name):
            file.unlink()
    print(json.dumps(dict(revision=revision, total=len(rows), latest=ids[0],
                          cached=len(records), changed=changed, downloaded=downloaded,
                          errors=errors, cache=str(CACHE)), ensure_ascii=False))
    return int(errors > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, choices=range(1, 13), default=8)
    parser.add_argument("--backfill", action="store_true", help="also fetch one batch of older images")
    args = parser.parse_args()
    os.umask(0o077)
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    check(not CACHE.is_symlink() and not CACHE.stat().st_mode & 0o077, "cache must be private")
    try:
        with (CACHE / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            sys.exit(sync(args.limit, args.backfill))
    except Exception as error:
        sys.exit(f"Sync incomplete, retry the same command: {error}")
