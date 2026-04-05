from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import re
import shutil
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

from cleanup_directory import format_size_label
from cleanup_directory import format_results as format_cleanup_results
from cleanup_directory import prompt_size_limit_mb
from cleanup_directory import run_cleanup
from create_movie_folders import create_movie_folders
from list_folders import write_folder_list
from list_folders import write_folder_total
from scan_video_codecs import is_video_file
from scan_video_codecs import sniff_codec
from scan_video_codecs import sniff_resolution
from scan_video_codecs import clear_probe_issues
from scan_video_codecs import consume_probe_issues
from scan_video_codecs import write_h264_h265_report
from scan_video_codecs import write_resolution_report
from scan_video_codecs import write_report


class FolderToolsApp:
    SETTINGS_FILE = Path(__file__).with_name("folder_tools_settings.json")
    MOVIE_LIST_FILE = Path(__file__).with_name("movies.txt")

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Media File Organizer")
        self.root.geometry("860x560")
        self.root.minsize(760, 500)

        self.saved_location: Path | None = None
        self.saved_h264_location: Path | None = None
        self.saved_h265_location: Path | None = None
        self.saved_1080p_location: Path | None = None
        self.saved_unknown_location: Path | None = None
        self.compare_second_location: Path | None = None
        self.dark_mode = False
        self.main_location_button: ttk.Button | None = None
        self.compare_first_button: ttk.Button | None = None
        self.compare_second_button: ttk.Button | None = None
        self.h264_location_button: ttk.Button | None = None
        self.h265_location_button: ttk.Button | None = None
        self.unknown_location_button: ttk.Button | None = None
        self.theme_scale: tk.Scale | None = None
        self.theme_label: tk.Label | None = None
        self.main_location_label: tk.Label | None = None
        self.location_label: tk.Label | None = None
        self.h264_location_label: tk.Label | None = None
        self.h265_location_label: tk.Label | None = None
        self.resolution_1080p_location_label: tk.Label | None = None
        self.unknown_location_label: tk.Label | None = None
        self.compare_location_label: tk.Label | None = None
        self.status_label: tk.Label | None = None
        self.progress_bar: ttk.Progressbar | None = None
        self.progress_value = 0
        self.progress_after_id: str | None = None
        self.style = ttk.Style(self.root)
        self.is_busy = False

        self.configure_styles()
        self.build_ui()
        self.load_saved_settings()

    def get_theme_palette(self) -> dict[str, str]:
        if self.dark_mode:
            return {
                "root_bg": "#17181c",
                "surface_bg": "#20242b",
                "surface_alt_bg": "#262b33",
                "border": "#4a505c",
                "text": "#f2f4f8",
                "muted_text": "#c7ccd6",
                "input_bg": "#111318",
                "input_fg": "#eef2f7",
                "button_bg": "#38465a",
                "button_active": "#44556d",
                "folder_unset_fg": "#ffb3b3",
                "folder_unset_bg": "#5f3030",
                "folder_unset_active": "#734040",
                "folder_set_fg": "#baf5c6",
                "folder_set_bg": "#1d5a33",
                "folder_set_active": "#277244",
                "danger_fg": "#ffc8c8",
                "danger_bg": "#6b2d2d",
                "danger_active": "#7c3a3a",
                "progress_trough": "#111318",
                "progress_fill": "#78a6ff",
                "slider_bg": "#20242b",
                "slider_trough": "#111318",
                "slider_active": "#78a6ff",
            }
        return {
            "root_bg": "#f3f5f8",
            "surface_bg": "#ffffff",
            "surface_alt_bg": "#f8fafc",
            "border": "#b8c1cc",
            "text": "#1f2937",
            "muted_text": "#4b5563",
            "input_bg": "#ffffff",
            "input_fg": "#111827",
            "button_bg": "#e6edf9",
            "button_active": "#d7e3f7",
            "folder_unset_fg": "#7a1f1f",
            "folder_unset_bg": "#f5d6d6",
            "folder_unset_active": "#efc4c4",
            "folder_set_fg": "#1f5f2a",
            "folder_set_bg": "#d8f0dc",
            "folder_set_active": "#c6e7cc",
            "danger_fg": "#7a1f1f",
            "danger_bg": "#f3dddd",
            "danger_active": "#ebcaca",
            "progress_trough": "#dce3ed",
            "progress_fill": "#5b8def",
            "slider_bg": "#f3f5f8",
            "slider_trough": "#d6dde8",
            "slider_active": "#5b8def",
        }

    def configure_styles(self) -> None:
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        palette = self.get_theme_palette()

        self.style.configure(".", background=palette["root_bg"], foreground=palette["text"])
        self.style.configure("TFrame", background=palette["root_bg"])
        self.style.configure(
            "TLabelframe",
            background=palette["surface_bg"],
            bordercolor=palette["border"],
            relief="solid",
            borderwidth=1,
        )
        self.style.configure("TLabelframe.Label", background=palette["root_bg"], foreground=palette["text"])
        self.style.configure("TLabel", background=palette["root_bg"], foreground=palette["text"])
        self.style.configure("TNotebook", background=palette["root_bg"], borderwidth=0)
        self.style.configure(
            "TNotebook.Tab",
            background=palette["button_bg"],
            foreground="#ffd400",
            padding=(12, 7),
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", palette["surface_bg"]), ("active", palette["button_active"])],
            foreground=[("selected", "#ffd400"), ("active", "#ffd400")],
        )
        self.style.configure("TScrollbar", background=palette["surface_alt_bg"], troughcolor=palette["input_bg"])
        self.style.configure(
            "TProgressbar",
            background=palette["progress_fill"],
            troughcolor=palette["progress_trough"],
            bordercolor=palette["border"],
            lightcolor=palette["progress_fill"],
            darkcolor=palette["progress_fill"],
        )

        self.style.configure(
            "App.TButton",
            padding=(12, 7),
            font=("Segoe UI", 9),
            foreground=palette["text"],
            background=palette["button_bg"],
            borderwidth=1,
            relief="solid",
        )
        self.style.map("App.TButton", background=[("active", palette["button_active"])])

        self.style.configure(
            "FolderUnset.TButton",
            padding=(12, 7),
            font=("Segoe UI", 9, "bold"),
            foreground=palette["folder_unset_fg"],
            background=palette["folder_unset_bg"],
            borderwidth=1,
            relief="solid",
        )
        self.style.map("FolderUnset.TButton", background=[("active", palette["folder_unset_active"])])

        self.style.configure(
            "FolderSet.TButton",
            padding=(12, 7),
            font=("Segoe UI", 9, "bold"),
            foreground=palette["folder_set_fg"],
            background=palette["folder_set_bg"],
            borderwidth=1,
            relief="solid",
        )
        self.style.map("FolderSet.TButton", background=[("active", palette["folder_set_active"])])

        self.style.configure(
            "Danger.TButton",
            padding=(12, 7),
            font=("Segoe UI", 9),
            foreground=palette["danger_fg"],
            background=palette["danger_bg"],
            borderwidth=1,
            relief="solid",
        )
        self.style.map("Danger.TButton", background=[("active", palette["danger_active"])])
        self.style.configure(
            "CompareRight.Treeview",
            font=tkfont.nametofont("TkDefaultFont").copy(),
            background=palette["input_bg"],
            fieldbackground=palette["input_bg"],
            foreground=palette["text"],
        )
        self.style.configure(
            "Treeview",
            background=palette["input_bg"],
            fieldbackground=palette["input_bg"],
            foreground=palette["text"],
            bordercolor=palette["border"],
        )
        self.style.map("Treeview", background=[("selected", palette["button_bg"])], foreground=[("selected", palette["text"])])

    def apply_theme(self) -> None:
        self.configure_styles()
        self.apply_theme_to_widget(self.root)
        self.update_compare_location_label()
        self.update_saved_destination_labels()
        self.update_location_button_colors()

    def apply_theme_to_widget(self, widget: tk.Misc) -> None:
        palette = self.get_theme_palette()
        parent_bg = palette["root_bg"]
        master = getattr(widget, "master", None)
        if master is not None and hasattr(master, "cget"):
            try:
                parent_bg = master.cget("bg")
            except tk.TclError:
                parent_bg = palette["root_bg"]
        if isinstance(widget, (tk.Tk, tk.Toplevel, tk.Frame)):
            widget.configure(bg=parent_bg if not isinstance(widget, (tk.Tk, tk.Toplevel)) else palette["root_bg"])
        elif isinstance(widget, tk.LabelFrame):
            widget.configure(bg=palette["surface_bg"], fg=palette["text"], highlightbackground=palette["border"])
        elif isinstance(widget, tk.Label):
            widget.configure(bg=parent_bg, fg=palette["text"])
        elif isinstance(widget, tk.Scale):
            widget.configure(
                bg=parent_bg,
                fg=palette["text"],
                activebackground=palette["slider_active"],
                troughcolor=palette["slider_trough"],
                highlightbackground=parent_bg,
            )
        elif isinstance(widget, tk.Listbox):
            widget.configure(
                bg=palette["input_bg"],
                fg=palette["input_fg"],
                selectbackground=palette["button_bg"],
                selectforeground=palette["text"],
            )
        elif isinstance(widget, (tk.Text, scrolledtext.ScrolledText)):
            widget.configure(
                bg=palette["input_bg"],
                fg=palette["input_fg"],
                insertbackground=palette["text"],
                selectbackground=palette["button_bg"],
                selectforeground=palette["text"],
            )
        elif isinstance(widget, tk.Scrollbar):
            widget.configure(
                bg=palette["surface_alt_bg"],
                activebackground=palette["button_active"],
                troughcolor=palette["input_bg"],
            )

        for child in widget.winfo_children():
            self.apply_theme_to_widget(child)

    def on_theme_scale(self, value: str) -> None:
        new_mode = float(value) >= 0.5
        if self.dark_mode == new_mode:
            return
        self.dark_mode = new_mode
        self.save_settings()
        self.apply_theme()

    def build_ui(self) -> None:
        container = tk.Frame(self.root, padx=16, pady=16)
        container.pack(fill="both", expand=True)

        header_row = tk.Frame(container)
        header_row.pack(fill="x")

        title_block = tk.Frame(header_row)
        title_block.pack(side="left", fill="x", expand=True)

        title = tk.Label(title_block, text="Media File Organizer", font=("Segoe UI", 16, "bold"))
        title.pack(anchor="w")

        subtitle = tk.Label(
            title_block,
            text="Set one folder for all tools, then press any button to run that action on the saved location.",
            font=("Segoe UI", 10),
            justify="left",
        )
        subtitle.pack(anchor="w", pady=(4, 14))

        controls_block = tk.Frame(header_row)
        controls_block.pack(side="right", anchor="ne")

        ttk.Button(
            controls_block,
            text="Help",
            width=12,
            style="App.TButton",
            command=self.show_help_summary,
        ).pack(anchor="e")

        theme_block = tk.Frame(controls_block)
        theme_block.pack(anchor="e", pady=(8, 0))

        self.theme_label = tk.Label(theme_block, text="Light / Dark", font=("Segoe UI", 9, "bold"))
        self.theme_label.pack(anchor="e")

        self.theme_scale = tk.Scale(
            theme_block,
            from_=0,
            to=1,
            orient="horizontal",
            resolution=1,
            showvalue=False,
            length=90,
            sliderlength=28,
            width=14,
            command=self.on_theme_scale,
        )
        self.theme_scale.pack(anchor="e", pady=(4, 0))
        self.theme_scale.set(1 if self.dark_mode else 0)

        self.status_label = tk.Label(
            container,
            text="Status: Ready",
            justify="left",
            anchor="w",
            relief="groove",
            padx=8,
            pady=4,
        )
        self.status_label.pack(fill="x", pady=(0, 12))

        self.progress_bar = ttk.Progressbar(container, mode="determinate", maximum=100, value=0)
        self.progress_bar.pack(fill="x", pady=(0, 12))

        locations_section = tk.LabelFrame(
            container,
            text="Location Section",
            padx=10,
            pady=10,
            bd=1,
            relief="solid",
            font=("Segoe UI", 11, "bold"),
        )
        locations_section.pack(fill="x", pady=(0, 14))

        top_row = tk.Frame(locations_section)
        top_row.pack(fill="x", pady=(0, 10))

        self.main_location_button = ttk.Button(
            top_row,
            text="Main Folder",
            width=12,
            style="FolderUnset.TButton",
            command=lambda: self.run_with_progress("Selecting folder...", self.set_location),
        )
        self.main_location_button.pack(side="left", padx=(0, 8))
        self.h264_location_button = ttk.Button(
            top_row,
            text="H.264",
            width=12,
            style="FolderUnset.TButton",
            command=lambda: self.run_with_progress("Selecting H.264 folder...", self.set_h264_location),
        )
        self.h264_location_button.pack(side="left", padx=8)
        self.h265_location_button = ttk.Button(
            top_row,
            text="H.265",
            width=12,
            style="FolderUnset.TButton",
            command=lambda: self.run_with_progress("Selecting H.265 folder...", self.set_h265_location),
        )
        self.h265_location_button.pack(side="left", padx=8)
        self.unknown_location_button = ttk.Button(
            top_row,
            text="Unknown",
            width=12,
            style="FolderUnset.TButton",
            command=lambda: self.run_with_progress("Selecting Unknown folder...", self.set_unknown_location),
        )
        self.unknown_location_button.pack(side="left", padx=8)
        self.update_location_button_colors()

        self.main_location_label = tk.Label(
            locations_section,
            text="Main Folder Location: Not set",
            justify="left",
            anchor="w",
            wraplength=800,
        )
        self.main_location_label.pack(fill="x")

        self.h264_location_label = tk.Label(
            locations_section,
            text="H.264 Location: Not set",
            justify="left",
            anchor="w",
            wraplength=800,
        )
        self.h264_location_label.pack(fill="x")

        self.h265_location_label = tk.Label(
            locations_section,
            text="H.265 Location: Not set",
            justify="left",
            anchor="w",
            wraplength=800,
        )
        self.h265_location_label.pack(fill="x")

        self.resolution_1080p_location_label = tk.Label(
            locations_section,
            text="1080p Location: Not set",
            justify="left",
            anchor="w",
            wraplength=800,
        )
        self.resolution_1080p_location_label.pack(fill="x")

        self.unknown_location_label = tk.Label(
            locations_section,
            text="Unknown Location: Not set",
            justify="left",
            anchor="w",
            wraplength=800,
        )
        self.unknown_location_label.pack(fill="x", pady=(0, 14))

        compare_section = tk.LabelFrame(
            container,
            text="Compare Section",
            padx=10,
            pady=10,
            bd=1,
            relief="solid",
            font=("Segoe UI", 11, "bold"),
        )
        compare_section.pack(fill="x", pady=(0, 14))

        compare_row = tk.Frame(compare_section)
        compare_row.pack(fill="x", pady=(0, 2))

        self.compare_first_button = ttk.Button(
            compare_row,
            text="Set Folder 1",
            width=16,
            style="FolderUnset.TButton",
            command=lambda: self.run_with_progress("Selecting compare folder 1...", self.set_location),
        )
        self.compare_first_button.pack(side="left", padx=(0, 8))

        self.compare_second_button = ttk.Button(
            compare_row,
            text="Set Folder 2",
            width=16,
            style="FolderUnset.TButton",
            command=lambda: self.run_with_progress("Selecting compare folder 2...", self.set_compare_location),
        )
        self.compare_second_button.pack(side="left", padx=(0, 8))

        ttk.Button(
            compare_row,
            text="Compare 2 Dirs",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Comparing folders...", self.run_find_duplicate_folders_between_directories),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            compare_row,
            text="Move 1 to 2",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving Folder 1 items to Folder 2...", self.run_move_folder1_to_folder2),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            compare_row,
            text="Move 2 to 1",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving Folder 2 items to Folder 1...", self.run_move_folder2_to_folder1),
        ).pack(side="left", padx=(0, 8))

        self.location_label = tk.Label(
            compare_section,
            text="Folder 1: Not set",
            justify="left",
            anchor="w",
            wraplength=800,
        )
        self.location_label.pack(fill="x")

        self.compare_location_label = tk.Label(
            compare_section,
            text="Folder 2: Not set",
            justify="left",
            anchor="w",
            wraplength=800,
        )
        self.compare_location_label.pack(fill="x", pady=(0, 14))

        notebook = ttk.Notebook(container)
        notebook.pack(fill="x", pady=(0, 14))

        main_tools_tab = tk.Frame(notebook)
        radarr_tab = tk.Frame(notebook)
        notebook.add(main_tools_tab, text="Main Tools")
        notebook.add(radarr_tab, text="Radarr")

        scan_section = tk.LabelFrame(
            main_tools_tab,
            text="Scan And Find Section",
            padx=10,
            pady=10,
            bd=1,
            relief="solid",
            font=("Segoe UI", 11, "bold"),
        )
        scan_section.pack(fill="x", pady=(0, 14))

        scan_row = tk.Frame(scan_section)
        scan_row.pack(fill="x", pady=(0, 2))

        ttk.Button(
            scan_row,
            text="List Movies",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Listing movies...", self.run_folder_list),
        ).grid(row=0, column=0, padx=(0, 8), sticky="w")
        ttk.Button(
            scan_row,
            text="List TV Shows",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Listing TV shows...", self.run_tv_show_list),
        ).grid(row=0, column=1, padx=8, sticky="w")
        ttk.Button(
            scan_row,
            text="List Movies + Size",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Listing movies with sizes...", self.run_movie_list_with_size),
        ).grid(row=0, column=2, padx=8, sticky="w")
        ttk.Button(
            scan_row,
            text="Scan Videos",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Scanning videos...", self.run_video_scan),
        ).grid(row=0, column=3, padx=8, sticky="w")
        ttk.Button(
            scan_row,
            text="Find Mixed Videos",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Finding mixed video folders...", self.run_find_mixed_video_folders),
        ).grid(row=0, column=4, padx=8, sticky="w")
        ttk.Button(
            scan_row,
            text="Find Duplicates",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Finding duplicate folders...", self.run_find_duplicate_folders),
        ).grid(row=1, column=0, padx=(0, 8), pady=(8, 0), sticky="w")
        ttk.Button(
            scan_row,
            text="Count Folders",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Counting folders...", self.run_folder_total_report),
        ).grid(row=1, column=1, padx=8, pady=(8, 0), sticky="w")

        scan_row_extra = tk.Frame(scan_section)
        scan_row_extra.pack(fill="x", pady=(6, 0))

        ttk.Button(
            scan_row_extra,
            text="Check 720p/1080p",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Checking video resolutions...", self.run_resolution_scan),
        ).pack(side="left")
        ttk.Button(
            scan_row_extra,
            text="Check H.264 to H.265",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Checking H.264 to H.265 videos...", self.run_h264_h265_scan),
        ).pack(side="left", padx=8)

        cleanup_section = tk.LabelFrame(
            main_tools_tab,
            text="Cleanup Section",
            padx=10,
            pady=10,
            bd=1,
            relief="solid",
            font=("Segoe UI", 11, "bold"),
        )
        cleanup_section.pack(fill="x", pady=(0, 14))

        cleanup_row = tk.Frame(cleanup_section)
        cleanup_row.pack(fill="x")

        ttk.Button(
            cleanup_row,
            text="Clean Directory",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Cleaning directory...", self.run_cleanup_tool),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            cleanup_row,
            text="Folder Each File",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Creating folders for files...", self.run_folder_each_file),
        ).pack(side="left", padx=8)

        move_section = tk.LabelFrame(
            main_tools_tab,
            text="Move Section",
            padx=10,
            pady=10,
            bd=1,
            relief="solid",
            font=("Segoe UI", 11, "bold"),
        )
        move_section.pack(fill="x", pady=(0, 14))

        move_row = tk.Frame(move_section)
        move_row.pack(fill="x")

        ttk.Button(
            move_row,
            text="Move H.264 Folders",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving H.264 folders...", self.run_move_h264_folders),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            move_row,
            text="Move H.265 Folders",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving H.265 folders...", self.run_move_h265_folders),
        ).pack(side="left", padx=8)
        ttk.Button(
            move_row,
            text="Move Unknown Folders",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving unknown codec folders...", self.run_move_unknown_folders),
        ).pack(side="left", padx=8)
        ttk.Button(
            move_row,
            text="Move 1080p Folders",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving 1080p folders...", self.run_move_1080p_folders),
        ).pack(side="left", padx=8)
        ttk.Button(
            move_row,
            text="Move 720p Folders",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving 720p folders...", self.run_move_720p_folders),
        ).pack(side="left", padx=8)
        ttk.Button(
            move_row,
            text="Move Non MP4/MKV",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving folders with non MP4/MKV files...", self.run_move_non_mp4_mkv_folders),
        ).pack(side="left", padx=8)
        ttk.Button(
            move_row,
            text="Move All Folders",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving all folders...", self.run_move_all_folders),
        ).pack(side="left", padx=8)
        ttk.Button(
            move_row,
            text="Find CD1-2",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving CD1/CD2 folders...", self.run_move_cd1_cd2_folders),
        ).pack(side="left", padx=8)
        ttk.Button(
            move_row,
            text="Move AVI Files",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving AVI files...", self.run_move_avi_files),
        ).pack(side="left", padx=8)
        ttk.Button(
            move_row,
            text="Move No Year",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving folders without a year...", self.run_move_folders_without_year),
        ).pack(side="left", padx=8)

        radarr_section = tk.LabelFrame(
            radarr_tab,
            text="Radarr Tools",
            padx=10,
            pady=10,
            bd=1,
            relief="solid",
            font=("Segoe UI", 11, "bold"),
        )
        radarr_section.pack(fill="x", pady=(0, 14))

        radarr_intro = tk.Label(
            radarr_section,
            text="Choose a text file, then create one folder per movie with a dummy.txt placeholder.",
            justify="left",
            anchor="w",
            wraplength=800,
        )
        radarr_intro.pack(fill="x", pady=(0, 10))

        radarr_row = tk.Frame(radarr_section)
        radarr_row.pack(fill="x")

        ttk.Button(
            radarr_row,
            text="List Movies",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Listing movies...", self.run_folder_list),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            radarr_row,
            text="Make Movie Folders",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Creating movie folders...", self.run_create_movie_folders),
        ).pack(side="left", padx=8)
        ttk.Button(
            radarr_row,
            text="Move By Year",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving folders by year...", self.run_move_folders_by_year),
        ).pack(side="left", padx=8)
        ttk.Button(
            radarr_row,
            text="Move After Year",
            width=16,
            style="App.TButton",
            command=lambda: self.run_with_progress("Moving folders with text after year...", self.run_move_folders_with_text_after_year),
        ).pack(side="left", padx=8)

        self.output = scrolledtext.ScrolledText(
            container,
            wrap="word",
            font=("Consolas", 10),
            state="disabled",
        )
        self.output.pack(fill="both", expand=True)

        self.append_output("Ready.\nClick Main Folder once, then use any tool button.")

    def append_output(self, message: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", f"{message}\n\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def ask_scrollable_confirmation(self, title: str, message: str, details: list[str]) -> bool:
        result = {"confirmed": False}

        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.geometry("760x460")
        dialog.minsize(620, 360)
        dialog.transient(self.root)
        dialog.grab_set()

        container = tk.Frame(dialog, padx=12, pady=12)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text=message,
            justify="left",
            anchor="w",
            wraplength=720,
        ).pack(fill="x", pady=(0, 10))

        text_frame = tk.Frame(container)
        text_frame.pack(fill="both", expand=True)

        y_scrollbar = ttk.Scrollbar(text_frame, orient="vertical")
        y_scrollbar.pack(side="right", fill="y")
        x_scrollbar = ttk.Scrollbar(container, orient="horizontal")
        x_scrollbar.pack(fill="x", pady=(6, 0))

        text_widget = tk.Text(
            text_frame,
            wrap="none",
            font=("Consolas", 10),
            yscrollcommand=y_scrollbar.set,
            xscrollcommand=x_scrollbar.set,
        )
        text_widget.pack(side="left", fill="both", expand=True)
        y_scrollbar.configure(command=text_widget.yview)
        x_scrollbar.configure(command=text_widget.xview)

        def on_mousewheel(event: tk.Event) -> str:
            delta = 0
            if hasattr(event, "delta") and event.delta:
                delta = int(-event.delta / 120)
            elif getattr(event, "num", None) == 4:
                delta = -1
            elif getattr(event, "num", None) == 5:
                delta = 1
            if delta:
                text_widget.yview_scroll(delta, "units")
            return "break"

        text_widget.bind("<MouseWheel>", on_mousewheel)
        text_widget.bind("<Button-4>", on_mousewheel)
        text_widget.bind("<Button-5>", on_mousewheel)
        text_widget.insert("1.0", "\n".join(details))
        text_widget.configure(state="disabled")

        button_row = tk.Frame(container)
        button_row.pack(fill="x", pady=(10, 0))

        def confirm() -> None:
            result["confirmed"] = True
            dialog.destroy()

        ttk.Button(
            button_row,
            text="Cancel",
            width=12,
            style="App.TButton",
            command=dialog.destroy,
        ).pack(side="right")
        ttk.Button(
            button_row,
            text="Confirm",
            width=12,
            style="Danger.TButton",
            command=confirm,
        ).pack(side="right", padx=(0, 8))

        self.apply_theme_to_widget(dialog)
        dialog.wait_window()
        return result["confirmed"]

    def set_button_state_color(self, button: ttk.Button | None, is_set: bool) -> None:
        if not button:
            return

        button.configure(style="FolderSet.TButton" if is_set else "FolderUnset.TButton")

    def update_location_button_colors(self) -> None:
        self.set_button_state_color(self.main_location_button, self.saved_location is not None)
        self.set_button_state_color(self.compare_first_button, self.saved_location is not None)
        self.set_button_state_color(self.compare_second_button, self.compare_second_location is not None)
        self.set_button_state_color(self.h264_location_button, self.saved_h264_location is not None)
        self.set_button_state_color(self.h265_location_button, self.saved_h265_location is not None)
        self.set_button_state_color(self.unknown_location_button, self.saved_unknown_location is not None)
    def set_status(self, message: str) -> None:
        if self.status_label:
            self.status_label.configure(text=f"Status: {message}")

    def show_help_summary(self) -> None:
        messagebox.showinfo(
            "Help",
            (
                "Button summary\n\n"
                "Main Folder: Save the main source folder used by most scan, cleanup, and move tools.\n"
                "H.264: Save the destination folder for H.264 moves.\n"
                "H.265: Save the destination folder for H.265 moves.\n"
                "Unknown: Save the destination folder for unknown-codec moves.\n"
                "Set Folder 1: Choose the first folder for comparing duplicate folder names.\n"
                "Set Folder 2: Choose the second folder for comparing duplicate folder names.\n"
                "Compare 2 Dirs: Find matching folder names across Folder 1 and Folder 2.\n"
                "Move 1 to 2: Move all files and folders directly inside Folder 1 into Folder 2.\n"
                "Move 2 to 1: Move all files and folders directly inside Folder 2 into Folder 1.\n"
                "List Movies: Pick a folder and save a one-level list of movie folders to a text file.\n"
                "List Movies + Size: Pick a folder and save a one-level list of movie folders with total folder sizes.\n"
                "List TV Shows: Pick a folder and save a one-level list of TV show folders to a text file.\n"
                "Count Folders: Pick a folder and save a text file with the total number of folders one level down.\n"
                "Make Movie Folders: Pick a text file and create one folder per movie with a dummy.txt file inside.\n"
                "Move By Year: Ask for a year and move folders whose names include that year into a chosen destination.\n"
                "Move After Year: Move folders whose names still have extra text after a 4-digit year into a chosen destination.\n"
                "Scan Videos: Scan files in a folder and save a codec report.\n"
                "Find Mixed Videos: Find folders that mix file types, codecs, resolutions, or unreadable videos.\n"
                "Find Duplicates: Find duplicate folder names inside one folder tree.\n"
                "Check Resolutions: Scan video files and save a resolution report.\n"
                "Check H.264 to H.265: Scan video files and save a report listing only H.264 and H.265 matches.\n"
                "Move 1080p Folders: Move folders that contain 1080p videos into the saved 1080p location.\n"
                "Move 720p Folders: Move folders that contain 720p videos into a destination you choose.\n"
                "Clean Directory: Delete empty folders and optionally delete small files under a size limit.\n"
                "Folder Each File: Put each file in the selected folder into its own subfolder.\n"
                "Move H.264 Folders: Move folders that contain H.264 videos into the saved H.264 location.\n"
                "Move H.265 Folders: Move folders that contain H.265 videos into the saved H.265 location.\n"
                "Move Unknown Folders: Move folders that contain videos with unknown codecs into the saved Unknown location.\n"
                "Move Non MP4/MKV: Move folders that contain any file that is not .mp4 or .mkv into a chosen destination.\n"
                "Move All Folders: Pick a source folder and move all folders directly inside it into a destination you choose.\n"
                "Find CD1-2: Move folders that contain a file with CD1 or CD2 in its name into a destination you choose.\n"
                "Move AVI Files: Move all .avi files found under the main folder into a destination you choose.\n"
                "Move No Year: Move folders whose names do not contain a 4-digit year into a destination you choose."
            ),
        )

    def update_compare_location_label(self) -> None:
        if self.compare_location_label:
            if self.compare_second_location:
                self.compare_location_label.configure(text=f"Folder 2: {self.compare_second_location}")
            else:
                self.compare_location_label.configure(text="Folder 2: Not set")

    def save_settings(self) -> None:
        settings = {
            "saved_location": str(self.saved_location) if self.saved_location else "",
            "saved_h264_location": str(self.saved_h264_location) if self.saved_h264_location else "",
            "saved_h265_location": str(self.saved_h265_location) if self.saved_h265_location else "",
            "saved_1080p_location": str(self.saved_1080p_location) if self.saved_1080p_location else "",
            "saved_unknown_location": str(self.saved_unknown_location) if self.saved_unknown_location else "",
            "compare_second_location": str(self.compare_second_location) if self.compare_second_location else "",
            "dark_mode": self.dark_mode,
        }
        try:
            self.SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        except OSError:
            pass

    def load_saved_settings(self) -> None:
        if not self.SETTINGS_FILE.exists():
            return

        try:
            settings = json.loads(self.SETTINGS_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return

        def load_path(key: str) -> Path | None:
            raw_value = settings.get(key)
            if not raw_value:
                return None
            candidate = Path(raw_value)
            if candidate.exists() and candidate.is_dir():
                return candidate
            return None

        self.saved_location = load_path("saved_location")
        self.saved_h264_location = load_path("saved_h264_location")
        self.saved_h265_location = load_path("saved_h265_location")
        self.saved_1080p_location = load_path("saved_1080p_location")
        self.saved_unknown_location = load_path("saved_unknown_location")
        self.compare_second_location = load_path("compare_second_location")
        self.dark_mode = bool(settings.get("dark_mode", False))

        if self.theme_scale:
            self.theme_scale.set(1 if self.dark_mode else 0)

        if self.main_location_label:
            if self.saved_location:
                self.main_location_label.configure(text=f"Main Folder Location: {self.saved_location}")
            else:
                self.main_location_label.configure(text="Main Folder Location: Not set")

        if self.location_label:
            if self.saved_location:
                self.location_label.configure(text=f"Folder 1: {self.saved_location}")
            else:
                self.location_label.configure(text="Folder 1: Not set")

        self.update_compare_location_label()
        self.update_saved_destination_labels()
        self.update_location_button_colors()
        self.apply_theme()

    def start_progress(self, message: str) -> None:
        self.set_status(message)
        if self.progress_bar:
            self.cancel_progress_timer()
            self.progress_value = 0
            self.progress_bar.configure(value=self.progress_value)
            self.schedule_progress_tick()
        self.root.update_idletasks()

    def stop_progress(self) -> None:
        if self.progress_bar:
            self.cancel_progress_timer()
            self.progress_value = 100
            self.progress_bar.configure(value=self.progress_value)
        self.root.update_idletasks()

    def cancel_progress_timer(self) -> None:
        if self.progress_after_id is not None:
            self.root.after_cancel(self.progress_after_id)
            self.progress_after_id = None

    def schedule_progress_tick(self) -> None:
        if not self.progress_bar:
            return

        if self.progress_value < 60:
            self.progress_value += 8
        elif self.progress_value < 85:
            self.progress_value += 3
        elif self.progress_value < 95:
            self.progress_value += 1
        else:
            self.progress_value = 95

        self.progress_bar.configure(value=self.progress_value)
        self.progress_after_id = self.root.after(120, self.schedule_progress_tick)

    def run_with_progress(self, message: str, action) -> None:
        if self.is_busy:
            self.append_output("Another task is already running. Please wait for it to finish.")
            self.set_status("Task already running")
            return

        self.start_progress(message)
        try:
            action()
        finally:
            self.stop_progress()

    def run_in_background(
        self,
        message: str,
        worker,
        on_success,
        on_error,
    ) -> None:
        if self.is_busy:
            self.append_output("Another task is already running. Please wait for it to finish.")
            self.set_status("Task already running")
            return

        self.is_busy = True
        self.start_progress(message)

        def background_task() -> None:
            try:
                result = worker()
            except Exception as exc:
                self.root.after(0, lambda error=exc: finish_with_error(error))
                return

            self.root.after(0, lambda task_result=result: finish_with_success(task_result))

        def finish_with_success(result) -> None:
            try:
                on_success(result)
            finally:
                self.is_busy = False
                self.stop_progress()

        def finish_with_error(exc: Exception) -> None:
            try:
                on_error(exc)
            finally:
                self.is_busy = False
                self.stop_progress()

        threading.Thread(target=background_task, daemon=True).start()

    def choose_directory(self, title: str) -> Path | None:
        selected = filedialog.askdirectory(title=title)
        if not selected:
            self.set_status("No folder selected")
            self.append_output("No folder selected.")
            return None
        return Path(selected)

    def choose_text_file(self, title: str) -> Path | None:
        selected = filedialog.askopenfilename(
            title=title,
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not selected:
            self.set_status("No file selected")
            self.append_output("No file selected.")
            return None
        return Path(selected)

    def set_location(self) -> None:
        target_dir = self.choose_directory("Choose Folder")
        if not target_dir:
            return

        self.saved_location = target_dir
        if self.main_location_label:
            self.main_location_label.configure(text=f"Main Folder Location: {target_dir}")
        if self.location_label:
            self.location_label.configure(text=f"Folder 1: {target_dir}")
        self.update_location_button_colors()
        self.save_settings()
        self.set_status(f"Saved folder: {target_dir}")
        self.append_output(f"Saved location: {target_dir}")

    def set_compare_location(self) -> None:
        target_dir = self.choose_directory("Choose Second Folder To Compare")
        if not target_dir:
            return

        self.compare_second_location = target_dir
        self.update_compare_location_label()
        self.update_location_button_colors()
        self.save_settings()
        self.set_status(f"Saved compare folder: {target_dir}")
        self.append_output(f"Saved compare folder: {target_dir}")

    def update_saved_destination_labels(self) -> None:
        if self.h264_location_label:
            if self.saved_h264_location:
                self.h264_location_label.configure(text=f"H.264 Location: {self.saved_h264_location}")
            else:
                self.h264_location_label.configure(text="H.264 Location: Not set")

        if self.h265_location_label:
            if self.saved_h265_location:
                self.h265_location_label.configure(text=f"H.265 Location: {self.saved_h265_location}")
            else:
                self.h265_location_label.configure(text="H.265 Location: Not set")

        if self.resolution_1080p_location_label:
            if self.saved_1080p_location:
                self.resolution_1080p_location_label.configure(text=f"1080p Location: {self.saved_1080p_location}")
            else:
                self.resolution_1080p_location_label.configure(text="1080p Location: Not set")

        if self.unknown_location_label:
            if self.saved_unknown_location:
                self.unknown_location_label.configure(text=f"Unknown Location: {self.saved_unknown_location}")
            else:
                self.unknown_location_label.configure(text="Unknown Location: Not set")

    def set_h264_location(self) -> None:
        target_dir = self.choose_directory("Choose H.264 Destination Folder")
        if not target_dir:
            return

        self.saved_h264_location = target_dir
        self.update_saved_destination_labels()
        self.update_location_button_colors()
        self.save_settings()
        self.set_status(f"Saved H.264 folder: {target_dir}")
        self.append_output(f"Saved H.264 location: {target_dir}")

    def set_h265_location(self) -> None:
        target_dir = self.choose_directory("Choose H.265 Destination Folder")
        if not target_dir:
            return

        self.saved_h265_location = target_dir
        self.update_saved_destination_labels()
        self.update_location_button_colors()
        self.save_settings()
        self.set_status(f"Saved H.265 folder: {target_dir}")
        self.append_output(f"Saved H.265 location: {target_dir}")

    def set_unknown_location(self) -> None:
        target_dir = self.choose_directory("Choose Unknown Destination Folder")
        if not target_dir:
            return

        self.saved_unknown_location = target_dir
        self.update_saved_destination_labels()
        self.update_location_button_colors()
        self.save_settings()
        self.set_status(f"Saved Unknown folder: {target_dir}")
        self.append_output(f"Saved Unknown location: {target_dir}")

    def require_location(self) -> Path | None:
        if self.saved_location and self.saved_location.exists() and self.saved_location.is_dir():
            return self.saved_location

        target_dir = self.choose_directory("Choose Folder")
        if not target_dir:
            return None

        self.saved_location = target_dir
        if self.location_label:
            self.location_label.configure(text=f"Folder 1: {target_dir}")
        if self.main_location_label:
            self.main_location_label.configure(text=f"Main Folder Location: {target_dir}")
        self.update_location_button_colors()
        self.save_settings()
        return target_dir

    def require_compare_location(self) -> Path | None:
        if (
            self.compare_second_location
            and self.compare_second_location.exists()
            and self.compare_second_location.is_dir()
        ):
            return self.compare_second_location

        target_dir = self.choose_directory("Choose Second Folder To Compare")
        if not target_dir:
            return None

        self.compare_second_location = target_dir
        self.update_compare_location_label()
        self.update_location_button_colors()
        self.save_settings()
        return target_dir

    def require_saved_destination(
        self,
        saved_location: Path | None,
        title: str,
    ) -> Path | None:
        if saved_location and saved_location.exists() and saved_location.is_dir():
            return saved_location

        return self.choose_directory(title)

    def unique_folder_for_file(self, parent: Path, file_path: Path) -> Path:
        base_name = file_path.stem.strip() or "file"
        candidate = parent / base_name
        index = 1

        while candidate.exists() and not candidate.is_dir():
            candidate = parent / f"{base_name}_{index}"
            index += 1

        destination = candidate / file_path.name
        while destination.exists():
            candidate = parent / f"{base_name}_{index}"
            destination = candidate / file_path.name
            index += 1

        return candidate

    def folder_each_file(self, target_dir: Path) -> tuple[int, int]:
        moved_count = 0
        skipped_count = 0

        for item in sorted(target_dir.iterdir()):
            if not item.is_file():
                continue

            destination_folder = self.unique_folder_for_file(target_dir, item)
            destination_folder.mkdir(parents=True, exist_ok=True)
            destination_path = destination_folder / item.name
            item.rename(destination_path)
            moved_count += 1

        return moved_count, skipped_count

    def find_avi_files(self, target_dir: Path) -> list[Path]:
        return sorted(path for path in target_dir.rglob("*") if path.is_file() and path.suffix.lower() == ".avi")

    def find_mp4_files(self, target_dir: Path) -> list[Path]:
        return sorted(path for path in target_dir.rglob("*") if path.is_file() and path.suffix.lower() == ".mp4")

    def find_mixed_video_folders(
        self,
        target_dir: Path,
    ) -> list[tuple[Path, list[Path], set[str], set[str], set[str], list[str], list[tuple[Path, list[str]]]]]:
        files_by_folder: dict[Path, list[Path]] = {}
        clear_probe_issues()

        for path in sorted(target_dir.rglob("*")):
            if not path.is_file():
                continue
            if not is_video_file(path):
                continue
            files_by_folder.setdefault(path.parent, []).append(path)

        mixed_folders: list[tuple[Path, list[Path], set[str], set[str], set[str], list[str], list[tuple[Path, list[str]]]]] = []
        for folder_path, files in sorted(files_by_folder.items()):
            extensions = {file_path.suffix.lower().lstrip(".") for file_path in files}
            codecs: set[str] = set()
            resolutions: set[str] = set()
            bad_files: list[tuple[Path, list[str]]] = []

            for file_path in sorted(files):
                try:
                    codec = sniff_codec(file_path)
                except ValueError as exc:
                    codec = "Unreadable"
                    bad_files.append((file_path, [str(exc)]))
                try:
                    resolution = sniff_resolution(file_path)
                except ValueError as exc:
                    resolution = "Unreadable"
                    existing_bad_file = next((entry for entry in bad_files if entry[0] == file_path), None)
                    if existing_bad_file is None:
                        bad_files.append((file_path, [str(exc)]))
                    elif str(exc) not in existing_bad_file[1]:
                        existing_bad_file[1].append(str(exc))
                issues = consume_probe_issues(file_path)

                if codec not in {"Not video", "Unreadable"}:
                    codecs.add(codec)
                if resolution not in {"Not video", "Unreadable"}:
                    resolutions.add(resolution)
                if issues:
                    existing_bad_file = next((entry for entry in bad_files if entry[0] == file_path), None)
                    if existing_bad_file is None:
                        bad_files.append((file_path, issues))
                    else:
                        for issue in issues:
                            if issue not in existing_bad_file[1]:
                                existing_bad_file[1].append(issue)

            reasons: list[str] = []
            if len(extensions) > 1:
                reasons.append("mixed extensions")
            if len(codecs) > 1:
                reasons.append("mixed codecs")
            if len(resolutions) > 1:
                reasons.append("mixed resolutions")
            if bad_files:
                reasons.append("bad metadata")

            if reasons:
                mixed_folders.append((folder_path, sorted(files), extensions, codecs, resolutions, reasons, bad_files))

        return mixed_folders

    def folder_contains_h264(self, folder_path: Path) -> bool:
        for item in sorted(folder_path.rglob("*")):
            if not item.is_file():
                continue
            codec = sniff_codec(item)
            if codec.startswith("H.264"):
                return True
        return False

    def folder_contains_h265(self, folder_path: Path) -> bool:
        for item in sorted(folder_path.rglob("*")):
            if not item.is_file():
                continue
            codec = sniff_codec(item)
            if codec.startswith("H.265"):
                return True
        return False

    def folder_contains_unknown(self, folder_path: Path) -> bool:
        for item in sorted(folder_path.rglob("*")):
            if not item.is_file():
                continue
            codec = sniff_codec(item)
            if codec == "Unknown":
                return True
        return False

    def folder_contains_resolution(self, folder_path: Path, target_resolution: str) -> bool:
        for item in sorted(folder_path.rglob("*")):
            if not item.is_file() or not is_video_file(item):
                continue
            resolution = sniff_resolution(item)
            if resolution == target_resolution:
                return True
        return False

    def folder_contains_non_mp4_mkv(self, folder_path: Path) -> bool:
        for item in sorted(folder_path.rglob("*")):
            if not item.is_file():
                continue
            if item.suffix.lower() not in {".mp4", ".mkv"}:
                return True
        return False

    def folder_contains_cd1_cd2(self, folder_path: Path) -> bool:
        for item in sorted(folder_path.rglob("*")):
            if not item.is_file():
                continue
            upper_name = item.name.upper()
            if "CD1" in upper_name or "CD2" in upper_name:
                return True
        return False

    def folder_name_has_year(self, folder_name: str) -> bool:
        return re.search(r"(?<!\d)(19|20)\d{2}(?!\d)", folder_name) is not None

    def unique_destination_folder(self, destination_root: Path, folder_name: str) -> Path:
        candidate = destination_root / folder_name
        index = 1
        while candidate.exists():
            candidate = destination_root / f"{folder_name}_{index}"
            index += 1
        return candidate

    def unique_destination_file(self, destination_root: Path, file_name: str) -> Path:
        candidate = destination_root / file_name
        stem = Path(file_name).stem
        suffix = Path(file_name).suffix
        index = 1
        while candidate.exists():
            candidate = destination_root / f"{stem}_{index}{suffix}"
            index += 1
        return candidate

    def collect_folders_by_name(self, target_dir: Path) -> dict[str, list[Path]]:
        folders_by_name: dict[str, list[Path]] = defaultdict(list)
        for item in sorted(target_dir.rglob("*")):
            if item.is_dir():
                folders_by_name[item.name.lower()].append(item)
        return folders_by_name

    def find_duplicate_folders(self, target_dir: Path) -> dict[str, list[Path]]:
        folders_by_name = self.collect_folders_by_name(target_dir)
        return {
            folder_name: paths
            for folder_name, paths in sorted(folders_by_name.items())
            if len(paths) > 1
        }

    def find_duplicate_folders_between_directories(
        self,
        first_dir: Path,
        second_dir: Path,
    ) -> dict[str, tuple[list[Path], list[Path]]]:
        first_folders = self.collect_folders_by_name(first_dir)
        second_folders = self.collect_folders_by_name(second_dir)

        duplicates: dict[str, tuple[list[Path], list[Path]]] = {}
        for folder_name in sorted(set(first_folders) & set(second_folders)):
            duplicates[folder_name] = (first_folders[folder_name], second_folders[folder_name])

        return duplicates

    def format_file_size(self, size_bytes: int) -> str:
        units = ["B", "KB", "MB", "GB", "TB"]
        size = float(size_bytes)

        for unit in units:
            if size < 1024 or unit == units[-1]:
                if unit == "B":
                    return f"{int(size)} {unit}"
                return f"{size:.1f} {unit}"
            size /= 1024

        return f"{size_bytes} B"

    def describe_folder_files(self, base_dir: Path, folder_path: Path) -> list[str]:
        lines: list[str] = []
        files = sorted(path for path in folder_path.rglob("*") if path.is_file())

        if not files:
            lines.append("  total size: 0 B")
            lines.append("  files: none")
            return lines

        total_size = 0
        for file_path in files:
            try:
                total_size += file_path.stat().st_size
            except OSError:
                continue

        lines.append(f"  total size: {self.format_file_size(total_size)}")
        lines.append(f"  files: {len(files)}")
        for file_path in files:
            relative_path = file_path.relative_to(base_dir).as_posix()
            try:
                size_text = self.format_file_size(file_path.stat().st_size)
            except OSError:
                size_text = "size unavailable"
            lines.append(f"  - {relative_path} ({size_text})")

        return lines

    def move_h264_folders(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            if not self.folder_contains_h264(item):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_h265_folders(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            if not self.folder_contains_h265(item):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_unknown_folders(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            if not self.folder_contains_unknown(item):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_1080p_folders(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            if not self.folder_contains_resolution(item, "1080p"):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_720p_folders(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            if not self.folder_contains_resolution(item, "720p"):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_non_mp4_mkv_folders(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            if not self.folder_contains_non_mp4_mkv(item):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_all_folders(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_cd1_cd2_folders(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            if not self.folder_contains_cd1_cd2(item):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_avi_files(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_files: list[tuple[Path, Path]] = []
        matched_files = self.find_avi_files(source_root)

        for file_path in matched_files:
            destination_path = self.unique_destination_file(destination_root, file_path.name)
            shutil.move(str(file_path), str(destination_path))
            moved_files.append((file_path, destination_path))

        return moved_files, matched_files

    def move_folders_without_year(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue
            if self.folder_name_has_year(item.name):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_all_items(self, source_root: Path, destination_root: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_items: list[tuple[Path, Path]] = []
        matched_items: list[Path] = []

        for item in sorted(source_root.iterdir()):
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            matched_items.append(item)
            if item.is_dir():
                destination_path = self.unique_destination_folder(destination_root, item.name)
            else:
                destination_path = self.unique_destination_file(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_items.append((item, destination_path))

        return moved_items, matched_items

    def filter_top_level_paths(self, paths: list[Path]) -> list[Path]:
        filtered: list[Path] = []
        for path in sorted(paths, key=lambda current: (len(current.parts), str(current).lower())):
            if any(existing == path or existing in path.parents for existing in filtered):
                continue
            filtered.append(path)
        return filtered

    def move_folders_by_year(
        self,
        source_root: Path,
        destination_root: Path,
        target_year: str,
    ) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []
        year_pattern = re.compile(rf"(?<!\d){re.escape(target_year)}(?!\d)")

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue
            if not year_pattern.search(item.name):
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def move_folders_with_text_after_year(
        self,
        source_root: Path,
        destination_root: Path,
    ) -> tuple[list[tuple[Path, Path]], list[Path]]:
        moved_folders: list[tuple[Path, Path]] = []
        matched_folders: list[Path] = []
        year_pattern = re.compile(r"(19|20)\d{2}")

        for item in sorted(source_root.iterdir()):
            if not item.is_dir():
                continue
            if item == destination_root:
                continue
            if destination_root in item.parents:
                continue

            year_match = year_pattern.search(item.name)
            if not year_match:
                continue

            trailing_text = item.name[year_match.end():].strip(" \t)]}._-")
            if not trailing_text:
                continue

            matched_folders.append(item)
            destination_path = self.unique_destination_folder(destination_root, item.name)
            shutil.move(str(item), str(destination_path))
            moved_folders.append((item, destination_path))

        return moved_folders, matched_folders

    def delete_selected_files(
        self,
        target_dir: Path,
        listbox: tk.Listbox,
        files_to_review: list[Path],
        file_type_label: str,
    ) -> None:
        selected_indices = listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("No Selection", "Select one or more files first.")
            return

        deleted_count = 0
        skipped_count = 0
        canceled = False

        for index in reversed(selected_indices):
            file_path = files_to_review[index]
            relative_path = file_path.relative_to(target_dir).as_posix()
            should_delete = messagebox.askyesnocancel(
                f"Delete {file_type_label} File",
                f"Delete this file?\n\n{relative_path}",
            )

            if should_delete is None:
                canceled = True
                break

            if not should_delete:
                skipped_count += 1
                continue

            try:
                file_path.unlink()
            except Exception as exc:
                messagebox.showerror("Delete Failed", f"Could not delete:\n{file_path}\n\n{exc}")
                self.append_output(f"Failed to delete AVI file: {file_path}\nReason: {exc}")
                continue

            listbox.delete(index)
            del files_to_review[index]
            deleted_count += 1
            self.append_output(f"Deleted {file_type_label} file: {file_path}")

        status_parts: list[str] = []
        if deleted_count:
            status_parts.append(f"Deleted {deleted_count} {file_type_label} file(s).")
        if skipped_count:
            status_parts.append(f"Skipped {skipped_count} file(s).")
        if canceled:
            status_parts.append("Stopped before processing the remaining selections.")

        if status_parts:
            messagebox.showinfo(f"{file_type_label} Review", "\n".join(status_parts))

    def open_file_review_window(self, target_dir: Path, files_to_review: list[Path], file_type_label: str) -> None:
        review_window = tk.Toplevel(self.root)
        review_window.title(f"{file_type_label} Files")
        review_window.geometry("780x420")
        review_window.minsize(680, 320)

        container = tk.Frame(review_window, padx=12, pady=12)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text=f"{file_type_label} files in: {target_dir}",
            justify="left",
            anchor="w",
            wraplength=740,
        ).pack(fill="x", pady=(0, 8))

        tk.Label(
            container,
            text="Select one or more files, then click Delete Selected. You will be asked to confirm each file.",
            justify="left",
            anchor="w",
            wraplength=740,
        ).pack(fill="x", pady=(0, 10))

        list_frame = tk.Frame(container)
        list_frame.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        x_scrollbar = tk.Scrollbar(container, orient="horizontal")
        x_scrollbar.pack(fill="x", pady=(6, 0))

        listbox = tk.Listbox(
            list_frame,
            selectmode="extended",
            font=("Consolas", 10),
            yscrollcommand=scrollbar.set,
            xscrollcommand=x_scrollbar.set,
            width=0,
        )
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=listbox.yview)
        x_scrollbar.config(command=listbox.xview)

        for file_path in files_to_review:
            listbox.insert("end", file_path.relative_to(target_dir).as_posix())

        button_row = tk.Frame(container)
        button_row.pack(fill="x", pady=(10, 0))

        ttk.Button(
            button_row,
            text="Delete Selected",
            width=16,
            style="Danger.TButton",
            command=lambda: self.run_with_progress(
                f"Deleting selected {file_type_label} files...",
                lambda: self.delete_selected_files(target_dir, listbox, files_to_review, file_type_label),
            ),
        ).pack(side="left")
        ttk.Button(
            button_row,
            text="Close",
            width=12,
            style="App.TButton",
            command=review_window.destroy,
        ).pack(side="left", padx=(8, 0))
        self.apply_theme_to_widget(review_window)

    def open_text_results_window(self, title: str, heading: str, content: str) -> None:
        results_window = tk.Toplevel(self.root)
        results_window.title(title)
        results_window.geometry("900x560")
        results_window.minsize(760, 420)

        container = tk.Frame(results_window, padx=12, pady=12)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text=heading,
            justify="left",
            anchor="w",
            wraplength=860,
        ).pack(fill="x", pady=(0, 10))

        text_widget = scrolledtext.ScrolledText(
            container,
            wrap="none",
            font=("Consolas", 10),
        )
        text_widget.pack(fill="both", expand=True)
        text_widget.insert("1.0", content)
        text_widget.configure(state="disabled")

        button_row = tk.Frame(container)
        button_row.pack(fill="x", pady=(10, 0))

        ttk.Button(
            button_row,
            text="Close",
            width=12,
            style="App.TButton",
            command=results_window.destroy,
        ).pack(side="left")
        self.apply_theme_to_widget(results_window)

    def add_compare_tree_items(
        self,
        tree: ttk.Treeview,
        base_dir: Path,
        folder_name: str,
        paths: list[Path],
        folder_item_paths: dict[str, Path],
        file_item_paths: dict[str, Path] | None = None,
        exact_match_item_ids: list[str] | None = None,
        item_keys: dict[str, str] | None = None,
        folder_file_sizes: list[dict[str, int]] | None = None,
        folder_tag: str | None = None,
        lower_folder_tag: str | None = None,
        compare_folder_sizes: list[int] | None = None,
        compare_file_sizes: list[dict[str, int]] | None = None,
        smaller_file_tag: str | None = None,
        equal_file_tag: str | None = None,
        larger_right_file_tag: str | None = None,
        compare_side: str = "right",
    ) -> None:
        group_item = tree.insert("", "end", text=f"[{folder_name}] ({len(paths)})", open=True)
        if item_keys is not None:
            item_keys[f"group:{folder_name}"] = group_item

        for folder_index, folder_path in enumerate(paths):
            relative_folder = folder_path.relative_to(base_dir).as_posix()
            precomputed_files = folder_file_sizes[folder_index] if folder_file_sizes and folder_index < len(folder_file_sizes) else None
            if precomputed_files is not None:
                file_count = len(precomputed_files)
                folder_size = sum(precomputed_files.values())
            else:
                file_count = sum(1 for path in folder_path.rglob("*") if path.is_file())
                folder_size = 0
                for file_path in folder_path.rglob("*"):
                    if not file_path.is_file():
                        continue
                    try:
                        folder_size += file_path.stat().st_size
                    except OSError:
                        continue

            folder_tags: tuple[str, ...] = (folder_tag,) if folder_tag else ()
            if (
                lower_folder_tag
                and compare_folder_sizes
                and folder_index < len(compare_folder_sizes)
                and folder_size < compare_folder_sizes[folder_index]
            ):
                folder_tags = tuple(tag for tag in (folder_tag, lower_folder_tag) if tag)

            folder_item = tree.insert(
                group_item,
                "end",
                text=f"{relative_folder} ({file_count} files, {self.format_file_size(folder_size)})",
                open=True,
                tags=folder_tags,
            )
            folder_item_paths[folder_item] = folder_path
            if item_keys is not None:
                item_keys[f"folder:{folder_name}:{folder_index}"] = folder_item

            compare_sizes_for_folder: dict[str, int] = {}
            if compare_file_sizes and folder_index < len(compare_file_sizes):
                compare_sizes_for_folder = compare_file_sizes[folder_index]

            if precomputed_files is not None:
                files = sorted(precomputed_files.items())
            else:
                files = []
                for file_path in sorted(path for path in folder_path.rglob("*") if path.is_file()):
                    try:
                        files.append((file_path.relative_to(folder_path).as_posix(), file_path.stat().st_size))
                    except OSError:
                        files.append((file_path.relative_to(folder_path).as_posix(), -1))

            if not files:
                tree.insert(folder_item, "end", text="(no files)")
                continue

            for relative_to_folder, file_size in files:
                file_path = folder_path / relative_to_folder
                relative_file = file_path.relative_to(base_dir).as_posix()
                size_text = self.format_file_size(file_size) if file_size >= 0 else "size unavailable"

                item_tags: tuple[str, ...] = ()
                if (
                    relative_to_folder in compare_sizes_for_folder
                    and file_size >= 0
                ):
                    other_file_size = compare_sizes_for_folder[relative_to_folder]
                    if other_file_size != file_size:
                        other_size_text = self.format_file_size(other_file_size)
                        size_text = f"{size_text} [DIFF from other: {other_size_text}]"

                    if smaller_file_tag and file_size < other_file_size:
                        item_tags = (smaller_file_tag,)
                    elif equal_file_tag and file_size == other_file_size:
                        item_tags = (equal_file_tag,)
                    elif (
                        larger_right_file_tag
                        and compare_side == "right"
                        and file_size > other_file_size
                    ):
                        item_tags = (larger_right_file_tag,)

                file_item = tree.insert(folder_item, "end", text=f"{relative_file} ({size_text})", tags=item_tags)
                if file_item_paths is not None:
                    file_item_paths[file_item] = file_path
                if exact_match_item_ids is not None and equal_file_tag and equal_file_tag in item_tags:
                    exact_match_item_ids.append(file_item)
                if item_keys is not None:
                    item_keys[f"file:{folder_name}:{folder_index}:{relative_to_folder}"] = file_item

    def get_folder_size(self, folder_path: Path) -> int:
        folder_size = 0
        for file_path in folder_path.rglob("*"):
            if not file_path.is_file():
                continue
            try:
                folder_size += file_path.stat().st_size
            except OSError:
                continue
        return folder_size

    def build_folder_size_list(self, folder_paths: list[Path]) -> list[int]:
        return [self.get_folder_size(folder_path) for folder_path in folder_paths]

    def build_folder_file_size_maps(self, folder_paths: list[Path]) -> list[dict[str, int]]:
        folder_maps: list[dict[str, int]] = []
        for folder_path in folder_paths:
            file_sizes: dict[str, int] = {}
            for file_path in sorted(path for path in folder_path.rglob("*") if path.is_file()):
                try:
                    file_sizes[file_path.relative_to(folder_path).as_posix()] = file_path.stat().st_size
                except OSError:
                    continue
            folder_maps.append(file_sizes)
        return folder_maps

    def build_folder_sizes_from_maps(self, folder_maps: list[dict[str, int]]) -> list[int]:
        return [sum(file_sizes.values()) for file_sizes in folder_maps]

    def open_compare_results_window(
        self,
        first_dir: Path,
        second_dir: Path,
        duplicates: dict[str, tuple[list[Path], list[Path]]],
        left_group_file_size_maps: dict[str, list[dict[str, int]]] | None = None,
        right_group_file_size_maps: dict[str, list[dict[str, int]]] | None = None,
    ) -> None:
        compare_window = tk.Toplevel(self.root)
        compare_window.title("Compare 2 Dirs Results")
        compare_window.geometry("1180x620")
        compare_window.minsize(900, 480)

        container = tk.Frame(compare_window, padx=12, pady=12)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text="Matching folder names between the two folders.",
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        panes = ttk.Panedwindow(container, orient="horizontal")
        panes.pack(fill="both", expand=True)

        left_frame = tk.Frame(panes, padx=4, pady=4)
        right_frame = tk.Frame(panes, padx=4, pady=4)
        panes.add(left_frame, weight=1)
        panes.add(right_frame, weight=1)

        tk.Label(
            left_frame,
            text=f"Folder 1\n{first_dir}",
            justify="left",
            anchor="w",
            wraplength=520,
        ).pack(fill="x", pady=(0, 8))

        tk.Label(
            right_frame,
            text=f"Folder 2\n{second_dir}",
            justify="left",
            anchor="w",
            wraplength=520,
        ).pack(fill="x", pady=(0, 8))

        left_tree = ttk.Treeview(left_frame, show="tree", selectmode="extended")
        right_tree = ttk.Treeview(right_frame, show="tree", selectmode="extended")
        right_tree_font = tkfont.nametofont("TkDefaultFont").copy()
        right_tree_font.configure(weight="bold")
        right_tree_style = "CompareRight.Treeview"
        ttk.Style(compare_window).configure(right_tree_style, font=right_tree_font)
        right_tree.configure(style=right_tree_style)

        syncing_scroll = {"active": False}

        def sync_trees_from(first_tree: ttk.Treeview, second_tree: ttk.Treeview, *args: str) -> None:
            if syncing_scroll["active"]:
                return

            syncing_scroll["active"] = True
            try:
                first_tree.yview(*args)
                second_tree.yview_moveto(first_tree.yview()[0])
            finally:
                syncing_scroll["active"] = False

        def on_left_scrollbar(*args: str) -> None:
            sync_trees_from(left_tree, right_tree, *args)

        def on_right_scrollbar(*args: str) -> None:
            sync_trees_from(right_tree, left_tree, *args)

        def update_scrollbars(first: float, last: float) -> None:
            left_scroll.set(first, last)
            right_scroll.set(first, last)

        def on_left_tree_scroll(first: str, last: str) -> None:
            update_scrollbars(float(first), float(last))
            if syncing_scroll["active"]:
                return
            syncing_scroll["active"] = True
            try:
                right_tree.yview_moveto(float(first))
            finally:
                syncing_scroll["active"] = False

        def on_right_tree_scroll(first: str, last: str) -> None:
            update_scrollbars(float(first), float(last))
            if syncing_scroll["active"]:
                return
            syncing_scroll["active"] = True
            try:
                left_tree.yview_moveto(float(first))
            finally:
                syncing_scroll["active"] = False

        left_scroll = ttk.Scrollbar(left_frame, orient="vertical", command=on_left_scrollbar)
        right_scroll = ttk.Scrollbar(right_frame, orient="vertical", command=on_right_scrollbar)
        left_x_scroll = ttk.Scrollbar(left_frame, orient="horizontal", command=left_tree.xview)
        right_x_scroll = ttk.Scrollbar(right_frame, orient="horizontal", command=right_tree.xview)
        left_tree.configure(yscrollcommand=on_left_tree_scroll)
        left_tree.configure(xscrollcommand=left_x_scroll.set)
        left_tree.tag_configure("left_smaller_file", foreground="#1f5f2a")
        left_tree.tag_configure("left_equal_file", foreground="#008000")
        left_tree.pack(side="left", fill="both", expand=True)
        left_scroll.pack(side="right", fill="y")
        left_x_scroll.pack(side="bottom", fill="x")

        right_tree.configure(yscrollcommand=on_right_tree_scroll)
        right_tree.configure(xscrollcommand=right_x_scroll.set)
        right_tree.tag_configure("right_folder", foreground="#4aa3ff")
        right_tree.tag_configure("right_lower_folder", background="#153a1f", foreground="#8ff0a4")
        right_tree.tag_configure("right_smaller_file", foreground="#1f5f2a")
        right_tree.tag_configure("right_equal_file", foreground="#008000")
        right_tree.tag_configure("right_larger_file", foreground="#8a6d00")
        right_tree.pack(side="left", fill="both", expand=True)
        right_scroll.pack(side="right", fill="y")
        right_x_scroll.pack(side="bottom", fill="x")

        left_folder_items: dict[str, Path] = {}
        right_folder_items: dict[str, Path] = {}
        right_file_items: dict[str, Path] = {}
        right_exact_file_items: list[str] = []

        for folder_name, (first_paths, second_paths) in duplicates.items():
            right_file_size_maps = (
                right_group_file_size_maps.get(folder_name, [])
                if right_group_file_size_maps is not None
                else self.build_folder_file_size_maps(second_paths)
            )
            self.add_compare_tree_items(
                left_tree,
                first_dir,
                folder_name,
                first_paths,
                left_folder_items,
                file_item_paths=None,
                exact_match_item_ids=None,
                folder_file_sizes=(
                    left_group_file_size_maps.get(folder_name, [])
                    if left_group_file_size_maps is not None
                    else None
                ),
                compare_file_sizes=right_file_size_maps,
                smaller_file_tag="left_smaller_file",
                equal_file_tag="left_equal_file",
                compare_side="left",
            )
            left_file_size_maps = (
                left_group_file_size_maps.get(folder_name, [])
                if left_group_file_size_maps is not None
                else self.build_folder_file_size_maps(first_paths)
            )
            left_folder_sizes = self.build_folder_sizes_from_maps(left_file_size_maps)
            self.add_compare_tree_items(
                right_tree,
                second_dir,
                folder_name,
                second_paths,
                right_folder_items,
                file_item_paths=right_file_items,
                exact_match_item_ids=right_exact_file_items,
                folder_file_sizes=right_file_size_maps,
                folder_tag="right_folder",
                lower_folder_tag="right_lower_folder",
                compare_folder_sizes=left_folder_sizes,
                compare_file_sizes=left_file_size_maps,
                smaller_file_tag="right_smaller_file",
                equal_file_tag="right_equal_file",
                larger_right_file_tag="right_larger_file",
                compare_side="right",
            )

        def on_mousewheel(event: tk.Event, source_tree: ttk.Treeview, other_tree: ttk.Treeview) -> str:
            delta = 0
            if hasattr(event, "delta") and event.delta:
                delta = int(-event.delta / 120)
            elif getattr(event, "num", None) == 4:
                delta = -1
            elif getattr(event, "num", None) == 5:
                delta = 1

            if delta:
                sync_trees_from(source_tree, other_tree, "scroll", delta, "units")
            return "break"

        left_tree.bind("<MouseWheel>", lambda event: on_mousewheel(event, left_tree, right_tree))
        right_tree.bind("<MouseWheel>", lambda event: on_mousewheel(event, right_tree, left_tree))
        left_tree.bind("<Button-4>", lambda event: on_mousewheel(event, left_tree, right_tree))
        left_tree.bind("<Button-5>", lambda event: on_mousewheel(event, left_tree, right_tree))
        right_tree.bind("<Button-4>", lambda event: on_mousewheel(event, right_tree, left_tree))
        right_tree.bind("<Button-5>", lambda event: on_mousewheel(event, right_tree, left_tree))

        def keep_only_folder_selection(tree: ttk.Treeview, valid_folder_items: dict[str, Path]) -> None:
            selected_items = tree.selection()
            folder_items = tuple(item_id for item_id in selected_items if item_id in valid_folder_items)
            if selected_items != folder_items:
                tree.selection_set(folder_items)

        left_tree.bind("<<TreeviewSelect>>", lambda _event: keep_only_folder_selection(left_tree, left_folder_items))
        right_tree.bind("<<TreeviewSelect>>", lambda _event: keep_only_folder_selection(right_tree, right_folder_items))

        def delete_left_folders(folder_items: list[str], title: str, empty_status: str, confirm_message: str) -> None:
            if not folder_items:
                messagebox.showinfo(title, empty_status)
                self.set_status(empty_status)
                return

            folder_paths = [left_folder_items[item_id] for item_id in folder_items if item_id in left_folder_items]
            if not folder_paths:
                messagebox.showinfo(title, empty_status)
                self.set_status(empty_status)
                return
            folder_paths = self.filter_top_level_paths(folder_paths)

            confirmed = messagebox.askyesno(
                title,
                confirm_message + "\n\n"
                + "\n".join(str(folder_path) for folder_path in folder_paths),
            )
            if not confirmed:
                self.set_status(f"{title} canceled")
                return

            deleted_paths: list[Path] = []
            for folder_path in folder_paths:
                matching_item_ids = [
                    item_id
                    for item_id, item_path in list(left_folder_items.items())
                    if item_path == folder_path or folder_path in item_path.parents
                ]

                try:
                    shutil.rmtree(folder_path)
                except Exception as exc:
                    messagebox.showerror("Delete Failed", f"Could not delete folder:\n{folder_path}\n\n{exc}")
                    self.set_status(f"Delete failed: {folder_path.name}")
                    self.append_output(f"Failed to delete left-side folder: {folder_path}\nReason: {exc}")
                    continue

                for item_id in matching_item_ids:
                    if item_id not in left_folder_items:
                        continue
                    parent_item = left_tree.parent(item_id)
                    left_tree.delete(item_id)
                    del left_folder_items[item_id]
                    if parent_item and left_tree.exists(parent_item) and not left_tree.get_children(parent_item):
                        left_tree.delete(parent_item)
                deleted_paths.append(folder_path)
                self.append_output(f"Deleted left-side folder from compare results: {folder_path}")

            if deleted_paths:
                self.set_status(f"Deleted {len(deleted_paths)} left-side folder(s)")
                messagebox.showinfo(
                    "Folders Deleted",
                    "Deleted:\n" + "\n".join(str(folder_path) for folder_path in deleted_paths),
                )

        def delete_right_folders(
            folder_items: list[str],
            title: str,
            empty_status: str,
            confirm_message: str,
            skip_confirmation: bool = False,
        ) -> None:
            if not folder_items:
                messagebox.showinfo(title, empty_status)
                self.set_status(empty_status)
                return

            folder_paths = [right_folder_items[item_id] for item_id in folder_items if item_id in right_folder_items]
            if not folder_paths:
                messagebox.showinfo(title, empty_status)
                self.set_status(empty_status)
                return
            folder_paths = self.filter_top_level_paths(folder_paths)

            if not skip_confirmation:
                confirmed = messagebox.askyesno(
                    title,
                    confirm_message + "\n\n"
                    + "\n".join(str(folder_path) for folder_path in folder_paths),
                )
                if not confirmed:
                    self.set_status(f"{title} canceled")
                    return

            deleted_paths: list[Path] = []
            for folder_path in folder_paths:
                matching_item_ids = [
                    item_id
                    for item_id, item_path in list(right_folder_items.items())
                    if item_path == folder_path or folder_path in item_path.parents
                ]

                try:
                    shutil.rmtree(folder_path)
                except Exception as exc:
                    messagebox.showerror("Delete Failed", f"Could not delete folder:\n{folder_path}\n\n{exc}")
                    self.set_status(f"Delete failed: {folder_path.name}")
                    self.append_output(f"Failed to delete right-side folder: {folder_path}\nReason: {exc}")
                    continue

                for item_id in matching_item_ids:
                    if item_id not in right_folder_items:
                        continue
                    parent_item = right_tree.parent(item_id)
                    right_tree.delete(item_id)
                    del right_folder_items[item_id]
                    if parent_item and right_tree.exists(parent_item) and not right_tree.get_children(parent_item):
                        right_tree.delete(parent_item)
                deleted_paths.append(folder_path)
                self.append_output(f"Deleted right-side folder from compare results: {folder_path}")

            if deleted_paths:
                self.set_status(f"Deleted {len(deleted_paths)} right-side folder(s)")
                messagebox.showinfo(
                    "Folders Deleted",
                    "Deleted:\n" + "\n".join(str(folder_path) for folder_path in deleted_paths),
                )

        def delete_selected_left_folder() -> None:
            selected_items = left_tree.selection()
            if not selected_items:
                messagebox.showinfo("No Selection", "Select one or more folders on the left side first.")
                self.set_status("No left-side folder selected")
                return

            folder_items = [item_id for item_id in selected_items if item_id in left_folder_items]
            if not folder_items:
                messagebox.showinfo("Select Folder", "Choose one or more folder entries on the left side, not group or file lines.")
                self.set_status("Select folder entries on the left side")
                return

            delete_left_folders(
                folder_items,
                "Delete Left Folders",
                "No left-side folders available to delete.",
                "Delete the selected folder(s) from the left side?",
            )

        def delete_selected_right_folder() -> None:
            selected_items = right_tree.selection()
            if not selected_items:
                messagebox.showinfo("No Selection", "Select one or more folders on the right side first.")
                self.set_status("No right-side folder selected")
                return

            folder_items = [item_id for item_id in selected_items if item_id in right_folder_items]
            if not folder_items:
                messagebox.showinfo("Select Folder", "Choose one or more folder entries on the right side, not group or file lines.")
                self.set_status("Select folder entries on the right side")
                return

            delete_right_folders(
                folder_items,
                "Delete Right Folders",
                "No right-side folders available to delete.",
                "Delete the selected folder(s) from the right side?",
            )

        def delete_exact_right_files() -> None:
            file_items = [item_id for item_id in right_exact_file_items if item_id in right_file_items]
            if not file_items:
                messagebox.showinfo("Delete Exact Right Files", "No exact matched files were found on the right side.")
                self.set_status("No exact matched right-side files")
                return

            file_paths = [right_file_items[item_id] for item_id in file_items]
            confirmed = self.ask_scrollable_confirmation(
                "Delete Exact Right Files",
                "Delete all exact matched files from the right side?\n\nThese files have matching paths and sizes on both sides.",
                [str(file_path) for file_path in file_paths],
            )
            if not confirmed:
                self.set_status("Delete Exact Right Files canceled")
                return

            deleted_paths: list[Path] = []
            for item_id in list(file_items):
                file_path = right_file_items.get(item_id)
                if file_path is None:
                    continue

                try:
                    file_path.unlink()
                except Exception as exc:
                    messagebox.showerror("Delete Failed", f"Could not delete file:\n{file_path}\n\n{exc}")
                    self.set_status(f"Delete failed: {file_path.name}")
                    self.append_output(f"Failed to delete exact matched right-side file: {file_path}\nReason: {exc}")
                    continue

                parent_item = right_tree.parent(item_id)
                right_tree.delete(item_id)
                del right_file_items[item_id]
                if item_id in right_exact_file_items:
                    right_exact_file_items.remove(item_id)
                if parent_item and not right_tree.get_children(parent_item):
                    right_tree.delete(parent_item)
                deleted_paths.append(file_path)
                self.append_output(f"Deleted exact matched right-side file from compare results: {file_path}")

            if deleted_paths:
                self.set_status(f"Deleted {len(deleted_paths)} exact matched right-side file(s)")
                messagebox.showinfo(
                    "Files Deleted",
                    "Deleted:\n" + "\n".join(str(file_path) for file_path in deleted_paths),
                )

        def delete_all_right_folders() -> None:
            folder_items = list(right_folder_items.keys())
            if not folder_items:
                messagebox.showinfo("Delete All Right Folders", "No right-side folders available to delete.")
                self.set_status("No right-side folders available to delete.")
                return

            folder_paths = [right_folder_items[item_id] for item_id in folder_items if item_id in right_folder_items]
            folder_paths = self.filter_top_level_paths(folder_paths)
            second_confirm = self.ask_scrollable_confirmation(
                "Final Warning",
                "This will delete ALL right-side folders permanently.\n\nReview the folders below, then confirm if you are absolutely sure.",
                [str(folder_path) for folder_path in folder_paths],
            )
            if not second_confirm:
                self.set_status("Delete All Right Folders canceled")
                return

            deleted_paths: list[Path] = []
            for folder_path in folder_paths:
                matching_item_ids = [
                    item_id
                    for item_id, item_path in list(right_folder_items.items())
                    if item_path == folder_path or folder_path in item_path.parents
                ]

                try:
                    shutil.rmtree(folder_path)
                except Exception as exc:
                    messagebox.showerror("Delete Failed", f"Could not delete folder:\n{folder_path}\n\n{exc}")
                    self.set_status(f"Delete failed: {folder_path.name}")
                    self.append_output(f"Failed to delete right-side folder: {folder_path}\nReason: {exc}")
                    continue

                for item_id in matching_item_ids:
                    if item_id not in right_folder_items:
                        continue
                    parent_item = right_tree.parent(item_id)
                    right_tree.delete(item_id)
                    del right_folder_items[item_id]
                    if parent_item and right_tree.exists(parent_item) and not right_tree.get_children(parent_item):
                        right_tree.delete(parent_item)
                deleted_paths.append(folder_path)
                self.append_output(f"Deleted right-side folder from compare results: {folder_path}")

            if deleted_paths:
                self.set_status(f"Deleted {len(deleted_paths)} right-side folder(s)")
                messagebox.showinfo(
                    "Folders Deleted",
                    "Deleted:\n" + "\n".join(str(folder_path) for folder_path in deleted_paths),
                )

        button_row = tk.Frame(container)
        button_row.pack(fill="x", pady=(10, 0))

        ttk.Button(
            button_row,
            text="Close",
            width=12,
            style="App.TButton",
            command=compare_window.destroy,
        ).pack(side="left")
        ttk.Button(
            button_row,
            text="Delete Selected Left Folders",
            width=24,
            style="Danger.TButton",
            command=lambda: self.run_with_progress("Deleting left-side folders...", delete_selected_left_folder),
        ).pack(side="left", padx=(8, 0))
        ttk.Button(
            button_row,
            text="Delete Exact Right Files",
            width=24,
            style="Danger.TButton",
            command=lambda: self.run_with_progress("Deleting exact matched right-side files...", delete_exact_right_files),
        ).pack(side="right", padx=(0, 8))
        ttk.Button(
            button_row,
            text="Delete All Right Folders",
            width=22,
            style="Danger.TButton",
            command=lambda: self.run_with_progress("Deleting all right-side folders...", delete_all_right_folders),
        ).pack(side="right")
        ttk.Button(
            button_row,
            text="Delete Selected Right Folders",
            width=24,
            style="Danger.TButton",
            command=lambda: self.run_with_progress("Deleting right-side folders...", delete_selected_right_folder),
        ).pack(side="right", padx=(0, 8))
        self.apply_theme_to_widget(compare_window)

    def run_find_avi_files(self) -> None:
        target_dir = self.require_location()
        if not target_dir:
            return

        try:
            avi_files = self.find_avi_files(target_dir)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not search for AVI files:\n{exc}")
            self.append_output(f"AVI search failed for {target_dir}: {exc}")
            return

        if not avi_files:
            self.append_output(f"No AVI files found in {target_dir}")
            messagebox.showinfo("AVI Search", "No .avi files were found.")
            return

        self.append_output(
            f"Found {len(avi_files)} AVI file(s) in {target_dir}\n"
            "Review window opened."
        )
        self.open_file_review_window(target_dir, avi_files, "AVI")

    def run_find_mp4_files(self) -> None:
        target_dir = self.require_location()
        if not target_dir:
            return

        try:
            mp4_files = self.find_mp4_files(target_dir)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not search for MP4 files:\n{exc}")
            self.append_output(f"MP4 search failed for {target_dir}: {exc}")
            return

        if not mp4_files:
            self.append_output(f"No MP4 files found in {target_dir}")
            messagebox.showinfo("MP4 Search", "No .mp4 files were found.")
            return

        self.append_output(
            f"Found {len(mp4_files)} MP4 file(s) in {target_dir}\n"
            "Review window opened."
        )
        self.open_file_review_window(target_dir, mp4_files, "MP4")

    def run_find_mixed_video_folders(self) -> None:
        target_dir = self.require_location()
        if not target_dir:
            return

        def worker():
            return self.find_mixed_video_folders(target_dir)

        def on_success(mixed_folders) -> None:
            if not mixed_folders:
                self.append_output(f"No folders with mixed video types, codecs, or resolutions found in {target_dir}")
                messagebox.showinfo("Mixed Video Search", "No folders were found with mixed video types, codecs, or resolutions.")
                return

            review_files: list[Path] = []
            for folder_path, files, extensions, codecs, resolutions, reasons, bad_files in mixed_folders:
                extension_list = ", ".join(sorted(extensions))
                codec_list = ", ".join(sorted(codecs)) if codecs else "none"
                resolution_list = ", ".join(sorted(resolutions)) if resolutions else "none"
                reason_list = ", ".join(reasons)
                bad_file_lines = []
                for bad_file_path, issues in bad_files:
                    relative_bad_file = bad_file_path.relative_to(target_dir).as_posix()
                    bad_file_lines.append(f"{relative_bad_file} ({', '.join(issues)})")
                bad_file_text = "\n".join(f"Bad file: {line}" for line in bad_file_lines)
                self.append_output(
                    f"Mixed folder found: {folder_path}\n"
                    f"Why: {reason_list}\n"
                    f"Types: {extension_list}\n"
                    f"Codecs: {codec_list}\n"
                    f"Resolutions: {resolution_list}\n"
                    f"Files: {len(files)}"
                    + (f"\n{bad_file_text}" if bad_file_text else "")
                )
                review_files.extend(files)

            self.append_output(
                f"Found {len(mixed_folders)} folder(s) with mixed video types, codecs, or resolutions in {target_dir}\n"
                "Review window opened."
            )
            self.open_mixed_video_review_window(target_dir, mixed_folders, review_files)

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not search for mixed video folders:\n{exc}")
            self.append_output(f"Mixed video search failed for {target_dir}: {exc}")

        self.run_in_background("Finding mixed video folders...", worker, on_success, on_error)

    def run_move_h264_folders(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.require_saved_destination(
            self.saved_h264_location,
            "Choose Destination Folder for H.264 Folders",
        )
        if not destination_root:
            return

        self.saved_h264_location = destination_root
        self.update_saved_destination_labels()

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled H.264 move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move H.264 Folders",
            (
                "Move folders from the selected source location if they contain H.264 video files?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled H.264 folder move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_h264_folders(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders with H.264 video files were found in {source_root}")
                messagebox.showinfo("Move H.264 Folders", "No folders containing H.264 video files were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) containing H.264 video files.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            summary = "\n".join(lines)
            self.append_output(summary)
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) containing H.264 video files.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move H.264 folders:\n{exc}")
            self.append_output(f"H.264 folder move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving H.264 folders...", worker, on_success, on_error)

    def run_move_h265_folders(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.require_saved_destination(
            self.saved_h265_location,
            "Choose Destination Folder for H.265 Folders",
        )
        if not destination_root:
            return

        self.saved_h265_location = destination_root
        self.update_saved_destination_labels()

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled H.265 move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move H.265 Folders",
            (
                "Move folders from the selected source location if they contain H.265 video files?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled H.265 folder move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_h265_folders(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders with H.265 video files were found in {source_root}")
                messagebox.showinfo("Move H.265 Folders", "No folders containing H.265 video files were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) containing H.265 video files.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            summary = "\n".join(lines)
            self.append_output(summary)
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) containing H.265 video files.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move H.265 folders:\n{exc}")
            self.append_output(f"H.265 folder move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving H.265 folders...", worker, on_success, on_error)

    def run_move_unknown_folders(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.require_saved_destination(
            self.saved_unknown_location,
            "Choose Destination Folder for Unknown Codec Folders",
        )
        if not destination_root:
            return

        self.saved_unknown_location = destination_root
        self.update_saved_destination_labels()

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled Unknown move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move Unknown Folders",
            (
                "Move folders from the selected source location if they contain video files with an unknown codec?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled Unknown folder move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_unknown_folders(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders with Unknown video codecs were found in {source_root}")
                messagebox.showinfo("Move Unknown Folders", "No folders containing video files with unknown codecs were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) containing video files with unknown codecs.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            summary = "\n".join(lines)
            self.append_output(summary)
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) containing video files with unknown codecs.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move Unknown folders:\n{exc}")
            self.append_output(f"Unknown folder move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving unknown codec folders...", worker, on_success, on_error)

    def run_move_non_mp4_mkv_folders(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.choose_directory("Choose Destination Folder for Non MP4/MKV Folders")
        if not destination_root:
            return

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled non MP4/MKV move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move Non MP4/MKV",
            (
                "Move folders from the selected source location if they contain any file that is not .mp4 or .mkv?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled non MP4/MKV folder move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_non_mp4_mkv_folders(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders with non MP4/MKV files were found in {source_root}")
                messagebox.showinfo("Move Non MP4/MKV", "No folders containing non MP4/MKV files were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) containing files other than .mp4 or .mkv.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) containing files other than .mp4 or .mkv.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move non MP4/MKV folders:\n{exc}")
            self.append_output(f"Non MP4/MKV folder move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving folders with non MP4/MKV files...", worker, on_success, on_error)

    def run_move_all_folders(self) -> None:
        source_root = self.choose_directory("Choose Source Folder to Move All Folders From")
        if not source_root:
            return

        destination_root = self.choose_directory("Choose Destination Folder for All Folders")
        if not destination_root:
            return

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled move-all-folders because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move All Folders",
            (
                "Move all folders directly inside the selected source folder?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}"
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled move-all-folders from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_all_folders(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders were found to move in {source_root}")
                messagebox.showinfo("Move All Folders", "No folders were found directly inside the selected source folder.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s).",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            messagebox.showinfo("Move Complete", f"Moved {len(moved_folders)} folder(s).")

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move all folders:\n{exc}")
            self.append_output(f"Move-all-folders failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving all folders...", worker, on_success, on_error)

    def run_move_cd1_cd2_folders(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.choose_directory("Choose Destination Folder for CD1/CD2 Folders")
        if not destination_root:
            return

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled CD1/CD2 move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Find CD1-2",
            (
                "Move folders from the selected source location if they contain a file with CD1 or CD2 in its name?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled CD1/CD2 folder move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_cd1_cd2_folders(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders with CD1/CD2 files were found in {source_root}")
                messagebox.showinfo("Find CD1-2", "No folders containing files with CD1 or CD2 in the name were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) containing files labeled CD1 or CD2.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) containing files labeled CD1 or CD2.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move CD1/CD2 folders:\n{exc}")
            self.append_output(f"CD1/CD2 folder move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving CD1/CD2 folders...", worker, on_success, on_error)

    def run_move_avi_files(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.choose_directory("Choose Destination Folder for AVI Files")
        if not destination_root:
            return

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled AVI move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move AVI Files",
            (
                "Move all .avi files found under the selected source folder into the destination folder?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}"
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled AVI file move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_avi_files(source_root, destination_root)

        def on_success(result) -> None:
            moved_files, matched_files = result
            if not matched_files:
                self.append_output(f"No AVI files were found in {source_root}")
                messagebox.showinfo("Move AVI Files", "No .avi files were found.")
                return

            lines = [
                f"Moved {len(moved_files)} AVI file(s).",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_files:
                lines.append(f"- {original_path} -> {destination_path}")

            self.append_output("\n".join(lines))
            messagebox.showinfo("Move Complete", f"Moved {len(moved_files)} AVI file(s).")

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move AVI files:\n{exc}")
            self.append_output(f"AVI file move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving AVI files...", worker, on_success, on_error)

    def run_move_folders_without_year(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.choose_directory("Choose Destination Folder for Folders Without Year")
        if not destination_root:
            return

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled no-year move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move No Year",
            (
                "Move folders from the selected source location if their names do not contain a 4-digit year?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled no-year folder move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_folders_without_year(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders without a year were found in {source_root}")
                messagebox.showinfo("Move No Year", "No folders without a 4-digit year were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) without a 4-digit year in the name.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) without a 4-digit year in the name.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move folders without a year:\n{exc}")
            self.append_output(f"No-year folder move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving folders without a year...", worker, on_success, on_error)

    def open_mixed_video_review_window(
        self,
        target_dir: Path,
        mixed_folders: list[tuple[Path, list[Path], set[str], set[str], set[str], list[str], list[tuple[Path, list[str]]]]],
        review_files: list[Path],
    ) -> None:
        review_window = tk.Toplevel(self.root)
        review_window.title("Mixed Video Folders")
        review_window.geometry("860x460")
        review_window.minsize(760, 340)
        review_window.attributes("-topmost", True)

        container = tk.Frame(review_window, padx=12, pady=12)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text=(
                "Folders with mixed video types, codecs, or resolutions were found.\n"
                "Select files to delete, then use Delete Selected to remove them."
            ),
            justify="left",
            anchor="w",
            wraplength=820,
        ).pack(fill="x", pady=(0, 10))

        list_frame = tk.Frame(container)
        list_frame.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        x_scrollbar = tk.Scrollbar(container, orient="horizontal")
        x_scrollbar.pack(fill="x", pady=(6, 0))

        listbox = tk.Listbox(
            list_frame,
            selectmode="extended",
            font=("Consolas", 10),
            yscrollcommand=scrollbar.set,
            xscrollcommand=x_scrollbar.set,
            width=0,
        )
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=listbox.yview)
        x_scrollbar.config(command=listbox.xview)

        for folder_path, files, extensions, codecs, resolutions, reasons, bad_files in mixed_folders:
            relative_folder = folder_path.relative_to(target_dir).as_posix() if folder_path != target_dir else "."
            extension_list = ", ".join(sorted(extensions))
            codec_list = ", ".join(sorted(codecs)) if codecs else "none"
            resolution_list = ", ".join(sorted(resolutions)) if resolutions else "none"
            reason_list = ", ".join(reasons)
            listbox.insert(
                "end",
                f"[Folder] {relative_folder} ({reason_list}) | ext: {extension_list} | codec: {codec_list} | res: {resolution_list}",
            )
            item_index = listbox.size() - 1
            listbox.itemconfig(item_index, foreground="blue")
            for bad_file_path, issues in bad_files:
                listbox.insert(
                    "end",
                    f"  [Bad] {bad_file_path.relative_to(target_dir).as_posix()} | {', '.join(issues)}",
                )
                item_index = listbox.size() - 1
                listbox.itemconfig(item_index, foreground="#b36b00")
            for file_path in files:
                listbox.insert("end", f"  {file_path.relative_to(target_dir).as_posix()}")

        def build_path_by_index() -> dict[int, Path]:
            path_by_index: dict[int, Path] = {}
            current_file_index = 0
            for row_index in range(listbox.size()):
                if listbox.get(row_index).startswith("[Folder]") or listbox.get(row_index).startswith("  [Bad]"):
                    continue
                if current_file_index >= len(review_files):
                    break
                path_by_index[row_index] = review_files[current_file_index]
                current_file_index += 1
            return path_by_index

        def delete_mixed_files(file_indices: list[int]) -> None:
            if not file_indices:
                messagebox.showinfo("No Selection", "Select one or more video files first.")
                return

            path_by_index = build_path_by_index()

            deleted_count = 0

            for row_index in reversed(file_indices):
                file_path = path_by_index.get(row_index)
                if file_path is None:
                    continue

                try:
                    file_path.unlink()
                except Exception as exc:
                    messagebox.showerror("Delete Failed", f"Could not delete:\n{file_path}\n\n{exc}")
                    self.append_output(f"Failed to delete video file: {file_path}\nReason: {exc}")
                    continue

                listbox.delete(row_index)
                review_files.remove(file_path)
                deleted_count += 1
                self.append_output(f"Deleted video file from mixed folder: {file_path}")

            status_parts: list[str] = []
            if deleted_count:
                status_parts.append(f"Deleted {deleted_count} video file(s).")

            if status_parts:
                messagebox.showinfo("Mixed Video Review", "\n".join(status_parts))

        def delete_selected_mixed_files() -> None:
            selected_indices = listbox.curselection()
            file_indices = [
                index
                for index in selected_indices
                if not listbox.get(index).startswith("[Folder]") and not listbox.get(index).startswith("  [Bad]")
            ]
            if not file_indices:
                messagebox.showinfo("No Selection", "Select one or more video files first.", parent=review_window)
                return

            confirmed = messagebox.askyesno(
                "Delete Selected Video Files",
                f"Delete the {len(file_indices)} selected video file(s)?",
                parent=review_window,
            )
            if not confirmed:
                return

            delete_mixed_files(file_indices)
            review_window.destroy()

        button_row = tk.Frame(container)
        button_row.pack(fill="x", pady=(10, 0))

        ttk.Button(
            button_row,
            text="Delete Selected",
            width=16,
            style="Danger.TButton",
            command=lambda: self.run_with_progress("Deleting selected mixed video files...", delete_selected_mixed_files),
        ).pack(side="left")
        ttk.Button(
            button_row,
            text="Close",
            width=12,
            style="App.TButton",
            command=review_window.destroy,
        ).pack(side="left", padx=(8, 0))
        self.apply_theme_to_widget(review_window)

    def run_named_folder_list(self, item_label: str, picker_title: str, complete_title: str) -> None:
        target_dir = self.choose_directory(picker_title)
        if not target_dir:
            return
        include_file_count = messagebox.askyesno(
            f"List {item_label}",
            f"Include file counts next to each {item_label[:-1].lower() if item_label.endswith('s') else item_label.lower()} folder?",
        )

        try:
            output_path, folder_count = write_folder_list(target_dir, include_file_count=include_file_count)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not list {item_label.lower()}:\n{exc}")
            self.append_output(f"{item_label} listing failed for {target_dir}: {exc}")
            return

        self.append_output(
            f"{item_label} listing complete for {target_dir}\n"
            f"Saved to: {output_path}\n"
            f"Found {folder_count} {item_label.lower()} one level down."
        )
        messagebox.showinfo(
            complete_title,
            f"Saved report to:\n{output_path}\n\nFound {folder_count} {item_label.lower()}.",
        )

    def run_named_folder_list_with_size(self, item_label: str, picker_title: str, complete_title: str) -> None:
        target_dir = self.choose_directory(picker_title)
        if not target_dir:
            return

        try:
            output_path, folder_count = write_folder_list(target_dir, include_folder_size=True)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not list {item_label.lower()} with sizes:\n{exc}")
            self.append_output(f"{item_label} size listing failed for {target_dir}: {exc}")
            return

        self.append_output(
            f"{item_label} size listing complete for {target_dir}\n"
            f"Saved to: {output_path}\n"
            f"Found {folder_count} {item_label.lower()} one level down."
        )
        messagebox.showinfo(
            complete_title,
            f"Saved report to:\n{output_path}\n\nFound {folder_count} {item_label.lower()}.",
        )

    def run_folder_list(self) -> None:
        self.run_named_folder_list("Movies", "Choose Folder to List Movies", "Movie List Complete")

    def run_tv_show_list(self) -> None:
        self.run_named_folder_list("TV Shows", "Choose Folder to List TV Shows", "TV Show List Complete")

    def run_movie_list_with_size(self) -> None:
        self.run_named_folder_list_with_size(
            "Movies",
            "Choose Folder to List Movies With Sizes",
            "Movie Size List Complete",
        )

    def run_folder_total_report(self) -> None:
        target_dir = self.choose_directory("Choose Folder to Count Subfolders")
        if not target_dir:
            return

        try:
            output_path, folder_count = write_folder_total(target_dir)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not count folders:\n{exc}")
            self.append_output(f"Folder count report failed for {target_dir}: {exc}")
            return

        self.append_output(
            f"Folder count report complete for {target_dir}\n"
            f"Saved to: {output_path}\n"
            f"Found {folder_count} folders one level down."
        )
        messagebox.showinfo(
            "Folder Count Complete",
            f"Saved report to:\n{output_path}\n\nFound {folder_count} folders.",
        )

    def run_create_movie_folders(self) -> None:
        list_path = self.choose_text_file("Choose Text File for Movie Folders")
        if not list_path:
            return

        destination_root = self.choose_directory("Choose Destination Folder for Movie Folders")
        if not destination_root:
            return

        confirmed = messagebox.askyesno(
            "Make Movie Folders",
            (
                "Create one folder per line from the selected text file and place a dummy.txt file inside each folder?\n\n"
                f"List file: {list_path}\n"
                f"Destination: {destination_root}"
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled movie folder creation from {list_path}")
            return

        try:
            created_folders, existing_folder_count = create_movie_folders(list_path, destination_root)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not create movie folders:\n{exc}")
            self.append_output(f"Movie folder creation failed from {list_path} into {destination_root}: {exc}")
            return

        if not created_folders:
            self.set_status("No movie names found")
            self.append_output(f"No movie names were found in {list_path}")
            messagebox.showinfo("Make Movie Folders", "No movie names were found in the selected text file.")
            return

        preview = "\n".join(f"- {folder_path.name}" for folder_path in created_folders[:20])
        extra_count = max(0, len(created_folders) - 20)
        if extra_count:
            preview = f"{preview}\n- ... and {extra_count} more"

        self.set_status(f"Created {len(created_folders)} movie folder(s)")
        self.append_output(
            f"Created {len(created_folders)} movie folder(s) in {destination_root}\n"
            f"Source list: {list_path}\n"
            f"Folders that already existed: {existing_folder_count}\n"
            f"Preview:\n{preview}"
        )
        messagebox.showinfo(
            "Make Movie Folders",
            f"Created {len(created_folders)} movie folder(s) in:\n{destination_root}",
        )

    def run_move_folders_by_year(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        year_value = simpledialog.askstring(
            "Move By Year",
            "Enter the 4-digit year to match in folder names:",
            parent=self.root,
        )
        if year_value is None:
            self.append_output("Canceled move by year.")
            return

        target_year = year_value.strip()
        if not re.fullmatch(r"(19|20)\d{2}", target_year):
            messagebox.showerror("Invalid Year", "Enter a valid 4-digit year like 1999 or 2024.")
            self.append_output(f"Canceled move by year because the year was invalid: {year_value!r}")
            return

        destination_root = self.choose_directory("Choose Destination Folder for Year-Labeled Folders")
        if not destination_root:
            return

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled year-based move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move By Year",
            (
                f"Move folders from the selected source location if their names include the year {target_year}?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(
                f"Canceled moving year-labeled folders from {source_root} to {destination_root} for year {target_year}"
            )
            return

        def worker():
            return self.move_folders_by_year(source_root, destination_root, target_year)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders labeled with year {target_year} were found in {source_root}")
                messagebox.showinfo("Move By Year", f"No folders containing the year {target_year} were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) labeled with year {target_year}.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) labeled with year {target_year}.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move folders by year:\n{exc}")
            self.append_output(
                f"Year-based folder move failed from {source_root} to {destination_root} for year {target_year}: {exc}"
            )

        self.run_in_background("Moving folders by year...", worker, on_success, on_error)

    def run_move_folders_with_text_after_year(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.choose_directory("Choose Destination Folder for Names With Text After Year")
        if not destination_root:
            return

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled move-after-year because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move After Year",
            (
                "Move folders whose names contain extra text after a 4-digit year?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Example match: Movie Name (2020) Extended\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(
                f"Canceled moving folders with text after year from {source_root} to {destination_root}"
            )
            return

        def worker():
            return self.move_folders_with_text_after_year(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders with extra text after a year were found in {source_root}")
                messagebox.showinfo("Move After Year", "No folders with extra text after a year were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) with extra text after a year.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) with extra text after a year.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move folders with text after year:\n{exc}")
            self.append_output(
                f"Move-after-year failed from {source_root} to {destination_root}: {exc}"
            )

        self.run_in_background("Moving folders with text after year...", worker, on_success, on_error)

    def run_find_duplicate_folders(self) -> None:
        target_dir = self.require_location()
        if not target_dir:
            return

        try:
            duplicates = self.find_duplicate_folders(target_dir)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not find duplicate folders:\n{exc}")
            self.append_output(f"Duplicate folder search failed for {target_dir}: {exc}")
            return

        if not duplicates:
            self.append_output(f"No duplicate folder names were found in {target_dir}")
            messagebox.showinfo("Find Duplicates", "No duplicate folder names were found.")
            return

        lines = [
            f"Duplicate folder names in {target_dir}:",
            "",
        ]
        total_matches = 0
        for folder_name, paths in duplicates.items():
            total_matches += len(paths)
            lines.append(f"[{folder_name}] ({len(paths)} matches)")
            for path in paths:
                lines.append(f"- {path.relative_to(target_dir).as_posix()}")
            lines.append("")

        summary = "\n".join(lines).rstrip()
        self.append_output(summary)
        messagebox.showinfo(
            "Find Duplicates",
            f"Found {len(duplicates)} duplicate folder name group(s) across {total_matches} folders.",
        )

    def run_find_duplicate_folders_between_directories(self) -> None:
        first_dir = self.require_location()
        if not first_dir:
            return

        second_dir = self.require_compare_location()
        if not second_dir:
            return

        self.compare_second_location = second_dir
        self.update_compare_location_label()
        self.update_location_button_colors()

        if second_dir == first_dir:
            messagebox.showerror(
                "Invalid Folder",
                "Choose a different second folder to compare.",
            )
            self.append_output(
                f"Canceled duplicate folder comparison because both folders were the same.\n"
                f"Folder 1: {first_dir}\nFolder 2: {second_dir}"
            )
            return

        def worker():
            duplicates = self.find_duplicate_folders_between_directories(first_dir, second_dir)
            left_group_file_size_maps = {
                folder_name: self.build_folder_file_size_maps(first_paths)
                for folder_name, (first_paths, _second_paths) in duplicates.items()
            }
            right_group_file_size_maps = {
                folder_name: self.build_folder_file_size_maps(second_paths)
                for folder_name, (_first_paths, second_paths) in duplicates.items()
            }
            return duplicates, left_group_file_size_maps, right_group_file_size_maps

        def on_success(result) -> None:
            duplicates, left_group_file_size_maps, right_group_file_size_maps = result
            if not duplicates:
                self.set_status("No matching folder names found")
                self.append_output(
                    f"No matching folder names were found between:\n{first_dir}\n{second_dir}"
                )
                messagebox.showinfo("Compare 2 Dirs", "No matching folder names were found between the two folders.")
                return

            total_matches = sum(len(first_paths) + len(second_paths) for first_paths, second_paths in duplicates.values())
            self.append_output(
                "Matching folder names between two folders:\n"
                f"Folder 1: {first_dir}\n"
                f"Folder 2: {second_dir}\n"
                f"Matching groups: {len(duplicates)}\n"
                f"Matched folders: {total_matches}"
            )
            self.set_status(f"Compare found {len(duplicates)} matching group(s)")
            self.open_compare_results_window(
                first_dir,
                second_dir,
                duplicates,
                left_group_file_size_maps=left_group_file_size_maps,
                right_group_file_size_maps=right_group_file_size_maps,
            )
            messagebox.showinfo(
                "Compare 2 Dirs",
                f"Found {len(duplicates)} matching folder name group(s) across both folders.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not compare folders:\n{exc}")
            self.set_status("Compare failed")
            self.append_output(f"Duplicate folder comparison failed between {first_dir} and {second_dir}: {exc}")

        self.run_in_background("Comparing folders...", worker, on_success, on_error)

    def run_move_folder1_to_folder2(self) -> None:
        first_dir = self.require_location()
        if not first_dir:
            return

        second_dir = self.require_compare_location()
        if not second_dir:
            return

        self.compare_second_location = second_dir
        self.update_compare_location_label()
        self.update_location_button_colors()

        if second_dir == first_dir or first_dir in second_dir.parents:
            messagebox.showerror(
                "Invalid Folder",
                "Choose Folder 2 outside Folder 1.",
            )
            self.append_output(
                f"Canceled moving Folder 1 to Folder 2 because Folder 2 is the same as or inside Folder 1.\n"
                f"Folder 1: {first_dir}\nFolder 2: {second_dir}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move 1 to 2",
            (
                "Move all files and folders directly inside Folder 1 into Folder 2?\n\n"
                f"Folder 1: {first_dir}\n"
                f"Folder 2: {second_dir}"
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled moving items from Folder 1 {first_dir} to Folder 2 {second_dir}")
            return

        def worker():
            return self.move_all_items(first_dir, second_dir)

        def on_success(result) -> None:
            moved_items, matched_items = result
            if not matched_items:
                self.append_output(f"No items were found directly inside Folder 1: {first_dir}")
                messagebox.showinfo("Move 1 to 2", "No items were found directly inside Folder 1.")
                return

            lines = [
                f"Moved {len(moved_items)} item(s) from Folder 1 to Folder 2.",
                f"Folder 1: {first_dir}",
                f"Folder 2: {second_dir}",
                "",
            ]
            for original_path, destination_path in moved_items:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            self.set_status(f"Moved {len(moved_items)} item(s) from Folder 1 to Folder 2")
            messagebox.showinfo("Move Complete", f"Moved {len(moved_items)} item(s) from Folder 1 to Folder 2.")

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move Folder 1 items to Folder 2:\n{exc}")
            self.append_output(f"Move 1 to 2 failed from {first_dir} to {second_dir}: {exc}")

        self.run_in_background("Moving Folder 1 items to Folder 2...", worker, on_success, on_error)

    def run_move_folder2_to_folder1(self) -> None:
        first_dir = self.require_location()
        if not first_dir:
            return

        second_dir = self.require_compare_location()
        if not second_dir:
            return

        self.compare_second_location = second_dir
        self.update_compare_location_label()
        self.update_location_button_colors()

        if second_dir == first_dir or second_dir in first_dir.parents:
            messagebox.showerror(
                "Invalid Folder",
                "Choose Folder 1 outside Folder 2.",
            )
            self.append_output(
                f"Canceled moving Folder 2 to Folder 1 because Folder 1 is the same as or inside Folder 2.\n"
                f"Folder 1: {first_dir}\nFolder 2: {second_dir}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move 2 to 1",
            (
                "Move all files and folders directly inside Folder 2 into Folder 1?\n\n"
                f"Folder 2: {second_dir}\n"
                f"Folder 1: {first_dir}"
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled moving items from Folder 2 {second_dir} to Folder 1 {first_dir}")
            return

        def worker():
            return self.move_all_items(second_dir, first_dir)

        def on_success(result) -> None:
            moved_items, matched_items = result
            if not matched_items:
                self.append_output(f"No items were found directly inside Folder 2: {second_dir}")
                messagebox.showinfo("Move 2 to 1", "No items were found directly inside Folder 2.")
                return

            lines = [
                f"Moved {len(moved_items)} item(s) from Folder 2 to Folder 1.",
                f"Folder 2: {second_dir}",
                f"Folder 1: {first_dir}",
                "",
            ]
            for original_path, destination_path in moved_items:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            self.set_status(f"Moved {len(moved_items)} item(s) from Folder 2 to Folder 1")
            messagebox.showinfo("Move Complete", f"Moved {len(moved_items)} item(s) from Folder 2 to Folder 1.")

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move Folder 2 items to Folder 1:\n{exc}")
            self.append_output(f"Move 2 to 1 failed from {second_dir} to {first_dir}: {exc}")

        self.run_in_background("Moving Folder 2 items to Folder 1...", worker, on_success, on_error)

    def run_video_scan(self) -> None:
        target_dir = self.choose_directory("Choose Folder to Scan Videos")
        if not target_dir:
            return

        def worker():
            return write_report(target_dir)

        def on_success(result) -> None:
            output_path, row_count = result
            self.append_output(
                f"Video scan complete for {target_dir}\n"
                f"Saved to: {output_path}\n"
                f"Listed {row_count} items."
            )
            messagebox.showinfo(
                "Video Scan Complete",
                f"Saved report to:\n{output_path}\n\nListed {row_count} items.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not scan videos:\n{exc}")
            self.append_output(f"Video scan failed for {target_dir}: {exc}")

        self.run_in_background("Scanning videos...", worker, on_success, on_error)

    def run_resolution_scan(self) -> None:
        target_dir = self.require_location()
        if not target_dir:
            return

        def worker():
            return write_resolution_report(target_dir)

        def on_success(result) -> None:
            output_path, row_count = result
            self.set_status(f"Resolution check listed {row_count} video file(s)")
            self.append_output(
                f"Resolution check complete for {target_dir}\n"
                f"Saved to: {output_path}\n"
                f"Listed {row_count} video file(s)."
            )
            messagebox.showinfo(
                "Resolution Check Complete",
                f"Saved report to:\n{output_path}\n\nListed {row_count} video file(s).",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not check video resolutions:\n{exc}")
            self.set_status("Resolution check failed")
            self.append_output(f"Resolution check failed for {target_dir}: {exc}")

        self.run_in_background("Checking video resolutions...", worker, on_success, on_error)

    def run_h264_h265_scan(self) -> None:
        target_dir = self.require_location()
        if not target_dir:
            return

        def worker():
            return write_h264_h265_report(target_dir)

        def on_success(result) -> None:
            output_path, row_count = result
            self.set_status(f"H.264 to H.265 check listed {row_count} video file(s)")
            self.append_output(
                f"H.264 to H.265 check complete for {target_dir}\n"
                f"Saved to: {output_path}\n"
                f"Listed {row_count} matching video file(s)."
            )
            messagebox.showinfo(
                "H.264 to H.265 Check Complete",
                f"Saved report to:\n{output_path}\n\nListed {row_count} matching video file(s).",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not check H.264 to H.265 videos:\n{exc}")
            self.set_status("H.264 to H.265 check failed")
            self.append_output(f"H.264 to H.265 check failed for {target_dir}: {exc}")

        self.run_in_background("Checking H.264 to H.265 videos...", worker, on_success, on_error)

    def run_move_1080p_folders(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.choose_directory("Choose Destination Folder for 1080p Folders")
        if not destination_root:
            return

        self.saved_1080p_location = destination_root
        self.update_saved_destination_labels()
        self.save_settings()

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled 1080p move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move 1080p Folders",
            (
                "Move folders from the selected source location if they contain 1080p video files?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled 1080p folder move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_1080p_folders(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders with 1080p video files were found in {source_root}")
                messagebox.showinfo("Move 1080p Folders", "No folders containing 1080p video files were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) containing 1080p video files.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            summary = "\n".join(lines)
            self.append_output(summary)
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) containing 1080p video files.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move 1080p folders:\n{exc}")
            self.append_output(f"1080p folder move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving 1080p folders...", worker, on_success, on_error)

    def run_move_720p_folders(self) -> None:
        source_root = self.require_location()
        if not source_root:
            return

        destination_root = self.choose_directory("Choose Destination Folder for 720p Folders")
        if not destination_root:
            return

        if destination_root == source_root or source_root in destination_root.parents:
            messagebox.showerror(
                "Invalid Destination",
                "Choose a destination folder outside the source folder.",
            )
            self.append_output(
                f"Canceled 720p move because destination is inside the source folder.\n"
                f"Source: {source_root}\nDestination: {destination_root}"
            )
            return

        confirmed = messagebox.askyesno(
            "Move 720p Folders",
            (
                "Move folders from the selected source location if they contain 720p video files?\n\n"
                f"Source: {source_root}\n"
                f"Destination: {destination_root}\n\n"
                "Only folders directly inside the source location will be checked."
            ),
        )
        if not confirmed:
            self.append_output(f"Canceled 720p folder move from {source_root} to {destination_root}")
            return

        def worker():
            return self.move_720p_folders(source_root, destination_root)

        def on_success(result) -> None:
            moved_folders, matched_folders = result
            if not matched_folders:
                self.append_output(f"No folders with 720p video files were found in {source_root}")
                messagebox.showinfo("Move 720p Folders", "No folders containing 720p video files were found.")
                return

            lines = [
                f"Moved {len(moved_folders)} folder(s) containing 720p video files.",
                f"Source: {source_root}",
                f"Destination: {destination_root}",
                "",
            ]
            for original_path, destination_path in moved_folders:
                lines.append(f"- {original_path.name} -> {destination_path}")

            self.append_output("\n".join(lines))
            messagebox.showinfo(
                "Move Complete",
                f"Moved {len(moved_folders)} folder(s) containing 720p video files.",
            )

        def on_error(exc: Exception) -> None:
            messagebox.showerror("Error", f"Could not move 720p folders:\n{exc}")
            self.append_output(f"720p folder move failed from {source_root} to {destination_root}: {exc}")

        self.run_in_background("Moving 720p folders...", worker, on_success, on_error)

    def run_cleanup_tool(self) -> None:
        target_dir = self.require_location()
        if not target_dir:
            return

        remove_small_files = messagebox.askyesno(
            "Delete Small Files",
            "Do you also want to delete files smaller than a size you choose?",
        )

        size_limit: int | None = None
        if remove_small_files:
            size_limit = prompt_size_limit_mb(self.root)
            if size_limit is None:
                self.append_output(f"Canceled cleanup for {target_dir} before deleting small files.")
                return

        try:
            deleted_files, deleted_folders = run_cleanup(target_dir, remove_small_files, size_limit or 1)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not clean directory:\n{exc}")
            self.append_output(f"Cleanup failed for {target_dir}: {exc}")
            return

        summary = format_cleanup_results(target_dir, deleted_files, deleted_folders, size_limit)
        self.append_output(summary)
        size_text = f" under {format_size_label(size_limit)}" if size_limit is not None else ""
        messagebox.showinfo(
            "Cleanup Complete",
            f"Deleted {len(deleted_folders)} empty folders and {len(deleted_files)} small files{size_text}.",
        )

    def run_folder_each_file(self) -> None:
        target_dir = self.require_location()
        if not target_dir:
            return

        confirmed = messagebox.askyesno(
            "Folder Each File",
            "Move each file in the selected folder into its own subfolder?\n\nOnly files directly inside that folder will be moved.",
        )
        if not confirmed:
            self.append_output(f"Canceled organizing files in {target_dir}")
            return

        try:
            moved_count, skipped_count = self.folder_each_file(target_dir)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not organize files:\n{exc}")
            self.append_output(f"File organizing failed for {target_dir}: {exc}")
            return

        self.append_output(
            f"Organized files in {target_dir}\n"
            f"Moved {moved_count} files into individual folders.\n"
            f"Skipped {skipped_count} items."
        )
        messagebox.showinfo(
            "Organize Complete",
            f"Moved {moved_count} files into their own folders.",
        )


def main() -> int:
    root = tk.Tk()
    app = FolderToolsApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
