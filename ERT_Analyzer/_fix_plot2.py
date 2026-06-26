import os
path = os.path.join(os.path.dirname(__file__), "plot_manager.py")
with open(path, "r", encoding="utf-8") as f:
    c = f.read()
# Fix the broken line - replace literal backslash-r-backslash-n with actual newline
c = c.replace(r"shrink=0.8)`r`n    editor.fig.subplots_adjust", "shrink=0.8)\n    editor.fig.subplots_adjust")
# Clean up any other broken escapes
lines = c.split("\n")
new_lines = []
for line in lines:
    if "shrink=0.8)" in line:
        new_lines.append("    cbar = editor.fig.colorbar(pc, ax=editor.ax, label=cbar_label, shrink=0.8)")
        new_lines.append("    editor.fig.subplots_adjust(left=0.06, right=0.90, top=0.97, bottom=0.06)")
    else:
        new_lines.append(line)
c = "\n".join(new_lines)
with open(path, "w", encoding="utf-8") as f:
    f.write(c)
print("Fixed")
