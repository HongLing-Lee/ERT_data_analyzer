import os
path = os.path.join(os.path.dirname(__file__), "interaction.py")
with open(path, "r", encoding="utf-8") as f:
    c = f.read()
# Remove all mangled escape sequences
c = c.replace("`r`n", "\n")
# Add refresh_row_tags after editor.modified = True in cell double-click handler
c = c.replace("editor.modified = True", "editor.modified = True\n        refresh_row_tags(editor)")
with open(path, "w", encoding="utf-8") as f:
    f.write(c)
print("Fixed interaction.py")
