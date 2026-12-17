"""Same-origin, loopback-only desktop web application."""

from pathlib import Path
import asyncio
import json
import shutil
import subprocess
import tempfile

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile
from starlette.background import BackgroundTask
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool

import engine

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
slots = asyncio.Semaphore(2)
STATIC = engine.ROOT / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def error(message, status=400):
    return JSONResponse({"error": message}, status_code=status)


@app.middleware("http")
async def check_request(request: Request, call_next):
    if request.method == "POST":
        if (
            request.headers.get("x-fangcun") != "1"
            or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
        ):
            return error("请从本机工具箱页面提交。", 403)
        if (
            origin := request.headers.get("origin")
        ) and origin != f"http://{request.headers['host']}":
            return error("请从本机工具箱页面提交。", 403)
        length = request.headers.get("content-length", "")
        if (
            not length.isdigit()
            or len(length) > 10
            or int(length) > engine.MAX_INPUT + 1024**2
            or "transfer-encoding" in request.headers
        ):
            return error("请求过大或缺少大小信息，最多 200 MiB。", 413)
    response = await call_next(request)
    response.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            "Cache-Control": "no-store",
        }
    )
    return response


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/tools")
def catalog():
    try:
        langs = subprocess.check_output(
            ["tesseract", "--list-langs"], timeout=4, stderr=subprocess.DEVNULL, text=True
        ).splitlines()[1:]
    except (OSError, subprocess.SubprocessError):
        langs = []
    return dict(
        tools=list(engine.TOOLS.values()),
        ocr=langs,
        media=all(shutil.which(tool) for tool in ["ffmpeg", "ffprobe"]),
    )


def perform(root, uploads, steps):
    (root / "input").mkdir()
    names = []
    used = set()
    total = 0
    for f in uploads:
        name = engine.safe_name(f.filename, used)
        names.append(name)
        with (root / "input" / name).open("xb") as out:
            while chunk := f.file.read(1024**2):
                total += len(chunk)
                if total > engine.MAX_INPUT:
                    raise ValueError("总文件大小最多 200 MiB。")
                out.write(chunk)
    return engine.execute(root, names, steps)


@app.post("/api/run")
async def process(request: Request):
    if slots.locked():
        return error("已有两项任务运行中，请稍候重试。", 429)
    async with slots:
        tmp = tempfile.TemporaryDirectory(prefix="fangcun-")
        try:
            async with request.form(max_files=100, max_fields=1, max_part_size=64 * 1024) as form:
                files = form.getlist("files")
                if not files or not all(isinstance(f, UploadFile) for f in files):
                    raise ValueError("请选择文件。")
                steps = json.loads(str(form.get("steps", "[]")))
                result = await run_in_threadpool(perform, Path(tmp.name).resolve(), files, steps)
            return FileResponse(
                result,
                media_type="application/octet-stream",
                filename=result.name,
                background=BackgroundTask(tmp.cleanup),
            )
        except (ValueError, OverflowError, RecursionError) as exc:
            tmp.cleanup()
            return error(str(exc)[:500])
        except BaseException:
            tmp.cleanup()
            raise
