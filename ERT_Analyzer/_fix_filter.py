import os
path = os.path.join(os.path.dirname(__file__), "toolbar_ops.py")
with open(path, "r", encoding="utf-8") as f:
    c = f.read()

old = 'def clear_filter(editor):\n    for iid in editor.tree.get_children(""):\n        editor.tree.reattach(iid, "", 0)\n    for iid in editor.tree.get_children(""):\n        editor.tree.reattach(iid, "", 0)'

new = 'def clear_filter(editor):\n    for ri in range(len(editor.data_rows)):\n        iid = str(ri)\n        if editor.tree.exists(iid):\n            editor.tree.reattach(iid, "", 0)'

c = c.replace(old, new)
with open(path, "w", encoding="utf-8") as f:
    f.write(c)
print("Fixed clear_filter")
