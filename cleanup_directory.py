from __future__ import annotations

import argparse
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox


ONE_MB = 1_048_576


def pick_directory() -> Path | None:
    root = tk.Tk()
    root.withdraw()
    try:
        selected = filedialog.askdirectory(title="Choose a directory to clean")
        if not selected:
            return None
        return Path(selected)
    finally:
        root.destroy()


def delete_small_files(target_dir: Path, size_limit: int = ONE_MB) -> list[Path]:
    deleted: list[Path] = []
    for item in sorted(target_dir.rglob("*")):
        if item.is_file() and item.stat().st_size < size_limit:
            item.unlink()
            deleted.append(item)
    return deleted


def format_size_label(size_limit_bytes: int) -> str:
    size_in_mb = size_limit_bytes / ONE_MB
    if size_in_mb.is_integer():
        return f"{int(size_in_mb)} MB"
    return f"{size_in_mb:.2f} MB"


def delete_empty_folders(target_dir: Path) -> list[Path]:
    deleted: list[Path] = []
    folders = sorted((path for path in target_dir.rglob("*") if path.is_dir()), key=lambda p: len(p.parts), reverse=True)

    for folder in folders:
        try:
            next(folder.iterdir())
        except StopIteration:
            folder.rmdir()
            deleted.append(folder)

    return deleted


def format_results(target_dir: Path, deleted_files: list[Path], deleted_folders: list[Path], size_limit: int | None = None) -> str:
    lines = [f"Cleanup completed for: {target_dir}", ""]
    size_label = format_size_label(size_limit) if size_limit is not None else None

    if size_label and deleted_files:
        lines.append(f"Deleted files under {size_label}:")
        for path in deleted_files:
            lines.append(f"- {path}")
        lines.append("")
    elif size_label:
        lines.append(f"No files under {size_label} were deleted.")
        lines.append("")

    if deleted_folders:
        lines.append("Deleted empty folders:")
        for path in deleted_folders:
            lines.append(f"- {path}")
    else:
        lines.append("No empty folders were deleted.")

    return "\n".join(lines)


def run_cleanup(target_dir: Path, remove_small_files: bool, size_limit: int = ONE_MB) -> tuple[list[Path], list[Path]]:
    deleted_files: list[Path] = []
    if remove_small_files:
        deleted_files = delete_small_files(target_dir, size_limit)

    deleted_folders = delete_empty_folders(target_dir)
    return deleted_files, deleted_folders


def prompt_size_limit_mb(parent: tk.Tk | None = None, initial_value: float = 1.0) -> int | None:
    owner = parent or tk.Tk()
    created_root = parent is None
    if created_root:
        owner.withdraw()

    result: dict[str, int | None] = {"size_limit": None}

    dialog = tk.Toplevel(owner)
    dialog.title("Delete Small Files")
    dialog.resizable(False, False)
    dialog.transient(owner)
    dialog.grab_set()

    container = tk.Frame(dialog, padx=14, pady=14)
    container.pack(fill="both", expand=True)

    tk.Label(
        container,
        text="Delete files smaller than:",
        justify="left",
        anchor="w",
    ).pack(fill="x", pady=(0, 10))

    preset_row = tk.Frame(container)
    preset_row.pack(fill="x", pady=(0, 10))

    def choose_preset(size_mb: float) -> None:
        result["size_limit"] = max(1, int(size_mb * ONE_MB))
        dialog.destroy()

    for index, size_mb in enumerate((1, 5, 10, 50, 100)):
        tk.Button(
            preset_row,
            text=f"{size_mb} MB",
            width=9,
            command=lambda value=size_mb: choose_preset(float(value)),
        ).grid(row=0, column=index, padx=(0 if index == 0 else 6, 0))

    custom_row = tk.Frame(container)
    custom_row.pack(fill="x")

    tk.Label(custom_row, text="Custom MB:").pack(side="left")
    value_var = tk.StringVar(value=f"{initial_value:g}")
    entry = tk.Entry(custom_row, textvariable=value_var, width=10)
    entry.pack(side="left", padx=(8, 8))
    entry.focus_set()
    entry.selection_range(0, "end")

    error_label = tk.Label(custom_row, text="", fg="#b00020")
    error_label.pack(side="left")

    def submit_custom() -> None:
        try:
            size_in_mb = float(value_var.get())
        except ValueError:
            error_label.configure(text="Enter a number.")
            return

        if size_in_mb <= 0:
            error_label.configure(text="Must be greater than 0.")
            return

        result["size_limit"] = max(1, int(size_in_mb * ONE_MB))
        dialog.destroy()

    entry.bind("<Return>", lambda _event: submit_custom())

    button_row = tk.Frame(container)
    button_row.pack(fill="x", pady=(12, 0))

    tk.Button(button_row, text="Use Custom", width=12, command=submit_custom).pack(side="left")
    tk.Button(button_row, text="Cancel", width=10, command=dialog.destroy).pack(side="right")

    dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
    dialog.wait_window()

    if created_root:
        owner.destroy()

    return result["size_limit"]


def run_gui() -> int:
    target_dir = pick_directory()
    if not target_dir:
        print("No directory selected. Exiting.")
        return 0

    root = tk.Tk()
    root.withdraw()
    try:
        remove_small_files = messagebox.askyesno(
            "Delete Small Files",
            "Do you also want to delete files smaller than a size you choose?",
        )

        size_limit: int | None = None
        if remove_small_files:
            size_limit = prompt_size_limit_mb(root)
            if size_limit is None:
                print("Cleanup canceled before deleting small files.")
                return 0

        deleted_files, deleted_folders = run_cleanup(target_dir, remove_small_files, size_limit or ONE_MB)
        summary = format_results(target_dir, deleted_files, deleted_folders, size_limit)

        print(summary)
        messagebox.showinfo(
            "Cleanup Complete",
            f"Deleted {len(deleted_folders)} empty folders and {len(deleted_files)} small files.",
        )
        return 0
    except Exception as exc:
        messagebox.showerror("Error", f"An error occurred:\n{exc}")
        return 1
    finally:
        root.destroy()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Delete empty folders and optionally remove files smaller than 1 MB."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        help="Directory to clean. If omitted, a folder picker opens.",
    )
    parser.add_argument(
        "--delete-small-files",
        action="store_true",
        help="Delete files smaller than the selected size before removing empty folders.",
    )
    parser.add_argument(
        "--size-mb",
        type=float,
        default=1.0,
        help="Size threshold in MB for deleting small files when --delete-small-files is used.",
    )
    args = parser.parse_args()

    if not args.directory:
        return run_gui()

    target_dir = Path(args.directory).expanduser()

    if not target_dir.exists():
        print(f"Error: '{target_dir}' does not exist.", file=sys.stderr)
        return 1

    if not target_dir.is_dir():
        print(f"Error: '{target_dir}' is not a directory.", file=sys.stderr)
        return 1

    size_limit = max(1, int(args.size_mb * ONE_MB))
    deleted_files, deleted_folders = run_cleanup(target_dir, args.delete_small_files, size_limit)
    print(format_results(target_dir, deleted_files, deleted_folders, size_limit if args.delete_small_files else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
