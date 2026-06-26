import os, re
path = os.path.join(os.path.dirname(__file__), "plot_manager.py")
with open(path, "r", encoding="utf-8") as f:
    src = f.read()

# Fix 1: add import for Rectangle at top of draw_pseudo_section
# Rectangle is already imported at top, so it's available

# Fix 2: update_highlight - replace scatter with Rectangle + add_patch
# In update_highlight function, find and replace the ax.scatter block
old_scatter = """            editor._highlight_artist = editor.ax.scatter(
                [row[2]], [row[1]],
                s=120, edgecolors="cyan", linewidths=2.5,
                facecolors="none", zorder=10,
            )"""
new_rect = """            bx, bl = row[2], row[1]
            editor._highlight_artist = Rectangle((bx - 0.5, bl - 0.5), 1.0, 1.0,
                facecolor="none", edgecolor="cyan", linewidth=3, zorder=10)
            editor.ax.add_patch(editor._highlight_artist)"""
src = src.replace(old_scatter, new_rect)

with open(path, "w", encoding="utf-8") as f:
    f.write(src)
print("Highlight fix applied")
