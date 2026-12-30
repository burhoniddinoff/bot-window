# -*- coding: utf-8 -*-
"""2.8.0 dagi ko'rinish: xabarlar (vaqt matn yonida, guruhlash, rasm va stiker, tanlash, suzuvchi sana, topilgan so'z, ovoz pleyeri),
oynalar (sarlavha va tugma joyida, Tab, xabarnoma, taqvim, o'ng tugma menyusi, qizil ogohlantirish) va ranglar (o'qilishi, tor oyna, botning o'z rasmi).
SOXTA Telegram va sun'iy ma'lumot bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar bormaydi, almashish buferiga tegmaydi.
Ishlatish: python dizayn_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|xabar|oyna|menyu|rang]"""
import asyncio
import base64
import datetime
import io
import json
import math
import os
import struct
import sys

import aiohttp
from aiohttp import web
from PIL import Image
from telethon import types

import belgi_sinov as S
import fayl_sinov as F                                         # sahifa yordamchilari
import tahrir_sinov as H                                       # xabarlarni yodda tutadigan soxta Telegram
import tugma_sinov as T                                        # haqiqiy klaviatura bosishlari
import uzat_sinov as U                                         # media xabar yasovchilar
from belgi_sinov import P, belgi

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "xabar", "oyna", "menyu", "rang")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 9031 + _N, 9411 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
UTC = datetime.timezone.utc
KECHA = datetime.datetime.combine(datetime.date.today() - datetime.timedelta(days=1), datetime.time(12)).astimezone(UTC)      # hamma xabar bitta kunda tursin
BOT_RASMI = 777000111


def wav(soniya, hz=440):
    """Sinov ovozi: 8 kHz, bir kanal. Brauzer turini faylning ichidan biladi, shuning uchun ovozli xabar o'rnida ham ishlaydi."""
    d = bytes(128 + int(60 * math.sin(2 * math.pi * hz * i / 8000)) for i in range(int(8000 * soniya)))
    return b"RIFF" + struct.pack("<I", 36 + len(d)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 8000, 1, 8) + b"data" + struct.pack("<I", len(d)) + d


class Telegram(U.Telegram):
    """Ovozli xabarning faylini va profil rasmini ham beradi."""

    def __init__(self):
        super().__init__()
        self.ava = []

    async def download_media(self, m, file=None, thumb=None, progress_callback=None):
        d = getattr(getattr(m, "media", None), "document", None)
        if d is not None and d.mime_type.startswith("audio/") and hasattr(file, "write"):
            file.write(wav(8, 300 + d.id % 7 * 60))
            return None
        if hasattr(file, "write"):
            file.write(H.RASM)
            return None
        return H.RASM

    async def _download_file(self, joy, file=None):
        self.ava.append((type(joy.peer).__name__, joy.photo_id))
        return H.RASM


# ================================================================ 1. ichki qism: botning o'z rasmi
async def ichki_sinov(b, s):
    async with aiohttp.ClientSession() as h:
        async def ol(peer):
            async with h.get(ASOS + "/api/avatar?bot=%d&peer=%d" % (BOT, peer), headers={"X-Bot-Oyna": "1"}) as r:
                return r.status, r.headers.get("Content-Type", ""), await r.read()
        b.men.pop("rasm", None)
        a = await ol(BOT)
        belgi("botning rasmi bo'lmasa so'rov ham yuborilmaydi", a[0] in (204, 404) and s.ava == [], "%s %s" % (a[:2], s.ava))
        b.men["rasm"] = BOT_RASMI
        a, a2 = await ol(BOT), await ol(BOT)
        belgi("botning o'z rasmi o'zi nomidan so'raladi va bir marta yuklanadi", a[0] == a2[0] == 200 and a[2] == H.RASM == a2[2] and s.ava == [("InputPeerSelf", BOT_RASMI)], "%s %s" % (a[:2], s.ava))
        b.baza.user_yoz([dict(S.odam(2), photo_id=5)])
        b.baza.c.commit()
        a = await ol(P[2])
        belgi("suhbatdoshning rasmi avvalgidek so'raladi", a[0] == 200 and s.ava[-1] == ("InputPeerUser", 5), "%s %s" % (a[:2], s.ava))
        s.ava.clear()

        async def yiqil(joy, file=None):
            s.ava.append("yiqildi")
            raise ValueError("FileReferenceExpired")
        asl, s._download_file = s._download_file, yiqil
        b.men["rasm"] = BOT_RASMI + 1
        n = len(s.sorov)
        a, a2 = await ol(BOT), await ol(BOT)
        s._download_file = asl
        belgi("bot rasmi olinmasa bosh harfi qoladi: qayta-qayta so'ralmaydi", a[0] in (204, 404) and a2[0] == a[0] and s.ava == ["yiqildi"] and len(s.sorov) == n, "%s %s %s" % (a[:2], s.ava, s.sorov[n:]))


# ================================================================ sahifa yordamchilari
YORDAM = r"""
  window.R = e => { const r = (typeof e === 'string' ? $q(e) : e).getBoundingClientRect(); return { x: r.left, y: r.top, o: r.right, p: r.bottom, w: r.width, h: r.height }; };
  window.ustma = (a, b) => { const x = R(a), y = R(b); return Math.min(x.o, y.o) - Math.max(x.x, y.x) > 1 && Math.min(x.p, y.p) - Math.max(x.y, y.y) > 1; };
  window.rang = s => { let m = /rgba?\(([^)]+)\)/.exec(s); if (m) { const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p[3] === undefined ? 1 : p[3]]; }
    m = /color\(srgb ([^)]+)\)/.exec(s); if (m) { const p = m[1].split(/[ /]+/).filter(Boolean).map(Number); return [p[0] * 255, p[1] * 255, p[2] * 255, p[3] === undefined ? 1 : p[3]]; } return null; };
  window.ustida = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  window.yorug = c => { const f = v => { v /= 255; return v <= .04045 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  window.nisbat = (a, b) => { const x = yorug(a), y = yorug(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  // ekranda ko'rinib turgan hamma yozuvning o'z foniga nisbati (bosilmaydigan tugmalar hisobga kirmaydi)
  window.xira = chek => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), r = []; let soni = 0;
    for (let n; (n = w.nextNode());) { const e = n.parentElement, t = n.nodeValue.trim(); if (!t || !e || e.closest('script, style, option, :disabled, [inert]')) continue;
      const q = document.createRange(); q.selectNodeContents(n); const b = q.getBoundingClientRect(); if (b.width < 1 || b.bottom < 1 || b.top > innerHeight - 1) continue;
      const u = document.elementFromPoint(Math.min(innerWidth - 2, b.left + Math.min(b.width, 40) / 2), Math.min(innerHeight - 2, Math.max(1, b.top + b.height / 2))); if (!u || !(u === e || e.contains(u) || u.contains(e))) continue;
      const st = []; let rasm = false, o = 1; for (let x = e; x; x = x.parentElement) { const s = getComputedStyle(x), c = rang(s.backgroundColor); o *= +s.opacity; if (s.backgroundImage !== 'none' && !x.matches('.oynai')) rasm = true; if (c && c[3] > 0 && !(st.length && st[st.length - 1][3] >= .999)) st.push(c); }
      if (rasm) continue; let f = [255, 255, 255, 1]; for (const c of st.reverse()) f = ustida(c, f); const s = getComputedStyle(e), c = rang(e.closest('svg') ? s.fill : s.color); if (!c) continue; soni++;
      const k = nisbat(ustida([c[0], c[1], c[2], c[3] * o], f), f); if (k < chek) r.push(t.slice(0, 18) + ' ' + k.toFixed(2)); }
    return { soni, r }; };
  // matnning har qatori vaqt yozuviga tegmaydimi
  window.tegdi = () => $h('#xabarlar .matnv').filter(m => { const q = document.createRange(); q.selectNodeContents(m.querySelector('.matn')); const o = R(m.querySelector('.ost'));
    return [...q.getClientRects()].some(r => Math.min(r.right, o.o) - Math.max(r.left, o.x) > .5 && Math.min(r.bottom, o.p - 2) - Math.max(r.top, o.y + 2) > .5); }).map(m => m.textContent.slice(0, 30));
  window.oynada = () => { const p = $h('body > .parda').pop(); if (!p) return null; const o = p.querySelector('.oyna'), s = p.querySelector('h3'), i = p.querySelector('.oynai, .uzr'), t = p.querySelector('.oynat'), a = R(o), b = R(s), c = t && R(t);
    return { ichida: a.y >= 0 && a.p <= innerHeight && a.x >= 0 && a.o <= innerWidth, sar: b.y >= a.y && b.h > 10 && b.y < innerHeight, tug: !t || (c.p <= a.p + .5 && c.h > 20), sur: i ? Math.round(i.scrollTop) : 0, uzun: i ? i.scrollHeight - i.clientHeight : 0, oz: o.scrollTop, gor: !i || i.scrollWidth <= i.clientWidth + 1 }; };
"""


class Sahifa(T.Sahifa):
    qosh = ("--autoplay-policy=no-user-gesture-required", "--mute-audio")

    async def olcham(self, w, h):
        await self.cdp("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
        await self.js("await kutil(() => innerWidth === %d && innerHeight === %d); await kut(140)" % (w, h))

    async def mavzu(self, qorongi):
        await self.js("document.documentElement.dataset.mavzu = '%s'; await kut(60)" % ("qorongi" if qorongi else "yorug"))


UZUN = ("Assalomu alaykum hurmatli mijoz buyurtmangiz omborga yetib keldi ertaga ertalab soat to'qqizdan boshlab yetkazib beramiz manzilingizni aniqlab yuboring "
        "iltimos kuryer oldindan qo'ng'iroq qiladi rahmat")


def yozishma(b, s):
    """Dilnoza bilan yozishma: hammasi kechagi kunda, oralari aniq — guruhlash va vaqt joyini tekshirish uchun."""
    qosh, asl = H.qoshuvchi(b, s), b._bildir
    b._bildir = lambda *a: None

    def x(mid, sek, matn, out, **k):
        qosh(mid, 1, matn, out=out, date=KECHA + datetime.timedelta(seconds=sek), **k)
    ovoz = lambda n: U.hujjat(n, None, "audio/ogg", 9000, types.DocumentAttributeAudio(duration=8, voice=True))  # noqa: E731
    vid = lambda n, **k: U.hujjat(n, None, "video/mp4", 5 << 20, types.DocumentAttributeVideo(duration=12, w=480, h=480, **k), thumb=True)  # noqa: E731
    for n in range(48):                                        # turli uzunlikdagi matnlar: vaqt hech biriga tegmasligi kerak
        x(160000 + n, n * 20, UZUN[:4 + n * 3].strip(), n % 3 == 0)
    x(160100, 2000, "Birinchi", True)
    x(160101, 2060, "Ikkinchi", True)
    x(160102, 2100, "Uchinchi", True)
    x(160103, 2160, "Tushundim", False)
    x(160104, 2200, "Yana savolim bor", False)
    x(160105, 3300, "Kechroq yozildi", False)                 # oradan 15 daqiqadan ko'p o'tdi — yangi guruh
    x(160106, 3400, "", True, media=U.rasmli(21))
    x(160107, 3450, "Izohli rasm", False, media=U.rasmli(22))
    x(160108, 3500, "", True, media=vid(23, round_message=True))
    x(160109, 3550, "", False, media=vid(24))
    x(160110, 3600, "", False, media=ovoz(25))
    x(160111, 3660, "", True, media=ovoz(26))
    b.baza.xabar_yoz([S.xb(160112, 1, "", out=1, kind="sticker", info={"emoji": "🎉"}, date=int(KECHA.timestamp()) + 3700),
                      S.xb(160113, 1, "bekor bo'ldi", out=1, date=int(KECHA.timestamp()) + 3760)])
    b.baza.ochirilgan([160113])
    x(160114, 3800, "Oxirgi gap", False)
    x(160115, 3820, "https://example.com/narxlar va yana matn", False)
    b.baza.c.commit()
    b._bildir = asl


# ================================================================ 2. xabarlar
async def q_xabar(w, b, s):
    yozishma(b, s)
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Oxirgi gap')); await kutil(() => $h('#xabarlar .rasmq img').every(i => i.complete && i.naturalWidth)); await kut(200)")

    # --- 10: vaqt matnning yonida
    v = []
    for eni in (1280, 900, 704, 620):
        await w.olcham(eni, 860)
        v.append(await w.js("const t = tegdi(); return [t, $h('#xabarlar .matnv').length > 50]"))
    belgi("vaqt hech bir matnga tegmaydi: 50 xil uzunlikda, to'rt xil kenglikda", v == [[[], True]] * 4, "%s" % v)
    await w.olcham(1280, 860)
    v = await w.js("const q = t => { const e = xab(t), m = e.querySelector('.matn'), o = e.querySelector('.ost'); return [Math.abs(R(o).p - R(m).p) < 6, R(o).x > R(m).x + 30, Math.round(R(e.querySelector('.pufak')).h)]; }; return [q('Birinchi'), q('Tushundim')]")
    belgi("qisqa xabarda vaqt matn bilan bir qatorda, pufak 36 pikseldan oshmaydi", isinstance(v, list) and all(x[0] and x[1] and x[2] <= 36 for x in v), "%s" % v)

    # --- 10: guruhlash
    v = await w.js("""const k = t => { const c = xab(t).classList; return (c.contains('davomi') ? 'd' : '-') + (c.contains('oxiri') ? 'o' : '-'); }, y = (a, b) => Math.round(R(xab(b).querySelector('.pufak')).y - R(xab(a).querySelector('.pufak')).p);
      return { k: ['Birinchi', 'Ikkinchi', 'Uchinchi', 'Tushundim', 'Yana savolim', 'Kechroq'].map(k), ora: [y('Birinchi', 'Ikkinchi'), y('Uchinchi', 'Tushundim'), y('Yana savolim', 'Kechroq')],
        burchak: ['Ikkinchi', 'Uchinchi'].map(t => getComputedStyle(xab(t).querySelector('.pufak')).borderBottomRightRadius) }""")
    belgi("ketma-ket yozilganlar yaqin turadi; 15 daqiqadan keyingisi yangi guruh; o'tkir burchak faqat oxirgisida", isinstance(v, dict) and v["k"] == ["--", "d-", "do", "--", "do", "-o"]
          and v["ora"][0] <= 3 < v["ora"][1] == v["ora"][2] and v["burchak"] == ["14px", "4px"], "%s" % v)

    # --- 11: rasm, video, stiker, dumaloq video
    v = await w.js("""const el = id => $h('.xq').find(e => { const t = e.querySelector('.ost span[title]'); return t && t.title.endsWith('ID ' + id); });
      const q = (id, ich) => { const p = el(id).querySelector('.pufak'), m = p.querySelector(ich), o = p.querySelector('.ost'), a = R(p), c = R(m), d = R(o), s = getComputedStyle(p); return { chet: [Math.round(c.x - a.x), Math.round(a.o - c.o), Math.round(c.y - a.y)], fon: rang(s.backgroundColor)[3], vaqt: d.x >= c.x && d.o <= c.o + 1 && d.p <= c.p + 1, hosh: parseFloat(s.borderTopWidth) }; };
      return { rasm: q(160106, '.rasmq'), izohli: q(160107, '.rasmq'), dum: q(160108, '.video'), vid: q(160109, '.video'), stiker: { fon: rang(getComputedStyle(el(160112).querySelector('.pufak')).backgroundColor)[3], px: parseFloat(getComputedStyle(el(160112).querySelector('.stiker')).fontSize) },
        pastda: R(el(160107).querySelector('.ost')).y > R(el(160107).querySelector('.rasmq')).p }""")
    belgi("rasm va video pufakning chetigacha, vaqti ustida; izohli rasmda vaqt izoh yonida", isinstance(v, dict) and v["rasm"]["chet"] == v["izohli"]["chet"] == v["vid"]["chet"] == [0, 0, 0] and v["rasm"]["vaqt"] and v["vid"]["vaqt"] and v["pastda"], "%s" % v)
    belgi("stiker va dumaloq video pufaksiz, stiker katta", isinstance(v, dict) and v["dum"]["fon"] == 0 and v["dum"]["vaqt"] and v["stiker"] == {"fon": 0, "px": 72}, "%s" % v)
    await w.rasm("dizayn_1_xabarlar")

    # --- 8: xiralik (rasm ustidagi yozuvdan tashqari hammasi), o'chirilgan xabar ham
    v = []
    for q in (False, True):
        await w.mavzu(q)
        v.append(await w.js("const a = xira(4.5); $q('#xabarlar').scrollTop -= 700; await kut(200); const b = xira(4.5); $q('#xabarlar').scrollTop = 1e7; await kut(120); return [a.soni > 60, b.soni > 60, a.r, b.r]"))
    await w.mavzu(False)
    belgi("vaqt, izoh va boshqa hamma yozuv ikkala mavzuda ham o'qiladi (kamida 4,5:1)", v == [[True, True, [], []]] * 2, "%s" % v)

    # --- 1: tanlash
    v = await w.js("""const t = (m, o) => { const e = xab(m).querySelector('.ost'), r = e.getBoundingClientRect(); e.dispatchEvent(new MouseEvent('click', Object.assign({ bubbles: true, cancelable: true, clientX: r.left + 2, clientY: r.top + 2 }, o || {}))); };
      const f = m => { const x = xab(m).querySelector('.xr'), s = getComputedStyle(x), y = getComputedStyle(x, '::before'); return [rang(s.backgroundColor)[3] > .1, y.backgroundImage.includes('svg'), y.width, Math.round(R(xab(m).querySelector('.pufak')).x - R(x).x)]; };
      const oldin = f('Tushundim')[3], boy = R(xab('Yana savolim')).h; t('Tushundim', { ctrlKey: true }); await kut(60); const a = [f('Tushundim'), f('Yana savolim')]; t('Yana savolim'); await kut(60); a.push(f('Yana savolim')); const b2 = R(xab('Yana savolim')).h;
      // belgining o'zi ham bosiladi; ichidagi pleyer esa tanlash paytida ishlamaydi
      xab('Kechroq').scrollIntoView({ block: 'center' }); await kut(60); const x = R(xab('Kechroq').querySelector('.xr')), e = document.elementFromPoint(x.x + 14, x.p - 14); e.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, clientX: x.x + 14, clientY: x.p - 14 })); await kut(60);
      const k = xab('Kechroq').classList.contains('tanl'), p = getComputedStyle($q('#xabarlar .pl')).pointerEvents; const n = $q('#xtq b').textContent; tug(document.body, 'Escape'); await kut(80); return { oldin, a, k, p, n, boy: boy === b2, keyin: f('Tushundim') }""")
    belgi("tanlangan xabar bilinadi: qatori bo'yaladi, chapida belgili doiracha; belgining o'zini bossa ham bo'ladi; Esc — avvalgi holat", isinstance(v, dict) and v["oldin"] == 0
          and v["a"] == [[True, True, "20px", 36], [False, False, "20px", 36], [True, True, "20px", 36]] and v["k"] and v["p"] == "none" and v["n"] == "3 ta xabar tanlandi" and v["boy"] and v["keyin"][0] is False and v["keyin"][3] == 0, "%s" % v)
    v = await w.js("""const d = $q('.kunaj button'), e = xab('Tushundim').querySelector('.ost'); e.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ctrlKey: true })); await kut(40); const q = d.closest('.xq');
      d.parentElement.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, clientX: 5, clientY: 5 })); await kut(40); const a = [q.classList.contains('tanl'), $h('.xq.tanl').length]; tug(document.body, 'Escape'); await kut(40); return a""")
    belgi("sana qatorini bossa xabar tanlanib qolmaydi", v == [False, 1], "%s" % v)

    # --- 13: suzuvchi sana
    v = await w.js("""const x = $q('#xabarlar'), s = $q('#suzuvchi'); x.scrollTop = 1e7; await kut(300); const a = [s.classList.contains('kor')]; x.scrollTop -= 900; await kut(260); a.push(s.classList.contains('kor'), s.textContent === $h('.kunaj button').pop().textContent, getComputedStyle(s).visibility);
      await kut(2300); a.push(s.classList.contains('kor')); x.scrollTop -= 40; await kut(200); s.click(); await kutil(() => $q('.tv')); a.push(!!$q('.tv'), $q('.tv .joriy') && $q('.tv .joriy').textContent); tug($q('.tv button.joriy'), 'Escape'); await kut(60); a.push(!!$q('.tv')); x.scrollTop = 1e7; await kut(300); a.push(s.classList.contains('kor')); return a""")
    belgi("surilganda tepada sana chiqadi, to'xtagach yo'qoladi; bosilsa taqvim shu kundan ochiladi; oxirida chiqmaydi", v == [False, True, True, "visible", False, True, str(KECHA.astimezone().day), False, False], "%s" % v)

    # --- 14: topilgan so'z
    v = await w.js("""yoz($q('#q'), 'uchinchi'); await kutil(() => $h('.qtab button').length); $h('.qtab button').find(b => b.textContent.startsWith('Xabarlar')).click(); await kutil(() => $h('#royxat .qator').length === 1); const m = $q('#royxat mark'); $q('#royxat .qator').click();
      await kutil(() => CSS.highlights.get('topilgan') && CSS.highlights.get('topilgan').size); const r = [...CSS.highlights.get('topilgan')]; return [m && m.textContent, r.map(x => x.toString()), r[0].startContainer.parentElement.closest('.xq') === xab('Uchinchi')]""")
    belgi("qidiruvdan ochilgan xabarda topilgan so'z bo'yalib turadi", v == ["Uchinchi", ["Uchinchi"], True], "%s" % v)
    await w.rasm("dizayn_2_topilgan")
    v = await w.js("""yoz($q('#q'), ''); await kut(300); tug(document.body, 'f', { code: 'KeyF', ctrlKey: true }); await kut(60); yoz($q('#izla input'), 'savol'); await kutil(() => $q('.izlas').textContent.includes('/')); await kut(200); const n = CSS.highlights.get('topilgan').size, t = [...CSS.highlights.get('topilgan')].every(x => /savol/i.test(x.toString()));
      tug($q('#izla input'), 'Escape'); await kut(120); const h = CSS.highlights.get('topilgan'); return [n > 0, t, h ? h.size : 0]""")
    belgi("suhbat ichidagi qidiruvda ham bo'yaladi, yopilsa ketadi", v == [True, True, 0], "%s" % v)

    # --- 12: ovoz pleyeri
    v = await w.js("""await och('Dilnoza'); await kutil(() => $h('#xabarlar .pl').length === 2); const p = $h('#xabarlar .pl'), t = q => q.querySelector('.plt'), a = q => q.querySelector('audio'); const n = [p[0].getAttribute('role'), t(p[0]).title, p[0].querySelector('.plv').textContent, a(p[0]).controls];
      t(p[0]).click(); await kutil(() => a(p[0]).currentTime > .4, 8000); n.push(!a(p[0]).paused, t(p[0]).title, p[0].querySelector('.plv').textContent, parseFloat(p[0].querySelector('.ply').style.getPropertyValue('--k')) > 2);
      t(p[1]).click(); await kutil(() => a(p[1]).currentTime > .2, 8000); n.push(a(p[0]).paused, !a(p[1]).paused); return n""")
    belgi("ovoz o'zimizning pleyerda: tinglash, vaqti, ikkinchisi boshlansa birinchisi to'xtaydi", v == ["group", "Tinglash", "0:08", False, True, "To'xtatib turish", "0:00 / 0:08", True, True, True], "%s" % v)
    v = await w.js("""const p = $h('#xabarlar .pl')[1], a = p.querySelector('audio'), y = p.querySelector('.ply'); y.focus(); a.pause(); y.value = 500; y.dispatchEvent(new Event('input', { bubbles: true })); await kutil(() => Math.abs(a.currentTime - 4) < .1); const r = [Math.round(a.currentTime * 10) / 10]; tug(y, 'ArrowLeft'); await kut(80); r.push(a.currentTime < 1); tug(y, 'ArrowRight'); await kut(80); r.push(Math.abs(a.currentTime - 5) < 1.1);
      const x = p.querySelector('.plx'); x.click(); await kut(30); r.push(x.textContent, $h('#xabarlar .plx').every(e => e.textContent === x.textContent), localStorage.getItem('ovoztez')); p.querySelector('.plt').click(); await kutil(() => !a.paused); r.push(a.playbackRate); x.click(); x.click(); await kut(30); r.push(x.textContent); a.pause(); return r""")
    belgi("istalgan joyiga suriladi, ← → 5 soniya, tezligi hamma ovozda birdan almashadi va eslab qolinadi", isinstance(v, list) and v[0] == 4 and v[1:3] == [True, True] and v[3] == "1,5×" and v[4:] == [True, "1.5", 1.5, "1×"], "%s" % v)


# ================================================================ 3. oynalar
async def oynalarga(w, b, s):
    yozishma(b, s)
    b.men["rasm"] = BOT_RASMI
    belgi("sahifa ochildi", await w.bor())
    await w.js("""await och('Dilnoza'); await kutil(() => xab('Oxirgi gap')); window.bosh = async nom => { $q('#botbosh button[title="Botlar va sozlamalar"]').click(); await kut(40); $h('#menyu button').find(b => b.querySelector('.kmt').textContent === nom).click(); await kutil(() => $q('.parda')); };
      window.qosh2 = async nom => { $q('#qosht').click(); await kut(40); band(nom).click(); await kutil(() => $q('.parda')); };
      window.sar2 = async nom => { $h('#sbosh .ikon').pop().click(); await kut(40); band(nom).click(); await kutil(() => $q('.parda, .tv')); };
      window.yopil = async () => { for (let i = 0; i < 4 && $q('.parda'); i++) { tug(document.activeElement || document.body, 'Escape'); await kut(50); } };""")


async def q_oyna(w, b, s):
    await oynalarga(w, b, s)
    OYNALAR = [("klaviatura tugmalari", "tug(document.body, 'F1'); await kutil(() => $q('.parda'))"), ("sozlamalar", "await bosh('Sozlamalar')"), ("so'rovnoma", "await qosh2('So\\'rovnoma…')"), ("stiker", "await qosh2('Stiker…')"),
               ("dumaloq video", "await qosh2('Dumaloq video…')"), ("uzatish", "await xmenyu('Birinchi', 'Uzatish…'); await kutil(() => $h('.uzr .tjq').length)"), ("izoh", "ong(qat('Jasur')); await kut(40); band('Izoh yozish…').click(); await kutil(() => $q('.parda'))"),
               ("bot olib tashlash", "await bosh('Bu botni olib tashlash')")]
    # --- 5 va 15: hamma oyna tepasidan ochiladi, sarlavha va tugmalar joyida, ekranga sig'adi
    r = {}
    for eni, boy in ((1280, 860), (704, 440)):
        await w.olcham(eni, boy)
        if eni < 740:
            await w.js("if (!$q('.uzo') && $q('#suhbat').getClientRects().length === 0) qat('Dilnoza').click(); await kut(100)")
        for nom, kod in OYNALAR:
            if nom == "izoh" and eni < 740:
                continue                                       # tor oynada ro'yxat ko'rinmaydi: bu oynaning o'zi hammasida bir xil
            v = await w.js("%s; await kut(120); const o = oynada(); const i = $h('body > .parda').pop().querySelector('.oynai'); if (i && o.uzun > 4) { i.scrollTop = 1e6; await kut(60); const k = oynada(); o.surildi = k.sur > 0 && k.sar && k.tug; } else o.surildi = true; await yopil(); o.yopildi = !$q('.parda'); return o" % kod)
            yaxshi = isinstance(v, dict) and v.get("ichida") and v["sar"] and v["tug"] and v["sur"] == 0 and v["oz"] == 0 and v["gor"] and v["surildi"] and v["yopildi"]
            if not yaxshi:
                r["%s %d" % (nom, eni)] = v
    belgi("hamma oyna tepasidan ochiladi: sarlavha va tugmalar joyida turadi, faqat o'rtasi suriladi, kichik oynaga ham sig'adi", r == {}, "%s" % r)

    # --- hech narsa kesilmagan oynada sarlavha ostida va tugmalar ustida chiziq ko'rinmaydi: ekran 125–200% kattalashtirilganda ham
    r = {}
    for z in (1, 1.25, 1.5, 1.75, 2):
        await w.cdp("Emulation.setDeviceMetricsOverride", width=1240, height=781, deviceScaleFactor=z, mobile=False)
        for nom, kod in [x for x in OYNALAR if x[0] in ("izoh", "stiker", "bot olib tashlash")]:
            q = await w.js("await kut(60); %s; await kut(120); const e = $h('body > .parda').pop().querySelector('.oynai'), o = R(e); return [o.x, o.y, o.w, o.h, e.scrollHeight - e.clientHeight]" % kod)
            im = Image.open(io.BytesIO(base64.b64decode((await w.cdp("Page.captureScreenshot", format="png"))["data"]))).convert("RGB")
            await w.js("await yopil()")
            fon = im.getpixel((int((q[0] + 6) * z), int((q[1] - 4) * z)))
            for chet in (q[1], q[1] + q[3]):
                for y in range(int(chet * z) - 2, int(chet * z) + 3):
                    qat = {im.getpixel((x, y)) for x in range(int((q[0] + 6) * z), int((q[0] + q[2] - 6) * z), 9)}
                    if q[4] <= 0 and len(qat) == 1 and sum(abs(a - b) for a, b in zip(fon, qat.pop())) > 6:
                        r["%s %d%%" % (nom, z * 100)] = y
    belgi("hech narsa kesilmagan oynada ortiqcha chiziq yo'q — ekran 100–200% kattalashtirilganda ham", r == {}, "%s" % r)
    await w.olcham(1280, 640)

    # --- 5: klaviatura bilan surish
    await w.bos("F1")
    v = [await w.js("await kutil(() => $q('#tugmalar')); return [Math.round($q('#tugmalar .oynai').scrollTop), document.activeElement.textContent]")]
    await w.bos("PageDown")
    v += [await w.js("await kut(80); return $q('#tugmalar .oynai').scrollTop > 100")]
    await w.bos("Home")
    v += [await w.js("await kut(80); return Math.round($q('#tugmalar .oynai').scrollTop)")]
    await w.bos("ArrowDown*2")
    v += [await w.js("await kut(80); return Math.round($q('#tugmalar .oynai').scrollTop)")]
    await w.bos("Escape")
    belgi("F1 oynasi boshidan ochiladi, PgDn, Home va ↓ bilan suriladi", v == [[0, "Yopish"], True, 0, 120], "%s" % v)
    await w.olcham(1280, 860)

    # --- 6: Tab oynadan chiqmaydi
    v = {}
    for nom, kod in OYNALAR:
        await w.js("$q('#matn').focus(); %s; await kut(120)" % kod)
        a = [await w.js("return [$q('#ilova').inert, !!document.activeElement.closest('.parda')]")]
        ich, turli = True, set()
        for t in ["Tab"] * 26 + ["Shift+Tab"] * 26:
            await w.bos(t)
            f = await w.js("const e = document.activeElement; return [!!e.closest('.parda'), (e.id || e.className || e.tagName) + '|' + (e.textContent || e.placeholder || '').slice(0, 20)]")
            ich, _ = ich and f[0], turli.add(f[1])
        await w.js("await yopil()")
        a += [ich, len(turli) > 1 or nom == "klaviatura tugmalari", await w.js("return [$q('#ilova').inert, !$q('.parda')]")]
        if a != [[True, True], True, True, [False, True]]:
            v[nom] = a
    belgi("Tab va Shift+Tab ochiq oyna ichida aylanadi, orqadagi sahifa bosilmaydi, yopilgach yana ishlaydi", v == {}, "%s" % v)
    v = await w.js("""$q('#matn').focus(); await bosh('Sozlamalar'); $q('#kzt').click(); await kutil(() => $h('.parda').length === 2); const p = $h('body > .parda'), a = [p[0].inert, p[1].inert]; tug(document.activeElement, 'Escape'); await kut(80);
      a.push($h('.parda').length, $q('.parda').inert, !!document.activeElement.closest('.parda'), $q('#ilova').inert); await yopil(); return [...a, $q('#ilova').inert]""")
    belgi("ustma-ust ikki oynada faqat ustkisi ishlaydi", v == [True, False, 1, False, True, True, False], "%s" % v)


# ================================================================ 4. xabarnoma, menyular, taqvim, ogohlantirish
async def q_menyu(w, b, s):
    await oynalarga(w, b, s)
    # --- 3: xabarnoma
    v = await w.js("""const a = []; toza(); await xmenyu('Birinchi', 'Nusxa olish'); await kutil(xabarcha); const e = $q('.xabarcha'); a.push(xabarcha(), ustma(e, '#yozq'), Math.abs((R(e).x + R(e).o) / 2 - (R('#suhbat').x + R('#suhbat').o) / 2) < 2, R('#yozq').y - R(e).p < 30);
      $q('#matn').focus(); $q('#matn').value = 'bir\\nikki\\nuch\\nturt\\nbesh'; await kut(150); a.push(ustma($q('.xabarcha') || document.body, '#yozq')); $q('#matn').value = ''; toza(); return a""")
    belgi("xabarnoma yozish maydonining tepasida, suhbat o'rtasida chiqadi va maydon o'ssa ham uni to'smaydi", v == ["Nusxa olindi", False, True, True, False], "%s" % v)
    v = await w.js("$q('#matn').focus(); await qosh2('So\\'rovnoma…'); $h('.parda .tugma.asosiy').pop().click(); await kut(120); const e = $q('.xabarcha'); const r = e ? [ustma(e, '.parda .oynat'), R(e).y >= 0 && R(e).p <= innerHeight] : ['oynaning o\\'zida', true]; toza(); await yopil(); return r")
    belgi("oyna ochiq bo'lsa xabarnoma uning tugmalarini to'smaydi", isinstance(v, list) and v[0] in (False, "oynaning o'zida") and v[1], "%s" % v)

    # --- 2: «+» menyusi
    v = await w.js("$q('#qosht').click(); await kut(60); const a = [ustma('.km', '#matn'), ustma('.km', '#qosht'), R('.km').p <= R('#qosht').y, bandlar()[0].length, $h('.km .kmi .ik').length]; tug($q('.km'), 'Escape'); await kut(30); return a")
    belgi("«+» menyusi tugmaning tepasida ochiladi: yozish maydoni ko'rinib turadi", v == [False, False, True, 3, 3], "%s" % v)

    # --- 4 va 16: taqvim
    kun, bugun = KECHA.astimezone().date(), datetime.date.today()
    OY = "Yanvar Fevral Mart Aprel May Iyun Iyul Avgust Sentabr Oktabr Noyabr Dekabr".split()
    v = await w.js("""await sar2("Sanaga o'tish…"); const t = $q('.tv'), a = { sar: $q('.tvs').textContent, kun: $h('.tvk').map(e => e.textContent), f: document.activeElement.dataset.k, inp: $h('input[type=date]').length, tug: $h('.tvp button').map(e => e.textContent), ekran: R(t).x >= 0 && R(t).p <= innerHeight };
      const b = [...t.querySelectorAll('.tvt button')]; a.n = b.length; a.yoq = b.filter(e => e.disabled).length; a.bosh = [...t.querySelectorAll('.tvt > span:not(.tvk)')].length; a.keyin = $h('.tvh .ikon')[1].disabled; return a""")
    boshi = bugun.replace(day=1)
    keyingi = (boshi + datetime.timedelta(days=32)).replace(day=1)
    belgi("taqvim o'zbekcha: dushanbadan boshlanadi, kelajakdagi kunlar bosilmaydi, brauzerniki ochilmaydi", isinstance(v, dict) and v["sar"].split(" ")[0] in OY and v["kun"] == ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]
          and v["inp"] == 0 and v["tug"] == ["Eng boshiga", "Bugun"] and v["ekran"] and (v["f"][:7] != bugun.isoformat()[:7] or (v["n"], v["yoq"], v["bosh"], v["keyin"]) == ((keyingi - boshi).days, (keyingi - boshi).days - bugun.day, boshi.weekday(), True)), "%s" % v)
    await w.rasm("dizayn_3_taqvim")
    f0 = datetime.date.fromisoformat(v["f"])
    a = []
    for t in ("ArrowLeft", "ArrowUp", "PageUp", "Home", "End"):
        await w.bos(t)
        a.append(await w.js("return document.activeElement.dataset.k"))
    k1, k2 = f0 - datetime.timedelta(days=1), f0 - datetime.timedelta(days=8)
    o = (k2.replace(day=1) - datetime.timedelta(days=1))
    k3 = o.replace(day=min(o.day, k2.day))
    belgi("taqvimda strelkalar, PgUp, Home va End ishlaydi", a == [k1.isoformat(), k2.isoformat(), k3.isoformat(), k3.replace(day=1).isoformat(), o.isoformat()], "%s" % a)
    v = await w.js("""$q('.tvs').click(); await kut(40); const a = [$h('.tvt.oylar button').map(e => e.textContent).join(' '), $q('.tvs').textContent.length]; tug(document.activeElement, 'Escape'); await kut(30); a.push(!!$q('.tv') && !$q('.tvt.oylar')); tug(document.activeElement, 'Escape'); await kut(40); a.push(!$q('.tv')); return a""")
    belgi("sarlavhasi bosilsa oylar chiqadi; Esc avval kunlarga qaytaradi, keyin yopadi", v == [" ".join(OY), 4, True, True], "%s" % v)
    v = await w.js("""$q('#xabarlar').scrollTop = 1e7; await kut(200); await sar2("Sanaga o'tish…"); for (let i = 0; i < 3 && !$q('.tvt [data-k="%s"]'); i++) { $h('.tvh .ikon')[0].click(); await kut(30); } $q('.tvt [data-k="%s"]').click(); await kutil(() => $q('.xq.topilgan')); await kut(150);
      return [!$q('.tv'), $q('.xq.topilgan .kunaj') ? $q('.xq.topilgan .kunaj').textContent === $h('.kunaj button').find(b => b.closest('.xq').classList.contains('topilgan')).textContent : null]""" % (kun.isoformat(), kun.isoformat()))
    belgi("kun bosilsa suhbat shu kunning boshiga o'tadi", v == [True, True], "%s" % v)

    # --- 4: o'ng tugma menyulari
    v = await w.js("""window.ongb = async el => { const r = el.getBoundingClientRect(), e = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, button: 2, clientX: r.left + 12, clientY: r.top + 10 }); el.dispatchEvent(e); await kut(40); const b = $q('.km') ? bandlar()[0] : null; return [e.defaultPrevented, b]; };
      const y = () => { if ($q('.km')) tug($q('.km'), 'Escape'); }; const a = []; $q('#matn').focus(); $q('#matn').value = ''; a.push(await ongb($q('#matn'))); y(); await kut(30); yoz($q('#q'), 'narx'); $q('#q').select(); a.push(await ongb($q('#q'))); y(); yoz($q('#q'), ''); await kut(300);
      getSelection().removeAllRanges(); a.push(await ongb($q('#botbosh'))); a.push(await ongb($q('#xabarlar'))); return a""")
    belgi("o'ng tugma: matn maydonlarida o'zbekcha menyu, bo'sh joyda hech narsa — brauzerniki hech qayerda ochilmaydi", v == [[True, ["Qo'yish"]], [True, ["Kesib olish", "Nusxa olish", "Qo'yish", "Hammasini belgilash", "Yozganini bekor qilish"]], [True, None], [True, None]]
          or (isinstance(v, list) and v[0] == [True, ["Qo'yish"]] and v[1][0] and v[1][1][:4] == ["Kesib olish", "Nusxa olish", "Qo'yish", "Hammasini belgilash"] and v[2:] == [[True, None], [True, None]]), "%s" % v)
    await w.js("$q('#matn').focus()")
    await w.ter("salom dunyo")
    await w.bos("Ctrl+KeyA")
    v = await w.js("""const a = [(await ongb($q('#matn')))[1]]; band('Bezak').click(); await kutil(() => $h('.km').length === 2); a.push(bandlar()[1].slice(0, 3), $h('.km')[1].querySelector('small').textContent); band('Qalin').click(); await kut(60); a.push(mat());
      Object.defineProperty(navigator.clipboard, 'readText', { value: async () => 'yangi <b>gap</b>', configurable: true }); await ongb($q('#matn')); band('Hammasini belgilash').click(); await kut(40); await ongb($q('#matn')); band("Qo'yish").click(); await kut(120); a.push(mat());
      await ongb($q('#matn')); band('Yozganini bekor qilish').click(); await kut(60); a.push(mat()); $q('#matn').value = ''; return a""")
    belgi("maydon menyusi ishlaydi: bezaydi, nusxani faqat matn qilib qo'yadi, bekor qiladi", v == [["Kesib olish", "Nusxa olish", "Qo'yish", "Bezak", "Hammasini belgilash", "Yozganini bekor qilish"], ["Qalin", "Qiya", "Tagi chizilgan"], "Ctrl+B",
          "salom dunyo ⟦b 0 11⟧", "yangi <b>gap</b> ⟦⟧", "salom dunyo ⟦b 0 11⟧"] or (isinstance(v, list) and v[0][:5] == ["Kesib olish", "Nusxa olish", "Qo'yish", "Bezak", "Hammasini belgilash"] and v[3:] and v[3].startswith("salom dunyo ⟦b 0 11") and v[4].startswith("yangi <b>gap</b> ⟦") and v[5].startswith("salom dunyo")), "%s" % v)
    v = []
    for t in ("Enter", "Space"):
        await w.js("$q('#matn').focus()")
        await w.ter("salom dunyo")
        await w.bos("Ctrl+KeyA")
        await w.js("ong($q('#matn'), 'klav'); for (let i = 0; i < 9 && !document.activeElement.textContent.startsWith('Bezak'); i++) tug(document.activeElement, 'ArrowDown'); tug(document.activeElement, 'ArrowRight'); await kut(60)")
        await w.bos(t)
        v.append(await w.js("await kut(60); const r = [mat(), document.activeElement.id, $h('.km').length]; $q('#matn').value = ''; return r"))
    belgi("menyu klaviaturadan ham ishlaydi: tanlangan matn bezaladi, kursor maydonga qaytadi", v == [["salom dunyo ⟦b 0 11⟧", "matn", 0]] * 2, "%s" % v)
    v = await w.js("""const l = $h('#xabarlar .matn a').find(e => e.textContent.includes('example.com')); const a = [(await ongb(l))[1]]; band('Havoladan nusxa olish').click(); await kut(40); a.push(window.__nusxa); toza(); return a""")
    belgi("havola ustida: ochish va nusxa olish bandlari qo'shiladi", isinstance(v, list) and v[0][:4] == ["Havolani ochish", "Havoladan nusxa olish", "Javob berish", "Uzatish…"] and v[1] == "https://example.com/narxlar", "%s" % v)

    # --- 9: qizil ogohlantirish
    await w.js("window.__f = window.fetch; window.__y0 = R('#botbosh b').y; window.fetch = () => Promise.reject(new TypeError('Failed to fetch'))")
    b._bildir(())                                              # kutib turgan so'rov darrov tugaydi: uzilish uch urinishda bilinadi
    v = await w.js("""await kutil(() => $q('.uzildi'), 15000); const a = [!!$q('.uzildi')]; if ($q('.uzildi')) a.push(ustma('.uzildi', '#botbosh'), ustma('.uzildi', '#sbosh'), R('#botbosh b').y > __y0, R('#yozq').p <= innerHeight, document.documentElement.scrollHeight <= innerHeight, $q('.uzildi').getAttribute('role')); return a""")
    await w.rasm("dizayn_4_uzildi")
    v += await w.js("window.fetch = window.__f; await kutil(() => !$q('.uzildi'), 5000); return [!$q('.uzildi'), Math.abs(R('#botbosh b').y - __y0) < 1]")
    belgi("aloqa uzilganda qizil ogohlantirish alohida qatorda: nomlarni yopmaydi, tiklansa 5 soniyada ketadi", v == [True, False, False, True, True, True, "alert", True, True], "%s" % v)

    # --- 16 va 17: bosh menyu
    v = await w.js("""$q('#botbosh button[title="Botlar va sozlamalar"]').click(); await kut(60); const m = $q('#menyu .km') || $q('.km'); const a = [bandlar()[0], [...m.querySelectorAll('button')].every(b => b.querySelector('.kmi .ik')), [...m.querySelectorAll('button')].find(b => b.textContent.startsWith('Klaviatura')).querySelector('small').textContent, m.querySelector('[aria-checked=true], .tanlangan, .belgi, button .ik + *') !== null];
      window.__yuk = []; const asl = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () { if (this.hasAttribute('download')) { window.__yuk.push(this.getAttribute('href')); return; } return asl.call(this); }; band("Ro'yxatni yuklash (Excel)").click(); await kut(40); a.push(window.__yuk); return a""")
    belgi("bosh menyu: hamma bandi belgili, tugmasi yozilgan, ro'yxat shu yerdan yuklanadi", isinstance(v, list) and v[0] == ["Sinov boti", "Bot qo'shish", "Statistika", "Ro'yxatni yuklash (Excel)", "Tarixni faylga saqlash…", "Tarix faylini ochish…", "Sozlamalar", "Klaviatura tugmalari", "Bu botni olib tashlash", "Ilovani yopish"]
          and v[1] and v[2] == "F1" and v[4] == ["/api/csv?bot=%d" % BOT], "%s" % v)


# ================================================================ 5. ranglar, tor oyna, chap ustun
async def q_rang(w, b, s):
    yozishma(b, s)
    b.men["rasm"] = BOT_RASMI
    b.baza.izoh_yoz(P[2], "Doimiy mijoz")                      # izohning rangi ham tekshiriladi
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Oxirgi gap')); await kut(200)")

    # --- 8: menyu, qidiruv, oynalar ikkala mavzuda ham o'qiladi
    HOLAT = [("ro'yxat menyusi", "ong(qat('Jasur')); await kut(60)", "tug($q('.km'), 'Escape')"), ("bosh menyu", "$q('#botbosh button[title=\"Botlar va sozlamalar\"]').click(); await kut(60)", "tug($q('.km'), 'Escape')"),
             ("tartib", "$q('#tartib').click(); await kut(60)", "tug($q('.km'), 'Escape')"), ("taqvim", "$h('#sbosh .ikon').pop().click(); await kut(40); band(\"Sanaga o'tish…\").click(); await kut(60)", "tug(document.activeElement, 'Escape')"),
             ("sozlamalar", "$q('#botbosh button[title=\"Botlar va sozlamalar\"]').click(); await kut(40); band('Sozlamalar').click(); await kutil(() => $h('.sbolim').length > 2)", "tug(document.activeElement, 'Escape')"),
             ("tugmalar", "tug(document.body, 'F1'); await kutil(() => $q('#tugmalar'))", "tug(document.activeElement, 'Escape')"), ("so'rovnoma", "$q('#qosht').click(); await kut(40); band('So\\'rovnoma…').click(); await kutil(() => $q('.parda'))", "tug(document.activeElement, 'Escape')"),
             ("qidiruv", "yoz($q('#q'), 'savol'); await kut(500); $h('.qtab button').find(b => b.textContent.startsWith('Xabarlar')).click(); await kutil(() => $q('#royxat mark'))", "yoz($q('#q'), ''); await kut(300)"),
             ("statistika", "$q('#botbosh button[title=\"Statistika\"]').click(); await kutil(() => $q('#statb .hero')); await kut(500)", "tug(document.body, 'Escape')")]
    r = {}
    for q in (False, True):
        await w.mavzu(q)
        for nom, och, yop in HOLAT:
            v = await w.js("%s; await kut(80); await Promise.all(document.getAnimations().filter(a => a.animationName === 'paydo').map(a => a.finished)); const x = xira(4.5); %s; await kut(80); return x" % (och, yop))
            if not isinstance(v, dict) or v.get("r") or v.get("soni", 0) < (4 if nom == "tartib" else 5):
                r[nom + (" (qorong'i)" if q else "")] = v
    await w.mavzu(False)
    belgi("menyular, taqvim, sozlamalar, qidiruv va statistikadagi yozuvlar ikkala mavzuda ham o'qiladi", r == {}, "%s" % r)
    # guruhda yozganlarning ismi har xil rangda (rasmi rangida), ikkala mavzuda ham o'qiladi
    v = []
    for q in (False, True):
        await w.mavzu(q)
        v.append(await w.js("""const p = $q('.pufak.kir'), d = document.createElement('div'); d.className = 'kimdan'; p.append(d);
          const r = [0, 1, 2, 3, 4, 5, 6].map(i => { const b = document.createElement('button'); b.className = 'ismt nm' + i; b.textContent = 'Ism'; d.append(b); return b; }).map(b => getComputedStyle(b).color);
          const f = rang(getComputedStyle(p).backgroundColor), n = r.map(x => { const m = x.match(/color\\(srgb ([\\d.]+) ([\\d.]+) ([\\d.]+)/); return nisbat(m ? [m[1] * 255, m[2] * 255, m[3] * 255] : rang(x), f); }); d.remove(); return [new Set(r).size, Math.min(...n)]"""))
    await w.mavzu(False)
    belgi("guruhda yozganlarning ismi yetti xil rangda, ikkala mavzuda ham o'qiladi", all(isinstance(x, list) and x[0] == 7 and x[1] >= 4.5 for x in v), "%s" % v)
    v = []
    for q in (False, True):
        await w.mavzu(q)
        v.append(await w.js("const s = getComputedStyle($q('#q'), '::placeholder'), f = rang(getComputedStyle($q('#q')).backgroundColor); return nisbat(rang(s.color), f) >= 4.5 && +s.opacity === 1"))
    await w.mavzu(False)
    belgi("maydonlardagi kulrang yozuv ham o'qiladi", v == [True, True], "%s" % v)

    # --- 16: chap ustun
    await w.olcham(1264, 800)
    v = await w.js("const q = $h('#royxat .qator'); return [Math.round(R(q[0]).y), q.filter(e => R(e).p <= innerHeight).length, !!$q('.asbob'), !!$q('select'), Math.abs(R('#tartib').y + R('#tartib').h / 2 - R('#q').y - R('#q').h / 2) < 2, $q('#tartib').title]")
    belgi("chap ustun tepasi ixcham: tartib tugmasi qidiruv yonida, ro'yxat balandroqdan boshlanadi", isinstance(v, list) and v[0] <= 210 and v[1] >= 9 and v[2:] == [False, False, True, "Ro'yxat tartibi: oxirgi yozganlar"], "%s" % v)
    v = await w.js("""$q('#tartib').click(); await kut(50); const a = [bandlar()[0]]; band("Ko'p yozganlar").click(); await kutil(() => $q('.nechta')); a.push($q('#tartib').classList.contains('yoniq'), $q('#tartib').title); $q('#tartib').click(); await kut(50); a.push($h('.km button').map(e => e.getAttribute('aria-checked') || (e.querySelector('.kmb, .kmi + .kmt + .ik') ? 'ha' : '')).join('')); band('Oxirgi yozganlar').click(); await kutil(() => !$q('.nechta')); a.push($q('#tartib').classList.contains('yoniq')); return a""")
    belgi("tartib menyusi: odatdagidan boshqasi tanlansa tugmasi yonib turadi", isinstance(v, list) and v[0] == ["Oxirgi yozganlar", "Yangi kelganlar", "Eng eski kelganlar", "Ko'p yozganlar"] and v[1:3] == [True, "Ro'yxat tartibi: ko'p yozganlar"] and v[4] is False, "%s" % v)

    # --- 7: tor oyna
    v = []
    for eni in (1264, 1100, 960, 843, 760):
        await w.olcham(eni, 700)
        v.append(await w.js("const y = $q('#yubt'), i = y.querySelector('.ik'), s = y.querySelector('span'); return [document.documentElement.scrollWidth <= innerWidth, R('#suhbat').w > R('#royxat').w, R('#matn').w >= 170, i.getClientRects().length !== s.getClientRects().length, y.title.length > 0, y.textContent]"))
    belgi("oyna torayganda avval ro'yxat ixchamlashadi, yozuvli tugmalar belgiga aylanadi, yozish maydoniga joy qoladi", v == [[True, True, True, True, True, "Yuborish"]] * 5, "%s" % v)
    await w.olcham(843, 700)
    v = await w.js("return [R('#yubt .ik').w > 10, $q('#yubt span').getClientRects().length, $h('#sbosh .ikonli').every(e => R(e).w <= 40 && e.title)]")
    belgi("tor suhbatda «Yuborish» va «Telegram'da ochish» — belgi, izohi sichqonchada", v == [True, 0, True], "%s" % v)
    v = []
    for eni in (1264, 1000):
        await w.olcham(eni, 700)
        v.append(await w.js("$q('#mediat').click(); await kutil(() => $q('#media') && $h('.mk, .mich').length); await kut(250); const m = R('#media'), s = getComputedStyle($q('#media')).position; const a = [document.documentElement.scrollWidth <= innerWidth, Math.round(m.p) === innerHeight, Math.round(m.o) === innerWidth, s === 'absolute', $h('.mtab button').every(b => R(b).y === R('.mtab button').y)]; $q('#mediat').click(); await kut(100); if ($q('#media')) tug(document.body, 'Escape'); await kut(80); return a"))
    belgi("«Rasm va fayllar» ustuni: keng oynada yonida, torida ustida ochiladi, bo'limlari bir qatorda", v == [[True, True, True, False, True], [True, True, True, True, True]], "%s" % v)
    await w.olcham(1280, 860)

    # --- 17: mayda sayqal
    v = await w.js("await kutil(() => $q('#botbosh .ava img') && $q('#botbosh .ava img').naturalWidth); return [!!$q('#botbosh .ava img'), $q('#botbosh .ava img') ? new URL($q('#botbosh .ava img').src).pathname : '', $q('#botbosh b').title]")
    belgi("sarlavhada botning o'z rasmi turadi", v == [True, "/api/avatar", "Sinov boti"] and s.ava.count(("InputPeerSelf", BOT_RASMI)) == 1, "%s %s" % (v, s.ava))
    v = await w.js("""const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), r = new Set(); for (let n; (n = w.nextNode());) if (n.nodeValue.trim() && n.parentElement.getClientRects().length) r.add(parseFloat(getComputedStyle(n.parentElement).fontSize)); const u = new Set($h('body *').map(e => getComputedStyle(e).borderTopLeftRadius));
      return { px: [...r].sort((a, b) => a - b), bur: [...u].filter(x => !['0px', '4px', '8px', '12px', '14px', '99px', '50%'].includes(x)), sana: $h('.kunaj button').every(b => R(b).h >= 24), nom: $h('button, a[href], input, select').filter(e => e.getClientRects().length && !(e.getAttribute('aria-label') || e.title || e.textContent.trim() || e.placeholder)).length }""")
    belgi("yozuv o'lchamlari bir qatorda (11, 12, 13, 14, 15, 17), burchaklar to'rt xil, sana tugmasi bosishga qulay, nomsiz tugma yo'q", isinstance(v, dict) and set(v["px"]) <= {11, 12, 13, 14, 15, 17, 72} and v["bur"] == [] and v["sana"] and v["nom"] == 0, "%s" % v)
    css = open(os.path.join(os.path.dirname(os.path.abspath(tg.__file__)), "oyna.css"), encoding="utf-8").read()
    belgi("uslub fayli butun: qavslari teng, eski asboblar qatori va brauzer pleyeri qolmagan", css.count("{") == css.count("}") and not any(x in css for x in (".asbob", ".sanainp", ".menyu", "::-webkit-media-controls")), "%d %d" % (css.count("{"), css.count("}")))


async def main():
    os.makedirs(S.PAPKA)
    b, _ = H.yangi_bot()
    b.client = s = Telegram()
    b.men = dict(b.men or {}, id=BOT, ism="Sinov boti", username="sinov_bot")
    il = I.Ilova(S.PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await ichki_sinov(b, s)
    elif S.EDGE:
        w = Sahifa()
        await w.och()
        for y in (F.YORDAM, T.YORDAM, H.YORDAM, U.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await {"xabar": q_xabar, "oyna": q_oyna, "menyu": q_menyu, "rang": q_rang}[S.QISM](w, b, s)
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
