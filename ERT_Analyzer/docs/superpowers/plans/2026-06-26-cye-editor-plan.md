# ERT .cye Data Editor Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans. Checkbox ([ ]) syntax.

**Goal:** Build single-file desktop GUI (main.py) for viewing/editing .cye files.

**Architecture:** tkinter + matplotlib. Class CYEEditor(tk.Tk). Menu bar, collapsible left panel, center PanedWindow (table + plot), right toolbar, status bar.

**Tech:** Python 3.14.6, tkinter/ttk, matplotlib 3.11.0, numpy 2.5.0, scipy 1.18.0

**Run:** D:\Python314\python.exe E:\ERT_Analyzer\main.py

**Single file:** E:\ERT_Analyzer\main.py (all tasks modify this file)

---

### Task 1: Imports + app skeleton + full layout grid

- [ ] Write top-level layout: menu bar placeholder, project info bar, left panel frame with fold button, center PanedWindow with table + plot frames, right toolbar frame, status bar.

Columnconfigure: col0 weight 0, col1 weight 1, col2 weight 0. Rowconfigure row1 weight 1.

Left panel default width 250, foldable to 30. Right toolbar width 220.

Key instance variables: db_path, conn, data_rows, anomaly_mask, highlight_idx, param_entries, sc (scatter), modified, _undo_stack, _redo_stack.

Key collections: COL_INDICES (name->index map), _show_cols (14 visible columns), PARAM_LABELS (25 parameter labels), _all_null_cols, _valid_plot_indices.

### Task 2: Database connect + load params + load table

- [ ] Implement _connect_db: sqlite3.connect, call _load_params, _load_table, _draw_pseudo_section, clear undo/redo, set modified=False.
- [ ] Implement _load_params: fetch 参数设置 row, create read-only Entry per field.
- [ ] Implement _load_table: fetch 测量结果 ORDER BY point, layer. Find all-NULL columns. Populate Treeview with 14 visible columns. Initialize anomaly_mask.
- [ ] Implement open_file: filedialog.askopenfilename, call _connect_db.
- [ ] Implement _update_recent / _load_recent / _rebuild_recent_menu: store last 5 paths in .recent.json.

### Task 3: Pseudo-section plot

- [ ] Implement _draw_pseudo_section(highlight_idx=None): square blocks (1.0x1.0) at (X, layer), color=RO. PatchCollection + scatter overlay.
- [ ] Log scale: if self._log_var.get(), use log10(RO) for color only.
- [ ] Colormap: self._cmap_var.get() (jet/viridis/RdBu).
- [ ] Highlight: cyan outlined circle on selected point.
- [ ] Y-axis inverted. Colorbar with label.
- [ ] Implement _redraw_plot: calls _draw_pseudo_section with current highlight_idx.

### Task 4: Bidirectional linking + hover tooltip + zoom

- [ ] _on_table_select: get iid, set highlight_idx, redraw plot with highlight, refresh row tags.
- [ ] _on_plot_click: nearest-point search via scatter offsets, map to data_rows index, select+see tree item, redraw.
- [ ] _on_plot_hover: motion_notify_event. Show RO/X/layer in fig.text tooltip. Clear when out of axes.
- [ ] _on_plot_scroll: Ctrl states not needed (matplotlib only fires scroll in axes). Scale xlim/ylim by 1.1 or 0.9.
- [ ] _refresh_row_tags: remove "highlight" from all, add to self.highlight_idx row.

### Task 5: Cell editing + column sorting + undo/redo

- [ ] _on_cell_double_click: identify cell, create Entry overlay, commit on Return/FocusOut. Update data_rows + set modified. Push to _undo_stack.
- [ ] _sort_column: sort data_rows by column index, reverse toggle. Call _load_table_from_rows.
- [ ] _load_table_from_rows: repopulate Treeview from data_rows (no DB fetch).
- [ ] undo/redo: handle "edit" action type. Restore old value in data_rows, reload table.

### Task 6: Anomaly detection + interpolation

- [ ] _detect_anomalies: RO value range (min-max) OR RO jump (adjacent % change). Mark rows red in table.
- [ ] _clear_anomalies: reset mask, clear red tags.
- [ ] _interpolate_anomalies: 4 methods via dropdown. Linear: np.interp. Nearest: argmin distance. Cubic Spline: scipy.interpolate.CubicSpline. Polynomial: np.polyfit(3). Push to undo stack, reload.

### Task 7: Smoothing

- [ ] _smooth_data: Gaussian filter via scipy.ndimage.gaussian_filter1d. Window odd >=3, sigma auto=window/3. RO column only. NaN-preserving. Push to undo stack.

### Task 8: Search/Filter

- [ ] _filter_data: tree.detach rows not matching column/operator/value.
- [ ] _clear_filter: tree.reattach all rows.

### Task 9: File save, save-as, unsaved prompt

- [ ] save_file: _flush_to_db then conn.commit().
- [ ] save_as_file: copy original .cye, commit to new path.
- [ ] _flush_to_db: DELETE all from 测量结果, INSERT from data_rows, update last_update_time in project_info.
- [ ] _on_close: if modified, ask yes/no save.

### Task 10: Undo/redo for smooth + interpolate

- [ ] Extend undo/redo to handle "smooth" (restore old RO array) and "interp" (restore old values at anomaly indices) action types.

### Task 11: Final verification

- [ ] Open ZWE07.cye. Test: sort, edit, undo, redo, detect anomalies, interpolate (each method), smooth, search/filter, save, save-as, close prompt, colormap switch, log scale, zoom, hover tooltip, bidirectional click, fold panel, recent files.

All tasks modify E:\ERT_Analyzer\main.py.
