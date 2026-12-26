(function () {
  'use strict';

  var D = window.SUPPLY_DATA;
  var IMG = window.SUPPLY_IMG || {};
  var app = document.getElementById('app');

  function imgSrc(name) { return IMG[name] || ('img/' + name); }

  var esc = function (s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  };

  // ── форматирование ────────────────────────────────
  var fmtMoney = new Intl.NumberFormat('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  var fmtQty = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 1 });
  var MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
  var MONTHS_SHORT = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];

  function rub(v) { return fmtMoney.format(v) + ' ₽'; }
  function pctTxt(v) { return (v > 0 ? '+' : '') + fmtQty.format(Math.round(v * 10) / 10) + '%'; }
  function dmy(iso) { return iso.slice(8, 10) + '.' + iso.slice(5, 7) + '.' + iso.slice(0, 4); }
  function plural(n, one, few, many) {
    var n10 = n % 10, n100 = n % 100;
    if (n10 === 1 && n100 !== 11) return one;
    if (n10 >= 2 && n10 <= 4 && (n100 < 10 || n100 >= 20)) return few;
    return many;
  }

  // ── даты и недели ─────────────────────────────────
  function monday(iso) {
    var d = new Date(iso + 'T00:00:00Z');
    var wd = (d.getUTCDay() + 6) % 7;
    d.setUTCDate(d.getUTCDate() - wd);
    return d.toISOString().slice(0, 10);
  }
  function addDays(iso, n) {
    var d = new Date(iso + 'T00:00:00Z');
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
  }
  var W0 = monday(D.meta.weekStart);
  var W0E = addDays(W0, 6);
  var W1 = addDays(W0, -7);

  function weekLabel() {
    var a = new Date(W0 + 'T00:00:00Z'), b = new Date(W0E + 'T00:00:00Z');
    if (a.getUTCMonth() === b.getUTCMonth()) {
      return a.getUTCDate() + '–' + b.getUTCDate() + ' ' + MONTHS[b.getUTCMonth()] + ' ' + b.getUTCFullYear();
    }
    return a.getUTCDate() + ' ' + MONTHS[a.getUTCMonth()] + ' – ' + b.getUTCDate() + ' ' + MONTHS[b.getUTCMonth()] + ' ' + b.getUTCFullYear();
  }
  function weekShort() {
    var a = new Date(W0 + 'T00:00:00Z'), b = new Date(W0E + 'T00:00:00Z');
    return a.getUTCDate() + '–' + b.getUTCDate() + ' ' + MONTHS_SHORT[b.getUTCMonth()] + ' ' + b.getUTCFullYear();
  }
  function weekShortPrev() {
    var a = new Date(W1 + 'T00:00:00Z'), b = new Date(addDays(W1, 6) + 'T00:00:00Z');
    return a.getUTCDate() + '–' + b.getUTCDate() + ' ' + MONTHS_SHORT[b.getUTCMonth()];
  }

  // ── индексы данных ────────────────────────────────
  var tsekhById = {}, groupById = {}, itemById = {};
  D.tsekhs.forEach(function (t) { tsekhById[t.id] = t; });
  D.groups.forEach(function (g) { groupById[g.id] = g; });

  var items = D.items.map(function (i) {
    var it = { id: i.id, name: i.name, tsekh: i.tsekh, group: i.group, unit: i.unit, weeklyQty: i.weeklyQty };
    itemById[it.id] = it;
    return it;
  });

  var byItem = items.map(function () { return { purch: [], retail: [] }; });
  D.purchases.forEach(function (p) {
    byItem[p[0]].purch.push({ sup: p[1], date: p[2], price: p[3], qty: p[4] });
  });
  D.retail.forEach(function (r) {
    byItem[r[0]].retail.push({ chain: r[1], date: r[2], price: r[3] });
  });

  // ── расчёт по товару ──────────────────────────────
  var calcCache = {};
  function calc(id) {
    if (calcCache[id]) return calcCache[id];
    var b = byItem[id];
    var perSup = {};
    b.purch.forEach(function (p) {
      (perSup[p.sup] = perSup[p.sup] || []).push(p);
    });
    var supPrices = [];
    var latest = null;
    Object.keys(perSup).forEach(function (k) {
      var arr = perSup[k].slice().sort(function (a, b2) { return a.date < b2.date ? -1 : a.date > b2.date ? 1 : 0; });
      var last = arr[arr.length - 1];
      var prev = arr.length > 1 ? arr[arr.length - 2] : null;
      var sup = Number(k);
      supPrices.push({
        sup: sup,
        kind: D.suppliers[sup].kind,
        price: last.price,
        date: last.date,
        prevPrice: prev ? prev.price : null,
        deltaPct: prev ? (last.price / prev.price - 1) * 100 : null
      });
      if (!latest || last.date > latest.date || (last.date === latest.date && last.price < latest.price)) {
        latest = { price: last.price, date: last.date, sup: sup };
      }
    });
    supPrices.sort(function (a, b2) { return a.price - b2.price || a.sup - b2.sup; });

    var purchased = {};
    supPrices.forEach(function (s) { purchased[s.sup] = 1; });
    var perChain = {};
    b.retail.forEach(function (r) {
      if (purchased[r.chain]) return; // по этой сети уже есть чек о закупке
      var cur = perChain[r.chain];
      if (!cur || r.date > cur.date) perChain[r.chain] = r;
    });
    var retail = Object.keys(perChain).map(function (k) {
      var r = perChain[k];
      return { chain: r.chain, price: r.price, date: r.date };
    }).sort(function (a, b2) { return a.price - b2.price; });

    var parts = supPrices.map(function (s) { return s.price; }).concat(retail.map(function (r) { return r.price; }));
    var marketAvg = parts.length ? parts.reduce(function (a, b2) { return a + b2; }, 0) / parts.length : null;

    var res = { supPrices: supPrices, retail: retail, latest: latest, marketAvg: marketAvg };
    calcCache[id] = res;
    return res;
  }

  // ── индекс цен за неделю к прошлой неделе ─────────
  function weekIndex(ids, supFilter) {
    var curS = 0, base = 0, n = 0;
    for (var i = 0; i < ids.length; i++) {
      var purch = byItem[ids[i]].purch;
      var cs = 0, cq = 0, ps = 0, pq = 0;
      for (var j = 0; j < purch.length; j++) {
        var p = purch[j];
        if (supFilter != null && p.sup !== supFilter) continue;
        var w = monday(p.date);
        if (w === W0) { cs += p.price * p.qty; cq += p.qty; }
        else if (w === W1) { ps += p.price * p.qty; pq += p.qty; }
      }
      if (cq > 0 && pq > 0) {
        n++;
        curS += cs;
        base += (ps / pq) * cq;
      }
    }
    return n && base > 0 ? { pct: (curS / base - 1) * 100, n: n } : null;
  }

  function idsOf(pred) {
    var out = [];
    for (var i = 0; i < items.length; i++) if (pred(items[i])) out.push(items[i].id);
    return out;
  }

  // ── закупки текущей недели ────────────────────────
  var weekRows = [];
  D.purchases.forEach(function (p) {
    if (monday(p[2]) === W0) {
      weekRows.push({ item: p[0], sup: p[1], date: p[2], price: p[3], qty: p[4], sum: p[3] * p[4] });
    }
  });
  weekRows.sort(function (a, b) {
    return a.date < b.date ? -1 : a.date > b.date ? 1 : a.sup - b.sup || itemById[a.item].name.localeCompare(itemById[b.item].name, 'ru');
  });

  // ── кусочки разметки ──────────────────────────────
  function crumbs(arr) {
    return '<nav class="crumbs" aria-label="Навигация">' + arr.map(function (c, i) {
      var sep = i ? '<span class="crumbs__sep">/</span>' : '';
      return sep + (c.href ? '<a href="' + c.href + '">' + esc(c.label) + '</a>' : '<span aria-current="page">' + esc(c.label) + '</span>');
    }).join('') + '</nav>';
  }

  function tile(o) {
    return '<a class="tile ' + (o.size || '') + '" href="' + o.href + '">' +
      '<img class="tile__img" src="' + imgSrc(o.img) + '" alt="" loading="lazy">' +
      '<span class="tile__shade"></span>' +
      (o.count != null ? '<span class="tile__count">' + o.count + ' ' + plural(o.count, 'позиция', 'позиции', 'позиций') + '</span>' : '') +
      '<span class="tile__body">' +
        (o.kicker ? '<span class="tile__kicker">' + esc(o.kicker) + '</span>' : '') +
        '<span class="tile__title">' + esc(o.title) + '</span>' +
        (o.sub ? '<span class="tile__sub">' + esc(o.sub) + '</span>' : '') +
      '</span></a>';
  }

  function deltaChip(pct) {
    if (pct === null || pct === undefined) return '<span class="delta delta--flat">первая закупка</span>';
    var r = Math.round(pct * 10) / 10;
    if (r > 0) return '<span class="delta delta--up">' + pctTxt(pct) + ' <span aria-hidden="true">↑</span></span>';
    if (r < 0) return '<span class="delta delta--down">' + pctTxt(pct) + ' <span aria-hidden="true">↓</span></span>';
    return '<span class="delta delta--flat">0,0% <span aria-hidden="true">→</span></span>';
  }

  function chip(pct, extra) {
    var r = pct === null || pct === undefined ? null : Math.round(pct * 10) / 10;
    var cls = r === null ? 'flat' : r > 0 ? 'up' : r < 0 ? 'down' : 'flat';
    var txt = r === null ? 'нет данных' : pctTxt(pct) + ' ' + (r > 0 ? '↑' : r < 0 ? '↓' : '→');
    return '<span class="chip chip--' + cls + (extra ? ' ' + extra : '') + '">' + txt + '</span>';
  }

  function notFound() {
    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Страница не найдена' }]) +
      '<div class="pagehead"><h1>Страница не найдена</h1></div>' +
      '<div class="statebox">Такого раздела нет. <a href="#/">Вернуться на главную</a></div>';
  }

  // ── главная ───────────────────────────────────────
  function renderHome() {
    return '<section class="hero">' +
      '<p class="eyebrow">Неделя ' + esc(weekLabel()) + '</p>' +
      '<h1>Анализ поставщиков</h1>' +
      '<p class="lede">Закупочные цены по цехам и товарным группам, сравнение поставщиков и ориентир по рознице. Данные обновляются по пятницам.</p>' +
      '</section>' +
      '<section class="grid grid--home" aria-label="Разделы">' +
        tile({ href: '#/products', img: 'home-products.jpg', kicker: 'Раздел', title: 'Анализ по товарам', sub: 'Цеха → товарные группы → номенклатура, цены и поставщики', size: 'tile--xl' }) +
        tile({ href: '#/analysis', img: 'home-overview.jpg', kicker: 'Раздел', title: 'Общий анализ', sub: 'Закупки за неделю, отчёты по цехам и группам, сравнение поставщиков', size: 'tile--xl' }) +
      '</section>';
  }

  // ── анализ по товарам ─────────────────────────────
  function renderProducts() {
    var tiles = D.tsekhs.map(function (t) {
      var its = items.filter(function (i) { return i.tsekh === t.id; });
      var gCount = D.groups.filter(function (g) { return its.some(function (i) { return i.group === g.id; }); }).length;
      return tile({
        href: '#/t/' + t.id, img: t.img, title: t.name,
        sub: gCount + ' ' + plural(gCount, 'товарная группа', 'товарные группы', 'товарных групп') + ' · ' + its.length + ' ' + plural(its.length, 'позиция', 'позиции', 'позиций')
      });
    }).join('');
    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Анализ по товарам' }]) +
      '<div class="pagehead"><h1>Анализ по товарам</h1>' +
      '<p class="lede">Выберите цех, затем товарную группу — откроется номенклатура с ценой последней закупки, средней ценой по рынку и примерным расходом в неделю.</p></div>' +
      '<section class="grid grid--groups" aria-label="Цеха">' + tiles + '</section>';
  }

  function renderTsekh(tid) {
    var t = tsekhById[tid];
    if (!t) return notFound();
    var its = items.filter(function (i) { return i.tsekh === tid; });
    var groups = D.groups.filter(function (g) { return its.some(function (i) { return i.group === g.id; }); });
    var tiles = groups.map(function (g) {
      var n = its.filter(function (i) { return i.group === g.id; }).length;
      return tile({ href: '#/g/' + tid + '/' + g.id, img: g.img, title: g.name, count: n, size: 'tile--sm' });
    }).join('');
    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Анализ по товарам', href: '#/products' }, { label: t.name }]) +
      '<div class="pagehead"><h1>' + esc(t.name) + '</h1>' +
      '<p class="lede">' + groups.length + ' ' + plural(groups.length, 'товарная группа', 'товарные группы', 'товарных групп') + ' · ' + its.length + ' ' + plural(its.length, 'позиция', 'позиции', 'позиций') + ' номенклатуры</p></div>' +
      '<section class="grid grid--groups" aria-label="Товарные группы">' + tiles + '</section>';
  }

  function renderGroup(tid, gid) {
    var t = tsekhById[tid], g = groupById[gid];
    if (!t || !g) return notFound();
    var its = items.filter(function (i) { return i.tsekh === tid && i.group === gid; })
      .sort(function (a, b) { return a.name.localeCompare(b.name, 'ru'); });
    var rows = its.map(function (it) {
      var c = calc(it.id);
      var last = c.latest ? rub(c.latest.price) + ' <span class="unit">/ ' + esc(it.unit) + '</span>' : '—';
      var avg = c.marketAvg != null ? rub(c.marketAvg) + ' <span class="unit">/ ' + esc(it.unit) + '</span>' : '—';
      return '<tr data-href="#/i/' + it.id + '">' +
        '<td><a href="#/i/' + it.id + '">' + esc(it.name) + '</a></td>' +
        '<td class="num">' + last + '</td>' +
        '<td class="num">' + avg + '</td>' +
        '<td class="num">' + esc(fmtQty.format(it.weeklyQty)) + ' ' + esc(it.unit) + '</td>' +
        '</tr>';
    }).join('');
    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Анализ по товарам', href: '#/products' }, { label: t.name, href: '#/t/' + tid }, { label: g.name }]) +
      '<div class="pagehead"><h1>' + esc(g.name) + '</h1>' +
      '<p class="lede">Цех «' + esc(t.name) + '» · ' + its.length + ' ' + plural(its.length, 'позиция', 'позиции', 'позиций') + ', по алфавиту. Нажмите на товар, чтобы открыть поставщиков и цены.</p></div>' +
      '<div class="tbl-wrap"><table class="tbl tbl--click tbl--wide">' +
      '<thead><tr><th>Наименование</th><th class="num">Цена последней закупки</th><th class="num">Средняя цена по рынку</th><th class="num">Примерно в неделю</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>' +
      '<p class="note">Цена последней закупки — самая свежая цена среди поставщиков. Средняя цена по рынку — среднее из последних цен всех поставщиков и розничных сетей.</p>';
  }

  // ── карточка товара ───────────────────────────────
  function renderItem(idRaw) {
    var it = itemById[Number(idRaw)];
    if (!it) return notFound();
    var c = calc(it.id);
    var t = tsekhById[it.tsekh], g = groupById[it.group];
    var unit = esc(it.unit);

    var supCount = c.supPrices.length;
    var supTiles = c.supPrices.map(function (s, idx) {
      var cls = 'sup--mid', ribbon = '';
      if (supCount === 1) { cls = 'sup--best'; ribbon = '<span class="sup__ribbon">лучшая цена</span>'; }
      else if (idx === 0) { cls = 'sup--best'; ribbon = '<span class="sup__ribbon">лучшая цена</span>'; }
      else if (idx === supCount - 1) { cls = 'sup--high'; }
      var retailTag = s.kind === 'retail' ? ' <span class="sup__tag">розница</span>' : '';
      return '<article class="sup ' + cls + '">' + ribbon +
        '<div class="sup__name">' + esc(D.suppliers[s.sup].name) + retailTag + '</div>' +
        '<div class="sup__price">' + rub(s.price) + ' <small>/ ' + unit + '</small></div>' +
        '<div class="sup__meta"><span>цена от ' + dmy(s.date) + '</span>' + deltaChip(s.deltaPct) + '</div>' +
        '</article>';
    }).join('');

    var suppliersHtml;
    if (supCount === 0) {
      suppliersHtml = '<div class="statebox">По этому товару ещё нет закупочных цен.</div>';
    } else {
      suppliersHtml = '<div class="sup-grid">' + supTiles + '</div>';
    }

    var retailHtml = '';
    if (c.retail.length) {
      // только сети без чека о закупке — мониторинг цен
      retailHtml = '<h2>Мониторинг цен в рознице</h2>' +
        '<p class="hint">Цены розничных сетей на ту же единицу измерения — по ним на этой неделе нет чека о закупке. Они входят в среднюю цену по рынку, но не участвуют в выборе лучшего поставщика. Купленное в рознице через доставку показано выше плитками с пометкой «розница».</p>' +
        '<div class="retail-grid">' + c.retail.map(function (r) {
          return '<div class="retail">' +
            '<div class="retail__name">' + esc(D.suppliers[r.chain].name) + '</div>' +
            '<div class="retail__price">' + rub(r.price) + ' <small>/ ' + unit + '</small></div>' +
            '<div class="retail__date">цена от ' + dmy(r.date) + '</div>' +
            '</div>';
        }).join('') + '</div>';
    }

    var lastNote = c.latest ? esc(D.suppliers[c.latest.sup].name) + ', ' + dmy(c.latest.date) : 'нет закупок';

    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Анализ по товарам', href: '#/products' }, { label: t.name, href: '#/t/' + t.id }, { label: g.name, href: '#/g/' + t.id + '/' + g.id }, { label: it.name }]) +
      '<section class="spec" aria-label="Сводка по товару">' +
        '<div class="spec__cell"><span class="spec__label">Товар</span><h1 class="spec__value spec__value--name">' + esc(it.name) + '</h1><span class="spec__note">' + esc(t.name) + ' · ' + esc(g.name) + '</span></div>' +
        '<div class="spec__cell"><span class="spec__label">Цена последней закупки</span><span class="spec__value">' + (c.latest ? rub(c.latest.price) : '—') + ' <small>/ ' + unit + '</small></span><span class="spec__note">' + lastNote + '</span></div>' +
        '<div class="spec__cell"><span class="spec__label">Средняя цена по рынку</span><span class="spec__value">' + (c.marketAvg != null ? rub(c.marketAvg) : '—') + ' <small>/ ' + unit + '</small></span><span class="spec__note">поставщики и розница</span></div>' +
        '<div class="spec__cell"><span class="spec__label">Примерно в неделю</span><span class="spec__value">' + esc(fmtQty.format(it.weeklyQty)) + ' <small>' + unit + '</small></span><span class="spec__note">по накладным</span></div>' +
      '</section>' +
      '<div class="sec-head"><h2>Поставщики</h2></div>' +
      '<p class="hint">Квадратики отсортированы от самой дешёвой цены к самой дорогой. Зелёный — лучшая цена, жёлтый — средняя, красный — самая высокая. Процент и стрелка — изменение к прошлой закупке у этого же поставщика. Плитки с пометкой «розница» — товары, купленные через доставку по электронным чекам; они сравниваются с оптовыми поставщиками на равных.</p>' +
      suppliersHtml +
      retailHtml;
  }

  // ── общий анализ ──────────────────────────────────
  function renderAnalysisHome() {
    var reps = [
      { href: '#/analysis/week', t: 'Отчёт по закупкам за неделю', d: 'Общий список всего, что внесено за неделю, итог по сумме и динамика цен: в целом, по цехам и товарным группам.' },
      { href: '#/analysis/tsekhs', t: 'Отчёт по цехам', d: 'Суммы закупок, число позиций и изменение цен по каждому цеху, внутри — разбивка по товарным группам.' },
      { href: '#/analysis/groups', t: 'Отчёт по товарным группам', d: 'Где тратим больше всего и в каких группах цены растут быстрее всего.' },
      { href: '#/analysis/suppliers', t: 'Сравнение поставщиков', d: 'Кто сколько поставил за неделю, у кого цены растут, сколько раз цена была лучшей и худшей.' }
    ];
    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Общий анализ' }]) +
      '<div class="pagehead"><h1>Общий анализ</h1>' +
      '<p class="lede">Отчёты за неделю ' + esc(weekLabel()) + ' собираются из тех же данных, что и анализ по товарам.</p></div>' +
      '<nav class="reports" aria-label="Отчёты">' + reps.map(function (r, i) {
        return '<a class="rep" href="' + r.href + '">' +
          '<span class="rep__num">0' + (i + 1) + '</span>' +
          '<span><span class="rep__t">' + esc(r.t) + '</span><span class="rep__d" style="display:block">' + esc(r.d) + '</span></span>' +
          '<span class="rep__arrow" aria-hidden="true">→</span></a>';
      }).join('') + '</nav>';
  }

  function weekRowHtml(r) {
    var it = itemById[r.item];
    return '<tr>' +
      '<td class="nowrap">' + dmy(r.date) + '</td>' +
      '<td>' + esc(D.suppliers[r.sup].name) + (D.suppliers[r.sup].kind === 'retail' ? ' <span class="tag tag--retail">розница</span>' : '') + '</td>' +
      '<td>' + esc(tsekhById[it.tsekh].name) + '</td>' +
      '<td>' + esc(groupById[it.group].name) + '</td>' +
      '<td><a href="#/i/' + it.id + '">' + esc(it.name) + '</a></td>' +
      '<td class="num">' + esc(fmtQty.format(r.qty)) + ' ' + esc(it.unit) + '</td>' +
      '<td class="num">' + rub(r.price) + '</td>' +
      '<td class="num">' + rub(r.sum) + '</td>' +
      '</tr>';
  }

  function supNameByIndex(idx) {
    return D.suppliers[idx].name;
  }
  // индекс поставщика в purchases — позиция в массиве D.suppliers

  function renderWeekReport() {
    var total = weekRows.reduce(function (a, r) { return a + r.sum; }, 0);
    var distinctItems = {};
    var distinctSup = {};
    weekRows.forEach(function (r) { distinctItems[r.item] = 1; distinctSup[r.sup] = 1; });
    var nItems = Object.keys(distinctItems).length;
    var nSup = Object.keys(distinctSup).length;

    var overall = weekIndex(idsOf(function () { return true; }));
    var byTsekh = D.tsekhs.map(function (t) {
      return { tsekh: t, idx: weekIndex(idsOf(function (it) { return it.tsekh === t.id; })) };
    });
    var maxAbs = 1;
    if (overall) maxAbs = Math.max(maxAbs, Math.abs(overall.pct));
    byTsekh.forEach(function (x) { if (x.idx) maxAbs = Math.max(maxAbs, Math.abs(x.idx.pct)); });

    function dynRow(label, idx, isHead) {
      if (!idx) {
        return '<div class="dyn__row' + (isHead ? ' dyn__row--head' : '') + '"><span class="dyn__name">' + esc(label) + '</span><span class="dyn__track"></span><span class="dyn__val"><span class="chip chip--flat">нет данных</span></span></div>';
      }
      var w = Math.max(4, Math.round(Math.abs(idx.pct) / maxAbs * 100));
      var cls = idx.pct > 0.05 ? 'up' : idx.pct < -0.05 ? 'down' : 'flat';
      return '<div class="dyn__row' + (isHead ? ' dyn__row--head' : '') + '">' +
        '<span class="dyn__name">' + esc(label) + '</span>' +
        '<span class="dyn__track"><span class="dyn__bar dyn__bar--' + cls + '" style="width:' + w + '%"></span></span>' +
        '<span class="dyn__val">' + chip(idx.pct) + '</span></div>';
    }

    var groupRows = [];
    D.tsekhs.forEach(function (t) {
      D.groups.forEach(function (g) {
        var ids = idsOf(function (it) { return it.tsekh === t.id && it.group === g.id; });
        if (!ids.length) return;
        groupRows.push({ tsekh: t, group: g, idx: weekIndex(ids), sum: weekRows.filter(function (r) { var it = itemById[r.item]; return it.tsekh === t.id && it.group === g.id; }).reduce(function (a, r) { return a + r.sum; }, 0) });
      });
    });
    groupRows.sort(function (a, b) { return b.sum - a.sum; });

    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Общий анализ', href: '#/analysis' }, { label: 'Закупки за неделю' }]) +
      '<div class="pagehead"><h1>Закупки за неделю</h1>' +
      '<p class="lede">' + esc(weekLabel()) + '. Всё, что внесено за неделю, итог по сумме и изменение цен к прошлой неделе (' + esc(weekShortPrev()) + ').</p></div>' +

      '<section class="kpis" aria-label="Итоги недели">' +
        '<div class="kpi"><div class="kpi__label">Сумма закупок</div><div class="kpi__value">' + rub(total) + '</div><div class="kpi__sub">' + weekRows.length + ' ' + plural(weekRows.length, 'строка', 'строки', 'строк') + ' в накладных</div></div>' +
        '<div class="kpi"><div class="kpi__label">Товаров</div><div class="kpi__value">' + nItems + '</div><div class="kpi__sub">из ' + items.length + ' в справочнике</div></div>' +
        '<div class="kpi"><div class="kpi__label">Поставщиков</div><div class="kpi__value">' + nSup + '</div><div class="kpi__sub">были закупки на неделе</div></div>' +
        '<div class="kpi"><div class="kpi__label">Цены к прошлой неделе</div><div class="kpi__value">' + (overall ? pctTxt(overall.pct) + ' ' + (overall.pct > 0 ? '↑' : overall.pct < 0 ? '↓' : '→') : '—') + '</div><div class="kpi__sub">' + (overall ? 'по ' + overall.n + ' ' + plural(overall.n, 'сопоставимой позиции', 'сопоставимым позициям', 'сопоставимым позициям') : 'нет пары недель') + '</div></div>' +
      '</section>' +

      '<section class="panel">' +
        '<h2>Что закупали на неделе</h2>' +
        '<div class="controls">' +
          '<input class="input" id="fSearch" type="search" placeholder="Поиск по товару или поставщику" aria-label="Поиск по товару или поставщику">' +
          '<select class="select" id="fTsekh" aria-label="Цех">' +
            '<option value="">Все цеха</option>' +
            D.tsekhs.map(function (t) { return '<option value="' + t.id + '">' + esc(t.name) + '</option>'; }).join('') +
          '</select>' +
        '</div>' +
        '<div class="tbl-wrap"><table class="tbl tbl--xl">' +
          '<thead><tr><th>Дата</th><th>Поставщик</th><th>Цех</th><th>Группа</th><th>Товар</th><th class="num">Кол-во</th><th class="num">Цена</th><th class="num">Сумма</th></tr></thead>' +
          '<tbody id="weekBody"></tbody>' +
          '<tfoot id="weekFoot"></tfoot>' +
        '</table></div>' +
        '<p class="note">Строки можно фильтровать по цеху и искать по названию товара или поставщика. Итог внизу считается по показанным строкам.</p>' +
      '</section>' +

      '<section class="panel">' +
        '<h2>Как изменились цены к прошлой неделе</h2>' +
        '<div class="dyn">' +
          dynRow('Все закупки', overall, true) +
          byTsekh.map(function (x) { return dynRow(x.tsekh.name, x.idx); }).join('') +
        '</div>' +
        '<div class="subhead">По товарным группам</div>' +
        '<div class="tbl-wrap"><table class="tbl tbl--wide">' +
          '<thead><tr><th>Товарная группа</th><th>Цех</th><th class="num">Закупки за неделю</th><th class="num">Изменение цены</th></tr></thead>' +
          '<tbody>' + (groupRows.length ? groupRows.map(function (g) {
            return '<tr><td>' + esc(g.group.name) + '</td><td>' + esc(g.tsekh.name) + '</td><td class="num">' + rub(g.sum) + '</td><td class="num">' + (g.idx ? chip(g.idx.pct) : '<span class="chip chip--flat">нет данных</span>') + '</td></tr>';
          }).join('') : '<tr><td colspan="4" class="empty-cell">Нет данных за неделю</td></tr>') + '</tbody>' +
        '</table></div>' +
        '<p class="note">Изменение цены — по сопоставимым позициям, которые закупались и на этой, и на прошлой неделе; взвешено по объёму закупки текущей недели. Красный — цены выросли, зелёный — снизились.</p>' +
      '</section>';
  }

  function initWeekReport() {
    var tbody = document.getElementById('weekBody');
    var tfoot = document.getElementById('weekFoot');
    var search = document.getElementById('fSearch');
    var sel = document.getElementById('fTsekh');
    if (!tbody) return;
    function draw() {
      var q = (search.value || '').trim().toLowerCase();
      var t = sel.value;
      var rows = weekRows.filter(function (r) {
        var it = itemById[r.item];
        if (t && it.tsekh !== t) return false;
        if (q) {
          var hay = (it.name + ' ' + supNameByIndex(r.sup)).toLowerCase();
          if (hay.indexOf(q) === -1) return false;
        }
        return true;
      });
      var sum = rows.reduce(function (a, r) { return a + r.sum; }, 0);
      tbody.innerHTML = rows.length ? rows.map(weekRowHtml).join('') : '<tr><td colspan="8" class="empty-cell">Ничего не найдено — измените запрос или выберите другой цех.</td></tr>';
      tfoot.innerHTML = '<tr><td colspan="5">Итого' + (rows.length !== weekRows.length ? ' (по фильтру)' : '') + '</td><td class="num">' + rows.length + ' ' + plural(rows.length, 'строка', 'строки', 'строк') + '</td><td></td><td class="num">' + rub(sum) + '</td></tr>';
    }
    search.addEventListener('input', draw);
    sel.addEventListener('change', draw);
    draw();
  }

  function renderTsekhReport() {
    var blocks = D.tsekhs.map(function (t) {
      var rows = weekRows.filter(function (r) { return itemById[r.item].tsekh === t.id; });
      var sum = rows.reduce(function (a, r) { return a + r.sum; }, 0);
      var distinct = {};
      rows.forEach(function (r) { distinct[r.item] = 1; });
      var idx = weekIndex(idsOf(function (it) { return it.tsekh === t.id; }));
      var groupsHtml = D.groups.map(function (g) {
        var gRows = rows.filter(function (r) { return itemById[r.item].group === g.id; });
        if (!gRows.length) return '';
        var gSum = gRows.reduce(function (a, r) { return a + r.sum; }, 0);
        var gIdx = weekIndex(idsOf(function (it) { return it.tsekh === t.id && it.group === g.id; }));
        return '<tr><td>' + esc(g.name) + '</td><td class="num">' + gRows.length + '</td><td class="num">' + rub(gSum) + '</td><td class="num">' + (gIdx ? chip(gIdx.pct) : '<span class="chip chip--flat">нет данных</span>') + '</td></tr>';
      }).join('');
      return '<section class="panel">' +
        '<div class="tsekh-head"><h2>' + esc(t.name) + '</h2>' + chip(idx ? idx.pct : null, 'chip--big') + '</div>' +
        '<div class="tsekh-stats"><span>Сумма закупок: <b>' + rub(sum) + '</b></span><span>Позиций: <b>' + Object.keys(distinct).length + '</b></span><span>Строк: <b>' + rows.length + '</b></span><span>Поставщиков: <b>' + Object.keys(rows.reduce(function (m, r) { m[r.sup] = 1; return m; }, {})).length + '</b></span></div>' +
        '<div class="tbl-wrap"><table class="tbl tbl--wide">' +
          '<thead><tr><th>Товарная группа</th><th class="num">Позиций</th><th class="num">Сумма за неделю</th><th class="num">Изменение цены</th></tr></thead>' +
          '<tbody>' + (groupsHtml || '<tr><td colspan="4" class="empty-cell">За эту неделю закупок по цеху нет</td></tr>') + '</tbody>' +
        '</table></div>' +
      '</section>';
    }).join('');
    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Общий анализ', href: '#/analysis' }, { label: 'По цехам' }]) +
      '<div class="pagehead"><h1>Отчёт по цехам</h1>' +
      '<p class="lede">' + esc(weekLabel()) + '. По каждому цеху — сумма закупок, число позиций и изменение цен к прошлой неделе, внутри — разбивка по товарным группам.</p></div>' +
      blocks;
  }

  function renderGroupReport() {
    var rows = D.groups.map(function (g) {
      var ids = idsOf(function (it) { return it.group === g.id; });
      if (!ids.length) return null;
      var gRows = weekRows.filter(function (r) { return itemById[r.item].group === g.id; });
      var sum = gRows.reduce(function (a, r) { return a + r.sum; }, 0);
      var tsekhs = D.tsekhs.filter(function (t) { return ids.some(function (id) { return itemById[id].tsekh === t.id; }); }).map(function (t) { return t.name; }).join(', ');
      var idx = weekIndex(ids);
      return { g: g, sum: sum, tsekhs: tsekhs, idx: idx, rowsCount: gRows.length, itemsCount: ids.length };
    }).filter(Boolean);
    rows.sort(function (a, b) { return b.sum - a.sum; });
    var total = rows.reduce(function (a, r) { return a + r.sum; }, 0);
    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Общий анализ', href: '#/analysis' }, { label: 'По товарным группам' }]) +
      '<div class="pagehead"><h1>Отчёт по товарным группам</h1>' +
      '<p class="lede">' + esc(weekLabel()) + '. Группы отсортированы по сумме закупок за неделю — сверху те, на которые уходит больше всего.</p></div>' +
      '<div class="tbl-wrap"><table class="tbl tbl--wide">' +
        '<thead><tr><th>Товарная группа</th><th>Цеха</th><th class="num">Позиций</th><th class="num">Сумма за неделю</th><th class="num">Доля</th><th class="num">Изменение цены</th></tr></thead>' +
        '<tbody>' + rows.map(function (r) {
          return '<tr><td>' + esc(r.g.name) + '</td><td>' + esc(r.tsekhs) + '</td><td class="num">' + r.itemsCount + '</td><td class="num">' + rub(r.sum) + '</td><td class="num">' + (total ? fmtQty.format(Math.round(r.sum / total * 1000) / 10) + '%' : '—') + '</td><td class="num">' + (r.idx ? chip(r.idx.pct) : '<span class="chip chip--flat">нет данных</span>') + '</td></tr>';
        }).join('') + '</tbody>' +
        '<tfoot><tr><td colspan="3">Итого</td><td class="num">' + rub(total) + '</td><td class="num">100%</td><td></td></tr></tfoot>' +
      '</table></div>' +
      '<p class="note">Изменение цены — по сопоставимым позициям, которые закупались на обеих неделях. Доля — в сумме закупок недели.</p>';
  }

  function renderSupplierReport() {
    var supAgg = D.suppliers.map(function (s, idx) {
      var rows = weekRows.filter(function (r) { return r.sup === idx; });
      var sum = rows.reduce(function (a, r) { return a + r.sum; }, 0);
      var idx2 = weekIndex(idsOf(function () { return true; }), idx);
      var best = 0, worst = 0, priced = 0;
      items.forEach(function (it) {
        var c = calc(it.id);
        if (c.supPrices.length < 2) return;
        var pos = -1;
        for (var k = 0; k < c.supPrices.length; k++) if (c.supPrices[k].sup === idx) { pos = k; break; }
        if (pos === -1) return;
        priced++;
        if (pos === 0) best++;
        else if (pos === c.supPrices.length - 1) worst++;
      });
      return { s: s, name: s.name, sum: sum, rows: rows.length, idx: idx2, best: best, worst: worst, priced: priced };
    }).filter(function (x) { return x.rows > 0 || x.priced > 0; });
    supAgg.sort(function (a, b) { return b.sum - a.sum; });
    var total = supAgg.reduce(function (a, r) { return a + r.sum; }, 0);
    return crumbs([{ label: 'Главная', href: '#/' }, { label: 'Общий анализ', href: '#/analysis' }, { label: 'Сравнение поставщиков' }]) +
      '<div class="pagehead"><h1>Сравнение поставщиков</h1>' +
      '<p class="lede">' + esc(weekLabel()) + '. Суммы за неделю, изменение цен к прошлой неделе и то, как часто цена поставщика оказывалась лучшей или самой высокой среди поставщиков одного товара.</p></div>' +
      '<div class="tbl-wrap"><table class="tbl tbl--xl">' +
        '<thead><tr><th>Поставщик</th><th class="num">Сумма за неделю</th><th class="num">Строк</th><th class="num">Цены к прошлой неделе</th><th class="num">Лучшая цена, раз</th><th class="num">Самая высокая, раз</th><th class="num">Товаров в сравнении</th></tr></thead>' +
        '<tbody>' + supAgg.map(function (x) {
          return '<tr><td>' + esc(x.name) + (x.s.kind === 'retail' ? ' <span class="tag tag--retail">розница</span>' : '') + '</td><td class="num">' + rub(x.sum) + '</td><td class="num">' + x.rows + '</td><td class="num">' + (x.idx ? chip(x.idx.pct) : '<span class="chip chip--flat">нет данных</span>') + '</td><td class="num">' + x.best + '</td><td class="num">' + x.worst + '</td><td class="num">' + x.priced + '</td></tr>';
        }).join('') + '</tbody>' +
        '<tfoot><tr><td colspan="1">Итого</td><td class="num">' + rub(total) + '</td><td class="num">' + weekRows.length + '</td><td colspan="4"></td></tr></tfoot>' +
      '</table></div>' +
      '<p class="note">«Лучшая цена» — минимальная актуальная цена среди поставщиков этого товара, «самая высокая» — максимальная. Если у товара только один поставщик, он не учитывается в сравнении. Розничные сети с пометкой «розница» — закупки через доставку по электронным чекам; они участвуют в сравнении наравне с оптовыми поставщиками.</p>';
  }

  // ── маршрутизация ─────────────────────────────────
  function setActiveNav(name) {
    var links = document.querySelectorAll('.nav a');
    for (var i = 0; i < links.length; i++) {
      links[i].classList.toggle('is-active', links[i].getAttribute('data-nav') === name);
    }
  }

  function route() {
    var raw = location.hash.replace(/^#/, '') || '/';
    var parts = raw.split('/').filter(Boolean).map(function (s) { return decodeURIComponent(s); });
    var html, title, nav = 'home', after = null;

    if (parts.length === 0) { html = renderHome(); title = 'Анализ поставщиков'; nav = 'home'; }
    else if (parts[0] === 'products') { html = renderProducts(); title = 'Анализ по товарам'; nav = 'products'; }
    else if (parts[0] === 't' && parts[1]) { html = renderTsekh(parts[1]); var tt = tsekhById[parts[1]]; title = tt ? tt.name : 'Не найдено'; nav = 'products'; }
    else if (parts[0] === 'g' && parts[1] && parts[2]) { html = renderGroup(parts[1], parts[2]); var gg = groupById[parts[2]]; title = gg ? gg.name : 'Не найдено'; nav = 'products'; }
    else if (parts[0] === 'i' && parts[1]) { html = renderItem(parts[1]); var ii = itemById[Number(parts[1])]; title = ii ? ii.name : 'Не найдено'; nav = 'products'; }
    else if (parts[0] === 'analysis' && !parts[1]) { html = renderAnalysisHome(); title = 'Общий анализ'; nav = 'analysis'; }
    else if (parts[0] === 'analysis' && parts[1] === 'week') { html = renderWeekReport(); title = 'Закупки за неделю'; nav = 'analysis'; after = initWeekReport; }
    else if (parts[0] === 'analysis' && parts[1] === 'tsekhs') { html = renderTsekhReport(); title = 'Отчёт по цехам'; nav = 'analysis'; }
    else if (parts[0] === 'analysis' && parts[1] === 'groups') { html = renderGroupReport(); title = 'Отчёт по товарным группам'; nav = 'analysis'; }
    else if (parts[0] === 'analysis' && parts[1] === 'suppliers') { html = renderSupplierReport(); title = 'Сравнение поставщиков'; nav = 'analysis'; }
    else { html = notFound(); title = 'Страница не найдена'; nav = ''; }

    app.innerHTML = html;
    document.title = title === 'Анализ поставщиков' ? title : title + ' · Анализ поставщиков';
    setActiveNav(nav);
    if (after) after();
    window.scrollTo(0, 0);
  }

  document.addEventListener('click', function (e) {
    var tr = e.target.closest ? e.target.closest('tr[data-href]') : null;
    if (tr && !e.target.closest('a')) location.hash = tr.getAttribute('data-href');
  });

  var chipEl = document.getElementById('weekChip');
  if (chipEl) chipEl.textContent = 'Неделя ' + weekShort();

  window.addEventListener('hashchange', route);
  route();
})();
