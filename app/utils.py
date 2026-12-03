import re


def next_sequential_no(db, model, field_name: str) -> str:
    """Return the next sequential number string based on existing values in model.field_name."""
    col = getattr(model, field_name)
    rows = db.query(col).all()
    max_num = 0
    for (val,) in rows:
        if not val:
            continue
        m = re.search(r"(\d+)$", str(val).strip())
        if m:
            num = int(m.group(1))
            if num > max_num:
                max_num = num
    return str(max_num + 1)
