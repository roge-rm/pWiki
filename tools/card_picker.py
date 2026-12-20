#!/usr/bin/env python3
"""Choose pWiki packs and build a card from a desktop window."""

import argparse
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

from card_builder import (
    CardBuilder,
    DEFAULT_CACHE,
    DEFAULT_CATALOGUE,
    DEFAULT_EXE,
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
CAPACITY = {"128 MB": "128mb", "1 GB": "1gb", "Use destination": None}
PACK_STATUS = {
    "local": "Local",
    "cached": "Cached",
    "download": "Download",
    "missing": "Missing",
}


def display_size(size):
    return f"{size / (1024 ** 3):,.2f} GiB" if size >= 1024 ** 3 else format_size(size)


class CardPicker:
    def __init__(self, window, catalogue, cache, executable, pack_directory=None):
        self.window = window
        self.source = str(catalogue)
        self.cache = cache
        self.executable = executable
        self.pack_directory = pack_directory
        self.builder = None
        self.plan = None
        self.custom = None
        self.custom_builder = None
        self.busy = None
        self.events = Queue()
        self.pack_controls = {}
        self.preset = tk.StringVar(value="128mb")
        self.card_capacity = tk.StringVar(value="128 MB")
        self.destination = tk.StringVar(value=str(DEFAULT_OUTPUT))
        self.snapshot = tk.StringVar(value="Loading catalogue…")
        self.status = tk.StringVar()
        self.custom_summary = tk.StringVar()
        self.values = {name: tk.StringVar(value="—") for name in
                       ("Articles", "Card files", "Download", "Free on destination",
                        "Card space left")}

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
        self.load_catalogue(self.source, self.pack_directory)
        window.after(70, self.poll)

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
        self.catalogue_button = ttk.Button(header, text="Choose catalogue…",
                                           command=self.choose_catalogue)
        self.catalogue_button.grid(row=0, column=1, rowspan=2, sticky="e")

        content = ttk.Frame(self.window, padding=(24, 16, 24, 14))
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=1)
        content.rowconfigure(1, weight=1)

        presets = ttk.Frame(content)
        presets.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ttk.Label(presets, text="Preset").pack(side="left", padx=(0, 14))
        self.preset_controls = []
        for key, label in (("128mb", "128 MB"), ("1gb", "1 GB"), ("custom", "Custom")):
            button = ttk.Radiobutton(presets, text=label, value=key, variable=self.preset,
                                     command=self.apply_preset)
            button.pack(side="left", padx=(0, 10))
            self.preset_controls.append(button)
        self.capacity_control = ttk.Combobox(presets, textvariable=self.card_capacity,
                                             width=14, values=tuple(CAPACITY), state="readonly")
        self.capacity_control.pack(side="right")
        self.capacity_control.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        ttk.Label(presets, text="Card capacity").pack(side="right", padx=(0, 8))

        packs = ttk.Frame(content)
        packs.grid(row=1, column=0, sticky="nsew", padx=(0, 16))
        packs.columnconfigure(0, weight=1)
        packs.rowconfigure(1, weight=1)
        ttk.Label(packs, text="Topic packs", style="Section.TLabel").grid(sticky="w")
        self.refresh_button = ttk.Button(packs, text="Refresh availability", command=self.refresh)
        self.refresh_button.grid(row=0, column=0, sticky="e")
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
        self.progress = ttk.Progressbar(output, mode="determinate", length=120)
        self.progress.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        self.progress.grid_remove()
        self.status_label = ttk.Label(output, textvariable=self.status, style="Muted.TLabel")
        self.status_label.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self.status_label.bind("<Configure>", lambda event: self.status_label.configure(
            wraplength=max(1, event.width - 8)))
        self.controls = [self.catalogue_button, self.custom_button, self.remove_button,
                         self.refresh_button, self.capacity_control,
                         self.output_entry, self.output_button, *self.preset_controls]

    def populate_packs(self):
        saved = {key: (included.get(), mode.get())
                 for key, (included, mode, *_controls) in self.pack_controls.items()}
        for child in self.rows.winfo_children():
            child.destroy()
        self.pack_controls.clear()
        for column, title in enumerate(("Pack", "Availability", "Article text")):
            ttk.Label(self.rows, text=title, style="PanelMuted.TLabel").grid(
                row=0, column=column, sticky="w", padx=6, pady=(4, 6))
        for row, (pack_id, pack) in enumerate(self.builder.catalogue.packs.items(), 1):
            included, previous_mode = saved.get(pack_id, (False, "Article sections"))
            selected = tk.BooleanVar(value=included)
            mode = tk.StringVar(value=previous_mode)
            availability = tk.StringVar()
            check = ttk.Checkbutton(self.rows, text=f"{pack.name}  ({len(pack.article_ids):,})",
                                    variable=selected, style="Panel.TCheckbutton",
                                    command=self.change_selection)
            check.grid(row=row, column=0, sticky="ew")
            label = ttk.Label(self.rows, textvariable=availability, style="PanelMuted.TLabel")
            label.grid(row=row, column=1, sticky="w", padx=6)
            detail = ttk.Combobox(self.rows, textvariable=mode, width=14, values=tuple(DETAIL),
                                  state="readonly")
            detail.grid(row=row, column=2, sticky="w", padx=6, pady=3)
            detail.bind("<<ComboboxSelected>>", self.change_selection)
            self.pack_controls[pack_id] = selected, mode, check, detail, availability
            for item in (check, label, detail):
                item.bind("<MouseWheel>", self.scroll)
                item.bind("<Button-4>", self.scroll)
                item.bind("<Button-5>", self.scroll)
        self.canvas.yview_moveto(0)

    def scroll(self, event):
        direction = -1 if event.num == 4 or event.delta > 0 else 1
        self.canvas.yview_scroll(direction, "units")
        return "break"

    def apply_preset(self):
        key = self.preset.get()
        if self.builder is not None and key != "custom":
            try:
                selection = self.builder.preset(key)
            except ValueError as error:
                self.preset.set("custom")
                self.refresh()
                self.show_status(str(error), error=True)
                return
            self.card_capacity.set(next(label for label, preset in CAPACITY.items()
                                        if preset == key))
            for pack_id, (selected, mode, *_controls) in self.pack_controls.items():
                selected.set(pack_id in selection)
                mode.set("Introductions" if selection.get(pack_id) == "intro" else "Article sections")
        self.refresh()

    def change_selection(self, _event=None):
        self.preset.set("custom")
        self.refresh()

    def choose_catalogue(self):
        dialog, form = self.open_dialog("Choose catalogue")
        source = tk.StringVar(value=self.source)
        directory = tk.StringVar(value=str(self.pack_directory or ""))
        self.file_field(form, 0, "Catalogue file or URL", source, (
            ("pWiki catalogue", "*.json"), ("All files", "*")))
        ttk.Label(form, text="Pack folder (optional)").grid(row=2, column=0, sticky="w",
                                                            pady=(8, 3))
        ttk.Entry(form, textvariable=directory).grid(row=3, column=0, sticky="ew")

        def browse():
            path = filedialog.askdirectory(parent=dialog, mustexist=True,
                                           title="Choose a folder with downloaded packs")
            if path:
                directory.set(path)

        ttk.Button(form, text="Browse…", command=browse).grid(
            row=3, column=1, sticky="e", padx=(8, 0))

        def accept():
            value = source.get().strip()
            if value:
                pack_directory = directory.get().strip()
                dialog.destroy()
                self.load_catalogue(value, pack_directory or None)

        ttk.Button(form, text="Open catalogue", style="Primary.TButton",
                   command=accept).grid(row=4, column=0, columnspan=2, sticky="e", pady=(12, 0))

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
        zim = tk.StringVar()
        mode = tk.StringVar(value="Article sections")
        ttk.Label(form, text="Pack name").grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=name).grid(row=1, column=0, sticky="ew", pady=(3, 0))
        self.file_field(form, 2, "Titles or Wikipedia URLs", titles, (
            ("Title list", "*.txt"), ("All files", "*")))
        self.file_field(form, 4, "Local Wikipedia ZIM", zim, (
            ("Wikipedia archive", "*.zim"), ("All files", "*")))
        ttk.Label(form, text="Article text").grid(row=6, column=0, sticky="w", pady=(8, 3))
        ttk.Combobox(form, textvariable=mode, values=tuple(DETAIL), state="readonly").grid(
            row=7, column=0, sticky="w")

        def accept():
            title_path = Path(titles.get().strip()).expanduser()
            zim_path = Path(zim.get().strip()).expanduser()
            pack_name = name.get().strip()
            if not pack_name or not title_path.is_file() or not zim_path.is_file():
                messagebox.showerror("Add title list", "Enter a name and choose both files.",
                                     parent=dialog)
                return
            detail = DETAIL[mode.get()]
            dialog.destroy()
            self.start("custom", "Reading local Wikipedia articles…",
                       lambda report: self.builder.prepare_custom(
                           pack_name, detail, title_path, zim_path, progress=report),
                       context=pack_name)

        ttk.Button(form, text="Add list", style="Primary.TButton", command=accept).grid(
            row=8, column=0, columnspan=2, sticky="e", pady=(12, 0))

    def remove_custom(self):
        self.custom = None
        self.custom_builder.close()
        self.custom_builder = None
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
        selected = {}
        missing = 0
        manual_download = 0
        try:
            for pack_id, (included, mode, _check, detail, availability) in self.pack_controls.items():
                pack_status = self.builder.pack_status(pack_id)
                pack = self.builder.catalogue.packs[pack_id]
                label = PACK_STATUS[pack_status]
                if pack_status in {"download", "missing"}:
                    label = f"{label} {format_size(pack.size)}"
                availability.set(label)
                detail.state(["!disabled"] if included.get() else ["disabled"])
                if included.get():
                    selected[pack_id] = DETAIL[mode.get()]
                    if pack_status == "missing":
                        missing += 1
                        manual_download += pack.size

            destination = self.destination.get().strip()
            free = available_space(Path(destination).expanduser()) if destination else None
            if free is not None:
                self.values["Free on destination"].set(display_size(free))
            if not selected and self.custom is None:
                self.show_status("Choose at least one pack or title list.")
                return
            plan = self.builder.plan(selected, custom=self.custom)
            card_size = self.builder.card_size(plan)
            self.values["Articles"].set(f"{plan.article_count:,}")
            self.values["Card files"].set(format_size(card_size))
            self.values["Download"].set(format_size(
                self.builder.download_size(selected) + manual_download))
            capacity = self.capacity()
            if capacity is not None:
                self.values["Card space left"].set(display_size(max(0, capacity - card_size)))
            if missing:
                self.show_status("Put the missing packs next to the catalogue or choose their folder.",
                                 error=True)
            elif capacity is not None and card_size > capacity:
                self.show_status("The selection exceeds the chosen card capacity.", error=True)
            elif free is not None and card_size > free:
                self.show_status("There is too little free space at the destination.", error=True)
            elif not destination:
                self.show_status("Choose a destination folder.")
            else:
                self.plan = plan
                self.show_status("")
                self.build_button.state(["!disabled"])
        except (OSError, ValueError) as error:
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
        plan = self.plan
        destination = Path(self.destination.get().strip()).expanduser()
        replace = any((destination / name).exists() for name in ("Wikipedia.pwk", "pWiki.exe"))
        if replace and not messagebox.askyesno(
                "Replace card files", "Replace the existing pWiki files in this folder?",
                parent=self.window, default="no"):
            return
        capacity = self.capacity()
        self.start("build", "Preparing card…", lambda report: self.builder.build(
            plan, destination, progress=report, capacity=capacity, replace=replace),
            context=destination)

    def load_catalogue(self, source, pack_directory=None):
        self.start("catalogue", "Opening catalogue…", lambda _report: CardBuilder(
            catalogue_source=source, cache=self.cache, executable=self.executable,
            pack_directory=pack_directory), context=(source, pack_directory))

    def start(self, task, status, work, context=None):
        self.busy = task
        self.show_status(status)
        self.progress.grid()
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)
        self.set_busy(True)

        def report(message, completed=None, total=None):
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
        for _selected, _mode, check, detail, _availability in self.pack_controls.values():
            check.state(["disabled"] if busy else ["!disabled"])
            detail.state(["disabled"] if busy else ["!disabled"])
        self.build_button.state(["disabled"])
        if not busy and self.builder is None:
            self.custom_button.state(["disabled"])
            self.refresh_button.state(["disabled"])
            for control in self.preset_controls:
                control.state(["disabled"])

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
                    self.show_progress(*payload)
                else:
                    self.busy = None
                    self.progress.stop()
                    self.progress.grid_remove()
                    self.set_busy(False)
                    if event == "error":
                        if self.builder is None:
                            self.snapshot.set("Choose a catalogue")
                        self.refresh()
                        self.show_status(payload, error=True)
                    else:
                        self.finish(*payload)
        except Empty:
            pass
        self.window.after(70, self.poll)

    def finish(self, task, context, result):
        if task == "catalogue":
            previous_id = self.builder.catalogue.source_id if self.builder is not None else None
            if self.builder is not None and self.builder is not self.custom_builder:
                self.builder.close()
            self.builder = result
            self.source, self.pack_directory = context
            self.snapshot.set(self.builder.catalogue.snapshot)
            self.populate_packs()
            self.set_busy(False)
            if previous_id != self.builder.catalogue.source_id:
                self.apply_preset()
            else:
                self.refresh()
        elif task == "custom":
            if self.custom_builder is not None and self.custom_builder is not self.builder:
                self.custom_builder.close()
            self.custom, missing = result
            self.custom_builder = self.builder
            self.custom_summary.set(context)
            self.custom_button.configure(text="Change title list…")
            self.remove_button.pack(side="right")
            self.change_selection()
            if missing:
                messagebox.showwarning("Titles missing from the ZIM", "\n".join(missing[:20]) +
                                       (f"\n… and {len(missing) - 20} more." if len(missing) > 20
                                        else ""), parent=self.window)
        elif task == "build":
            self.refresh()
            self.show_status(f"Card files saved to {Path(result or context).resolve()}")

    def close(self):
        if self.busy is not None:
            messagebox.showinfo("pWiki Card Builder", "Wait for the current task to finish before closing.",
                                parent=self.window)
        else:
            if self.custom_builder is not None and self.custom_builder is not self.builder:
                self.custom_builder.close()
            if self.builder is not None:
                self.builder.close()
            self.window.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", nargs="?", default=DEFAULT_CATALOGUE, help="catalogue path or URL")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--pack-dir", type=Path)
    args = parser.parse_args()
    window = tk.Tk()
    CardPicker(window, args.catalogue, args.cache, args.exe, args.pack_dir)
    window.mainloop()


if __name__ == "__main__":
    main()
