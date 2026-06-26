import os
path = os.path.join(os.path.dirname(__file__), "plot_manager.py")
with open(path, "r", encoding="utf-8") as f:
    c = f.read()
c = c.replace("if old_xlim:", "if old_xlim is not None:")
c = c.replace(
    "        editor.ax.set_ylim(old_ylim)",
    "        editor.ax.set_ylim(old_ylim)\n        editor.ax.autoscale(False)"
)
with open(path, "w", encoding="utf-8") as f:
    f.write(c)
print("Patched OK")
