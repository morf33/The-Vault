from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox


VIDEO_EXTENSIONS = {
    ".mp4",
    ".m4v",
    ".mov",
    ".mkv",
    ".avi",
    ".mpg",
    ".mpeg",
    ".wmv",
    ".ts",
    ".m2ts",
    ".webm",
}

FFPROBE_CANDIDATES = (
    "ffprobe",
    r"C:\ffmpeg\bin\ffprobe.exe",
)

MP4_CODEC_MAP = {
    "avc1": "H.264",
    "avc3": "H.264",
    "h264": "H.264",
    "x264": "H.264",
    "hev1": "H.265",
    "hvc1": "H.265",
    "hev2": "H.265",
    "dvh1": "H.265",
    "dvhe": "H.265",
}

AVI_CODEC_MAP = {
    "H264": "H.264",
    "X264": "H.264",
    "AVC1": "H.264",
    "HEVC": "H.265",
    "H265": "H.265",
    "X265": "H.265",
}

FFPROBE_CODEC_MAP = {
    "h264": "H.264",
    "avc1": "H.264",
    "hevc": "H.265",
    "h265": "H.265",
    "hev1": "H.265",
    "hvc1": "H.265",
}

PROBE_ISSUES: dict[Path, list[str]] = {}


@dataclass
class ScanRow:
    relative_path: str
    item_type: str
    codec: str


@dataclass
class ResolutionRow:
    relative_path: str
    item_type: str
    resolution: str


def is_video_file(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTENSIONS


def record_probe_issue(path: Path, issue: str) -> None:
    issues = PROBE_ISSUES.setdefault(path, [])
    if issue not in issues:
        issues.append(issue)


def consume_probe_issues(path: Path) -> list[str]:
    return PROBE_ISSUES.pop(path, [])


def clear_probe_issues() -> None:
    PROBE_ISSUES.clear()


def run_ffprobe_command(args: list[str]) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, object] = {
        "capture_output": True,
        "text": True,
        "check": False,
    }

    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        kwargs["startupinfo"] = startupinfo
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

    return subprocess.run(args, **kwargs)


def sniff_codec(path: Path) -> str:
    if not is_video_file(path):
        return "Not video"

    ffprobe_path = find_ffprobe()
    if ffprobe_path:
        codec = detect_codec_with_ffprobe(ffprobe_path, path)
        if codec != "Unknown":
            return codec

    suffix = path.suffix.lower()

    try:
        if suffix in {".mp4", ".m4v", ".mov"}:
            codec = detect_mp4_codec(path)
        elif suffix == ".mkv":
            codec = detect_mkv_codec(path)
        elif suffix == ".avi":
            codec = detect_avi_codec(path)
        else:
            codec = "Unknown"
    except OSError:
        return "Unreadable"

    if codec == "Unknown":
        codec = filename_hint(path)

    return codec


def detect_codec_with_ffprobe(ffprobe_path: str, path: Path) -> str:
    completed = run_ffprobe_command(
        [
            ffprobe_path,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name",
            "-of",
            "json",
            str(path),
        ]
    )

    if completed.returncode != 0 or not completed.stdout.strip():
        return "Unknown"

    try:
        payload = json.loads(completed.stdout)
    except (json.JSONDecodeError, ValueError):
        # Some broken files can make ffprobe emit absurdly large numeric fields.
        # Treat that metadata as unusable instead of aborting the whole scan.
        record_probe_issue(path, "bad ffprobe codec metadata")
        return "Unknown"

    streams = payload.get("streams", [])
    if not streams:
        return "Unknown"

    codec_name = streams[0].get("codec_name")
    if not isinstance(codec_name, str):
        return "Unknown"

    return FFPROBE_CODEC_MAP.get(codec_name.lower(), "Unknown")


def sniff_resolution(path: Path) -> str:
    if not is_video_file(path):
        return "Not video"

    try:
        width, height = detect_video_resolution(path)
    except OSError:
        return "Unreadable"

    if width > 0 and height > 0:
        return classify_resolution(width, height)

    return filename_resolution_hint(path)


def detect_mp4_codec(path: Path) -> str:
    with path.open("rb") as handle:
        data = handle.read(1024 * 1024)

    for marker, codec_name in MP4_CODEC_MAP.items():
        if marker.encode("ascii") in data:
            return codec_name

    return "Unknown"


def detect_video_resolution(path: Path) -> tuple[int, int]:
    ffprobe_path = find_ffprobe()
    if ffprobe_path:
        width, height = detect_resolution_with_ffprobe(ffprobe_path, path)
        if width > 0 and height > 0:
            return width, height

    suffix = path.suffix.lower()
    if suffix in {".mp4", ".m4v", ".mov"}:
        return detect_mp4_resolution(path)
    if suffix == ".mkv":
        return detect_mkv_resolution(path)
    if suffix == ".avi":
        return detect_avi_resolution(path)
    return 0, 0


def find_ffprobe() -> str | None:
    for candidate in FFPROBE_CANDIDATES:
        try:
            completed = run_ffprobe_command([candidate, "-version"])
        except OSError:
            continue

        if completed.returncode == 0:
            return candidate

    return None


def detect_resolution_with_ffprobe(ffprobe_path: str, path: Path) -> tuple[int, int]:
    completed = run_ffprobe_command(
        [
            ffprobe_path,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(path),
        ]
    )

    if completed.returncode != 0 or not completed.stdout.strip():
        return 0, 0

    try:
        payload = json.loads(completed.stdout)
    except (json.JSONDecodeError, ValueError):
        # Keep one malformed ffprobe response from breaking the whole folder scan.
        record_probe_issue(path, "bad ffprobe resolution metadata")
        return 0, 0

    streams = payload.get("streams", [])
    if not streams:
        return 0, 0

    stream = streams[0]
    width = stream.get("width") or 0
    height = stream.get("height") or 0
    if not isinstance(width, int) or not isinstance(height, int):
        return 0, 0

    return width, height


def read_ebml_vint(data: bytes, offset: int) -> tuple[int, int] | None:
    if offset >= len(data):
        return None

    first = data[offset]
    mask = 0x80
    length = 1

    while length <= 8 and not (first & mask):
        mask >>= 1
        length += 1

    if length > 8 or offset + length > len(data):
        return None

    value = first & (mask - 1)
    for index in range(1, length):
        value = (value << 8) | data[offset + index]

    return value, length


def detect_mkv_codec(path: Path) -> str:
    with path.open("rb") as handle:
        data = handle.read(4 * 1024 * 1024)

    marker = b"\x86"
    offset = 0

    while True:
        position = data.find(marker, offset)
        if position == -1:
            return "Unknown"

        size_info = read_ebml_vint(data, position + 1)
        if not size_info:
            return "Unknown"

        size, size_length = size_info
        start = position + 1 + size_length
        end = start + size

        if end > len(data):
            return "Unknown"

        try:
            codec_id = data[start:end].decode("ascii", errors="ignore")
        except UnicodeDecodeError:
            codec_id = ""

        if "V_MPEG4/ISO/AVC" in codec_id:
            return "H.264"
        if "V_MPEGH/ISO/HEVC" in codec_id:
            return "H.265"

        offset = end


def detect_avi_codec(path: Path) -> str:
    with path.open("rb") as handle:
        data = handle.read(1024 * 1024)

    if len(data) < 64 or data[0:4] != b"RIFF" or data[8:12] != b"AVI ":
        return "Unknown"

    for marker, codec_name in AVI_CODEC_MAP.items():
        if marker.encode("ascii") in data:
            return codec_name

    strh_index = data.find(b"strh")
    if strh_index != -1 and strh_index + 16 <= len(data):
        fourcc = data[strh_index + 12:strh_index + 16]
        return AVI_CODEC_MAP.get(fourcc.decode("ascii", errors="ignore"), "Unknown")

    return "Unknown"


def detect_mp4_resolution(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        data = handle.read(4 * 1024 * 1024)

    offset = 0
    while offset + 8 <= len(data):
        atom_size = int.from_bytes(data[offset:offset + 4], "big")
        atom_type = data[offset + 4:offset + 8]

        if atom_size < 8:
            break

        atom_end = offset + atom_size
        if atom_end > len(data):
            break

        if atom_type == b"tkhd":
            payload = data[offset + 8:atom_end]
            if len(payload) >= 8:
                width = int.from_bytes(payload[-8:-4], "big") >> 16
                height = int.from_bytes(payload[-4:], "big") >> 16
                if width > 0 and height > 0:
                    return width, height

        offset = atom_end

    return 0, 0


def filename_hint(path: Path) -> str:
    name = path.name.lower()
    if "h265" in name or "x265" in name or "hevc" in name:
        return "H.265 (filename hint)"
    if "h264" in name or "x264" in name or "avc" in name:
        return "H.264 (filename hint)"
    return "Unknown"


def filename_resolution_hint(path: Path) -> str:
    name = path.name.lower()
    if "1080p" in name:
        return "1080p (filename hint)"
    if "720p" in name:
        return "720p (filename hint)"
    return "Unknown"


def detect_mkv_resolution(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        data = handle.read(4 * 1024 * 1024)

    width = 0
    height = 0
    offset = 0

    while offset < len(data):
        if data[offset] == 0xB0:
            size_info = read_ebml_vint(data, offset + 1)
            if not size_info:
                break
            size, size_length = size_info
            start = offset + 1 + size_length
            end = start + size
            if end <= len(data):
                width = int.from_bytes(data[start:end], "big")
        elif data[offset] == 0xBA:
            size_info = read_ebml_vint(data, offset + 1)
            if not size_info:
                break
            size, size_length = size_info
            start = offset + 1 + size_length
            end = start + size
            if end <= len(data):
                height = int.from_bytes(data[start:end], "big")

        if width > 0 and height > 0:
            return width, height

        offset += 1

    return 0, 0


def detect_avi_resolution(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        data = handle.read(1024 * 1024)

    avih_index = data.find(b"avih")
    if avih_index == -1 or avih_index + 48 > len(data):
        return 0, 0

    width = int.from_bytes(data[avih_index + 40:avih_index + 44], "little")
    height = int.from_bytes(data[avih_index + 44:avih_index + 48], "little")
    return width, height


def classify_resolution(width: int, height: int) -> str:
    normalized = sorted((width, height))
    short_edge, long_edge = normalized[0], normalized[1]

    if short_edge == 720 or long_edge == 1280:
        return "720p"
    if short_edge == 1080 or long_edge == 1920:
        return "1080p"

    return f"{width}x{height}"


def scan_folder(target_dir: Path) -> list[ScanRow]:
    rows: list[ScanRow] = []
    rows.append(ScanRow(relative_path=".", item_type="Folder", codec="N/A"))

    for item in sorted(target_dir.rglob("*")):
        relative_path = item.relative_to(target_dir).as_posix()
        if item.is_dir():
            rows.append(ScanRow(relative_path=relative_path, item_type="Folder", codec="N/A"))
            continue

        rows.append(
            ScanRow(
                relative_path=relative_path,
                item_type="File",
                codec=sniff_codec(item),
            )
        )

    return rows


def scan_folder_resolutions(target_dir: Path) -> list[ResolutionRow]:
    rows: list[ResolutionRow] = []

    for item in sorted(target_dir.rglob("*")):
        if not item.is_file() or not is_video_file(item):
            continue

        rows.append(
            ResolutionRow(
                relative_path=item.relative_to(target_dir).as_posix(),
                item_type="File",
                resolution=sniff_resolution(item),
            )
        )

    return rows


def format_report(target_dir: Path, rows: list[ScanRow]) -> str:
    lines = [
        f"Scan folder: {target_dir}",
        f"Scanned at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "Path | Type | Codec",
        "-" * 100,
    ]

    for row in rows:
        lines.append(f"{row.relative_path} | {row.item_type} | {row.codec}")

    return "\n".join(lines) + "\n"


def write_report(target_dir: Path) -> tuple[Path, int]:
    rows = scan_folder(target_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = target_dir / f"{target_dir.name}_codec_scan_{timestamp}.txt"
    output_path.write_text(format_report(target_dir, rows), encoding="utf-8")
    return output_path, len(rows)


def format_resolution_report(target_dir: Path, rows: list[ResolutionRow]) -> str:
    lines = [
        f"Resolution scan folder: {target_dir}",
        f"Scanned at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "Path | Type | Resolution",
        "-" * 100,
    ]

    for row in rows:
        lines.append(f"{row.relative_path} | {row.item_type} | {row.resolution}")

    return "\n".join(lines) + "\n"


def write_resolution_report(target_dir: Path) -> tuple[Path, int]:
    rows = scan_folder_resolutions(target_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = target_dir / f"{target_dir.name}_resolution_scan_{timestamp}.txt"
    output_path.write_text(format_resolution_report(target_dir, rows), encoding="utf-8")
    return output_path, len(rows)


def scan_folder_h264_h265(target_dir: Path) -> list[ScanRow]:
    rows: list[ScanRow] = []

    for item in sorted(target_dir.rglob("*")):
        if not item.is_file() or not is_video_file(item):
            continue

        codec = sniff_codec(item)
        if not (codec.startswith("H.264") or codec.startswith("H.265")):
            continue

        rows.append(
            ScanRow(
                relative_path=item.relative_to(target_dir).as_posix(),
                item_type="File",
                codec=codec,
            )
        )

    return rows


def format_h264_h265_report(target_dir: Path, rows: list[ScanRow]) -> str:
    lines = [
        f"H.264 to H.265 scan folder: {target_dir}",
        f"Scanned at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "Path | Type | Codec",
        "-" * 100,
    ]

    for row in rows:
        lines.append(f"{row.relative_path} | {row.item_type} | {row.codec}")

    return "\n".join(lines) + "\n"


def write_h264_h265_report(target_dir: Path) -> tuple[Path, int]:
    rows = scan_folder_h264_h265(target_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = target_dir / f"{target_dir.name}_h264_h265_scan_{timestamp}.txt"
    output_path.write_text(format_h264_h265_report(target_dir, rows), encoding="utf-8")
    return output_path, len(rows)


def scan_loop() -> int:
    root = tk.Tk()
    root.withdraw()

    try:
        while True:
            selected = filedialog.askdirectory(title="Choose a folder to scan")
            if not selected:
                print("No folder selected. Exiting.")
                return 0

            target_dir = Path(selected)
            output_path, row_count = write_report(target_dir)
            again = messagebox.askyesno(
                "Scan Complete",
                f"Saved report:\n{output_path}\n\nListed {row_count} items.\n\nScan another folder?",
            )
            if not again:
                return 0
    except Exception as exc:
        messagebox.showerror("Error", f"An error occurred:\n{exc}")
        return 1
    finally:
        root.destroy()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scan a folder, list all items, and identify H.264/H.265 video files."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        help="Folder to scan. If omitted, a folder picker opens.",
    )
    args = parser.parse_args()

    if not args.directory:
        return scan_loop()

    target_dir = Path(args.directory).expanduser()

    if not target_dir.exists():
        print(f"Error: '{target_dir}' does not exist.", file=sys.stderr)
        return 1

    if not target_dir.is_dir():
        print(f"Error: '{target_dir}' is not a folder.", file=sys.stderr)
        return 1

    output_path, row_count = write_report(target_dir)
    print(f"Saved report to: {output_path}")
    print(f"Listed {row_count} items.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
