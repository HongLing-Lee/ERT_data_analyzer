# ERT .cye Data Editor - Design Specification (Revision 2)

## Overview

A desktop GUI application for viewing and editing .cye files (ERT electrical resistivity tomography data stored as SQLite databases). Built with Python tkinter + matplotlib + numpy.

## File Format

- .cye = SQLite 3 database with 8 tables
- Measurement results table has 23 columns; 9 are all-NULL in typical files
- Parameter settings table has 25 fields, single row
- project_info table: project name, update time, product type

## GUI Layout

+--------------------------------------------------+----------+
| Menu Bar                                          |          |
+--------------------------------------------------+          |
| Project Info Bar (Name + Update Time)             |          |
+----------+---------------------------------------+----------+
| Params   | Measurement Results Table              | Anomaly  |
| 23 items | (14 cols, sortable, editable)          | Detect   |
| read-only|                                        +----------+
| foldable +----------------------------------------+ Interpol.|
|          | === draggable splitter ===             +----------+
|          +----------------------------------------+ Smoothing|
|          | RO Pseudo-Section                      +----------+
|          | (colormap/log/zoom/hover)              | Search   |
+----------+----------------------------------------+----------+
| Status Bar                                                  |
+-------------------------------------------------------------+

Region ratios:
- Left panel: 250px default, foldable to 30px
- Center table: ~40% of center height
- Center plot: fills remaining center height
- Right toolbar: 220px fixed width, vertically stacked sections
- Splitter: ttk.PanedWindow, vertical, table min 150px, plot min 200px

## Components

### 1. Menu Bar

| Menu | Items |
|------|-------|
| File | Open (Ctrl+O), Save (Ctrl+S), Save As..., Recent Files ->, Exit |
| Edit | Undo (Ctrl+Z), Redo (Ctrl+Y) |
| View | Colormap -> (jet/viridis/RdBu), Log Scale (toggle) |
| Help | About |

Recent Files: Last 5 files stored in ~/.cye_editor_recent.json.
No "New" function. Not needed per user requirement.

### 2. Project Info Bar

Displays project name and last update time from project_info table.

### 3. Left Panel - Parameter Settings

- 23 fields from parameter settings table, read-only
- Vertically scrollable (Canvas + Scrollbar)
- Fold/unfold button (<< / >>)

### 4. Center - Measurement Results Table

- 14 columns: point, layer, X, Y, result_index, A, B, M, N, VP, IP, SP, RO, M_Num
- 9 all-NULL columns hidden: VP-Error, delta_sp, D, r, TH, M_Data, ZP, JR, GND_R
- Sort: Click header to sort ASC; click again for DESC
- Edit: Double-click cell opens inline Entry; Enter/FocusOut commits
- Selection: Single-row select; triggers pseudo-section highlight
- Tags: anomaly (red), highlight (blue), normal (default)

### 5. Center - RO Pseudo-Section Plot

- Square blocks centered at (X, layer), color = RO value
- Colormap: jet (default), viridis, RdBu - selectable via View menu
- Log scale toggle - recomputes color normalization
- Fixed block size, no gap between layers, Y-axis inverted
- Hover tooltip: RO value, X coordinate, layer
- Click -> nearest-point search -> select table row + highlight
- Zoom: Ctrl+wheel, range 0.5x-5x
- Highlight: selected point as cyan outlined circle

### 6. Right Toolbar (220px fixed width)

Four vertical stacked sections in ttk.LabelFrames:

**6a. Anomaly Detection (read-only - does NOT modify data)**
- RO jump threshold pct: editable (default 300)
- RO value range: min-max editable (default min=0.1, max=5000)
- Detect button: applies both rules (OR), marks matching rows red
- Clear Marks button: resets anomaly mask

**6b. Interpolation (separate from Detection)**
- Replaces marked anomaly values in RO column
- Method dropdown:
  | Method       | Description |
  |--------------|-------------|
  | Linear       | Linearly interpolate between adjacent non-anomaly points (default) |
  | Nearest      | Replace with nearest non-anomaly neighbor value |
  | Cubic Spline | Fit cubic spline through non-anomaly points, eval at anomaly positions |
  | Polynomial   | Fit 3rd-degree polynomial through all non-anomaly points |
- Interpolate button: applies selected method, writes to SQLite
- Only operates on valid (non-NULL, >0) RO values

**6c. Global Smoothing**
- Target column: RO only
- Window size: editable (default 5, odd >=3)
- Sigma: editable (default = window/3)
- Smooth button: Gaussian filter via scipy.ndimage.gaussian_filter1d

**6d. Search/Filter**
- Column dropdown: RO, VP, IP, SP
- Operator dropdown: >, <, =, >=, <=
- Value entry field
- Filter button: hides non-matching rows; Clear button: shows all

### 7. Status Bar

Shows: ready / last operation / file path / row count / anomaly count.

## Data Flow

Open -> sqlite3.connect -> load params/rows -> populate table + plot
Edit cell -> update data_rows -> UPDATE SQLite -> redraw plot if RO/X/Y/layer changed
Detect -> compute mask -> tag table rows -> redraw plot (no data change)
Interpolate -> replace marked rows via chosen method -> UPDATE -> reload table + plot
Smooth -> gaussian_filter1d -> UPDATE -> reload table + plot
Save -> flush all data_rows to SQLite -> conn.commit()
Save As -> copy original .cye -> conn.commit() to new path
Undo/Redo -> action stack -> revert/apply

## Undo/Redo System

- Stack-based; max depth 100
- Actions: cell edits, smooth, interpolate
- Ctrl+Z: undo; Ctrl+Y: redo

## Error Handling

- File not found: messagebox error
- Save failure: messagebox error, keep app open
- Invalid threshold/window: messagebox warning, abort
- SQLite error on edit: restore previous value

## Dependencies

- Python 3.14.6 (D:\Python314\python.exe)
- tkinter + ttk, sqlite3 (built-in)
- numpy 2.5.0, scipy 1.18.0, matplotlib 3.11.0

## File Structure

E:\ERT_Analyzer\
  main.py              # Single-file application
  ZWE07.cye            # Example data file
  docs\superpowers\specs\2026-06-26-cye-editor-design.md

## Behavior Notes

- Unsaved changes prompt on Close or Open
- Save As creates valid .cye copy; updates db_path and title
- Filtered rows hidden from table but remain in data_rows
- Anomaly detection is read-only; interpolation is the modifying step
- Log scale for colormap only, not axis; RO <= 0 masked
- Interpolation default is Linear; spline/poly fail gracefully with too few points
