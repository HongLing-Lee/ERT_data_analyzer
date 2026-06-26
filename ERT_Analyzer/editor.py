"""CYEEditor - ERT .cye Data Editor main window."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import shutil
import json
from constants import SHOW_COLS, PARAM_LABELS, get_recent_path
import data_manager
import plot_manager
import interaction
import toolbar_ops
import undo_manager

import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


class CYEEditor(tk.Tk):
    """Main application window for the ERT .cye Editor."""

    def __init__(self):
        super().__init__()

        self.title("ERT .cye Editor - No file open")
        self.geometry("1400x850")
        self.minsize(1100, 650)
        self.update_idletasks()
        self.state('zoomed')
        self.eval('tk::PlaceWindow . center')

        self.update_idletasks()
        self.state('zoomed')
        self.eval('tk::PlaceWindow . center')

        self.db_path = None
        self.conn = None
        self.data_rows = []
        self.anomaly_mask = None
        self.highlight_idx = None
        self.param_entries = {}
        self.sc = None
        self._highlight_artist = None
        self.modified = False
        self._undo_stack = []
        self._redo_stack = []
        self._all_null_cols = set()
        self._sort_col = None
        self._sort_reverse = False
        self.RECENT_PATH = get_recent_path()

        self._status_var = tk.StringVar(value="Ready")

        self.style = ttk.Style()
        self.style.theme_use('alt')

        self._build_menu()
        self._build_layout()
        self._build_table()
        self._build_plot()
        self._build_right_toolbar()
        self._build_statusbar()

        self.bind_all("<Control-o>", lambda e: self.open_file())
        self.bind_all("<Control-s>", lambda e: self.save_file())
        self.bind_all("<Control-z>", lambda e: self.undo())
        self.bind_all("<Control-y>", lambda e: self.redo())
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._rebuild_recent_menu()

    # ------------------------------------------------------------------ Menu

    def _build_menu(self):
        menubar = tk.Menu(self)
        self.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Open", accelerator="Ctrl+O", command=self.open_file)
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self.save_file)
        file_menu.add_command(label="Save As...", command=self.save_as_file)
        file_menu.add_separator()
        self.recent_menu = tk.Menu(file_menu, tearoff=False)
        file_menu.add_cascade(label="Recent Files", menu=self.recent_menu)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=False)
        edit_menu.add_command(label="Undo", accelerator="Ctrl+Z", command=self.undo)
        edit_menu.add_command(label="Redo", accelerator="Ctrl+Y", command=self.redo)
        menubar.add_cascade(label="Edit", menu=edit_menu)

        view_menu = tk.Menu(menubar, tearoff=False)
        self.cmap_var = tk.StringVar(value="jet")
        cmap_sub = tk.Menu(view_menu, tearoff=False)
        for name in ("jet", "viridis", "RdBu"):
            cmap_sub.add_radiobutton(
                label=name, variable=self.cmap_var, value=name,
                command=self._redraw_plot,
            )
        view_menu.add_cascade(label="Colormap", menu=cmap_sub)
        view_menu.add_separator()
        self.log_var = tk.BooleanVar(value=False)
        view_menu.add_checkbutton(
            label="Log Scale", variable=self.log_var, command=self._redraw_plot,
        )
        menubar.add_cascade(label="View", menu=view_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

    # ----------------------------------------------------------------- Layout

    def _build_layout(self):
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_columnconfigure(0, weight=1)

        # Project info bar (row 0)
        self.project_bar = tk.Frame(self, height=28, bg="#e0e0e0")
        self.project_bar.grid(row=0, column=0, sticky="ew", columnspan=4)
        self.project_bar.grid_propagate(False)
        self.project_label = tk.Label(
            self.project_bar, text="No project loaded", bg="#e0e0e0", anchor="w",
        )
        self.project_label.pack(side="left", padx=(8, 0))
        self.update_label = tk.Label(
            self.project_bar, text="", bg="#e0e0e0", anchor="e",
        )
        self.update_label.pack(side="right", padx=(0, 8))

        # Main area container (row 1)
        self.main_frame = tk.Frame(self)
        self.main_frame.grid(row=1, column=0, sticky="nsew", columnspan=4)
        self.main_frame.grid_rowconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=0)  # left panel
        self.main_frame.grid_columnconfigure(1, weight=1)  # center
        self.main_frame.grid_columnconfigure(2, weight=0)  # right toolbar

        # ---- Left panel
        self.left_panel = ttk.Frame(self.main_frame, width=250)
        self.left_panel.grid(row=0, column=0, sticky="ns")
        self.left_panel.grid_propagate(False)
        self.left_panel.grid_rowconfigure(0, weight=0)
        self.left_panel.grid_rowconfigure(1, weight=1)
        self.left_panel.grid_columnconfigure(0, weight=1)

        self.fold_btn = ttk.Button(
            self.left_panel, text="<<", width=3, command=self._toggle_left,
        )
        self.fold_btn.grid(row=0, column=0, sticky="w", padx=2, pady=2)

        self.left_canvas = tk.Canvas(self.left_panel, width=245, highlightthickness=0)
        self.left_scrollbar = ttk.Scrollbar(
            self.left_panel, orient="vertical", command=self.left_canvas.yview,
        )
        self.param_inner = ttk.Frame(self.left_canvas)
        self.param_inner.bind(
            "<Configure>",
            lambda e: self.left_canvas.configure(scrollregion=self.left_canvas.bbox("all")),
        )
        self.left_canvas_window = self.left_canvas.create_window(
            (0, 0), window=self.param_inner, anchor="nw",
        )
        self.left_canvas.configure(yscrollcommand=self.left_scrollbar.set)
        self.left_canvas.grid(row=1, column=0, sticky="nsew")
        self.left_scrollbar.grid(row=1, column=1, sticky="ns")
        self.left_panel.grid_columnconfigure(0, weight=1)

        # Populate parameter entries in left panel (excluding X/Y coordinates)
        for key, display in PARAM_LABELS:
            if key in ("X", "Y"):
                continue
            row_frame = ttk.Frame(self.param_inner)
            row_frame.pack(fill="x", padx=4, pady=1)
            ttk.Label(row_frame, text=display, width=12, anchor="e").pack(side="left")
            entry = ttk.Entry(row_frame, width=14)
            entry.pack(side="left", padx=(2, 0))
            self.param_entries[key] = entry

        # ---- Center: PanedWindow with table and plot
        style = ttk.Style()
        style.configure('TPanedwindow', sashwidth=6, sashpad=2)
        self.center_pane = ttk.PanedWindow(self.main_frame, orient="vertical")
        self.center_pane.grid(row=0, column=1, sticky="nsew", padx=2)

        self.table_frame = ttk.Frame(self.center_pane)
        self.center_pane.add(self.table_frame, weight=4)

        self.plot_frame = ttk.Frame(self.center_pane)
        self.center_pane.add(self.plot_frame, weight=6)

        # ---- Right toolbar
        self.right_toolbar = ttk.Frame(self.main_frame, width=220)
        self.right_toolbar.grid(row=0, column=2, sticky="ns", padx=(0, 2))
        self.right_toolbar.configure(height=800)

        self.main_frame.update_idletasks()
        self.left_canvas.itemconfig(self.left_canvas_window, width=self.left_canvas.winfo_width())

    # ----------------------------------------------------------------- Table

    def _build_table(self):
        self.table_frame.grid_rowconfigure(0, weight=1)
        self.table_frame.grid_columnconfigure(0, weight=1)

        columns = (
            "point", "layer", "X", "Y", "result_index",
            "A", "B", "M", "N", "VP", "IP", "SP", "RO", "M_Num",
        )
        self.tree = ttk.Treeview(
           self.table_frame, columns=columns, show="headings", selectmode="browse",
        )
        self.style.configure('Treeview', rowheight=24)
        widths = {
            "point": 55, "layer": 55, "X": 70, "Y": 70, "result_index": 70,
            "A": 70, "B": 70, "M": 70, "N": 70, "VP": 70,
            "IP": 70, "SP": 70, "RO": 70, "M_Num": 55,
        }
        for col in columns:
            self.tree.heading(col, text=col, command=lambda c=col: self._sort_column(c))
            self.tree.column(col, width=widths.get(col, 70), minwidth=40, anchor="center")

        self.tree.tag_configure("anomaly", background="#ffcccc")
        self.tree.tag_configure("highlight", background="#cce5ff")
        self.tree.tag_configure("normal", background="white")

        vsb = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self.table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self.tree.bind("<<TreeviewSelect>>", self._on_table_select)
        self.tree.bind("<Double-1>", self._on_cell_double_click)

    # ----------------------------------------------------------------- Plot

    def _build_plot(self):
        self.fig = Figure(figsize=(10, 4.2), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.plot_frame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        self.canvas.mpl_connect("button_press_event", self._on_plot_click)
        self.canvas.mpl_connect("motion_notify_event", self._on_plot_hover)
        self.canvas.mpl_connect("scroll_event", self._on_plot_scroll)
        self._hover_text = self.fig.text(
            0.02, 0.02, "", fontsize=8, color="black",
            bbox=dict(facecolor="white", alpha=0.7),
        )

    # ----------------------------------------------------------------- Right toolbar

    def _build_right_toolbar(self):
        # --- Anomaly Detection
        anomaly_frame = ttk.LabelFrame(self.right_toolbar, text="Anomaly Detection", padding=(4, 4))
        anomaly_frame.pack(fill="x", pady=2)

        ttk.Label(anomaly_frame, text="RO jump %").pack(anchor="w")
        self.anom_jump_entry = ttk.Entry(anomaly_frame, width=12)
        self.anom_jump_entry.insert(0, "300")
        self.anom_jump_entry.pack(fill="x", pady=(0, 2))

        ttk.Label(anomaly_frame, text="RO min").pack(anchor="w")
        self.anom_min_entry = ttk.Entry(anomaly_frame, width=12)
        self.anom_min_entry.insert(0, "0.1")
        self.anom_min_entry.pack(fill="x", pady=(0, 2))

        ttk.Label(anomaly_frame, text="RO max").pack(anchor="w")
        self.anom_max_entry = ttk.Entry(anomaly_frame, width=12)
        self.anom_max_entry.insert(0, "5000")
        self.anom_max_entry.pack(fill="x", pady=(0, 2))

        self.detect_btn = ttk.Button(anomaly_frame, text="Detect", command=self._detect_anomalies)
        self.detect_btn.pack(fill="x", pady=1)

        self.clear_marks_btn = ttk.Button(anomaly_frame, text="Clear Marks", command=self._clear_anomalies)
        self.clear_marks_btn.pack(fill="x", pady=1)

       # --- Interpolation
        interp_frame = ttk.LabelFrame(self.right_toolbar, text="Interpolation", padding=(4, 4))
        interp_frame.pack(fill="x", padx=4, pady=2)

        ttk.Label(interp_frame, text="Method").pack(anchor="w")
        self.interp_method = ttk.Combobox(
            interp_frame, values=["Linear", "Nearest", "Cubic Spline", "Polynomial"],
            state="readonly", width=14,
        )
        self.interp_method.current(0)
        self.interp_method.pack(fill="x", pady=(0, 4))

        self.interp_btn = ttk.Button(
            interp_frame, text="Interpolate", command=self._interpolate_anomalies,
        )
        self.interp_btn.pack(fill="x", pady=1)

       # --- Smoothing
        smooth_frame = ttk.LabelFrame(self.right_toolbar, text="Smoothing", padding=(4, 4))
        smooth_frame.pack(fill="x", padx=4, pady=2)

        self._smooth_win_var = tk.StringVar(value="5")
        ttk.Label(smooth_frame, text="Window").pack(anchor="w")
        self.smooth_window_entry = ttk.Entry(smooth_frame, width=10,
                                             textvariable=self._smooth_win_var)
        self.smooth_window_entry.pack(fill="x", pady=(0, 2))

        self._smooth_sigma_var = tk.StringVar(value="1.7")
        ttk.Label(smooth_frame, text="Sigma").pack(anchor="w")
        self.smooth_sigma_entry = ttk.Entry(smooth_frame, width=10,
                                            textvariable=self._smooth_sigma_var)
        self.smooth_sigma_entry.pack(fill="x", pady=(0, 4))

        self.smooth_btn = ttk.Button(
            smooth_frame, text="Smooth", command=self._smooth_data,
        )
        self.smooth_btn.pack(fill="x", pady=1)

       # --- Search / Filter
        search_frame = ttk.LabelFrame(self.right_toolbar, text="Search", padding=(4, 4))
        search_frame.pack(fill="x", padx=4, pady=2)

        self._search_col_var = tk.StringVar(value="RO")
        ttk.Label(search_frame, text="Column").pack(anchor="w")
        self.filter_col = ttk.Combobox(
            search_frame, values=["RO", "VP", "IP", "SP"],
            textvariable=self._search_col_var, state="readonly", width=14,
        )
        self.filter_col.pack(fill="x", pady=(0, 2))

        self._search_op_var = tk.StringVar(value=">")
        ttk.Label(search_frame, text="Operator").pack(anchor="w")
        self.filter_op = ttk.Combobox(
            search_frame, values=[">", "<", "=", ">=", "<="],
            textvariable=self._search_op_var, state="readonly", width=14,
        )
        self.filter_op.pack(fill="x", pady=(0, 2))

        self._search_val_var = tk.StringVar(value="1.7")
        ttk.Label(search_frame, text="Value").pack(anchor="w")
        self.filter_value_entry = ttk.Entry(search_frame, width=10,
                                            textvariable=self._search_val_var)
        self.filter_value_entry.pack(fill="x", pady=(0, 4))

        self.filter_btn = ttk.Button(
            search_frame, text="Filter", command=self._filter_data,
        )
        self.filter_btn.pack(fill="x", pady=1)
        self.clear_btn = ttk.Button(
            search_frame, text="Restore", command=self._clear_filter,
        )
        self.clear_btn.pack(fill="x", pady=1)

    # ----------------------------------------------------------------- Status bar

    def _build_statusbar(self):
        self.status_bar = ttk.Label(
            self, textvariable=self._status_var, relief="sunken", anchor="w", padding=(8, 3),
        )
        self.status_bar.grid(row=2, column=0, columnspan=4, sticky="ew")

    # ----------------------------------------------------------------- Helpers

    def _status(self, text):
        self._status_var.set(text)
        self._status_var.get()

    def _show_about(self):
        messagebox.showinfo(
            "About",
            "ERT .cye Editor\n\nA tool for viewing and editing ERT .cye data files.",
        )

    def _toggle_left(self):
        if self.left_panel.winfo_width() > 100:
            self.left_panel.configure(width=30)
            self.fold_btn.configure(text=">>")
        else:
            self.left_panel.configure(width=250)
            self.fold_btn.configure(text="<<")

    # ----------------------------------------------------------------- File ops / recent

    def _load_recent(self):
        try:
            with open(self.RECENT_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _update_recent(self, path):
        recent = self._load_recent()
        abs_path = os.path.abspath(path)
        if abs_path in recent:
            recent.remove(abs_path)
        recent.insert(0, abs_path)
        recent = recent[:5]
        try:
            with open(self.RECENT_PATH, "w", encoding="utf-8") as f:
                json.dump(recent, f, indent=2)
        except OSError:
            pass
        self._rebuild_recent_menu()

    def _rebuild_recent_menu(self):
        self.recent_menu.delete(0, "end")
        recent = self._load_recent()
        if not recent:
            self.recent_menu.add_command(label="(No recent files)", state="disabled")
        else:
            for p in recent:
                self.recent_menu.add_command(
                    label=os.path.basename(p),
                    command=lambda path=p: self._connect_db(path),
                )

    def _on_close(self):
        if self.modified and self.conn:
            if messagebox.askyesno("Unsaved Changes", "Save before closing?"):
                self.save_file()
        self.quit()

    def open_file(self):
        path = filedialog.askopenfilename(
            title="Open .cye File",
            filetypes=[("CYE Files", "*.cye"), ("All Files", "*.*")],
        )
        if path:
            self._connect_db(path)
            self._update_recent(path)

    def save_file(self):
        if not self.conn:
            return
        from data_manager import flush_to_db
        flush_to_db(self)
        self.conn.commit()
        self.modified = False
        self._status("Saved: " + (self.db_path or ""))

    def save_as_file(self):
        if not self.conn:
            return
        from data_manager import flush_to_db
        flush_to_db(self)
        self.conn.commit()
        path = filedialog.asksaveasfilename(
            defaultextension=".cye", filetypes=[("CYE files", "*.cye")]
        )
        if not path:
            return
        shutil.copy2(self.db_path, path)
        self.db_path = path
        self.title("ERT .cye Editor - " + os.path.basename(path))
        self._update_recent(path)
        self._status("Saved as: " + path)

    # ----------------------------------------------------------------- Delegation methods

    def _connect_db(self, path):
        return data_manager.connect_db(self, path)

    def _load_params(self):
        return data_manager.load_params(self)

    def _load_table(self):
        return data_manager.load_table(self)

    def _load_table_from_rows(self):
        return data_manager.load_table_from_rows(self)

    def _flush_to_db(self):
        return data_manager.flush_to_db(self)

    def _draw_pseudo_section(self, highlight_idx=None):
        return plot_manager.draw_pseudo_section(self, highlight_idx)

    def _redraw_plot(self):
        return plot_manager.draw_pseudo_section(self, highlight_idx=self.highlight_idx)

    def _update_highlight(self, highlight_idx=None):
        return plot_manager.update_highlight(self, highlight_idx)

    def _on_table_select(self, event=None):
        return interaction.on_table_select(self, event)

    def _on_cell_double_click(self, event=None):
        return interaction.on_cell_double_click(self, event)

    def _on_plot_click(self, event=None):
        return interaction.on_plot_click(self, event)

    def _on_plot_hover(self, event=None):
        return plot_manager.on_plot_hover(self, event)

    def _on_plot_scroll(self, event=None):
        return plot_manager.on_plot_scroll(self, event)

    def _refresh_row_tags(self):
        return interaction.refresh_row_tags(self)

    def _sort_column(self, col):
        return interaction.sort_column(self, col)

    def undo(self, event=None):
        return undo_manager.undo(self, event)

    def redo(self, event=None):
        return undo_manager.redo(self, event)

    def _detect_anomalies(self):
        return toolbar_ops.detect_anomalies(self)

    def _clear_anomalies(self):
        return toolbar_ops.clear_anomalies(self)

    def _interpolate_anomalies(self):
        return toolbar_ops.interpolate_anomalies(self)

    def _smooth_data(self):
        return toolbar_ops.smooth_data(self)

    def _filter_data(self):
        return toolbar_ops.filter_data(self)

    def _clear_filter(self):
        return toolbar_ops.clear_filter(self)
