# -*- coding: utf-8 -*-
"""Переносит разобранные чеки (data/receipts.json) и ручные закупки (data/manual_purchases.json)
в src/data.js как реальные закупки.

Запускать ПОСЛЕ tools/gen_data.py (он пересоздаёт data.js с демо-данными).
Новые позиции добавляются в справочник; количество приводится к базовой единице
позиции (кг / л / шт), цена пересчитывается на базовую единицу.
"""
import json
import os

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_JS = os.path.join(BASE, "src", "data.js")
REC_JSON = os.path.join(BASE, "data", "receipts.json")
MANUAL_JSON = os.path.join(BASE, "data", "manual_purchases.json")

NEW_GROUP = {"id": "bread", "name": "Хлеб и выпечка", "img": "g-bread.jpg"}
INSERT_AFTER = "grocery"

# Позиции из чеков, которые вообще не учитываем (полиэтиленовые пакеты-майки и т.п.)
SKIP = {"Пакет-майка «ВкусВилл» малый"}


def new_item(item, factor, group, unit="шт", tsekh="kitchen"):
    return {"item": item, "factor": factor, "new": True, "group": group, "unit": unit, "tsekh": tsekh}


def old_item(item, factor=1.0):
    return {"item": item, "factor": factor}


MAP = {
    # --- хлеб и выпечка (новая группа) ---
    "Батон Черемушки нарезка 400г": new_item("Батон «Черёмушки» нарезной 400 г", 1, "bread"),
    "Батон Селяночка нарезной 200г": new_item("Батон «Селяночка» нарезной 200 г", 1, "bread"),
    "Батон Селяночка нарезной 400г": new_item("Батон «Селяночка» нарезной 400 г", 1, "bread"),
    "Батон Хлебный Дом Звездный нарезка 350г": new_item("Батон «Хлебный Дом» Звёздный 350 г", 1, "bread"),
    "Хлеб Селяночка Бородинский нарезка половина 350г": new_item("Хлеб «Селяночка» Бородинский 350 г", 1, "bread"),
    "Хлеб Селяночка Столичный подовый нарезка 320г": new_item("Хлеб «Селяночка» Столичный подовый 320 г", 1, "bread"),
    "Хлеб Ржаной Край зерновой нарезка 300г": new_item("Хлеб «Ржаной Край» зерновой 300 г", 1, "bread"),
    "Хлеб Ржаной Край зерновой нарезка, 300г": new_item("Хлеб «Ржаной Край» зерновой 300 г", 1, "bread"),
    "Хлеб «Ржаной Край» зерновой нарезка, 300г": new_item("Хлеб «Ржаной Край» зерновой 300 г", 1, "bread"),
    "Хлеб Коломенский Даниловский ржано-пшеничный нарезка 350г": new_item("Хлеб «Коломенский» Даниловский 350 г", 1, "bread"),
    "Хлеб Коломенское Бородинский нарезка 400г": new_item("Хлеб «Коломенское» Бородинский 400 г", 1, "bread"),
    "Хлеб Черемушки Бородинский нарезка 390г": new_item("Хлеб «Черёмушки» Бородинский 390 г", 1, "bread"),
    "Хлеб Черемушки Столичный нарезка 330г": new_item("Хлеб «Черёмушки» Столичный 330 г", 1, "bread"),
    "Хлеб Измайловский подовый нарезанный Маркет, 360г": new_item("Хлеб «Измайловский» подовый 360 г", 1, "bread"),
    "Хлеб Маркет Перекрёсток Бородинский формовой нарезанный, 370г": new_item("Хлеб «Маркет Перекрёсток» Бородинский 370 г", 1, "bread"),
    "Хлеб «Маркет Перекрёсток» Бородинский формовой нарезанный, 370г": new_item("Хлеб «Маркет Перекрёсток» Бородинский 370 г", 1, "bread"),

    # --- новые позиции в существующих группах ---
    "Свёкла варёная очищенная целая, 500г": new_item("Свёкла варёная", 0.5, "veg", "кг"),
    "Морковь BONVIDA по-корейски, 1кг": new_item("Морковь по-корейски", 1.0, "veg", "кг"),
    "Шпинат резаный быстрозамороженный «Маркет Перекрёсток», 400г": new_item("Шпинат замороженный", 0.4, "frozen", "кг"),
    "Колбаса сырокопчёная «Лента» Легендарный стандарт, весовая": new_item("Колбаса сырокопчёная «Лента»", 1.0, "meatprod", "кг"),
    "Сервелат варёно-копчёный «Папа Может» Зернистый, 350г": new_item("Сервелат «Папа Может» Зернистый", 0.35, "meatprod", "кг"),
    "Фасоль красная «Бондюэль» в томатном соусе чили, 425г": new_item("Фасоль красная «Бондюэль» в томатном соусе", 1.0, "grocery", "шт"),
    "Сырок творожный «Ростагроэкспорт» с изюмом 16,5%, 90г": new_item("Сырок творожный «Ростагроэкспорт» с изюмом", 1.0, "dairy", "шт"),
    "Порошок для посудомоечной машины СОМАТ Classic «Лимон и Лайм», 3кг": new_item("Порошок для ПММ СОМАТ Classic, 3 кг", 1.0, "pack", "шт"),

    # --- существующие позиции справочника (пересчёт в базовую единицу) ---
    "Масло «Золотая семечка» подсолнечное рафинированное 1л": old_item("Масло растительное", 1.0),
    "Молоко ультрапастеризованное «ЭкоНива» 3,2%, 1л": old_item("Молоко 3,2%", 1.0),
    "Фасоль стручковая резаная быстрозамороженная «Маркет Перекрёсток», 400г": old_item("Фасоль стручковая с/м", 0.4),
    "Капуста цветная быстрозамороженная «Маркет Перекрёсток», 400г": old_item("Капуста цветная замороженная", 0.4),
    "Брокколи быстрозамороженная «Маркет», 400г": old_item("Брокколи замороженная", 0.4),
    "Сыр «Брест-Литовск» гауда полутвёрдый 45%, 200г": old_item("Сыр гауда", 0.2),
    "Сыр полутвёрдый «Брест-Литовск» Маасдам 45%, 200г": old_item("Сыр маасдам", 0.2),
    "Сыр White Cheese From Zhukovka Камамбер с белой плесенью 50%, 125г": old_item("Сыр камамбер", 0.125),
    "Сыр «Аллгой» Dorblu Classic с голубой плесенью 50%, 100г": old_item("Сыр дорблю", 0.1),
    "Сыр «Фетакса» в рассоле 45%, 250г": old_item("Сыр фета", 0.25),
    "Сыр творожный Hochland с зеленью 60%, 220г": old_item("Сыр творожный с зеленью", 0.22),
    "Капуста квашеная «Белоручка» с морковью, 1000г": old_item("Капуста квашеная", 1.0),
    "Огурцы солёные «Традиции вкуса», 1000г": old_item("Огурцы маринованные", 1.0),
    "Салат Рукола, 125 г": old_item("Руккола", 0.125),
    "Салат Рукола, 65 г": old_item("Руккола", 0.065),
    "Микс салатный «Месклам», 125 г": old_item("Руккола", 0.125),
    "Микс салатный «Рукола, Корн, Радичио», 125 г": old_item("Руккола", 0.125),
    "Креветки Polar 70/90 варёно-мороженые, 1кг": old_item("Креветки 70/90", 1.0),
    "Филе грудки цыплёнка-бройлера (весовое)": old_item("Филе куриное", 1.0),
    # штучная упаковка ВкусВилл (~673 ₽) — считаем как 1 кг той же позиции
    "Филе грудки цыплёнка-бройлера на зерновом откорме, шт": old_item("Филе куриное", 1.0),
}


def apply_manual(data, by_name, sup_idx, add_purchase):
    if not os.path.exists(MANUAL_JSON):
        return 0
    man = json.load(open(MANUAL_JSON, encoding="utf-8"))
    for s in man.get("suppliers", []):
        if s["id"] not in sup_idx:
            sup_idx[s["id"]] = len(data["suppliers"])
            data["suppliers"].append({"id": s["id"], "name": s["name"], "kind": s.get("kind", "opt")})
    replace = set(man.get("replaceDemoItems", []))
    replace_ids = {by_name[n]["id"] for n in replace if n in by_name}
    if replace_ids:
        data["purchases"] = [p for p in data["purchases"] if p[0] not in replace_ids]
        data["retail"] = [r for r in data["retail"] if r[0] not in replace_ids]
    n = 0
    for p in man.get("purchases", []):
        it = by_name.get(p["item"])
        if it is None:
            raise SystemExit("manual_purchases: нет позиции в справочнике: " + p["item"])
        price = round(p.get("price", p["sum"] / p["qty"] if p.get("sum") else 0), 2)
        qty = p["qty"]
        qq = round(qty) if it["unit"] in ("шт", "уп", "рул") else round(qty, 2)
        add_purchase(it["id"], sup_idx[p["supplier"]], p["date"], price, qq)
        n += 1
    return n


def main():
    src = open(DATA_JS, encoding="utf-8").read()
    prefix = "window.SUPPLY_DATA = "
    data = json.loads(src[len(prefix): src.rindex(";")])
    rec = json.load(open(REC_JSON, encoding="utf-8"))

    sup_idx = {s["id"]: i for i, s in enumerate(data["suppliers"])}
    by_name = {it["name"]: it for it in data["items"]}
    next_id = max(it["id"] for it in data["items"]) + 1

    def add_purchase(item_id, sup, date, price, qty):
        data["purchases"].append([item_id, sup, date, price, qty])

    if not any(g["id"] == NEW_GROUP["id"] for g in data["groups"]):
        idx = next(i for i, g in enumerate(data["groups"]) if g["id"] == INSERT_AFTER) + 1
        data["groups"].insert(idx, dict(NEW_GROUP))

    agg = {}       # (item_id, sup, date) -> [qty, sum]
    new_qty = {}   # item_id -> суммарное кол-во за неделю (для новых позиций)

    for r in rec["receipts"]:
        sup = sup_idx[r["chain"]]
        date = r["date"]
        for name, qty, unit, price, total in r["items"]:
            if name in SKIP:
                continue
            spec = MAP.get(name)
            if not spec:
                raise SystemExit("Нет сопоставления для позиции чека: " + name)
            it = by_name.get(spec["item"])
            if it is None:
                if not spec.get("new"):
                    raise SystemExit("В справочнике нет позиции: " + spec["item"])
                it = {
                    "id": next_id, "name": spec["item"], "tsekh": spec["tsekh"],
                    "group": spec["group"], "unit": spec["unit"], "weeklyQty": 0,
                }
                next_id += 1
                data["items"].append(it)
                by_name[it["name"]] = it
            base_qty = qty * spec["factor"]
            key = (it["id"], sup, date)
            a = agg.setdefault(key, [0.0, 0.0])
            a[0] += base_qty
            a[1] += total
            if spec.get("new"):
                new_qty[it["id"]] = new_qty.get(it["id"], 0.0) + base_qty

    for it in data["items"]:
        if it["id"] in new_qty:
            it["weeklyQty"] = max(0.1, round(new_qty[it["id"]], 1))

    added = 0
    by_id = {it["id"]: it for it in data["items"]}
    for (item_id, sup, date), (q, s) in agg.items():
        it = by_id[item_id]
        price = round(s / q, 2)
        qq = round(q) if it["unit"] in ("шт", "уп", "рул") else round(q, 2)
        add_purchase(item_id, sup, date, price, qq)
        added += 1

    manual_added = apply_manual(data, by_name, sup_idx, add_purchase)

    data["meta"]["receipts"] = {
        "count": len(rec["receipts"]),
        "total": round(sum(r["total"] for r in rec["receipts"]), 2),
        "incomplete": any(r.get("incomplete") for r in rec["receipts"]),
        "purchasesApplied": added,
        "manualApplied": manual_added,
    }
    data["meta"]["demoNote"] = (
        "Оптовые поставщики, их цены и история — примерные, для демонстрации структуры. "
        "Розничные закупки (чеки) и ручные записи — реальные"
    )

    with open(DATA_JS, "w", encoding="utf-8") as f:
        f.write(prefix)
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    print("позиций в справочнике:", len(data["items"]), "| закупок по чекам:", added,
          "| ручных закупок:", manual_added, "| новых позиций:", len(new_qty))


if __name__ == "__main__":
    main()
