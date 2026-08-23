"""Locate, decompress, validate, and safely parse a Stardew Valley save."""

from __future__ import annotations

import hashlib
import re
import zlib
from pathlib import Path
from xml.etree import ElementTree

from .errors import SaveFormatError, SaveNotFoundError, SaveTooLargeError
from .models import LoadedSave
from .xmlutil import local_name


DEFAULT_MAX_BYTES = 64 * 1024 * 1024
_FORBIDDEN_XML_RE = re.compile(br"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_UNSAFE_UPLOAD_NAME_RE = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]')


def _looks_like_xml(raw: bytes) -> bool:
    return raw.lstrip(b"\xef\xbb\xbf\x00\t\r\n ").startswith(b"<")


def _decompress_capped(raw: bytes, wbits: int, limit: int) -> bytes:
    decoder = zlib.decompressobj(wbits)
    output = bytearray()
    offset = 0
    while offset < len(raw):
        pending = raw[offset : offset + 64 * 1024]
        offset += len(pending)
        while pending:
            room = limit + 1 - len(output)
            if room <= 0:
                raise SaveTooLargeError(f"解压后的存档超过安全上限 {limit:,} 字节")
            output.extend(decoder.decompress(pending, room))
            if len(output) > limit:
                raise SaveTooLargeError(f"解压后的存档超过安全上限 {limit:,} 字节")
            pending = decoder.unconsumed_tail
    room = limit + 1 - len(output)
    if room <= 0:
        raise SaveTooLargeError(f"解压后的存档超过安全上限 {limit:,} 字节")
    output.extend(decoder.flush(room))
    if len(output) > limit:
        raise SaveTooLargeError(f"解压后的存档超过安全上限 {limit:,} 字节")
    if not decoder.eof:
        raise zlib.error("compressed stream ended before end-of-stream marker")
    return bytes(output)


def _decode_payload(raw: bytes, limit: int) -> tuple[bytes, str]:
    if _looks_like_xml(raw):
        return raw, "none"

    attempts = ((31, "gzip"), (15, "zlib"), (-15, "deflate"))
    errors: list[str] = []
    for wbits, label in attempts:
        try:
            expanded = _decompress_capped(raw, wbits, limit)
            if _looks_like_xml(expanded):
                return expanded, label
            errors.append(f"{label}: 解压成功但内容不是 XML")
        except SaveTooLargeError:
            raise
        except zlib.error as exc:
            errors.append(f"{label}: {exc}")
    raise SaveFormatError("文件既不是 XML，也不是受支持的 gzip/zlib/deflate 存档；" + "；".join(errors))


def _parse_xml(xml_bytes: bytes) -> ElementTree.Element:
    if _FORBIDDEN_XML_RE.search(xml_bytes):
        raise SaveFormatError("出于安全考虑，不读取包含 DOCTYPE/ENTITY 声明的 XML")
    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError as exc:
        line, column = getattr(exc, "position", ("?", "?"))
        raise SaveFormatError(f"XML 解析失败（第 {line} 行，第 {column} 列）：{exc}") from exc
    if local_name(root.tag) != "SaveGame":
        actual = local_name(root.tag)
        hint = "（这似乎是 SaveGameInfo 摘要，不是完整存档）" if actual == "Farmer" else ""
        raise SaveFormatError(f"XML 根节点是 {actual!r}，预期为 'SaveGame'{hint}")
    return root


def _candidate_files(directory: Path) -> list[Path]:
    files = [path for path in directory.iterdir() if path.is_file()]

    def rank(path: Path) -> tuple[int, str]:
        name = path.name
        if name == directory.name:
            score = 0
        elif name not in {"SaveGameInfo", "SaveGameInfo_old"} and not name.endswith("_old"):
            score = 1
        elif name.endswith("_old") and name != "SaveGameInfo_old":
            score = 2
        else:
            score = 3
        return score, name.lower()

    return sorted(files, key=rank)


def _safe_upload_source(source_name: str) -> Path:
    """Return a display-only basename that cannot escape into a filesystem path."""

    basename = re.split(r"[/\\]+", str(source_name))[-1]
    basename = _UNSAFE_UPLOAD_NAME_RE.sub("_", basename).strip(" .")
    if not basename:
        basename = "uploaded_save"
    return Path(basename[:255])


def load_save_bytes(
    raw: bytes,
    source_name: str,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> LoadedSave:
    """Load a browser-style upload entirely from memory without writing a file."""

    if len(raw) > max_bytes:
        raise SaveTooLargeError(f"输入文件超过安全上限 {max_bytes:,} 字节")
    xml_bytes, compression = _decode_payload(raw, max_bytes)
    root = _parse_xml(xml_bytes)
    return LoadedSave(
        root=root,
        source=_safe_upload_source(source_name),
        source_kind="upload",
        compression=compression,
        compressed_bytes=len(raw),
        xml_bytes=len(xml_bytes),
        sha256=hashlib.sha256(raw).hexdigest(),
    )


def load_save(path: str | Path, max_bytes: int = DEFAULT_MAX_BYTES) -> LoadedSave:
    """Load a full save file, or discover one inside a save directory."""

    source = Path(path).expanduser()
    if not source.exists():
        raise SaveNotFoundError(f"路径不存在：{source}")
    candidates = _candidate_files(source) if source.is_dir() else [source]
    if not candidates:
        raise SaveNotFoundError(f"目录中没有文件：{source}")

    failures: list[str] = []
    for candidate in candidates:
        try:
            size = candidate.stat().st_size
            if size > max_bytes:
                raise SaveTooLargeError(f"输入文件超过安全上限 {max_bytes:,} 字节")
            raw = candidate.read_bytes()
            xml_bytes, compression = _decode_payload(raw, max_bytes)
            root = _parse_xml(xml_bytes)
            return LoadedSave(
                root=root,
                source=candidate.resolve(),
                source_kind="directory" if source.is_dir() else "file",
                compression=compression,
                compressed_bytes=len(raw),
                xml_bytes=len(xml_bytes),
                sha256=hashlib.sha256(raw).hexdigest(),
            )
        except (OSError, SaveFormatError, SaveTooLargeError) as exc:
            failures.append(f"{candidate.name}: {exc}")
            if not source.is_dir() or isinstance(exc, SaveTooLargeError):
                raise
    preview = "；".join(failures[:5])
    raise SaveNotFoundError(f"目录中未找到可读取的完整存档。尝试结果：{preview}")
