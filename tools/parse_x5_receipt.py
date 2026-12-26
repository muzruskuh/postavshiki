# -*- coding: utf-8 -*-
"""Разбор текста чека формата «билайн ОФД» (X5 доставка) из сохранённого вывода."""
import json
import re
import sys


def parse_x5(text):
    t = text.replace("\r", "")
    lines = [re.sub(r"^\s*>\s?", "", l).strip() for l in t.split("\n")]
    t = "\n".join(lines)
    out = {"items": [], "services": [], "supplier": None}
    m = re.search(r"Наименование поставщика\s+(.+)", t)
    if m:
        out["supplier"] = m.group(1).strip()
    m = re.search(r"Дата \| Время\s+(\d{2}\.\d{2}\.\d{4})\s*\|\s*(\d{2}:\d{2})", t)
    if m:
        d, tm = m.groups()
        out["date"] = d[6:10] + "-" + d[3:5] + "-" + d[0:2]
        out["time"] = tm
    m = re.search(r"Чек №\s*(\d+)", t)
    if m:
        out["checkNo"] = m.group(1)
    m = re.search(r"Итог\s+([\d.]+)", t)
    if m:
        out["total"] = float(m.group(1))
    # позиции: «N. Название» ... «Цена * Кол 153.99 * 1 шт. = 153.99»
    pat = re.compile(
        r"(?m)^(\d+)\.\s+(.+?)\n(?:.*\n)*?Цена \* Кол\s+([\d.]+)\s*\*\s*([\d.]+)\s*(кг|шт\.?)?\s*=\s*([\d.]+)"
    )
    for m in pat.finditer(t):
        num, name, price, qty, unit, total = m.groups()
        rec = {
            "n": int(num),
            "name": name.strip(),
            "price": float(price),
            "qty": float(qty),
            "unit": (unit or "шт").rstrip("."),
            "sum": float(total),
        }
        # услуга или товар?
        tail = t[m.end():m.end() + 600]
        if "Предмет расчета Услуга" in tail.split("\n")[0:30].__str__():
            out["services"].append(rec)
        else:
            out["items"].append(rec)
    return out


if __name__ == "__main__":
    src = sys.argv[1]
    res = parse_x5(open(src, encoding="utf-8", errors="replace").read())
    print(json.dumps(res, ensure_ascii=False, indent=1))
