"""Database operations for the CYE Editor."""
import datetime
import sqlite3
import os
import tkinter as tk
from tkinter import ttk
import numpy as np

from constants import COL_INDICES, SHOW_COLS, PARAM_LABELS
from plot_manager import draw_pseudo_section


def connect_db(editor, path):
    if editor.conn:
        editor.conn.close()
        editor.conn = None
    editor.db_path = path
    editor.conn = sqlite3.connect(path)
    editor.title(f"ERT .cye Editor - {os.path.basename(path)}")
    load_params(editor)
    load_table(editor)
    draw_pseudo_section(editor, highlight_idx=None)
    editor.modified = False
    editor._undo_stack.clear()
    editor._redo_stack.clear()
    editor._status(f"Opened: {path}")

    # Update project info bar
    try:
        proj = editor.conn.execute("SELECT * FROM project_info").fetchone()
        if proj:
            info = editor.conn.execute("PRAGMA table_info(project_info)").fetchall()
            proj_dict = {ci[1]: proj[ci[0]] for ci in info}
            name = proj_dict.get("project_name", "")
            editor.project_label.config(text=name if name else "No project loaded")
            update_time = proj_dict.get("last_update_time", "")
            editor.update_label.config(text=update_time if update_time else "")
    except Exception:
        editor.project_label.config(text="No project loaded")
        editor.update_label.config(text="")


def load_params(editor):
    for child in editor.param_inner.winfo_children():
        child.destroy()
    if not editor.conn:
        return
    row = editor.conn.execute('SELECT * FROM "参数设置"').fetchone()
    if not row:
        return
    info = editor.conn.execute('PRAGMA table_info("参数设置")').fetchall()
    display_map = dict(PARAM_LABELS)
    editor.param_entries.clear()
    for ci in info:
        col_name = ci[1]
        col_idx = ci[0]
        display_name = display_map.get(col_name, col_name)
        row_frame = ttk.Frame(editor.param_inner)
        row_frame.pack(fill="x", padx=4, pady=1)
        ttk.Label(row_frame, text=display_name, width=12, anchor="e").pack(side="left")
        sv = tk.StringVar(value=str(row[col_idx]) if row[col_idx] is not None else "")
        entry = ttk.Entry(row_frame, width=14, textvariable=sv, state="readonly")
        entry.pack(side="left", padx=(2, 0))
        editor.param_entries[col_name] = sv
    editor.left_canvas.update_idletasks()
    editor.update_idletasks()
    editor.left_canvas.configure(scrollregion=editor.left_canvas.bbox("all"))
    editor.left_canvas.itemconfig(editor.left_canvas_window, width=editor.left_canvas.winfo_width())


def load_table(editor):
    for item in editor.tree.get_children():
        editor.tree.delete(item)
    if not editor.conn:
        return
    editor.data_rows = editor.conn.execute(
        'SELECT * FROM "测量结果" ORDER BY point, layer'
    ).fetchall()
    editor._all_null_cols.clear()
    for key, idx in COL_INDICES.items():
        if key == "M_Data":
            continue
        if all(row[idx] is None for row in editor.data_rows):
            editor._all_null_cols.add(key)
    editor.anomaly_mask = np.zeros(len(editor.data_rows), dtype=bool)
    editor._sort_col = None
    editor._sort_reverse = False
    load_table_from_rows(editor)


def load_table_from_rows(editor):
    for item in editor.tree.get_children():
        editor.tree.delete(item)
    if not editor.data_rows:
        return
    for ri, row in enumerate(editor.data_rows):
        values = []
        for col_key in SHOW_COLS:
            idx = COL_INDICES[col_key]
            val = row[idx]
            values.append("" if val is None else str(val))
        tag = "anomaly" if (editor.anomaly_mask is not None
                            and ri < len(editor.anomaly_mask)
                            and editor.anomaly_mask[ri]) else "normal"
        editor.tree.insert("", "end", iid=str(ri), values=values, tags=(tag,))
    editor.tree.update()


def flush_to_db(editor):
    if not editor.conn:
        return
    cur = editor.conn.cursor()
    cur.execute('DELETE FROM "测量结果"')
    cols = [c[1] for c in cur.execute('PRAGMA table_info("测量结果")').fetchall()]
    ph = ",".join(["?"] * len(cols))
    editor.conn.executemany(
        f'INSERT INTO "测量结果" VALUES ({ph})', editor.data_rows
    )
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    editor.conn.execute(
        "UPDATE project_info SET last_update_time=?", (now,)
    )
    editor.conn.execute(
        "UPDATE sqlite_sequence SET seq=? WHERE name='测量结果'",
        (len(editor.data_rows),),
    )
