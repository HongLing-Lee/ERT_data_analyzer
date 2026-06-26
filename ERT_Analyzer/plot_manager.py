"""Plot operations for the CYE Editor."""
import numpy as np
import matplotlib.cm
from matplotlib.patches import Rectangle
from matplotlib.collections import PatchCollection
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.colors import Normalize


def draw_pseudo_section(editor, highlight_idx=None):
    for other_ax in list(editor.fig.axes):
        if other_ax is not editor.ax:
            editor.fig.delaxes(other_ax)

    # Recreate canvas widget to eliminate rendering artifacts
    editor.canvas.get_tk_widget().destroy()
    editor.fig.clf()
    editor.ax = editor.fig.add_subplot(111)
    editor.canvas = FigureCanvasTkAgg(editor.fig, master=editor.plot_frame)
    editor.canvas.get_tk_widget().pack(fill='both', expand=True)
    editor.canvas.mpl_connect('button_press_event', editor._on_plot_click)
    editor.canvas.mpl_connect('motion_notify_event', editor._on_plot_hover)
    editor.canvas.mpl_connect('scroll_event', editor._on_plot_scroll)
    editor._highlight_artist = None

    # DEBUG: log RO for first row
    with open(r'E:\\ERT_Analyzer\\_debug.txt','a') as f:
        f.write(f'RO[0]={editor.data_rows[0][14]} rows={len(editor.data_rows)}\\n')
    if not editor.data_rows:
        editor.canvas.draw()
        return

    ro_vals = []
    xs = []
    layers = []
    editor._valid_plot_indices = []

    for ri, row in enumerate(editor.data_rows):
        ro = row[14]
        if ro is not None:
            ro_vals.append(ro)
            xs.append(row[2])
            layers.append(row[1])
            editor._valid_plot_indices.append(ri)

    if not ro_vals:
        editor.canvas.draw()
        return

    ro_vals = np.array(ro_vals, dtype=float)
    xs = np.array(xs, dtype=float)
    layers = np.array(layers, dtype=float)

    use_log = editor.log_var.get()
    if use_log:
        pos_mask = ro_vals > 0
        color_data = np.where(pos_mask, np.log10(ro_vals), np.log10(0.00001))
        cbar_label = ""
    else:
        color_data = ro_vals
        cbar_label = ""

    vmin = np.percentile(color_data, 2)
    vmax = np.percentile(color_data, 98)

    cmap = matplotlib.colormaps[editor.cmap_var.get()]
    norm = Normalize(vmin=vmin, vmax=vmax)

    patches = []
    for x, layer in zip(xs, layers):
        patches.append(Rectangle((x - 0.5, layer - 0.5), 1.0, 1.0))

    pc = PatchCollection(patches, cmap=cmap, norm=norm, edgecolor='none', linewidth=0)
    pc.set_array(color_data)
    editor.ax.add_collection(pc)
    editor.pc = pc
    editor._color_data = color_data
    editor._patch_idx_map = {ri: pi for pi, ri in enumerate(editor._valid_plot_indices)}

    editor.sc = editor.ax.scatter(
        xs, layers, c=color_data,
        s=1, edgecolors="none", zorder=5, alpha=0)
    # Highlight
    # Highlight
    if editor.highlight_idx is not None and 0 <= editor.highlight_idx < len(editor.data_rows):
        hr = editor.data_rows[editor.highlight_idx]
        if hr[14] is not None:
            editor.ax.scatter([hr[2]], [hr[1]], s=160, edgecolors=white, linewidths=2, facecolors=none, zorder=10)
            pass
        editor._highlight_artist = None

    if (highlight_idx is not None
            and 0 <= highlight_idx < len(editor.data_rows)):
        row = editor.data_rows[highlight_idx]
        ro_hi = row[14]
        if ro_hi is not None:
            bx, bl = row[2], row[1]
            editor._highlight_artist = Rectangle((bx - 0.5, bl - 0.5), 1.0, 1.0,
                facecolor="none", edgecolor="yellow", linewidth=4, zorder=10)
            editor.ax.add_patch(editor._highlight_artist)

    editor.ax.set_xlim(xs.min()-1, xs.max()+1)
    editor.ax.set_ylim(layers.min()-1, layers.max()+1)
    editor.ax.invert_yaxis()
    editor.ax.set_aspect('equal')
    editor.ax.set_xlabel("Electrode number")
    editor.ax.xaxis.set_ticks_position('top')
    editor.ax.tick_params(direction='in')
    editor.ax.xaxis.set_label_position('top')
    editor.ax.set_ylabel("Layer")
    editor.ax.set_title("RO Pseudo-Section")
    editor.fig.subplots_adjust(left=0.04, right=0.99, top=0.98, bottom=0.04)
    editor.canvas.draw()


def on_plot_hover(editor, event=None):
    if event.inaxes != editor.ax:
        editor._hover_text.set_text("")
        editor.canvas.draw()
        return
    if event.xdata is None or event.ydata is None:
        editor._hover_text.set_text("")
        editor.canvas.draw()
        return
    if not editor.data_rows or editor.sc is None:
        editor._hover_text.set_text("")
        editor.canvas.draw()
        return
    offsets = editor.sc.get_offsets()
    if len(offsets) == 0:
        editor._hover_text.set_text("")
        editor.canvas.draw()
        return
    click_xy = np.array([event.xdata, event.ydata])
    distances = np.sqrt(np.sum((offsets - click_xy) ** 2, axis=1))
    nearest = np.argmin(distances)
    if nearest < len(editor._valid_plot_indices):
        row_idx = editor._valid_plot_indices[nearest]
        row = editor.data_rows[row_idx]
        ro = row[14]
        x_val = row[2]
        layer = row[1]
        editor._hover_text.set_text(
            "RO=%.2f X=%.1f L=%d" % (ro, x_val, layer)
        )
    else:
        editor._hover_text.set_text("")
    editor.canvas.draw()


def on_plot_scroll(editor, event=None):
    if event.inaxes != editor.ax:
        return
    scale = 1.1 if event.button == "up" else 0.9
    xlim = editor.ax.get_xlim()
    ylim = editor.ax.get_ylim()
    xmid = (xlim[0] + xlim[1]) / 2.0
    ymid = (ylim[0] + ylim[1]) / 2.0
    new_x_half = (xlim[1] - xlim[0]) / 2.0 / scale
    new_y_half = (ylim[1] - ylim[0]) / 2.0 / scale
    editor.ax.set_xlim(xmid - new_x_half, xmid + new_x_half)
    editor.ax.set_ylim(ymid - new_y_half, ymid + new_y_half)
    editor.canvas.draw()


def update_highlight(editor, highlight_idx=None):
    if editor.sc is None:
        return
    if hasattr(editor, '_highlight_artist') and editor._highlight_artist:
        try:
            editor._highlight_artist.remove()
        except ValueError:
            pass
        editor._highlight_artist = None
    if highlight_idx is not None and 0 <= highlight_idx < len(editor.data_rows):
        row = editor.data_rows[highlight_idx]
        ro_hi = row[14]
        if ro_hi is not None:
            bx, bl = row[2], row[1]
            editor._highlight_artist = Rectangle((bx - 0.5, bl - 0.5), 1.0, 1.0,
                facecolor="none", edgecolor="yellow", linewidth=4, zorder=10)
            editor.ax.add_patch(editor._highlight_artist)
    editor.canvas.draw()



def update_block(editor, row_idx, col_key, new_val):
    if col_key == "RO" and hasattr(editor, 'pc') and editor.pc is not None:
        patch_idx = editor._patch_idx_map.get(row_idx)
        if patch_idx is not None:
            if editor.log_var.get():
                editor._color_data[patch_idx] = np.log10(new_val) if new_val > 0 else np.log10(0.00001)
            else:
                editor._color_data[patch_idx] = new_val
            editor.pc.set_array(editor._color_data)
            return
    editor._draw_pseudo_section(editor.highlight_idx)