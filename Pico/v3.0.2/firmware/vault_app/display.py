def text_rows(lines, columns=21, rows=7):
    if columns < 1 or rows < 1:
        raise ValueError("DISPLAY_SIZE")
    result = []
    for row in range(rows):
        value = lines[row] if row < len(lines) else ""
        text = "".join(character if 32 <= ord(character) < 127 else "?" for character in value[:columns])
        result.append(text + " " * (columns - len(text)))
    return result
