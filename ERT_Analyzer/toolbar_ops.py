"""Toolbar operations for the CYE Editor."""
import numpy as np
from tkinter import messagebox
from constants import COL_INDICES, SHOW_COLS


def detect_anomalies(editor):
    if not editor.data_rows:
        return
    try:
        jump_pct = float(editor.anom_jump_entry.get()) / 100.0
        ro_min = float(editor.anom_min_entry.get())
        ro_max = float(editor.anom_max_entry.get())
    except ValueError:
        messagebox.showerror("Error", "Thresholds must be valid numbers")
        return
    n = len(editor.data_rows)
    mask = np.zeros(n, dtype=bool)
    ro_idx = COL_INDICES["RO"]
    ro_vals = np.array([r[ro_idx] if r[ro_idx] is not None else np.nan for r in editor.data_rows], dtype=float)
    mask |= (ro_vals < ro_min) | (ro_vals > ro_max)
    for ri in range(1, n):
        if np.isnan(ro_vals[ri]) or np.isnan(ro_vals[ri - 1]) or ro_vals[ri - 1] == 0:
            continue
        change = abs(ro_vals[ri] - ro_vals[ri - 1]) / abs(ro_vals[ri - 1])
        if change > jump_pct:
            mask[ri] = True
    editor.anomaly_mask = mask
    for ri in range(n):
        iid = str(ri)
        if not editor.tree.exists(iid):
            continue
        tags = list(editor.tree.item(iid, "tags"))
        tags = [t for t in tags if t not in ("anomaly", "normal")]
        tags.append("anomaly" if mask[ri] else "normal")
        editor.tree.item(iid, tags=tuple(tags))
    count = int(mask.sum())
    editor._draw_pseudo_section()
    editor._status("Anomaly detection: %d anomalies found (%d rows total)" % (count, n))


def clear_anomalies(editor):
    if not editor.data_rows:
        return
    editor.anomaly_mask = np.zeros(len(editor.data_rows), dtype=bool)
    for ri in range(len(editor.data_rows)):
        iid = str(ri)
        if editor.tree.exists(iid):
            tags = list(editor.tree.item(iid, "tags"))
            tags = [t for t in tags if t not in ("anomaly", "normal")]
            tags.append("normal")
            editor.tree.item(iid, tags=tuple(tags))
    editor._draw_pseudo_section()
    editor._status("Anomaly marks cleared")


def interpolate_anomalies(editor):
    if not editor.data_rows:
        return
    if editor.anomaly_mask is None or not editor.anomaly_mask.any():
        messagebox.showinfo("Info", "No anomalies marked for interpolation.")
        return
    method = editor.interp_method.get()
    count = int(editor.anomaly_mask.sum())
    if not messagebox.askyesno("Confirm", "Replace %d anomaly values via %s?" % (count, method)):
        return
    n = len(editor.data_rows)
    ro_idx = COL_INDICES["RO"]
    ro_vals = np.array([r[ro_idx] if r[ro_idx] is not None else np.nan for r in editor.data_rows], dtype=float)
    valid_mask = ~editor.anomaly_mask & ~np.isnan(ro_vals) & (~np.isnan(ro_vals))
    anomal_mask = editor.anomaly_mask & ~np.isnan(ro_vals) & (~np.isnan(ro_vals))
    valid_idx = np.where(valid_mask)[0]
    anomal_idx = np.where(anomal_mask)[0]
    if len(valid_idx) == 0:
        messagebox.showerror("Error", "No valid RO values available for interpolation")
        return
    if method == "Linear":
        if len(valid_idx) < 2:
            messagebox.showerror("Error", "Need at least 2 valid points for linear interpolation")
            return
        new_vals = np.interp(anomal_idx.astype(float), valid_idx.astype(float), ro_vals[valid_idx])
    elif method == "Nearest":
        new_vals = np.zeros(len(anomal_idx))
        for ii, ai in enumerate(anomal_idx):
            dists = np.abs(valid_idx.astype(float) - float(ai))
            new_vals[ii] = ro_vals[valid_idx[np.argmin(dists)]]
    elif method == "Cubic Spline":
        if len(valid_idx) < 4:
            messagebox.showerror("Error", "Need at least 4 valid points for cubic spline interpolation")
            return
        try:
            from scipy.interpolate import CubicSpline
            cs = CubicSpline(valid_idx.astype(float), ro_vals[valid_idx])
            new_vals = cs(anomal_idx.astype(float))
        except Exception as e:
            messagebox.showerror("Error", "Cubic spline failed: %s" % str(e))
            return
    else:
        if len(valid_idx) < 4:
            messagebox.showerror("Error", "Need at least 4 valid points for polynomial interpolation")
            return
        try:
            coeff = np.polyfit(valid_idx.astype(float), ro_vals[valid_idx], 3)
            new_vals = np.polyval(coeff, anomal_idx.astype(float))
        except Exception as e:
            messagebox.showerror("Error", "Polynomial fit failed: %s" % str(e))
            return
    editor._undo_stack.append(("interp", anomal_idx.copy(), ro_vals[anomal_idx].copy(), new_vals.copy()))
    editor._redo_stack.clear()
    for ii, ai in enumerate(anomal_idx):
        row = list(editor.data_rows[ai])
        row[ro_idx] = float(new_vals[ii])
        editor.data_rows[ai] = tuple(row)
        iid = str(ai)
        if editor.tree.exists(iid):
            vals = list(editor.tree.item(iid, "values"))
            vals_idx = SHOW_COLS.index("RO")
            vals[vals_idx] = str(round(new_vals[ii], 2))
            editor.tree.item(iid, values=tuple(vals))
    editor.modified = True
    editor.anomaly_mask = np.zeros(n, dtype=bool)
    editor.update_idletasks()
    editor._draw_pseudo_section()
    editor._status("Interpolated %d anomaly points using %s" % (len(anomal_idx), method))


def smooth_data(editor):
    if not editor.data_rows: return
    try:
        win = int(editor._smooth_win_var.get())
        if win < 3 or win % 2 == 0:
            messagebox.showerror("Error", "Window must be odd and >= 3"); return
    except: messagebox.showerror("Error","Window must be an integer"); return
    sig_str = editor._smooth_sigma_var.get().strip()
    sigma = float(sig_str) if sig_str else win / 3.0
    from scipy.ndimage import gaussian_filter1d
    ro_vals = np.array([r[14] if r[14] is not None else np.nan for r in editor.data_rows], dtype=float)
    nan_mask = np.isnan(ro_vals)
    filled = np.nan_to_num(ro_vals, nan=0.0)
    smoothed = gaussian_filter1d(filled, sigma=sigma)
    smoothed[nan_mask] = np.nan
    editor._undo_stack.append(("smooth", ro_vals.copy(), smoothed.copy()))
    editor._redo_stack.clear()
    for ri in range(len(editor.data_rows)):
        if not nan_mask[ri]:
            rl = list(editor.data_rows[ri]); rl[14] = float(smoothed[ri])
            editor.data_rows[ri] = tuple(rl)
    editor.modified = True
    editor._load_table_from_rows()
    editor._draw_pseudo_section()
    editor._status("Gaussian smoothed (win=%d, sigma=%.2f)" % (win, sigma))


def filter_data(editor):
    if not editor.data_rows: return
    col = editor._search_col_var.get()
    op = editor._search_op_var.get()
    try:
        val = float(editor._search_val_var.get())
    except ValueError:
        messagebox.showerror("Error", "Invalid filter value")
        return
    ci = COL_INDICES.get(col)
    if ci is None: return
    for ri, r in enumerate(editor.data_rows):
        rv = r[ci] if r[ci] is not None else 0
        vis = True
        if op == ">": vis = rv > val
        elif op == "<": vis = rv < val
        elif op == "=": vis = rv == val
        elif op == ">=": vis = rv >= val
        elif op == "<=": vis = rv <= val
        iid = str(ri)
        if editor.tree.exists(iid):
            if vis: editor.tree.reattach(iid, "", 0)
            else: editor.tree.detach(iid)

def clear_filter(editor):
    for iid in editor.tree.get_children(""):
        editor.tree.reattach(iid, "", 0)
