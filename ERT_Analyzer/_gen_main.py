# -*- coding: utf-8 -*-
"""Helper to write main.py"""
import os
OUT = os.path.join(os.path.dirname(__file__), "main.py")

CODE = r'''
# -*- coding: utf-8 -*-
"""ERT .cye data editor — desktop GUI"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import sqlite3
import os
import numpy as np

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import matplotlib.tri as tri

# ── Column name mappings ─────────────────────────────────
RESULT_COLS = [
    ("point", "Point"), ("layer", "Layer"), ("X", "X"), ("Y", "Y"),
    ("result_index", "Idx"), ("A", "A"), ("B", "B"), ("M", "M"), ("N", "N"),
    ("VP", "VP"), ("VP-Error", "VP-Err"), ("IP", "IP"), ("SP", "SP"),
    ("delta_sp", "dSP"), ("RO", "RO"), ("D", "D"), ("r", "r"),
    ("TH", "TH"), ("M_Num", "M#"), ("M_Data", "M_Data"),
    ("ZP", "ZP"), ("JR", "JR"), ("GND_R", "GND_R"),
]

PARAM_COLS = [
    ("instrument_type", "Inst Type"), ("array_type", "Array Type"),
    ("num_electrodes", "# Electrodes"), ("start_electrode", "Start Elec"),
    ("end_electrode", "End Elec"), ("start_profile", "Start Profile"),
    ("end_profile", "End Profile"), ("measure_sp", "Meas SP"),
    ("measure_ip", "Meas IP"), ("electrode_spacing", "Elec Spacing"),
    ("ab_distance", "AB Dist"), ("ab_interval", "AB Interval"),
    ("mn_option", "MN Option"), ("mn_spacing", "MN Spacing"),
    ("mn_factor", "MN Factor"), ("non_polarizing", "Non-Polariz"),
    ("tx_time", "TX Time"), ("rx_time", "RX Time"),
    ("grad_threshold", "Grad Thresh"), ("overrun_delay", "Overrun Delay"),
    ("min_current", "Min Current"), ("waveform_count", "Waveforms"),
    ("auto_trim", "Auto Trim"), ("coord_x", "Coord X"), ("coord_y", "Coord Y"),
]


class CYEEditor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ERT .cye Editor — No file open")
        self.geometry("1400x880")
        self.minsize(1100, 650)

        self.db_path = None
        self.conn = None
        self.data_rows = []
        self.anomaly_mask = None
        self.highlight_idx = None
        self.param_entries = {}
        self.sc = None

        self._build_menu()
        self._build_layout()
        self._status("Ready — Open or create a .cye file")

    # ── Menu ──────────────────────────────────────────────
    def _build_menu(self):
        bar = tk.Menu(self)
        fm = tk.Menu(bar, tearoff=0)
        fm.add_command(label="Open .cye", command=self.open_file, accelerator="Ctrl+O")
        fm.add_command(label="New .cye", command=self.new_file, accelerator="Ctrl+N")
        fm.add_command(label="Save", command=self.save_file, accelerator="Ctrl+S")
        fm.add_separator()
        fm.add_command(label="Exit", command=self.quit)
        bar.add_cascade(label="File", menu=fm)
        self.config(menu=bar)
        self.bind_all("<Control-o>", lambda e: self.open_file())
        self.bind_all("<Control-n>", lambda e: self.new_file())
        self.bind_all("<Control-s>", lambda e: self.save_file())

    # ── Layout ────────────────────────────────────────────
    def _build_layout(self):
        # Left: parameter settings
        self.param_frame = ttk.LabelFrame(self, text="Parameter Settings")
        self.param_frame.grid(row=0, column=0, sticky="ns", padx=4, pady=4)
        self.param_canvas = tk.Canvas(self.param_frame, width=280)
        param_scroll = ttk.Scrollbar(self.param_frame, orient="vertical", command=self.param_canvas.yview)
        self.param_inner = ttk.Frame(self.param_canvas)
        self.param_inner.bind("<Configure>", lambda e: self.param_canvas.configure(scrollregion=self.param_canvas.bbox("all")))
        self.param_canvas.create_window((0, 0), window=self.param_inner, anchor="nw")
        self.param_canvas.configure(yscrollcommand=param_scroll.set)
        self.param_canvas.pack(side="left", fill="both", expand=True)
        param_scroll.pack(side="right", fill="y")

        # Center: table + toolbar
        mid_panel = ttk.Frame(self)
        mid_panel.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)
        mid_panel.rowconfigure(0, weight=1)
        mid_panel.columnconfigure(0, weight=1)

        table_frame = ttk.LabelFrame(mid_panel, text="Measurement Results")
        table_frame.grid(row=0, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        display_cols = [c for c in RESULT_COLS if c[0] != "M_Data"]
        self.tree = ttk.Treeview(table_frame, columns=[c[0] for c in display_cols], show="headings", selectmode="browse")
        for col_key, col_name in display_cols:
            w = 60 if col_key in ("point", "layer", "A", "B", "M", "N") else 75
            self.tree.heading(col_key, text=col_name, anchor="center")
            self.tree.column(col_key, width=w, anchor="center", minwidth=40)
        tree_vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        tree_hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=tree_vsb.set, xscrollcommand=tree_hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        tree_vsb.grid(row=0, column=1, sticky="ns")
        tree_hsb.grid(row=1, column=0, sticky="ew")

        self.tree.bind("<<TreeviewSelect>>", self._on_table_select)
        self.tree.bind("<Double-1>", self._on_cell_double_click)
        self.tree.tag_configure("anomaly", background="#ffcccc")
        self.tree.tag_configure("highlight", background="#cce5ff")
        self.tree.tag_configure("normal", background="")

        # Bottom toolbar
        bottom = ttk.Frame(mid_panel)
        bottom.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self._build_toolbar(bottom)

        # Right: pseudo-section plot
        right_panel = ttk.Frame(self)
        right_panel.grid(row=0, column=2, sticky="nsew", padx=4, pady=4)
        self.columnconfigure(2, weight=3)
        right_panel.rowconfigure(0, weight=1)
        right_panel.columnconfigure(0, weight=1)

        self.fig = Figure(figsize=(5, 5), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=right_panel)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("button_press_event", self._on_plot_click)

        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status_var, relief="sunken", anchor="w").grid(row=1, column=0, columnspan=3, sticky="ew", padx=4, pady=2)

    # ── Toolbar ───────────────────────────────────────────
    def _build_toolbar(self, parent):
        # Anomaly detection
        af = ttk.LabelFrame(parent, text="Anomaly Detection")
        af.pack(side="left", fill="x", padx=4, pady=2, expand=True)

        ttk.Label(af, text="VP-Err Thresh (%)").pack(side="left", padx=3)
        self.vp_thresh_var = tk.StringVar(value="5.0")
        ttk.Entry(af, textvariable=self.vp_thresh_var, width=6).pack(side="left", padx=2)

        ttk.Label(af, text="RO Jump (%)").pack(side="left", padx=3)
        self.ro_thresh_var = tk.StringVar(value="300.0")
        ttk.Entry(af, textvariable=self.ro_thresh_var, width=6).pack(side="left", padx=2)

        ttk.Button(af, text="Detect", command=self._detect_anomalies).pack(side="left", padx=4)
        ttk.Button(af, text="Clear Marks", command=self._clear_anomalies).pack(side="left", padx=4)
        ttk.Button(af, text="Delete Marked", command=self._batch_delete_anomalies).pack(side="left", padx=4)

        # Smoothing
        sf = ttk.LabelFrame(parent, text="Global Smoothing")
        sf.pack(side="left", fill="x", padx=4, pady=2)

        ttk.Label(sf, text="Window").pack(side="left", padx=3)
        self.smooth_win_var = tk.StringVar(value="5")
        ttk.Entry(sf, textvariable=self.smooth_win_var, width=4).pack(side="left", padx=2)

        self.smooth_method_var = tk.StringVar(value="median")
        for txt, val in [("Median", "median"), ("Mean", "mean"), ("Gaussian", "gaussian")]:
            ttk.Radiobutton(sf, text=txt, variable=self.smooth_method_var, value=val).pack(side="left", padx=2)

        ttk.Label(sf, text="Column").pack(side="left", padx=3)
        self.smooth_col_var = tk.StringVar(value="RO")
        cb = ttk.Combobox(sf, textvariable=self.smooth_col_var, values=["RO", "VP", "IP", "SP"], width=6, state="readonly")
        cb.pack(side="left", padx=2)
        ttk.Button(sf, text="Smooth", command=self._smooth_data).pack(side="left", padx=4)

    # ═══════════════════════════════════════════════════════
    #  File I/O
    # ═══════════════════════════════════════════════════════
    def _status(self, text):
        self.status_var.set(text)

    def open_file(self):
        path = filedialog.askopenfilename(filetypes=[("CYE files", "*.cye"), ("All files", "*.*")])
        if not path:
            return
        self._connect_db(path)

    def new_file(self):
        path = filedialog.asksaveasfilename(defaultextension=".cye", filetypes=[("CYE files", "*.cye")])
        if not path:
            return
        self._create_empty_db(path)
        self._connect_db(path)

    def save_file(self):
        if not self.conn:
            messagebox.showwarning("Warning", "No file is open")
            return
        try:
            self._flush_table_edits()
            self.conn.commit()
            self._status("Saved — " + (self.db_path or ""))
        except Exception as e:
            messagebox.showerror("Save failed", str(e))

    def _connect_db(self, path):
        if self.conn:
            self.conn.close()
        self.conn = sqlite3.connect(path)
        self.db_path = path
        self.title("ERT .cye Editor — " + os.path.basename(path))
        self._load_params()
        self._load_results()
        self._draw_pseudo_section()
        self._status("Opened — " + path + "  |  " + str(len(self.data_rows)) + " rows")

    def _create_empty_db(self, path):
        import shutil
        template = os.path.join(os.path.dirname(__file__), "ZWE07.cye")
        shutil.copy(template, path)
        conn = sqlite3.connect(path)
        conn.execute("DELETE FROM 测量结果")
        conn.execute("DELETE FROM sqlite_sequence WHERE name='测量结果'")
        conn.execute("UPDATE 跑极状态 SET finished=0")
        conn.commit()
        conn.close()

    # ═══════════════════════════════════════════════════════
    #  Load data
    # ═══════════════════════════════════════════════════════
    def _load_params(self):
        for w in self.param_inner.winfo_children():
            w.destroy()
        if not self.conn:
            return
        row = self.conn.execute("SELECT * FROM 参数设置").fetchone()
        self.param_entries.clear()
        if row:
            cols = self.conn.execute("PRAGMA table_info(参数设置)").fetchall()
            for ci, (_, name, *_rest) in enumerate(cols):
                val = row[ci]
                frm = ttk.Frame(self.param_inner)
                frm.pack(fill="x", padx=4, pady=1)
                display = PARAM_COLS[ci][1] if ci < len(PARAM_COLS) else name
                ttk.Label(frm, text=display, width=14, anchor="e").pack(side="left")
                sv = tk.StringVar(value=str(val) if val is not None else "")
                ttk.Entry(frm, textvariable=sv, width=16).pack(side="left", padx=4)
                self.param_entries[name] = sv

    def _load_results(self):
        self.tree.delete(*self.tree.get_children())
        if not self.conn:
            return
        self.data_rows = self.conn.execute("SELECT * FROM 测量结果 ORDER BY point, layer, result_index").fetchall()
        col_keys = self.tree["columns"]
        col_indices = [dict(RESULT_COLS).get(c) for c in col_keys]
        # Build index lookup from col key to RESULT_COLS index
        key_to_idx = {k: i for i, (k, _) in enumerate(RESULT_COLS)}
        for ri, row_data in enumerate(self.data_rows):
            vals = []
            for ck in col_keys:
                ci = key_to_idx.get(ck)
                if ci is None:
                    vals.append("")
                else:
                    v = row_data[ci] if ci < len(row_data) else ""
                    vals.append("" if v is None else str(v))
            tag = "normal"
            if self.anomaly_mask is not None and ri < len(self.anomaly_mask) and self.anomaly_mask[ri]:
                tag = "anomaly"
            self.tree.insert("", "end", iid=str(ri), values=vals, tags=(tag,))
        self.anomaly_mask = np.zeros(len(self.data_rows), dtype=bool)

    # ═══════════════════════════════════════════════════════
    #  Pseudo-section plot
    # ═══════════════════════════════════════════════════════
    def _draw_pseudo_section(self, highlight_idx=None):
        self.ax.clear()
        if not self.data_rows:
            self.canvas.draw()
            return

        xs, ys, ros = [], [], []
        valid_indices = []
        for ri, row in enumerate(self.data_rows):
            ro = row[14]
            if ro is not None and ro > 0:
                xs.append(row[2])
                ys.append(row[1])
                ros.append(ro)
                valid_indices.append(ri)
        self._valid_plot_indices = valid_indices

        if not xs:
            self.canvas.draw()
            return
        xs_arr = np.array(xs)
        ys_arr = np.array(ys)
        ros_arr = np.array(ros)

        triang = tri.Triangulation(xs_arr, ys_arr)
        vmin = np.percentile(ros_arr, 5)
        vmax = np.percentile(ros_arr, 95)
        levels = np.linspace(vmin, vmax, 20)
        tcf = self.ax.tricontourf(triang, ros_arr, levels=levels, cmap="jet", extend="both")
        self.sc = self.ax.scatter(xs_arr, ys_arr, c=ros_arr, s=18, edgecolors="k", linewidths=0.3, cmap="jet", vmin=vmin, vmax=vmax)

        if highlight_idx is not None and highlight_idx < len(self.data_rows):
            hl_row = self.data_rows[highlight_idx]
            hl_ro = hl_row[14]
            if hl_ro is not None and hl_ro > 0:
                self.ax.scatter([hl_row[2]], [hl_row[1]], s=120, edgecolors="cyan", linewidths=2.5, facecolors="none", zorder=10)

        self.ax.invert_yaxis()
        self.ax.set_xlabel("X (m)")
        self.ax.set_ylabel("Layer")
        self.ax.set_title("RO Pseudo-Section")
        self.fig.colorbar(tcf, ax=self.ax, label="RO", shrink=0.8)
        self.canvas.draw()

    # ═══════════════════════════════════════════════════════
    #  Bidirectional linking
    # ═══════════════════════════════════════════════════════
    def _on_table_select(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        self.highlight_idx = idx
        self._draw_pseudo_section(highlight_idx=idx)
        self._refresh_row_tags()

    def _on_plot_click(self, event):
        if event.inaxes != self.ax or not self.data_rows:
            return
        if not hasattr(self, "sc") or self.sc is None:
            return
        offsets = self.sc.get_offsets()
        if len(offsets) == 0:
            return
        dx = offsets[:, 0] - event.xdata
        dy = offsets[:, 1] - event.ydata
        dists = np.sqrt(dx**2 + dy**2)
        nearest = int(np.argmin(dists))
        valid_indices = getattr(self, "_valid_plot_indices", [])
        if nearest < len(valid_indices):
            real_idx = valid_indices[nearest]
            self.highlight_idx = real_idx
            iid = str(real_idx)
            self.tree.selection_set(iid)
            self.tree.see(iid)
            self._draw_pseudo_section(highlight_idx=real_idx)
            self._refresh_row_tags()

    def _refresh_row_tags(self):
        hl = self.highlight_idx
        for iid in self.tree.get_children():
            tags = list(self.tree.item(iid, "tags"))
            tags = [t for t in tags if t != "highlight"]
            if int(iid) == hl:
                tags.append("highlight")
            self.tree.item(iid, tags=tuple(tags))

    # ═══════════════════════════════════════════════════════
    #  Inline cell editing
    # ═══════════════════════════════════════════════════════
    def _on_cell_double_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self.tree.identify_column(event.x)
        iid = self.tree.identify_row(event.y)
        if not col or not iid:
            return
        col_idx = int(col.replace("#", "")) - 1
        col_keys = self.tree["columns"]
        if col_idx < 0 or col_idx >= len(col_keys):
            return
        col_name = col_keys[col_idx]
        if col_name == "M_Data":
            return
        old_val = self.tree.item(iid, "values")[col_idx]

        x, y, w, h = self.tree.bbox(iid, col)
        edit = tk.Entry(self.tree)
        edit.place(x=x, y=y, width=w, height=h)
        edit.insert(0, old_val)
        edit.focus_set()

        def commit_edit(e=None):
            new_val = edit.get()
            edit.destroy()
            if new_val == old_val:
                return
            vals = list(self.tree.item(iid, "values"))
            vals[col_idx] = new_val
            self.tree.item(iid, values=tuple(vals))
            row_idx = int(iid)
            rc_idx = None
            for i, (k, _) in enumerate(RESULT_COLS):
                if k == col_name:
                    rc_idx = i
                    break
            if rc_idx is None:
                return
            row_list = list(self.data_rows[row_idx])
            old_raw = row_list[rc_idx]
            if old_raw is None:
                row_list[rc_idx] = float(new_val) if "." in new_val else int(new_val)
            elif isinstance(old_raw, int):
                row_list[rc_idx] = int(new_val)
            elif isinstance(old_raw, float):
                row_list[rc_idx] = float(new_val)
            else:
                row_list[rc_idx] = new_val
            self.data_rows[row_idx] = tuple(row_list)
            self.conn.execute(
                "UPDATE 测量结果 SET [%s]=? WHERE rowid=(SELECT rowid FROM 测量结果 ORDER BY point, layer, result_index LIMIT 1 OFFSET ?)" % col_name,
                (row_list[rc_idx], row_idx),
            )
            self._status("Edited row %d %s: %s -> %s" % (row_idx + 1, col_name, old_val, new_val))
            if col_name in ("RO", "X", "Y", "layer"):
                self._draw_pseudo_section(highlight_idx=row_idx)

        edit.bind("<Return>", commit_edit)
        edit.bind("<FocusOut>", commit_edit)

    def _flush_table_edits(self):
        if not self.conn:
            return
        col_names = [c[0] for c in RESULT_COLS]
        for ri, row in enumerate(self.data_rows):
            sets = ", ".join("[%s]=?" % c for c in col_names)
            self.conn.execute(
                "UPDATE 测量结果 SET %s WHERE rowid=(SELECT rowid FROM 测量结果 ORDER BY point, layer, result_index LIMIT 1 OFFSET ?)" % sets,
                list(row) + [ri],
            )

    # ═══════════════════════════════════════════════════════
    #  Anomaly detection
    # ═══════════════════════════════════════════════════════
    def _detect_anomalies(self):
        if not self.data_rows:
            return
        try:
            vp_thresh = float(self.vp_thresh_var.get()) / 100.0
            ro_thresh = float(self.ro_thresh_var.get()) / 100.0
        except ValueError:
            messagebox.showerror("Error", "Thresholds must be numbers")
            return

        mask = np.zeros(len(self.data_rows), dtype=bool)
        for ri, row in enumerate(self.data_rows):
            vp_err = row[10]
            vp = row[9]
            if vp_err is not None and vp is not None and vp != 0:
                if abs(vp_err / vp) > vp_thresh:
                    mask[ri] = True

        ro_vals = np.array([r[14] if r[14] is not None else np.nan for r in self.data_rows], dtype=float)
        for ri in range(1, len(ro_vals)):
            if np.isnan(ro_vals[ri]) or np.isnan(ro_vals[ri - 1]) or ro_vals[ri - 1] == 0:
                continue
            change = abs(ro_vals[ri] - ro_vals[ri - 1]) / abs(ro_vals[ri - 1])
            if change > ro_thresh:
                mask[ri] = True

        self.anomaly_mask = mask
        for ri in range(len(self.data_rows)):
            iid = str(ri)
            if not self.tree.exists(iid):
                continue
            tags = list(self.tree.item(iid, "tags"))
            tags = [t for t in tags if t not in ("anomaly", "normal")]
            tags.append("anomaly" if mask[ri] else "normal")
            self.tree.item(iid, tags=tuple(tags))

        count = int(mask.sum())
        self._draw_pseudo_section()
        self._status("Anomaly detection done — %d anomalies found (%d rows total)" % (count, len(mask)))
        if count > 0:
            messagebox.showinfo("Result", "Found %d anomaly points.\nMarked in red in the table.\nUse 'Delete Marked' to remove." % count)

    def _clear_anomalies(self):
        self.anomaly_mask = np.zeros(len(self.data_rows), dtype=bool)
        for ri in range(len(self.data_rows)):
            iid = str(ri)
            if self.tree.exists(iid):
                tags = list(self.tree.item(iid, "tags"))
                tags = [t for t in tags if t not in ("anomaly", "normal")]
                tags.append("normal")
                self.tree.item(iid, tags=tuple(tags))
        self._draw_pseudo_section()
        self._status("Anomaly marks cleared")

    def _batch_delete_anomalies(self):
        if self.anomaly_mask is None or not self.anomaly_mask.any():
            messagebox.showinfo("Info", "No anomaly rows to delete")
            return
        count = int(self.anomaly_mask.sum())
        if not messagebox.askyesno("Confirm", "Delete %d anomaly rows? This cannot be undone." % count):
            return
        to_delete = sorted([i for i, m in enumerate(self.anomaly_mask) if m], reverse=True)
        for ri in to_delete:
            self.conn.execute(
                "DELETE FROM 测量结果 WHERE rowid=(SELECT rowid FROM 测量结果 ORDER BY point, layer, result_index LIMIT 1 OFFSET ?)",
                (ri,),
            )
        self.conn.commit()
        self._load_results()
        self._draw_pseudo_section()
        self._status("Deleted %d anomaly rows" % count)

    # ═══════════════════════════════════════════════════════
    #  Global smoothing
    # ═══════════════════════════════════════════════════════
    def _smooth_data(self):
        if not self.data_rows:
            return
        try:
            win = int(self.smooth_win_var.get())
            if win < 3 or win % 2 == 0:
                messagebox.showerror("Error", "Window size must be odd and >= 3")
                return
        except ValueError:
            messagebox.showerror("Error", "Window size must be an integer")
            return

        col_name = self.smooth_col_var.get()
        rc_idx = None
        for i, (k, _) in enumerate(RESULT_COLS):
            if k == col_name:
                rc_idx = i
                break
        if rc_idx is None:
            return

        method = self.smooth_method_var.get()
        vals = np.array([r[rc_idx] if r[rc_idx] is not None else np.nan for r in self.data_rows], dtype=float)

        if method == "median":
            from scipy.ndimage import median_filter
            smoothed = median_filter(vals, size=win)
        elif method == "mean":
            kernel = np.ones(win) / win
            filled = np.nan_to_num(vals, nan=0.0)
            smoothed = np.convolve(filled, kernel, mode="same")
            smoothed[np.isnan(vals)] = np.nan
        elif method == "gaussian":
            from scipy.ndimage import gaussian_filter1d
            filled = np.nan_to_num(vals, nan=0.0)
            smoothed = gaussian_filter1d(filled, sigma=win / 3.0)
            smoothed[np.isnan(vals)] = np.nan

        for ri in range(len(self.data_rows)):
            if np.isnan(vals[ri]):
                continue
            row_list = list(self.data_rows[ri])
            row_list[rc_idx] = float(smoothed[ri])
            self.data_rows[ri] = tuple(row_list)

        self._load_results()
        self._draw_pseudo_section()
        self._status("Smoothed %s column with %s (window=%d)" % (col_name, method, win))


if __name__ == "__main__":
    app = CYEEditor()
    app.mainloop()
'''

with open(OUT, "w", encoding="utf-8") as f:
    f.write(CODE)
print("main.py written OK,", len(CODE), "chars")
