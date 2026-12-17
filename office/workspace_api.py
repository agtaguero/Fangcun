"""Private loopback API for the persistent Fangcun automation station."""

from contextlib import asynccontextmanager
from pathlib import Path
import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

import engine

router = APIRouter()
STATIC = engine.ROOT / "static"
MAX_CONFIG = 256 * 1024
ID = re.compile(r"[a-zA-Z0-9_-]{1,96}")


@asynccontextmanager
async def lifespan(app):
    from station import Station

    app.state.station = None
    app.state.station_error = ""
    workspace = Path(
        os.environ.get("FANGCUN_HOME") or Path.home() / "方寸工作站"
    ).expanduser()
    try:
        if not workspace.is_absolute() or ".." in workspace.parts:
            raise ValueError("FANGCUN_HOME 必须是本机专用目录的绝对路径。")
        station = Station(workspace)
        await run_in_threadpool(station.start)
        app.state.station = station
    except ValueError as exc:
        app.state.station_error = str(exc)[:300]
    except (sqlite3.Error, OSError, RuntimeError):
        app.state.station_error = (
            "无法启动工作站，请检查本机目录权限、磁盘和其他运行实例。"
        )
    try:
        yield
    finally:
        if app.state.station is not None:
            await run_in_threadpool(app.state.station.stop)
            app.state.station = None


def _station(request):
    station = getattr(request.app.state, "station", None)
    if station is None:
        raise ValueError(
            getattr(request.app.state, "station_error", "") or "工作站未启动。"
        )
    return station


def _id(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("规则或任务编号无效。")
    return value


def _demo(station, template):
    """Sample inputs are installed only on a deliberate request, in a fresh manual rule."""
    if template == "pair":
        name = "订单与结算"
        config = dict(
            mode="pair",
            pattern="订单-*.csv",
            right_pattern="结算-*.csv",
            steps=[
                dict(
                    id="sheet_reconcile",
                    options=dict(
                        left_key="订单号",
                        right_key="订单号",
                        left_amount="金额",
                        right_amount="金额",
                        trace=True,
                    ),
                )
            ],
        )
        files = [("a.csv", "订单-本月.csv"), ("b.csv", "结算-本月.csv")]
    elif template == "receipt":
        name = "票据登记与查重"
        config = dict(
            mode="batch",
            pattern="*",
            right_pattern="",
            steps=[dict(id="receipt_ledger", options={})],
        )
        files = [
            ("receipt-shop.pdf", "收据-01.pdf"),
            ("receipt-scan.png", "收据-02.png"),
            ("receipt-copy.pdf", "收据-03.pdf"),
            ("receipt-shop.pdf", "收据-04.pdf"),
        ]
    elif template == "images":
        name = "图片批处理"
        steps = next(
            f["steps"]
            for f in json.loads((STATIC / "flows.json").read_text())
            if f["name"] == "商品图片批量处理"
        )
        config = dict(mode="batch", pattern="*.png", right_pattern="", steps=steps)
        files = [("bill.png", "样品-01.png"), ("bill2.png", "样品-02.png")]
    else:
        raise ValueError("请选择订单、票据或图片演示。")
    rule = station.save(
        dict(
            name="演示 · " + name + time.strftime(" · %H:%M:%S"),
            enabled=True,
            trigger="manual",
            time="09:00",
            weekday=0,
            **config,
        )
    )
    with station.open_directory(rule["id"], "inbox") as directory:
        for source, name in files:
            with (STATIC / "examples" / source).open("rb") as src:
                fd = os.open(
                    name,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=directory,
                )
                with os.fdopen(fd, "wb") as dst:
                    shutil.copyfileobj(src, dst)
    station.scan(rule["id"])
    return rule


def _open_folder(station, rule_id, kind):
    """Do not accept a filesystem path or executable from a request."""
    if kind not in ("inbox", "outbox"):
        raise ValueError("目录类型无效。")
    with station.open_directory(rule_id, kind) as fd:
        path = os.readlink(f"/proc/self/fd/{fd}")
        if not os.path.isabs(path) or not os.path.samestat(
            os.stat(path, follow_symlinks=False), os.fstat(fd)
        ):
            raise ValueError("目录已移动，请刷新工作站。")
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(
                ("APPIMAGE", "URUNTIME", "PYTHON", "TESSDATA", "APPDIR")
            )
        }
        env["PATH"] = env.pop("FANGCUN_SYSTEM_PATH", os.defpath)
        if not (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")):
            raise ValueError("未检测到桌面，请复制文件夹路径到文件管理器。")
        try:
            run = subprocess.run(
                ["xdg-open", path],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            run = None
        if not run or run.returncode:
            raise ValueError("文件管理器未响应，请复制目录路径手动打开。")


def _dispatch(station, action, data):
    notice = ""
    saved = None
    if action == "save":
        payload = data.get("rule")
        if not isinstance(payload, dict):
            raise ValueError("规则格式无效。")
        saved = station.save(payload)
        notice = "已保存规则。请将文件放入对应的收件目录。"
    elif action == "demo":
        saved = _demo(station, data.get("template"))
        notice = "模拟文件已放入独立的手动规则，稍后可在任务队列查看结果。"
    elif action != "state":
        key = _id(data.get("id"))
        if action == "toggle":
            value = data.get("enabled")
            if type(value) is not bool:
                raise ValueError("启用状态无效。")
            station.toggle(key, value)
            notice = "规则已启用。" if value else "已暂停后续自动扫描。"
        elif action == "retry":
            station.retry(key)
            notice = "已申请重试。"
        elif action == "scan":
            station.scan(key)
            notice = "已申请扫描，文件稳定后将加入队列。"
        elif action == "archive":
            station.archive(key)
            notice = "规则已归档，目录和历史结果均已保留。"
        elif action == "open":
            _open_folder(station, key, data.get("kind"))
            notice = "已请求在本机打开文件夹。"
        else:
            raise ValueError("未知工作站操作。")
    result = station.snapshot()
    if notice:
        result["notice"] = notice
    if saved:
        result["saved"] = saved
    return result


@router.get("/station")
def station_page():
    return FileResponse(STATIC / "station.html")


@router.post("/api/station/{action}")
async def station_action(request: Request, action: str):
    if int(request.headers.get("content-length", "0")) > MAX_CONFIG:
        return JSONResponse({"error": "规则配置不能超过 256 KiB。"}, status_code=413)
    try:
        data = await request.json()
        if not isinstance(data, dict):
            raise ValueError("请提供 JSON 对象。")
        # Reject escaped invalid Unicode and non-finite numbers before SQLite or the UI sees them.
        json.dumps(data, allow_nan=False, ensure_ascii=False).encode("utf-8")
        return await run_in_threadpool(_dispatch, _station(request), action, data)
    except (ValueError, OverflowError, TypeError, RecursionError) as exc:
        message = (
            str(exc)[:400]
            if isinstance(exc, ValueError)
            and not isinstance(exc, (json.JSONDecodeError, UnicodeError))
            else "工作站请求格式无效。"
        )
        return JSONResponse({"error": message}, status_code=400)
    except (OSError, sqlite3.Error, RuntimeError):
        return JSONResponse(
            {"error": "工作站暂时无法读写。请检查目录、可用空间及其他运行实例。"},
            status_code=409,
        )


@router.get("/api/station/result/{job_id}")
def result_file(job_id: str, request: Request):
    if request.headers.get("sec-fetch-site", "same-origin") not in (
        "same-origin",
        "none",
    ):
        return JSONResponse({"error": "请在本机工作站中下载。"}, status_code=403)
    try:
        handle, filename = _station(request).open_result(_id(job_id))
    except (ValueError, OSError, RuntimeError, sqlite3.Error):
        return JSONResponse({"error": "结果尚不可用或已被移走。"}, status_code=404)

    def stream():
        with handle:
            while block := handle.read(512 * 1024):
                yield block

    return StreamingResponse(
        stream(),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''"
            + quote(filename, safe="")
        },
        background=BackgroundTask(handle.close),
    )
