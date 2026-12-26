# -*- coding: utf-8 -*-
"""Переносит розничные цены из data/retail_prices.json в src/data.js
как «Мониторинг цен в рознице».

Запускать ПОСЛЕ tools/gen_data.py и tools/receipts_apply.py.
Что делает:
  * убирает демо-мониторинг (демо-сети ВкусВилл / Перекрёсток / Лента / Пятёрочка)
    и прежние записи «Яндекс Лавки»;
  * добавляет поставщика «Яндекс Лавка» (kind: retail) в конец suppliers;
  * для каждой найденной позиции пишет [itemId, supIdx, дата, цена за базовую единицу].

Демо-мониторинг удаляется потому, что цены там примерные: лучше пустой блок
«Мониторинг цен в рознице», чем выдуманные цены рядом с настоящими.
"""
import json
import os

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_JS = os.path.join(BASE, "src", "data.js")
PRICES_JSON = os.path.join(BASE, "data", "retail_prices.json")
PREFIX = "window.SUPPLY_DATA = "

DEMO_RETAIL_IDS = {"vv", "perek", "lenta", "pyat"}
SUPPLIER = {"id": "lavka", "name": "Яндекс Лавка", "kind": "retail"}


def main():
    src = open(DATA_JS, encoding="utf-8").read()
    data = json.loads(src[len(PREFIX): src.rindex(";")])
    pj = json.load(open(PRICES_JSON, encoding="utf-8"))

    sup_idx = {s["id"]: i for i, s in enumerate(data["suppliers"])}
    if SUPPLIER["id"] not in sup_idx:
        sup_idx[SUPPLIER["id"]] = len(data["suppliers"])
        data["suppliers"].append(dict(SUPPLIER))
    lavka = sup_idx[SUPPLIER["id"]]

    demo_idx = {sup_idx[x] for x in DEMO_RETAIL_IDS if x in sup_idx}
    before = len(data["retail"])
    data["retail"] = [r for r in data["retail"] if r[1] not in demo_idx and r[1] != lavka]
    removed = before - len(data["retail"])

    date = pj["date"]
    by_item = {r["itemId"]: r for r in pj["items"]}
    added = 0
    for it in data["items"]:
        r = by_item.get(it["id"])
        if not r or not r.get("unitPrice"):
            continue
        data["retail"].append([it["id"], lavka, date, round(float(r["unitPrice"]), 2)])
        added += 1

    lav = pj.get("sources", {}).get("lavka", {})
    data["meta"]["retailMonitor"] = {
        "source": "lavka",
        "name": lav.get("name", SUPPLIER["name"]),
        "date": date,
        "address": lav.get("address"),
        "items": added,
        "totalItems": len(data["items"]),
        "note": "Цены собраны с сайта lavka.yandex.ru (поиск по позициям) на дату; цена — медиана "
                "подходящих товаров за базовую единицу (кг/л/шт), без акции «−50% на первый заказ».",
        "otherChains": {k: {"name": v.get("name"), "status": v.get("status"), "detail": v.get("detail")}
                        for k, v in pj.get("sources", {}).items() if k != "lavka"},
    }
    data["meta"]["demoNote"] = ("Оптовые поставщики, их цены и история — примерные (демо). Розничные "
                                "закупки — из чеков и ручных записей. Мониторинг цен в рознице — реальные "
                                "цены Яндекс Лавки на %s." % date)

    out = PREFIX + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    open(DATA_JS, "w", encoding="utf-8").write(out)
    print("Демо-мониторинг удалён: %d записей; добавлено цен Лавки: %d" % (removed, added))
    print("retail всего: %d" % len(data["retail"]))


if __name__ == "__main__":
    main()
