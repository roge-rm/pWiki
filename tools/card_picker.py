#!/usr/bin/env python3
"""Choose Wikipedia topics and build a pWiki card from a desktop window."""

import argparse
import sys
import traceback
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, font, messagebox, simpledialog, ttk

import desktop
from desktop import DEFAULT_CACHE, DEFAULT_OUTPUT
from card_builder import ROOT
from zim_card import (
    ZimCardBuilder,
    DEVICES,
    PRESETS,
    available_space,
    format_size,
)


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
        self.sources = desktop.cached_sources(cache)
        self.loading = self.confirming = False
        self.catalogue_error = ""
        self.plan = self.custom = self.busy = None
        self.events = Queue()
        self.cancelled = Event()
        self.installing = Event()
        self.topic_controls = {}
        saved = desktop.load_settings()
        device = saved.get("device")
        if device not in DEVICES:
            device = "hpc-sh3"
        self.builder = ZimCardBuilder(cache=cache, executable=executable, device=device)
        self.device = tk.StringVar(value=DEVICES[device])
        capacity = saved.get("capacity")
        self.card_capacity = tk.StringVar(value=PRESETS[capacity][0] if capacity in PRESETS
                                          else "Use destination" if capacity == "auto"
                                          else self.default_size())
        self.preset = tk.StringVar(value=self.default_size())
        self.destination = tk.StringVar(value=saved.get("destination") or str(DEFAULT_OUTPUT))
        self.status = tk.StringVar()
        self.custom_summary = tk.StringVar()
        self.snapshot = tk.StringVar()
        self.values = {name: tk.StringVar() for name in
                       ("Titles selected", "Source download", "Output size", "Free on destination")}
        self.source_name = saved.get("source") or "auto"
        if archive is None and saved.get("archive"):
            archive = Path(saved["archive"])
        self.builder.archive = archive
        if archive:
            self.source_name = "auto"
        custom = saved.get("custom")
        if (isinstance(custom, list) and len(custom) == 3 and all(isinstance(s, str) for s in custom)
                and custom[1] in DETAIL.values()):
            self.custom = custom[0], custom[1], Path(custom[2])

        window.title("pWiki Card Builder")
        window.geometry("860x670")
        window.minsize(750, 570)
        window.configure(background=PAPER)
        window.protocol("WM_DELETE_WINDOW", self.close)
        icon_path = ROOT / "ce/icons/pWiki-32.png"
        if icon_path.is_file():
            self.icon = tk.PhotoImage(file=str(icon_path))
            window.iconphoto(True, self.icon)

        self.set_styles()
        self.make_window()
        self.populate_topics()
        self.step = 1
        key = saved.get("preset")
        selected = saved.get("selections")
        if key == "custom" and isinstance(selected, dict):
            self.preset.set("Custom")
            self.select_topics(selected)
        else:
            size = PRESETS[key][0] if key in PRESETS else self.starting_size()
            self.preset.set(size)
            self.apply_preset()
        if self.custom:
            self.custom_summary.set(self.custom[0])
            self.custom_button.configure(text="Change title list…")
            self.remove_button.pack(side="right")
        self.destination.trace_add("write", lambda *_: self.refresh())
        self.go(1)
        if not archive:
            self.load_sources()
        self.poll_id = window.after(70, self.poll)

    def selections(self):
        return {key: DETAIL[mode.get()] for key, (included, mode, *_) in self.topic_controls.items()
                if included.get()}

    def remember(self):
        settings = dict(device=self.builder.device, capacity=CAPACITY[self.card_capacity.get()] or "auto",
                        preset=PRESET_CHOICES[self.preset.get()] or "custom",
                        selections=self.selections(), destination=self.destination.get().strip(),
                        source=self.source_name,
                        archive=str(self.builder.archive) if self.builder.archive else None,
                        custom=[str(value) for value in self.custom] if self.custom else None)
        try:
            desktop.save_settings(settings)
        except OSError as error:
            messagebox.showwarning("Could not save settings", str(error), parent=self.window)

    def set_styles(self):
        style = ttk.Style(self.window)
        style.theme_use("clam")
        base = font.nametofont("TkDefaultFont")
        family = base.actual("family")
        body = abs(base.actual("size"))
        style.configure(".", font=base, foreground=INK)
        style.configure("TFrame", background=PAPER)
        style.configure("TLabel", background=PAPER, foreground=INK)
        style.configure("TButton", padding=(12, 7), relief="flat", background="#dee8e5")
        style.configure("Header.TFrame", background=TOP)
        style.configure("Title.TLabel", background=TOP, foreground="white",
                        font=(family, body + 10, "bold"))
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

        style.configure("Choice.TRadiobutton", background=WHITE, foreground=INK,
                        padding=(16, 14), font=(family, body + 1, "bold"))
        style.map("Choice.TRadiobutton", background=[("selected", "#c7e8df"), ("active", "#e3f1ed")])
        style.configure("Step.TButton", font=(family, body, "bold"), background=TOP,
                        foreground="#c6e3dc", borderwidth=0, relief="flat", padding=(4, 12))
        style.map("Step.TButton", background=[("selected", ACCENT), ("active", ACCENT)],
                  foreground=[("selected", WHITE)])
        style.configure("Heading.TLabel", font=(family, body + 8, "bold"))

    def make_window(self):
        bar = ttk.Frame(self.window, style="Header.TFrame", padding=(22, 10))
        bar.pack(fill="x")
        ttk.Label(bar, text="pWiki", style="Title.TLabel").pack(side="left", padx=(0, 24))
        self.tabs = []
        for number, name in enumerate(("Device", "Capacity", "Collection", "Build"), 1):
            tab = ttk.Button(bar, text=f"{number}   {name}", style="Step.TButton",
                             command=lambda n=number: self.go(n))
            tab.pack(side="left", fill="x", expand=True)
            self.tabs.append(tab)
        body = ttk.Frame(self.window, padding=(30, 18, 30, 16))
        body.pack(fill="both", expand=True)
        self.heading = ttk.Label(body, style="Heading.TLabel")
        self.heading.pack(fill="x", pady=(0, 14))

        nav = ttk.Frame(body)
        nav.pack(side="bottom", fill="x", pady=(0, 0))
        self.back_button = ttk.Button(nav, text="Back", command=lambda: self.go(self.step - 1))
        self.back_button.grid(row=0, column=0)
        nav.columnconfigure(1, weight=1)
        self.status_label = ttk.Label(nav, textvariable=self.status, style="Muted.TLabel",
                                      width=1, wraplength=425)
        self.status_label.grid(row=0, column=1, sticky="ew", padx=16)
        self.next_button = ttk.Button(nav, style="Primary.TButton", command=lambda: self.go(self.step + 1))
        self.build_button = ttk.Button(nav, style="Primary.TButton", command=self.build)
        self.cancel_button = ttk.Button(nav, text="Cancel", command=self.cancel)
        for button in (self.next_button, self.build_button, self.cancel_button):
            button.grid(row=0, column=2)
            button.grid_remove()
        ttk.Separator(body).pack(side="bottom", fill="x", pady=14)
        self.pages = [ttk.Frame(body) for _ in self.tabs]
        devices, sizes, topics, output = self.pages
        for key, name in DEVICES.items():
            title = {"hpc-sh3": "HP 360LX", "hpc-arm": "HP Jornada 720, 728 or 820",
                     "winmobile-arm": "Pocket PC or Windows Mobile",
                     "palm-card": "Palm OS   ·   SD card or Memory Stick",
                     "palm-internal": "Palm OS   ·   Internal memory (HotSync)"}[key]
            ttk.Radiobutton(devices, style="Choice.TRadiobutton", text=title, variable=self.device,
                            value=name, command=self.change_device).pack(fill="x", pady=(0, 7))
        self.capacity_buttons = []
        for label in CAPACITY:
            choice = ttk.Radiobutton(sizes, style="Choice.TRadiobutton", text=label,
                                     variable=self.card_capacity, value=label,
                                     command=self.change_capacity)
            self.capacity_buttons.append(choice)
        for column in range(3):
            sizes.columnconfigure(column, weight=1, uniform="choices")
        self.size_device = ttk.Label(sizes, style="Section.TLabel")
        self.size_device.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 14))

        self.source_buttons = []
        for page in (topics, output):
            strip = ttk.Frame(page)
            strip.pack(fill="x", pady=(0, 10))
            button = ttk.Button(strip, text="Choose source…", command=self.choose_source)
            button.pack(side="right")
            self.source_buttons.append(button)
            ttk.Label(strip, textvariable=self.snapshot, style="Muted.TLabel", width=1).pack(
                side="left", expand=True, fill="x")
        options = ttk.Frame(topics)
        options.pack(fill="x", pady=(0, 10))
        ttk.Label(options, text="Preset").pack(side="left")
        self.preset_control = ttk.Combobox(options, values=tuple(PRESET_CHOICES), width=13,
                                           textvariable=self.preset, state="readonly")
        self.preset_control.pack(side="left", padx=8)
        self.preset_control.bind("<<ComboboxSelected>>", self.apply_preset)
        self.detail = tk.StringVar()
        self.detail_control = ttk.Combobox(options, textvariable=self.detail, width=17, state="readonly")
        self.detail_control.pack(side="right")
        self.detail_control.bind("<<ComboboxSelected>>", self.apply_detail)
        ttk.Label(options, text="Article text").pack(side="right", padx=8)
        ttk.Label(options, textvariable=self.values["Titles selected"], style="Section.TLabel").pack(
            side="left", padx=(8, 4))
        ttk.Label(options, text="titles").pack(side="left")
        packs = ttk.Frame(topics)
        packs.pack(fill="both", expand=True)
        packs.columnconfigure(0, weight=1)
        packs.rowconfigure(1, weight=1)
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

        summary = ttk.Frame(output, style="Panel.TFrame", padding=16)
        summary.pack(fill="x")
        self.files = tk.StringVar()
        ttk.Label(summary, textvariable=self.files, style="Value.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        self.output_device = tk.StringVar()
        ttk.Label(summary, textvariable=self.output_device, style="Panel.TLabel").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        for i, (label, value) in enumerate(self.values.items()):
            ttk.Label(summary, text=label, style="PanelMuted.TLabel").grid(row=i + 2, column=0, sticky="w")
            ttk.Label(summary, textvariable=value, style="Panel.TLabel").grid(row=i + 2, column=1, sticky="e")
        summary.columnconfigure(1, weight=1)
        ttk.Label(output, text="Destination folder", style="Section.TLabel").pack(
            anchor="w", pady=(14, 5))
        entry = ttk.Frame(output)
        entry.pack(fill="x")
        self.folder_button = ttk.Button(entry, text="New folder…", command=self.new_folder)
        self.folder_button.pack(side="right", padx=(8, 0))
        self.output_button = ttk.Button(entry, text="Browse…", command=self.choose_output)
        self.output_button.pack(side="right", padx=(8, 0))
        self.output_entry = ttk.Entry(entry, textvariable=self.destination)
        self.output_entry.pack(side="left", expand=True, fill="x", ipady=4)
        self.palm_button = ttk.Button(output, text="Save Palm reader…", command=self.export_reader)
        self.progress = ttk.Progressbar(output)
        self.controls = [*self.tabs, self.back_button, *self.source_buttons,
                         self.output_entry, self.output_button, self.folder_button, self.palm_button]

    def export_reader(self):
        path = filedialog.asksaveasfilename(parent=self.window, initialfile="pWiki.prc",
                                            defaultextension=".prc", title="Save Palm reader")
        if path:
            try:
                desktop.export_palm_reader(Path(path))
            except (OSError, ValueError) as error:
                messagebox.showerror("Could not save reader", str(error), parent=self.window)
            else:
                self.show_status(f"Saved {Path(path).name} for HotSync.")

    def go(self, step):
        if self.busy or not 1 <= step <= 4:
            return
        self.step = step
        for index, (tab, page) in enumerate(zip(self.tabs, self.pages), 1):
            tab.state(["selected" if index == step else "!selected"])
            page.pack_forget()
        self.pages[step - 1].pack(fill="both", expand=True)
        self.heading.configure(text=("Choose your handheld",
                                     "How much space can you use?",
                                     "Choose articles", "Build your collection")[step - 1])
        self.back_button.state(["disabled" if step == 1 else "!disabled"])
        self.next_button.grid_remove()
        self.build_button.grid_remove()
        if step < 4:
            self.next_button.configure(text=("Choose capacity", "Choose articles", "Review collection")[step - 1])
            self.next_button.grid()
        else:
            self.build_button.grid()
        self.size_device.configure(text=self.device.get())
        internal = self.builder.device == "palm-internal"
        for i, button in enumerate(self.capacity_buttons):
            button.grid_forget()
            if not internal or i < 3:
                button.grid(row=i // 3 + 1, column=i % 3, sticky="ew", padx=4, pady=5)
        self.build_button.configure(text="Build PDB" if internal else "Build card")
        if self.builder.device.startswith("palm"):
            self.palm_button.pack(anchor="w", pady=(10, 0))
        else:
            self.palm_button.pack_forget()
        self.refresh()

    def default_size(self):
        return "4 MB" if self.builder.device == "palm-internal" else "128 MB"

    def starting_size(self):
        return self.card_capacity.get() if self.card_capacity.get() in SIZES else self.default_size()

    def change_device(self):
        previous = self.builder.device
        self.builder.device = DEVICE_IDS[self.device.get()]
        if previous != self.builder.device and "palm-internal" in (previous, self.builder.device):
            self.card_capacity.set(self.default_size())
            self.change_capacity()
        self.refresh()

    def change_capacity(self):
        if self.preset.get() != "Custom":
            self.preset.set(self.starting_size())
            self.apply_preset()
        self.refresh()

    def select_topics(self, selection):
        modes = set(selection.values())
        if self.custom:
            modes.add(self.custom[1])
        default = "sections" if modes == {"sections"} else "intro"
        for topic_id, (selected, mode, *_) in self.topic_controls.items():
            selected.set(topic_id in selection)
            mode.set("Article sections" if selection.get(topic_id, default) == "sections" else "Introductions")

    def apply_preset(self, _event=None):
        key = PRESET_CHOICES[self.preset.get()]
        if key:
            self.select_topics(self.builder.preset(key))
        self.refresh()

    def apply_detail(self, _event=None):
        choice = self.detail.get()
        if choice in DETAIL:
            for _, mode, *_ in self.topic_controls.values():
                mode.set(choice)
            if self.custom:
                self.custom = self.custom[0], DETAIL[choice], self.custom[2]
            self.change_selection()

    def change_selection(self, _event=None):
        self.preset.set("Custom")
        self.refresh()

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
        if self.builder.introductions_only and (self.builder.archive or self.source_name != "auto"):
            return ("Introductions",)
        return tuple(DETAIL)

    def scroll(self, event):
        direction = -1 if event.num == 4 or event.delta > 0 else 1
        self.canvas.yview_scroll(direction, "units")
        return "break"

    def choose_source(self):
        dialog, form = self.open_dialog("Choose Wikipedia source")
        choices = tuple(self.sources)
        labels = ["Automatic"] + [f"{s.label}  ·  {s.date}  ·  {display_size(s.size)}" for s in choices]
        archives = ttk.Combobox(form, values=labels, width=62, state="readonly")
        archives.current(next((i for i, s in enumerate(choices, 1) if s.filename == self.source_name), 0))
        ttk.Label(form, text="English Wikipedia from Kiwix").grid(sticky="w", pady=(0, 6))
        archives.grid(row=1, column=0, columnspan=3, sticky="ew")

        def accept():
            index = archives.current()
            dialog.destroy()
            self.load_source(source=choices[index - 1] if index else None)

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
            row=2, column=0, sticky="w", pady=(12, 0))
        ttk.Button(form, text="Refresh Kiwix sources", command=reload,
                   state="disabled" if self.loading else "normal").grid(
            row=2, column=1, sticky="w", padx=8, pady=(12, 0))
        ttk.Button(form, text="Use selected source", style="Primary.TButton",
                   command=accept).grid(row=2, column=2, sticky="e", pady=(12, 0))

    def load_source(self, archive=None, source=None):
        if self.builder.introductions_only and self.preset.get() != "Custom":
            self.select_topics(self.builder.preset(SIZES[self.preset.get()]))
        self.builder.archive = archive
        self.source_name = source.filename if source else "auto"
        if source and source not in self.sources:
            self.sources += (source,)
        if archive is None and not self.sources:
            self.load_sources()
        self.refresh()

    def load_sources(self, reopen=False):
        if self.loading:
            return
        self.loading = True
        self.catalogue_error = ""
        self.refresh()

        def worker():
            try:
                sources = desktop.sources(self.cache)
            except Exception as error:
                self.events.put(("catalogue", ((), str(error), False)))
            else:
                self.events.put(("catalogue", (sources, "", reopen)))

        Thread(target=worker, daemon=True).start()

    def update_source(self):
        if self.builder.archive:
            self.builder.source = None
            self.snapshot.set(self.builder.archive.name)
        else:
            if self.source_name == "auto":
                sections = "sections" in self.selections().values() or bool(
                    self.custom and self.custom[1] == "sections")
                source = desktop.recommend(self.sources, sections, self.cache)
            else:
                source = next((s for s in self.sources if s.filename == self.source_name), None)
            self.builder.source = source
            if source:
                prefix = "Automatic   ·   " if self.source_name == "auto" else ""
                self.snapshot.set(f"{prefix}{source.label}   ·   {source.date}")
            elif self.loading:
                self.snapshot.set("Checking Kiwix sources…")
            elif self.catalogue_error:
                self.snapshot.set("Kiwix unavailable. Choose a local ZIM.")
            else:
                self.snapshot.set("No matching source. Choose another snapshot or a local ZIM.")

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

    def output_parent(self):
        try:
            folder = Path(self.destination.get().strip() or Path.home()).expanduser().absolute()
            if folder.is_dir():
                return folder, ""
            for parent in folder.parents:
                if parent.is_dir():
                    return parent, folder.name if parent == folder.parent else ""
        except (OSError, RuntimeError, ValueError):
            pass
        return Path.home(), ""

    def choose_output(self):
        folder, _ = self.output_parent()
        path = filedialog.askdirectory(parent=self.window, initialdir=str(folder), mustexist=False,
                                       title="Choose card or output folder")
        if path:
            self.destination.set(path)

    def new_folder(self):
        parent, initial = self.output_parent()
        name = simpledialog.askstring("New folder", f"Create a folder in\n{parent}\n\nFolder name",
                                      initialvalue=initial, parent=self.window)
        if name is None:
            return
        name = name.strip()
        if name in ("", ".", "..") or any(c in name for c in "/\\:\0"):
            messagebox.showerror("New folder", "Enter a single folder name.", parent=self.window)
            return
        folder = parent / name
        try:
            folder.mkdir()
        except FileExistsError:
            messagebox.showerror("New folder", f"{name} already exists.", parent=self.window)
        except OSError as error:
            messagebox.showerror("Could not create folder", str(error), parent=self.window)
        else:
            self.destination.set(str(folder))
            self.output_entry.xview_moveto(1)

    def refresh(self):
        if self.busy:
            return
        self.plan = None
        self.build_button.state(["disabled"])
        self.show_status("")
        self.update_source()
        modes = self.article_modes()
        for included, mode, _, detail in self.topic_controls.values():
            detail.configure(values=modes)
            detail.state(["!disabled"] if included.get() and len(modes) > 1 else ["disabled"])
            if len(modes) == 1:
                mode.set(modes[0])
        if self.custom and len(modes) == 1:
            self.custom = self.custom[0], "intro", self.custom[2]
        self.detail_control.configure(values=modes)
        self.detail_control.state(["!disabled"] if len(modes) > 1 else ["disabled"])
        selected = self.selections()
        kinds = set(selected.values())
        if self.custom:
            kinds.add(self.custom[1])
        if not kinds:
            kinds = {DETAIL[mode.get()] for _, mode, *_ in self.topic_controls.values()}
        self.detail.set(next((label for label, value in DETAIL.items() if kinds == {value}), "Mixed"))
        self.files.set("   +   ".join(self.builder.filenames))
        self.output_device.set(f"{self.device.get()}   ·   {self.card_capacity.get()}")
        for value in self.values.values():
            value.set("—")
        if self.step < 3:
            return
        try:
            self.values["Titles selected"].set("0")
            plan = self.builder.plan(selected, custom=self.custom)
            self.values["Titles selected"].set(f"{plan.article_count:,}")
            if not (self.builder.archive or self.builder.source):
                self.show_status(self.snapshot.get(), error=not self.loading)
                return
            if self.builder.archive and not self.builder.archive.is_file():
                raise ValueError("Local ZIM missing. Choose another source.")
            download = self.builder.download_size
            self.values["Source download"].set(display_size(download) if download else "Already on disk")
            if self.step == 3:
                if download:
                    self.show_status(f"Kiwix download   ·   {display_size(download)}")
                return
            destination = self.destination.get().strip()
            if not destination:
                raise ValueError("Choose a destination folder.")
            folder = Path(destination).expanduser()
            self.values["Free on destination"].set(display_size(available_space(folder)))
            self.builder.check_reader(folder)
            self.plan = plan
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
        # A confirmation dialog can run Tk callbacks while the catalogue is loading.
        self.confirming = True
        try:
            self.confirm_build()
        finally:
            self.confirming = False
            if not self.busy:
                self.refresh()

    def confirm_build(self):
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
        self.remember()
        self.start("build", "Preparing card…", lambda report: self.builder.build(
            plan, destination, progress=report, capacity=capacity, replace=replace),
            context=destination)

    def cancel(self):
        if self.installing.is_set():
            return
        self.cancelled.set()
        self.cancel_button.state(["disabled"])
        self.show_status("Cancelling…")

    def start(self, task, status, work, context=None):
        self.busy = task
        self.cancelled.clear()
        self.installing.clear()
        if task == "build":
            self.build_button.grid_remove()
            self.cancel_button.state(["!disabled"])
            self.cancel_button.grid()
        self.show_status(status)
        self.progress.pack(fill="x", pady=8)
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
        self.build_button.state(["disabled"])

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
                if event == "catalogue":
                    sources, self.catalogue_error, reopen = payload
                    self.loading = False
                    if sources:
                        self.sources = sources
                    if self.confirming:
                        continue
                    self.refresh()
                    if reopen and not self.busy and self.window.grab_current() is None:
                        self.choose_source()
                elif event == "progress":
                    if self.installing.is_set():
                        self.cancel_button.state(["disabled"])
                    if not self.cancelled.is_set():
                        self.show_progress(*payload)
                else:
                    self.busy = None
                    self.cancel_button.grid_remove()
                    self.build_button.grid()
                    self.progress.stop()
                    self.progress.pack_forget()
                    self.set_busy(False)
                    if event == "error":
                        self.refresh()
                        self.show_status(payload, error=not self.cancelled.is_set())
                    else:
                        self.finish(*payload)
        except Empty:
            pass
        self.poll_id = self.window.after(70, self.poll)

    def finish(self, task, context, result):
        if task == "build":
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
            self.remember()
            self.window.after_cancel(self.poll_id)
            self.window.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zim", type=Path, help="use an existing Wikipedia ZIM")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--exe", type=Path, help="override the selected Windows reader")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        try:
            desktop.self_test()
        except Exception:
            if sys.stderr is None:
                try:
                    desktop.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
                    (desktop.CONFIG_DIR / "self-test.log").write_text(traceback.format_exc(), encoding="utf-8")
                except OSError:
                    pass
            else:
                traceback.print_exc()
            raise SystemExit(1)
        return
    window = tk.Tk()
    CardPicker(window, args.zim, args.cache, args.exe)
    window.mainloop()


if __name__ == "__main__":
    main()
