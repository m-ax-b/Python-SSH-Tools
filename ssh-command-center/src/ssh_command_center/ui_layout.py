from __future__ import annotations

import queue
import tkinter as tk
from tkinter import ttk

from .models import DeviceResult
from .platforms import available_device_types
from .profiles import profile_labels


PROFILE_LABELS = profile_labels()
DEVICE_TYPES = available_device_types()


class LayoutApp(tk.Tk):
    """Widgets and state; user actions are supplied by ActionMixin."""

    def __init__(self) -> None:
        super().__init__()
        self.title("SSH Command Center")
        self.geometry("1180x820")
        self.minsize(980, 700)
        self.configure(background="#f3f6fa")

        self.target_mode = tk.StringVar(value="single")
        self.host = tk.StringVar()
        self.port = tk.StringVar(value="22")
        self.inventory_path = tk.StringVar()
        self.username = tk.StringVar()
        self.password = tk.StringVar()
        self.device_type = tk.StringVar(value="generic_termserver")
        self.workers = tk.IntVar(value=4)
        self.timeout = tk.IntVar(value=30)
        self.strict_keys = tk.BooleanVar(value=False)
        self.preset = tk.StringVar(value="Ad hoc commands")
        self.status = tk.StringVar(value="Ready")
        self.show_password = tk.BooleanVar(value=False)

        self._runner = None
        self._results: list[DeviceResult] = []
        self._result_by_id: dict[str, DeviceResult] = {}
        self._events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._expected = 0
        self._complete = 0

        self._configure_style()
        self._build()
        self.after(100, self._drain_events)

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure(
            "Title.TLabel",
            font=("Segoe UI", 22, "bold"),
            foreground="#183153",
            background="#f3f6fa",
        )
        style.configure(
            "Subtitle.TLabel",
            font=("Segoe UI", 10),
            foreground="#526479",
            background="#f3f6fa",
        )
        style.configure("Card.TLabelframe", background="white", relief="solid", borderwidth=1)
        style.configure(
            "Card.TLabelframe.Label",
            font=("Segoe UI", 11, "bold"),
            foreground="#183153",
            background="white",
        )
        style.configure("Card.TFrame", background="white")
        style.configure("Card.TLabel", background="white")
        style.configure(
            "Hint.TLabel",
            font=("Segoe UI", 9),
            foreground="#62758a",
            background="white",
        )
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 8))

    def _build(self) -> None:
        container = ttk.Frame(self, padding=20)
        container.pack(fill="both", expand=True)
        ttk.Label(container, text="SSH Command Center", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text="Run commands against one device or a CSV inventory — without storing passwords.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 14))

        top = ttk.Panedwindow(container, orient="horizontal")
        top.pack(fill="x")
        targets = ttk.LabelFrame(
            top,
            text="1  Targets & credentials",
            style="Card.TLabelframe",
            padding=14,
        )
        commands = ttk.LabelFrame(
            top,
            text="2  Commands & options",
            style="Card.TLabelframe",
            padding=14,
        )
        top.add(targets, weight=1)
        top.add(commands, weight=1)
        self._build_targets(targets)
        self._build_commands(commands)

        actions = ttk.Frame(container, padding=(0, 12, 0, 8))
        actions.pack(fill="x")
        self.run_button = ttk.Button(
            actions,
            text="Review & run",
            style="Accent.TButton",
            command=self._start,
        )
        self.run_button.pack(side="left")
        self.stop_button = ttk.Button(
            actions,
            text="Stop",
            state="disabled",
            command=self._stop,
        )
        self.stop_button.pack(side="left", padx=8)
        self.export_button = ttk.Button(
            actions,
            text="Export summary",
            state="disabled",
            command=self._export,
        )
        self.export_button.pack(side="left")
        ttk.Label(actions, textvariable=self.status).pack(side="right")

        self.progress = ttk.Progressbar(container, mode="determinate")
        self.progress.pack(fill="x", pady=(0, 8))
        results = ttk.LabelFrame(
            container,
            text="3  Results",
            style="Card.TLabelframe",
            padding=8,
        )
        results.pack(fill="both", expand=True)
        columns = ("target", "status", "seconds", "detail")
        self.results_tree = ttk.Treeview(
            results,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        for name, label, width in (
            ("target", "Target", 220),
            ("status", "Status", 90),
            ("seconds", "Time", 70),
            ("detail", "Result detail", 650),
        ):
            self.results_tree.heading(name, text=label)
            self.results_tree.column(name, width=width, anchor="w")
        scrollbar = ttk.Scrollbar(results, orient="vertical", command=self.results_tree.yview)
        self.results_tree.configure(yscrollcommand=scrollbar.set)
        self.results_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.results_tree.bind("<Double-1>", self._show_result)

    def _build_targets(self, card: ttk.LabelFrame) -> None:
        body = ttk.Frame(card, style="Card.TFrame")
        body.pack(fill="both", expand=True)
        modes = ttk.Frame(body, style="Card.TFrame")
        modes.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        ttk.Radiobutton(
            modes,
            text="Single device",
            variable=self.target_mode,
            value="single",
            command=self._toggle_mode,
        ).pack(side="left")
        ttk.Radiobutton(
            modes,
            text="CSV inventory",
            variable=self.target_mode,
            value="csv",
            command=self._toggle_mode,
        ).pack(side="left", padx=(16, 0))

        ttk.Label(body, text="Host / IP", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.host_entry = ttk.Entry(body, textvariable=self.host)
        self.host_entry.grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(body, text="Port", style="Card.TLabel").grid(row=1, column=2, sticky="w", padx=(8, 0))
        self.port_entry = ttk.Entry(body, textvariable=self.port, width=7)
        self.port_entry.grid(row=1, column=3, sticky="w", pady=4)

        ttk.Label(body, text="Inventory CSV", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=4)
        self.csv_entry = ttk.Entry(body, textvariable=self.inventory_path, state="disabled")
        self.csv_entry.grid(row=2, column=1, columnspan=2, sticky="ew", pady=4)
        self.browse_button = ttk.Button(
            body,
            text="Browse…",
            command=self._browse_inventory,
            state="disabled",
        )
        self.browse_button.grid(row=2, column=3, sticky="e", padx=(8, 0))

        ttk.Separator(body).grid(row=3, column=0, columnspan=4, sticky="ew", pady=9)
        ttk.Label(body, text="Username", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=self.username).grid(row=4, column=1, columnspan=3, sticky="ew", pady=4)
        ttk.Label(body, text="Password", style="Card.TLabel").grid(row=5, column=0, sticky="w", pady=4)
        password_row = ttk.Frame(body, style="Card.TFrame")
        password_row.grid(row=5, column=1, columnspan=3, sticky="ew", pady=4)
        password_row.columnconfigure(0, weight=1)
        self.password_entry = ttk.Entry(password_row, textvariable=self.password, show="●")
        self.password_entry.grid(row=0, column=0, sticky="ew")
        ttk.Checkbutton(
            password_row,
            text="Show",
            variable=self.show_password,
            command=self._toggle_password,
        ).grid(row=0, column=1, padx=(8, 0))
        ttk.Label(body, text="Device type", style="Card.TLabel").grid(row=6, column=0, sticky="w", pady=4)
        ttk.Combobox(body, textvariable=self.device_type, values=DEVICE_TYPES).grid(
            row=6,
            column=1,
            columnspan=3,
            sticky="ew",
            pady=4,
        )
        ttk.Label(
            body,
            text="CSV: host (required), name, username, port, device_type. Password columns are rejected.",
            style="Hint.TLabel",
            wraplength=480,
        ).grid(row=7, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Label(
            body,
            text="The password is never saved and is cleared from the screen when execution starts.",
            style="Hint.TLabel",
            wraplength=480,
        ).grid(row=8, column=0, columnspan=4, sticky="w", pady=(3, 0))
        body.columnconfigure(1, weight=1)

    def _build_commands(self, card: ttk.LabelFrame) -> None:
        body = ttk.Frame(card, style="Card.TFrame")
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Collection profile", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        preset = ttk.Combobox(body, textvariable=self.preset, values=PROFILE_LABELS, state="readonly")
        preset.grid(row=0, column=1, sticky="ew")
        preset.bind("<<ComboboxSelected>>", self._apply_preset)
        ttk.Label(
            body,
            text="One command per line, or wrap a multiline payload in :::multiline / :::end",
            style="Card.TLabel",
        ).grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(8, 3),
        )
        self.commands = tk.Text(
            body,
            height=9,
            wrap="none",
            font=("Cascadia Mono", 10),
            relief="solid",
            borderwidth=1,
        )
        self.commands.grid(row=2, column=0, columnspan=2, sticky="nsew")
        ttk.Label(
            body,
            text="Outside multiline blocks, blank lines and lines beginning with # are ignored.",
            style="Hint.TLabel",
        ).grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(3, 8),
        )
        options = ttk.Frame(body, style="Card.TFrame")
        options.grid(row=4, column=0, columnspan=2, sticky="ew")
        ttk.Label(options, text="Parallel devices", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(options, from_=1, to=20, textvariable=self.workers, width=6).grid(
            row=0,
            column=1,
            sticky="w",
            padx=(6, 20),
        )
        ttk.Label(options, text="Timeout (sec)", style="Card.TLabel").grid(row=0, column=2, sticky="w")
        ttk.Spinbox(options, from_=5, to=300, textvariable=self.timeout, width=6).grid(
            row=0,
            column=3,
            sticky="w",
            padx=(6, 0),
        )
        ttk.Label(
            body,
            text=(
                "Every run creates collection.json, batch-execution-report.xlsx, "
                "and batch-transcript.txt in output\\<run timestamp>. JSON and "
                "the transcript contain command responses; Excel contains execution status only."
            ),
            style="Hint.TLabel",
            wraplength=500,
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 6))
        ttk.Checkbutton(
            body,
            text="Require known SSH host keys (advanced)",
            variable=self.strict_keys,
        ).grid(row=6, column=0, columnspan=2, sticky="w")
        body.columnconfigure(1, weight=1)
        body.rowconfigure(2, weight=1)

