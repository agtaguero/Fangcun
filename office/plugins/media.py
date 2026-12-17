"""Local media conversions. Pass only an open input descriptor to FFmpeg."""

from __future__ import annotations

import json
import subprocess
from functools import lru_cache
from pathlib import Path

# Never auto-detect a demuxer. In particular, a renamed playlist must not
# select concat, HLS, DASH or any other format that follows external links.
_VIDEO = {
    ".mp4": "mov",
    ".mov": "mov",
    ".m4v": "mov",
    ".mkv": "matroska",
    ".webm": "matroska",
    ".avi": "avi",
    ".flv": "flv",
}
_AUDIO = {
    ".mp3": "mp3",
    ".wav": "wav",
    ".m4a": "mov",
    ".ogg": "ogg",
    ".opus": "ogg",
    ".flac": "flac",
    ".aac": "aac",
}
_FORMATS = {**_VIDEO, **_AUDIO}
_VIDEO_FILES = ",".join(_VIDEO)
_ALL_FILES = ",".join(_FORMATS)
_TEXT_CODECS = ("mov_text", "subrip", "srt", "ass", "ssa", "webvtt", "text")
# Restrict decoders during probing as well as conversion. For instance,
# do not pass embedded image tracks to an SVG renderer.
_CODECS = (
    "h264,hevc,av1,libdav1d,libaom-av1,vp8,vp9,libvpx,libvpx-vp9,mpeg4,"
    "h263,mpeg1video,mpeg2video,msmpeg4v2,msmpeg4v3,mjpeg,flv,prores,"
    "dnxhd,rawvideo,png,theora,ffv1,wmv1,wmv2,wmv3,vc1,"
    "aac,aac_fixed,alac,mp3,mp3float,mp2,mp2float,flac,opus,libopus,"
    "vorbis,libvorbis,ac3,eac3,dca,adpcm_ima_wav,adpcm_ms,pcm_alaw,"
    "pcm_mulaw,pcm_u8,pcm_s16le,pcm_s24le,pcm_s32le,pcm_f32le,pcm_f64le,"
    "pcm_s16be,pcm_s24be,pcm_s32be," + ",".join(_TEXT_CODECS)
)
_MAX_BYTES = 500_000_000


def _choice(key, label, default, *pairs):
    return dict(
        key=key, label=label, type="select", default=default, options=[list(pair) for pair in pairs]
    )


def _number(key, label, default, low, high, step=1):
    return dict(key=key, label=label, type="number", default=default, min=low, max=high, step=step)


def _start():
    return _number("start", "起始时间（秒）", 0, 0, 86400, 0.1)


def _tool(key, name, desc, fields, accept=_VIDEO_FILES, count=1):
    return dict(
        id="media_" + key, name=name, desc=desc, accept=accept, min=1, max=count, fields=fields
    )


TOOLS = [
    _tool(
        "transcode",
        "视频转码压缩",
        "批量转为 H.264 视频，按比例缩小画面，保留首条音轨。",
        [
            _choice("fmt", "输出格式", "mp4", ("mp4", "MP4"), ("mkv", "MKV")),
            _choice(
                "size",
                "最长边",
                "1920",
                ("4096", "最多 4096 像素"),
                ("1920", "最多 1920 像素"),
                ("1280", "最多 1280 像素"),
                ("854", "最多 854 像素"),
            ),
            _choice(
                "quality", "画质", "23", ("18", "高清"), ("23", "均衡"), ("28", "优先减小体积")
            ),
        ],
        count=10,
    ),
    _tool(
        "audio",
        "提取与转换音频",
        "批量提取视频原声或转换音频格式，可指定音轨。",
        [
            _choice(
                "fmt",
                "输出格式",
                "mp3",
                ("mp3", "MP3"),
                ("m4a", "M4A（AAC）"),
                ("wav", "WAV（16 位）"),
                ("flac", "FLAC"),
            ),
            _number("track", "音轨序号（从 1 开始）", 1, 1, 32),
        ],
        _ALL_FILES,
        10,
    ),
    _tool(
        "trim",
        "音视频剪辑",
        "按时间截取片段，视频输出 MP4，纯音频输出 MP3。",
        [
            _start(),
            _number("duration", "截取时长（秒）", 30, 0.1, 7200, 0.1),
        ],
        _ALL_FILES,
    ),
    _tool(
        "gif",
        "视频转 GIF",
        "截取最多 20 秒画面，生成循环播放的动图。",
        [
            _start(),
            _number("duration", "动图时长（秒）", 5, 0.5, 20, 0.1),
            _choice(
                "size",
                "最长边",
                "480",
                ("320", "320 像素"),
                ("480", "480 像素"),
                ("720", "720 像素"),
            ),
            _number("fps", "每秒帧数", 10, 2, 20),
        ],
    ),
    _tool(
        "subtitles",
        "提取内嵌字幕",
        "导出可切换的文字字幕，画面中的固定字幕和图片字幕不适用。",
        [
            _number("track", "字幕轨序号（从 1 开始）", 1, 1, 32),
            _choice("fmt", "字幕格式", "srt", ("srt", "SRT"), ("vtt", "WebVTT")),
        ],
        ".mp4,.mov,.m4v,.mkv,.webm",
    ),
    _tool(
        "frame",
        "视频截图",
        "保存指定时刻的一帧画面，可用作封面。",
        [
            _number("start", "截图时间（秒）", 0, 0, 86400, 0.1),
            _choice("fmt", "图片格式", "jpg", ("jpg", "JPG"), ("png", "PNG")),
        ],
    ),
    _tool(
        "mute", "视频静音", "批量移除所有音轨，只保留首条视频流，画面无需重新编码。", [], count=10
    ),
    _tool(
        "speed",
        "音视频变速",
        "调整播放速度并保持音调，视频输出 MP4，纯音频输出 MP3。",
        [
            _choice(
                "rate",
                "播放速度",
                "1.5",
                ("0.5", "0.5 倍"),
                ("0.75", "0.75 倍"),
                ("1.25", "1.25 倍"),
                ("1.5", "1.5 倍"),
                ("2", "2 倍"),
            ),
        ],
        _ALL_FILES,
    ),
]


def _options(tool, supplied):
    # Values used in filter expressions are exclusively numbers or choices
    # from the schema. Never insert client-provided filter text.
    result = {}
    for field in tool["fields"]:
        key = field["key"]
        value = supplied.get(key, field["default"])
        if field["type"] == "number":
            if type(value) not in (int, float) or not field["min"] <= value <= field["max"]:
                raise ValueError(f"请检查{field['label']}的数值范围。")
            if field["step"] == 1 and value != int(value):
                raise ValueError(f"请为{field['label']}填写范围内的整数。")
            if field["step"] == 1:
                value = int(value)
            elif value != round(value, 1):
                raise ValueError("时间请精确到十分之一秒。")
        elif value not in [item[0] for item in field["options"]]:
            raise ValueError(f"请选择有效的{field['label']}。")
        result[key] = value
    return result


def _execute(args, source=None, timeout=10, capture=True):
    try:
        result = subprocess.run(
            args,
            stdin=source if source is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=True,
        )
    except FileNotFoundError:
        raise ValueError("请先安装包含 ffmpeg 和 ffprobe 的 FFmpeg 软件包。") from None
    except subprocess.TimeoutExpired:
        raise ValueError("音视频处理超时，请缩短片段或降低分辨率。") from None
    except subprocess.CalledProcessError:
        raise ValueError("无法处理该媒体，请检查文件、时间范围和编解码格式。") from None
    return result.stdout


@lru_cache(maxsize=2)
def _input_protocol(binary):
    protocols = _execute([binary, "-v", "error", "-protocols"]).split(b"Output:")[0].split()
    if b"fd" in protocols:
        return ["-protocol_whitelist", "fd"], "fd:"
    # Older FFmpeg: make stdin seekable even for MP4 with its index at EOF.
    if b"cache" in protocols and b"pipe" in protocols:
        return ["-protocol_whitelist", "cache,pipe", "-read_ahead_limit", "-1"], "cache:pipe:0"
    raise ValueError("当前 FFmpeg 不支持安全读取，请安装完整版 FFmpeg。")


def _input(binary, demuxer):
    protocol, url = _input_protocol(binary)
    args = [
        *protocol,
        "-f",
        demuxer,
        "-format_whitelist",
        demuxer,
        "-codec_whitelist",
        _CODECS,
        "-max_streams",
        "32",
        "-max_pixels",
        "9437184",
        "-threads",
        "2",
    ]
    if demuxer == "mov":
        args += ["-enable_drefs", "0", "-use_absolute_path", "0"]
    return [*args, "-i", url]


def _probe(source, demuxer):
    data = _execute(
        [
            "ffprobe",
            "-v",
            "error",
            "-max_alloc",
            "134217728",
            "-show_entries",
            "stream=codec_type,codec_name:stream_disposition=attached_pic:format=duration",
            "-of",
            "json",
            *_input("ffprobe", demuxer),
        ],
        source,
    )
    info = json.loads(data)
    streams = {"audio": [], "video": [], "subtitle": []}
    for item in info.get("streams", []):
        kind = item.get("codec_type")
        if kind in streams and not item.get("disposition", {}).get("attached_pic"):
            streams[kind].append(item.get("codec_name"))
    duration = info.get("format", {}).get("duration")
    return streams, float(duration) if duration else None


def _scale(limit):
    return (
        f"scale=w='min(iw,{limit})':h='min(ih,{limit})':"
        "force_original_aspect_ratio=decrease:force_divisible_by=2"
    )


_AUDIO_ENCODERS = {
    "mp3": ["-c:a", "libmp3lame", "-b:a", "192k", "-ac", "2", "-ar", "44100"],
    "m4a": ["-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000"],
    "wav": ["-c:a", "pcm_s16le"],
    "flac": ["-c:a", "flac"],
}


def _encode(tool_id, p, streams, suffix):
    video = ["-map", "0:V:0"]
    track = p.get("track", 1) - 1
    if tool_id == "media_subtitles":
        if track >= len(streams["subtitle"]):
            raise ValueError("找不到指定的内嵌字幕轨，请确认视频含有可切换的字幕。")
        if streams["subtitle"][track] not in _TEXT_CODECS:
            raise ValueError("该字幕轨不是支持的文字字幕，请选择其他字幕轨。")
        codec = "srt" if p["fmt"] == "srt" else "webvtt"
        return p["fmt"], ["-map", f"0:s:{track}", "-c:s", codec]
    if tool_id == "media_audio" or (
        tool_id in ("media_trim", "media_speed") and not streams["video"]
    ):
        if track >= len(streams["audio"]):
            raise ValueError("找不到指定的音轨，请确认文件有声音并检查音轨序号。")
        fmt = p.get("fmt", "mp3")
        args = ["-map", f"0:a:{track}", *_AUDIO_ENCODERS[fmt]]
        if "rate" in p:
            args += ["-af", f"atempo={p['rate']}"]
        return fmt, args
    if not streams["video"]:
        raise ValueError("未找到可用的视频画面，请选择视频文件。")
    if tool_id == "media_mute":
        # .m4v can select a raw MPEG-4 muxer, so use an explicit MP4 container.
        return ("mp4" if suffix == ".m4v" else suffix[1:]), [*video, "-c:v", "copy"]
    if tool_id == "media_frame":
        codec = ["-c:v", "png"] if p["fmt"] == "png" else ["-c:v", "mjpeg", "-q:v", "2"]
        return p["fmt"], [*video, "-frames:v", "1", *codec, "-f", "image2pipe"]
    if tool_id == "media_gif":
        # A separate palette per frame keeps buffered image memory bounded.
        filters = (
            f"fps={p['fps']}," + _scale(p["size"]) + ":flags=lanczos,"
            "split[a][b];[a]palettegen=stats_mode=single[pal];"
            "[b][pal]paletteuse=new=1:dither=bayer:bayer_scale=3"
        )
        return "gif", [*video, "-vf", filters, "-loop", "0"]
    vf = _scale(p.get("size", "4096"))
    audio = ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-ar", "48000"]
    if "rate" in p:
        vf = f"setpts=(PTS-STARTPTS)/{p['rate']}," + vf
        if streams["audio"]:
            audio += ["-af", f"atempo={p['rate']}"]
    fmt = p.get("fmt", "mp4")
    args = [
        *video,
        *audio,
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        p.get("quality", "23"),
        "-pix_fmt",
        "yuv420p",
        "-fpsmax",
        "60",
    ]
    if fmt == "mp4":
        args += ["-movflags", "+faststart"]
    return fmt, args


def run(tool_id: str, files: list[Path], options: dict, out: Path) -> list[Path]:
    tool = next((t for t in TOOLS if t["id"] == tool_id), None)
    if not tool or not tool["min"] <= len(files) <= tool["max"]:
        raise ValueError("音视频工具或文件数量不正确。")
    p = _options(tool, options)
    outputs = []
    remaining = _MAX_BYTES
    for index, path in enumerate(files, 1):
        suffix = path.suffix.lower()
        if suffix not in tool["accept"].split(",") or path.is_symlink() or not path.is_file():
            raise ValueError("请上传支持的本地音视频文件。")
        demuxer = _FORMATS[suffix]
        with path.open("rb") as source:
            streams, duration = _probe(source, demuxer)
            start = p.get("start", 0)
            if duration and start >= duration:
                raise ValueError("起始时间已超出文件时长，请选择更早的时间。")
            ext, settings = _encode(tool_id, p, streams, suffix)
            prefix = f"{index:02d}_" if len(files) > 1 else ""
            dest = out / f"{prefix}{tool['name']}.{ext}"
            source.seek(0)
            args = [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-n",
                "-abort_on",
                "empty_output",
                "-max_alloc",
                "134217728",
                "-filter_threads",
                "2",
            ]
            if start:
                args += ["-ss", str(start)]
            args += [*_input("ffmpeg", demuxer), "-map_metadata", "-1", "-map_chapters", "-1"]
            if "duration" in p:
                args += ["-t", str(p["duration"])]
            args += [*settings, "-threads", "2", "-fs", str(remaining), str(dest.resolve())]
            _execute(args, source, timeout=180, capture=False)
        size = dest.stat().st_size
        if not size:
            raise ValueError("没有可导出的片段，请检查时间范围或文件内容。")
        remaining -= size
        if remaining <= 0:
            raise ValueError("输出超过 500 MB，请缩短时长、降低画质或减少文件数量。")
        outputs.append(dest)
    return outputs
