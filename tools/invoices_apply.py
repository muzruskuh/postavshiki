# -*- coding: utf-8 -*-
"""Заменяет демо-опт реальными закупками из data/invoices.json (УПД, счета-фактуры, счета).

Запускать ПОСЛЕ tools/gen_data.py, tools/receipts_apply.py и tools/retail_apply.py.
- Удаляет демо-оптовых поставщиков и их закупки, пересчитывает индексы поставщиков.
- Добавляет реальных поставщиков (ООО ЛАКТА, ООО ЛИМА, ПК Коломенский, Атлантида, ТД Айсберри,
  ФУДМАКС, Триал Маркет, Мир фруктов) и новые позиции справочника.
- Цена закупки — с НДС (как в счетах): сумма с налогом / количество в базовой единице позиции.
- Где одна позиция справочника есть в двух цехах (мука, сахар, масло, лимон, мята и др.),
  закупка делится пропорционально примерному недельному потреблению (weeklyQty).
"""
import json
import os
from datetime import date

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_JS = os.path.join(BASE, "src", "data.js")
INV_JSON = os.path.join(BASE, "data", "invoices.json")

REAL_SUPPLIERS = [
    {"id": "lakta", "name": "ООО «ЛАКТА»", "inn": "9729332628"},
    {"id": "lima", "name": "ООО «ЛИМА»", "inn": "9724236230"},
    {"id": "kolom", "name": "ПК «Коломенский»", "inn": "5070014937"},
    {"id": "atlantida", "name": "ООО «Атлантида»", "inn": "9704009944"},
    {"id": "iceberry", "name": "ТД «Айсберри»", "inn": "7730533854"},
    {"id": "fudmax", "name": "ООО «ФудМакс»", "inn": "5027054750"},
    {"id": "trial", "name": "Триал Маркет", "inn": "7715270424"},
    {"id": "mirfrukt", "name": "ООО «Мир фруктов»", "inn": "9717185908"},
]

NEW_GROUPS = [
    {"id": "icecream", "name": "Мороженое", "img": "g-icecream.jpg", "after": "frozen"},
]


def o(name, tsekh=None, factor=1.0):
    """Существующая позиция справочника (при необходимости — с уточнением цеха)."""
    return ("one", name, tsekh, factor)


def sp(targets, factor=1.0):
    """Несколько позиций одного названия в разных цехах: делим по weeklyQty."""
    return ("split", targets, factor)


def nw(name, tsekh, group, unit, factor=1.0):
    """Новая позиция справочника."""
    return ("new", name, tsekh, group, unit, factor)


def sk():
    return ("skip",)


# ── соответствие «строка документа → позиция справочника» ────────────────────
MAP = {
    # ===== ЛАКТА =====
    'Масло сливочное "ЛАВ ПРОДУКТ" 82,5% 500г': sp([("Масло сливочное 82,5%", "kitchen"),
                                                     ("Масло сливочное 82,5%", "confectioner")], 0.5),
    'Вода BonAqua 0,5 л без газа': o("Вода BonAqua 0,5 л б/г"),
    'Вода BonAqua 0,5 л с газом': o("Вода BonAqua 0,5 л газ"),
    'Вода Святой Источник 1,5 л с/г': o("Вода Святой Источник 1,5 л газ"),
    'Кетчуп томатный "HEINZ" 0,8 кг пл/б': o("Кетчуп томатный", factor=0.8),
    'Кока-кола 0,25 л ст/б': nw("Кока-Кола 0,25 л ст/б", "bar", "drinks", "шт"),
    'Масло оливковое DE CECCO EXTRA VIRGIN 1 л ст/б': nw("Масло оливковое Extra Virgin 1 л", "kitchen", "sauces", "л"),
    'Молоко сгущенное с сахаром "Рогачев" 270 г мягк. уп': sp([("Молоко сгущённое", "confectioner"),
                                                                 ("Молоко сгущённое", "bar")], 0.27),
    'Напиток соевый банановый Alpro 1 л': nw("Напиток соевый банановый Alpro 1 л", "bar", "dairy", "шт"),
    'Сливки Петмол 11% 0,5 л': o("Сливки 11%", "bar", factor=0.5),
    'Сливки Петмол 33% 1 л': sp([("Сливки 33%", "kitchen"), ("Сливки 33% (Петмол)", "confectioner")], 1.0),
    'Сок Добрый апельсин 1л': o("Сок апельсин 1 л"),
    'Сок Добрый томатный 1 л': o("Сок томатный 1 л"),
    'Сок Добрый персик 1л': nw("Сок персик 1 л", "bar", "drinks", "шт"),
    'Сок Добрый яблоко 1л': o("Сок яблоко 1 л"),
    'Сок "J-7" Вишня 0,97 л': o("Сок вишня 0,97 л"),
    'Сок "J-7" Грейпфрут 0,97 л': o("Сок грейпфрут 0,97 л"),
    'Сыр Маскарпоне "Гальбани" 80% 0,5 кг': o("Сыр маскарпоне", "confectioner", factor=0.5),
    'Сыр мини моцарелла Galbani 150 г': o("Сыр моцарелла", "kitchen", factor=0.15),
    'Сыр Пармезан Джугас': o("Сыр пармезан", "kitchen"),
    'Сыр творожный Креметте Профес 2,2 кг': o("Сыр креметте", "confectioner", factor=2.2),
    'Томатная паста "Помидорка" 770 г ж/б': o("Томатная паста", "kitchen", factor=0.77),
    'Сыр Фетакса "Hochland" 60% 0,4 кг': o("Сыр фета", "kitchen", factor=0.4),
    'Крем взбитый У-ЛА-ЛА 24% 250 г': o("Сливки взбитые (баллон)", "bar"),
    'Маслины б/к целые ж/б 280 гр': nw("Маслины б/к 280 г", "kitchen", "grocery", "шт"),

    # ===== ЛИМА =====
    'Ветчина из индейки "Империя вкуса" 0,8 кг': nw("Ветчина из индейки «Империя вкуса»", "kitchen", "meatprod", "кг", 0.8),
    'Вишня коктейльная красная с веточкой "DELCOFF" 720 мл': o("Вишня коктейльная 720 мл", "kitchen"),
    'Крахмал картофельный "Славная трапеза" 0,5 кг': o("Крахмал картофельный", "confectioner", factor=0.5),
    'Крупа гречка ядрица 800 г': o("Гречка ядрица", "kitchen", factor=0.8),
    'Мука пшеничная в/с "Макфа" 2 кг': sp([("Мука пшеничная в/с", "kitchen"), ("Мука пшеничная в/с", "confectioner")], 2.0),
    'Орех грецкий очищенный': o("Орех грецкий очищенный", "confectioner"),
    'Пакет для мусора 240 л 45шт/рул': o("Пакеты для мусора 240 л", "kitchen"),
    'Пакет фасовочный 18*27 1000 шт / уп': nw("Пакеты фасовочные 18×27", "kitchen", "pack", "уп"),
    'Перчатки одноразовые ВИНИЛОВЫЕ L 100 шт/уп': nw("Перчатки виниловые L", "kitchen", "pack", "уп"),
    'Перчатки одноразовые ВИНИЛОВЫЕ М 100 шт/уп': nw("Перчатки виниловые M", "kitchen", "pack", "уп"),
    'Сахарный песок 0,9 кг': sp([("Сахар-песок", "kitchen"), ("Сахар-песок", "confectioner")], 0.9),
    'Сироп Гренадин "SUPERFOOD" 1 л': o("Сироп гренадин"),
    'Сироп Клубника "SUPERFOOD" 1 л': o("Сироп клубника"),
    'Молокосодержащий пр-т с змж "Альпийская Коровка" 20% 500 г': nw("Молокосодержащий продукт с змж «Альпийская Коровка» 20% 500 г", "confectioner", "dairy", "шт"),
    'Соль повар. Экстра 1 кг': o("Соль поваренная", "kitchen"),
    'Соус соевый "Sen Soy" 1 л.': o("Соус соевый", "kitchen"),
    'Специи Корица палочки': o("Корица палочки", "bar"),
    'Хрен столовый "Дядя Ваня" 140 г ст/б': o("Хрен столовый", "kitchen", factor=0.14),
    'Чернослив б/к': o("Чернослив б/к", "kitchen"),
    'Шпажки бамбуковые с узелком 9см 100 шт': nw("Шпажки бамбуковые 9 см 100 шт", "kitchen", "pack", "уп"),
    'Апельсины крупные': o("Апельсин", "bar"),
    'Грейпфрут красный': o("Грейпфрут красный", "bar"),
    'Редис Дайкон': nw("Редис Дайкон", "kitchen", "veg", "кг"),
    'Лимон': sp([("Лимон", "confectioner"), ("Лимон", "bar")], 1.0),
    'Мята имп.срезанная': sp([("Мята свежая", "confectioner"), ("Мята свежая", "bar")], 1.0),
    'Бананы': o("Банан", "bar"),
    'Облепиха вес. с/м': sp([("Облепиха с/м", "kitchen"), ("Облепиха с/м", "bar")], 1.0),
    'Вафельная крошка "Каллебаут" 2,5 кг': o("Вафельная крошка", "confectioner", factor=2.5),
    'Глюкоза сироп 1 кг': o("Глюкозный сироп", "confectioner"),
    'Желатин пищевой в листах 1 кг': o("Желатин листовой", "confectioner"),
    'Кислота лимонная 1 кг': o("Кислота лимонная", "bar"),
    'Макароны Макфа Спиральки 400 г': nw("Макароны спиральки", "kitchen", "grocery", "кг", 0.4),
    'Макароны Макфа Спагетти 400 г': o("Макароны спагетти", "kitchen", factor=0.4),
    'Медовый продукт 0,9 кг пл/б': nw("Медовый продукт", "kitchen", "grocery", "кг", 0.9),
    'Молоко кокосовое "Planto" Proffessionals 1 л': o("Молоко кокосовое 1 л", "bar"),
    'Орех кедровый очищенный': nw("Орех кедровый очищенный", "confectioner", "grocery", "кг"),
    'Орех Миндаль лепестки': o("Миндаль лепестки", "confectioner"),
    'Сахарная пудра "Спайс-Эксперт" 1 кг': o("Сахарная пудра", "confectioner"),
    'Сироп Карамель "SUPERFOOD" 1 л': o("Сироп карамель"),
    'Сироп Карамель соленая "SUPERFOOD" 1 л': o("Сироп карамель солёная"),
    'Сироп Лимон "SUPERFOOD" 1 л': o("Сироп лимон"),
    'Сироп Яблоко зеленое "SUPERFOOD" 1 л': nw("Сироп яблоко", "bar", "syrup", "л"),
    'Сироп Маракуйя "SUPERFOOD" 1 л': o("Сироп маракуйя"),
    'Сироп Лаванда "SUPERFOOD" 1л': o("Сироп лаванда"),
    'Сироп Лимонный сок "Роял Кейн" 1л': o("Сироп лимонный сок «Роял Кейн»"),
    'Имбирь корень': o("Имбирь корень", "bar"),
    'Киви': o("Киви", "bar"),
    'Яблоки Гренни Смит (бушель)': sp([("Яблоки Гренни Смит", "confectioner"), ("Яблоко Гренни Смит", "bar")], 1.0),
    'Базилик зеленый срезанный': o("Базилик зелёный", "bar"),
    'Бекон с/к нарезка 500 гр': o("Бекон сырокопчёный", "kitchen", factor=0.5),
    'Клубника вес. с/м': sp([("Клубника с/м", "kitchen"), ("Клубника с/м", "bar")], 1.0),
    'Бульон Грибной Knorr 2 кг': nw("Бульон грибной сухой", "kitchen", "grocery", "уп"),
    'Бульон Говяжий Knorr 2 кг': o("Бульон говяжий сухой", "kitchen"),
    'Дрожжи сухие САФ-МОМЕНТ 11 г.': nw("Дрожжи сухие САФ-Момент 11 г", "kitchen", "grocery", "шт"),
    'Мука миндальная': o("Миндальная мука", "confectioner"),
    'Оливки б/к ж/б 280 г': nw("Оливки б/к 280 г", "kitchen", "grocery", "шт"),
    'Пакет-майка 30*55 100 шт/уп': sk(),
    'Специи Корица молотая': nw("Корица молотая", "kitchen", "sauces", "кг"),
    'Шоколад "Каллебаут" белый 25,9% (галеты круглые) 2,5 кг': o("Шоколад Callebaut белый 25,9%", "confectioner", factor=2.5),
    'Шоколад "Каллебаут" горький 70% какао (галеты круглые) 2,5 кг': nw("Шоколад Callebaut тёмный 70%", "confectioner", "conf", "кг", 2.5),
    'Груша Пакхам': o("Груша Пакхам", "bar"),
    'Клюква весовая садовая (КРУПНАЯ) с/м': nw("Клюква с/м", "kitchen", "frozen", "кг"),
    'Смородина черная с/м вес.': o("Смородина чёрная с/м", "kitchen"),
    'Черника мелкая ЛЮКС вес. с/м': nw("Черника с/м", "kitchen", "frozen", "кг"),
    'Зефир для костра Marshmallows цветной фруктовый мини 200 гр ГУАНДИ': o("Маршмеллоу мини", "bar", factor=0.2),
    'Какао "Золотой ярлык" 0,1 кг': sp([("Какао-порошок", "confectioner"), ("Какао-порошок", "bar")], 0.1),
    'Молоко миндальное Alpro Proffessionals 1 л': o("Молоко миндальное 1 л", "bar"),
    'Сахар порционный (500 шт*5 г)': nw("Сахар порционный 500 шт × 5 г", "bar", "hot", "уп"),
    'Сироп Банан "SUPERFOOD" 1 л': nw("Сироп банан", "bar", "syrup", "л"),
    'Сироп Блю Кюрасао "SUPERFOOD" 1 л': o("Сироп блю кюрасао"),
    'Сироп Ваниль "SUPERFOOD" 1 л': o("Сироп ваниль"),
    'Соус сладкий Ваниль 1 кг': nw("Соус сладкий ваниль", "bar", "syrup", "кг"),
    'Соус сладкий Шоколадный пл/б 1 кг': nw("Соус сладкий шоколадный", "bar", "syrup", "кг"),
    'Специи Бадьян целый весовой': nw("Бадьян", "kitchen", "sauces", "кг"),
    'Специи Паприка сладкая': o("Паприка сладкая", "kitchen"),
    'Специи Перец душистый горошек': nw("Перец душистый горошком", "kitchen", "sauces", "кг"),
    'Специи Чеснок гранулированый': nw("Чеснок гранулированный", "kitchen", "sauces", "кг"),
    'Филе сельди "Матиас" 250 г оригинал пл/у': o("Сельдь слабосолёная", "kitchen", factor=0.25),
    'Хлопья овсяные "Геркулес экстра" 1 кг': nw("Хлопья овсяные «Геркулес»", "kitchen", "grocery", "кг"),
    'Ананасы Голд': nw("Ананас (весовой)", "bar", "fruit", "кг"),
    'Лайм': o("Лайм", "bar"),

    # ===== КОЛОМЕНСКИЙ =====
    'медовуха "маринкина башня с клюквой"': nw("Медовуха «Маринкина башня» с клюквой", "bar", "drinks", "шт"),

    # ===== АТЛАНТИДА =====
    'Филе Судака н/шк 300+ 5% 1/10 Фрибой': o("Судак филе с/м", "kitchen"),
    'Креветки тигровые очищ с хвостом С/М 26-30 7% к/к 1/10 Индия': o("Креветки очищенные с/м", "kitchen"),
    'Филе Трески б/шк ГОСТ IQF 1/10 MFG Фрибой (ДВ)': o("Треска филе с/м", "kitchen"),
    'Лосось (сёмга) 6-7 вес Чили': o("Лосось атлантический с/м", "kitchen"),

    # ===== ТД АЙСБЕРРИ (новая группа «Мороженое») =====
    'BM-1846 Мор. Филевск развесное плом ван Ваниль бурбон гастр 2200х1 ФС': nw("Мороженое «Филевское» пломбир ваниль 2,2 кг", "bar", "icecream", "шт"),
    'BM-1107 Морож Айсберри развесное слив с аром дыни 2200*1': nw("Мороженое «Айсберри» сливочное с ароматом дыни 2,2 кг", "bar", "icecream", "шт"),
    'BM-1845 Морож Филевское развесное слив с клубникой гастр 2200х1 ФС': nw("Мороженое «Филевское» сливочное с клубникой 2,2 кг", "bar", "icecream", "шт"),
    'BM-1137 Морож развесное плом/фисташ с кешью гастр 2200*1': nw("Мороженое «Филевское» пломбир-фисташка с кешью 2,2 кг", "bar", "icecream", "шт"),
    'BM-1844 Мор Филевское развесное плом шок с кус шокол гастр 2200х1 ФС': nw("Мороженое «Филевское» пломбир шоколадный с кусочками шоколада 2,2 кг", "bar", "icecream", "шт"),

    # ===== ФУДМАКС =====
    'Миксовка смесь': nw("Миксовка смесь", "kitchen", "frozen", "кг"),
    'Компотная смесь': o("Компотная смесь", "kitchen"),

    # ===== ТРИАЛ МАРКЕТ =====
    'Салфетки бумажные 1сл 24x24 100л/упак белые Лилия': nw("Салфетки бумажные «Лилия» 100 шт/уп", "kitchen", "pack", "уп"),
    'Салфетки бумажные 1сл 24x24 100л/упак Focus Эконом/Чойс/Economic choice белые (509044)': nw("Салфетки бумажные Focus 100 шт/уп", "kitchen", "pack", "уп"),
    'Полотенце бумажное VcJop 1сл 200л/упак Focus Smart (50204108)': nw("Полотенце бумажное Focus 200 л/уп", "kitchen", "pack", "уп"),
    'Полотенце бумажное VcJop 1сл 200л/упак Focus Смарт (50204108)': o("Полотенце бумажное Focus 200 л/уп", "kitchen"),
    'Крышка PP СП 139x102мм, прозрачная': nw("Крышка PP 139×102 мм", "kitchen", "pack", "шт"),
    'Бумажные покрытия для унитаза 250 шт/упак 1/2 слож': nw("Покрытия для унитаза 250 шт/уп", "kitchen", "pack", "уп"),
    'Бумажные покрытия для унитаза 250шт/упак Veiro (SC300)': o("Покрытия для унитаза 250 шт/уп", "kitchen"),
    'Белизна 1,0л Нева': nw("Белизна 1 л", "kitchen", "pack", "шт"),
    'Белизна 1,0л К': o("Белизна 1 л", "kitchen"),
    'Средство для мытья стекол 500мл Help курок': nw("Средство для мытья стёкол 500 мл", "kitchen", "pack", "шт"),
    'Контейнер PP СП 350мл 139x102x45мм прямоугольный, прозрачный (N)': nw("Контейнер PP 350 мл", "kitchen", "pack", "шт"),
    'Контейнер PP СП 500мл 139x102x60мм прямоугольный прозрачный (N)': nw("Контейнер PP 500 мл", "kitchen", "pack", "шт"),
    'Стакан бумажный 2сл 350 (410) мл d=90 мм для горячего крефт': nw("Стакан бумажный 350 мл", "kitchen", "pack", "шт"),
    'Стакан бумажный 2сл 450 (525) мл d=90 мм для горячего крефт': nw("Стакан бумажный 450 мл", "kitchen", "pack", "шт"),
    'Пакет мусорный 240л ПВД 80мкм черный смарт/(smart)': o("Пакеты для мусора 240 л", "kitchen", factor=1.0 / 45.0),
    'Соусница PP 50мл с крышкой NEW (A3C) (смарт/smart)': nw("Соусница PP 50 мл", "kitchen", "pack", "шт"),
    'Средство для мытья посуды 5л Золушка лимон ПЭТ': nw("Средство для мытья посуды 5 л", "kitchen", "pack", "шт"),
    'Трубочки для коктейля гофрир. d=5мм l=240мм черные 1000шт/упак': nw("Трубочки для коктейля гофрированные 1000 шт/уп", "kitchen", "pack", "уп"),
    'Трубочки для коктейля прямые d=8мм l=210мм черные Complement 250шт/упак': nw("Трубочки для коктейля прямые 250 шт/уп", "kitchen", "pack", "уп"),
    'Ланч-бокс ВПС 1 деление 247x210x58мм черный (100шт/уп) (Б)': nw("Ланч-бокс ВПС 247×210×58 мм", "kitchen", "pack", "уп"),
    'Средство для мытья сантехники 1,0л Доместос Проф/PROF': nw("Средство для сантехники Доместос 1 л", "kitchen", "pack", "шт"),
    'Контейнер бумажный Complement для горячего 440 мл, d=97 мм, двухсторонний крафт': nw("Контейнер бумажный Complement 440 мл", "kitchen", "pack", "шт"),
    'Крышка пластиковая PP d=97 мм Complement плоская': nw("Крышка PP d=97 мм", "kitchen", "pack", "шт"),
    'Губка 95x65x33мм 5шт/упак с абразивом': nw("Губка с абразивом 5 шт/уп", "kitchen", "pack", "уп"),
    'Мочалка металлическая 30г 5 шт/уп Текстол/ТЕХТОР': nw("Мочалка металлическая 5 шт/уп", "kitchen", "pack", "уп"),

    # ===== МИР ФРУКТОВ =====
    'Салат Айсберг Иран шт.': nw("Салат Айсберг (кочан)", "kitchen", "veg", "шт"),
    'Лук зеленый Россия': o("Лук зелёный", "kitchen"),
    'Картофель белый Россия': o("Картофель", "kitchen"),
    'Лук красный Россия': o("Лук красный", "kitchen"),
    'Лук Россия': o("Лук репчатый", "kitchen"),
    'Морковь Россия': o("Морковь", "kitchen"),
    'Огурцы среднеплодные Россия': o("Огурцы свежие", "kitchen"),
    'Петрушка Россия вес.': o("Петрушка", "kitchen"),
    'Помидоры тепличные Россия': o("Помидоры", "kitchen"),
    'Помидоры Черри Россия (0,25)': o("Помидоры черри", "kitchen", factor=0.25),
    'Свекла Россия': o("Свёкла", "kitchen"),
    'Укроп вес. Россия': o("Укроп", "kitchen"),
    'Чеснок Узбекистан': o("Чеснок", "kitchen"),
    'Грибы шампиньоны (2,9) Россия': o("Шампиньоны", "kitchen"),
    'Паприка желтая Иран': o("Перец болгарский жёлтый", "kitchen"),
    'Паприка зеленая Иран': o("Перец болгарский зелёный", "kitchen"),
    'Паприка красная Иран вес.': o("Перец болгарский красный", "kitchen"),
}


def qround(q):
    if abs(q - round(q)) < 0.01:
        return int(round(q))
    return round(q, 2)


def main():
    src = open(DATA_JS, encoding="utf-8").read()
    prefix = "window.SUPPLY_DATA = "
    data = json.loads(src[len(prefix): src.rindex(";")])
    inv = json.load(open(INV_JSON, encoding="utf-8"))
    docs = inv["documents"]

    # 1. Удаляем демо-опт, пересчитываем индексы поставщиков
    real_ids = {s["id"] for s in REAL_SUPPLIERS}
    manual_opt_ids = {"dobrymyasnik"}  # опт из ручных записей, не из документов
    sups = data["suppliers"]
    demo_idx = set()
    real_old_idx = set()
    for i, s in enumerate(sups):
        if s["id"] in real_ids:
            real_old_idx.add(i)
        elif s.get("kind") == "opt" and s["id"] not in manual_opt_ids:
            demo_idx.add(i)
    keep = [i for i in range(len(sups)) if i not in demo_idx]
    remap = {old: new for new, old in enumerate(keep)}
    data["suppliers"] = [sups[i] for i in keep]
    data["purchases"] = [[p[0], remap[p[1]], p[2], p[3], p[4]]
                         for p in data["purchases"]
                         if p[1] in remap and p[1] not in real_old_idx]
    data["retail"] = [[r[0], remap[r[1]], r[2], r[3]] for r in data["retail"] if r[1] in remap]
    sup_idx = {s["id"]: i for i, s in enumerate(data["suppliers"])}
    for rs in REAL_SUPPLIERS:
        if rs["id"] not in sup_idx:
            data["suppliers"].append({"id": rs["id"], "name": rs["name"], "kind": "opt"})
            sup_idx[rs["id"]] = len(data["suppliers"]) - 1

    # 2. Новая группа и индекс позиций
    for g in NEW_GROUPS:
        if not any(x["id"] == g["id"] for x in data["groups"]):
            idx = next(i for i, x in enumerate(data["groups"]) if x["id"] == g["after"]) + 1
            data["groups"].insert(idx, {"id": g["id"], "name": g["name"], "img": g["img"]})
    by_nt = {(it["name"], it["tsekh"]): it for it in data["items"]}
    next_id = max(it["id"] for it in data["items"]) + 1
    created = {}          # item_id -> {item, qty, weeks}
    created_ids = []

    def get_item(name, tsekh=None):
        if tsekh is not None:
            it = by_nt.get((name, tsekh))
            if it is None:
                raise SystemExit("Нет позиции в справочнике: %s (%s)" % (name, tsekh))
            return it
        cand = [it for it in data["items"] if it["name"] == name]
        if len(cand) != 1:
            raise SystemExit("Неоднозначная/неизвестная позиция: %s (найдено %d)" % (name, len(cand)))
        return cand[0]

    def ensure_new(spec):
        nonlocal next_id
        _, name, tsekh, group, unit, _factor = spec
        key = (name, tsekh)
        it = by_nt.get(key)
        if it is None:
            it = {"id": next_id, "name": name, "tsekh": tsekh, "group": group,
                  "unit": unit, "weeklyQty": 0}
            next_id += 1
            data["items"].append(it)
            by_nt[key] = it
            created[it["id"]] = {"item": it, "qty": 0.0, "weeks": set()}
            created_ids.append(it["id"])
        return it

    # 3. Проверяем, что все строки документов покрыты маппингом
    missing = sorted({l["name"] for d in docs for l in d["lines"] if l["name"] not in MAP})
    if missing:
        print("НЕТ СОПОСТАВЛЕНИЯ для строк:")
        for n in missing:
            print("  ", n)
        raise SystemExit(1)

    # 4. Применяем документы
    agg = {}      # (item_id, sup, date) -> [qty, sum]
    applied_lines = 0
    skipped_lines = []
    doc_sum = {}

    def add(it, sup, dt, price, qty):
        key = (it["id"], sup, dt)
        a = agg.setdefault(key, [0.0, 0.0])
        a[0] += qty
        a[1] += price * qty
        if it["id"] in created:
            c = created[it["id"]]
            c["qty"] += qty
            c["weeks"].add(dt)

    for d in docs:
        if d["supplier_id"] not in sup_idx:
            raise SystemExit("Неизвестный поставщик: " + d["supplier_id"])
        sup = sup_idx[d["supplier_id"]]
        dt = d["date"]
        doc_sum[d["id"]] = 0.0
        for l in d["lines"]:
            spec = MAP[l["name"]]
            kind = spec[0]
            if kind == "skip":
                skipped_lines.append((d["id"], l["name"], l["gross"]))
                continue
            if kind == "new":
                it = ensure_new(spec)
                factor = spec[5]
                base_qty = l["qty"] * factor
                price = round(l["gross"] / base_qty + 1e-9, 2)
                add(it, sup, dt, price, base_qty)
                doc_sum[d["id"]] += l["gross"]
            elif kind == "one":
                _, name, tsekh, factor = spec
                it = get_item(name, tsekh)
                base_qty = l["qty"] * factor
                price = round(l["gross"] / base_qty + 1e-9, 2)
                add(it, sup, dt, price, base_qty)
                doc_sum[d["id"]] += l["gross"]
            elif kind == "split":
                _, targets, factor = spec
                items = [get_item(n, t) for n, t in targets]
                base_qty = l["qty"] * factor
                price = round(l["gross"] / base_qty + 1e-9, 2)
                w = [max(0.0, it["weeklyQty"]) for it in items]
                ws = sum(w) or len(items)
                for it, wi in zip(items, w):
                    part = base_qty * (wi / ws if sum(w) else 1.0 / len(items))
                    add(it, sup, dt, price, part)
                doc_sum[d["id"]] += l["gross"]
            else:
                raise SystemExit("Неизвестный тип сопоставления: %r" % (spec,))
            applied_lines += 1

    # 5. Записываем агрегированные закупки (цена — средняя по строке, с НДС)
    added = 0
    for (item_id, sup, dt), (q, s) in sorted(agg.items()):
        price = round(s / q + 1e-9, 2)
        data["purchases"].append([item_id, sup, dt, price, qround(q)])
        added += 1

    # 6. weeklyQty для новых позиций — среднее по неделям, где были закупки
    by_id = {it["id"]: it for it in data["items"]}
    for iid in created_ids:
        c = created[iid]
        it = c["item"]
        weeks = {date.fromisoformat(x).isocalendar()[:2] for x in c["weeks"]}
        avg = c["qty"] / max(1, len(weeks))
        it["weeklyQty"] = round(avg, 2) if it["unit"] in ("кг", "л") else max(1, int(round(avg)))

    # 7. Метаданные
    dates = sorted(d["date"] for d in docs)
    total_gross = round(sum(d["totals"]["gross"] for d in docs), 2)
    total_vat = round(sum((d["totals"]["vat"] or 0) for d in docs), 2)
    data["meta"]["demo"] = False
    data["meta"]["demoNote"] = (
        "Оптовые закупки — из реальных УПД, счетов-фактур и счетов поставщиков (октябрь–декабрь 2026). "
        "Розничные закупки — из электронных чеков и ручных записей. "
        "Мониторинг цен в рознице — реальные цены Яндекс Лавки на 2026-12-26; "
        "ВкусВилл, Лента, Перекрёсток и Пятёрочка цены не отдают (антибот)."
    )
    data["meta"]["invoices"] = {
        "documents": len(docs),
        "upd": sum(1 for d in docs if d["kind"] == "upd"),
        "invoices": sum(1 for d in docs if d["kind"] == "invoice"),
        "lines": sum(len(d["lines"]) for d in docs),
        "appliedLines": applied_lines,
        "skippedLines": [{"doc": a, "name": b, "gross": c} for a, b, c in skipped_lines],
        "totalGross": total_gross,
        "totalVat": total_vat,
        "period": [dates[0], dates[-1]],
        "suppliers": [s["name"] for s in REAL_SUPPLIERS],
        "itemsAdded": len(created_ids),
        "purchases": added,
        "source": "data/invoices.json (текст PDF + сканы); цены в data.js — с НДС",
    }
    if "retailMonitor" in data["meta"]:
        data["meta"]["retailMonitor"]["totalItems"] = len(data["items"])

    with open(DATA_JS, "w", encoding="utf-8") as f:
        f.write(prefix)
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    print("документов:", len(docs), "| строк:", data["meta"]["invoices"]["lines"],
          "| применено строк:", applied_lines, "| пропущено:", len(skipped_lines))
    print("закупок записано:", added, "| новых позиций:", len(created_ids),
          "| всего позиций:", len(data["items"]), "| поставщиков:", len(data["suppliers"]))
    from collections import Counter
    print("по поставщикам:", dict(Counter(data["suppliers"][p[1]]["name"] for p in data["purchases"] if data["suppliers"][p[1]]["kind"] == "opt")))
    print("сумма документов с НДС:", total_gross, "| в т.ч. НДС:", total_vat)


if __name__ == "__main__":
    main()
