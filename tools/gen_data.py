# -*- coding: utf-8 -*-
"""Генератор демо-данных для дашборда закупок.

Справочник (цеха, товарные группы, номенклатура) собран из выгрузки 1С
и фотографий заявок. Цены, поставщики и история закупок — ПРИМЕРНЫЕ,
нужны только чтобы показать, как работает сайт.
"""
import json
import random
from datetime import date, timedelta

random.seed(20261226)

TSEKHS = [
    {"id": "kitchen", "name": "Кухня", "img": "tsekh-kitchen.jpg"},
    {"id": "confectioner", "name": "Кондитер", "img": "tsekh-confectioner.jpg"},
    {"id": "bar", "name": "Бар", "img": "tsekh-bar.jpg"},
]

GROUPS = [
    {"id": "veg", "name": "Овощи, зелень и грибы", "img": "g-veg.jpg"},
    {"id": "fruit", "name": "Фрукты и ягоды", "img": "g-fruit.jpg"},
    {"id": "meat", "name": "Мясо сырое", "img": "g-meat.jpg"},
    {"id": "meatprod", "name": "Мясные изделия", "img": "g-meatprod.jpg"},
    {"id": "fish", "name": "Рыба и морепродукты", "img": "g-fish.jpg"},
    {"id": "dairy", "name": "Молочные продукты и сыры", "img": "g-dairy.jpg"},
    {"id": "grocery", "name": "Бакалея и крупы", "img": "g-grocery.jpg"},
    {"id": "bread", "name": "Хлеб и выпечка", "img": "g-bread.jpg"},
    {"id": "sauces", "name": "Соусы, масла и специи", "img": "g-sauces.jpg"},
    {"id": "frozen", "name": "Заморозка", "img": "g-frozen.jpg"},
    {"id": "conf", "name": "Кондитерские ингредиенты", "img": "g-conf.jpg"},
    {"id": "syrup", "name": "Сиропы и топпинги", "img": "g-syrup.jpg"},
    {"id": "drinks", "name": "Вода и напитки", "img": "g-drinks.jpg"},
    {"id": "hot", "name": "Кофе и какао", "img": "g-hot.jpg"},
    {"id": "pack", "name": "Упаковка и хозтовары", "img": "g-pack.jpg"},
]

OPT_SUPPLIERS = [
    {"id": "met", "name": "METRO", "factor": 1.03},
    {"id": "gry", "name": "Овощная база «Грядка»", "factor": 0.95},
    {"id": "prim", "name": "Мясной дом «Прайм»", "factor": 0.98},
    {"id": "port", "name": "Рыбный порт", "factor": 1.00},
    {"id": "mol", "name": "Молочный двор", "factor": 0.97},
    {"id": "prod", "name": "ПродЛогистика", "factor": 0.99},
    {"id": "kond", "name": "Кондитер-Снаб", "factor": 1.02},
    {"id": "bar", "name": "Бар-Сервис", "factor": 0.96},
    {"id": "chist", "name": "ЧистоТорг", "factor": 0.94},
]

# Розничные сети: часть товаров закупается у них через доставку (по электронным чекам),
# плюс их цены используются как мониторинг рынка.
RETAIL_SUPPLIERS = [
    {"id": "vv", "name": "ВкусВилл", "factor": 1.85},
    {"id": "perek", "name": "Перекрёсток", "factor": 1.50},
    {"id": "lenta", "name": "Лента", "factor": 1.42},
    {"id": "pyat", "name": "Пятёрочка", "factor": 1.32},
]

SUPPLIERS = ([dict(s, kind="opt") for s in OPT_SUPPLIERS]
             + [dict(s, kind="retail") for s in RETAIL_SUPPLIERS])

# (цех, группа, название, ед., примерное кол-во в неделю, примерная закупочная цена за ед., поставщики)
ITEMS_RAW = """
kitchen|veg|Огурцы свежие|кг|12|120|gry met
kitchen|veg|Огурцы маринованные|кг|3|180|gry met
kitchen|veg|Помидоры|кг|10|190|gry met
kitchen|veg|Помидоры черри|кг|3|320|gry met
kitchen|veg|Перец болгарский красный|кг|2|260|gry met
kitchen|veg|Перец болгарский жёлтый|кг|1.5|280|gry met
kitchen|veg|Перец болгарский зелёный|кг|1|240|gry met
kitchen|veg|Капуста белокочанная|кг|8|32|gry met
kitchen|veg|Капуста квашеная|кг|5|110|gry met
kitchen|veg|Картофель|кг|25|38|gry met
kitchen|veg|Морковь|кг|8|42|gry met
kitchen|veg|Свёкла|кг|6|40|gry met
kitchen|veg|Лук репчатый|кг|8|35|gry met
kitchen|veg|Лук красный|кг|2|60|gry met
kitchen|veg|Лук зелёный|кг|1|220|gry met
kitchen|veg|Чеснок|кг|0.5|380|gry met
kitchen|veg|Укроп|кг|0.6|300|gry met
kitchen|veg|Петрушка|кг|0.5|320|gry met
kitchen|veg|Сельдерей стеблевой|кг|1|280|gry met
kitchen|veg|Руккола|кг|0.8|520|gry met
kitchen|veg|Салат айсберг|кг|1.5|240|gry met
kitchen|veg|Микрозелень|кг|0.3|1400|gry met
kitchen|veg|Шампиньоны|кг|4|240|gry met
kitchen|meat|Говядина вырезка|кг|6|1350|prim met
kitchen|meat|Говядина оковалок|кг|8|880|prim met
kitchen|meat|Свинина вырезка|кг|6|560|prim met
kitchen|meat|Филе куриное|кг|15|390|prim met
kitchen|meat|Курица тушка|кг|8|240|prim met
kitchen|meat|Крылья куриные|кг|5|310|prim met
kitchen|meat|Фарш свинина-говядина|кг|8|520|prim met
kitchen|meat|Рёбра свиные|кг|5|540|prim met
kitchen|meat|Шпик свиной|кг|1|420|prim met
kitchen|meatprod|Бекон сырокопчёный|кг|2|980|prim met
kitchen|meatprod|Колбаса варёная для борща|кг|2|420|prim met
kitchen|meatprod|Колбаса варёная для солянки|кг|1.5|430|prim met
kitchen|fish|Лосось атлантический с/м|кг|5|1450|port met
kitchen|fish|Лосось слабосолёный|кг|3|2600|port met
kitchen|fish|Судак филе с/м|кг|3|890|port met
kitchen|fish|Треска филе с/м|кг|3|780|port met
kitchen|fish|Сельдь слабосолёная|кг|2|380|port met
kitchen|fish|Скумбрия х/к|кг|2|560|port met
kitchen|fish|Горбуша х/к|кг|2|620|port met
kitchen|fish|Креветки очищенные с/м|кг|4|1150|port met
kitchen|fish|Креветки 70/90|кг|3|950|port met
kitchen|fish|Рыба масляная|кг|2|690|port met
kitchen|fish|Икра красная|кг|0.5|7500|port met
kitchen|dairy|Молоко 3,2%|л|10|88|mol met prod
kitchen|dairy|Сливки 33%|л|3|420|mol met prod
kitchen|dairy|Масло сливочное 82,5%|кг|4|1150|mol met prod
kitchen|dairy|Сметана 20%|кг|3|320|mol met prod
kitchen|dairy|Творог 9%|кг|3|430|mol met prod
kitchen|dairy|Сыр моцарелла|кг|3|890|mol met prod
kitchen|dairy|Сыр пармезан|кг|2|2200|mol met prod
kitchen|dairy|Сыр маасдам|кг|2|1250|mol met prod
kitchen|dairy|Сыр гауда|кг|2|980|mol met prod
kitchen|dairy|Сыр дорблю|кг|1.5|1900|mol met prod
kitchen|dairy|Сыр камамбер|кг|1|2300|mol met prod
kitchen|dairy|Сыр фета|кг|2|980|mol met prod
kitchen|dairy|Сыр творожный с зеленью|кг|2|850|mol met prod
kitchen|grocery|Бульон куриный сухой|уп|1|1150|prod met
kitchen|grocery|Бульон говяжий сухой|уп|1|1250|prod met
kitchen|grocery|Мука пшеничная в/с|кг|10|62|prod met
kitchen|grocery|Макароны спагетти|кг|5|180|prod met
kitchen|grocery|Рис круглозерновой|кг|5|135|prod met
kitchen|grocery|Гречка ядрица|кг|3|120|prod met
kitchen|grocery|Горох колотый|кг|3|95|prod met
kitchen|grocery|Соль поваренная|кг|2|22|prod met
kitchen|grocery|Сахар-песок|кг|4|82|prod met
kitchen|grocery|Томатная паста|кг|3|260|prod met
kitchen|grocery|Сухари панировочные|кг|2|280|prod met
kitchen|grocery|Изюм|кг|1|380|prod met
kitchen|grocery|Чернослив б/к|кг|1|520|prod met
kitchen|grocery|Цукаты|кг|1|580|prod met
kitchen|grocery|Вишня коктейльная 720 мл|шт|2|380|prod met
kitchen|sauces|Масло растительное|л|8|150|prod met
kitchen|sauces|Майонез|кг|3|280|prod met
kitchen|sauces|Уксус 9%|л|1|120|prod met
kitchen|sauces|Соус соевый|л|2|380|prod met
kitchen|sauces|Кетчуп томатный|кг|2|310|prod met
kitchen|sauces|Горчица|кг|1|240|prod met
kitchen|sauces|Хрен столовый|кг|0.5|320|prod met
kitchen|sauces|Перец чёрный молотый|кг|0.3|1400|prod met
kitchen|sauces|Перец чёрный горошек|кг|0.3|1700|prod met
kitchen|sauces|Паприка сладкая|кг|0.3|1100|prod met
kitchen|sauces|Лавровый лист|кг|0.1|900|prod met
kitchen|sauces|Соус-крем бальзамический|л|1|950|prod met
kitchen|frozen|Овощная смесь мексиканская|кг|5|270|prod met
kitchen|frozen|Капуста цветная замороженная|кг|4|140|prod met
kitchen|frozen|Брокколи замороженная|кг|4|210|prod met
kitchen|frozen|Компотная смесь|кг|3|340|prod met
kitchen|frozen|Вареники с вишней|кг|4|360|prod met
kitchen|frozen|Вареники с творогом|кг|4|340|prod met
kitchen|frozen|Вишня б/к с/м|кг|4|480|prod met
kitchen|frozen|Клубника с/м|кг|3|590|prod met
kitchen|frozen|Облепиха с/м|кг|1|650|prod met
kitchen|frozen|Смородина чёрная с/м|кг|1.5|620|prod met
kitchen|frozen|Фасоль стручковая с/м|кг|4|260|prod met
kitchen|pack|Плёнка пищевая 450 мм|рул|2|390|chist met
kitchen|pack|Фольга пищевая 44 см|рул|2|420|chist met
kitchen|pack|Пакеты фасовочные 24×37|уп|3|240|chist met
kitchen|pack|Перчатки нитриловые M|уп|4|720|chist met
kitchen|pack|Перчатки нитриловые L|уп|2|720|chist met
kitchen|pack|Пакеты для мусора 240 л|рул|2|310|chist met
kitchen|pack|Бумага для выпечки|рул|2|230|chist met
confectioner|conf|Шоколад Callebaut молочный 33,6%|кг|6|1350|kond met
confectioner|conf|Шоколад Callebaut тёмный 54%|кг|5|1500|kond met
confectioner|conf|Шоколад Callebaut белый 25,9%|кг|4|1480|kond met
confectioner|conf|Какао-порошок|кг|2|950|kond met
confectioner|conf|Пюре манго|кг|3|690|kond met
confectioner|conf|Пюре маракуйя|кг|2|820|kond met
confectioner|conf|Пюре чёрной смородины|кг|2|780|kond met
confectioner|conf|Пралине|кг|1|1500|kond met
confectioner|conf|Вафельная крошка|кг|2|520|kond met
confectioner|conf|Шоколадная крошка|кг|2|600|kond met
confectioner|conf|Гелеобразователь нейтральный|кг|0.5|1800|kond met
confectioner|conf|Агар-агар|кг|0.5|3200|kond met
confectioner|conf|Желатин листовой|кг|1|1900|kond met
confectioner|conf|Краситель пищевой|шт|1|450|kond met
confectioner|conf|Глюкозный сироп|кг|1|280|kond met
confectioner|conf|Крахмал картофельный|кг|1|170|kond met
confectioner|conf|Ванилин|кг|0.1|900|kond met
confectioner|conf|Сахарная пудра|кг|3|140|kond met
confectioner|conf|Физалис|кг|0.5|1500|kond met
confectioner|conf|Кокосовая стружка|кг|1|420|kond met
confectioner|conf|Вишня коктейльная 720 мл|шт|4|380|kond met
confectioner|dairy|Сливки 33% (Петмол)|л|10|430|mol met prod
confectioner|dairy|Масло сливочное 82,5%|кг|6|1150|mol met prod
confectioner|dairy|Сыр креметте|кг|8|1100|mol met prod
confectioner|dairy|Сыр маскарпоне|кг|3|1400|mol met prod
confectioner|dairy|Творог 9%|кг|3|430|mol met prod
confectioner|dairy|Яйцо куриное С1|шт|300|13|mol met prod
confectioner|dairy|Молоко сгущённое|кг|2|380|mol met prod
confectioner|dairy|Молоко 3,2%|л|4|88|mol met prod
confectioner|grocery|Мука пшеничная в/с|кг|15|62|prod met
confectioner|grocery|Сахар-песок|кг|12|82|prod met
confectioner|grocery|Миндальная мука|кг|2|1900|prod met
confectioner|grocery|Орех грецкий очищенный|кг|1.5|1700|prod met
confectioner|grocery|Миндаль лепестки|кг|1.5|1100|prod met
confectioner|grocery|Фисташки очищенные|кг|1|1900|prod met
confectioner|fruit|Малина свежая|кг|2|1600|gry met
confectioner|fruit|Голубика свежая|кг|1|1900|gry met
confectioner|fruit|Клубника свежая|кг|2|1300|gry met
confectioner|fruit|Яблоки Гренни Смит|кг|3|190|gry met
confectioner|fruit|Лимон|кг|2|250|gry met
confectioner|fruit|Мята свежая|кг|0.3|300|gry met
confectioner|pack|Подложка кондитерская|уп|2|380|chist met
confectioner|pack|Упаковка для рулетов|уп|2|450|chist met
confectioner|pack|Упаковка для тортов|шт|20|85|chist met
confectioner|pack|Бордюрная лента|рул|2|260|chist met
bar|fruit|Апельсин|кг|8|180|gry met
bar|fruit|Грейпфрут красный|кг|4|210|gry met
bar|fruit|Лайм|кг|3|480|gry met
bar|fruit|Лимон|кг|4|250|gry met
bar|fruit|Банан|кг|6|120|gry met
bar|fruit|Киви|кг|3|240|gry met
bar|fruit|Ананас|шт|4|380|gry met
bar|fruit|Груша Пакхам|кг|3|260|gry met
bar|fruit|Яблоко Гренни Смит|кг|4|190|gry met
bar|fruit|Мята свежая|кг|0.5|300|gry met
bar|fruit|Базилик зелёный|кг|0.3|450|gry met
bar|fruit|Имбирь корень|кг|1|450|gry met
bar|fruit|Облепиха с/м|кг|1|650|gry met
bar|fruit|Клубника с/м|кг|2|590|gry met
bar|syrup|Сироп ваниль|л|2|620|bar met
bar|syrup|Сироп карамель|л|2|620|bar met
bar|syrup|Сироп карамель солёная|л|1|640|bar met
bar|syrup|Сироп клубника|л|2|620|bar met
bar|syrup|Сироп маракуйя|л|1.5|650|bar met
bar|syrup|Сироп кокос|л|1|640|bar met
bar|syrup|Сироп миндаль|л|1|640|bar met
bar|syrup|Сироп мята|л|1|620|bar met
bar|syrup|Сироп мохито|л|1|620|bar met
bar|syrup|Сироп блю кюрасао|л|1|620|bar met
bar|syrup|Сироп гренадин|л|1|620|bar met
bar|syrup|Сироп вишня|л|1|620|bar met
bar|syrup|Сироп шоколад|л|1|640|bar met
bar|syrup|Сироп лаванда|л|0.5|650|bar met
bar|syrup|Сироп лимон|л|1|620|bar met
bar|syrup|Сироп лимонный сок «Роял Кейн»|л|1|720|bar met
bar|syrup|Кислота лимонная|кг|0.5|260|bar met
bar|drinks|Вода BonAqua 0,5 л газ|шт|96|28|bar met prod
bar|drinks|Вода BonAqua 0,5 л б/г|шт|96|28|bar met prod
bar|drinks|Вода Святой Источник 1,5 л газ|шт|36|42|bar met prod
bar|drinks|Вода газированная 2 л|шт|24|52|bar met prod
bar|drinks|Кока-Кола 0,33 л ст/б|шт|48|55|bar met prod
bar|drinks|Кока-Кола Zero 0,33 л ст/б|шт|24|55|bar met prod
bar|drinks|Сок ананас 0,97 л|шт|12|190|bar met prod
bar|drinks|Сок вишня 0,97 л|шт|12|190|bar met prod
bar|drinks|Сок грейпфрут 0,97 л|шт|12|190|bar met prod
bar|drinks|Сок мультифрукт 0,97 л|шт|12|190|bar met prod
bar|drinks|Сок апельсин 1 л|шт|24|140|bar met prod
bar|drinks|Сок яблоко 1 л|шт|24|140|bar met prod
bar|drinks|Сок томатный 1 л|шт|12|140|bar met prod
bar|hot|Кофе зерновой|кг|8|2400|bar met
bar|hot|Какао-порошок|кг|1.5|950|bar met
bar|hot|Корица палочки|кг|0.3|1800|bar met
bar|hot|Маршмеллоу мини|кг|1|850|bar met
bar|dairy|Молоко 3,2%|л|12|88|mol met prod
bar|dairy|Сливки 11%|л|3|190|mol met prod
bar|dairy|Сливки взбитые (баллон)|шт|6|420|mol met prod
bar|dairy|Молоко кокосовое 1 л|шт|3|320|mol met prod
bar|dairy|Молоко миндальное 1 л|шт|2|380|mol met prod
bar|dairy|Молоко сгущённое|кг|2|380|mol met prod
"""

WEEKS = [date(2026, 12, 7), date(2026, 12, 14), date(2026, 12, 21)]  # понедельники
CUR_WEEK = WEEKS[-1]

UNIT_ROUND = {"кг": 1, "л": 1, "шт": 0, "уп": 0, "рул": 0}

items = []
for idx, line in enumerate(ITEMS_RAW.strip().splitlines()):
    tsekh, group, name, unit, qty, price, sups = line.split("|")
    items.append({
        "id": idx,
        "tsekh": tsekh,
        "group": group,
        "name": name,
        "unit": unit,
        "weeklyQty": float(qty),
        "basePrice": float(price),
        "suppliers": sups.split(),
    })

sup_idx = {s["id"]: i for i, s in enumerate(SUPPLIERS)}
sup_factor = {s["id"]: s["factor"] for s in SUPPLIERS}
RETAIL_IDS = [s["id"] for s in SUPPLIERS if s["kind"] == "retail"]

# тренд цены за неделю: свой для каждой пары «цех + товарная группа»,
# чтобы в демо-данных были и рост, и снижение
pair_ids = sorted({(it["tsekh"], it["group"]) for it in items})
rnd_trend = random.Random(777)
pair_trend = {p: rnd_trend.uniform(-0.07, 0.085) for p in pair_ids}
for p in [("kitchen", "grocery"), ("bar", "drinks"), ("confectioner", "dairy")]:
    pair_trend[p] = -0.035

purchases = []  # [itemId, supplierIdx, "YYYY-MM-DD", price, qty]
for it in items:
    trend = pair_trend[(it["tsekh"], it["group"])] + random.uniform(-0.012, 0.012)
    sups = it["suppliers"]
    primary = sups[0]
    # доли закупки по поставщикам
    if len(sups) == 1:
        shares = {sups[0]: 1.0}
    else:
        first = random.uniform(0.5, 0.65)
        rest = (1 - first) / (len(sups) - 1)
        shares = {primary: first}
        for s in sups[1:]:
            shares[s] = rest
    for si, s in enumerate(sups):
        presence = []
        for w_i in range(len(WEEKS)):
            if s == primary:
                presence.append(True)
            else:
                # вторичный поставщик: есть закупка не каждую неделю,
                # но в текущую неделю — чаще
                p = 0.6 if w_i == len(WEEKS) - 1 else 0.5
                presence.append(random.random() < p)
        # вторичному поставщику хотя бы раз нужна закупка, иначе он не появится в карточке
        if s != primary and not any(presence):
            presence[-1] = True
        for w_i, on in enumerate(presence):
            if not on:
                continue
            week_start = WEEKS[w_i]
            d = week_start + timedelta(days=random.randint(0, 5))
            price = (it["basePrice"] * sup_factor[s]
                     * (1 + trend) ** (w_i - 1)
                     * random.uniform(0.985, 1.015))
            # небольшая индивидуальная волатильность поставщика
            price *= random.uniform(0.97, 1.03)
            qty = it["weeklyQty"] * shares[s] * random.uniform(0.8, 1.2)
            r = UNIT_ROUND[it["unit"]]
            if r == 0:
                qty = max(1, int(round(qty)))
            else:
                qty = max(0.1, round(qty, 1))
            purchases.append([it["id"], sup_idx[s], d.isoformat(), round(price, 2), qty])

# Закупки в рознице через доставку (электронные чеки) сюда НЕ генерируются:
# они добавляются отдельно из data/receipts.json скриптом tools/receipts_apply.py.
# Здесь только мониторинг цен розницы — ориентир для средней цены по рынку.
retail = []  # мониторинг цен розницы: [itemId, supplierIdx, "YYYY-MM-DD", price]
for it in items:
    if random.random() < 0.05:
        continue
    chains = random.sample(RETAIL_IDS, k=min(len(RETAIL_IDS), random.randint(2, 3)))
    for c in chains:
        d = CUR_WEEK + timedelta(days=random.randint(0, 5))
        price = it["basePrice"] * sup_factor[c] * random.uniform(0.93, 1.08)
        retail.append([it["id"], sup_idx[c], d.isoformat(), round(price, 2)])

data = {
    "meta": {
        "title": "Анализ поставщиков",
        "generatedAt": "2026-12-26T11:00:00+03:00",
        "weekStart": CUR_WEEK.isoformat(),
        "weekEnd": (CUR_WEEK + timedelta(days=6)).isoformat(),
        "demo": True,
        "demoNote": "Цены, поставщики и история закупок — примерные, для демонстрации структуры; розничные закупки через доставку показаны как чеки",
    },
    "tsekhs": TSEKHS,
    "groups": GROUPS,
    "suppliers": [{"id": s["id"], "name": s["name"], "kind": s["kind"]} for s in SUPPLIERS],
    "items": [{"id": it["id"], "name": it["name"], "tsekh": it["tsekh"],
               "group": it["group"], "unit": it["unit"], "weeklyQty": it["weeklyQty"]}
              for it in items],
    "purchases": purchases,
    "retail": retail,
}

out = "src/data.js"
with open(out, "w", encoding="utf-8") as f:
    f.write("window.SUPPLY_DATA = ")
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    f.write(";\n")

print("items:", len(items), "purchases:", len(purchases), "retail:", len(retail))
from collections import Counter
print("by tsekh:", Counter(it["tsekh"] for it in items))
print("groups:", len({(it["tsekh"], it["group"]) for it in items}))
