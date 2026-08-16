"""Command line interface for save discovery, validation, and reporting."""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

from . import __version__
from .errors import StardewSaveError
from .loader import load_save
from .parser import parse_loaded_save
from .reporting import render


def _positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("必须是数字") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("必须大于 0")
    return parsed


def _format_from_output(output: str | None) -> str:
    if output is None:
        return "html"
    if output == "-":
        return "md"
    suffix = Path(output).suffix.lower()
    formats = {".md": "md", ".json": "json", ".html": "html", ".htm": "html"}
    try:
        return formats[suffix]
    except KeyError as exc:
        raise StardewSaveError("无法判断输出格式；文件名请使用 .html、.md 或 .json 后缀") from exc


def _safe_filename(value: str) -> str:
    normalized = re.sub(r"[^\w\u4e00-\u9fff.-]+", "_", value, flags=re.UNICODE).strip("._")
    return normalized[:80] or "stardew_save"


def _write_atomic(path: Path, content: str, force: bool) -> None:
    if path.exists() and not force:
        raise StardewSaveError(f"输出文件已存在：{path}（使用 --force 才会覆盖）")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _report(args: argparse.Namespace) -> int:
    output_format = _format_from_output(args.output)
    max_bytes = int(args.max_size_mb * 1024 * 1024)
    loaded = load_save(args.input, max_bytes=max_bytes)
    document = parse_loaded_save(loaded, redact=args.redact)
    detail = "full" if args.full else "summary"
    content = render(document, output_format, detail=detail)
    if args.output == "-":
        sys.stdout.write(content)
        return 0
    extension = {"md": ".md", "json": ".json", "html": ".html"}[output_format]
    report_name = "详细报告" if detail == "full" else "报告"
    output = Path(args.output) if args.output else Path.cwd() / f"{_safe_filename(document['save']['farm_name'])}_{report_name}{extension}"
    _write_atomic(output.resolve(), content, args.force)
    print(f"报告已生成：{output.resolve()}")
    print(f"格式：{output_format}；级别：{'详细' if detail == 'full' else '摘要'}；玩家：{document['save']['player_count']}；游戏版本：{document['save']['game_version']}")
    return 0


def _validate(args: argparse.Namespace) -> int:
    loaded = load_save(args.input, max_bytes=int(args.max_size_mb * 1024 * 1024))
    document = parse_loaded_save(loaded, redact=args.redact)
    save = document["save"]
    print("存档有效")
    print(f"  文件：{document['metadata']['source']}")
    print(f"  压缩：{document['metadata']['compression']}")
    print(f"  版本：{save['game_version']} {save['game_version_label']}".rstrip())
    print(f"  农场：{save['farm_name']}（{save['farm_type']}）")
    print(f"  日期：第 {save['date']['year']} 年 {save['date']['season_zh']} {save['date']['day']} 日")
    print(f"  玩家：{save['player_count']}")
    print(f"  XML 元素：{document['diagnostics']['element_count']:,}")
    for warning in document["warnings"]:
        print(f"  警告：{warning}")
    return 0


def _standard_roots() -> list[Path]:
    home = Path.home()
    roots = [
        home / ".config" / "StardewValley" / "Saves",
        home / "AppData" / "Roaming" / "StardewValley" / "Saves",
        home / "Library" / "Application Support" / "StardewValley" / "Saves",
    ]
    appdata = os.environ.get("APPDATA")
    if appdata:
        roots.append(Path(appdata) / "StardewValley" / "Saves")
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        roots.append(Path(xdg) / "StardewValley" / "Saves")
    steam = home / ".local" / "share" / "Steam" / "userdata"
    if steam.is_dir():
        roots.extend(steam.glob("*/413150/remote"))
    # Preserve order while eliminating aliases.
    return list(dict.fromkeys(path.expanduser() for path in roots))


def _find(args: argparse.Namespace) -> int:
    roots = [Path(args.root).expanduser()] if args.root else _standard_roots()
    found = 0
    for root in roots:
        if not root.is_dir():
            continue
        candidates = [root] if any(path.is_file() for path in root.iterdir()) else [path for path in root.iterdir() if path.is_dir()]
        for candidate in sorted(candidates):
            try:
                loaded = load_save(candidate, max_bytes=int(args.max_size_mb * 1024 * 1024))
                document = parse_loaded_save(loaded, redact=args.redact)
            except (StardewSaveError, OSError):
                continue
            save = document["save"]
            date = save["date"]
            print(f"{loaded.source}\t{save['farm_name']}\t{save['game_version']}\tY{date['year']} {date['season']} {date['day']}\t{save['player_count']}P")
            found += 1
    if not found:
        print("未找到存档。可使用：stardew-save find <目录>", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stardew-save",
        description="读取星露谷物语存档并生成双语中文报告。",
        epilog="默认生成精简 HTML；加 --full 展开详情。辅助命令：stardew-save validate 存档、stardew-save find [目录]。",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("input", help="完整存档文件，或包含它的存档目录")
    parser.add_argument("-o", "--output", help="输出文件；格式由 .html、.md 或 .json 后缀决定，- 表示输出 Markdown")
    parser.add_argument("--full", action="store_true", help="生成详细报告；默认生成易读摘要")
    parser.add_argument("--redact", action="store_true", help="隐藏姓名、路径、多人 ID 等隐私信息")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的输出文件")
    parser.add_argument("--max-size-mb", type=_positive_float, default=64.0, help="存档安全上限，默认 64 MiB")
    parser.set_defaults(handler=_report)
    return parser


def _validate_parser() -> argparse.ArgumentParser:
    validate = argparse.ArgumentParser(
        prog="stardew-save validate",
        description="验证存档并显示基本信息，不生成报告。",
    )
    validate.add_argument("input", help="完整存档文件，或包含它的存档目录")
    validate.add_argument("--redact", action="store_true", help="隐藏个人信息")
    validate.add_argument("--max-size-mb", type=_positive_float, default=64.0)
    validate.set_defaults(handler=_validate)
    return validate


def _find_parser() -> argparse.ArgumentParser:
    find = argparse.ArgumentParser(
        prog="stardew-save find",
        description="在系统默认位置或指定目录中查找存档。",
    )
    find.add_argument("root", nargs="?", help="自定义搜索目录")
    find.add_argument("--redact", action="store_true", help="隐藏个人信息")
    find.add_argument("--max-size-mb", type=_positive_float, default=64.0)
    find.set_defaults(handler=_find)
    return find


def _parse_args(arguments: list[str]) -> argparse.Namespace:
    if arguments[:1] == ["validate"]:
        return _validate_parser().parse_args(arguments[1:])
    if arguments[:1] == ["find"]:
        return _find_parser().parse_args(arguments[1:])
    return build_parser().parse_args(arguments)


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    args = _parse_args(arguments)
    try:
        return int(args.handler(args))
    except StardewSaveError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"文件系统错误：{exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
