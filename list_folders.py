import argparse
from datetime import datetime
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox


def list_folders(directory: Path) -> list[Path]:
    return sorted(item for item in directory.iterdir() if item.is_dir())


def count_files(directory: Path) -> int:
    return sum(1 for item in directory.iterdir() if item.is_file())


def folder_size_bytes(directory: Path) -> int:
    total = 0
    for item in directory.rglob("*"):
        if not item.is_file():
            continue
        try:
            total += item.stat().st_size
        except OSError:
            continue
    return total


def format_size(size_bytes: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(size_bytes)
    unit_index = 0

    while size >= 1024 and unit_index < len(units) - 1:
        size /= 1024
        unit_index += 1

    if unit_index == 0:
        return f"{int(size)} {units[unit_index]}"
    return f"{size:.2f} {units[unit_index]}"


def unique_output_path(directory: Path, base_name: str) -> Path:
    candidate = directory / f"{base_name}.txt"
    index = 1

    while candidate.exists():
        candidate = directory / f"{base_name}_{index}.txt"
        index += 1

    return candidate


def write_folder_list(
    directory: Path,
    include_file_count: bool = False,
    include_folder_size: bool = False,
) -> tuple[Path, int]:
    folders = list_folders(directory)
    date_suffix = datetime.now().strftime("%Y-%m-%d")
    output_path = unique_output_path(directory, f"{directory.name}_{date_suffix}")
    lines: list[str] = []

    for folder in folders:
        if include_folder_size:
            lines.append(f"{folder.name}\\{format_size(folder_size_bytes(folder))}\n")
        elif include_file_count:
            lines.append(f"{folder.name}\\{count_files(folder)} files\n")
        else:
            lines.append(f"{folder.name}\n")

    output_path.write_text("".join(lines), encoding="utf-8")
    return output_path, len(folders)


def write_folder_total(directory: Path) -> tuple[Path, int]:
    folders = list_folders(directory)
    date_suffix = datetime.now().strftime("%Y-%m-%d")
    output_path = unique_output_path(directory, f"{directory.name}_folder_total_{date_suffix}")
    total = len(folders)
    output_path.write_text(f"Total folders: {total}\n", encoding="utf-8")
    return output_path, total


def run_gui() -> int:
    root = tk.Tk()
    root.withdraw()

    try:
        while True:
            target_dir = filedialog.askdirectory(title="Select Directory to Scan")

            if not target_dir:
                print("No directory selected. Exiting.")
                return 0

            output_path, folder_count = write_folder_list(Path(target_dir))
            scan_another = messagebox.askyesno(
                "Success",
                f"Found {folder_count} folders.\nSaved to: {output_path.name}\n\nScan another folder?",
            )

            if not scan_another:
                return 0

        return 0
    except Exception as exc:
        messagebox.showerror("Error", f"An error occurred: {exc}")
        return 1
    finally:
        root.destroy()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="List folders in a directory or save them to folder_list.txt."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        help="Directory to inspect. If omitted, the folder picker opens.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write folder names to folder_list.txt in the target directory.",
    )
    args = parser.parse_args()

    if not args.directory:
        return run_gui()

    target = Path(args.directory).expanduser()

    if not target.exists():
        print(f"Error: '{target}' does not exist.", file=sys.stderr)
        return 1

    if not target.is_dir():
        print(f"Error: '{target}' is not a directory.", file=sys.stderr)
        return 1

    if args.write:
        output_path, folder_count = write_folder_list(target)
        print(f"Saved {folder_count} folders to '{output_path}'.")
        return 0

    folders = list_folders(target)

    if not folders:
        print("No folders found.")
        return 0

    for folder in folders:
        print(folder.name)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
