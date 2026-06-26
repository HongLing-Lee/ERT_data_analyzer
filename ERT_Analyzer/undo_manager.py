"""Undo/redo operations for the CYE Editor."""

import numpy as np

def undo(editor, event=None):
    if not editor._undo_stack:
        return
    act = editor._undo_stack.pop()
    atype = act[0]
    if atype == "edit":
        _, ri, ci, old_val, new_val = act
        rl = list(editor.data_rows[ri]); rl[ci] = old_val
        editor.data_rows[ri] = tuple(rl)
        editor._redo_stack.append(("edit", ri, ci, new_val, old_val))
    elif atype == "smooth":
        old_arr, new_arr = act[1], act[2]
        for ri in range(len(editor.data_rows)):
            if not np.isnan(old_arr[ri]):
                rl = list(editor.data_rows[ri]); rl[14] = float(old_arr[ri])
                editor.data_rows[ri] = tuple(rl)
        editor._redo_stack.append(act)
    elif atype == "interp":
        indices, old_vals, new_vals = act[1], act[2], act[3]
        for ai, ov in zip(indices, old_vals):
            rl = list(editor.data_rows[ai]); rl[14] = float(ov)
            editor.data_rows[ai] = tuple(rl)
        editor._redo_stack.append(act)
    editor._load_table_from_rows()
    editor._draw_pseudo_section()
    editor.modified = True


def redo(editor, event=None):
    if not editor._redo_stack:
        return
    act = editor._redo_stack.pop()
    atype = act[0]
    if atype == "edit":
        _, ri, ci, old_val, new_val = act
        rl = list(editor.data_rows[ri]); rl[ci] = new_val
        editor.data_rows[ri] = tuple(rl)
        editor._undo_stack.append(("edit", ri, ci, old_val, new_val))
    elif atype == "smooth":
        old_arr, new_arr = act[1], act[2]
        for ri in range(len(editor.data_rows)):
            if not np.isnan(new_arr[ri]):
                rl = list(editor.data_rows[ri]); rl[14] = float(new_arr[ri])
                editor.data_rows[ri] = tuple(rl)
        editor._undo_stack.append(act)
    elif atype == "interp":
        indices, old_vals, new_vals = act[1], act[2], act[3]
        for ai, nv in zip(indices, new_vals):
            rl = list(editor.data_rows[ai]); rl[14] = float(nv)
            editor.data_rows[ai] = tuple(rl)
        editor._undo_stack.append(act)
    editor._load_table_from_rows()
    editor._draw_pseudo_section()
    editor.modified = True