import os
path = os.path.join(os.path.dirname(__file__), "toolbar_ops.py")
with open(path, "r", encoding="utf-8") as f:
    src = f.read()

# Fix: find the broken try: block in detect_anomalies and fix indentation
lines = src.split("\n")
new_lines = []
in_detect = False
i = 0
while i < len(lines):
    line = lines[i]
    if "def detect_anomalies(editor):" in line:
        in_detect = True
        new_lines.append(line)
        i += 1
        # Skip the two guard lines: "if not editor.data_rows:" and "    return"
        # Then add properly indented try block
        while i < len(lines):
            dl = lines[i]
            if dl.strip() == "try:" and dl.startswith("    "):
                new_lines.append(dl)
                break
            new_lines.append(dl)
            i += 1
        i += 1
        # Now indent all subsequent lines until we hit except/def/class
        while i < len(lines):
            dl = lines[i]
            if dl.strip().startswith("except") or dl.strip().startswith("def "):
                new_lines.append(dl)
                in_detect = False
                break
            if dl.strip() and not dl.startswith("        "):
                # Fix indentation: add 4 more spaces
                new_lines.append("    " + dl)
            else:
                new_lines.append(dl)
            i += 1
    new_lines.append(line)
    i += 1

src = "\n".join(new_lines)
with open(path, "w", encoding="utf-8") as f:
    f.write(src)
print("Fixed")
