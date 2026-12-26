# -*- coding: utf-8 -*-
"""Сводка по разобранным чекам: сверка сумм, уникальные товары, совпадения со справочником."""
import json
import os
import re

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
rec = json.load(open(os.path.join(BASE, "data", "receipts.json"), encoding="utf-8"))

by_chain = {}
uniq = {}
total_all = 0.0
errors = []
for r in rec["receipts"]:
    s = sum(i[4] for i in r["items"]) + sum(x[4] for x in r.get("services", []))
    if abs(s - r["total"]) > 0.05:
        errors.append((r["uid"], round(s, 2), r["total"]))
    by_chain.setdefault(r["chainName"], [0, 0.0])
    by_chain[r["chainName"]][0] += 1
    by_chain[r["chainName"]][1] += r["total"]
    total_all += r["total"]
    for it in r["items"]:
        u = uniq.setdefault(it[0], {"qty": 0.0, "sum": 0.0, "unit": it[2], "prices": set()})
        u["qty"] += it[1]
        u["sum"] += it[4]
        u["prices"].add(it[3])

print("чеков:", len(rec["receipts"]), "| сумма:", round(total_all, 2))
for k, v in by_chain.items():
    print("  ", k, v[0], "чеков,", round(v[1], 2), "₽")
print("ошибки сумм:", errors or "нет")
print("уникальных наименований:", len(uniq))

data = open(os.path.join(BASE, "src", "data.js"), encoding="utf-8").read()
items = json.loads(data[data.index("{"): data.rindex(";")])["items"]


def tokens(s):
    return set(re.findall(r"[а-яёa-z0-9]+", s.lower())) - {"маркет", "перекрёсток", "перекресток", "вкусвилл", "лента", "г", "кг", "шт", "л", "мл"}


def best_match(name):
    t1 = tokens(name)
    best, score = None, 0
    for it in items:
        t2 = tokens(it["name"])
        if not t1 or not t2:
            continue
        inter = len(t1 & t2)
        sc = inter / min(len(t1), len(t2))
        if sc > score:
            best, score = it["name"], sc
    return best, score


matched, new = [], []
for name, v in sorted(uniq.items()):
    m, sc = best_match(name)
    if sc >= 0.5:
        matched.append((name, m, round(sc, 2)))
    else:
        new.append((name, m, round(sc, 2)))

print("\nПОХОЖЕ НА СПРАВОЧНИК:", len(matched))
for x in matched:
    print("  ", x[0], "→", x[1], x[2])
print("\nНОВЫЕ:", len(new))
for x in new:
    print("  ", x[0], " (ближайшее:", x[1], x[2], ")")
