#!/usr/bin/env bash
set -e

SITE="/home/walt/docker/appdata/photos/site"
IMAGES="$SITE/images"
THUMBS="$SITE/thumbs"

echo "Removing orphan thumbnails..."
for t in "$THUMBS"/*.jpg; do
  [ -f "$t" ] || continue
  base="$(basename "$t" .jpg)"
  if ! ls "$IMAGES/$base".* >/dev/null 2>&1; then
    rm -f "$t"
  fi
done

echo "Rebuilding files.json..."
python3 - <<'PY'
import json
from pathlib import Path

site = Path("/home/walt/docker/appdata/photos/site")
images = site / "images"
thumbs = site / "thumbs"

thumb_stems = {p.stem for p in thumbs.glob("*.jpg")}
exts = {".jpg",".jpeg",".png",".webp",".gif",".avif",".svg",".JPG",".MP4",".mp4",".mov",".webm"}

files = []
for p in images.iterdir():
    if p.is_file() and p.name != "index.html" and p.suffix in exts:
        if p.stem in thumb_stems or p.suffix.lower() in {".mp4",".mov",".webm"}:
            files.append(p.name)

files.sort()
(images / "files.json").write_text(json.dumps(files, indent=2))
print("files.json updated:", len(files))
PY

echo "Reloading nginx..."
docker exec photos nginx -s reload || true

echo "Done."
