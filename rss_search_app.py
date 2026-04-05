from __future__ import annotations

import json
import re
import csv
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, scrolledtext, ttk
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
import tkinter as tk


SETTINGS_FILE = Path(__file__).with_name("rss_search_settings.json")
USER_AGENT = "Mozilla/5.0 RSS Search App"
SIZE_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*(kb|mb|gb|tb)", re.IGNORECASE)
SIZE_FILTER_OPTIONS = (
    "Any Size",
    "Up to 2 GB",
    "Up to 3 GB",
    "4 GB and Above",
    "Custom Max (MB)",
)


@dataclass
class FeedItem:
    title: str
    link: str
    published: str
    description: str
    size_bytes: int | None
    matched_query: str = ""


def parse_size_to_bytes(text: str) -> int | None:
    match = SIZE_PATTERN.search(text)
    if not match:
        return None

    value = float(match.group(1))
    unit = match.group(2).lower()
    multiplier = {
        "kb": 1024,
        "mb": 1024**2,
        "gb": 1024**3,
        "tb": 1024**4,
    }[unit]
    return int(value * multiplier)


def format_size(size_bytes: int | None) -> str:
    if size_bytes is None:
        return "Unknown"

    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size_bytes} B"


def element_text(element: ET.Element | None, tag_names: tuple[str, ...]) -> str:
    if element is None:
        return ""
    for tag_name in tag_names:
        found = element.find(tag_name)
        if found is not None and found.text:
            return found.text.strip()
    return ""


def strip_html(text: str) -> str:
    text = unescape(text)
    return re.sub(r"<[^>]+>", " ", text).strip()


def parse_feed(xml_text: str) -> list[FeedItem]:
    root = ET.fromstring(xml_text)
    items: list[FeedItem] = []

    channel_items = root.findall("./channel/item")
    if not channel_items:
        channel_items = root.findall(".//{http://www.w3.org/2005/Atom}entry")

    for item in channel_items:
        title = element_text(item, ("title", "{http://www.w3.org/2005/Atom}title")) or "(No title)"
        link = element_text(item, ("link",))
        if not link:
            atom_link = item.find("{http://www.w3.org/2005/Atom}link")
            if atom_link is not None:
                link = atom_link.attrib.get("href", "").strip()

        published_raw = element_text(
            item,
            ("pubDate", "published", "updated", "{http://www.w3.org/2005/Atom}updated"),
        )
        published = published_raw
        if published_raw:
            try:
                published = parsedate_to_datetime(published_raw).strftime("%Y-%m-%d %H:%M")
            except (TypeError, ValueError, IndexError, OverflowError):
                published = published_raw

        description_raw = element_text(
            item,
            ("description", "summary", "{http://www.w3.org/2005/Atom}summary"),
        )
        description = strip_html(description_raw)
        size_bytes = parse_size_to_bytes(f"{title}\n{description}")

        items.append(
            FeedItem(
                title=title,
                link=link,
                published=published,
                description=description,
                size_bytes=size_bytes,
            )
        )

    return items


def normalize_feed_url(url: str) -> str:
    cleaned = url.strip()
    if cleaned and "://" not in cleaned:
        cleaned = f"https://{cleaned}"
    return collapse_repeated_url(cleaned)


def collapse_repeated_url(url: str) -> str:
    cleaned = url.strip()
    if not cleaned:
        return ""
    midpoint = len(cleaned) // 2
    if len(cleaned) % 2 == 0 and cleaned[:midpoint] == cleaned[midpoint:]:
        return cleaned[:midpoint]
    return cleaned


def sanitize_saved_feeds(feeds: list[object]) -> list[str]:
    unique_feeds: list[str] = []
    seen: set[str] = set()
    for feed in feeds:
        if not isinstance(feed, str):
            continue
        normalized = normalize_feed_url(feed)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        unique_feeds.append(normalized)
    return unique_feeds


class RssSearchApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("RSS Search")
        self.root.geometry("980x680")
        self.root.minsize(840, 540)

        self.feed_url_var = tk.StringVar()
        self.search_var = tk.StringVar()
        self.h265_var = tk.BooleanVar(value=True)
        self.p1080_var = tk.BooleanVar(value=True)
        self.max_size_var = tk.StringVar()
        self.size_filter_var = tk.StringVar(value="Any Size")
        self.export_folder_var = tk.StringVar()
        self.saved_feeds: list[str] = []
        self.dark_mode = False

        self.status_var = tk.StringVar(value="Ready")
        self.results: list[FeedItem] = []
        self.filtered_cache: list[FeedItem] = []
        self.style = ttk.Style(self.root)

        self.configure_styles()
        self.build_ui()
        self.load_settings()

    def get_theme_palette(self) -> dict[str, str]:
        if self.dark_mode:
            return {
                "root_bg": "#17181c",
                "surface_bg": "#20242b",
                "border": "#4a505c",
                "text": "#f2f4f8",
                "input_bg": "#111318",
                "input_fg": "#eef2f7",
                "button_bg": "#38465a",
                "button_active": "#44556d",
                "select_bg": "#4e647f",
            }
        return {
            "root_bg": "#f3f5f8",
            "surface_bg": "#ffffff",
            "border": "#b8c1cc",
            "text": "#1f2937",
            "input_bg": "#ffffff",
            "input_fg": "#111827",
            "button_bg": "#e6edf9",
            "button_active": "#d7e3f7",
            "select_bg": "#cddcf7",
        }

    def configure_styles(self) -> None:
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        palette = self.get_theme_palette()
        self.style.configure(".", background=palette["root_bg"], foreground=palette["text"])
        self.style.configure("TFrame", background=palette["root_bg"])
        self.style.configure("TLabel", background=palette["root_bg"], foreground=palette["text"])
        self.style.configure(
            "TLabelframe",
            background=palette["surface_bg"],
            bordercolor=palette["border"],
            relief="solid",
            borderwidth=1,
        )
        self.style.configure("TLabelframe.Label", background=palette["root_bg"], foreground=palette["text"])
        self.style.configure(
            "TButton",
            padding=(10, 6),
            background=palette["button_bg"],
            foreground=palette["text"],
            borderwidth=1,
            relief="solid",
        )
        self.style.map("TButton", background=[("active", palette["button_active"])])
        self.style.configure(
            "Treeview",
            background=palette["input_bg"],
            fieldbackground=palette["input_bg"],
            foreground=palette["text"],
        )
        self.style.map("Treeview", background=[("selected", palette["select_bg"])], foreground=[("selected", palette["text"])])

    def apply_theme_to_widget(self, widget: tk.Misc) -> None:
        palette = self.get_theme_palette()
        parent_bg = palette["root_bg"]
        master = getattr(widget, "master", None)
        if master is not None and hasattr(master, "cget"):
            try:
                parent_bg = master.cget("bg")
            except tk.TclError:
                parent_bg = palette["root_bg"]
        if isinstance(widget, (tk.Tk, tk.Frame)):
            widget.configure(bg=palette["root_bg"])
        elif isinstance(widget, tk.Label):
            widget.configure(bg=parent_bg, fg=palette["text"])
        elif isinstance(widget, tk.Listbox):
            widget.configure(
                bg=palette["input_bg"],
                fg=palette["input_fg"],
                selectbackground=palette["select_bg"],
                selectforeground=palette["text"],
            )
        elif isinstance(widget, (tk.Text, scrolledtext.ScrolledText)):
            widget.configure(
                bg=palette["input_bg"],
                fg=palette["input_fg"],
                insertbackground=palette["text"],
                selectbackground=palette["select_bg"],
                selectforeground=palette["text"],
            )
        elif isinstance(widget, tk.Scale):
            widget.configure(
                bg=palette["root_bg"],
                fg=palette["text"],
                troughcolor=palette["input_bg"],
                activebackground=palette["button_active"],
                highlightbackground=palette["root_bg"],
            )
        for child in widget.winfo_children():
            self.apply_theme_to_widget(child)

    def set_theme_mode(self, value: str) -> None:
        self.dark_mode = float(value) >= 0.5
        self.configure_styles()
        self.apply_theme_to_widget(self.root)
        self.save_settings()

    def build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=14)
        container.pack(fill="both", expand=True)

        header_row = ttk.Frame(container)
        header_row.pack(fill="x")

        header_block = ttk.Frame(header_row)
        header_block.pack(side="left", fill="x", expand=True)

        header = ttk.Label(header_block, text="RSS Search", font=("Segoe UI", 16, "bold"))
        header.pack(anchor="w")

        subtitle = ttk.Label(
            header_block,
            text="Paste any RSS feed URL, then search and filter the items.",
        )
        subtitle.pack(anchor="w", pady=(4, 12))

        theme_block = tk.Frame(header_row)
        theme_block.pack(side="right", anchor="ne")
        tk.Label(theme_block, text="Light / Dark", font=("Segoe UI", 9, "bold")).pack(anchor="e")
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
            command=self.set_theme_mode,
        )
        self.theme_scale.pack(anchor="e", pady=(4, 0))
        self.theme_scale.set(1 if self.dark_mode else 0)

        feed_frame = ttk.LabelFrame(container, text="Feed", padding=10)
        feed_frame.pack(fill="x", pady=(0, 12))

        ttk.Label(feed_frame, text="RSS Feed URL").grid(row=0, column=0, sticky="w")
        feed_entry = ttk.Entry(feed_frame, textvariable=self.feed_url_var)
        feed_entry.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(feed_frame, text="Search Feed", command=self.run_search).grid(row=1, column=1, sticky="ew")
        ttk.Button(feed_frame, text="Save Feed", command=self.save_current_feed).grid(row=1, column=2, sticky="ew", padx=(8, 0))

        ttk.Label(feed_frame, text="Saved Feeds").grid(row=2, column=0, sticky="w", pady=(10, 0))
        self.saved_feed_list = tk.Listbox(feed_frame, height=4)
        self.saved_feed_list.grid(row=3, column=0, columnspan=2, sticky="ew", padx=(0, 8))
        self.saved_feed_list.bind("<<ListboxSelect>>", self.on_saved_feed_select)
        saved_feed_button_frame = ttk.Frame(feed_frame)
        saved_feed_button_frame.grid(row=3, column=2, sticky="nsew")
        ttk.Button(saved_feed_button_frame, text="Copy Feed", command=self.copy_selected_feed).pack(fill="x")
        ttk.Button(saved_feed_button_frame, text="Remove Feed", command=self.remove_selected_feed).pack(fill="x", pady=(8, 0))
        ttk.Label(feed_frame, text="Queue Folder").grid(row=4, column=0, sticky="w", pady=(10, 0))
        ttk.Entry(feed_frame, textvariable=self.export_folder_var).grid(row=5, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(feed_frame, text="Set Queue Folder", command=self.choose_export_folder).grid(row=5, column=1, sticky="ew")
        feed_frame.columnconfigure(0, weight=1)

        filter_frame = ttk.LabelFrame(container, text="Filters", padding=10)
        filter_frame.pack(fill="x", pady=(0, 12))

        ttk.Label(filter_frame, text="Search Text Or List (one per line)").grid(row=0, column=0, sticky="w")
        self.search_text = scrolledtext.ScrolledText(filter_frame, wrap="word", height=4, width=40, font=("Consolas", 10))
        self.search_text.grid(row=1, column=0, sticky="ew", padx=(0, 8))

        ttk.Checkbutton(filter_frame, text="H.265", variable=self.h265_var).grid(row=1, column=1, sticky="w", padx=8)
        ttk.Checkbutton(filter_frame, text="1080p", variable=self.p1080_var).grid(row=1, column=2, sticky="w", padx=8)

        ttk.Label(filter_frame, text="Size Filter").grid(row=0, column=3, sticky="w")
        self.size_filter_combo = ttk.Combobox(
            filter_frame,
            textvariable=self.size_filter_var,
            values=SIZE_FILTER_OPTIONS,
            state="readonly",
            width=18,
        )
        self.size_filter_combo.grid(row=1, column=3, sticky="w", padx=(8, 0))
        self.size_filter_combo.bind("<<ComboboxSelected>>", self.on_size_filter_change)
        ttk.Label(filter_frame, text="Custom Max (MB)").grid(row=0, column=4, sticky="w", padx=(12, 0))
        self.max_size_entry = ttk.Entry(filter_frame, textvariable=self.max_size_var, width=12)
        self.max_size_entry.grid(row=1, column=4, sticky="w", padx=(12, 0))
        ttk.Button(filter_frame, text="Apply Filters", command=self.refresh_results).grid(row=1, column=5, sticky="ew", padx=(12, 0))
        ttk.Button(filter_frame, text="Save Matches", command=self.save_matches).grid(row=1, column=6, sticky="ew", padx=(12, 0))
        preset_row = ttk.Frame(filter_frame)
        preset_row.grid(row=2, column=0, columnspan=7, sticky="w", pady=(10, 0))
        ttk.Button(preset_row, text="Preset: H.265 + 1080p", command=lambda: self.apply_filter_preset(True, True)).pack(side="left")
        ttk.Button(preset_row, text="Preset: Clear", command=lambda: self.apply_filter_preset(False, False)).pack(side="left", padx=(8, 0))

        filter_frame.columnconfigure(0, weight=1)
        self.update_size_filter_state()

        result_frame = ttk.LabelFrame(container, text="Results", padding=10)
        result_frame.pack(fill="both", expand=True)

        columns = ("published", "size")
        self.tree = ttk.Treeview(result_frame, columns=columns, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Title")
        self.tree.heading("published", text="Published")
        self.tree.heading("size", text="Size")
        self.tree.column("#0", width=580, anchor="w")
        self.tree.column("published", width=140, anchor="w")
        self.tree.column("size", width=110, anchor="e")
        self.tree.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(result_frame, orient="vertical", command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.bind("<<TreeviewSelect>>", self.show_selected_item)
        self.tree.bind("<Double-1>", self.open_selected_link)

        detail_frame = ttk.LabelFrame(container, text="Details", padding=10)
        detail_frame.pack(fill="both", expand=True, pady=(12, 0))

        detail_button_row = ttk.Frame(detail_frame)
        detail_button_row.pack(fill="x", pady=(0, 8))

        ttk.Button(detail_button_row, text="Copy Selected Link", command=self.copy_selected_result_link).pack(side="left")

        self.detail_text = scrolledtext.ScrolledText(detail_frame, wrap="word", height=10, font=("Consolas", 10))
        self.detail_text.pack(fill="both", expand=True)
        self.detail_text.configure(state="disabled")
        self.bind_shortcuts()

        status_bar = ttk.Label(container, textvariable=self.status_var, relief="groove", anchor="w")
        status_bar.pack(fill="x", pady=(12, 0))

    def load_settings(self) -> None:
        if not SETTINGS_FILE.exists():
            return
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return

        self.feed_url_var.set(normalize_feed_url(data.get("feed_url", "")))
        search_text = data.get("search_text", "")
        self.search_var.set(search_text)
        self.search_text.delete("1.0", "end")
        self.search_text.insert("1.0", search_text)
        self.h265_var.set(bool(data.get("h265", True)))
        self.p1080_var.set(bool(data.get("p1080", True)))
        self.max_size_var.set(data.get("max_size_mb", ""))
        self.size_filter_var.set(data.get("size_filter", "Any Size"))
        self.export_folder_var.set(data.get("export_folder", ""))
        self.saved_feeds = sanitize_saved_feeds(data.get("saved_feeds", []))
        self.dark_mode = bool(data.get("dark_mode", False))
        self.theme_scale.set(1 if self.dark_mode else 0)
        self.refresh_saved_feeds()
        self.configure_styles()
        self.apply_theme_to_widget(self.root)
        self.update_size_filter_state()

    def save_settings(self) -> None:
        data = {
            "feed_url": normalize_feed_url(self.feed_url_var.get()),
            "search_text": self.search_text.get("1.0", "end").strip(),
            "h265": self.h265_var.get(),
            "p1080": self.p1080_var.get(),
            "max_size_mb": self.max_size_var.get().strip(),
            "size_filter": self.size_filter_var.get().strip() or "Any Size",
            "export_folder": self.export_folder_var.get().strip(),
            "saved_feeds": sanitize_saved_feeds(self.saved_feeds),
            "dark_mode": self.dark_mode,
        }
        try:
            SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def refresh_saved_feeds(self) -> None:
        self.saved_feed_list.delete(0, "end")
        for feed in self.saved_feeds:
            self.saved_feed_list.insert("end", feed)

    def save_current_feed(self) -> None:
        feed_url = normalize_feed_url(self.feed_url_var.get())
        if not feed_url:
            messagebox.showinfo("Save Feed", "Enter an RSS feed URL first.")
            return
        self.feed_url_var.set(feed_url)
        if feed_url not in self.saved_feeds:
            self.saved_feeds.append(feed_url)
            self.refresh_saved_feeds()
            self.save_settings()
        self.status_var.set("Feed saved")

    def use_feed_preset(self, feed_url: str) -> None:
        self.feed_url_var.set(feed_url)
        self.save_settings()

    def apply_filter_preset(self, use_h265: bool, use_1080p: bool) -> None:
        self.h265_var.set(use_h265)
        self.p1080_var.set(use_1080p)
        if not use_h265 and not use_1080p:
            self.max_size_var.set("")
            self.size_filter_var.set("Any Size")
            self.update_size_filter_state()
        self.save_settings()

    def on_size_filter_change(self, _event: tk.Event | None = None) -> None:
        selected = self.size_filter_var.get()
        if selected != "Custom Max (MB)":
            self.max_size_var.set("")
        self.update_size_filter_state()
        self.save_settings()

    def update_size_filter_state(self) -> None:
        if getattr(self, "max_size_entry", None) is None:
            return
        state = "normal" if self.size_filter_var.get() == "Custom Max (MB)" else "disabled"
        self.max_size_entry.configure(state=state)

    def on_saved_feed_select(self, _event: tk.Event | None = None) -> None:
        selection = self.saved_feed_list.curselection()
        if not selection:
            return
        feed_url = self.saved_feeds[selection[0]]
        self.feed_url_var.set(feed_url)
        self.save_settings()

    def copy_selected_feed(self) -> None:
        selection = self.saved_feed_list.curselection()
        if not selection:
            messagebox.showinfo("Copy Feed", "Select a saved feed first.")
            return
        feed_url = self.saved_feeds[selection[0]]
        self.root.clipboard_clear()
        self.root.clipboard_append(feed_url)
        self.status_var.set("Saved feed copied")

    def remove_selected_feed(self) -> None:
        selection = self.saved_feed_list.curselection()
        if not selection:
            messagebox.showinfo("Remove Feed", "Select a saved feed first.")
            return
        del self.saved_feeds[selection[0]]
        self.refresh_saved_feeds()
        self.save_settings()

    def bind_shortcuts(self) -> None:
        self.root.bind_all("<Control-c>", self.handle_copy)
        self.root.bind_all("<Control-C>", self.handle_copy)
        self.root.bind_all("<Control-v>", self.handle_paste)
        self.root.bind_all("<Control-V>", self.handle_paste)
        self.root.bind_all("<Control-x>", self.handle_cut)
        self.root.bind_all("<Control-X>", self.handle_cut)

    def handle_copy(self, _event: tk.Event | None = None) -> str | None:
        widget = self.root.focus_get()
        if widget is self.saved_feed_list:
            selection = self.saved_feed_list.curselection()
            if selection:
                self.root.clipboard_clear()
                self.root.clipboard_append(self.saved_feeds[selection[0]])
                return "break"
        try:
            widget.event_generate("<<Copy>>")
            return "break"
        except tk.TclError:
            return None

    def handle_paste(self, _event: tk.Event | None = None) -> str | None:
        widget = self.root.focus_get()
        try:
            widget.event_generate("<<Paste>>")
            return "break"
        except tk.TclError:
            return None

    def handle_cut(self, _event: tk.Event | None = None) -> str | None:
        widget = self.root.focus_get()
        try:
            widget.event_generate("<<Cut>>")
            return "break"
        except tk.TclError:
            return None

    def choose_export_folder(self) -> None:
        selected = filedialog.askdirectory(title="Choose Queue Folder")
        if not selected:
            return
        self.export_folder_var.set(selected)
        self.save_settings()

    def fetch_feed(self, url: str) -> str:
        request = Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
            },
        )
        with urlopen(request, timeout=20) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")

    def run_search(self) -> None:
        url = normalize_feed_url(self.feed_url_var.get())
        if not url:
            messagebox.showinfo("RSS Search", "Enter an RSS feed URL first.")
            return
        self.feed_url_var.set(url)

        self.save_settings()
        self.status_var.set("Fetching feed...")
        self.root.update_idletasks()

        try:
            xml_text = self.fetch_feed(url)
            self.results = parse_feed(xml_text)
        except HTTPError as exc:
            messagebox.showerror("Feed Error", f"HTTP error while loading feed:\n{url}\n\n{exc}")
            self.status_var.set("Feed load failed")
            return
        except URLError as exc:
            messagebox.showerror("Feed Error", f"Network error while loading feed:\n{url}\n\n{exc}")
            self.status_var.set("Feed load failed")
            return
        except ET.ParseError as exc:
            messagebox.showerror("Feed Error", f"Could not parse RSS feed:\n{url}\n\n{exc}")
            self.status_var.set("Feed parse failed")
            return
        except Exception as exc:
            messagebox.showerror("Feed Error", f"Could not load feed:\n{url}\n\n{exc}")
            self.status_var.set("Feed load failed")
            return

        if not self.results:
            messagebox.showinfo(
                "RSS Search",
                "The URL loaded, but no RSS/Atom items were found.\n\n"
                "Check that the link is a real feed URL and not a normal webpage.",
            )
            self.status_var.set("No feed items found")
            self.tree.delete(*self.tree.get_children())
            self.filtered_cache = []
            self.set_detail_text("No RSS/Atom items were found in this feed.")
            return

        self.refresh_results()

    def filtered_results(self) -> list[FeedItem]:
        raw_search_text = self.search_text.get("1.0", "end").strip()
        self.search_var.set(raw_search_text)
        search_terms = [line.strip().lower() for line in raw_search_text.splitlines() if line.strip()]
        want_h265 = self.h265_var.get()
        want_1080p = self.p1080_var.get()
        size_filter = self.size_filter_var.get().strip() or "Any Size"
        max_size_text = self.max_size_var.get().strip()

        min_size_bytes: int | None = None
        max_size_bytes: int | None = None
        if size_filter == "Up to 2 GB":
            max_size_bytes = 2 * 1024 * 1024 * 1024
        elif size_filter == "Up to 3 GB":
            max_size_bytes = 3 * 1024 * 1024 * 1024
        elif size_filter == "4 GB and Above":
            min_size_bytes = 4 * 1024 * 1024 * 1024
        elif size_filter == "Custom Max (MB)" and max_size_text:
            max_size_bytes = int(float(max_size_text) * 1024 * 1024)

        filtered: list[FeedItem] = []
        for item in self.results:
            haystack = f"{item.title}\n{item.description}".lower()
            matched_query = ""
            if search_terms:
                matched_query = next((term for term in search_terms if term in haystack), "")
                if not matched_query:
                    continue
            if want_h265 and "h.265" not in haystack and "h265" not in haystack and "x265" not in haystack and "hevc" not in haystack:
                continue
            if want_1080p and "1080p" not in haystack:
                continue
            if min_size_bytes is not None and item.size_bytes is not None and item.size_bytes < min_size_bytes:
                continue
            if max_size_bytes is not None and item.size_bytes is not None and item.size_bytes > max_size_bytes:
                continue
            filtered.append(
                FeedItem(
                    title=item.title,
                    link=item.link,
                    published=item.published,
                    description=item.description,
                    size_bytes=item.size_bytes,
                    matched_query=matched_query,
                )
            )
        return filtered

    def refresh_results(self) -> None:
        self.save_settings()
        try:
            filtered = self.filtered_results()
        except ValueError:
            messagebox.showerror("Filter Error", "Max Size must be a number in MB.")
            return

        self.tree.delete(*self.tree.get_children())
        for index, item in enumerate(filtered):
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                text=item.title,
                values=(item.published, format_size(item.size_bytes)),
            )

        self.filtered_cache = filtered
        self.status_var.set(f"Loaded {len(filtered)} item(s)")
        self.set_detail_text("Select a result to view details.")

    def save_matches(self) -> None:
        if not self.filtered_cache:
            messagebox.showinfo("Save Matches", "No filtered results to save.")
            return

        export_folder_text = self.export_folder_var.get().strip()
        if not export_folder_text:
            messagebox.showinfo("Save Matches", "Choose a queue folder first.")
            return

        export_folder = Path(export_folder_text)
        try:
            export_folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Save Matches", f"Could not create queue folder:\n{exc}")
            return

        links_path = export_folder / "rss_matches_web_links.txt"
        csv_path = export_folder / "rss_matches.csv"

        try:
            links = [item.link for item in self.filtered_cache if item.link.startswith("http://") or item.link.startswith("https://")]
            links_path.write_text("\n".join(links), encoding="utf-8")

            with csv_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["title", "matched_query", "published", "size", "link", "description"])
                for item in self.filtered_cache:
                    writer.writerow(
                        [
                            item.title,
                            item.matched_query,
                            item.published,
                            format_size(item.size_bytes),
                            item.link,
                            item.description,
                        ]
                    )
        except OSError as exc:
            messagebox.showerror("Save Matches", f"Could not save match files:\n{exc}")
            return

        self.status_var.set(f"Saved {len(self.filtered_cache)} match(es)")
        messagebox.showinfo(
            "Save Matches",
            f"Saved matches to:\n{links_path}\n{csv_path}",
        )

    def set_detail_text(self, text: str) -> None:
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", text)
        self.detail_text.configure(state="disabled")

    def copy_selected_result_link(self) -> None:
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Copy Link", "Select a result first.")
            return
        item = self.filtered_cache[int(selected[0])]
        if not item.link:
            messagebox.showinfo("Copy Link", "This item has no link.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(item.link)
        self.status_var.set("Selected link copied")

    def show_selected_item(self, _event: tk.Event | None = None) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        item = self.filtered_cache[int(selected[0])]
        detail = (
            f"Title: {item.title}\n"
            f"Matched Query: {item.matched_query or 'None'}\n"
            f"Published: {item.published or 'Unknown'}\n"
            f"Size: {format_size(item.size_bytes)}\n"
            f"Link: {item.link or 'None'}\n\n"
            f"{item.description or 'No description.'}"
        )
        self.set_detail_text(detail)

    def open_selected_link(self, _event: tk.Event | None = None) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        item = self.filtered_cache[int(selected[0])]
        if not item.link:
            messagebox.showinfo("Open Link", "This item has no link.")
            return
        import webbrowser

        webbrowser.open(item.link)


def main() -> int:
    root = tk.Tk()
    app = RssSearchApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
