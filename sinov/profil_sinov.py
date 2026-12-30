# -*- coding: utf-8 -*-
"""Profil oynasi (profil.py): bazadagi hisob, Telegram'dagi ma'lumot, profil rasmlari, API va sahifa (ko'rinmas Edge).
SOXTA Telegram bilan: tarmoqqa chiqmaydi, hech kimga xabar bormaydi, almashish buferiga tegmaydi.
Ishlatish: python profil_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|sahifa]"""
import asyncio
import datetime
import io
import json
import os
import struct
import sys
import time
import types as pytypes
import zlib

import aiohttp
from aiohttp import web
from telethon import errors, types

import belgi_sinov as S
import fayl_sinov as F  # noqa: F401  (sahifa yordamchilari)
import profil as PR
import tahrir_sinov as H
import tugma_sinov as T  # noqa: F401
from belgi_sinov import P, belgi

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "sahifa")
S.PORT, S.CDP = 9121 + (S.QISM == "sahifa"), 9501
ASOS = "http://127.0.0.1:%d" % S.PORT
UTC = datetime.timezone.utc


def png(rang, w=640, b=640):
    """Bir rangli rasm (profil rasmlarini farqlash uchun)."""
    q = b"".join(b"\0" + bytes(min(255, int(c * (0.55 + 0.45 * y / b))) for c in rang) * w for y in range(b))
    return b"\x89PNG\r\n\x1a\n" + H._BOLAK(b"IHDR", struct.pack(">IIBBBBB", w, b, 8, 2, 0, 0, 0)) + H._BOLAK(b"IDAT", zlib.compress(q)) + H._BOLAK(b"IEND", b"")


RANGLAR = [(64, 140, 220), (220, 120, 70), (90, 170, 110), (170, 100, 200)]


def portret(i, b=640):
    """O'ylab topilgan odamning chizilgan rasmi (Pillow bo'lmasa — bir rangli rasm)."""
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        return png(RANGLAR[i % len(RANGLAR)], b, b)
    fon, soch, kiyim = [((236, 178, 120), (56, 36, 30), (38, 92, 120)), ((128, 176, 214), (30, 26, 34), (176, 70, 74)), ((150, 196, 150), (92, 56, 34), (240, 236, 226)), ((206, 170, 214), (24, 24, 30), (60, 64, 92))][i % 4]
    im = Image.new("RGB", (b, b))
    d = ImageDraw.Draw(im)
    for y in range(b):
        d.line((0, y, b, y), fill=tuple(int(c * (1.12 - 0.5 * y / b)) if c * (1.12 - 0.5 * y / b) < 255 else 255 for c in fon))
    d.ellipse((b * .66, b * .08, b * .9, b * .32), fill=tuple(min(255, c + 34) for c in fon))
    im = im.filter(ImageFilter.GaussianBlur(b / 40))
    d = ImageDraw.Draw(im)
    x, teri = b / 2, (232, 190, 160)
    d.ellipse((x - b * .23, b * .15, x + b * .23, b * .66), fill=soch)
    d.ellipse((x - b * .36, b * .7, x + b * .36, b * 1.5), fill=kiyim)
    d.rounded_rectangle((x - b * .075, b * .52, x + b * .075, b * .78), b * .06, fill=tuple(c - 18 for c in teri))
    d.ellipse((x - b * .17, b * .22, x + b * .17, b * .64), fill=teri)
    d.pieslice((x - b * .2, b * .14, x + b * .2, b * .5), 180, 360, fill=soch)
    for k in (-1, 1):
        d.ellipse((x + k * b * .07 - b * .014, b * .425, x + k * b * .07 + b * .014, b * .453), fill=(48, 36, 36))
    d.arc((x - b * .06, b * .47, x + b * .06, b * .56), 25, 155, fill=(170, 84, 80), width=max(2, b // 110))
    q = io.BytesIO()
    im.save(q, "JPEG", quality=90)
    return q.getvalue()


class Telegram(H.Telegram):
    """To'liq profil va profil rasmlarini beradi."""

    def __init__(self):
        super().__init__()
        self.toliq = {}             # user id -> {"about", "tugilgan", "kanal", "rasm": [id, …]}
        self.rasmlar = {}

    @staticmethod
    def photo(i):
        return types.Photo(id=i, access_hash=1, file_reference=b"r", date=datetime.datetime.now(UTC), dc_id=2, sizes=[types.PhotoSize("c", 640, 640, 9000)])

    async def __call__(self, req):
        nom = type(req).__name__.replace("Request", "")
        if nom not in ("GetFullUser", "GetUserPhotos", "GetFullChat"):
            return await super().__call__(req)
        self.sorov.append(nom)
        bytes(req)
        if self.xatolar and self.xatolar[0][0] == nom:
            raise self.xatolar.pop(0)[1]
        await asyncio.sleep(self.kech)
        if nom == "GetFullChat":
            return pytypes.SimpleNamespace(full_chat=pytypes.SimpleNamespace(chat_photo=self.photo(777), about="Guruh haqida"), users=[], chats=[])
        uid = (req.id if nom == "GetFullUser" else req.user_id).user_id
        if uid not in P:
            raise errors.RPCError(request=None, message="USER_ID_INVALID", code=400)
        t, i = self.toliq.get(uid, {}), P.index(uid)
        if nom == "GetUserPhotos":
            return types.photos.Photos(photos=[self.photo(x) for x in t.get("rasm", ())], users=[])
        kan = [types.Channel(id=4242, title=t["kanal"][0], photo=None, date=None, username=t["kanal"][1], access_hash=1)] if t.get("kanal") else []
        f, _, l = S.ISMLAR[i].partition(" ")
        u = types.User(id=uid, access_hash=77 + i, first_name=f, last_name=l or None, username="odam_%d" % i if i % 3 else None, premium=t.get("premium", False),
                       photo=types.UserProfilePhoto(photo_id=t["rasm"][0], dc_id=2) if t.get("rasm") else None)
        return pytypes.SimpleNamespace(users=[u], chats=kan, full_user=pytypes.SimpleNamespace(
            about=t.get("about"), birthday=types.Birthday(*t["tugilgan"]) if t.get("tugilgan") else None, personal_channel_id=4242 if kan else None,
            profile_photo=self.photo(t["rasm"][0]) if t.get("rasm") else None))

    async def download_media(self, m, file=None, thumb=None, progress_callback=None):
        if isinstance(m, types.Photo):
            self.sorov.append("rasm%d" % m.id)
            return portret(m.id)
        return await super().download_media(m, file, thumb, progress_callback)

    async def _download_file(self, joy, file=None):
        self.sorov.append("joy%d%s" % (joy.photo_id, "katta" if joy.big else ""))
        return portret(joy.photo_id, 640 if joy.big else 160)


def tarix(b):
    """Faolligi, soatlari va mediasi ma'lum bo'lgan yozishma."""
    oxiri, kun = b.baza.max_id(), 86400
    asos = int(time.mktime(datetime.date.today().timetuple())) - 60 * kun
    q = [dict(S.xb(oxiri + 1 + k, 1, "xabar %d" % k, out=k % 3 == 2), date=asos + (k // 3) * kun + 20 * 3600 + k % 3 * 600) for k in range(150)]
    q += [S.xb(oxiri + 200, 1, None, kind="photo", info={"w": 100, "h": 80}), S.xb(oxiri + 201, 1, None, kind="file", info={"name": "a.pdf", "size": 100}),
          S.xb(oxiri + 202, 1, "https://example.com havola", ent=[["l", 0, 19]])]
    b.baza.guruh_yoz([{"id": 77, "title": "Sinov guruhi", "members": 12}])
    q += [dict(S.xb(oxiri + 210 + k, 1 + k % 2, "guruhda %d" % k), peer=-77, from_id=P[1 + k % 2]) for k in range(5)]
    b.baza.xabar_yoz(q)
    b.baza.oqildi(None)
    b.baza.c.commit()
    return oxiri + 220


async def ichki_sinov(b, s):
    tarix(b)
    d = PR.hisob(b.db_yol, P[1])
    n, n_in = b.oq.execute("SELECT COUNT(*), SUM(out=0) FROM messages WHERE peer=?", (P[1],)).fetchone()
    belgi("bazadagi hisob: xabarlar, media, birinchi va oxirgi xabar", (d["n"], d["n_in"]) == (n, n_in) and d["media"]["rasm"] == 1 and d["media"]["fayl"] == 1 and d["media"]["havola"] == 1 and d["birinchi"] < d["oxirgi"] and d["suhbat"], "%s" % d["media"])
    f = d["faollik"]
    belgi("faollik haftalarga bo'linadi va jami xabarlar soniga teng", f["birlik"] == "hafta" and sum(x[1] for x in f["ustun"]) == n_in and sum(x[2] for x in f["ustun"]) == n - n_in and 8 <= len(f["ustun"]) <= 12, "%d ustun" % len(f["ustun"]))
    belgi("odatda qaysi soatda yozishi topiladi", d["odatda"] == [20, 22] or d["odatda"] == [19, 21], "%s" % d["odatda"])
    belgi("umumiy guruhlari ko'rinadi", d["guruhlar"] == [{"peer": -77, "title": "Sinov guruhi", "n": 3}], "%s" % d["guruhlar"])
    g = PR.hisob(b.db_yol, -77)
    belgi("guruh: a'zolardan eng ko'p yozganlar", g["title"] == "Sinov guruhi" and [(x["peer"], x["n"]) for x in g["azolar"]] == [(P[1], 3), (P[2], 2)] and g["members"] == 12)
    k = PR.hisob(b.db_yol, P[2])
    b.baza.user_yoz([dict(S.odam(3), id=123456, first_name="Yozmagan")])
    b.baza.c.commit()
    y = PR.hisob(b.db_yol, 123456)
    belgi("kam yozganga soat aytilmaydi; botga yozmagan odam va notanish raqam", k["odatda"] is None and k["faollik"]["birlik"] == "kun" and len(k["faollik"]["ustun"]) >= 7 and y["suhbat"] is False and y["n"] is None and PR.hisob(b.db_yol, 999) is None)
    b.baza.xabar_yoz([dict(S.xb(5, 6, "juda eski"), date=int(time.time()) - 900 * 86400)])
    b.baza.c.commit()
    o = PR.hisob(b.db_yol, P[6])["faollik"]
    belgi("uzoq yozishma oylarga bo'linadi (ko'pi bilan 24 ta)", o["birlik"] == "oy" and len(o["ustun"]) == 24 and all(datetime.datetime.fromtimestamp(x[0]).day == 1 for x in o["ustun"]))

    # Telegram qismi
    s.toliq[P[1]] = {"about": "  Do'kon egasi. Har kuni 9 dan 18 gacha ", "tugilgan": (14, 3, 1990), "kanal": ("Dilnoza do'koni", "dilnoza_shop"), "rasm": [501, 502, 503], "premium": True}
    t = await b.profil_tg(P[1])
    belgi("Telegram'dan: o'zi haqida, tug'ilgan kuni, kanali, rasmlari", t["bio"] == "Do'kon egasi. Har kuni 9 dan 18 gacha" and t["toliq"] == {"tugilgan": [14, 3, 1990], "kanal": {"nom": "Dilnoza do'koni", "username": "dilnoza_shop"}, "rasm": 3}
          and t["rasmlar"] == 3 and t["premium"] == 1 and t["photo_id"] == 501, "%s" % t)
    n = len(s.sorov)
    await b.profil_tg(P[1])
    belgi("ikkinchi marta ochilsa qayta so'ralmaydi", len(s.sorov) == n)
    d = PR.hisob(b.db_yol, P[1])
    belgi("ma'lumot bazada qoladi: keyin internetsiz ham ko'rinadi", d["bio"] == t["bio"] and d["toliq"] == t["toliq"])
    r = [await b.profil_rasm(P[1], i) for i in (0, 1, 2, 3)]
    n = len(s.sorov)
    r2 = await b.profil_rasm(P[1], 1)
    belgi("katta rasmlar olinadi va keshlanadi", [os.path.basename(x) if x else None for x in r] == ["%d_%d.jpg" % (P[1], i) for i in (501, 502, 503)] + [None] and r2 == r[1] and len(s.sorov) == n)
    b.baza.user_yoz([S.odam(4, photo_id=601)])
    b.baza.c.commit()
    y = await b.profil_rasm(P[4], 0)
    belgi("Telegram'dan so'ralmasdan oldin ham hozirgi rasmi ko'rinadi", y and "joy601katta" in s.sorov)
    belgi("rasmi yo'q odamga so'rov yuborilmaydi", await b.profil_rasm(P[5], 0) is None)
    t = await b.profil_tg(P[5])
    belgi("yopiq profil: bo'sh joylar bilan", t["bio"] is None and t["rasmlar"] == 0)
    s.xatolar = [("GetFullUser", errors.RPCError(request=None, message="USER_ID_INVALID", code=400)), ("GetFullUser", errors.FloodWaitError(request=None, capture=90))]
    x = [await H.xato(b.profil_tg(P[7])), await H.xato(b.profil_tg(P[7]))]
    belgi("Telegram rad etsa yoki kutishni so'rasa — tushunarli aytiladi", "bermadi" in x[0] and "2 daqiqa" in x[1], "%s" % x)
    g = await b.profil_tg(-77)
    belgi("guruhning ma'lumoti va rasmi", g["bio"] == "Guruh haqida" and g["rasmlar"] == 1 and (await b.profil_rasm(-77, 0) or "").endswith("-77_777.jpg"), "%s" % g)
    b.holat = "xato"
    x = await H.xato(b.profil_tg(P[8]))
    y = await b.profil_rasm(P[1], 0)
    b.holat = "tayyor"
    belgi("internetsiz: bazadagisi va keshdagi rasm ko'rinadi", bool(x) and y == r[0], "%s" % x)


async def api_sinovi(b, s):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol):
            async with h.get(ASOS + yol) as r:
                t = await r.read()
                return r.status, (json.loads(t) if t[:1] == b"{" else t), r.headers
        a, t = await J("/api/profil?bot=%d&peer=%d" % (BOT, P[1])), await J("/api/profil?bot=%d&peer=%d&tg=1" % (BOT, P[1]))
        r, yq = await J("/api/profil_rasm?bot=%d&peer=%d&n=1" % (BOT, P[1])), await J("/api/profil_rasm?bot=%d&peer=%d" % (BOT, P[9]))
        belgi("API: profil, Telegram qismi va rasm", a[0] == t[0] == r[0] == 200 and a[1]["n"] > 100 and t[1]["rasmlar"] == 3 and r[2]["Content-Type"] == "image/jpeg" and "sandbox" in r[2]["Content-Security-Policy"] and yq[0] == 404)
        kod = [(await J("/api/profil?bot=%d&peer=%s" % (BOT, x)))[0] for x in ("abc", "999", "")] + [(await J("/api/profil_rasm?bot=%d&peer=%d&n=-5" % (BOT, P[9])))[0], (await J("/api/profil?bot=5&peer=1"))[0]]
        belgi("API: noto'g'ri so'rovlar", all(k in (400, 404) for k in kod), "%s" % kod)


YORDAM = T.YORDAM + """
  window.prf = () => $q('.prof');
  window.prt = s => { const e = $q('.prof ' + s); return e ? e.innerText.replace(/[\\s\u00a0]+/g, ' ').trim() : null; };
  window.prr = () => $h('.prof .prr').map(e => $h2(e, 'b, small').map(x => x.textContent.replace(/\u00a0/g, ' ')).join(' | '));
  window.$h2 = (e, s) => [...e.querySelectorAll(s)];
  window.ama = nom => $h('.pram > *').find(x => x.textContent === nom);
  window.prkut = () => kutil(() => $q('.prn, .prs .prx') && !$q('.prof').getAnimations().length);
"""


def odamlar(b, s):
    """Sahifa uchun jonli ko'rinadigan yozishma: bir yillik faollik, media, ikki guruh; Telegram'da — to'liq profil."""
    tarix(b)
    oxiri, hozir, q = b.baza.max_id(), int(time.time()), []
    for k in range(420):
        t = hozir - 330 * 86400 + int((k / 420) ** 0.8 * 330 * 86400)
        t = int(time.mktime(datetime.datetime.fromtimestamp(t).replace(hour=19 + k % 4, minute=k * 7 % 60).timetuple()))
        q.append(dict(S.xb(oxiri + 1 + k, 2, ["Yangi qismi chiqdimi?", "Rahmat, topdim", "Shu kinoni qo'yib bera olasizmi"][k % 3], out=k % 5 in (1, 3)), date=min(t, hozir - 60)))
    q.sort(key=lambda x: x["date"])
    for k, x in enumerate(q):
        x["id"] = oxiri + 1 + k
    q += [dict(S.xb(oxiri + 500 + k, 2, None, kind="photo", info={"w": 100, "h": 80}), date=hozir - 50) for k in range(38)]
    q += [dict(S.xb(oxiri + 560 + k, 2, None, kind="file", info={"name": "%d.pdf" % k, "size": 9000}), date=hozir - 40) for k in range(6)]
    q += [dict(S.xb(oxiri + 570, 2, "Uzatilgan gap", fwd={"u": P[3]}), date=hozir - 30)]
    b.baza.guruh_yoz([{"id": 78, "title": "Kino muxlislari", "members": 1840}])
    q += [dict(S.xb(oxiri + 580 + k, 2, "guruhda %d" % k), peer=-78, from_id=P[2] if k % 3 else 123456, date=hozir - 20) for k in range(9)]
    b.baza.user_yoz([S.odam(2, photo_id=501, premium=1), S.odam(3, photo_id=602), dict(S.odam(3), id=123456, first_name="Yozmagan", last_name="Odam", username=None, photo_id=None)])
    b.baza.xabar_yoz(q)
    b.baza.izoh_yoz(P[2], "Doimiy mijoz, kechqurun yozadi")
    b.baza.jild_azo(b.baza.jild_yoz("Mijozlar"), [P[2]], True)
    b.baza.oqildi(None)
    b.baza.c.commit()
    s.toliq[P[2]] = {"about": "Kino va serial ishqibozi. Kanalim: @kino_kundaligi", "tugilgan": (14, 3, 1996), "kanal": ("Kino kundaligi", "kino_kundaligi"), "rasm": [501, 502, 503], "premium": True}
    s.toliq[P[3]] = {"rasm": [602]}


async def sahifa_sinovi(b, s):
    w = T.Sahifa()
    await w.och()
    await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=YORDAM)
    try:
        belgi("sahifa ochildi", await w.bor())
        ism = S.ISMLAR[2]
        q = ism.split()[0]
        # --- ro'yxatdagi rasm
        v = await w.js("""qat(%r).querySelector('.ava').click(); await kutil(prf); const a = [!!prf(), $q('#sbosh') ? 'suhbat' : 'yoq', prt('.prnom h3')]; await prkut(); await kutil(() => prt('.prs').includes("O'zi haqida"));
          await kutil(() => $q('.prav .prkat')); return [a, prt('.prnom p'), $h('.pram > *').map(x => x.textContent), prr(), $h('.prs h4').map(x => x.textContent)]""" % q)
        await w.rasm("1_profil")
        belgi("ro'yxatda rasmi bosilsa profil ochiladi, suhbat ochilmaydi", v[0] == [True, "yoq", ism], "%s" % v[0])
        belgi("tepasida oxirgi faolligi va to'rt amal", v[1].startswith("oxirgi marta bugun") and v[2] == ["Yozish", "Ovozsiz", "Qadash", "Telegram"], "%s" % v[1:3])
        belgi("ma'lumotlari: nomi, telefoni, o'zi haqida, tug'ilgan kuni, kanali, tili, ID, jildi, izoh", [x.split(" | ")[1] for x in v[3]] == ["Foydalanuvchi nomi", "O'zi haqida", "Tug'ilgan kuni", "Shaxsiy kanali · @kino_kundaligi", "Telegram'ining tili", "Telegram ID", "Jildi", "Sizning izohingiz"], "%s" % v[3])
        belgi("bo'limlari: yozishma, fayllar, guruhlar", v[4] == ["Yozishma", "Rasm va fayllar", "Bot bilan umumiy guruhlar"], "%s" % v[4])
        v = await w.js("""const p = $q('.pri'); p.scrollTop = 9999; await kut(60); const g = $q('.prgu'); return [$q('.prof').classList.contains('surilgan'), $q('.prt b').textContent, prt('.prnq'), $h('.prgu > [role]').length, prt('.prgb'), prt('.prod'), prt('.prm'), prt('.prs:last-child')]""")
        await w.rasm("2_pasti")
        n, n_in = b.oq.execute("SELECT COUNT(*), SUM(out=0) FROM messages WHERE peer=?", (P[2],)).fetchone()
        belgi("pastga surilsa tepada ismi qoladi; yozishma sonlari, faollik va fayllar soni to'g'ri", v[0] and v[1] == ism and v[2].startswith("%d o'zi yozgan %d bot yozgan" % (n_in, n - n_in)) and "birinchi xabar" in v[2] and "oxirgi xabar Bugun" not in v[2]
              and 45 <= v[3] <= 54 and v[4].startswith("Haftalar") and v[5].startswith("Ko'proq") and v[6].startswith("38 Rasm 6 Fayl") and "Kino muxlislari 6 ta xabar yozgan" in v[7], "%s" % v)
        # --- ustun ustida aniq soni
        r = await w.js("const u = $h('.prgu > [role]'), e = u[u.length - 9]; e.scrollIntoView({block: 'center'}); await kut(40); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.bottom - 12, e.getAttribute('aria-label')]")
        await w.cdp("Input.dispatchMouseEvent", type="mouseMoved", x=r[0], y=r[1])
        v = await w.js("await kut(60); const t = $q('.prgu .dgt'), a = t.getBoundingClientRect(), g = $q('.prgu').getBoundingClientRect(); return [t.hidden, t.innerText.replace(/\\s+/g, ' '), a.left >= g.left - 1 && a.right <= g.right + 1]")
        await w.rasm("3_ustun")
        son = r[2].split(": ")[1].replace("o'zi ", "O'zi: ").replace(", bot ", " Bot: ")
        belgi("ustun ustiga borilsa kun va aniq soni chiqadi, oynadan chiqib ketmaydi", v[0] is False and son in v[1] and v[2], "%s %s" % (v, r[2]))
        # --- rasm
        v = await w.js("""$q('.pri').scrollTop = 0; $q('.prav').click(); await kut(320); const a = $q('.prav').getBoundingClientRect(), p = prf().getBoundingClientRect(); return [Math.round(a.width - p.width), $h('.prseg i').length, $h('.prnav')[0].disabled]""")
        await w.rasm("4_rasm")
        await w.bos("ArrowRight")
        x = await w.js("await kutil(() => $q('.prkat') && $q('.prkat').src.includes('n=1')); return [$h('.prseg i').findIndex(e => e.classList.contains('joriy')), $h('.prkat').length]")
        await w.bos("ArrowRight", "ArrowRight")
        y = await w.js("await kut(150); return [$h('.prseg i').findIndex(e => e.classList.contains('joriy')), $h('.prnav')[1].disabled]")
        belgi("rasm bosilsa butun eniga ochiladi, hamma rasmlari ← → bilan ko'riladi", abs(v[0]) <= 1 and v[1:] == [3, True] and x == [1, 1] and y == [2, True], "%s %s %s" % (v, x, y))
        await w.bos("Escape")
        a = await w.js("await kut(250); return [!!prf(), $q('.prb').classList.contains('katta')]")
        belgi("Esc avval rasmni yig'adi", a == [True, False], "%s" % a)
        # --- amallar
        v = await w.js("""ama('Qadash').click(); await kutil(() => ama('Qadalgan')); const a = ama('Qadalgan').getAttribute('aria-pressed'); ama('Ovozsiz').click(); await kut(50); const m = bandlar()[0]; band('Doimiy').click();
          await kutil(() => ama('Ovozsiz').classList.contains('yoniq')); return [a, m, !!qat(%r).querySelector('.qikon')]""" % q)
        await w.rasm("5_amallar")
        x = b.oq.execute("SELECT qadalgan IS NOT NULL AND qadalgan>0, ovozsiz FROM dialogs WHERE peer=?", (P[2],)).fetchone()
        v2 = await w.js("ama('Ovozsiz').click(); await kutil(() => !ama('Ovozsiz').classList.contains('yoniq')); return 1")
        belgi("qadash va ovozsiz qilish shu yerning o'zida ishlaydi", v[0] == "true" and v[1] == ["1 soatga", "8 soatga", "1 kunga", "1 haftaga", "Doimiy"] and v[2] and x[0] and x[1] == 1 and v2 == 1, "%s %s" % (v, tuple(x)))
        v = await w.js("""$q('.prt [aria-haspopup]').click(); await kut(50); const m = bandlar()[0]; tug(document.body, 'Escape'); await kut(40); const a = !!prf(); $h('.prr').find(e => e.textContent.includes('izohingiz')).click(); await kutil(() => $h('.parda').length === 2);
          const t = $q('.parda:last-child textarea'); t.value = "Yangi izoh"; t.dispatchEvent(new Event('input', {bubbles: true})); $q('.parda:last-child .asosiy').click(); await kutil(() => prr().some(x => x.startsWith('Yangi izoh'))); return [m, a]""")
        belgi("«⋯» menyusi va izoh; Esc faqat menyuni yopadi", "Profili" not in v[0] and "Arxivlash" in v[0] and "Izohni o'zgartirish…" in v[0] and v[1], "%s" % v)
        # --- nusxa olish (almashish buferiga tegilmaydi: brauzerning nusxa olish vositasi almashtirib qo'yiladi)
        v = await w.js("""const q = []; Object.defineProperty(navigator, 'clipboard', {value: {writeText: async t => { q.push(t); }}, configurable: true}); $h('.prr').filter(e => e.title === 'Nusxa olish').forEach(e => e.click()); await kut(60); return q""")
        belgi("nomi va ID bosilsa nusxa olinadi", v == ["@odam_2", str(P[2])], "%s" % v)
        # --- guruh, undan a'zoga, orqaga
        v = await w.js("""$h('.prq').find(e => e.textContent.includes('Kino muxlislari')).click(); await kutil(() => prt('.prnom h3') === 'Kino muxlislari' && $h('.prq').length); await prkut(); const a = [prt('.prnom p'), $h('.pram > *').map(x => x.textContent), $h('.prs h4').map(x => x.textContent), $q('.prt .ikon').hidden];
          $h('.prq').find(e => e.textContent.includes('Yozmagan')).click(); await kutil(() => prt('.prnom h3') === 'Yozmagan Odam'); await prkut(); return [a, prt('.prnom p'), $h('.pram > *').map(x => x.textContent), $h('.prx').pop().textContent]""")
        await w.rasm("6_yozmagan")
        belgi("guruh profili: a'zolari ro'yxati; a'zosi bosilsa uning profili", v[0][0] == "guruh · 1 840 a'zo" and v[0][1] == ["Yozish", "Ovozsiz", "Qadash"] and v[0][2] == ["Yozishma", "Ko'p yozganlar"] and v[0][3] is False, "%s" % v[0])
        belgi("botga yozmagan odam: tushuntirishi bor, yozish tugmasi yo'q", v[1] == "botga yozmagan" and v[2] == ["Telegram"] and "shaxsiy yozmagan" in v[3], "%s" % v[1:])
        await w.bos("Escape")
        a = await w.js("await kutil(() => prt('.prnom h3') === 'Kino muxlislari'); await prkut(); return 1")
        await w.rasm("7_guruh")
        await w.bos("Escape")
        c = await w.js("await kutil(() => prt('.prnom h3') === %r); return $q('.prt .ikon').hidden" % ism)
        await w.bos("Escape")
        d = await w.js("await kutil(() => !prf()); return [$h('.parda').length, document.activeElement.className.includes('qator')]")
        belgi("Esc oldingi profilga qaytaradi, oxirida oyna yopiladi", (a, c, d[0]) == (1, True, 0), "%s %s %s" % (a, c, d))
        # --- suhbat ichidan
        v = await w.js("""qat(%r).click(); await kutil(() => $q('.sbism') && $h('.pufak').length); $q('.sbism').click(); await kutil(prf); const a = prt('.prnom h3'); await prkut(); ama('Yozish').click(); await kutil(() => !prf()); const b = document.activeElement.id;
          $q('.sbava').click(); await kutil(prf); const c = prt('.prnom h3'); $q('.prp').click(); await kutil(() => !prf()); return [a, b, c]""" % q)
        belgi("suhbat tepasidagi ism va rasm ham profilni ochadi; «Yozish» javob maydoniga olib boradi", v == [ism, "matn", ism], "%s" % v)
        await w.bos("Ctrl+KeyP")
        v = await w.js("""await kutil(prf); await prkut(); $h('button.prn')[0].click(); await kutil(() => !prf() && $h('.pufak').some(e => e.textContent.includes('Yangi qismi') || e.textContent.length)); await kut(300); const id = [...document.querySelectorAll('.ost span[title]')].map(e => e.title);
          return id[0]""")
        ilk = b.oq.execute("SELECT MIN(id) FROM messages WHERE peer=? AND kind IS NOT 'service'", (P[2],)).fetchone()[0]
        belgi("Ctrl+P ochadi; «birinchi xabar» yozishmaning boshiga olib boradi", isinstance(v, str) and v.endswith("ID %d" % ilk), "%s %s" % (v, ilk))
        v = await w.js("""tug(document.body, 'p', {code: 'KeyP', ctrlKey: true}); await kutil(prf); await prkut(); $h('.prm button')[1].click(); await kutil(() => $q('#media') && $q('#media .mf')); const a = $q('#media .joriy').textContent; $q('#media .ikon').click();
          tug(document.body, 'p', {code: 'KeyP', ctrlKey: true}); await kutil(prf); await prkut(); $h('button.prn')[1].click(); await kutil(() => !prf()); await kutil(() => $q('.uzat .ismt')); $q('.uzat .ismt').click(); await kutil(prf); return [a, prt('.prnom h3')]""")
        belgi("fayllar soni bosilsa o'sha ro'yxat ochiladi; uzatilgan xabar egasining ismi ham profil ochadi", v == ["Fayl6", S.ISMLAR[3]], "%s" % v)
        v = await w.js("""tug(document.body, 'Escape'); await kutil(() => !prf()); qat('Kino').click(); await kutil(() => $q('.kimdan .ismt')); $q('.kimdan .ismt').click(); await kutil(prf); const a = prt('.prnom h3'); tug(document.body, 'Escape'); await kutil(() => !prf());
          $h('.kimdan .ismt')[0].dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true, ctrlKey: true})); await kut(60); const c = [!!prf(), !!$q('.xq.tanlandi, .xq.belgili, #xtq')]; tug(document.body, 'Escape'); return [a, c]""")
        belgi("guruhda yozganning ismi bosilsa profil; xabar tanlashga xalaqit bermaydi", v == ["Yozmagan Odam", [False, True]], "%s" % v)
        v = await w.js("""ong(qat(%r)); await kut(50); const m = bandlar()[0]; band('Profili').click(); await kutil(prf); const a = prt('.prnom h3'); tug(document.body, 'Escape'); await kutil(() => !prf()); qat(%r).dispatchEvent(new MouseEvent('click', {bubbles: true, ctrlKey: true})); await kut(40);
          qat('Aziz').querySelector('.ava').click(); await kut(80); const c = [!!prf(), $h('.qator.belgilangan').length]; tug(document.body, 'Escape'); return [m.includes('Profili'), a, c]""" % (q, q))
        belgi("menyuda ham bor; suhbatlar tanlanayotganda rasm bosilsa tanlanadi", v == [True, ism, [False, 2]], "%s" % v)
        # --- internet yo'q
        s.xatolar = [("GetFullUser", errors.RPCError(request=None, message="USER_ID_INVALID", code=400))]
        v = await w.js("""qat('Aziz').querySelector('.ava').click(); await kutil(prf); await kutil(() => prt('.prx')); const a = prt('.prx'); tug(document.body, 'Escape'); await kutil(() => !prf()); return a""")
        belgi("Telegram ma'lumot bermasa oyna baribir ochiladi", v == "Telegram bu odam haqida ma'lumot bermadi.", "%s" % v)
        v = await w.js("return document.documentElement.scrollWidth <= innerWidth")
        await w.cdp("Emulation.setDeviceMetricsOverride", width=620, height=560, deviceScaleFactor=1, mobile=False)
        v = await w.js("""const o = $q('.qator'); qat(%r).querySelector('.ava').click(); await kutil(prf); await prkut(); $q('.prav').click(); await kut(320); const r = prf().getBoundingClientRect(), a = $q('.prav').getBoundingClientRect(); return [r.top >= 0 && r.bottom <= innerHeight, r.width, Math.round(a.height)]""" % q)
        await w.rasm("8_kichik")
        belgi("kichkina oynada ham sig'adi", v[0] and v[1] == 420 and v[2] <= 340, "%s" % v)
        belgi("sahifada xato chiqmadi", not w.xato and not w.buyruq_xato, "%s %s" % (w.xato[:3], w.buyruq_xato[:3]))
    finally:
        await w.yop()


async def main():
    os.makedirs(S.PAPKA)
    b, _ = H.yangi_bot()
    s = Telegram()
    b.client = s
    if S.QISM == "ichki":
        await ichki_sinov(b, s)
    else:
        odamlar(b, s)
    il = I.Ilova(S.PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await api_sinovi(b, s)
    else:
        await sahifa_sinovi(b, s)
    b._bildir(())
    await r.cleanup()
    await b.toxta()
    print("NATIJA: %d/%d" % (sum(S.OK), len(S.OK)))


if __name__ == "__main__":
    if S.QISM:
        asyncio.run(main())
    else:
        sys.exit(S.hammasi(__file__, QISMLAR))
