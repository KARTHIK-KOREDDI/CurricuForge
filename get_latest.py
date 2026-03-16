from database import get_all_curricula
rows = get_all_curricula()
if rows:
    curr = rows[-1]
    print(repr(curr["content"]))
