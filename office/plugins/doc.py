"""PDF 与 Word 的页面处理、转换和批量编辑。"""

import math
import re
import shutil
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

import pypdfium2 as pdfium
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn
from docx.table import Table
from pypdf import PdfReader, PdfWriter


def _pages_field(required=False):
    return dict(
        key="pages",
        label="页码范围",
        type="text",
        default="",
        placeholder="例如 1,3-5,7" if required else "留空处理全部页面",
        help="从第 1 页开始。用逗号分隔，支持倒序，例如 4-2,1。",
    )


TOOLS = [
    dict(
        id="doc_merge",
        name="合并 PDF",
        desc="按文件顺序合并，可为每份文件添加目录书签。",
        accept=".pdf",
        min=2,
        max=50,
        fields=[dict(key="bookmarks", label="用文件名添加书签", type="checkbox", default=True)],
    ),
    dict(
        id="doc_split",
        name="拆分 PDF",
        desc="按固定页数拆成多个 PDF，末尾不足一组也会保留。",
        accept=".pdf",
        min=1,
        max=1,
        fields=[
            dict(
                key="step",
                label="每份页数",
                type="number",
                min=1,
                max=2000,
                default=1,
                help="每次最多生成 300 份文件。",
            )
        ],
    ),
    dict(
        id="doc_extract",
        name="提取或重排 PDF 页面",
        desc="按输入顺序生成一份新 PDF，可重复选取页面。",
        accept=".pdf",
        min=1,
        max=1,
        fields=[_pages_field(True)],
    ),
    dict(
        id="doc_rotate",
        name="旋转 PDF",
        desc="批量调整整份 PDF 或指定页面的方向。",
        accept=".pdf",
        min=1,
        max=20,
        fields=[
            dict(
                key="angle",
                label="旋转方向",
                type="select",
                options=[["90", "向右 90°"], ["270", "向左 90°"], ["180", "翻转 180°"]],
                default="90",
            ),
            _pages_field(),
        ],
    ),
    dict(
        id="doc_compress",
        name="压缩 PDF",
        desc="压缩页面数据并保留文字。若文件没有变小，将返回原文件副本。",
        accept=".pdf",
        min=1,
        max=10,
        fields=[
            dict(
                key="quality",
                label="图片处理方式",
                type="select",
                default="78",
                options=[["0", "保留原图"], ["78", "均衡压缩"], ["55", "优先减小体积"]],
                help="后两项会降低部分图片的清晰度，适合含照片的 PDF。",
            )
        ],
    ),
    dict(
        id="doc_render",
        name="PDF 转图片",
        desc="把选定的页面逐页导出为 PNG 或 JPG，最多 100 页。",
        accept=".pdf",
        min=1,
        max=1,
        fields=[
            dict(
                key="fmt",
                label="图片格式",
                type="select",
                default="png",
                options=[["png", "PNG"], ["jpg", "JPG"]],
            ),
            dict(
                key="dpi",
                label="分辨率",
                type="select",
                default="144",
                options=[
                    ["96", "96 DPI · 预览"],
                    ["144", "144 DPI · 清晰"],
                    ["300", "300 DPI · 打印"],
                ],
            ),
            _pages_field(),
        ],
    ),
    dict(
        id="doc_text",
        name="提取 PDF 或 Word 文字",
        desc="将 PDF 文字层或 Word 正文和表格导出为纯文本，扫描件需先识别。",
        accept=".pdf,.docx",
        min=1,
        max=20,
        fields=[],
    ),
    dict(
        id="doc_pdf_word",
        name="PDF 转 Word",
        desc="按原页顺序转为可编辑文字，不还原图片和版式，不识别扫描件。",
        accept=".pdf",
        min=1,
        max=10,
        fields=[_pages_field()],
    ),
    dict(
        id="doc_replace",
        name="批量替换 Word 文字",
        desc="替换正文、表格及页眉页脚中的文字，沿用首字格式。",
        accept=".docx",
        min=1,
        max=20,
        fields=[
            dict(
                key="find", label="查找文字", type="text", default="", placeholder="例如 原公司名称"
            ),
            dict(
                key="replace",
                label="替换为",
                type="text",
                default="",
                placeholder="留空将删除匹配文字",
            ),
        ],
    ),
    dict(
        id="doc_word_images",
        name="提取 Word 图片",
        desc="按原格式导出文档内嵌的常用位图，同一图片资源只导出一份。",
        accept=".docx",
        min=1,
        max=1,
        fields=[],
    ),
]


class _InputError(ValueError):
    pass


_MAX_PAGES = 2000
_MAX_OUTPUT = 490_000_000
_MAX_PIXELS = 25_000_000
_MAX_TEXT = 3_000_000


def _page_count(count):
    if not 1 <= count <= _MAX_PAGES:
        raise _InputError("请使用 1 至 2000 页的 PDF。")
    return count


def _indices(spec, count, required=False):
    """Parse one-based, inclusive page ranges while bounding expansion."""
    if not spec.strip():
        if required:
            raise _InputError("请填写需要提取的页码，例如 1,3-5。")
        return list(range(count))
    result = []
    for part in re.split(r"[,，、]", spec):
        match = re.fullmatch(r"\s*(\d{1,5})(?:\s*[-－–]\s*(\d{1,5}))?\s*", part)
        if not match:
            raise _InputError("页码格式不正确，请按 1,3-5 的格式填写。")
        start, end = int(match[1]), int(match[2] or match[1])
        if not (1 <= start <= count and 1 <= end <= count):
            raise _InputError(f"页码超出范围，请填写 1 到 {count} 之间的页码。")
        if len(result) + abs(start - end) + 1 > _MAX_PAGES:
            raise _InputError("选取的页面不能超过 2000 页。")
        step = 1 if start <= end else -1
        result.extend(range(start - 1, end - 1 + step, step))
    return result


def _check_outputs(paths):
    if len(paths) > 300 or sum(p.stat().st_size for p in paths) > _MAX_OUTPUT:
        raise _InputError("输出文件过多或过大，请减少文件或页数后分批处理。")


def _count_pages(reader):
    if reader.is_encrypted:
        raise _InputError("PDF 已加密，请使用未加密的副本。")
    return _page_count(len(reader.pages))


def _merge(files, opts, out):
    writer = PdfWriter()
    for file in files:
        with file.open("rb") as stream, PdfReader(stream) as reader:
            _page_count(len(writer.pages) + _count_pages(reader))
            writer.append(reader, outline_item=file.stem if opts["bookmarks"] else None)
    target = out / "合并.pdf"
    writer.write(target)
    return [target]


def _repack_images(page, quality, seen, pixels):
    # Only touch simple opaque photos. Masks, custom decoding, ICC and
    # indexed colors must retain their original interpretation.
    resources = page.get("/Resources")
    objects = resources.get_object().get("/XObject") if resources else None
    if not objects:
        return pixels
    for key, ref in objects.get_object().items():
        obj = ref.get_object()
        ref_id = getattr(ref, "idnum", None)
        if obj.get("/Subtype") != "/Image" or ref_id is None or ref_id in seen:
            continue
        seen.add(ref_id)
        size = int(obj.get("/Width", 0)) * int(obj.get("/Height", 0))
        if not (100_000 <= size <= _MAX_PIXELS) or pixels + size > 200_000_000:
            continue
        if (
            obj.get("/ColorSpace") not in ("/DeviceRGB", "/DeviceGray")
            or obj.get("/BitsPerComponent") != 8
            or any(k in obj for k in ("/SMask", "/Mask", "/Decode", "/ImageMask"))
        ):
            continue
        pixels += size
        photo = page.images[key]
        if (
            photo.indirect_reference
            and photo.image is not None
            and photo.image.mode in ("RGB", "L")
        ):
            photo.replace(photo.image, quality=quality)
    return pixels


def _edit_pdf(tool, file, opts, out, prefix):
    with file.open("rb") as stream, PdfReader(stream) as reader:
        count = _count_pages(reader)
        if tool in ("doc_split", "doc_extract"):
            groups = []
            if tool == "doc_extract":
                groups.append(("已提取", _indices(opts["pages"], count, True)))
            else:
                step = int(opts["step"])
                if step < 1 or count > 300 * step:
                    raise _InputError("拆分结果最多 300 份，请增加每份页数。")
                for start in range(0, count, step):
                    stop = min(start + step, count)
                    groups.append((f"第{start + 1:04d}-{stop:04d}页", range(start, stop)))
            paths = []
            for name, group in groups:
                writer = PdfWriter()
                # Filter links that lead to omitted pages.
                writer.append(
                    reader, pages=list(group), import_outline=False, excluded_fields=["/B"]
                )
                paths.append(out / f"{name}.pdf")
                writer.write(paths[-1])
                _check_outputs(paths)
            return paths

        writer = PdfWriter(clone_from=reader)
        if tool == "doc_rotate":
            for i in set(_indices(opts["pages"], count)):
                writer.pages[i].rotate(int(opts["angle"]))
            target = out / f"{prefix}_已旋转.pdf"
        else:
            quality = int(opts["quality"])
            seen, pixels = set(), 0
            for page in writer.pages:
                if quality:
                    pixels = _repack_images(page, quality, seen, pixels)
                page.compress_content_streams(level=9)
            writer.compress_identical_objects()
            target = out / f"{prefix}_已压缩.pdf"
        writer.write(target)
        if tool == "doc_compress" and target.stat().st_size >= file.stat().st_size:
            target.unlink()
            target = out / f"{prefix}_原大小.pdf"
            shutil.copyfile(file, target)
        return [target]


def _render(file, opts, out):
    scale = int(opts["dpi"]) / 72
    fmt = "jpg" if opts["fmt"] == "jpg" else "png"
    paths = []
    with pdfium.PdfDocument(file) as pdf:
        indices = _indices(opts["pages"], _page_count(len(pdf)))
        if len(indices) > 100:
            raise _InputError("一次最多导出 100 张图片，请缩小页码范围。")
        pdf.init_forms()
        for n, index in enumerate(indices, 1):
            with closing(pdf[index]) as page:
                w, h = (math.ceil(x * scale) for x in page.get_size())
                if min(w, h) < 1 or max(w, h) > 32000 or w * h > _MAX_PIXELS:
                    raise _InputError("页面尺寸过大，请选择较低的分辨率。")
                target = out / f"{n:03d}_第{index + 1:04d}页.{fmt}"
                with closing(page.render(scale=scale, limit_image_cache=True)) as bitmap:
                    with bitmap.to_pil() as image:
                        image.save(target, quality=90, dpi=(int(opts["dpi"]),) * 2)
                paths.append(target)
                _check_outputs(paths)
    return paths


def _pdf_text(file, spec):
    chunks, chars = [], 0
    with pdfium.PdfDocument(file) as pdf:
        indices = _indices(spec, _page_count(len(pdf)))
        for i in indices:
            with closing(pdf[i]) as page, closing(page.get_textpage()) as text:
                chars += text.count_chars()
                if chars > _MAX_TEXT:
                    raise _InputError("文字过多，请先拆分 PDF。")
                content = text.get_text_bounded().replace("\r\n", "\n")
                chunks.append(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", content))
    if not any(s.strip() for s in chunks):
        raise _InputError("未找到可提取的文字。扫描件请先识别图片中的文字。")
    return chunks


def _word_blocks(container):
    for item in container.iter_inner_content():
        if not isinstance(item, Table):
            yield item.text
            continue
        seen = set()
        for row in item.rows:
            cells = []
            for cell in row.cells:
                # Merged cells share a single XML node across columns and rows.
                cells.append("" if cell._tc in seen else "\n".join(_word_blocks(cell)))
                seen.add(cell._tc)
            yield "\t".join(cells)


def _word_text(document):
    text = "\n".join(_word_blocks(document))
    if not text.strip():
        raise _InputError("Word 正文和表格中没有可提取的文字。")
    return text


def _word_images(archive, out):
    paths = []
    for info in archive.infolist():
        ext = Path(info.filename).suffix.lower()
        if info.filename.startswith("word/media/") and ext in (
            ".jpeg",
            ".jpg",
            ".png",
            ".gif",
            ".bmp",
            ".tif",
            ".tiff",
            ".webp",
        ):
            target = out / f"图片_{len(paths) + 1:03d}{ext}"
            with archive.open(info) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            paths.append(target)
            _check_outputs(paths)
    if not paths:
        raise _InputError("未找到可导出的内嵌位图。支持 JPG、PNG、GIF、BMP、TIFF 和 WebP。")
    return paths


def _replace_nodes(nodes, find, replacement, remaining):
    """Match across Word runs. Insert into the first run and keep all others styled."""
    full = "".join(node.text for node in nodes)
    hits = full.count(find)
    growth = hits * max(0, len(replacement) - len(find))
    if growth > remaining:
        raise _InputError("替换后文档过大，请缩短替换内容。")
    if hits:
        match = full.find(find)
        pos = consumed = 0
        for node in nodes:
            end = pos + len(node.text)
            parts = []
            while 0 <= match < end:
                parts.extend((full[consumed:match], replacement))
                consumed = match + len(find)
                match = full.find(find, consumed)
            if consumed < end:
                parts.append(full[consumed:end])
                consumed = end
            node.text = "".join(parts)
            if node.text != node.text.strip():
                node.set(qn("xml:space"), "preserve")
            pos = end
    return hits, growth


def _replace(document, find, replacement):
    if not find:
        raise _InputError("请填写需要查找的文字。")
    roots = [document.element.body]
    for rel in document.part.rels.values():
        if not rel.is_external and rel.reltype in (RT.HEADER, RT.FOOTER):
            roots.append(rel.target_part.element)
    total, remaining = 0, _MAX_TEXT
    boundaries = {qn("w:" + name) for name in ("p", "tab", "br", "cr", "drawing", "fldChar")}
    text_tag = qn("w:t")
    for root in roots:
        nodes = []
        for element in root.iter():
            if element.tag == text_tag and element.text:
                nodes.append(element)
            elif element.tag in boundaries and nodes:
                hits, growth = _replace_nodes(nodes, find, replacement, remaining)
                total += hits
                remaining -= growth
                nodes = []
        total += _replace_nodes(nodes, find, replacement, remaining)[0]
    return total


def _convert(tool, file, opts, out, prefix):
    if file.suffix.lower() == ".docx":
        with ZipFile(file) as archive:
            entries = archive.infolist()
            if (
                len(entries) > 5000
                or sum(e.file_size for e in entries) > 128_000_000
                or any(e.filename.endswith(".xml") and e.file_size > 20_000_000 for e in entries)
            ):
                raise _InputError("Word 文档解压后过大，请拆分后重试。")
            if "word/document.xml" not in archive.namelist():
                raise _InputError("请上传有效的 Word 文档。")
            if tool == "doc_word_images":
                return _word_images(archive, out)
        document = Document(file)
        if tool == "doc_replace":
            hits = _replace(document, opts["find"], opts["replace"])
            target = out / f"{prefix}_替换{hits}处.docx"
            document.save(target)
            return [target]
        text = _word_text(document)
    else:
        chunks = _pdf_text(file, opts.get("pages", ""))
        if tool == "doc_pdf_word":
            word = Document()
            for index, content in enumerate(chunks):
                if index:
                    word.add_page_break()
                word.add_paragraph(content)
            target = out / f"{prefix}.docx"
            word.save(target)
            return [target]
        text = "\n\n".join(chunks)
    target = out / f"{prefix}.txt"
    target.write_text(text, encoding="utf-8")
    return [target]


def run(tool_id: str, files: list[Path], options: dict, out: Path) -> list[Path]:
    tool = next((item for item in TOOLS if item["id"] == tool_id), None)
    if not tool or not (tool["min"] <= len(files) <= tool["max"]):
        raise _InputError("请检查工具和上传文件数量。")
    opts = {f["key"]: f["default"] for f in tool["fields"]}
    opts.update(options)
    paths = []
    try:
        if tool_id == "doc_merge":
            paths = _merge(files, opts, out)
        elif tool_id == "doc_render":
            paths = _render(files[0], opts, out)
        else:
            for n, file in enumerate(files, 1):
                prefix = f"{n:02d}_{file.stem[:48]}"
                if tool_id in ("doc_split", "doc_extract", "doc_rotate", "doc_compress"):
                    paths.extend(_edit_pdf(tool_id, file, opts, out, prefix))
                else:
                    paths.extend(_convert(tool_id, file, opts, out, prefix))
                _check_outputs(paths)
        _check_outputs(paths)
        return paths
    except _InputError:
        raise
    except pdfium.PdfiumError as exc:
        if exc.err_code == pdfium.raw.FPDF_ERR_PASSWORD:
            raise _InputError("PDF 已加密，请使用未加密的副本。") from exc
        raise _InputError("无法读取 PDF，请检查文档是否损坏。") from exc
    except Exception as exc:
        raise _InputError("无法处理文档，请检查文件是否完整、未加密且格式正确。") from exc
