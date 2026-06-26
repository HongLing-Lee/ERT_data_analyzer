"""Event handlers for table and plot interaction."""
import tkinter as tk
import numpy as np
from constants import COL_INDICES, SHOW_COLS
import plot_manager

def on_table_select(editor, event=None):
    selection = editor.tree.selection()
    if not selection:
        return
    iid = selection[0]
    editor.highlight_idx = int(iid)
    plot_manager.update_highlight(editor, editor.highlight_idx)
    refresh_row_tags(editor)

def on_plot_click(editor, event=None):
    if event.inaxes != editor.ax:
        return
    if not editor.data_rows:
        return
    if editor.sc is None:
        return
    offsets = editor.sc.get_offsets()
    if len(offsets) == 0:
        return
    if event.xdata is None or event.ydata is None:
        return
    click_xy = np.array([event.xdata, event.ydata])
    distances = np.sqrt(np.sum((offsets - click_xy) ** 2, axis=1))
    nearest = np.argmin(distances)
    if nearest < len(editor._valid_plot_indices):
        editor.highlight_idx = editor._valid_plot_indices[nearest]
        iid = str(editor.highlight_idx)
        editor.tree.selection_set(iid)
        editor.tree.see(iid)
        plot_manager.update_highlight(editor, editor.highlight_idx)
        refresh_row_tags(editor)

def on_cell_double_click(editor, event=None):
    region = editor.tree.identify_region(event.x, event.y)
    if region != "cell":
        return
    col_ident = editor.tree.identify_column(event.x)
    iid = editor.tree.identify_row(event.y)
    if not iid or not col_ident:
        return
    col_display_idx = int(col_ident[1:]) - 1
    if col_display_idx < 0 or col_display_idx >= len(SHOW_COLS):
        return
    col_key = SHOW_COLS[col_display_idx]
    if col_key == "M_Data":
        return
    col_db_index = COL_INDICES[col_key]
    row_idx = int(iid)
    if row_idx >= len(editor.data_rows):
        return
    old_val = editor.data_rows[row_idx][col_db_index]
    old_raw = old_val
    bbox = editor.tree.bbox(iid, column=col_ident)
    if not bbox:
        return
    x, y, w, h = bbox
    entry = tk.Entry(editor.tree, justify="center")
    entry.place(x=x, y=y, width=w, height=h)
    entry.insert(0, "" if old_val is None else str(old_val))
    entry.select_range(0, "end")
    entry.focus_set()
    committed = False
    def commit_edit():
        nonlocal committed
        if committed:
            return
        committed = True
        new_str = entry.get().strip()
        entry.destroy()
        if new_str == "":
            new_val = None
        elif isinstance(old_val, int):
            try:
                new_val = int(new_str)
            except ValueError:
                return
        elif isinstance(old_val, float):
            try:
                new_val = float(new_str)
            except ValueError:
                return
        elif old_val is None:
            try:
                new_val = float(new_str)
                if new_val == int(new_val):
                    new_val = int(new_val)
            except ValueError:
                return
        else:
            new_val = new_str
        if new_val == old_val:
            return
        row_list = list(editor.data_rows[row_idx])
        row_list[col_db_index] = new_val
        editor.data_rows[row_idx] = tuple(row_list)
        editor._undo_stack.append(("edit", row_idx, col_db_index, old_raw, new_val))
        editor._redo_stack.clear()
        editor.modified = True
        refresh_row_tags(editor)
        refresh_row_tags(editor)
        editor._load_table_from_rows()
        if col_key == "RO":
            plot_manager.update_block(editor, row_idx, col_key, new_val)
            plot_manager.update_highlight(editor, editor.highlight_idx)
        elif col_key in ("X", "Y", "layer"):
            editor._redraw_plot()
    def cancel_edit():
        entry.destroy()
    entry.bind("<Return>", lambda e: commit_edit())
    entry.bind("<FocusOut>", lambda e: commit_edit())
    entry.bind("<Escape>", lambda e: cancel_edit())

def sort_column(editor, col):
    if not editor.data_rows:
        return
    if col not in COL_INDICES:
        return
    col_idx = COL_INDICES[col]
    if editor._sort_col == col:
        editor._sort_reverse = not editor._sort_reverse
    else:
        editor._sort_col = col
        editor._sort_reverse = False
    reverse = editor._sort_reverse
    def sort_key(row):
        val = row[col_idx]
        if val is None:
            return (0, 0)
        return (1, val)
    editor.data_rows.sort(key=sort_key, reverse=reverse)
    for display_col in SHOW_COLS:
        if display_col == col:
            arrow = " ▼" if editor._sort_reverse else " ▲"
            editor.tree.heading(display_col, text=display_col + arrow,
                                command=lambda c=display_col: sort_column(editor, c))
        else:
            editor.tree.heading(display_col, text=display_col,
                                command=lambda c=display_col: sort_column(editor, c))
    editor._load_table_from_rows()

def refresh_row_tags(editor):
    for child in editor.tree.get_children():
        tags = list(editor.tree.item(child, "tags"))
        if "highlight" in tags:
            tags.remove("highlight")
        if editor.highlight_idx is not None and child == str(editor.highlight_idx):
            tags.append("highlight")
        editor.tree.item(child, tags=tuple(tags))
