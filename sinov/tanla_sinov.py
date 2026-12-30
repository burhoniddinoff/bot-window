# -*- coding: utf-8 -*-
"""Bir nechta xabarni tanlash (birga uzatish, o'chirish, nusxa olish), suhbatni faylga saqlash va belgilar zaxirasi:
ichki qism, API va sahifa (ko'rinmas Edge).
SOXTA Telegram va sun'iy ma'lumot bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar bormaydi, almashish buferiga tegmaydi.
Ishlatish: python tanla_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|tanlash|saqlash]"""
import asyncio
import copy
import datetime
import json
import os
import sys
import time

import aiohttp
from aiohttp import web
from telethon import errors, types

import belgi_sinov as S
import fayl_sinov as F                                         # sahifa yordamchilari
import tahrir_sinov as H                                       # xabarlarni yodda tutadigan soxta Telegram
import tugma_sinov as T                                        # haqiqiy klaviatura bosishlari
import uzat_sinov as U                                         # uzatishni biladigan soxta Telegram
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
E = I.E                                                        # suhbatni faylga saqlash va zaxira fayli
UID = 7000000001                                               # faylga saqlash sinovining suhbatdoshi
QISMLAR = ("ichki", "tanlash", "saqlash")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 9011 + _N, 9387 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
UTC = datetime.timezone.utc


class Telegram(U.Telegram):
    """Bir so'rovda bir nechta xabarni uzatadi (haqiqiysi kabi: berilgan tartibda, har biriga alohida tasodifiy raqam) va
    o'chirishda ayrim xabarlarni «o'chmadi» deb qoldira oladi."""

    def __init__(self):
        super().__init__()
        self.qoldir = set()                # o'chirish so'ralsa ham o'chmaydigan xabarlar

    def uzatish(self, req):
        assert len(req.id) == len(req.random_id) >= 1 and list(req.id) == sorted(req.id) and len(set(req.random_id)) == len(req.id)
        uid = req.to_peer.user_id
        if any(r in self.rid for r in req.random_id):
            raise errors.RandomIdDuplicateError(request=req)
        if uid in self.blok:
            raise errors.UserIsBlockedError(request=req)
        xs = [self.xabar.get(i) for i in req.id]
        if any(m is None or m.peer_id.user_id != req.from_peer.user_id for m in xs):
            raise errors.MessageIdInvalidError(request=req)
        if any(m.noforwards for m in xs):
            raise errors.ChatForwardsRestrictedError(request=req)
        yan, hozir = [], datetime.datetime.now(UTC)
        for m, r in zip(xs, req.random_id):
            self.keyingi += 1
            y = types.Message(id=self.keyingi, peer_id=types.PeerUser(uid), out=True, message=m.message, media=m.media, entities=m.entities, date=hozir,
                              fwd_from=None if req.drop_author else m.fwd_from or types.MessageFwdHeader(date=m.date, from_id=types.PeerUser(BOT if m.out else m.peer_id.user_id)))
            self.rid[r], self.xabar[y.id] = y.id, y
            self.uzatildi.append((uid, m.id, bool(req.drop_author), y.id))
            yan += [types.UpdateMessageID(id=y.id, random_id=r), types.UpdateNewMessage(message=copy.deepcopy(y), pts=1, pts_count=1)]
        if self.javobsiz:
            self.javobsiz -= 1
            raise ConnectionError("javob yo'lda yo'qoldi")
        i = P.index(uid)
        return types.Updates(updates=yan, users=[types.User(id=uid, access_hash=77 + i, first_name=S.ISMLAR[i].split(" ")[0], last_name=S.ISMLAR[i].partition(" ")[2] or None)],
                             chats=[], date=hozir, seq=0)

    def ochir(self, req):
        if not self.qoldir:
            return super().ochir(req)
        self.ochirish.append((list(req.id), req.revoke))
        n = sum(1 for i in req.id if i not in self.qoldir and self.xabar.pop(i, None) is not None)
        self.pts += n
        return types.messages.AffectedMessages(pts=self.pts, pts_count=n)


def yozishma(b, s):
    """Dilnoza bilan yozishma: botning yangi va eski xabarlari, odamning xabarlari, rasm, himoyalangan, xizmat va o'chirilgan xabar."""
    qosh = H.qoshuvchi(b, s)
    qosh(150001, 1, "Birinchi javob", yosh=600)
    qosh(150002, 1, "Savol A", out=False, yosh=540)
    qosh(150003, 1, "Eski javob", yosh=3 * 86400)
    qosh(150004, 1, "Mana chek", out=False, media=U.rasmli(), yosh=480)
    qosh(150005, 1, "Ikkinchi javob https://example.com/yol", yosh=420)
    qosh(150006, 1, "", out=False, media=U.rasmli(11), yosh=400)
    qosh(150007, 1, "Uchinchi javob", yosh=360)
    b.baza.xabar_yoz([S.xb(150008, 1, "to'lov qabul qilindi", kind="service", date=S.HOZIR - 300), S.xb(150009, 1, "o'chgan xabar", out=1, date=S.HOZIR - 240)])
    b.baza.ochirilgan([150009])
    b.baza.c.commit()
    qosh(150010, 1, "Himoyalangan kino", noforwards=True, yosh=200)
    qosh(150011, 1, "Oxirgi javob", yosh=100)


# ================================================================ 1. ichki qism
async def ichki_sinov(b, s):
    yozishma(b, s)
    b.men = dict(b.men, id=BOT)
    n0, k0 = len(s.uzatildi), s.sorov.count("ForwardMessages")
    yangi = await b.uzat(P[2], P[1], [150005, 150001, 150004, 150001])
    x = B.xabarlar(b.oq, P[2])["xabarlar"][-3:]
    belgi("bir nechta xabar bitta so'rov bilan, yozilgan tartibida uzatiladi (takrori bir marta); yangi raqamlari qaytadi",
          s.sorov.count("ForwardMessages") == k0 + 1 and [u[1] for u in s.uzatildi[n0:]] == [150001, 150004, 150005] and [v["id"] for v in x] == yangi
          and [v["text"] for v in x] == ["Birinchi javob", "Mana chek", "Ikkinchi javob https://example.com/yol"] and x[1]["kind"] == "photo"
          and all(v["out"] == 1 and v["fwd"] for v in x) and b._uz_rid == {}, "%s %s" % (yangi, [v["text"] for v in x]))
    yangi = await b.uzat(P[3], P[1], [150002, 150007], True)
    x = B.xabarlar(b.oq, P[3])["xabarlar"][-2:]
    belgi("ismini yashirib uzatish hamma tanlangan xabarga tegishli", [v["fwd"] for v in x] == [None, None] and all(u[2] for u in s.uzatildi[-2:]) and len(yangi) == 2)
    n = len(s.uzatildi)
    r = [await H.xato(b.uzat(P[2], P[1], [])), await H.xato(b.uzat(P[2], P[1], list(range(150001, 150001 + 101)))), await H.xato(b.uzat(P[2], P[1], [150001, 150009])),
         await H.xato(b.uzat(P[2], P[1], [150001, 150008])), await H.xato(b.uzat(P[2], P[1], [150001, 150010])), await H.xato(b.uzat(P[2], P[3], [150001, 150002])),
         await H.xato(b.uzat(P[2], P[1], [150001, "x"]))]
    belgi("uzatib bo'lmaydigan tanlov tushunarli sababi bilan rad etiladi va hech narsa ketmaydi",
          [k in (v or "") for k, v in zip(("tanlanmagan", "100 tagacha", "biri o'chirilgan", "Xizmat", "biri himoyalangan", "topilmadi", "invalid literal"), r)] == [True] * 7
          and len(s.uzatildi) == n and b._uz_rid == {}, "%s" % r)
    s.javobsiz, n = 1, len(s.uzatildi)
    r = [await H.xato(b.uzat(P[5], P[1], [150001, 150002]))]
    r += [await b.uzat(P[5], P[1], [150001, 150002]), len(s.uzatildi) - n, dict(b._uz_rid)]
    belgi("javobi yo'lda yo'qolgan uzatish qayta bosilsa xabarlar ikki marta bormaydi", "uzatilmadi" in r[0] and r[1:] == [[None, None], 2, {}], "%s" % r)

    # --- o'chirish
    n = len(s.ochirish)
    och = await b.xabarlar_ochir(P[1], [150007, 150001, 150007])
    x = {v["id"]: v["deleted"] for v in B.xabarlar(b.oq, P[1])["xabarlar"]}
    belgi("bir nechta xabar bitta so'rov bilan o'chiriladi va ilovada «o'chirilgan» bo'lib qoladi", och == [150001, 150007] and s.ochirish[n:] == [([150001, 150007], True)]
          and x[150001] == 1 and x[150007] == 1 and x[150005] == 0 and 150001 not in s.xabar, "%s %s" % (och, s.ochirish[n:]))
    n = len(s.ochirish)
    r = [await H.xato(b.xabarlar_ochir(P[1], [])), await H.xato(b.xabarlar_ochir(P[1], [150005, 150002])), await H.xato(b.xabarlar_ochir(P[1], [150005, 150001])),
         await H.xato(b.xabarlar_ochir(P[2], [150005])), await H.xato(b.xabarlar_ochir(P[1], list(range(1, 102))))]
    r.append(await H.xato(b.xabarlar_ochir(P[1], [150005, 150003])))              # 150003 — 48 soatdan eski: Telegram rad etadi
    belgi("o'chirib bo'lmaydigan tanlov rad etiladi: bo'sh, odamning xabari, allaqachon o'chirilgan, boshqa suhbatniki, 100 tadan ko'p, 48 soatdan eski",
          [k in (v or "") for k, v in zip(("tanlanmagan", "Faqat bot yuborgan", "allaqachon", "topilmadi", "100 tagacha", "48 soat"), r)] == [True] * 6
          and len(s.ochirish) == n + 1 and B.xabar_ol(b.oq, P[1], 150005)["deleted"] == 0, "%s" % r)
    s.qoldir = {150005}
    och = await b.xabarlar_ochir(P[1], [150005, 150011])
    x = (B.xabar_ol(b.oq, P[1], 150005)["deleted"], B.xabar_ol(b.oq, P[1], 150011)["deleted"])
    s.qoldir = {150005, 150010}
    r = await H.xato(b.xabarlar_ochir(P[1], [150005, 150010]))
    s.qoldir = set()
    belgi("Telegram ayrimlarini o'chirmasa — faqat haqiqatan o'chgani belgilanadi; hech biri o'chmasa — xato", och == [150011] and x == (0, 1) and "o'chirmadi" in (r or ""), "%s %s %s" % (och, x, r))
    s.xatolar = [("DeleteMessages", ConnectionError("uzildi"))]
    r = await H.xato(b.xabarlar_ochir(P[1], [150005, 150010]))
    belgi("aloqa uzilsa xato aytiladi va xabarlarning haqiqiy holati keyin qayta o'qiladi", "Aloqa uzildi" in (r or "") and {150005, 150010} <= b._yangila, "%s %s" % (r, b._yangila))
    b._yangila.clear()


def saqlanadigan(b):
    """Faylga saqlash sinovi uchun yozishma: zararli belgilar, bezak, javob, rasm, fayl, tugmalar, xizmat, o'chirilgan, uzatilgan, ovoz."""
    def x(mid, matn, out=0, **k):
        return dict(S.xb(mid, 0, matn, out, **k), peer=UID)

    b.baza.c.execute("INSERT OR REPLACE INTO users(id, first_name, last_name, username) VALUES(?,?,?,?)", (UID, "Ra'no", "<b>Qodirova</b>", "rano_q"))
    b.baza.xabar_yoz([
        x(160001, 'Salom <script>window.XSS=1</script> & "narx"?', date=S.HOZIR - 90000),
        x(160002, "Qalin, havola va 😀 kursiv", 1, date=S.HOZIR - 600,
          ent=[["b", 0, 5], ["h", 7, 6, 'https://example.com/a?x=1&y="2"'], ["i", 20, 6], ["h", 14, 2, "javascript:alert(1)"]]),
        x(160003, "Mana chek", kind="photo", info={"w": 100, "h": 50, "size": 123456}, reply_to=160002, date=S.HOZIR - 540),
        x(160004, None, 1, kind="file", info={"name": "hisobot <1>.pdf", "size": 3 * 1048576}, buttons=[["Ha", "Yo'q"], ["<Bekor>"]], date=S.HOZIR - 480),
        x(160005, "to'lov qabul qilindi", kind="service", date=S.HOZIR - 420),
        x(160006, "eski narx", 1, edited=S.HOZIR - 300, date=S.HOZIR - 360),
        x(160007, "manzil https://example.org/yol?x=1&y=2. tugadi", fwd={"n": "Yashirin <ism>"}, date=S.HOZIR - 240),
        x(160008, None, kind="voice", info={"dur": 65, "size": 2048}, date=S.HOZIR - 180)])
    b.baza.ochirilgan([160006])
    b.baza.c.commit()


def xato_b(f, *a, **k):
    try:
        f(*a, **k)
    except B.Xato as e:
        return str(e)
    return None


def saqlash_ichki(b):
    saqlanadigan(b)
    yol, bugun = b.baza.yol, time.strftime("%Y-%m-%d", time.localtime(S.HOZIR))
    nom, tana, mime = E.suhbat_fayli(yol, UID, "html", b.men, S.HOZIR)
    h = tana.decode("utf-8")
    belgi("HTML fayl: nomi suhbatdosh va sana bilan, fayl tizimi taqiqlagan belgilarsiz", nom == "Ra'no b Qodirova b %s.html" % bugun and mime.startswith("text/html")
          and h.startswith("<!DOCTYPE html>") and "default-src 'none'" in h and "<h1>Ra&#x27;no &lt;b&gt;Qodirova&lt;/b&gt;</h1>" in h and "8 ta xabar ·" in h and "bot: Sinov boti (@sinov_bot)" in h, nom)
    belgi("HTML fayl: begona matn zararsiz — teg bo'lib ishlamaydi, xavfli havola ochilmaydi",
          "<script" not in h and "javascript:" not in h and "&lt;script&gt;window.XSS=1&lt;/script&gt; &amp; &quot;narx&quot;?" in h and "hisobot &lt;1&gt;.pdf" in h
          and "Yashirin &lt;ism&gt;" in h and "<span>&lt;Bekor&gt;</span>" in h)
    belgi("HTML fayl: bezak (qalin, kursiv, havola) saqlanadi, emoji joyni surmaydi, ochiq yozilgan manzil havola bo'ladi",
          '<b>Qalin</b>, <a href="https://example.com/a?x=1&amp;y=&quot;2&quot;" target="_blank" rel="noopener noreferrer">havola</a> va 😀 <i>kursiv</i>' in h
          and '<a href="https://example.org/yol?x=1&amp;y=2" target="_blank" rel="noopener noreferrer">https://example.org/yol?x=1&amp;y=2</a>. tugadi' in h)
    tartib = [h.index('id="x%d"' % i) for i in range(160001, 160009)]
    belgi("HTML fayl: javob, rasm va fayl nomi, tugmalar, xizmat xabari, o'chirilgan va tahrirlangan belgisi, uzatilgani, kun ajratgichlari",
          '<a class="jv" href="#x160002">Qalin, havola va 😀 kursiv</a><div class="md">Rasm · 121 KB</div><div class="m">Mana chek</div>' in h
          and '<div class="md">Fayl · hisobot &lt;1&gt;.pdf · 3,0 MB</div><div class="tg"><div><span>Ha</span><span>Yo&#x27;q</span></div>' in h
          and '<div class="xz" id="x160005">to&#x27;lov qabul qilindi · ' in h and '<div class="x c o" id="x160006">' in h and "o&#x27;chirilgan · tahrirlangan · " in h
          and '<div class="uz">uzatilgan: Yashirin &lt;ism&gt;</div>' in h and "Ovozli xabar · 1:05 · 2 KB" in h and h.count('<div class="kun">') == 2 and tartib == sorted(tartib))
    nom, tana, mime = E.suhbat_fayli(yol, UID, "txt", b.men, S.HOZIR)
    t = tana.decode("utf-8-sig")
    belgi("TXT fayl: bloknot ochadigan ko'rinishda (BOM, CRLF), kim va qachon yozgani bilan",
          nom == "Ra'no b Qodirova b %s.txt" % bugun and tana[:3] == b"\xef\xbb\xbf" and b"\n" not in tana.replace(b"\r\n", b"") and t.startswith("Suhbat: Ra'no <b>Qodirova</b> (@rano_q, ID %d)\r\nBot: Sinov boti (@sinov_bot)\r\n8 ta xabar · " % UID)
          and "\r\nRa'no <b>Qodirova</b>, [" in t and "]\r\n[javob: Qalin, havola va 😀 kursiv]\r\n[Rasm · 121 KB]\r\nMana chek\r\n" in t
          and "[Fayl · hisobot <1>.pdf · 3,0 MB]\r\n[tugma: Ha | Yo'q]\r\n[tugma: <Bekor>]" in t and "— to'lov qabul qilindi — [" in t
          and "] (tahrirlangan, o'chirilgan)\r\neski narx" in t and "[uzatilgan: Yashirin <ism>]\r\nmanzil https://example.org" in t and "[Ovozli xabar · 1:05 · 2 KB]" in t, t[:60].replace("\r\n", " / "))
    asl = E.BOLAK
    E.BOLAK = 3
    try:
        h2 = E.suhbat_fayli(yol, UID, "html", b.men, S.HOZIR)[1].decode("utf-8")
    finally:
        E.BOLAK = asl
    r = [xato_b(E.suhbat_fayli, yol, 123, "html", b.men), xato_b(E.suhbat_fayli, yol, UID, "pdf", b.men)]
    belgi("katta suhbat bo'laklab o'qiladi — natija bir xil; yo'q suhbat va noma'lum fayl turi rad etiladi",
          h2 == h and "xabar yo'q" in (r[0] or "") and "turi noto'g'ri" in (r[1] or ""), "%s" % r)
    g = E.bezak_html("a😀b", [["b", 0, 99], ["i", 1, 2], ["u", 3, 1], ["x", 0, 1], ["b", -1, 2], ["b", 1], "yomon", ["h", 0, 1, None]])
    g2 = E.bezak_html("@sinov_bot va @ab", [["m", 0, 10], ["m", 14, 3], ["l", 11, 2]])
    belgi("bezak: ichma-ich va chegaradan chiqqan bezak buzmaydi, noto'g'ri yozuvlar tashlab ketiladi, @username havola bo'ladi",
          g == "<b>a<i>😀</i><u>b</u></b>" and g2 == '<a href="https://t.me/sinov_bot" target="_blank" rel="noopener noreferrer">@sinov_bot</a> '
          '<a href="https://va" target="_blank" rel="noopener noreferrer">va</a> @ab' and E.bezak_html("<&>", None) == "&lt;&amp;&gt;", "%s | %s" % (g, g2))

    # --- belgilar zaxirasi
    Z, c = b.baza, b.baza.c
    Z.belgila([P[2], P[5]], "qada")
    Z.belgila([P[3]], "arxiv")
    Z.belgila([P[4]], "ovozsiz", 1)
    Z.belgila([P[6]], "ovozsiz", S.HOZIR + 7200)
    Z.belgila([P[7]], "ovozsiz", S.HOZIR - 60)                # muddati o'tgan
    Z.izoh_yoz(P[6], "Doimiy mijoz\nchegirma 10%")
    j1, j2 = Z.jild_yoz("Mijozlar"), Z.jild_yoz("Hamkorlar")
    Z.jild_azo(j1, [P[2], P[6]], True)
    Z.jild_azo(j2, [P[8]], True)
    Z.tayyor_yoz("Salom", "Assalomu alaykum!", [["b", 0, 8]])
    Z.tayyor_yoz("Narx", "Narxi 185 000 so'm")
    Z.soz_yoz("kuzat", ["to'lov", "admin"])
    Z.soz_yoz("jv_ogoh", 5)
    c.commit()
    z = B.zaxira_ol(b.oq)
    kut = {P[2]: {"jildlar": ["Mijozlar"]}, P[3]: {"arxiv": 1}, P[4]: {"ovozsiz": 1}, P[5]: {}, P[6]: {"ovozsiz": S.HOZIR + 7200, "izoh": "Doimiy mijoz\nchegirma 10%", "jildlar": ["Mijozlar"]},
           P[7]: {"ovozsiz": S.HOZIR - 60}, P[8]: {"jildlar": ["Hamkorlar"]}}
    sz = {x["peer"]: {k: v for k, v in x.items() if k not in ("peer", "qadalgan")} for x in z["suhbatlar"]}
    qad = {x["peer"]: x.get("qadalgan") for x in z["suhbatlar"]}
    belgi("zaxira: faqat belgisi bor suhbatlar, jildlar, tayyor javoblar, kuzatuv so'zlari va sozlamalar — xabarlar kirmaydi",
          sz == kut and qad[P[2]] > qad[P[5]] > 0 and qad[P[3]] is None and z["jildlar"] == ["Mijozlar", "Hamkorlar"]
          and z["tayyor"] == [{"nom": "Salom", "matn": "Assalomu alaykum!", "ent": [["b", 0, 8]]}, {"nom": "Narx", "matn": "Narxi 185 000 so'm", "ent": None}]
          and z["kuzat"] == ["to'lov", "admin"] and z["sozlama"] == {"jv_ogoh": 5, "oq_javob": 0, "kuzat_bildir": 1} and "xabar" not in json.dumps(z), "%s" % sz)
    nom, tana = E.zaxira_fayli([(BOT, "sinov_bot", b.oq)], "2.6.0", S.HOZIR)
    d = json.loads(tana.decode("utf-8"))
    belgi("zaxira fayli: nomida sana, ichida turi, versiyasi va bot bo'limi", nom == "bot-oynasi-belgilar %s.json" % time.strftime("%Y-%m-%d %H-%M", time.localtime(S.HOZIR))
          and d["tur"] == "bot-oynasi-belgilar" and d["versiya"] == 1 and d["ilova"] == "2.6.0" and d["vaqt"] == S.HOZIR and list(d["botlar"]) == [str(BOT)]
          and d["botlar"][str(BOT)]["username"] == "sinov_bot" and E.zaxira_oqi(d)[BOT]["jildlar"] == ["Mijozlar", "Hamkorlar"], nom)

    # --- tiklash: boshqa (yangi) bazaga
    Y = B.Baza(os.path.join(S.PAPKA, "ikkinchi.db"))
    Y.user_yoz([S.odam(i) for i in (2, 3, 5, 7, 9)])
    Y.xabar_yoz([S.xb(170000 + i, i, "salom") for i in (2, 3, 5, 7, 9)])
    Y.belgila([P[5]], "qada")
    eski_qad = Y.c.execute("SELECT qadalgan FROM dialogs WHERE peer=?", (P[5],)).fetchone()[0]
    Y.belgila([P[9]], "qada")
    Y.izoh_yoz(P[2], "o'zimning izohim")
    Y.tayyor_yoz("salom", "boshqacha matn")
    Y.soz_yoz("kuzat", ["Admin", "qaytar"])
    Y.c.commit()
    bolim = E.zaxira_oqi(d)[BOT]
    bolim["suhbatlar"] += [{"peer": P[9], "arxiv": 1}, {"peer": P[2], "izoh": "fayldagi izoh"}][:1]
    bolim["suhbatlar"] = [dict(x, izoh="fayldagi izoh") if x["peer"] == P[2] else x for x in bolim["suhbatlar"]]
    hisobot, ozg = Y.zaxira_tikla(bolim, S.HOZIR)
    Y.c.commit()
    q = {r["peer"]: dict(r) for r in Y.c.execute("SELECT peer, qadalgan, arxiv, ovozsiz, izoh FROM dialogs")}
    azo = sorted((r[0], r[1]) for r in Y.c.execute("SELECT j.nom, a.peer FROM jild_azo a JOIN jild j ON j.id=a.jild"))
    belgi("tiklash: bor suhbatlarga belgi qo'shiladi, yo'q suhbatlarniki kutib turadi; jildlar, tayyor javoblar va kuzatuv so'zlari qo'shiladi",
          hisobot == {"suhbat": 2, "kutadi": 3, "jild": 2, "tayyor": 1, "kuzat": 1, "sigmadi": []} and ozg == {P[2], P[3]}
          and q[P[2]]["qadalgan"] == qad[P[2]] and q[P[3]]["arxiv"] == 1 and azo == [("Mijozlar", P[2])] and Y.belgi_kut == {P[4], P[6], P[8]}
          and [t["nom"] for t in B.tayyorlar(Y.c)] == ["salom", "Narx"] and B.kuzat_sozlar(Y.c) == ["Admin", "qaytar", "to'lov"]
          and B.sozlama(Y.c)["jv_ogoh"] == 5, "%s %s %s" % (hisobot, ozg, azo))
    belgi("tiklash hech narsani o'chirmaydi: o'z izoh ostiga qo'shiladi, qadalgan joyida qoladi va arxivga tushmaydi, o'tgan muddatli ovozsizlik qo'yilmaydi, bor tayyor javob o'zgarmaydi",
          q[P[2]]["izoh"] == "o'zimning izohim\nfayldagi izoh" and q[P[5]]["qadalgan"] == eski_qad and q[P[9]]["qadalgan"] and q[P[9]]["arxiv"] == 0
          and q[P[7]]["ovozsiz"] == 0 and B.tayyorlar(Y.c)[0]["matn"] == "boshqacha matn", "%s" % q)
    Y.soz_yoz("jv_ogoh", 15)                                   # bu yerda o'zgartirilgan sozlama zaxiradagi (5) bilan almashtirilmaydi
    h2, o2 = Y.zaxira_tikla(bolim, S.HOZIR)
    Y.c.commit()
    belgi("qayta tiklash zararsiz: hech narsa ikki marta qo'shilmaydi, o'zgartirilgan sozlama joyida qoladi", h2 == {"suhbat": 0, "kutadi": 3, "jild": 0, "tayyor": 0, "kuzat": 0, "sigmadi": []} and o2 == set()
          and B.sozlama(Y.c)["jv_ogoh"] == 15 and B.sozlama(Y.c)["kuzat_bildir"] == 1
          and Y.c.execute("SELECT izoh FROM dialogs WHERE peer=?", (P[2],)).fetchone()[0] == "o'zimning izohim\nfayldagi izoh"
          and Y.c.execute("SELECT COUNT(*) FROM belgi_kut").fetchone()[0] == 3, "%s" % h2)
    Y.user_yoz([S.odam(6)])
    Y.xabar_yoz([S.xb(170100, 6, "men keldim")])
    yangi, _, _ = Y.azolar_yoz([{"id": P[4], "ism": "Sardor", "username": None, "qoshilgan": S.HOZIR - 1000, "faol": S.HOZIR - 500}])
    Y.c.commit()
    q = {r["peer"]: dict(r) for r in Y.c.execute("SELECT peer, qadalgan, arxiv, ovozsiz, izoh FROM dialogs")}
    azo = sorted((r[0], r[1]) for r in Y.c.execute("SELECT j.nom, a.peer FROM jild_azo a JOIN jild j ON j.id=a.jild"))
    Y2 = B.Baza(Y.yol)
    belgi("kutib turgan belgi suhbat paydo bo'lganda o'zi qo'yiladi (xabar kelsa ham, ro'yxatdan qo'shilsa ham) va ilova qayta ochilganda unutilmaydi",
          q[P[6]]["izoh"] == "Doimiy mijoz\nchegirma 10%" and q[P[6]]["ovozsiz"] == S.HOZIR + 7200 and q[P[4]]["ovozsiz"] == 1 and yangi == 1
          and azo == [("Mijozlar", P[2]), ("Mijozlar", P[6])] and Y.belgi_kut == {P[8]} and Y2.belgi_kut == {P[8]}
          and [x["peer"] for x in B.zaxira_ol(Y.c)["suhbatlar"] if x.get("jildlar") == ["Hamkorlar"]] == [P[8]], "%s %s" % (q.get(P[6]), azo))
    Y2.yop()
    for i in range(B.JILD_MAKS - 2):
        Y.jild_yoz("J%d" % i)
    h3, _ = Y.zaxira_tikla(B.zaxira_tekshir({"jildlar": ["Yangi jild"], "suhbatlar": [{"peer": P[3], "jildlar": ["Yana jild", "mijozlar"]}],
                                             "tayyor": [{"nom": "x%d" % i, "matn": "m"} for i in range(B.TAYYOR_MAKS + 5)], "kuzat": ["s%d" % i for i in range(B.KUZAT_MAKS + 5)]}), S.HOZIR)
    Y.c.commit()
    belgi("chegaralar: sig'magan jild, tayyor javob va so'zlar tashlab ketiladi va bu aytiladi; bor jildga qo'shish ishlayveradi",
          h3["sigmadi"] == ["jild", "tayyor", "kuzat"] and h3["jild"] == 0 and h3["tayyor"] == B.TAYYOR_MAKS - 2 and h3["kuzat"] == B.KUZAT_MAKS - 3 and h3["suhbat"] == 1
          and Y.c.execute("SELECT COUNT(*) FROM jild").fetchone()[0] == B.JILD_MAKS and len(B.kuzat_sozlar(Y.c)) == B.KUZAT_MAKS, "%s" % h3)
    n = [Y.c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0] for t in ("jild_azo", "tayyor", "belgi_kut")]
    yomon = [None, [], {"suhbatlar": {}}, {"suhbatlar": [1]}, {"suhbatlar": [{"peer": "5"}]}, {"suhbatlar": [{"peer": True}]}, {"suhbatlar": [{"peer": 0, "arxiv": 1}]},
             {"suhbatlar": [{"peer": 5, "qadalgan": -1}]}, {"suhbatlar": [{"peer": 5, "qadalgan": 1.5}]}, {"suhbatlar": [{"peer": 5, "ovozsiz": "1"}]},
             {"suhbatlar": [{"peer": 5, "izoh": 7}]}, {"suhbatlar": [{"peer": 5, "jildlar": "a"}]}, {"suhbatlar": [{"peer": 5, "jildlar": [1]}]}, {"jildlar": [None]},
             {"tayyor": [{"nom": "a"}]}, {"tayyor": [{"nom": "a", "matn": "m", "ent": [["b", "0", 1]]}]}, {"tayyor": [{"nom": "a", "matn": "m", "ent": "x"}]}, {"tayyor": ["a"]},
             {"kuzat": [1]}, {"kuzat": "soz"}, {"sozlama": []}, {"suhbatlar": [{"peer": 1 << 70, "arxiv": 1}]}]
    r = [xato_b(B.zaxira_tekshir, v) for v in yomon]
    toza = B.zaxira_tekshir({"suhbatlar": [{"peer": 5}, {"peer": 6, "arxiv": 1, "begona": [1]}, {"peer": 6, "arxiv": 1}, {"peer": -9, "izoh": "  ", "jildlar": [" A  b ", "a b", ""]}],
                             "jildlar": ["  Bir   ikki ", "bir ikki", ""], "tayyor": [{"nom": " N ", "matn": "m", "ent": []}, {"nom": "n", "matn": "boshqa"}, {"nom": "", "matn": "m"}, {"nom": "u", "matn": "x" * 4097}],
                             "kuzat": [" a  b ", ""], "sozlama": {"jv_ogoh": 3, "oq_javob": 1, "boshqa": 1, "kuzat_bildir": True}, "username": "x"})
    r2 = [xato_b(E.zaxira_oqi, v) for v in ({}, [], {"tur": "boshqa", "botlar": {}}, {"tur": E.ZAXIRA_TUR, "versiya": 1}, {"tur": E.ZAXIRA_TUR, "versiya": 2, "botlar": {}},
                                             {"tur": E.ZAXIRA_TUR, "versiya": 1, "botlar": {"abc": {}}}, {"tur": E.ZAXIRA_TUR, "versiya": 1, "botlar": {"5": []}},
                                             {"tur": E.ZAXIRA_TUR, "versiya": "1", "botlar": {}}, {"tur": E.ZAXIRA_TUR, "versiya": True, "botlar": {}}, {"tur": E.ZAXIRA_TUR, "botlar": {}})]
    belgi("buzilgan yoki begona fayl butunlay rad etiladi; ortiqcha va takror yozuvlar tozalanadi",
          r == ["Zaxira fayli buzilgan."] * len(yomon) and toza == {"suhbatlar": [{"peer": 6, "arxiv": 1}, {"peer": -9, "jildlar": ["A b", "a b"]}], "jildlar": ["Bir ikki"],
                                                                 "tayyor": [{"nom": "N", "matn": "m", "ent": None}], "kuzat": ["a b"], "sozlama": {"oq_javob": 1}}
          and ["zaxirasi emas" in (x or "") for x in r2] == [True, True, True, True] + [False] * 6 and "yangiroq versiyasida" in r2[4] and r2[5:] == ["Zaxira fayli buzilgan."] * 5
          and n == [Y.c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0] for t in ("jild_azo", "tayyor", "belgi_kut")], "%s | %s | %s" % (r, toza, r2))
    Y.yop()


async def api_sinovi(b, s):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None):
            async with (h.get(ASOS + yol) if body is None else h.post(ASOS + yol, json=body)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)

        n = len(s.uzatildi)
        s1, d1 = await J("/api/uzat", {"bot": BOT, "peer": P[6], "kimdan": P[1], "idlar": [150005, 150002]})
        s2, d2 = await J("/api/ochir", {"bot": BOT, "peer": P[1], "idlar": [150005, 150010]})
        belgi("API: bir nechta xabarni uzatish va o'chirish", s1 == 200 and len(d1["idlar"]) == 2 and all(d1["idlar"]) and [u[1] for u in s.uzatildi[n:]] == [150002, 150005]
              and s2 == 200 and d2["ochgan"] == [150005, 150010] and [x["deleted"] for x in d2["xabarlar"]] == [1, 1], "%s %s" % (d1, d2.get("ochgan")))
        yomon = [("/api/uzat", {"bot": BOT, "peer": P[6], "kimdan": P[1], "idlar": "150002"}), ("/api/uzat", {"bot": BOT, "peer": P[6], "kimdan": P[1], "idlar": ["150002"]}),
                 ("/api/uzat", {"bot": BOT, "peer": P[6], "kimdan": P[1], "idlar": [True]}), ("/api/uzat", {"bot": BOT, "peer": P[6], "kimdan": P[1], "idlar": []}),
                 ("/api/ochir", {"bot": BOT, "peer": P[1], "idlar": {"a": 1}}), ("/api/ochir", {"bot": BOT, "peer": P[1], "idlar": [1.5]}), ("/api/ochir", {"bot": BOT, "peer": P[1], "idlar": []})]
        kod = [(await J(y, d))[0] for y, d in yomon]
        belgi("API: noto'g'ri ro'yxatlar rad etiladi", kod == [400] * len(yomon) and len(s.uzatildi) == n + 2, "%s" % kod)

        # --- faylga saqlash va zaxira
        async def F2(yol, **k):
            async with h.request(k.pop("metod", "GET"), ASOS + yol, **k) as r:
                return r.status, dict(r.headers), await r.read()

        k1, h1, t1 = await F2("/api/eksport?bot=%d&peer=%d&tur=html" % (BOT, UID))
        k2, h2, t2 = await F2("/api/eksport?bot=%d&peer=%d&tur=txt" % (BOT, UID), headers={"X-Bot-Oyna": "0"})
        kod = [(await F2(y))[0] for y in ("/api/eksport?bot=%d&peer=%d&tur=pdf" % (BOT, UID), "/api/eksport?bot=%d&peer=1" % BOT, "/api/eksport?bot=%d" % BOT, "/api/eksport?bot=5&peer=%d" % UID)]
        belgi("API: suhbat fayli yuklab olinadigan bo'lib keladi (havola orqali ham), brauzer uni sahifa qilib ochmaydi",
              k1 == k2 == 200 and h1["Content-Type"] == "application/octet-stream" and h1["X-Content-Type-Options"] == "nosniff"
              and h1["Content-Disposition"].startswith("attachment; filename*=UTF-8''Ra%27no%20b%20Qodirova%20b%20") and h1["Content-Disposition"].endswith(".html")
              and t1.startswith(b"<!DOCTYPE html>") and b"<script" not in t1 and h2["Content-Disposition"].endswith(".txt") and t2[:3] == b"\xef\xbb\xbf"
              and kod == [400, 400, 400, 404], "%s %s %s" % (k1, h1.get("Content-Disposition"), kod))
        k1, h1, t1 = await F2("/api/zaxira", headers={"X-Bot-Oyna": "0"})
        d = json.loads(t1)
        Z = b.baza
        oldin = (B.zaxira_ol(b.oq), Z.c.execute("SELECT COUNT(*) FROM belgi_kut").fetchone()[0])
        k2, _, t2 = await F2("/api/zaxira", metod="POST", data=t1, headers={"Content-Type": "application/json"})
        d2 = dict(d, botlar=dict(d["botlar"], **{"123": dict(d["botlar"][str(BOT)], username="boshqa_bot", suhbatlar=[{"peer": 1, "arxiv": 1}]), "456": {"username": "<x>"}}))
        d2["botlar"][str(BOT)] = dict(d["botlar"][str(BOT)], suhbatlar=[{"peer": 7999999999, "izoh": "hali yo'q odam"}, {"peer": P[9], "izoh": "API orqali"}], jildlar=["API jild"])
        rev = b.rev
        k3, _, t3 = await F2("/api/zaxira", metod="POST", data=json.dumps(d2).encode(), headers={"Content-Type": "application/json"})
        r3 = json.loads(t3)
        belgi("API: zaxira fayli olinadi; o'zini qayta tiklash hech narsani o'zgartirmaydi; boshqa ilovadagi botning bo'limi o'tkazib yuboriladi",
              k1 == 200 and h1["Content-Disposition"].startswith("attachment; filename*=UTF-8''bot-oynasi-belgilar%20") and h1["Content-Type"] == "application/octet-stream"
              and d["tur"] == "bot-oynasi-belgilar" and str(BOT) in d["botlar"] and k2 == 200
              and json.loads(t2) == {"botlar": [{"suhbat": 0, "kutadi": 0, "jild": 0, "tayyor": 0, "kuzat": 0, "sigmadi": [], "bot": BOT, "nom": "@sinov_bot"}], "yoq": []}
              and k3 == 200 and r3 == {"botlar": [{"suhbat": 1, "kutadi": 1, "jild": 1, "tayyor": 0, "kuzat": 0, "sigmadi": [], "bot": BOT, "nom": "@sinov_bot"}], "yoq": ["@boshqa_bot", "ID 456"]}
              and B.suhbat(b.oq, P[9])["izoh"] == "API orqali" and Z.belgi_kut == {7999999999} and b.rev > rev and oldin[1] == 0, "%s %s %s" % (k2, t2[:200], r3))
        yomon = [b"salom", b"[1,2]", b'{"tur":"bot-oynasi-belgilar","versiya":1,"botlar":{"%d":{"suhbatlar":[{"peer":"x"}]}}}' % BOT, b"\xff\xfe", b"[" * 100000,
                 json.dumps(dict(d, versiya=2)).encode()]
        r = [await F2("/api/zaxira", metod="POST", data=v) for v in yomon]
        katta = await F2("/api/zaxira", metod="POST", data=b" " * (16 * 1024 * 1024 + 5))
        ruxsatsiz = await F2("/api/zaxira", metod="POST", data=t1, headers={"X-Bot-Oyna": "0"})
        belgi("API: begona, buzilgan, juda katta yoki boshqa versiyadagi fayl rad etiladi va hech narsa yozilmaydi; belgisiz so'rov o'tmaydi",
              [x[0] for x in r] == [400] * 6 and ["zaxirasi emas" in json.loads(x[2])["xato"] for x in r] == [True, True, False, True, True, False]
              and json.loads(r[2][2])["xato"] == "Zaxira fayli buzilgan." and "yangiroq" in json.loads(r[5][2])["xato"] and katta[0] == 400 and "juda katta" in json.loads(katta[2])["xato"]
              and ruxsatsiz[0] == 403 and B.suhbat(b.oq, P[9])["izoh"] == "API orqali", "%s %s %s" % ([x[0] for x in r], katta[0], ruxsatsiz[0]))


# ================================================================ 2. sahifa: tanlash
YORDAM = """
  window.xel = t => xab(t).closest('.xq');
  window.xbos = (t, o) => { const e = typeof t === 'string' ? xab(t).querySelector('.ost') : t; const r = e.getBoundingClientRect();
    return e.dispatchEvent(new MouseEvent('click', Object.assign({bubbles: true, cancelable: true, clientX: r.left + 3, clientY: r.top + 3}, o || {}))); };
  window.tanl = () => $h('.xq.tanl').map(e => (e.querySelector('.matn') || {textContent: '[' + (e.querySelector('.xizmat') ? 'xizmat' : 'rasm') + ']'}).textContent.slice(0, 14));
  window.panel = () => { const q = $q('#xtq'); return q.hidden ? null : {n: q.querySelector('b').textContent, t: [...q.querySelectorAll('.tugma')].map(b => b.textContent + (b.disabled ? '-' : ''))}; };
  window.ptug = nom => [...$q('#xtq').querySelectorAll('.tugma')].find(b => b.textContent.startsWith(nom));
  // yuklab olish: fayl diskka tushmaydi — havolasi yozib olinadi, ichini sinov o'zi so'rab ko'radi
  window.__yuk = []; { const asl = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () {
    if (this.hasAttribute('download')) { window.__yuk.push(this.getAttribute('href')); return; } return asl.call(this); }; }
  window.sozb = () => $h('#sozq .sbolim h4').map(e => e.textContent);
  window.sozoch = async () => { $q('#menyut') ? $q('#menyut').click() : $h('.ikon').find(b => b.title === 'Botlar va sozlamalar').click(); await kut(60);
    $h('.menyu button, #menyu button').find(b => b.textContent === 'Sozlamalar').click(); await kutil(() => sozb().length >= 3); };
  window.oyna2 = () => { const p = $h('.parda').pop(); return p && p.id !== 'sozq' ? {s: p.querySelector('h3').textContent, m: (p.querySelector('p') || {}).textContent, t: [...p.querySelectorAll('.oynat .tugma')].map(b => b.textContent)} : null; };
  window.otug = nom => [...$h('.parda').pop().querySelectorAll('.tugma')].find(b => b.textContent === nom);
  window.zxber = (matn, nom) => { const q = $q('#zxfayl'), d = new DataTransfer(); d.items.add(new File([matn], nom || 'zaxira.json', {type: 'application/json'})); q.files = d.files; q.dispatchEvent(new Event('change', {bubbles: true})); };
"""


class Sahifa(T.Sahifa):
    pass


async def q_tanlash(w, b, s):
    yozishma(b, s)
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Oxirgi javob'))")
    v = await w.js("const m = await xmenyu('Birinchi javob'); band('Tanlash').click(); await kutil(() => panel()); const q = $q('#xtq').getBoundingClientRect(), s = $q('#sbosh').getBoundingClientRect(); "
                   "return {m, p: panel(), t: tanl(), qopladi: Math.abs(q.top - s.top) < 1 && Math.abs(q.height - s.height) < 1 && Math.abs(q.width - s.width) < 1, "
                   "ustida: document.elementFromPoint(s.left + s.width / 2, s.top + s.height / 2).closest('#xtq') !== null}")
    belgi("menyudagi «Tanlash» tanlashni boshlaydi: sarlavha o'rnida panel — nechta tanlangani va Uzatish, Nusxa, O'chirish",
          isinstance(v, dict) and v["m"] == ["Javob berish", "Tahrirlash", "Uzatish…", "Nusxa olish", "Tayyor javob qilib saqlash", "Tanlash", "O'chirish"]
          and v["p"] == {"n": "1 ta xabar tanlandi", "t": ["Uzatish", "Nusxa", "O'chirish"]} and v["t"] == ["Birinchi javob"] and v["qopladi"] and v["ustida"], "%s" % v)
    v = await w.js("xbos('Savol A'); xbos('Mana chek'); const a = [panel().n, tanl()]; xbos('Savol A'); const b2 = [panel().n, tanl()]; xbos($q('#xabarlar .xizmat')); "
                   "return {a, b2, c: [panel().n, tanl()], korgich: !!$q('.korgich')}")
    belgi("tanlash paytida oddiy bosish ham tanlaydi, yana bosilsa chiqaradi; xizmat xabari tanlanmaydi",
          v == {"a": ["3 ta xabar tanlandi", ["Birinchi javob", "Savol A", "Mana chek"]], "b2": ["2 ta xabar tanlandi", ["Birinchi javob", "Mana chek"]],
                "c": ["2 ta xabar tanlandi", ["Birinchi javob", "Mana chek"]], "korgich": False}, "%s" % v)
    v = await w.js("const r = xab('Mana chek').querySelector('.pufak img, .pufak .rasm, .pufak button'); const ochildi = r ? (r.click(), await kut(150), !!$q('.korgich')) : null; const t1 = tanl(); "
                   "const a = xab('Ikkinchi javob').querySelector('a'); const bordi = a ? !a.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true})) : null; "
                   "return {ochildi, t1, bordi, t2: tanl(), p: panel().n}")
    belgi("tanlash paytida rasm ochilmaydi va havola bosilmaydi — xabar tanlanadi", isinstance(v, dict) and v["ochildi"] is False and v["t1"] == ["Birinchi javob"]
          and v["bordi"] is True and v["t2"] == ["Birinchi javob", "Ikkinchi javob"], "%s" % v)
    v = await w.js("xbos('Uchinchi javob', {shiftKey: true}); const a = tanl(); xbos('Oxirgi javob', {shiftKey: true}); return {a, b2: tanl(), p: panel(), belgi: String(getSelection())}")
    belgi("Shift bilan bosilsa oradagi xabarlar ham tanlanadi (xizmat xabaridan tashqari), matn belgilanib qolmaydi",
          isinstance(v, dict) and v["a"] == ["Birinchi javob", "Ikkinchi javob", "[rasm]", "Uchinchi javob"]
          and v["b2"] == ["Birinchi javob", "Ikkinchi javob", "[rasm]", "Uchinchi javob", "o'chgan xabar", "Himoyalangan k", "Oxirgi javob"]
          and v["p"] == {"n": "7 ta xabar tanlandi", "t": ["Uzatish (6)", "Nusxa", "O'chirish (5)"]} and v["belgi"] == "", "%s" % v)
    await w.rasm("tanlash")
    v = await w.js("const m = await xmenyu(xel('Uchinchi javob')); tug($q('.km'), 'Escape'); await kut(30); const m2 = await xmenyu(xel('Savol A')); tug($q('.km'), 'Escape'); return {m, m2}")
    belgi("tanlangan xabar ustidagi menyu tanlanganlarning hammasiga tegishli; tanlanmaganida — odatdagi menyu",
          v == {"m": ["Uzatish… (6)", "Nusxa olish (7)", "Tanlovdan chiqarish", "Tanlovni bekor qilish", "O'chirish (5)"],
                "m2": ["Javob berish", "Uzatish…", "Nusxa olish", "Tayyor javob qilib saqlash", "Tanlash"]}, "%s" % v)
    await w.bos("Escape")
    v1 = await w.js("await kut(40); return {p: panel(), t: tanl(), ochiq: !!$q('#sbosh') && $q('#sbosh').textContent.includes('Dilnoza'), sinf: $q('#xabarlar').classList.contains('tanlash')}")
    v = await w.js("xbos('Savol A', {ctrlKey: true}); const a = [panel().n, tanl()]; xbos('Uchinchi javob', {ctrlKey: true}); return {a, b2: tanl(), p: panel()}")
    belgi("Esc tanlovni bekor qiladi (suhbat yopilmaydi); Ctrl bilan bosish tanlashni boshlaydi",
          v1 == {"p": None, "t": [], "ochiq": True, "sinf": False} and v == {"a": ["1 ta xabar tanlandi", ["Savol A"]], "b2": ["Savol A", "Uchinchi javob"],
                                                                         "p": {"n": "2 ta xabar tanlandi", "t": ["Uzatish", "Nusxa", "O'chirish (1)"]}}, "%s %s" % (v1, v))
    # --- nusxa
    v = await w.js("xbos('Mana chek'); xbos(xel('Oxirgi javob').previousElementSibling.previousElementSibling.querySelector('.ost')); window.__nusxa = null; ptug('Nusxa').click(); "
                   "await kutil(() => window.__nusxa); return {n: window.__nusxa, p: panel(), x: xabarcha()}")
    qator = (v or {}).get("n", "").split("\n") if isinstance(v, dict) else []
    belgi("nusxa: bir nechta xabar kim va qachon yozgani bilan, yozilgan tartibida; tanlov yopiladi",
          isinstance(v, dict) and v["p"] is None and v["x"] == "Nusxa olindi" and len(qator) == 11 and qator[0].startswith("Dilnoza Saidova, [") and qator[1] == "Savol A"
          and qator[3].startswith("Dilnoza Saidova, [") and qator[4] == "Mana chek" and qator[6].startswith("Sinov boti, [") and qator[7] == "Uchinchi javob"
          and qator[9].startswith("Sinov boti, [") and qator[10] == "o'chgan xabar" and qator[0].endswith("]") and len(qator[0].split("[")[1]) == 17, "%s" % v)
    await w.js("toza(); xbos('Ikkinchi javob', {ctrlKey: true}); window.__nusxa = null")
    await w.bos("Ctrl+KeyC")
    v = await w.js("await kutil(() => window.__nusxa); return [window.__nusxa, panel()]")
    belgi("Ctrl+C tanlangan xabardan nusxa oladi; bitta xabar bo'lsa — faqat matni", v == ["Ikkinchi javob https://example.com/yol", None], "%s" % v)
    # --- o'chirish
    v = await w.js("toza(); xbos('Savol A', {ctrlKey: true}); xbos('Mana chek'); const p1 = panel(); ptug(\"O'chirish\").click(); await kut(80); const s1 = savol(); "
                   "xbos('Eski javob'); xbos('Uchinchi javob'); xbos('Oxirgi javob'); return {p1, s1, p2: panel()}")
    await w.bos("Delete")
    v2 = await w.js("await kutil(() => savol()); const p = $h('.parda').pop(); return {s: savol(), mt: p.querySelector('p').textContent}")
    n = len(s.ochirish)
    v3 = await w.js("$h('.parda .tugma').find(t => t.textContent === \"O'chirish\").click(); await kutil(() => !panel() && xabarcha()); "
                    "return {x: xabarcha(), p: panel(), och: $h('.pufak.ochgan').map(e => e.querySelector('.matn').textContent)}")
    belgi("o'chirish: faqat odamning xabarlari tanlansa tugma o'chiq; aralash tanlovda nechta o'chishi aytiladi; Delete tugmasi ham ishlaydi",
          isinstance(v, dict) and v["p1"] == {"n": "2 ta xabar tanlandi", "t": ["Uzatish", "Nusxa", "O'chirish-"]} and v["s1"] is None
          and v["p2"] == {"n": "5 ta xabar tanlandi", "t": ["Uzatish", "Nusxa", "O'chirish (2)"]} and v2["s"] == ["2 ta xabarni o'chirish", "Bekor qilish"]
          and "Tanlangan 5 ta xabardan 2 tasi o'chiriladi" in v2["mt"] and "48 soat" in v2["mt"] and "suhbatdoshning chatidan ham" in v2["mt"], "%s %s" % (v, v2))
    belgi("tasdiqlangach bitta so'rov ketadi, xabarlar «o'chirilgan» bo'lib qoladi, tanlov yopiladi",
          s.ochirish[n:] == [([150007, 150011], True)] and v3 == {"x": "2 ta xabar o'chirildi", "p": None, "och": ["Uchinchi javob", "o'chgan xabar", "Oxirgi javob"]}, "%s %s" % (s.ochirish[n:], v3))
    # --- uzatish
    n, k = len(s.uzatildi), s.sorov.count("ForwardMessages")
    v = await w.js("toza(); xbos('Birinchi javob', {ctrlKey: true}); xbos('Mana chek'); xbos('Ikkinchi javob'); xbos('Uchinchi javob'); const p1 = panel(); ptug('Uzatish').click(); "
                   "await kutil(() => $h('.uzr .tjq').length); const sar = $q('.uzx').textContent; yoz($q('.uzo input'), 'jasur'); tug($q('.uzo input'), 'Enter'); "
                   "await kutil(() => !$q('.uzo') && $q('#sbosh').textContent.includes('Jasur') && !$q('#javobq').hidden); "
                   "return {p1, sar, kim: $q('#sbosh').textContent.includes('Jasur'), q: $q('#javobq b').textContent + ' | ' + $q('#javobq span').textContent, t: $q('#yubt').textContent, p: panel()}")
    belgi("uzatish: tanlanganlar (o'chirilganidan tashqari) birga uzatiladi — kimga ekani tanlanadi, o'sha suhbatda «Uzatish» ni kutib turadi",
          isinstance(v, dict) and v["p1"] == {"n": "4 ta xabar tanlandi", "t": ["Uzatish (3)", "Nusxa", "O'chirish (2)"]} and v["sar"] == "3 ta xabar: Birinchi javob …" and v["kim"]
          and v["q"] == "Uzatiladi · 3 ta xabar | Birinchi javob …" and v["t"] == "Uzatish" and v["p"] is None, "%s" % v)
    await w.rasm("tanlab_uzatish")
    v = await w.js("$q('#yubt').click(); await kutil(() => xab('Ikkinchi javob') && $q('#javobq').hidden); return {x: $h('.xq .pufak.chiq').slice(-3).map(e => (e.querySelector('.matn') || {}).textContent), "
                   "uz: $h('.xq .pufak.chiq').slice(-3).every(e => e.querySelector('.uzat')), t: $q('#yubt').textContent}")
    belgi("«Uzatish» bosilgach uchalasi bitta so'rov bilan, tartibida ketadi va suhbatda ko'rinadi",
          s.sorov.count("ForwardMessages") == k + 1 and [(u[0], u[1]) for u in s.uzatildi[n:]] == [(P[2], 150001), (P[2], 150004), (P[2], 150005)]
          and v == {"x": ["Birinchi javob", "Mana chek", "Ikkinchi javob https://example.com/yol"], "uz": True, "t": "Yuborish"}, "%s %s" % (s.uzatildi[n:], v))
    v = await w.js("xbos('Birinchi javob', {ctrlKey: true}); const a = panel().n; await och('Dilnoza'); await kutil(() => xab('Savol A')); return {a, p: panel(), t: tanl()}")
    belgi("boshqa suhbatga o'tilsa tanlov yopiladi", v == {"a": "1 ta xabar tanlandi", "p": None, "t": []}, "%s" % v)
    await w.bos("F1")
    v = await w.js("await kutil(() => $q('#tugmalar')); const r = $h('#tugmalar section').map(e => e.querySelector('h4').textContent); $q('#tugmalar')._yop(); return r")
    belgi("F1 ro'yxatida «Bir nechta xabar» bo'limi bor", isinstance(v, list) and "Bir nechta xabar" in v, "%s" % v)


async def q_saqlash(w, b, s):
    saqlanadigan(b)
    s.xabar[160003] = types.Message(id=160003, peer_id=types.PeerUser(UID), out=False, message="Mana chek", media=U.rasmli(), date=datetime.datetime.now(UTC))   # rasmi ochiladigan bo'lsin
    Z = b.baza
    Z.belgila([P[2]], "qada")
    Z.izoh_yoz(P[2], "Doimiy mijoz")
    Z.jild_azo(Z.jild_yoz("Mijozlar"), [P[2]], True)
    Z.tayyor_yoz("Salom", "Assalomu alaykum!")
    Z.c.commit()
    belgi("sahifa ochildi", await w.bor())
    await w.cdp("Page.setInterceptFileChooserDialog", enabled=True)      # fayl tanlash oynasi ochilmaydi: faylni sinov o'zi beradi
    v0 = await w.js("await sozoch(); const r = {b: sozb(), y: $q('#zxy').disabled, yt: $q('#zxy').title}; $q('#sozq')._yop(); return r")

    # --- suhbatni faylga saqlash
    v = await w.js("""await och("Ra'no"); await kutil(() => xab('Mana chek')); $q('#sbosh .ikon:last-child').click(); await kut(60); const m = bandlar()[0];
      band('Faylga saqlash…').click(); await kutil(oyna2); return {m: m.slice(0, 4), o: oyna2(), fk: document.activeElement.textContent}""")
    belgi("suhbat menyusida «Faylga saqlash…»: nechta xabar yozilishi aytiladi, sahifa (HTML) yoki oddiy matn tanlanadi",
          isinstance(v, dict) and v["m"] == ["Shu suhbatda qidirish", "Sanaga o'tish…", "Rasm va fayllar", "Faylga saqlash…"] and v["o"]["s"] == "Suhbatni faylga saqlash"
          and "«Ra'no <b>Qodirova</b>» bilan yozishma: ilovada bor 8 ta xabar faylga yoziladi" in v["o"]["m"] and "o'rnida nomi yoziladi" in v["o"]["m"]
          and v["o"]["t"] == ["Bekor qilish", "Oddiy matn (TXT)", "Sahifa (HTML)"] and v["fk"] == "Sahifa (HTML)", "%s" % v)
    await w.rasm("saqlash")
    await w.bos("Enter")
    v = await w.js("""await kutil(() => __yuk.length); const a = [...__yuk], x = xabarcha(), o = oyna2(); const r = await fetch(a[0]), t = await r.text();
      $q('#sbosh .ikon:last-child').click(); await kut(60); band('Faylga saqlash…').click(); await kutil(oyna2); otug('Oddiy matn (TXT)').click(); await kutil(() => __yuk.length === 2);
      const t2 = await (await fetch(__yuk[1])).text();
      $q('#sbosh .ikon:last-child').click(); await kut(60); band('Faylga saqlash…').click(); await kutil(oyna2); tug(document.activeElement, 'Escape'); await kut(80);
      return {a, x, o, html: [r.status, t.startsWith('<!DOCTYPE html>'), t.includes('Mana chek'), t.includes('<script'), t.includes('8 ta xabar')], y2: __yuk[1],
        txt: [t2.startsWith("Suhbat: Ra'no <b>Qodirova</b>"), t2.includes('[Rasm · 121 KB]')], n: __yuk.length, yopildi: !oyna2()}""")
    belgi("tanlangan turdagi fayl yuklab olinadi: HTML — yozishma ko'rinishida, TXT — oddiy matn; Esc — hech narsa yuklanmaydi",
          isinstance(v, dict) and v["a"] == ["/api/eksport?bot=%d&peer=%d&tur=html" % (BOT, UID)] and v["x"] == "Fayl «Yuklanmalar» papkasiga tushadi." and v["o"] is None
          and v["html"] == [200, True, True, False, True] and v["y2"] == "/api/eksport?bot=%d&peer=%d&tur=txt" % (BOT, UID) and v["txt"] == [True, True] and v["n"] == 2 and v["yopildi"], "%s" % v)

    # --- belgilar zaxirasi: bo'lim, faylga saqlash
    v = await w.js("""toza(); await sozoch(); const a = $q('#zxs'), z = await (await fetch(a.getAttribute('href'))).json();
      return {b: sozb(), t: $h('#sozq .sbolim').find(e => e.querySelector('h4').textContent === 'Belgilar zaxirasi').querySelectorAll('.tugma').length, a: [a.tagName, a.getAttribute('href'), a.hasAttribute('download'), a.textContent],
        y: $q('#zxy').disabled, tur: z.tur, bot: Object.keys(z.botlar), sz: z.botlar[%d].suhbatlar.map(x => [x.peer, !!x.qadalgan, x.izoh, x.jildlar]), tj: z.botlar[%d].tayyor.map(x => x.nom)}""" % (BOT, BOT))
    belgi("sozlamalarda «Belgilar zaxirasi» bo'limi: faylga saqlash, fayldan tiklash, ochiq suhbatga yuborish (suhbat ochilmagan bo'lsa — o'chiq)",
          isinstance(v, dict) and v["b"] == v0["b"] == ["Ko'rinish", "Javobsiz suhbatlar — @sinov_bot", "Kuzatuv so'zlari — @sinov_bot", "Yozishmalar tarixi", "Belgilar zaxirasi", "Yuklangan rasm va fayllar"]
          and v["t"] == 3 and v["a"] == ["A", "/api/zaxira", True, "Faylga saqlash"] and v0["y"] is True and "suhbatni oching" in v0["yt"] and v["y"] is False
          and v["tur"] == "bot-oynasi-belgilar" and v["bot"] == [str(BOT)] and v["sz"] == [[P[2], True, "Doimiy mijoz", ["Mijozlar"]]] and v["tj"] == ["Salom"], "%s %s" % (v0, v))
    await w.rasm("zaxira")

    # --- fayldan tiklash
    fayl = {"tur": "bot-oynasi-belgilar", "versiya": 1, "ilova": "2.6.0", "vaqt": S.HOZIR - 86400, "botlar": {
        str(BOT): {"username": "sinov_bot", "suhbatlar": [{"peer": P[3], "qadalgan": 5, "jildlar": ["VIP"]}, {"peer": P[4], "arxiv": 1}, {"peer": 7999999998, "izoh": "hali yo'q odam"}],
                   "jildlar": ["VIP"], "tayyor": [{"nom": "Manzil", "matn": "Toshkent sh."}], "kuzat": ["qarz"], "sozlama": {"jv_ogoh": 5}},
        "123": {"username": "boshqa_bot"}}}
    rev = b.rev
    v = await w.js("""const yomon = [];
      for (const [m, n] of [['salom', 'a.json'], ['{"tur":"boshqa"}', 'b.json'], [%s, 'bosh.json']]) { toza(); $q('#zxt').click(); await kutil(() => $q('#zxfayl')); zxber(m, n); await kutil(xabarcha); yomon.push(xabarcha()); }
      toza(); $q('#zxt').click(); await kutil(() => $q('#zxfayl')); zxber(%s); await kutil(oyna2); const o1 = oyna2(), fk = document.activeElement.textContent;
      otug('Bekor qilish').click(); await kut(120); return {yomon, o1, fk, qoldi: !!$q('#zxfayl'), o2: oyna2()}""" % (
        json.dumps(json.dumps({"tur": "bot-oynasi-belgilar", "versiya": 1, "botlar": {str(BOT): {"suhbatlar": []}}})), json.dumps(json.dumps(fayl, ensure_ascii=False))))
    belgi("tiklash: begona va bo'sh fayl rad etiladi; to'g'ri faylda avval ichida nima borligi ko'rsatiladi, «Bekor qilish» — hech narsa yozilmaydi",
          isinstance(v, dict) and v["yomon"] == ["Bu «Bot oynasi» belgilar zaxirasi emas."] * 2 + ["Zaxira fayli bo'sh: unda hech qanday belgi yo'q."] and v["o1"]["s"] == "Belgilarni tiklash"
          and "«zaxira.json» (" in v["o1"]["m"] and "da olingan): 3 ta suhbat belgisi, 1 ta jild, 1 ta tayyor javob, 1 ta kuzatuv so'zi — 2 ta botniki." in v["o1"]["m"]
          and "hech narsa o'chirilmaydi" in v["o1"]["m"] and v["o1"]["t"] == ["Bekor qilish", "Tiklash"] and v["fk"] == "Tiklash" and not v["qoldi"] and v["o2"] is None and b.rev == rev
          and Z.belgi_kut == set(), "%s" % v)
    v = await w.js("""$q('#zxt').click(); await kutil(() => $q('#zxfayl')); zxber(%s); await kutil(oyna2); otug('Tiklash').click(); await kutil(() => oyna2() && oyna2().s !== 'Belgilarni tiklash');
      const o = oyna2(); otug('Yopish').click(); await kutil(() => $h('#sozq .sbolim').some(e => e.textContent.includes('qarz')));
      const kz = $q('#kzsoz').textContent; $q('#sozq')._yop(); await kutil(() => $h('#bolim button').some(b => b.textContent.startsWith('VIP')));
      return {o, kz, chip: $h('#bolim button').map(b => b.textContent).filter(t => /^(VIP|Mijozlar|Kuzatuv|Arxiv)/.test(t)), bosh: $h('#royxat .qator').slice(0, 2).map(q => q.querySelector('.qism').textContent.split(' ')[0]),
        sardor: !!qat('Sardor')}""" % json.dumps(json.dumps(fayl, ensure_ascii=False)))
    q = {r["peer"]: dict(r) for r in Z.c.execute("SELECT peer, qadalgan, arxiv, izoh FROM dialogs WHERE peer IN (?,?,?)", (P[2], P[3], P[4]))}
    belgi("«Tiklash» dan keyin nima qo'shilgani aytiladi va oyna darrov yangilanadi: qadalgan suhbat tepada, jild va «Kuzatuv» bo'limi paydo bo'ladi, arxivlangani ro'yxatdan ketadi",
          isinstance(v, dict) and v["o"]["s"] == "Belgilar tiklandi" and v["o"]["m"] == "@sinov_bot: 2 ta suhbatga belgi qo'yildi, 1 ta belgi suhbati paydo bo'lishini kutadi, 1 ta jild qo'shildi, "
          "1 ta tayyor javob qo'shildi, 1 ta kuzatuv so'zi qo'shildi. @boshqa_bot bu ilovaga ulanmagan — o'tkazib yuborildi." and v["kz"] == "qarz"
          and sorted(t.rstrip("0123456789 ") for t in v["chip"]) == ["Arxiv", "Kuzatuv", "Mijozlar", "VIP"] and sorted(v["bosh"]) == ["Jasur", "Malika"] and v["sardor"] is False
          and q[P[3]]["qadalgan"] == 5 and q[P[4]]["arxiv"] == 1 and q[P[2]]["izoh"] == "Doimiy mijoz" and Z.belgi_kut == {7999999998}
          and [t["nom"] for t in B.tayyorlar(b.oq)] == ["Salom", "Manzil"] and B.sozlama(b.oq)["jv_ogoh"] == 5, "%s %s" % (v, q))

    # --- zaxirani ochiq suhbatga yuborish
    n = len(s.ketgan)
    v = await w.js("""toza(); await och('Aziz'); await sozoch(); $q('#zxy').click(); await kutil(oyna2); const o1 = oyna2(); otug('Bekor qilish').click(); await kut(100); const bk0 = !!$q('.bk');
      $q('#zxy').click(); await kutil(oyna2); otug('Faylni biriktirish').click(); await kutil(() => $q('.bk') && !$q('#sozq')); await kut(150);
      return {o1, bk0, o: oynacha(), soz: !!$q('#sozq')}""")
    await w.rasm("zaxira_yuborish")
    await w.js("yubt().click(); await kutil(() => !$q('.bk'))")
    for _ in range(100):
        if len(s.ketgan) > n:
            break
        await asyncio.sleep(0.1)
    m = s.ketgan[-1]["media"][0] if len(s.ketgan) > n else None
    nom = next((a.file_name for a in m.document.attributes if isinstance(a, types.DocumentAttributeFilename)), None) if m is not None else None
    ichi = json.loads(m.asl.decode("utf-8")) if m is not None else {}
    belgi("«Ochiq suhbatga yuborish»: kimga ketishi aytiladi, fayl odatdagi ko'rib chiqish oynachasiga tushadi va «Yuborish» bosilgandagina ketadi",
          isinstance(v, dict) and v["o1"]["s"] == "Zaxirani suhbatga yuborish" and "«Aziz Karimov» bilan suhbatga biriktiriladi" in v["o1"]["m"] and "faqat o'zingizga" in v["o1"]["m"]
          and v["o1"]["t"] == ["Bekor qilish", "Faylni biriktirish"] and v["bk0"] is False and v["soz"] is False and len(v["o"]["fayl"]) == 1
          and v["o"]["fayl"][0].startswith("bot-oynasi-belgilar %s" % time.strftime("%Y-%m-%d")) and ".json | " in v["o"]["fayl"][0]
          and len(s.ketgan) == n + 1 and s.ketgan[-1]["peer"] == P[0] and (nom or "").startswith("bot-oynasi-belgilar ") and nom.endswith(".json")
          and ichi.get("tur") == "bot-oynasi-belgilar" and [x["peer"] for x in ichi["botlar"][str(BOT)]["suhbatlar"]] == sorted([P[2], P[3], P[4], 7999999998]), "%s %s" % (v, nom))


async def main():
    os.makedirs(S.PAPKA)
    H.Telegram, H_asl = Telegram, H.Telegram
    b, s = H.yangi_bot()
    H.Telegram = H_asl
    if S.QISM == "ichki":
        await ichki_sinov(b, s)
        saqlash_ichki(b)
    il = I.Ilova(S.PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await api_sinovi(b, s)
    elif S.EDGE:
        w = Sahifa()
        await w.och()
        for y in (F.YORDAM, T.YORDAM, H.YORDAM, U.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await {"tanlash": q_tanlash, "saqlash": q_saqlash}[S.QISM](w, b, s)
            v = await w.js("return {xato: window.__xato, xss: window.XSS === undefined, obyekt: document.body.innerText.includes('[object ')}")
            belgi("skript va CSP xatosi yo'q", v == {"xato": [], "xss": True, "obyekt": False} and not w.buyruq_xato, "%s %s" % (v, w.buyruq_xato))
        finally:
            await w.yop()
    else:
        print("OGOH: Edge topilmadi — sahifa sinovi o'tkazib yuborildi")
    b._bildir(())                          # kutib turgan so'rov darrov tugaydi: yopilish 25 soniya kutmaydi
    await r.cleanup()
    await b.toxta()
    print("NATIJA: %d/%d" % (sum(S.OK), len(S.OK)))


if __name__ == "__main__":
    if S.QISM:
        asyncio.run(main())
    else:
        sys.exit(S.hammasi(__file__, QISMLAR))
