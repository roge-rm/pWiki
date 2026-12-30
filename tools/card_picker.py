#!/usr/bin/env python3
"""Choose Wikipedia topics and build a pWiki card from a desktop window."""

import argparse
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

from kiwix_source import list_sources
from zim_card import (
    ZimCardBuilder,
    DEFAULT_CACHE,
    DEVICES,
    DEFAULT_OUTPUT,
    PRESETS,
    available_space,
    format_size,
)


ROOT = Path(__file__).resolve().parents[1]
PAPER = "#f1f3ef"
WHITE = "#ffffff"
INK = "#1b2d31"
MUTED = "#53696b"
ACCENT = "#1b6158"
TOP = "#163a3b"
ERROR = "#9b3023"
DETAIL = {"Introductions": "intro", "Article sections": "sections"}
DEVICE_IDS = {label: key for key, label in DEVICES.items()}
SIZES = {label: key for key, (label, _) in PRESETS.items()}
PRESET_CHOICES = {**SIZES, "Custom": None}
CAPACITY = {**SIZES, "Use destination": None}


def display_size(size):
    return f"{size / (1024 ** 3):,.2f} GiB" if size >= 1024 ** 3 else format_size(size)


class CardPicker:
    def __init__(self, window, archive, cache, executable):
        self.window = window
        self.cache = cache
        self.executable = executable
        self.builder = None
        self.sources = ()
        self.source = None
        self.plan = None
        self.custom = None
        self.busy = None
        self.events = Queue()
        self.cancelled = Event()
        self.installing = Event()
        self.topic_controls = {}
        self.device = tk.StringVar(value=DEVICES["hpc-sh3"])
        self.preset = tk.StringVar(value="128 MB")
        self.card_capacity = tk.StringVar(value="128 MB")
        self.destination = tk.StringVar(value=str(DEFAULT_OUTPUT))
        self.snapshot = tk.StringVar(value="Choose a Wikipedia source")
        self.status = tk.StringVar()
        self.custom_summary = tk.StringVar()
        self.values = {name: tk.StringVar(value="—") for name in
                       ("Titles selected", "Source download", "Output size", "Free on destination")}

        window.title("pWiki Card Builder")
        window.geometry("960x710")
        window.minsize(810, 560)
        window.configure(background=PAPER)
        window.protocol("WM_DELETE_WINDOW", self.close)
        icon_path = ROOT / "ce" / "icons" / "pWiki-32.png"
        if icon_path.is_file():
            self.icon = tk.PhotoImage(file=str(icon_path))
            window.iconphoto(True, self.icon)

        self.set_styles()
        self.make_window()
        self.destination.trace_add("write", lambda *_: self.refresh())
        if archive is None:
            self.load_sources()
        else:
            self.load_source(archive=archive)
        self.poll_id = window.after(70, self.poll)

    def set_styles(self):
        style = ttk.Style(self.window)
        style.theme_use("clam")
        base = font.nametofont("TkDefaultFont")
        family = base.actual("family")
        body = abs(base.actual("size"))
        style.configure(".", font=base, foreground=INK)
        style.configure("TFrame", background=PAPER)
        style.configure("TLabel", background=PAPER, foreground=INK)
        style.configure("TButton", padding=(12, 7))
        style.configure("TRadiobutton", background=PAPER, foreground=INK, padding=(6, 5))
        style.configure("Header.TFrame", background=TOP)
        style.configure("Title.TLabel", background=TOP, foreground="white",
                        font=(family, body + 10, "bold"))
        style.configure("Snapshot.TLabel", background=TOP, foreground="#d4e7e1")
        style.configure("Section.TLabel", font=(family, body + 2, "bold"))
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("Error.TLabel", foreground=ERROR)
        style.configure("Panel.TFrame", background=WHITE)
        style.configure("Panel.TLabel", background=WHITE)
        style.configure("PanelMuted.TLabel", background=WHITE, foreground=MUTED)
        style.configure("Panel.TCheckbutton", background=WHITE, foreground=INK,
                        padding=(5, 4))
        style.map("Panel.TCheckbutton", background=[("active", PAPER)])
        style.configure("Value.TLabel", background=WHITE, font=(family, body + 7, "bold"))
        style.configure("Primary.TButton", background=ACCENT, foreground=WHITE,
                        font=(family, body, "bold"))
        style.map("Primary.TButton", background=[("disabled", "#dce6e0"), ("active", TOP)],
                  foreground=[("disabled", MUTED)])
        style.configure("Horizontal.TProgressbar", background=ACCENT)

    def make_window(self):
        header = ttk.Frame(self.window, style="Header.TFrame", padding=(24, 16))
        header.pack(fill="x")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="pWiki Card Builder", style="Title.TLabel").grid(sticky="w")
        ttk.Label(header, textvariable=self.snapshot, style="Snapshot.TLabel").grid(
            row=1, column=0, sticky="w", pady=(3, 0))
        self.source_button = ttk.Button(header, text="Choose source…", command=self.choose_source)
        self.source_button.grid(row=0, column=1, rowspan=2, sticky="e")

        content = ttk.Frame(self.window, padding=(24, 16, 24, 14))
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=1)
        content.rowconfigure(1, weight=1)

        presets = ttk.Frame(content)
        presets.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ttk.Label(presets, text="Device").pack(side="left", padx=(0, 8))
        self.device_control = ttk.Combobox(presets, textvariable=self.device, width=21,
                                           values=tuple(DEVICE_IDS), state="readonly")
        self.device_control.pack(side="left")
        self.device_control.bind("<<ComboboxSelected>>", self.change_device)
        ttk.Label(presets, text="Preset").pack(side="left", padx=(16, 8))
        self.preset_control = ttk.Combobox(presets, textvariable=self.preset, width=9,
                                           values=tuple(PRESET_CHOICES), state="readonly")
        self.preset_control.pack(side="left")
        self.preset_control.bind("<<ComboboxSelected>>", self.apply_preset)
        self.capacity_control = ttk.Combobox(presets, textvariable=self.card_capacity,
                                             width=14, values=tuple(CAPACITY), state="readonly")
        self.capacity_control.pack(side="right")
        self.capacity_control.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        ttk.Label(presets, text="Capacity").pack(side="right", padx=(0, 8))

        packs = ttk.Frame(content)
        packs.grid(row=1, column=0, sticky="nsew", padx=(0, 16))
        packs.columnconfigure(0, weight=1)
        packs.rowconfigure(1, weight=1)
        ttk.Label(packs, text="Topics", style="Section.TLabel").grid(sticky="w")
        listing = ttk.Frame(packs, style="Panel.TFrame")
        listing.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        listing.columnconfigure(0, weight=1)
        listing.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(listing, background=WHITE, highlightthickness=0, borderwidth=0)
        self.canvas.grid(sticky="nsew")
        scrollbar = ttk.Scrollbar(listing, orient="vertical", command=self.canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.rows = ttk.Frame(self.canvas, style="Panel.TFrame", padding=(7, 4))
        self.rows.columnconfigure(0, weight=1)
        row_window = self.canvas.create_window(0, 0, window=self.rows, anchor="nw")
        self.rows.bind("<Configure>", lambda _: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(
            row_window, width=event.width))
        self.canvas.bind("<MouseWheel>", self.scroll)
        self.canvas.bind("<Button-4>", self.scroll)
        self.canvas.bind("<Button-5>", self.scroll)

        custom = ttk.Frame(packs)
        custom.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        self.custom_button = ttk.Button(custom, text="Add title list…",
                                        command=self.choose_custom)
        self.custom_button.pack(side="left")
        self.remove_button = ttk.Button(custom, text="Remove", command=self.remove_custom)
        ttk.Label(custom, textvariable=self.custom_summary, style="Muted.TLabel").pack(
            side="left", padx=10, fill="x", expand=True)

        summary = ttk.Frame(content, style="Panel.TFrame", padding=(18, 14))
        summary.grid(row=1, column=1, sticky="nsew")
        for row, (name, value) in enumerate(self.values.items()):
            ttk.Label(summary, text=name, style="PanelMuted.TLabel").grid(
                row=2 * row, column=0, sticky="w", pady=(8 if row else 0, 0))
            ttk.Label(summary, textvariable=value, style="Value.TLabel", width=13).grid(
                row=2 * row + 1, column=0, sticky="ew")

        output = ttk.Frame(content)
        output.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        output.columnconfigure(0, weight=1)
        ttk.Label(output, text="Destination", style="Section.TLabel").grid(sticky="w")
        self.output_entry = ttk.Entry(output, textvariable=self.destination)
        self.output_entry.grid(row=1, column=0, sticky="ew", pady=(5, 0), ipady=3)
        self.output_button = ttk.Button(output, text="Browse…", command=self.choose_output)
        self.output_button.grid(row=1, column=1, sticky="e", padx=(8, 0), pady=(5, 0))
        self.build_button = ttk.Button(output, text="Build card", style="Primary.TButton",
                                       command=self.build)
        self.build_button.grid(row=1, column=2, sticky="e", padx=(8, 0), pady=(5, 0))
        self.cancel_button = ttk.Button(output, text="Cancel", command=self.cancel)
        self.cancel_button.grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=(5, 0))
        self.cancel_button.grid_remove()
        self.progress = ttk.Progressbar(output, mode="determinate", length=120)
        self.progress.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        self.progress.grid_remove()
        self.status_label = ttk.Label(output, textvariable=self.status, style="Muted.TLabel")
        self.status_label.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self.status_label.bind("<Configure>", lambda event: self.status_label.configure(
            wraplength=max(1, event.width - 8)))
        self.controls = [self.source_button, self.custom_button, self.remove_button,
                         self.device_control, self.preset_control, self.capacity_control,
                         self.output_entry, self.output_button]

    def populate_topics(self):
        saved = {key: (included.get(), mode.get())
                 for key, (included, mode, *_controls) in self.topic_controls.items()}
        for child in self.rows.winfo_children():
            child.destroy()
        self.topic_controls.clear()
        for column, title in enumerate(("Topic", "Article text")):
            ttk.Label(self.rows, text=title, style="PanelMuted.TLabel").grid(
                row=0, column=column, sticky="w", padx=6, pady=(4, 6))
        modes = self.article_modes()
        for row, (topic_id, topic) in enumerate(self.builder.topics.items(), 1):
            included, previous_mode = saved.get(topic_id, (False, "Article sections"))
            selected = tk.BooleanVar(value=included)
            mode = tk.StringVar(value=previous_mode if previous_mode in modes else modes[0])
            check = ttk.Checkbutton(self.rows, text=f"{topic.name}  ({len(topic.titles):,})",
                                    variable=selected, style="Panel.TCheckbutton",
                                    command=self.change_selection)
            check.grid(row=row, column=0, sticky="ew")
            detail = ttk.Combobox(self.rows, textvariable=mode, width=14, values=modes,
                                  state="readonly")
            detail.grid(row=row, column=1, sticky="w", padx=6, pady=3)
            detail.bind("<<ComboboxSelected>>", self.change_selection)
            self.topic_controls[topic_id] = selected, mode, check, detail
            for item in (check, detail):
                item.bind("<MouseWheel>", self.scroll)
                item.bind("<Button-4>", self.scroll)
                item.bind("<Button-5>", self.scroll)
        self.canvas.yview_moveto(0)

    def article_modes(self):
        if self.builder.introductions_only:
            return ("Introductions",)
        return tuple(DETAIL)

    def scroll(self, event):
        direction = -1 if event.num == 4 or event.delta > 0 else 1
        self.canvas.yview_scroll(direction, "units")
        return "break"

    def change_device(self, _event=None):
        device = DEVICE_IDS[self.device.get()]
        if self.builder:
            self.builder.device = device
        internal = device == "palm-internal"
        self.build_button.configure(text="Build PDB" if internal else "Build card")
        if internal:
            self.card_capacity.set("4 MB")
            if self.preset.get() != "Custom":
                self.preset.set("4 MB")
                self.apply_preset()
                return
        self.refresh()

    def apply_preset(self, _event=None):
        key = PRESET_CHOICES[self.preset.get()]
        if self.builder is not None and key is not None:
            try:
                selection = self.builder.preset(key)
            except ValueError as error:
                self.preset.set("Custom")
                self.refresh()
                self.show_status(str(error), error=True)
                return
            self.card_capacity.set(self.preset.get())
            modes = self.article_modes()
            for topic_id, (selected, mode, *_controls) in self.topic_controls.items():
                selected.set(topic_id in selection)
                mode.set("Introductions" if selection.get(topic_id) == "intro" or len(modes) == 1
                         else "Article sections")
        self.refresh()

    def change_selection(self, _event=None):
        self.preset.set("Custom")
        self.refresh()

    def choose_source(self):
        dialog, form = self.open_dialog("Choose Wikipedia source")
        row = 0
        if self.sources:
            ttk.Label(form, text="English Wikipedia from Kiwix").grid(sticky="w", pady=(0, 6))
            labels = [f"{source.label}  ·  {source.date}  ·  {display_size(source.size)}"
                      for source in self.sources]
            archives = ttk.Combobox(form, values=labels, width=max(46, min(80, max(map(len, labels)))),
                                    state="readonly")
            index = self.sources.index(self.source) if self.source in self.sources else 0
            archives.current(index)
            archives.grid(row=1, column=0, columnspan=3, sticky="ew")
            row = 2

            def accept():
                source = self.sources[archives.current()]
                dialog.destroy()
                self.load_source(source=source)

            ttk.Button(form, text="Use selected source", style="Primary.TButton",
                       command=accept).grid(row=row, column=2, sticky="e", pady=(12, 0))

        def browse():
            archive = filedialog.askopenfilename(parent=dialog, title="Choose a Wikipedia ZIM",
                                                 filetypes=(("Wikipedia archive", "*.zim"),))
            if archive:
                dialog.destroy()
                self.load_source(archive=Path(archive))

        def reload():
            dialog.destroy()
            self.load_sources(reopen=True)

        ttk.Button(form, text="Use local ZIM…", command=browse).grid(
            row=row, column=0, sticky="w", pady=(12, 0))
        ttk.Button(form, text="Refresh Kiwix sources", command=reload).grid(
            row=row, column=1, sticky="w", padx=8, pady=(12, 0))

    def open_dialog(self, title):
        dialog = tk.Toplevel(self.window)
        dialog.title(title)
        dialog.transient(self.window)
        dialog.resizable(False, False)
        dialog.grab_set()
        form = ttk.Frame(dialog, padding=16)
        form.pack(fill="both", expand=True)
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        return dialog, form

    def file_field(self, form, row, text, value, types):
        ttk.Label(form, text=text).grid(row=row, column=0, sticky="w", pady=(8, 3))
        ttk.Entry(form, textvariable=value, width=56).grid(row=row + 1, column=0, sticky="ew")

        def browse():
            chosen = filedialog.askopenfilename(parent=form.winfo_toplevel(), filetypes=types)
            if chosen:
                value.set(chosen)

        ttk.Button(form, text="Browse…", command=browse).grid(
            row=row + 1, column=1, sticky="e", padx=(8, 0))

    def choose_custom(self):
        dialog, form = self.open_dialog("Add title list")
        name = tk.StringVar(value="My articles")
        titles = tk.StringVar()
        modes = self.article_modes()
        mode = tk.StringVar(value=modes[-1])
        if self.custom is not None:
            previous_name, previous_mode, previous_path = self.custom
            name.set(previous_name)
            titles.set(str(previous_path))
            mode.set(next((label for label in modes if DETAIL[label] == previous_mode), modes[0]))
        ttk.Label(form, text="Topic name").grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=name).grid(row=1, column=0, sticky="ew", pady=(3, 0))
        self.file_field(form, 2, "Titles or Wikipedia URLs", titles, (
            ("Title list", "*.txt"), ("All files", "*")))
        ttk.Label(form, text="Article text").grid(row=4, column=0, sticky="w", pady=(8, 3))
        ttk.Combobox(form, textvariable=mode, values=modes, state="readonly").grid(
            row=5, column=0, sticky="w")

        def accept():
            title_path = Path(titles.get().strip()).expanduser()
            topic_name = name.get().strip()
            if not topic_name or not title_path.is_file():
                messagebox.showerror("Add title list", "Enter a topic name and choose a title list.",
                                     parent=dialog)
                return
            self.custom = topic_name, DETAIL[mode.get()], title_path
            dialog.destroy()
            self.custom_summary.set(topic_name)
            self.custom_button.configure(text="Change title list…")
            self.remove_button.pack(side="right")
            self.change_selection()

        ttk.Button(form, text="Add list", style="Primary.TButton", command=accept).grid(
            row=6, column=0, columnspan=2, sticky="e", pady=(12, 0))

    def remove_custom(self):
        self.custom = None
        self.custom_summary.set("")
        self.custom_button.configure(text="Add title list…")
        self.remove_button.pack_forget()
        self.change_selection()

    def choose_output(self):
        path = filedialog.askdirectory(parent=self.window, mustexist=True,
                                       title="Choose card or output folder")
        if path:
            self.destination.set(path)

    def refresh(self):
        self.plan = None
        self.build_button.state(["disabled"])
        for value in self.values.values():
            value.set("—")
        if self.builder is None or self.busy is not None:
            return
        try:
            selected = {}
            for topic_id, (included, mode, _check, detail) in self.topic_controls.items():
                detail.state(["!disabled"] if included.get() else ["disabled"])
                if included.get():
                    selected[topic_id] = DETAIL[mode.get()]

            self.values["Source download"].set(display_size(self.builder.download_size))
            destination = self.destination.get().strip()
            if destination:
                self.values["Free on destination"].set(
                    display_size(available_space(Path(destination).expanduser())))
            if not selected and self.custom is None:
                self.show_status("Choose at least one topic or title list.")
                return
            plan = self.builder.plan(selected, custom=self.custom)
            self.values["Titles selected"].set(f"{plan.article_count:,}")
            if not destination:
                self.show_status("Choose a destination folder.")
            else:
                self.builder.check_reader(Path(destination).expanduser())
                self.plan = plan
                self.show_status("")
                self.build_button.state(["!disabled"])
        except (OSError, RuntimeError, ValueError) as error:
            self.show_status(str(error), error=True)

    def capacity(self):
        key = CAPACITY[self.card_capacity.get()]
        return PRESETS[key][1] if key in PRESETS else None

    def show_status(self, text, error=False):
        self.status.set(text)
        self.status_label.configure(style="Error.TLabel" if error else "Muted.TLabel")

    def build(self):
        if self.plan is None or self.busy is not None:
            return
        self.refresh()
        if self.plan is None:
            return
        plan = self.plan
        destination = Path(self.destination.get().strip()).expanduser()
        replace = any((destination / name).exists() for name in self.builder.filenames)
        if replace and not messagebox.askyesno(
                "Replace files", f"Replace {' and '.join(self.builder.filenames)} in this folder?",
                parent=self.window, default="no"):
            return
        download = self.builder.download_size
        if download and not messagebox.askyesno(
                "Download Wikipedia",
                f"Download about {display_size(download)} from Kiwix to build the card?",
                parent=self.window, default="no"):
            return
        capacity = self.capacity()
        self.start("build", "Preparing card…", lambda report: self.builder.build(
            plan, destination, progress=report, capacity=capacity, replace=replace),
            context=destination)

    def cancel(self):
        if self.installing.is_set():
            return
        self.cancelled.set()
        self.cancel_button.state(["disabled"])
        self.show_status("Cancelling…")

    def load_sources(self, reopen=False):
        self.start("sources", "Checking Kiwix for current sources…",
                   lambda _report: list_sources(), context=reopen)

    def load_source(self, archive=None, source=None):
        self.start("source", "Opening Wikipedia source…", lambda _report: ZimCardBuilder(
            archive, self.cache, self.executable, source=source), context=(archive, source))

    def start(self, task, status, work, context=None):
        self.busy = task
        self.cancelled.clear()
        self.installing.clear()
        if task == "build":
            self.build_button.grid_remove()
            self.cancel_button.state(["!disabled"])
            self.cancel_button.grid()
        self.show_status(status)
        self.progress.grid()
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)
        self.set_busy(True)

        def report(message, completed=None, total=None):
            if message == "Installing card files":
                self.installing.set()
            if self.cancelled.is_set():
                raise InterruptedError("Build cancelled.")
            self.events.put(("progress", (message, completed, total)))

        def worker():
            try:
                result = work(report)
            except Exception as error:
                self.events.put(("error", str(error) or type(error).__name__))
            else:
                self.events.put(("done", (task, context, result)))

        Thread(target=worker, daemon=True).start()

    def set_busy(self, busy):
        for control in self.controls:
            control.state(["disabled"] if busy else ["!disabled"])
        for _selected, _mode, check, detail in self.topic_controls.values():
            check.state(["disabled"] if busy else ["!disabled"])
            detail.state(["disabled"] if busy else ["!disabled"])
        self.build_button.state(["disabled"])
        if not busy and self.builder is None:
            self.custom_button.state(["disabled"])
            self.preset_control.state(["disabled"])

    def show_progress(self, message, completed, total):
        self.show_status(message)
        if completed is not None and total:
            if str(self.progress.cget("mode")) != "determinate":
                self.progress.stop()
            self.progress.configure(mode="determinate", maximum=total, value=completed)
        elif str(self.progress.cget("mode")) != "indeterminate":
            self.progress.configure(mode="indeterminate")
            self.progress.start(12)

    def poll(self):
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "progress":
                    if self.installing.is_set():
                        self.cancel_button.state(["disabled"])
                    if not self.cancelled.is_set():
                        self.show_progress(*payload)
                else:
                    self.busy = None
                    self.cancel_button.grid_remove()
                    self.build_button.grid()
                    self.progress.stop()
                    self.progress.grid_remove()
                    self.set_busy(False)
                    if event == "error":
                        if self.builder is None:
                            self.snapshot.set("Choose a Wikipedia source")
                        self.refresh()
                        self.show_status(payload, error=not self.cancelled.is_set())
                    else:
                        self.finish(*payload)
        except Empty:
            pass
        self.poll_id = self.window.after(70, self.poll)

    def finish(self, task, context, result):
        if task == "sources":
            self.sources = tuple(result)
            if context:
                self.refresh()
                self.choose_source()
            else:
                default = next((source for prefix in ("wikipedia_en_top_mini_",
                                                      "wikipedia_en_top_nopic_",
                                                      "wikipedia_en_all_mini_",
                                                      "wikipedia_en_all_nopic_")
                                for source in self.sources if source.filename.startswith(prefix)), None)
                if default is None:
                    self.show_status("Choose a Wikipedia source.")
                    self.choose_source()
                else:
                    self.load_source(source=default)
        elif task == "source":
            first = self.builder is None
            self.builder = result
            self.builder.device = DEVICE_IDS[self.device.get()]
            archive, self.source = context
            if self.source is None:
                self.snapshot.set(Path(archive).name)
            else:
                source = self.source
                self.snapshot.set(f"{source.label}  ·  {source.date}  ·  {display_size(source.size)}")
            if self.custom is not None and len(self.article_modes()) == 1:
                name, _mode, path = self.custom
                self.custom = name, "intro", path
            self.populate_topics()
            self.set_busy(False)
            if first or self.preset.get() != "Custom":
                capacity = self.card_capacity.get()
                self.apply_preset()
                self.card_capacity.set(capacity)
            else:
                self.refresh()
        elif task == "build":
            self.refresh()
            folder = Path(result or context).resolve()
            try:
                added = sum((folder / name).stat().st_size for name in self.builder.filenames)
            except OSError:
                pass
            else:
                self.values["Output size"].set(display_size(added))
            self.show_status(f"Saved {', '.join(self.builder.filenames)} to {folder}")
            missing = [f"{topic}: {title}" for topic, titles in self.builder.missing.items()
                       for title in titles]
            if missing:
                details = "\n".join(missing[:15])
                if len(missing) > 15:
                    details += f"\n… and {len(missing) - 15:,} more"
                messagebox.showwarning("Titles missing from this source",
                                       f"{len(missing):,} requested entries were missing.\n\n{details}",
                                       parent=self.window)

    def close(self):
        if self.busy is not None:
            messagebox.showinfo("pWiki Card Builder", "Wait for the current task to finish before closing.",
                                parent=self.window)
        else:
            self.window.after_cancel(self.poll_id)
            self.window.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zim", type=Path, help="use an existing Wikipedia ZIM")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--exe", type=Path, help="override the selected Windows reader")
    args = parser.parse_args()
    window = tk.Tk()
    CardPicker(window, args.zim, args.cache, args.exe)
    window.mainloop()


if __name__ == "__main__":
    main()
