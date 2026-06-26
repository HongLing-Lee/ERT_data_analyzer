"""Constants used across CYE Editor modules."""
import os

COL_INDICES = {
    "point": 0,
    "layer": 1,
    "X": 2,
    "Y": 3,
    "result_index": 4,
    "A": 5,
    "B": 6,
    "M": 7,
    "N": 8,
    "VP": 9,
    "VP-Error": 10,
    "IP": 11,
    "SP": 12,
    "delta_sp": 13,
    "RO": 14,
    "D": 15,
    "r": 16,
    "TH": 17,
    "M_Num": 18,
    "M_Data": 19,
    "ZP": 20,
    "JR": 21,
    "GND_R": 22,
}

SHOW_COLS = [
    "point", "layer", "X", "Y", "result_index",
    "A", "B", "M", "N", "VP", "IP", "SP", "RO", "M_Num",
]

PARAM_LABELS = [
    ("point", "Point"),
    ("layer", "Layer"),
    ("X", "坐标X"),
    ("Y", "坐标Y"),
    ("result_index", "Result Index"),
    ("A", "A"),
    ("B", "B"),
    ("M", "M"),
    ("N", "N"),
    ("VP", "VP"),
    ("VP-Error", "VP-Error"),
    ("IP", "IP"),
    ("SP", "SP"),
    ("delta_sp", "Delta SP"),
    ("RO", "RO"),
    ("D", "D"),
    ("r", "r"),
    ("TH", "TH"),
    ("M_Num", "M_Num"),
    ("M_Data", "M_Data"),
    ("ZP", "ZP"),
    ("JR", "JR"),
    ("GND_R", "GND_R"),
]


def get_recent_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), ".recent.json")
