from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import List

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI()
APP = app  # keep compatibility if your uvicorn command uses app:APP

BASE = Path(os.environ.get("PHOTOS_ROOT", "/usr/share/nginx/html")).resolve()
IMAGES_DIR = (BASE / "images").resolve()
KEEP_DIR = (BASE / "keep").resolve()

ALLOWED_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".svg",
    ".mp4", ".mov", ".webm",
}


def _is_safe_child(parent: Path, child: Path) -> bool:
    """Prevent path traversal: child must be under parent."""
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except Exception:
        return False


def _list_media(dirpath: Path) -> List[str]:
    if not dirpath.exists():
        return []
    out: List[str] = []
    for p in dirpath.iterdir():
        if p.is_file() and p.suffix.lower() in ALLOWED_EXTS:
            out.append(p.name)
    out.sort()
    return out


def _move_file(src_dir: Path, dst_dir: Path, filename: str, overwrite: bool = True) -> str:
    src = (src_dir / filename)
    dst = (dst_dir / filename)

    if not _is_safe_child(src_dir, src) or not _is_safe_child(dst_dir, dst):
        raise HTTPException(status_code=400, detail="Invalid filename")

    if not src.exists() or not src.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    dst_dir.mkdir(parents=True, exist_ok=True)

    if dst.exists():
        if overwrite:
            dst.unlink()
        else:
            raise HTTPException(status_code=409, detail="Destination exists")

    try:
        src.replace(dst)  # atomic if same filesystem
    except OSError:
        shutil.copy2(src, dst)
        src.unlink()

    return dst.name


class FileReq(BaseModel):
    filename: str


@app.get("/api/list/images")
def list_images():
    return {"files": _list_media(IMAGES_DIR)}


@app.get("/api/list/keep")
def list_keep():
    # keep/index.html exists; extension filter ensures it won't be listed
    return {"files": _list_media(KEEP_DIR)}


@app.post("/api/keep")
def keep(req: FileReq):
    saved = _move_file(IMAGES_DIR, KEEP_DIR, req.filename, overwrite=True)
    return {"moved": saved, "from": "images", "to": "keep"}


@app.post("/api/unkeep")
def unkeep(req: FileReq):
    saved = _move_file(KEEP_DIR, IMAGES_DIR, req.filename, overwrite=True)
    return {"moved": saved, "from": "keep", "to": "images"}


@app.post("/api/upload")
async def upload(files: List[UploadFile] = File(...)):
    KEEP_DIR.mkdir(parents=True, exist_ok=True)
    saved: List[str] = []

    for uf in files:
        name = Path(uf.filename).name
        ext = Path(name).suffix.lower()
        if ext not in ALLOWED_EXTS:
            raise HTTPException(status_code=400, detail=f"Unsupported type: {ext}")

        out = (KEEP_DIR / name).resolve()
        if not _is_safe_child(KEEP_DIR, out):
            raise HTTPException(status_code=400, detail="Invalid filename")

        with out.open("wb") as w:
            while True:
                chunk = await uf.read(1024 * 1024)
                if not chunk:
                    break
                w.write(chunk)

        saved.append(name)

    return JSONResponse({"saved": saved})
