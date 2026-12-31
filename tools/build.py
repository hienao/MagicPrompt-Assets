"""Build deterministic releases using only explicitly approved, local material."""
import argparse
import hashlib
import io
import json
import re
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def check(ok, description):
    if not ok:
        raise ValueError(description)


def dump(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def atomic(file, data):
    file.parent.mkdir(exist_ok=True)
    tmp = file.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(file)


def enforce_rights(x):
    ident, source = x['id'], x["source"]
    check(x['author'] == "MagicPrompt", ident)
    if x["license"] == "CC0-1.0":
        check(re.fullmatch(r"cm[0-9]+", ident) and "CC0" in x["credit"] and
              re.fullmatch(r"https://clevelandart\.org/art/[a-zA-Z0-9.-]+", source), ident)
    else:
        check(x["license"] == x["imageAuthor"] == "MagicPrompt", ident)
        check((re.fullmatch(r"mp[0-9]+", ident) and source == "https://github.com/hienao/MagicPrompt")
              or (ident.startswith("evo-") and "原创" in x["credit"] and
                  source == "https://evolink.ai/zh/gpt-image-2-prompts/" + ident[4:]), ident)


def build(verify=False):
    rows = json.loads((ROOT / "approved.json").read_bytes())
    check(0 < len(rows) <= 1500, "size")
    pending = {}
    sources = set()
    for x in rows:
        ident = x["id"]
        check(re.fullmatch("[a-z0-9_-]{1,64}", ident), ident)
        for field in ("title", "prompt", "note", "credit", "category", "imageAuthor"):
            check(isinstance(x[field], str) and 0 < len(x[field].strip()) <=
                  (16000 if field == "prompt" else 512), ident)
        check(type(x["ref"]) is bool and 0.25 <= x["ratio"] <= 4 and x["tags"], ident)
        enforce_rights(x)
        # Project-wide homepages are not item permalinks.
        if not ident.startswith("mp"):
            check(x["source"] not in sources, "duplicate source")
            sources.add(x["source"])
        path = f"previews/{ident}.webp"
        content = (ROOT / path).read_bytes()
        check(len(content) <= 1048576, ident)
        with Image.open(io.BytesIO(content), formats=("WEBP",)) as im:
            check(max(im.size) <= 2048 and im.n_frames == 1 and not im.info.get("exif"), ident)
            check(abs(im.width / im.height - x["ratio"]) < 0.005, ident)
            im.load()
            im.thumbnail((240, 240))
            stream = io.BytesIO()
            im.save(stream, "WEBP", quality=79, method=5)
        small = stream.getvalue()
        check(len(small) <= 65536, ident)
        thumb = f"thumbs/{ident}.webp"
        pending[ROOT / thumb] = small
        x.update(thumb=thumb, preview=path, thumbHash=digest(small), previewHash=digest(content))
    for field in ("id", "prompt", "thumbHash", "previewHash"):
        check(len({''.join(x[field].lower().split()) for x in rows}) == len(rows), "duplicate " + field)
    index = ROOT / "index.json"
    previous = json.loads(index.read_bytes()) if index.exists() else {"version": 0}
    manifest = dump({"items": rows})
    check(len(manifest) <= 2097152, "catalog too large")
    sha = digest(manifest)
    version = previous["version"] + int(sha != previous.get("sha256"))
    pending[ROOT / "catalog.json"] = manifest
    pending[index] = dump(dict(schema=1, version=version, count=len(rows), catalog="catalog.json", sha256=sha))
    updates = [f for f, data in pending.items() if not f.is_file() or f.read_bytes() != data]
    check(not verify or not updates, "generated files out of date, rebuild before publishing")
    for file in updates:
        atomic(file, pending[file])
    print(f"version={version} public={len(rows)} checked_images={2 * len(rows)} changed_files={len(updates)}")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--daily", action="store_true", help="private upstream collection and public build")
    args = parser.parse_args()
    if args.daily:
        import subprocess
        import sys
        sync = subprocess.run([sys.executable, str(ROOT / "tools/sync_cases.py")])
    approved = build(args.check)
    if args.daily:
        from sync_cases import CACHE
        if sync.returncode:
            sys.exit(sync.returncode)
        # No auto-approval by repository license. Cross-check normalized text,
        # item links and original Git blob IDs without downloading bulk images.
        private = json.loads((CACHE / "cases.json").read_bytes())["cases"]
        def key(x):
            return "".join(x["prompt"].lower().split())
        texts = {key(x) for x in approved}
        links = {x["source"] for x in approved}
        blobs = json.loads((CACHE / "blobs.json").read_bytes())
        images = set()
        for row in approved:
            data = (ROOT / row["preview"]).read_bytes()
            images.add(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest())
        seen = set()
        for row in private:
            image = blobs[str(row["id"])]
            if image in images or key(row) in texts or (row["sourceUrl"] and row["sourceUrl"] in links):
                continue
            images.add(image)
            texts.add(key(row))
            links.add(row["sourceUrl"])
            seen.add(row["id"])
        print(f"upstream={len(private)} pending_rights={len(seen)} duplicate={len(private)-len(seen)} auto_published=0")
