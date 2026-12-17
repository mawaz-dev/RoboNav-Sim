"""Audit local guide links and committed media in the extracted release."""
import argparse
import csv
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

from PIL import Image

LINK = re.compile(r"!?\[[^\]\n]+\]\(([^)\s]+)\)")
SUPPORTED_MEDIA = {".png", ".mp4", ".json", ".csv"}


def audit(root):
    root = Path(root).resolve()
    links = 0
    for source in [root / "README.md", *sorted((root / "docs").rglob("*.md"))]:
        for raw in LINK.findall(source.read_text(encoding="utf-8")):
            url = urlsplit(raw)
            if url.scheme or url.netloc or not url.path:
                continue
            path = (source.parent / unquote(url.path)).resolve()
            if not path.is_relative_to(root) or not path.exists():
                raise ValueError(f"Broken or escaping documentation link: {source}: {raw}")
            links += 1
    counts = {suffix[1:]: 0 for suffix in sorted(SUPPORTED_MEDIA)}
    paths = sorted((root / "docs/media").iterdir())
    if not paths:
        raise ValueError("Missing documentation media")
    for path in paths:
        suffix = path.suffix.lower()
        if not path.is_file() or suffix not in SUPPORTED_MEDIA:
            raise ValueError(f"Unsupported media: {path}")
        if suffix == ".png":
            with Image.open(path) as image:
                if image.format != "PNG":
                    raise ValueError(f"Not PNG: {path}")
                image.verify()
            with Image.open(path) as image:
                image.load()
        elif suffix == ".mp4":
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror",
                            "-i", str(path), "-map", "0:v:0", "-f", "null", "-"], check=True)
        elif suffix == ".json":
            json.loads(path.read_text(encoding="utf-8"))
        elif suffix == ".csv":
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.reader(stream, strict=True))
                if len(rows) < 2 or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
                    raise ValueError(f"Invalid CSV shape: {path}")
        counts[suffix[1:]] += 1
    return {"local_links": links, "media": counts, "status": "passed"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    print(json.dumps(audit(args.root), sort_keys=True))
