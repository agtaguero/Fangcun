"""Same-origin, loopback-only desktop web application."""

from pathlib import Path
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
import sys
import workspace_api

# In a source checkout privacy is a sibling project. The release ships it next to app.py.
if not (engine.ROOT / "privacy" / "app.py").is_file():
    sys.path.insert(0, str(engine.ROOT.parent))
from privacy.app import app as privacy_app, busy as privacy_busy
from version import VERSION
from fastapi.responses import PlainTextResponse


class JobSlots:
    """Fail fast instead of queuing file uploads. Only used on the ASGI event loop."""

    def __init__(self, limit):
        self.limit = limit
        self.active = 0

    def locked(self):
        return self.active >= self.limit

    async def __aenter__(self):
        if self.locked():
            raise RuntimeError("处理名额已满")
        self.active += 1

    async def __aexit__(self, *exc):
        self.active -= 1


app = FastAPI(
    docs_url=None, redoc_url=None, openapi_url=None, lifespan=workspace_api.lifespan
)
app.include_router(workspace_api.router)
app.mount("/privacy", privacy_app)
app.state.quit = None
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
slots = JobSlots(2)
STATIC = engine.ROOT / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def error(message, status=400):
    return JSONResponse({"error": message}, status_code=status)


@app.middleware("http")
async def check_request(request: Request, call_next):
    if request.url.path.startswith("/privacy/"):
        # This mount enforces its own stricter CSP, origin, size and upload checks.
        return await call_next(request)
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
            ["tesseract", "--list-langs"],
            timeout=4,
            stderr=subprocess.DEVNULL,
            text=True,
        ).splitlines()[1:]
    except (OSError, subprocess.SubprocessError):
        langs = []
    return dict(
        version=VERSION,
        desktop=app.state.quit is not None,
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
            async with request.form(
                max_files=100, max_fields=1, max_part_size=64 * 1024
            ) as form:
                files = form.getlist("files")
                if not files or not all(isinstance(f, UploadFile) for f in files):
                    raise ValueError("请选择文件。")
                steps = json.loads(str(form.get("steps", "[]")))
                result = await run_in_threadpool(
                    perform, Path(tmp.name).resolve(), files, steps
                )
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


@app.get("/licenses")
def licenses():
    notice = engine.ROOT / "NOTICES.txt"
    if notice.is_file():
        return FileResponse(notice, media_type="text/plain; charset=utf-8")
    return PlainTextResponse(
        "方寸办公工具箱 "
        + VERSION
        + " · 源码版\n\n"
        + (engine.ROOT / "requirements.txt").read_text(encoding="utf8")
        + "\n第三方组件按各自许可发布。完整运行时许可见 AppImage 版的「关于」。\n"
        + (engine.ROOT / "tessdata" / "COPYRIGHT").read_text(encoding="utf8")
    )


@app.post("/api/quit")
async def quit_desktop():
    if not app.state.quit:
        return error("请在启动服务的终端按 Ctrl+C 退出。", 403)
    if jobs_in_progress():
        return error("还有任务在运行，请稍后再试。", 409)
    return JSONResponse({"ok": True}, background=BackgroundTask(app.state.quit))


MAX_PREVIEW = 20 * 1024**2
preview_slots = JobSlots(2)


def jobs_in_progress():
    station = getattr(app.state, "station", None)
    return bool(
        slots.active
        or preview_slots.active
        or privacy_busy()
        or (station and station.busy)
    )


def preview_file(f, sheet):
    name = engine.safe_name(f.filename, set())
    if Path(name).suffix.lower() not in (".xlsx", ".csv"):
        raise ValueError("仅支持预览 CSV 和 XLSX。")
    if not isinstance(sheet, str) or len(sheet) > 128:
        raise ValueError("工作表名称无效。")
    if f.size is None or f.size > MAX_PREVIEW:
        raise ValueError("仅支持预览 20 MiB 以内的表格。")
    with tempfile.TemporaryDirectory(prefix="fangcun-preview-") as tmp:
        root = Path(tmp).resolve()
        (root / "input").mkdir()
        with (root / "input" / name).open("xb") as out:
            shutil.copyfileobj(f.file, out)
        return engine.preview(root, name, sheet)


@app.post("/api/preview")
async def preview(request: Request):
    if int(request.headers.get("content-length", "0")) > MAX_PREVIEW + 65536:
        return error("仅支持预览 20 MiB 以内的表格。", 413)
    if preview_slots.locked():
        return error("正在预览其他文件，请稍后重试。", 429)
    async with preview_slots:
        try:
            async with request.form(
                max_files=1, max_fields=1, max_part_size=1024
            ) as form:
                file = form.get("file")
                if not isinstance(file, UploadFile):
                    raise ValueError("请选择要预览的表格。")
                return await run_in_threadpool(
                    preview_file, file, form.get("sheet", "")
                )
        except (ValueError, OverflowError) as exc:
            return error(str(exc)[:500])
