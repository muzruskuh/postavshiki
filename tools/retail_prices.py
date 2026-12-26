# -*- coding: utf-8 -*-
"""Парсер розничных цен для мониторинга (data/retail_prices.json).

Берёт позиции из справочника src/data.js, ищет их аналоги в розничных сетях
и сохраняет цену на базовую единицу (кг / л / шт) с датой и ссылкой.

Рабочий источник сейчас один — Яндекс Лавка (lavka.yandex.ru): её страница
поиска отдаёт готовый HTML с JSON-состоянием (script#storedehydratedstate-data),
откуда берутся товары, цены и вес/объём упаковки.

ВкусВилл, Лента, Перекрёсток, Пятёрочка с этого IP закрыты антиботом
(401 Qrator / 403 / капча / блокировка X5) — проба пишется в sources,
данных оттуда нет.

Цена «на полке»:
  * обычная скидка (без категории discount_for_beginners) — currentPrice;
  * акция «−50% на первый заказ» (discountCategory == discount_for_beginners) —
    это не цена полки, берём oldPrice.

Запуск:
    python tools\\retail_prices.py               # все позиции, с кэшем запросов
    python tools\\retail_prices.py --refresh     # перезапросить, игнорируя кэш
    python tools\\retail_prices.py --only 0,19,46 --verbose
"""
import argparse
import hashlib
import json
import os
import re
import statistics
import sys
import time
from datetime import date, datetime

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_JS = os.path.join(BASE, "src", "data.js")
OUT_JSON = os.path.join(BASE, "data", "retail_prices.json")
CACHE_DIR = os.path.join(BASE, "data", "cache", "lavka")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9",
}

LAVKA_SEARCH = "https://lavka.yandex.ru/search?text={q}"
LAVKA_GOOD = "https://lavka.yandex.ru/good/{slug}"

STATE_RE = re.compile(r'<script id="storedehydratedstate-data"[^>]*>(.*?)</script>', re.S)
SIZE_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:кг|гр|г|мл|л|мм|см|шт|литр|литра|литров)\b\.?", re.I)
DIM_RE = re.compile(r"\d+\s*[х×xX]\s*\d+")
PCT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
BRAND_RE = re.compile(r"«([^»]+)»")
TOKEN_RE = re.compile(r"[a-zа-я0-9]+(?:[.,][0-9]+)?%?", re.I)

# Агрегаты (ru) для базовой единицы позиции
UNIT_GROUP = {"кг": "mass", "г": "mass", "гр": "mass",
              "л": "vol", "мл": "vol",
              "шт": "pcs", "уп": "pcs", "рул": "pcs"}
SKIP_UNITS = {"уп", "рул"}  # упаковка/рулоны не мониторим

# Слова-описания, которых может не быть в названии товара в сети
DESCRIPTOR_WORDS = {"свежие", "свежая", "свежий", "свежее",
                    "замороженная", "замороженный", "замороженное", "замороженные",
                    "быстрозамороженная"}

# Готовая еда / сладости / напитки — не аналоги сырья, даже если слова совпали
BAD_TITLE = re.compile(
    r"су-вид|маринад|в соусе|запеч|запек|панировк|гриль|шницель|отбивн|котлет|сушёное|сушеное"
    r"|крем-суп|шоколад|глазур|конфет|батончик|печенье|вафл|хлопья|смузи|десерт|торт|пирог"
    r"|пирожн|булочк|круассан|напиток|латте|капучино|мороженое|хрустящ|лимонад|протёрт|протерт"
    r"|сгущённ|сгущенн|детск|с 6 месяц|с 5 месяц|с 8 месяц|для похудения|витаминиз"
    r"|минеральн|лечебно|столовая|дольки|по-корейски|корейски|отварн|резан|смесь|микс"
    r"|брикет|гранул|нарезка|кусочки|кубики|кольца|полукольца|бруски|стик|цукаты|с бананом"
    r"|без сахара|плодово|унагранде|unagrande|низкокалорийн|молочный шоколад"
    r"|яблоко-вишня|яблоко-огурец|сояк|кукурузно|рисовой|с клюквой|с черносливом|салат\b|маринован"
    r"|семена|по-гурийски|тушён|тушен|с вешенк|фарширован|солянк|фри\b|картофельные|капуста молодая"
    r"|чипсы|снек|обжарен|жареный|жареное|жареные|гранулирован"
    r"|5yes|nemoloko|молочный мир|раф\b|planto|zinus|соево|шоколад|в сиропе|в соке|с мякотью"
    r"|пряный|пряная|с прован|с перцем|с имбирём|в рассоле|в томатн|глазир|в глазури|на палочк"
    r"|шоколадн|шоколадная|лимонада|для лимонада|ноль грамм|начинк|интенсив", re.I)

# Запрет слов-антагонистов в названии товара (если их нет в позиции)
ANTI = {
    "свежие": re.compile(r"солён|солен|маринован|сушён|сушен|копчён|копчен|варён|варен|заморож|с/м|фри|су-вид|гриль|запеч|краб", re.I),
    "белокочанная": re.compile(r"квашен|шинкован|тушён|тушен|по-гурийски", re.I),
    "капуста": re.compile(r"квашен|шинкован|тушён|тушен|по-гурийски", re.I),
    "свёкла": re.compile(r"отварн|варён|варен|салат|свекольн|драник", re.I),
    "свекла": re.compile(r"отварн|варён|варен|салат|свекольн|драник", re.I),
    "шампиньоны": re.compile(r"маринован|солён|солен|жарен|грибн|с вешенк", re.I),
    "чеснок": re.compile(r"солён|солен|сушён|сушен|гранул|зубчик", re.I),
    "картофель": re.compile(r"фри|дольки|чипсы|пюре|заморож|варён|варен|жарен|драник", re.I),
    "морковь": re.compile(r"корейск|варён|варен|заморож|солён|солен|маринован", re.I),
    "огурцы": re.compile(r"маринован|солён|солен|корнишон|консерв|дижон|квашен|копчён|копчен|«6 соток»|глобус|дяди ваня|лукашин|традиции вкуса|салат", re.I),
    "помидоры": re.compile(r"маринован|солён|солен|консерв|вялен|сушён|сушен|сок|паста|кетчуп|черри|сливовидн|бычье", re.I),
    "горчица": re.compile(r"дижон|баварск|медов|с мёдом|с медом|зернист|русск", re.I),
    "малина": re.compile(r"протёрт|протерт|варенье|пюре|джем|конфет|шоколад", re.I),
    "клубника": re.compile(r"шоколад|глазур|конфет|сушён|сушен|напиток|мороженое", re.I),
    "голубика": re.compile(r"шоколад|глазур|конфет|сушён|сушен|напиток|мороженое|варенье|пюре", re.I),
    "апельсин": re.compile(r"шоколад|конфет|сок|мят|пюре|цукат", re.I),
    "киви": re.compile(r"шоколад|конфет|сок|пюре|цукат", re.I),
    "лимон": re.compile(r"шоколад|конфет|сок|пюре|цукат|напиток|лимонад|вода|торт|пирог|выпечк|с цедрой", re.I),
    "руккола": re.compile(r"шоколад|паста|соус|песто|напиток", re.I),
    "гречка": re.compile(r"булгур|плов|каша быстрого|хлопья|кампания", re.I),
    "рис": re.compile(r"напиток|мука|бумага", re.I),
    "соль": re.compile(r"сахар|смесь|приправ", re.I),
    "сахар": re.compile(r"соль|соус|заменитель|стевия", re.I),
    "молоко": re.compile(r"шоколад|конфет|сгущён|сгущен|кокосов|миндальн|соев|овсян|сгущёнка", re.I),
    "яблоко": re.compile(r"сок|пюре|мармелад|шоколад|пастила", re.I),
    "яблоки": re.compile(r"сок|пюре|мармелад|шоколад|пастила", re.I),
    "сок": re.compile(r"нектар|морс|напиток дет", re.I),
    "курица": re.compile(r"тушка|бедр|окороч|крыл", re.I),
    "тушка": re.compile(r"филе|грудк|бедр|окороч|крыл|набор", re.I),
    "фарш": re.compile(r"котлет|биточк", re.I),
    "ванилин": re.compile(r"сахар|эссенц|экстракт|карамельн", re.I),
    "творог": re.compile(r"творожн(?:ый|ая|ое)\s+(?:сыр|продукт|масса|десерт)|сырок|творожок", re.I),
}

# Безопасные правила для отдельных позиций (начало названия позиции → regex к названию товара).
# Если первое слово позиции совпадает с ключом, товар обязан подходить под regex.
SAFE_RE = {
    "банан": re.compile(r"^бананы?\b(?!.*(?:шоколад|глазур|заморож|сушён|сушен|чипс|цукат))", re.I),
    "лайм": re.compile(r"^лайм\b", re.I),
    "ананас": re.compile(r"^ананас\b(?!.*(?:кубики|кусочки|кольца|полукольца|бруски|стик|цукаты|в сиропе|в соке|хрустящ|без сахара|чипс))", re.I),
    "фасоль стручковая": re.compile(r"фасол.*стручк.*заморож", re.I),
    "фасоль красная": re.compile(r"^фасол[ья]\b.*томатн.*бондюэль", re.I),
    "сыр фета": re.compile(r"фетакса|фета\b", re.I),
    "сыр дорблю": re.compile(r"дорблю|дор ?блю|dorblu", re.I),
    "сыр креметте": re.compile(r"креметт|cremette", re.I),
    "сок вишня": re.compile(r"^сок\s+(?:«[^»]+»\s+)?вишн", re.I),
    "сок яблоко": re.compile(r"^сок\s+(?:«[^»]+»\s+)?яблок", re.I),
    "сок апельсин": re.compile(r"^сок\s+(?:«[^»]+»\s+)?апельсин", re.I),
    "сок ананас": re.compile(r"^сок\s+(?:«[^»]+»\s+)?ананас", re.I),
    "сок грейпфрут": re.compile(r"^сок\s+(?:«[^»]+»\s+)?грейпфрут", re.I),
    "сок томатный": re.compile(r"^сок\s+(?:«[^»]+»\s+)?томат", re.I),
    "сок мультифрукт": re.compile(r"^сок.*мультифрукт", re.I),
    "вода газированная": re.compile(r"^вода\b.*газированн", re.I),
    "вода bonaqua": re.compile(r"bon ?aqua|бон ?аква", re.I),
    "кока-кола": re.compile(r"кока-кола|coca-cola", re.I),
    "шпинат замороженный": re.compile(r"шпинат.*заморож|заморож.*шпинат", re.I),
    "шоколад callebaut": re.compile(r"callebaut|каллебаут", re.I),
    "кофе зерновой": re.compile(r"кофе.*(в зёрнах|в зернах|зернов|жареный.*зерн)", re.I),
    "сыр моцарелла": re.compile(r"моцарелл", re.I),
    "сыр пармезан": re.compile(r"пармезан", re.I),
    "сыр маскарпоне": re.compile(r"маскарпоне", re.I),
    "сыр творожный с зеленью": re.compile(r"сыр.*творожн.*зелен|творожн.*сыр.*зелен", re.I),
    "краситель пищевой": re.compile(r"красител", re.I),
    "порошок для пмм": re.compile(r"порошок.*посудомоеч|порошок.*пмм", re.I),
}

# Вид позиции в кавычках-брэнде: если в позиции есть бренд, он должен быть в названии товара
# (только для строк с кавычками; исключения — родовые позиции, где кавычка не бренд)
BRAND_SKIP = {"маркет перекрёсток", "из лавки"}

# Маринованное/солёное не путаем со свежим (и наоборот)
PICKLED_RE = re.compile(r"маринован|солён|солен|корнишон|консерв|дижон|квашен|копчён|копчен", re.I)

# Синонимы для сопоставления (стемы)
ALIASES = {"кури": ("цыпл",), "цыпл": ("кури",)}

# Сети, которые пробуем, и их поисковые URL (для пробы доступности)
OTHER_CHAINS = {
    "vkusvill": ("ВкусВилл", "https://vkusvill.ru/search/?q=молоко"),
    "lenta": ("Лента", "https://lenta.com/search/?query=молоко"),
    "perekrestok": ("Перекрёсток", "https://www.perekrestok.ru/cat/search?search=молоко"),
    "pyat": ("Пятёрочка", "https://5ka.ru/search/?search=молоко"),
}


# ---------------------------------------------------------------- справочник

def load_items():
    src = open(DATA_JS, encoding="utf-8").read()
    data = json.loads(src[src.index("{"): src.rindex(";")])
    return data["items"]


# ---------------------------------------------------------------- запрос

def make_query(name):
    """Поисковый запрос из названия позиции: без размеров/упаковки и сокращений."""
    q = name
    q = q.replace("«", " ").replace("»", " ")
    q = re.sub(r"\([^)]*\)", " ", q)  # (Петмол) и т.п.
    q = DIM_RE.sub(" ", q)
    q = SIZE_RE.sub(" ", q)
    q = q.replace("с/м", " ").replace("б/к", " ").replace("в/с", " ").replace("х/к", " ")
    q = q.replace("ст/б", " ").replace("б/г", " ")
    q = re.sub(r"\b(?:свежи[йея]|свежая|свежее)\b", " ", q, flags=re.I)
    q = re.sub(r"\s+", " ", q).strip(" -,")
    return q.strip().lower()


def cache_path(query):
    h = hashlib.md5(query.encode("utf-8")).hexdigest()[:16]
    return os.path.join(CACHE_DIR, h + ".json")


def fetch_lavka(query, refresh=False, pause=1.2):
    """Возвращает {'address': str, 'products': [...]} для поискового запроса."""
    cp = cache_path(query)
    if not refresh and os.path.exists(cp):
        cached = json.load(open(cp, encoding="utf-8"))
        if cached.get("query") == query and cached.get("products") is not None:
            return cached
    url = LAVKA_SEARCH.format(q=requests.utils.quote(query))
    last = None
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.status_code != 200:
                last = "HTTP %s" % r.status_code
            else:
                m = STATE_RE.search(r.text)
                if not m:
                    last = "нет storedehydratedstate-data в ответе"
                else:
                    st = json.loads(m.group(1))
                    addr = ((st.get("currentAddress") or {}).get("fullAddress")
                            or (st.get("currentAddress") or {}).get("shortAddress") or "")
                    prods = []
                    seen = set()
                    for grp, lst in (st.get("products") or {}).items():
                        for p in lst or []:
                            if not isinstance(p, dict) or p.get("type") != "good":
                                continue
                            pid = p.get("id") or p.get("deepLink") or id(p)
                            if pid in seen:
                                continue
                            seen.add(pid)
                            prods.append(normalize_product(p))
                    out = {"query": query, "url": url, "address": addr,
                           "fetchedAt": datetime.now().isoformat(timespec="seconds"),
                           "products": prods}
                    os.makedirs(CACHE_DIR, exist_ok=True)
                    json.dump(out, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
                    time.sleep(pause)
                    return out
        except Exception as e:  # noqa
            last = "%s: %s" % (type(e).__name__, str(e)[:120])
        time.sleep(2 + attempt * 2)
    raise RuntimeError("Лавка: не удалось получить '%s': %s" % (query, last))


def normalize_product(p):
    dp = p.get("discountPricing") or {}
    beginners = dp.get("discountCategory") == "discount_for_beginners"
    cur = p.get("currentPrice")
    old = p.get("oldPrice")
    if beginners and old:
        price = float(old)       # цена полки: «−50% на первый заказ» не считаем
        shelf = float(cur) if cur else None
    else:
        price = float(cur if cur is not None else old) if (cur is not None or old is not None) else None
        shelf = float(cur) if cur is not None else None
    slug = p.get("deepLink")
    return {
        "title": p.get("longTitle") or p.get("title") or "",
        "amount": p.get("amount") or "",
        "price": price,
        "shelfPrice": shelf,
        "oldPrice": float(old) if old else None,
        "beginnerPromo": bool(beginners),
        "sticker": " ".join(s.get("text", "") for s in (p.get("stickersV2") or [])),
        "available": bool(p.get("available", True)),
        "url": (LAVKA_GOOD.format(slug=slug) if slug else None),
    }


# ---------------------------------------------------------------- разбор упаковки

def parse_amount(amount):
    """'75 г' -> (75.0, 'mass'); '1,4 кг' -> (1400.0, 'mass'); '1 л' -> (1000.0, 'vol'); '10 шт' -> (10.0,'pcs')"""
    if not amount:
        return None, None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(кг|гр|г|мл|л|шт|штук)", amount.lower())
    if not m:
        return None, None
    val = float(m.group(1).replace(",", "."))
    u = m.group(2)
    if u == "кг":
        return val * 1000.0, "mass"
    if u in ("г", "гр"):
        return val, "mass"
    if u == "л":
        return val * 1000.0, "vol"
    if u == "мл":
        return val, "vol"
    return val, "pcs"


def unit_price(amount, price, target_unit, title=""):
    """Цена за базовую единицу позиции (кг / л / шт) или None."""
    if price is None:
        return None
    val, grp = parse_amount(amount)
    tu = UNIT_GROUP.get(target_unit)
    # штучный товар (ананас, банан, лайм, зелень пучком) — явная «1 шт.» без веса не даёт цену за кг/л
    if re.search(r"\d\s*шт", amount or "") and grp == "pcs" and tu in ("mass", "vol"):
        return None
    if re.search(r"^\s*за\s+1\s*(кг|л)", amount or ""):
        return price if tu == "mass" or tu == "vol" else None
    if tu == "pcs":
        if target_unit == "шт":
            if grp == "pcs" and val:
                return price / val           # упаковка из N штук (яйца 10 шт)
            if grp is not None:
                return price                 # 1 упаковка = 1 шт (батон, сок, кофе)
            return None
        return None                           # уп / рул — не мониторим
    if grp is None or not val:
        return None
    if tu == "mass":
        grams = val if grp == "mass" else val  # мл/л условно = г/кг
        return price / (grams / 1000.0)
    if tu == "vol":
        ml = val if grp == "vol" else val      # г/кг условно = мл/л
        return price / (ml / 1000.0)
    return None


# ---------------------------------------------------------------- сопоставление

def strip_sizes(s):
    s = DIM_RE.sub(" ", s)
    s = SIZE_RE.sub(" ", s)
    return s


def norm_text(s):
    s = s.lower().replace("ё", "е")
    for ch in "«»()[]{}\"'":
        s = s.replace(ch, " ")
    for ab in ("с/м", "б/к", "в/с", "х/к", "ст/б", "б/г"):
        s = s.replace(ab, " ")
    s = strip_sizes(s)
    return s


def tokens(s, drop_descriptors=False):
    out = []
    for t in TOKEN_RE.findall(norm_text(s)):
        t = t.strip(".,")
        if not t:
            continue
        if "%" in t:
            out.append(t.replace(",", "."))
            continue
        if len(t) <= 2 and not re.search(r"\d", t):
            continue
        if t.isdigit():
            out.append(t)
            continue
        base = re.sub(r"(.)\1+", r"\1", t)       # руккола -> рукола
        if drop_descriptors and base in DESCRIPTOR_WORDS:
            continue
        out.append(base[:4] if len(base) > 4 else base)  # грубый стемминг
    return out


def pct_specs(s):
    return {m.replace(",", ".") + "%" for m in PCT_RE.findall(s)}


def item_sizes(name):
    """Явно указанные в названии позиции размеры: [(значение, группа)] в г / мл / шт."""
    n = name.lower().replace("ё", "е")
    out = []
    for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(кг|г|гр|мл|л|шт)\b", n):
        v = float(m.group(1).replace(",", "."))
        u = m.group(2)
        if u == "кг":
            out.append((v * 1000.0, "mass"))
        elif u in ("г", "гр"):
            out.append((v, "mass"))
        elif u == "л":
            out.append((v * 1000.0, "vol"))
        elif u == "мл":
            out.append((v, "vol"))
        else:
            out.append((v, "pcs"))
    return out


def size_ok(item_name, amount):
    """Если в названии позиции указан объём/вес/штуки, товар должен быть той же фасовки (±10%)."""
    sizes = [s for s in item_sizes(item_name) if not (s[1] == "pcs")]  # штуки в упаковке не сверяем
    if not sizes:
        return True
    val, grp = parse_amount(amount)
    if val is None or grp != sizes[0][1]:
        return False
    return abs(val - sizes[0][0]) <= 0.10 * sizes[0][0]


def brand_ok(item_name, title):
    """Если в позиции указан бренд в кавычках — он должен найтись в названии товара."""
    t = title.lower().replace("ё", "е")
    for b in BRAND_RE.findall(item_name):
        b = b.lower().replace("ё", "е").strip()
        if b in BRAND_SKIP:
            continue
        stem = re.sub(r"[«»\"'!]", "", b)
        stem = re.sub(r"(.)\1+", r"\1", stem)[:4]
        if stem and stem not in re.sub(r"(.)\1+", r"\1", t):
            return False
    return True


def match_score(item_name, title):
    """Доля совпавших слов позиции в названии товара (0..1), 0 — не подходит."""
    raw = item_name.lower()
    t = title.lower().replace("ё", "е")
    key = raw.strip()
    # 1) узкие правила для конкретной позиции — главнее общих
    for k, rx in SAFE_RE.items():
        if key == k or key.startswith(k + " "):
            return 1.0 if rx.search(title) else 0.0
    if not brand_ok(item_name, title):
        return 0.0
    # 2) замороженное / свежее не путаем
    if ("с/м" in raw or "заморож" in raw) and not re.search(r"заморож|с/м|морожен", t):
        return 0.0
    if "свеж" in raw and re.search(r"заморож|с/м|морожен", t):
        return 0.0
    if "свеж" in raw and PICKLED_RE.search(title):
        return 0.0
    # копчёное только для копчёных позиций (х/к, сырокопчёная, копчёности)
    if ("х/к" in raw or "копч" in raw) and not re.search(r"копчен", t):
        return 0.0
    if re.search(r"копчен", t) and "копч" not in raw and "х/к" not in raw:
        return 0.0
    # 3) готовая еда / сладости / напитки не аналог сырья
    m = BAD_TITLE.search(title)
    if m and m.group(0).lower() not in raw:
        return 0.0
    # 4) слова-антогонисты: свежие ≠ солёные/маринованные, капуста ≠ квашеная и т.п.
    for k, rx in ANTI.items():
        if k in raw and not rx.search(raw) and rx.search(title):
            return 0.0
    q_tok = tokens(item_name, drop_descriptors=True)
    if not q_tok:
        return 0.0
    c_tok = tokens(title)
    if not c_tok:
        return 0.0
    for spec in pct_specs(item_name):
        if spec not in pct_specs(title):
            return 0.0
    c_set = set(c_tok)

    def hit(q):
        if any(c.startswith(q) or q.startswith(c) for c in c_set):
            return True
        return any(c.startswith(a) for a in ALIASES.get(q, ()) for c in c_set)

    if not hit(q_tok[0]):
        return 0.0
    matched = sum(1 for q in q_tok if hit(q))
    return matched / len(q_tok)


# ---------------------------------------------------------------- проба сетей

def probe_other_chains():
    out = {}
    for key, (name, url) in OTHER_CHAINS.items():
        try:
            r = requests.get(url, headers=HEADERS, timeout=20, allow_redirects=True)
            t = r.text[:4000]
            low = t.lower()
            server = (r.headers.get("server") or "").lower()
            if r.status_code == 401 or "qrator" in server or "qauth" in low:
                status, detail = "blocked", "антибот Qrator, HTTP %s" % r.status_code
            elif r.status_code == 403:
                status, detail = "blocked", "HTTP 403 — доступ с этого IP запрещён"
            elif "проблемы со связью" in low or "проверьте настройки интернета" in low:
                status, detail = "blocked", "антибот X5 — IP заблокирован"
            elif "ботом" in low or "captcha" in low or "разверните картинку" in low:
                status, detail = "blocked", "капча-проверка"
            elif r.status_code == 200 and "молок" in low and ("price" in low or "₽" in low):
                status, detail = "ok", "HTTP 200"
            else:
                status, detail = "blocked", "HTTP %s, товаров в ответе нет (JS-заглушка)" % r.status_code
        except Exception as e:  # noqa
            status, detail = "error", "%s: %s" % (type(e).__name__, str(e)[:100])
        out[key] = {"name": name, "url": url, "status": status, "detail": detail,
                    "checkedAt": datetime.now().isoformat(timespec="seconds")}
    return out


# ---------------------------------------------------------------- основной цикл

def process_item(it, refresh=False, verbose=False):
    q = make_query(it["name"])
    res = {"itemId": it["id"], "item": it["name"], "unit": it["unit"], "query": q}
    if it["unit"] in SKIP_UNITS:
        res["skip"] = "упаковка/расходники — не мониторим"
        return res
    if not q:
        res["skip"] = "пустой запрос"
        return res
    try:
        data = fetch_lavka(q, refresh=refresh)
    except Exception as e:  # noqa
        res["error"] = str(e)
        return res
    res["address"] = data.get("address")
    candidates = []
    for p in data["products"]:
        if not p.get("available"):
            continue
        sc = match_score(it["name"], p["title"])
        if sc < 0.7:
            continue
        if not size_ok(it["name"], p["amount"]):
            continue
        up = unit_price(p["amount"], p["price"], it["unit"], p["title"])
        candidates.append({"title": p["title"], "amount": p["amount"], "score": round(sc, 2),
                           "price": p["price"], "shelfPrice": p["shelfPrice"],
                           "oldPrice": p["oldPrice"], "beginnerPromo": p["beginnerPromo"],
                           "sticker": p["sticker"], "url": p["url"],
                           "unitPrice": round(up, 2) if up else None})
    good = [c for c in candidates if c["unitPrice"]]
    if not good:
        res["matched"] = 0
        if verbose and candidates:
            res["rejected"] = [c["title"] + " / " + c["amount"] for c in candidates]
        return res
    prices = sorted(c["unitPrice"] for c in good)
    med = round(statistics.median(prices), 2)
    med_c = min(good, key=lambda c: abs(c["unitPrice"] - med))
    res.update({
        "matched": len(good),
        "unitPrice": med,
        "minUnitPrice": prices[0],
        "maxUnitPrice": prices[-1],
        "title": med_c["title"],
        "amount": med_c["amount"],
        "price": med_c["price"],
        "url": med_c["url"],
        "candidates": sorted(candidates, key=lambda c: (-c["score"], c["unitPrice"] or 0))[:8],
    })
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="id позиций через запятую")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--no-probe", action="store_true")
    args = ap.parse_args()

    items = load_items()
    if args.only:
        ids = {int(x) for x in args.only.split(",") if x.strip()}
        items = [it for it in items if it["id"] in ids]
    if args.limit:
        items = items[: args.limit]

    results = []
    ok = 0
    for n, it in enumerate(items, 1):
        r = process_item(it, refresh=args.refresh, verbose=args.verbose)
        results.append(r)
        if r.get("unitPrice"):
            ok += 1
            if args.verbose or args.only:
                print("%3d %-45s -> %8.2f /%-3s  (%s, %s)  [%s]" % (
                    it["id"], it["name"][:45], r["unitPrice"], it["unit"],
                    r["title"][:45], r["amount"], r["query"]))
        elif args.verbose or args.only:
            print("%3d %-45s -> нет  [%s] %s" % (it["id"], it["name"][:45], r["query"], r.get("error", "")))
        if n % 20 == 0:
            print("... %d/%d, найдено %d" % (n, len(items), ok), flush=True)

    sources = {}
    if not args.no_probe and not args.only:
        sources = probe_other_chains()

    out = {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "date": date.today().isoformat(),
        "sources": dict(sources, lavka={
            "name": "Яндекс Лавка", "status": "ok",
            "address": next((r.get("address") for r in results if r.get("address")), None),
            "queried": sum(1 for r in results if r.get("query") and not r.get("skip")),
        }),
        "summary": {"items": len(results), "matched": ok},
        "items": results,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    json.dump(out, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Готово: %d позиций, найдено %d; файл %s" % (len(results), ok, OUT_JSON))


if __name__ == "__main__":
    main()
