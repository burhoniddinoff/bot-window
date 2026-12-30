# -*- coding: utf-8 -*-
"""Suhbatni faylga saqlash (HTML yoki oddiy matn) va belgilar zaxirasi fayli.
Faqat lokal bazadan o'qiydi — Telegram'ga hech qanday so'rov ketmaydi. Rasm va fayllarning o'zi faylga kirmaydi: o'rnida nomi yoziladi."""
import html
import json
import re
import time

import baza as B

TUR = {"photo": "Rasm", "video": "Video", "round": "Video xabar", "voice": "Ovozli xabar", "audio": "Audio", "file": "Fayl",
       "sticker": "Stiker", "gif": "GIF", "contact": "Kontakt", "geo": "Joylashuv", "poll": "So'rovnoma", "dice": "Zar",
       "invoice": "To'lov hisobi", "game": "O'yin", "other": "Xabar"}
OYLAR = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]
BOLAK = 2000                      # xabarlar shuncha-shunchadan o'qiladi: katta suhbat xotirani to'ldirmaydi
MIME = {"html": "text/html; charset=utf-8", "txt": "text/plain; charset=utf-8"}
ZAXIRA_TUR, ZAXIRA_VERSIYA = "bot-oynasi-belgilar", 1
_HAVOLA = re.compile(r"https?://[^\s<>\"']+", re.I)
_XAVFSIZ = re.compile(r"^(https?|tg)://", re.I)


def _lt(t):
    try:
        return time.localtime(t)
    except (OverflowError, OSError, ValueError, TypeError):
        return time.localtime(0)


def _vaqt(t):
    return time.strftime("%H:%M", _lt(t)) if t else ""


def _sana(t):
    return time.strftime("%d.%m.%Y %H:%M", _lt(t)) if t else ""


def _kun(t):
    d = _lt(t)
    return "%d-%s %d" % (d.tm_mday, OYLAR[d.tm_mon - 1], d.tm_year)


def _davom(s):
    s = int(round(s or 0))
    return "%d:%02d" % (s // 60, s % 60)


def _hajm(b):
    if not isinstance(b, (int, float)) or b <= 0:
        return ""
    if b < 1024:
        return "%d B" % b
    if b < 1048576:
        return "%d KB" % round(b / 1024)
    if b < 1073741824:
        return ("%.1f MB" % (b / 1048576)).replace(".", ",")
    return ("%.2f GB" % (b / 1073741824)).replace(".", ",")


def _ism(s):
    """Suhbat nomi — oynadagi bilan bir xil."""
    if s["peer"] < 0:
        return s.get("title") or "Guruh %d" % -s["peer"]
    n = " ".join(v for v in (s.get("first_name"), s.get("last_name")) if v).strip()
    if n:
        return n
    if s.get("udel"):
        return "O'chirilgan akkaunt"
    return "@" + s["username"] if s.get("username") else "ID %d" % s["peer"]


def _media(x):
    """Rasm, fayl va boshqa turdagi xabarning qisqa ta'rifi (oddiy xabarda — bo'sh)."""
    k, i = x.get("kind"), x.get("info") or {}
    if not k or k == "service" or not isinstance(i, dict):
        return "" if not k or k == "service" else TUR.get(k, "Xabar")
    t, dav = TUR.get(k, "Xabar"), (_davom(i["dur"]) if isinstance(i.get("dur"), (int, float)) and i["dur"] else "")
    if k in ("photo", "video", "gif", "round", "file"):
        q = [t, i.get("name"), dav, _hajm(i.get("size"))]
    elif k in ("voice", "audio"):
        q = [t, " — ".join(str(v) for v in (i.get("performer"), i.get("title")) if v) or i.get("name"), dav, _hajm(i.get("size"))]
    elif k == "sticker":
        q = [t, i.get("emoji")]
    elif k == "contact":
        q = [t, i.get("name"), i.get("phone")]
    elif k == "geo":
        q = [i.get("title") or t, i.get("address"), "%s, %s" % (i["lat"], i.get("lon")) if i.get("lat") is not None else ""]
    elif k == "poll":
        v = [w for w in i.get("v") or () if isinstance(w, list) and w]
        q = [("Viktorina" if i.get("quiz") else t) + (" (yopilgan)" if i.get("yopiq") else ""), i.get("q"),
             "; ".join("%s%s" % (w[0], ": %d" % w[1] if len(w) > 1 and isinstance(w[1], int) and not isinstance(w[1], bool) else "") for w in v)]
    elif k == "dice":
        q = [i.get("emoji") or t, i.get("value")]
    elif k == "invoice":
        q = [i.get("title") or t, "%s %s" % (i["sum"] / 100, i.get("cur") or "") if isinstance(i.get("sum"), (int, float)) else ""]
    elif k == "game":
        q = [t, i.get("title")]
    else:
        q = [t]
    return " · ".join(str(v).strip() for v in q if v not in (None, "") and str(v).strip())


def _parcha(x, uzun=140):
    """Javob berilgan xabarning bir qatorli ko'rinishi."""
    if x.get("kind") == "service":
        return (x.get("text") or "xizmat xabari")[:uzun]
    t, m = " ".join((x.get("text") or "").split()), _media(x)
    return ((m + " · " + t if m and t else m or t) or "xabar")[:uzun]


def _uzatilgan(x):
    f = x.get("fwd")
    if not isinstance(f, dict):
        return ""
    return "uzatilgan: %s" % f["n"] if f.get("n") else "uzatilgan xabar"


def _tugmalar(x):
    return [[str(t) for t in q if t not in (None, "")] for q in x.get("buttons") or [] if isinstance(q, list)]


# ---------------------------------------------------------------- matn bezagi → HTML
def _oddiy(t, havolada):
    """Bezaksiz bo'lak: belgilar zararsizlantiriladi, ochiq yozilgan manzil havola bo'ladi."""
    if havolada:
        return html.escape(t)
    ch, i = [], 0
    for m in _HAVOLA.finditer(t):
        u = m.group().rstrip(".,;:!?)»”'")
        if not u:
            continue
        ch.append(html.escape(t[i:m.start()]))
        ch.append(_havola(u, html.escape(u)))
        i = m.start() + len(u)
    ch.append(html.escape(t[i:]))
    return "".join(ch)


def _havola(u, ich):
    return '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (html.escape(u, True), ich)


def _bezak_el(e, matn, ich):
    k = e[0]
    if k in ("b", "i", "u", "s"):
        return "<%s>%s</%s>" % (k, ich, k)
    if k == "c":
        return "<code>%s</code>" % ich
    if k == "p":
        return "<pre>%s</pre>" % ich
    if k == "q":
        return "<blockquote>%s</blockquote>" % ich
    if k == "y":
        return '<span class="sp">%s</span>' % ich
    if k == "m":
        return _havola("https://t.me/" + matn[1:], ich) if re.fullmatch(r"@\w{3,}", matn) else ich
    if k in ("l", "h"):
        u = str(e[3] if len(e) > 3 and e[3] else "") if k == "h" else (matn if re.match(r"[a-z][a-z0-9+.-]*://", matn, re.I) else "https://" + matn)
        return _havola(u, ich) if _XAVFSIZ.match(u) else ich
    return ich


def bezak_html(t, ent):
    """Matn va Telegram bezaklari ([tur, boshi, uzunligi(, manzil)] — joylari UTF-16 birligida) → zararsiz HTML."""
    t = t or ""
    u = t.encode("utf-16-le", "surrogatepass")
    n = len(u) // 2

    def kes(a, z):
        return u[2 * a:2 * z].decode("utf-16-le", "replace")

    es = sorted((e for e in ent or [] if isinstance(e, (list, tuple)) and len(e) >= 3 and isinstance(e[0], str)
                 and isinstance(e[1], int) and isinstance(e[2], int) and not isinstance(e[1], bool) and e[1] >= 0 and e[2] > 0),
                key=lambda e: (e[1], -e[2]))

    def ichi(a, z, es, havolada, chuqur):
        ch, i, k = [], a, 0
        while k < len(es):
            e = es[k]
            k += 1
            s, f, ich = max(e[1], i), min(e[1] + e[2], z), []
            while k < len(es) and es[k][1] < f:
                ich.append(es[k])
                k += 1
            if f <= s:
                continue
            if s > i:
                ch.append(_oddiy(kes(i, s), havolada))
            ichki = ichi(s, f, ich, havolada or e[0] in "lhm", chuqur + 1) if chuqur < 20 else html.escape(kes(s, f))
            ch.append(_bezak_el(e, kes(s, f), ichki))
            i = f
        if i < z:
            ch.append(_oddiy(kes(i, z), havolada))
        return "".join(ch)

    return ichi(0, n, es, False, 0)


# ---------------------------------------------------------------- fayl
_USLUB = """:root{color-scheme:light dark;--fon:#eef1f4;--sirt:#fff;--matn:#1b1f24;--xira:#667380;--chiq:#d9f1ec;--chiziq:#d5dbe1;--urgu:#0f766e}
@media(prefers-color-scheme:dark){:root{--fon:#0f1418;--sirt:#1a2128;--matn:#e6eaee;--xira:#8b98a5;--chiq:#12423c;--chiziq:#2a333c;--urgu:#3cc6b4}}
*{box-sizing:border-box}
body{margin:0;background:var(--fon);color:var(--matn);font:15px/1.45 "Segoe UI",system-ui,sans-serif}
header{background:var(--sirt);border-bottom:1px solid var(--chiziq);padding:16px 20px}
h1{margin:0 0 4px;font-size:20px}
header p{margin:2px 0;color:var(--xira);font-size:13px}
main{max-width:860px;margin:0 auto;padding:12px 16px 40px}
.kun{margin:14px auto 8px;width:max-content;padding:2px 12px;border-radius:999px;background:var(--sirt);border:1px solid var(--chiziq);color:var(--xira);font-size:12.5px}
.x{display:flex;margin:4px 0}
.x.c{justify-content:flex-end}
.p{max-width:78%;min-width:90px;padding:7px 11px 5px;border-radius:12px;background:var(--sirt);border:1px solid var(--chiziq);overflow-wrap:anywhere}
.c .p{background:var(--chiq);border-color:transparent}
.kim{font-weight:600;font-size:13px;color:var(--urgu)}
.m{white-space:pre-wrap}
.jv,.uz,.md{font-size:13px;color:var(--xira)}
.jv{display:block;border-left:3px solid var(--urgu);padding-left:7px;margin:2px 0 4px;text-decoration:none}
.md{font-style:italic}
.tg{margin-top:5px;display:flex;flex-direction:column;gap:3px}
.tg div{display:flex;gap:3px}
.tg span{flex:1;text-align:center;padding:3px 8px;border:1px solid var(--chiziq);border-radius:6px;font-size:13px}
.v{text-align:right;font-size:11.5px;color:var(--xira);margin-top:2px}
.o .m,.o .md{text-decoration:line-through;opacity:.7}
.xz{margin:8px auto;width:max-content;max-width:90%;text-align:center;color:var(--xira);font-size:13px}
a{color:var(--urgu)}
code,pre{font-family:Consolas,monospace;font-size:13.5px;background:rgba(127,127,127,.15);border-radius:4px;padding:0 3px}
pre{display:block;padding:6px 8px;margin:4px 0;white-space:pre-wrap}
blockquote{margin:4px 0;padding-left:8px;border-left:3px solid var(--urgu)}
.sp{background:rgba(127,127,127,.25);border-radius:3px}
:target .p{outline:2px solid var(--urgu)}
@media print{body{background:#fff}.p{border:1px solid #bbb}}"""
_ESLATMA = "Faylda «Bot oynasi» ilovasida bor xabarlar turibdi. Rasm va fayllarning o'zi kirmagan — o'rnida nomi yozilgan."


def _bosh(s, men, soni, davr, hozir):
    """Fayl boshidagi ma'lumot qatorlari: suhbat, bot, nechta xabar va qaysi davr."""
    kim = [_ism(s)]
    if s["peer"] > 0:
        kim += ["@" + s["username"]] if s.get("username") else []
        kim.append("ID %d" % s["peer"])
    bot = " ".join(v for v in (men.get("ism"), "(@%s)" % men["username"] if men.get("username") else "") if v) or "bot"
    oraliq = _kun(davr[0]) if _kun(davr[0]) == _kun(davr[1]) else "%s – %s" % (_kun(davr[0]), _kun(davr[1]))
    return kim, bot, "%d ta xabar · %s" % (soni, oraliq), "saqlangan: %s" % _sana(hozir)


def _yozgan(x, s, bot_ism):
    if x["out"]:
        return bot_ism
    if s["peer"] < 0:
        return x.get("kim") or ("ID %d" % x["from_id"] if x.get("from_id") else _ism(s))
    return _ism(s)


def _txt(s, men, bolaklar, soni, davr, hozir):
    kim, bot, hisob, saqlangan = _bosh(s, men, soni, davr, hozir)
    bot_ism = men.get("ism") or "Bot"
    ch = ["Suhbat: %s" % (kim[0] + (" (%s)" % ", ".join(kim[1:]) if kim[1:] else "")), "Bot: %s" % bot, "%s; %s" % (hisob, saqlangan), _ESLATMA, "=" * 60, ""]
    for xs in bolaklar:
        for x in xs:
            if x.get("kind") == "service":
                ch += ["— %s — [%s]" % (x.get("text") or "xizmat xabari", _sana(x["date"])), ""]
                continue
            belgi = [b for b, bor in (("tahrirlangan", x.get("edited")), ("o'chirilgan", x.get("deleted"))) if bor]
            q = ["%s, [%s]%s" % (_yozgan(x, s, bot_ism), _sana(x["date"]), " (%s)" % ", ".join(belgi) if belgi else "")]
            if _uzatilgan(x):
                q.append("[%s]" % _uzatilgan(x))
            if x.get("javob"):
                q.append("[javob: %s]" % _parcha(x["javob"]))
            if _media(x):
                q.append("[%s]" % _media(x))
            if x.get("text"):
                q.append(x["text"])
            for qator in _tugmalar(x):
                if qator:
                    q.append("[tugma: %s]" % " | ".join(qator))
            ch += q + [""]
    return "\r\n".join("\n".join(ch).replace("\r\n", "\n").replace("\r", "\n").split("\n"))


def _html(s, men, bolaklar, soni, davr, hozir):
    e = html.escape
    kim, bot, hisob, saqlangan = _bosh(s, men, soni, davr, hozir)
    bot_ism, guruh = men.get("ism") or "Bot", s["peer"] < 0
    ch = ['<!DOCTYPE html>\n<html lang="uz"><head><meta charset="utf-8">',
          '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">',
          '<meta name="viewport" content="width=device-width, initial-scale=1">',
          "<title>%s</title>" % e("%s — %s" % (kim[0], bot)), "<style>%s</style></head><body>" % _USLUB,
          "<header><h1>%s</h1><p>%s</p><p>%s · %s</p><p>%s</p></header><main>" % (
              e(kim[0]), e(" · ".join(kim[1:] + ["bot: " + bot])), e(hisob), e(saqlangan), e(_ESLATMA))]
    kun = None
    for xs in bolaklar:
        for x in xs:
            k = _kun(x["date"]) if x.get("date") else None
            if k and k != kun:
                kun = k
                ch.append('<div class="kun">%s</div>' % e(k))
            if x.get("kind") == "service":
                ch.append('<div class="xz" id="x%d">%s · %s</div>' % (x["id"], e(x.get("text") or "xizmat xabari"), e(_vaqt(x["date"]))))
                continue
            q = []
            if guruh or x["out"]:
                q.append('<div class="kim">%s</div>' % e(_yozgan(x, s, bot_ism)))
            if _uzatilgan(x):
                q.append('<div class="uz">%s</div>' % e(_uzatilgan(x)))
            j = x.get("javob")
            if j:
                q.append('<a class="jv" href="#x%d">%s</a>' % (j["id"], e(_parcha(j))))
            if _media(x):
                q.append('<div class="md">%s</div>' % e(_media(x)))
            if x.get("text"):
                q.append('<div class="m">%s</div>' % bezak_html(x["text"], x.get("ent")))
            tg = ["<div>%s</div>" % "".join("<span>%s</span>" % e(t) for t in qator) for qator in _tugmalar(x) if qator]
            if tg:
                q.append('<div class="tg">%s</div>' % "".join(tg))
            ost = [b for b, bor in (("o'chirilgan", x.get("deleted")), ("tahrirlangan", x.get("edited"))) if bor] + [_vaqt(x["date"])]
            q.append('<div class="v">%s</div>' % e(" · ".join(v for v in ost if v)))
            ch.append('<div class="x%s%s" id="x%d"><div class="p">%s</div></div>' % (" c" if x["out"] else "", " o" if x.get("deleted") else "", x["id"], "".join(q)))
    ch.append("</main></body></html>\n")
    return "\n".join(ch)


def fayl_nomi(nom, zaxira):
    """Fayl tizimida ishlatsa bo'ladigan nom (taqiqlangan belgilarsiz)."""
    nom = " ".join(re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]+', " ", nom or "").split()).strip(". ")[:60].strip(". ")
    return nom or zaxira


def suhbat_fayli(yol, peer, tur, men=None, hozir=None):
    """Bitta suhbatni fayl qilib beradi: (fayl nomi, baytlar, mime). O'z ulanishini ochadi — alohida oqimda chaqirsa bo'ladi."""
    if tur not in MIME:
        raise B.Xato("Fayl turi noto'g'ri.")
    hozir = hozir or time.time()
    c = B.och(yol)
    try:
        c.execute("BEGIN")                      # hamma o'qish bitta lahzadagi holatdan: orada kelgan xabar faylni chala qilmaydi
        s = B.suhbat(c, peer)
        r = c.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM messages WHERE peer=?", (peer,)).fetchone()
        if s is None or not r[0]:
            raise B.Xato("Bu suhbatda saqlanadigan xabar yo'q.")

        def bolaklar():
            oxirgi = -1 << 62
            while True:
                rows = c.execute("SELECT * FROM messages WHERE peer=? AND id>? ORDER BY id LIMIT ?", (peer, oxirgi, BOLAK)).fetchall()
                if not rows:
                    return
                oxirgi = rows[-1]["id"]
                yield B._tola(c, peer, rows)

        matn = (_html if tur == "html" else _txt)(s, men or {}, bolaklar(), r[0], (r[1] or 0, r[2] or 0), hozir)
        nom = "%s %s.%s" % (fayl_nomi(_ism(s), "suhbat %d" % abs(peer)), time.strftime("%Y-%m-%d", _lt(hozir)), tur)
        return nom, matn.encode("utf-8-sig" if tur == "txt" else "utf-8", "replace"), MIME[tur]
    finally:
        c.close()


# ---------------------------------------------------------------- belgilar zaxirasi (hamma botlar bitta faylda)
def zaxira_fayli(botlar, versiya, hozir=None):
    """botlar: [(bot id, username, o'qish ulanishi)]. Qaytaradi: (fayl nomi, baytlar)."""
    hozir = int(hozir or time.time())
    d = {"tur": ZAXIRA_TUR, "versiya": ZAXIRA_VERSIYA, "ilova": versiya, "vaqt": hozir, "botlar": {}}
    for bid, username, c in botlar:
        d["botlar"][str(bid)] = dict(B.zaxira_ol(c), username=username)
    nom = "bot-oynasi-belgilar %s.json" % time.strftime("%Y-%m-%d %H-%M", _lt(hozir))
    return nom, json.dumps(d, ensure_ascii=False, indent=1).encode("utf-8")


def zaxira_oqi(d):
    """Zaxira faylining ichini tekshiradi. Qaytaradi: {bot id: shu botning belgilari}."""
    if not isinstance(d, dict) or d.get("tur") != ZAXIRA_TUR or not isinstance(d.get("botlar"), dict):
        raise B.Xato("Bu «Bot oynasi» belgilar zaxirasi emas.")
    v = d.get("versiya")
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise B.Xato("Zaxira fayli buzilgan.")
    if v > ZAXIRA_VERSIYA:
        raise B.Xato("Zaxira ilovaning yangiroq versiyasida olingan — avval ilovani yangilang.")
    botlar = {}
    for k, v in d["botlar"].items():
        try:
            bid = int(k)
        except (TypeError, ValueError):
            raise B.Xato("Zaxira fayli buzilgan.") from None
        botlar[bid] = B.zaxira_tekshir(v)
    return botlar
