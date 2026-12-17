"""本地静态图像批处理，按上传顺序逐张解码。"""

import io
import os
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

_ACCEPT = ".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff"
_FORMATS = ["JPEG", "PNG", "WEBP", "BMP", "TIFF"]
_MAX_IMAGE = 25_000_000
_MAX_BATCH = 160_000_000
_MAX_OUTPUT = 490_000_000


def _tool(key, name, desc, fields, low=1, high=50):
    return dict(
        id="img_" + key, name=name, desc=desc, accept=_ACCEPT, min=low, max=high, fields=fields
    )


def _number(key, label, low, high, default, help=""):
    return dict(key=key, label=label, type="number", min=low, max=high, default=default, help=help)


def _select(key, label, **choices):
    return dict(
        key=key,
        label=label,
        type="select",
        default=next(iter(choices)),
        options=[[value, title] for value, title in choices.items()],
    )


TOOLS = [
    _tool(
        "ocr",
        "图片文字识别",
        "用本机 OCR 提取文字，按图片顺序合并为 TXT",
        [
            {
                **_select(
                    "lang",
                    "识别语言",
                    auto="使用本机语言包",
                    eng="英文与数字",
                    chi_sim="简体中文与英文",
                    chi_tra="繁体中文与英文",
                ),
                "help": "默认使用已安装的中文和英文语言包。未安装中文包时仅识别英文和数字。",
            },
            _select(
                "layout",
                "文字布局",
                page="自动分析排版",
                block="单栏段落",
                line="单行文字",
                sparse="分散文字",
            ),
            dict(key="enhance", type="checkbox", label="增强低对比度文字", default=True),
        ],
        high=15,
    ),
    _tool(
        "resize",
        "批量缩放",
        "设置宽高范围，等比例缩放或统一尺寸",
        [
            _number("width", "宽度（像素）", 1, 12000, 1600),
            _number("height", "高度（像素）", 1, 12000, 1600),
            _select(
                "mode",
                "缩放方式",
                down="等比缩小，小图保持原尺寸",
                fit="等比缩放至范围内",
                cover="居中裁满指定尺寸",
                stretch="拉伸至指定尺寸",
            ),
        ],
    ),
    _tool(
        "compress",
        "图片压缩",
        "调节画质和长边上限，导出 JPEG 或 WebP",
        [
            _select("fmt", "输出格式", jpg="JPEG（透明处填白）", webp="WebP（保留透明度）"),
            _number("quality", "画质", 1, 95, 78, "数值越低通常文件越小，实际大小取决于原图。"),
            _number("side", "长边上限（像素）", 0, 12000, 0, "填 0 保持原尺寸。"),
        ],
    ),
    _tool(
        "convert",
        "图片格式转换",
        "批量转换静态图片格式，支持透明背景",
        [
            _select("fmt", "输出格式", png="PNG", jpg="JPEG", webp="WebP", bmp="BMP", tiff="TIFF"),
            _select("matte", "JPEG 和 BMP 的透明区域", white="填白色", black="填黑色"),
        ],
    ),
    _tool(
        "watermark",
        "添加文字水印",
        "设置水印位置、颜色、透明度和字号",
        [
            dict(
                key="text",
                label="水印文字",
                type="text",
                default="仅供内部使用",
                placeholder="请输入 1 至 80 个字",
            ),
            _select(
                "position",
                "位置",
                br="右下角",
                center="居中",
                tile="平铺",
                tl="左上角",
                tr="右上角",
                bl="左下角",
            ),
            _select("color", "文字颜色", white="白色", black="黑色", red="红色", blue="蓝色"),
            _number("opacity", "不透明度（%）", 5, 100, 50),
            _number("size", "字号占短边比例（%）", 1, 20, 5),
        ],
    ),
    _tool(
        "crop",
        "批量裁剪",
        "按各边百分比裁去空白、页眉或多余边缘",
        [
            _number(side, label + "裁去（%）", 0, 99, 3)
            for side, label in (
                ("top", "顶部"),
                ("bottom", "底部"),
                ("left", "左侧"),
                ("right", "右侧"),
            )
        ],
    ),
    _tool(
        "rotate",
        "旋转与翻转",
        "先纠正照片方向，再旋转或镜像翻转",
        [
            _select(
                "action",
                "操作",
                cw="顺时针 90°",
                ccw="逆时针 90°",
                half="旋转 180°",
                horizontal="左右翻转",
                vertical="上下翻转",
            ),
        ],
    ),
    _tool(
        "join",
        "拼接长图",
        "按文件顺序纵向或横向拼接，等比对齐边缘",
        [
            _select("direction", "拼接方向", vertical="纵向等宽", horizontal="横向等高"),
            _number(
                "side",
                "统一宽度或高度（像素）",
                0,
                6000,
                0,
                "填 0 自动适应，最大不超过最小原图对应边长。",
            ),
            _number("gap", "间距（像素）", 0, 200, 0),
            _select("fmt", "输出格式", png="PNG（白底）", jpg="JPEG（白底）"),
        ],
        low=2,
        high=30,
    ),
    _tool(
        "pdf",
        "图片转 PDF",
        "每张图片一页，按文件顺序装订为 PDF",
        [
            _select(
                "paper",
                "页面尺寸",
                auto="A4 自动横竖版",
                portrait="A4 竖版",
                landscape="A4 横版",
                native="按原图尺寸（150 DPI）",
            ),
            _number("margin", "页边距（毫米）", 0, 40, 8),
        ],
    ),
    _tool(
        "scan",
        "扫描件增强",
        "改善文档对比度，支持黑白去阴影和灰度输出",
        [
            _select(
                "mode",
                "处理方式",
                adaptive="局部去阴影（黑白）",
                gray="增强灰度",
                color="增强彩色",
                bw="固定阈值（黑白）",
            ),
            _number(
                "threshold", "固定阈值", 1, 254, 170, "仅用于固定阈值模式，调高可保留更多浅色文字。"
            ),
        ],
    ),
]


def _dimensions(w, h):
    if min(w, h) < 1 or max(w, h) > 32000 or w * h > _MAX_IMAGE:
        raise ValueError("单张图片需在 2500 万像素以内，单边不能超过 32000 像素。请先缩小尺寸。")


def _inspect(path):
    with Image.open(path, formats=_FORMATS) as src:
        _dimensions(*src.size)
        if getattr(src, "is_animated", False):
            raise ValueError(f"《{path.name}》包含多帧，请先拆分为单张静态图片。")
        return src.size[::-1] if src.getexif().get(274) in (5, 6, 7, 8) else src.size


def _load(path):
    with Image.open(path, formats=_FORMATS) as src:
        im = ImageOps.exif_transpose(src)
        if im.mode.startswith("I;16"):
            # 扫描仪的 16 位灰度若直接转换，会将高于 255 的像素全部截成白色。
            im = im.convert("I").point(lambda level: level / 257).convert("L")
        if im.mode not in ("RGB", "RGBA") or "transparency" in im.info:
            alpha = "A" in im.getbands() or "transparency" in im.info
            im = im.convert("RGBA" if alpha else "RGB")
        im.info.clear()
        return im


def _flatten(im, color="white"):
    if im.mode != "RGBA":
        return im
    result = Image.new("RGB", im.size, color)
    result.paste(im, mask=im.getchannel("A"))
    return result


def _save(im, target, opts):
    ext = target.suffix
    if ext in (".jpg", ".bmp"):
        im = _flatten(im, opts.get("matte", "white"))
    if ext == ".webp" and max(im.size) > 16383:
        raise ValueError("WebP 单边不能超过 16383 像素，请先缩小图片。")
    if ext in (".jpg", ".webp"):
        im.save(target, quality=opts.get("quality", 94))
    else:
        im.save(target)


def _font(text, size):
    for path, index in [
        (Path(__file__).resolve().parents[1] / "fonts/NotoSansCJK-Regular.ttc", 2),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ]:
        if Path(path).is_file():
            return ImageFont.truetype(path, size, index=index)
    if text.isascii():
        try:
            return ImageFont.truetype("DejaVuSans.ttf", size)
        except OSError:
            pass
    raise ValueError("找不到合适的水印字体，请安装 Noto Sans CJK 字体包。")


def _watermark(im, o):
    text = o["text"].strip()
    if not 1 <= len(text) <= 80 or not text.isprintable():
        raise ValueError("水印请填写 1 至 80 个可见字符，不要换行。")
    if min(im.size) < 12:
        raise ValueError("原图过小，无法放置清晰的水印。")
    margin = max(1, min(im.size) // 40)
    size = max(8, round(min(im.size) * o["size"] / 100))
    while True:
        font = _font(text, size)
        edge = max(1, size // 30)
        left, top, right, bottom = font.getbbox(text, stroke_width=edge)
        w, h = right - left, bottom - top
        if w <= im.width - 2 * margin and h <= im.height - 2 * margin:
            break
        size = min(size - 1, int(size * (im.width - 2 * margin) / max(w, 1)))
        if size < 6:
            raise ValueError("图片太小，放不下水印，请缩短文字。")
    ink = {
        "white": (255, 255, 255),
        "black": (0, 0, 0),
        "red": (210, 35, 35),
        "blue": (24, 80, 193),
    }[o["color"]]
    outline = (0, 0, 0) if o["color"] == "white" else (255, 255, 255)
    stamp = Image.new("RGBA", (w, h))
    ImageDraw.Draw(stamp).text(
        (-left, -top), text, font=font, fill=ink, stroke_width=edge, stroke_fill=outline
    )
    stamp.putalpha(stamp.getchannel("A").point(lambda a: round(a * o["opacity"] / 100)))
    base = im.convert("RGBA")
    pos = o["position"]
    if pos == "tile":
        gap = max(min(im.size) // 8, 16)
        for y in range(margin, im.height - h + 1, h + gap):
            for x in range(margin, im.width - w + 1, w + gap):
                base.alpha_composite(stamp, (x, y))
    else:
        x = margin if pos.endswith("l") else im.width - w - margin
        y = margin if pos.startswith("t") else im.height - h - margin
        if pos == "center":
            x, y = (im.width - w) // 2, (im.height - h) // 2
        base.alpha_composite(stamp, (x, y))
    return base


def _contrast(im):
    return ImageOps.autocontrast(_flatten(im).convert("L"), cutoff=1)


def _scan(im, o):
    if o["mode"] == "color":
        return ImageOps.autocontrast(_flatten(im), cutoff=1, preserve_tone=True)
    gray = _contrast(im)
    if o["mode"] == "gray":
        return gray
    if o["mode"] == "bw":
        return gray.point(lambda p: 255 if p >= o["threshold"] else 0, "1")
    background = gray.filter(ImageFilter.BoxBlur(max(6, min(gray.size) // 60)))
    delta = ImageChops.subtract(background, gray)
    return delta.point(lambda p: 0 if p > 12 else 255, "1")


def _fit_size(im, width, height):
    ratio = min(width / im.width, height / im.height)
    return max(1, round(im.width * ratio)), max(1, round(im.height * ratio))


def _transform(tool, im, o):
    if tool == "img_resize":
        target = (o["width"], o["height"])
        if o["mode"] in ("down", "fit"):
            if o["mode"] == "down" and im.width <= target[0] and im.height <= target[1]:
                return im
            target = _fit_size(im, *target)
        _dimensions(*target)
        if o["mode"] == "cover":
            return ImageOps.fit(im, target, Image.Resampling.LANCZOS)
        return im.resize(target, Image.Resampling.LANCZOS)
    if tool == "img_compress" and o["side"]:
        im.thumbnail((o["side"], o["side"]), Image.Resampling.LANCZOS)
    if tool == "img_watermark":
        return _watermark(im, o)
    if tool == "img_crop":
        x1, y1 = round(im.width * o["left"] / 100), round(im.height * o["top"] / 100)
        x2, y2 = (
            im.width - round(im.width * o["right"] / 100),
            im.height - round(im.height * o["bottom"] / 100),
        )
        if x1 >= x2 or y1 >= y2:
            raise ValueError("裁剪后没有可用区域，请减小相对两边的裁剪比例。")
        return im.crop((x1, y1, x2, y2))
    if tool == "img_rotate":
        action = {
            "cw": Image.Transpose.ROTATE_270,
            "ccw": Image.Transpose.ROTATE_90,
            "half": Image.Transpose.ROTATE_180,
            "horizontal": Image.Transpose.FLIP_LEFT_RIGHT,
            "vertical": Image.Transpose.FLIP_TOP_BOTTOM,
        }[o["action"]]
        return im.transpose(action)
    if tool == "img_scan":
        return _scan(im, o)
    return im


def _join(files, sizes, o, out):
    vertical = o["direction"] == "vertical"
    sizes = sizes if vertical else [(h, w) for w, h in sizes]
    side = o["side"] or min(w for w, h in sizes)
    gap = o["gap"]
    # 自动模式在分配画布前缩减整幅图，避免长截图消耗过多内存。
    while True:
        lengths = [max(1, round(side * h / w)) for w, h in sizes]
        total = sum(lengths) + gap * (len(files) - 1)
        if total <= 32000 and side * total <= _MAX_IMAGE:
            break
        if o["side"] or side == 1:
            raise ValueError("拼接后的图片太大，请降低统一边长或减少图片数量。")
        side = max(1, int(side * 0.9))
    canvas = Image.new("RGB", (side, total) if vertical else (total, side), "white")
    cursor = 0
    for path, length in zip(files, lengths):
        with _load(path) as im:
            size = (side, length) if vertical else (length, side)
            tile = im.resize(size, Image.Resampling.LANCZOS)
            canvas.paste(_flatten(tile), (0, cursor) if vertical else (cursor, 0))
        cursor += length + gap
    target = out / ("拼接长图." + o["fmt"])
    _save(canvas, target, o)
    return target


def _pdf(files, o, out):
    target = out / "图片合集.pdf"
    margin = round(o["margin"] * 150 / 25.4)
    for index, path in enumerate(files):
        with _load(path) as im:
            if o["paper"] == "native":
                w, h = im.width + 2 * margin, im.height + 2 * margin
                _dimensions(w, h)
            else:
                wide = o["paper"] == "landscape" or (o["paper"] == "auto" and im.width > im.height)
                w, h = (1754, 1240) if wide else (1240, 1754)
                size = _fit_size(im, w - 2 * margin, h - 2 * margin)
                im = im.resize(size, Image.Resampling.LANCZOS)
            page = Image.new("RGB", (w, h), "white")
            page.paste(_flatten(im), ((w - im.width) // 2, (h - im.height) // 2))
            page.save(target, "PDF", resolution=150, quality=92, append=index > 0)
            page.close()
            if target.stat().st_size > _MAX_OUTPUT:
                raise ValueError("PDF 太大，请减少图片数量。")
    return target


def _tesseract(args, data=None):
    try:
        result = subprocess.run(
            ["tesseract", *args],
            input=data,
            capture_output=True,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            timeout=25,
        )
    except FileNotFoundError as exc:
        raise ValueError("未找到本地 OCR 引擎，请先安装 Tesseract。") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("文字识别超时，请先缩小图片或裁去无关区域。") from exc
    if result.returncode:
        raise ValueError("文字识别失败，请确认语言包完整并检查图片清晰度。")
    return result.stdout.decode("utf-8", errors="replace").strip()


def _ocr(files, o, out):
    installed = set(_tesseract(["--list-langs"]).splitlines())
    if o["lang"] == "auto":
        langs = [lang for lang in ("chi_sim", "chi_tra", "eng") if lang in installed]
        if not langs:
            raise ValueError("未找到本地中文或英文 OCR 语言包，请先安装。")
    else:
        langs = ["eng"] if o["lang"] == "eng" else [o["lang"], "eng"]
        for lang in langs:
            if lang not in installed:
                name = {"chi_sim": "简体中文", "chi_tra": "繁体中文", "eng": "英文"}[lang]
                raise ValueError(
                    f"缺少{name}识别包，请安装 tesseract-ocr-{lang.replace('_', '-')}。"
                )
    mode = {"page": "3", "block": "6", "line": "7", "sparse": "11"}[o["layout"]]
    chunks = []
    for path in files:
        with _load(path) as im:
            im.thumbnail((4000, 4000), Image.Resampling.LANCZOS)
            frame = _contrast(im) if o["enhance"] else _flatten(im)
            buf = io.BytesIO()
            frame.save(buf, "PNG", compress_level=1)
            text = _tesseract(
                ["stdin", "stdout", "-l", "+".join(langs), "--psm", mode], buf.getvalue()
            )
            chunks.append(text)
    if not any(chunks):
        raise ValueError("未识别到文字，请检查语言包、图片方向和文字布局。")
    if len(files) > 1:
        chunks = [f"【{f.name}】\n{chunk or '（未识别到文字）'}" for f, chunk in zip(files, chunks)]
    target = out / "文字识别.txt"
    target.write_text("\n\n".join(chunks) + "\n", encoding="utf-8")
    return target


def run(tool_id: str, files: list[Path], options: dict, out: Path) -> list[Path]:
    spec = next((t for t in TOOLS if t["id"] == tool_id), None)
    if not spec or not spec["min"] <= len(files) <= spec["max"]:
        raise ValueError("图片工具或文件数量不符合要求。")
    opts = {f["key"]: options.get(f["key"], f["default"]) for f in spec["fields"]}
    for f in spec["fields"]:
        if f["type"] == "number":
            opts[f["key"]] = int(opts[f["key"]])
        elif f["type"] == "select" and opts[f["key"]] not in dict(f["options"]):
            raise ValueError("请选择有效的图片处理选项。")
    try:
        sizes = [_inspect(f) for f in files]
        if sum(w * h for w, h in sizes) > _MAX_BATCH:
            raise ValueError("本批图片的总像素过多，请分批处理。")
        if tool_id == "img_ocr":
            return [_ocr(files, opts, out)]
        if tool_id == "img_pdf":
            return [_pdf(files, opts, out)]
        if tool_id == "img_join":
            return [_join(files, sizes, opts, out)]
        results = []
        written = pixels = 0
        for index, path in enumerate(files, 1):
            with _load(path) as im:
                result = _transform(tool_id, im, opts)
                pixels += result.width * result.height
                if pixels > _MAX_BATCH:
                    raise ValueError("输出图片的总像素过多，请缩小尺寸或分批处理。")
                default = (
                    "jpg"
                    if path.suffix.lower() in (".jpg", ".jpeg") and tool_id != "img_scan"
                    else "png"
                )
                stem = re.sub(r"[^\w. -]", "_", path.stem)[:48]
                target = out / f"{index:02d}_{stem}.{opts.get('fmt', default)}"
                _save(result, target, opts)
                result.close()
                written += target.stat().st_size
                if written > _MAX_OUTPUT:
                    raise ValueError("输出超过大小限制，请缩小图片或分批处理。")
                results.append(target)
        return results
    except (
        OSError,
        Image.DecompressionBombError,
        OverflowError,
        SyntaxError,
        TypeError,
        IndexError,
    ) as exc:
        raise ValueError("无法处理图片，请确认文件未损坏、格式正确且尺寸在限制以内。") from exc
