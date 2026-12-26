# -*- coding: utf-8 -*-
"""Dumaloq video (video xabar) yuborish: video fayldan yoki kameradan kvadrat MP4 tayyorlash, uni oddiy MP4 ga yig'ish, yuborish —
ichki qism, API va sahifa (ko'rinmas Edge; fayldan va kameradan — ikki mustaqil qism).
SOXTA Telegram, brauzerning SOXTA kamerasi va sinovning o'zi chizgan video bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar
bormaydi, haqiqiy kamera va mikrofon ochilmaydi, almashish buferiga tegmaydi.
Ishlatish: python dumaloq_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|fayl|kamera]"""
import asyncio
import base64
import json
import os
import re
import struct
import sys

import aiohttp
from aiohttp import web
from telethon import errors, types

import belgi_sinov as S
import fayl_sinov as F                                         # fayl yuborish yordamchilari
import tahrir_sinov as H                                       # xabarlarni yodda tutadigan soxta Telegram
import tugma_sinov as T                                        # haqiqiy klaviatura bosishlari
import uzat_sinov as U                                         # soxta kamera/mikrofon yordamchilari
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "fayl", "kamera")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 9025 + _N, 9401 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + os.urandom(4000)      # ichki qism faqat boshini tekshiradi
DX = "Dumaloq videoni o'qib bo'lmadi"


def mp4(data):
    """MP4 tuzilishi: yuqori qutilar, har izning turi, o'lchami, kadrlar soni va joylari; uzunligi (soniya)."""
    def qutilar(a, b):
        r = []
        while a + 8 <= b:
            n, t = struct.unpack(">I4s", data[a:a + 8])
            if n < 8 or a + n > b:
                raise ValueError("buzuq quti")
            r.append((t.decode("latin1"), a + 8, a + n))
            a += n
        return r

    def top(q, t):
        return next(((m, o) for x, m, o in q if x == t), None)

    u32 = lambda p: struct.unpack(">I", data[p:p + 4])[0]  # noqa: E731
    ust = qutilar(0, len(data))
    moov = qutilar(*top(ust, "moov"))
    mv, izlar = top(moov, "mvhd"), []
    for t, m, o in moov:
        if t != "trak":
            continue
        tq = qutilar(m, o)
        tk, md = top(tq, "tkhd"), qutilar(*top(tq, "mdia"))
        sb = qutilar(*top(qutilar(*top(md, "minf")), "stbl"))
        hd, sd, sz, co, ss, mh = top(md, "hdlr"), top(sb, "stsd"), top(sb, "stsz"), top(sb, "stco"), top(sb, "stss"), top(md, "mdhd")
        soni, n = u32(sz[0] + 8), u32(co[0] + 4)
        izlar.append({"tur": data[hd[0] + 8:hd[0] + 12].decode("latin1"), "w": u32(tk[1] - 8) >> 16, "h": u32(tk[1] - 4) >> 16, "kod": data[sd[0] + 12:sd[0] + 16].decode("latin1"),
                      "kadr": soni, "hajm": sum(struct.unpack(">%dI" % soni, data[sz[0] + 12:sz[0] + 12 + 4 * soni])), "uz": u32(mh[0] + 16) / u32(mh[0] + 12),
                      "joy": list(struct.unpack(">%dI" % n, data[co[0] + 8:co[0] + 8 + 4 * n])), "kalit": u32(ss[0] + 8) if ss else None})
    md = top(ust, "mdat")
    return {"ust": [t for t, _, _ in ust], "izlar": izlar, "uz": u32(mv[0] + 16) / u32(mv[0] + 12), "mdat": md}


def yaxlitmi(data, izlar=("vide", "soun")):
    """Oddiy (bo'laklanmagan) MP4: jadvali boshida, kadrlar joyi fayl ichida va jami hajmi kadrlar qismiga teng."""
    try:
        r = mp4(data)
    except Exception as e:
        return "o'qilmadi: %r" % e
    v = next((z for z in r["izlar"] if z["tur"] == "vide"), None)
    ok = (r["ust"] == ["ftyp", "moov", "mdat"] and sorted(z["tur"] for z in r["izlar"]) == sorted(izlar) and v is not None and (v["w"], v["h"], v["kod"], v["kalit"]) == (384, 384, "avc1", 1)
          and all(z["kadr"] > 15 and all(r["mdat"][0] <= j < r["mdat"][1] for j in z["joy"]) for z in r["izlar"])
          and sum(z["hajm"] for z in r["izlar"]) == r["mdat"][1] - r["mdat"][0])
    return True if ok else "%s" % {k: (x if k != "izlar" else [dict(z, joy=z["joy"][:2]) for z in x]) for k, x in r.items()}


def jpeg_olcham(d):
    i = 2
    while i + 9 < len(d) and d[i] == 0xFF:
        if d[i + 1] in (0xC0, 0xC1, 0xC2):
            return struct.unpack(">HH", d[i + 5:i + 9])[::-1]
        i += 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
    return None


def dumaloq(b, data=MP4, **k):
    return F.fayl(b, data, "round", "a.mov", "video/quicktime", **dict({"w": 384, "h": 384, "dur": 7}, **k))


def xato_s(fn, *a):
    try:
        fn(*a)
    except B.Xato as e:
        return str(e)
    return None


# ================================================================ 1. ichki qism
async def ichki_sinov(b, s):
    oxiri = b.baza.max_id()
    await b._h_yangi(kelgan(oxiri + 1, 1, "video xabar yuboring"))
    n0 = len(s.ketgan)
    b.yubor_fayl(P[1], "", oxiri + 1, [dumaloq(b, muqova=F.JPEG)])
    tur0 = [i["tur"] for i in b.yub_royxat()]
    ok = await F.tugat(b)
    g = s.ketgan[-1]
    m, at = g["media"][0], g["media"][0].yuk.attributes
    belgi("dumaloq video yakka o'zi, izohsiz ketadi: Telegram'ga «dumaloq» belgili kvadrat video bo'lib, muqovasi va javobi bilan boradi",
          ok and not b._yub and len(s.ketgan) == n0 + 1 and tur0 == ["round"] and m.asl == MP4 and m.yuk.mime_type == "video/mp4" and len(at) == 1 and isinstance(at[0], types.DocumentAttributeVideo)
          and (at[0].round_message, at[0].duration, at[0].w, at[0].h) == (True, 7, 384, 384) and m.yuk.thumb is not None and s.yig(m.yuk.thumb) == F.JPEG
          and g["matn"] == [""] and g["javob"] == oxiri + 1 and m.yuk.force_file is None, "%s %s" % (tur0, [a.to_dict() for a in at]))
    x = B.xabarlar(b.oq, P[1])["xabarlar"][-1]
    n = len(s.sorov)
    f1, f2 = await b.fayl(x["id"]), await b.fayl(x["id"], True)
    belgi("yozishmada «video xabar» bo'lib turadi; fayli va muqovasi shu kompyuterda qoladi (Telegram'dan qayta so'ralmaydi), vaqtinchalik fayl qolmaydi",
          (x["id"], x["kind"], x["out"], x["reply_to"], x["text"] or "") == (g["idlar"][0], "round", 1, oxiri + 1, "") and (x["info"].get("dur"), x["info"].get("w"), x["info"].get("h")) == (7, 384, 384)
          and open(f1[0], "rb").read() == MP4 and f1[0].endswith(".mp4") and open(f2[0], "rb").read() == F.JPEG and len(s.sorov) == n and F.vaqtincha(b) == [], "%s %s" % (x, f1))

    # --- noto'g'ri fayl: kvadrat emas, uzun, katta, MP4 emas
    n1 = len(s.ketgan)
    chegara, tg.DUMALOQ_CHEGARA = tg.DUMALOQ_CHEGARA, 2000
    katta = xato_s(b.yubor_fayl, P[1], "", None, [dumaloq(b)])
    tg.DUMALOQ_CHEGARA = chegara
    xt = [xato_s(b.yubor_fayl, P[1], "", None, [dumaloq(b, **k)]) for k in ({"data": b"\x00" * 3000}, {"w": 480}, {"w": 800, "h": 800}, {"w": 0, "h": 0}, {"dur": 61}, {"dur": 0}, {"dur": "x"})[:6]]
    belgi("kvadrat bo'lmagan, 1 daqiqadan uzun, juda katta yoki MP4 bo'lmagan fayl dumaloq video bo'lib ketmaydi", all(t and t.startswith(DX) for t in xt + [katta]) and len(s.ketgan) == n1
          and not b._yub, "%s %s" % (xt, katta))
    xt = [xato_s(b.yubor_fayl, P[1], "Izoh", None, [dumaloq(b)]), xato_s(b.yubor_fayl, P[1], "", None, [dumaloq(b), dumaloq(b)]),
          xato_s(b.yubor_fayl, P[1], "", None, [dumaloq(b), F.fayl(b, b"abc")])]
    belgi("dumaloq videoga izoh qo'shilmaydi va u boshqa fayl bilan birga yuborilmaydi", xt == ["Dumaloq video izohsiz va yakka o'zi yuboriladi."] * 3 and len(s.ketgan) == n1 and not b._yub, "%s" % xt)
    b.biriktir_ochir(os.listdir(b._yub_papka()))

    # --- eng uzuni va eng kattasi o'tadi; muqovasiz ham ketadi
    b.yubor_fayl(P[2], "", None, [dumaloq(b, w=640, h=640, dur=60)])
    ok = await F.tugat(b)
    at = s.ketgan[-1]["media"][0].yuk
    belgi("640x640 va roppa-rosa 1 daqiqali video ham dumaloq bo'lib ketadi; muqova berilmasa — muqovasiz", ok and len(s.ketgan) == n1 + 1 and at.thumb is None
          and (at.attributes[0].duration, at.attributes[0].w, at.attributes[0].round_message) == (60, 640, True), "%s" % at.to_dict())

    # --- odam ovozli va video xabarlarni taqiqlagan
    s.xatolar.append(("SendMedia", 0, errors.VoiceMessagesForbiddenError(request=None)))
    b.yubor_fayl(P[3], "", None, [dumaloq(b)])
    await F.tugat(b)
    q = b.yub_royxat()
    belgi("odam video xabarni taqiqlagan bo'lsa sababi aytiladi, ish ro'yxatda «video xabar» bo'lib qoladi", len(q) == 1 and q[0]["holat"] == "xato" and q[0]["tur"] == "round"
          and q[0]["xato"] == "Bu odam video xabar qabul qilmaydi (o'zining maxfiylik sozlamasida taqiqlagan).", "%s" % q)
    b.yub_amal(q[0]["id"], "qayta")
    ok = await F.kutil(lambda: not b._yub)
    belgi("«Qayta urinish» o'sha videoni yuboradi", ok and len(s.ketgan) == n1 + 2 and s.ketgan[-1]["peer"] == P[3] and s.ketgan[-1]["media"][0].asl == MP4 and F.vaqtincha(b) == [],
          "%s %d" % (ok, len(s.ketgan) - n1))
    s.blok.add(P[4])
    b.yubor_fayl(P[4], "", None, [dumaloq(b)])
    await F.tugat(b)
    q = b.yub_royxat()
    belgi("bot bloklangan bo'lsa — odatdagi xabar", len(q) == 1 and "bloklagan" in q[0]["xato"], "%s" % q)
    b.yub_amal(q[0]["id"], "bekor")
    s.blok.discard(P[4])
    return n1 + 2


async def api_sinovi(b, s, n0):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None, data=None):
            async with (h.post(ASOS + yol, data=data) if data is not None else h.get(ASOS + yol) if body is None else h.post(ASOS + yol, json=body)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)

        s1, d1 = await J("/api/biriktir?bot=%d&hajm=%d" % (BOT, len(MP4)), data=MP4)
        s2, d2 = await J("/api/biriktir?bot=%d&hajm=%d" % (BOT, len(F.JPEG)), data=F.JPEG)
        f = {"kalit": d1.get("kalit"), "muqova": d2.get("kalit"), "tur": "round", "nom": "video.mp4", "mime": "video/mp4", "w": 384, "h": 384, "dur": 12}
        s3, d3 = await J("/api/yubor_fayl", {"bot": BOT, "peer": P[5], "matn": "izoh", "fayllar": [f]})
        s4, d4 = await J("/api/yubor_fayl", {"bot": BOT, "peer": P[5], "matn": "", "fayllar": [dict(f, w=400)]})
        s5, d5 = await J("/api/yubor_fayl", {"bot": BOT, "peer": P[5], "matn": "", "fayllar": [f]})
        ok = await F.tugat(b)
        g = s.ketgan[-1]
        x = B.xabarlar(b.oq, P[5])["xabarlar"][-1]
        belgi("API: dumaloq video yuboriladi; izohli yoki kvadrat bo'lmagani rad etiladi", (s1, s2, s3, s4, s5) == (200, 200, 400, 400, 200) and "izohsiz" in d3["xato"] and d4["xato"].startswith(DX)
              and ok and len(s.ketgan) == n0 + 1 and g["peer"] == P[5] and g["media"][0].yuk.attributes[0].round_message is True and g["media"][0].yuk.attributes[0].duration == 12
              and x["kind"] == "round" and d5["yub"][0]["tur"] == "round" and F.vaqtincha(b) == [], "%s %s %s %s" % ((s1, s2, s3, s4, s5), d3, d4, d5))


# ================================================================ 2. sahifa
class Sahifa(T.Sahifa):
    qosh = ("--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream")        # haqiqiy kamera o'rniga brauzerning soxtasi


YORDAM = """
  window.dvo = () => { const p = $q('#dvq'); if (!p) return null; const k = id => { const e = p.querySelector('#' + id); return e.hidden ? '.' : e.disabled ? '-' : '+'; };
    const d = $q('#dvdoira'), a = document.activeElement;
    return { s: p.querySelector('h3').textContent, kim: p.querySelector('.oynai > p').textContent, h: $q('#dvholat').textContent, x: $q('#dvx').hidden ? '' : $q('#dvx').textContent,
      t: ['dvfayl', 'dvkam', 'dvyoz', 'dvtox', 'dvqayta', 'dvyub'].map(k).join(''), ich: d.firstElementChild ? d.firstElementChild.tagName.toLowerCase() : '', sinf: d.className.replace('dvdoira', '').trim(),
      jar: !p.querySelector('.dvjar').hidden, fok: a ? (a.id || a.textContent) : '' }; };
  window.dvoch = async () => { $q('#qosht').click(); await kutil(() => band('Dumaloq video…')); const m = bandlar()[0]; band('Dumaloq video…').click(); await kutil(() => $q('#dvq')); return m; };
  window.dvkut = (t, ms) => kutil(() => { const o = dvo(); return o && o.t === t; }, ms || 8000);
  window.dvfayl = f => { const d = new DataTransfer(); d.items.add(f); const q = $q('#dvfq'); q.files = d.files; q.dispatchEvent(new Event('change', {bubbles: true})); };
  // sinov videosi: rangi o'zgarib turadigan fon, o'rtasida oq kvadrat, ovozi bor. Brauzerning o'zi yozadi (WebM, uzunligi faylda yozilmagan)
  window.sinovVideo = async (ms, w, b) => { const c = document.createElement('canvas'); c.width = w; c.height = b; const x = c.getContext('2d'); let i = 0;
    const chiz = () => { x.fillStyle = 'hsl(' + (i * 7 % 360) + ' 70% 40%)'; x.fillRect(0, 0, w, b); x.fillStyle = '#fff'; x.fillRect(w / 2 - 50, b / 2 - 50, 100, 100); i++; };
    chiz(); const t = setInterval(chiz, 33), ac = new AudioContext(), o = ac.createOscillator(), d = ac.createMediaStreamDestination(); o.connect(d); o.start();
    const mr = new MediaRecorder(new MediaStream([...c.captureStream(30).getVideoTracks(), ...d.stream.getAudioTracks()]), {mimeType: 'video/webm;codecs=vp8,opus'}), bl = [];
    mr.ondataavailable = e => { if (e.data.size) bl.push(e.data); }; const tugadi = new Promise(r => { mr.onstop = r; });
    mr.start(); await kut(ms); mr.stop(); await tugadi; clearInterval(t); o.stop(); await ac.close();
    return new File(bl, 'sinov.webm', {type: 'video/webm'}); };
  window.dvnat = async () => { const v = $q('#dvdoira video'); if (!v) return null; await kutil(() => v.readyState >= 2 && isFinite(v.duration), 5000);
    const c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight; const x = c.getContext('2d'); x.drawImage(v, 0, 0);
    const p = (px, py) => [...x.getImageData(px, py, 1, 1).data].slice(0, 3);
    return { w: v.videoWidth, h: v.videoHeight, dur: Math.round(v.duration * 10) / 10, orta: p(v.videoWidth >> 1, v.videoHeight >> 1), chet: p(10, v.videoHeight >> 1) }; };
  window.soxtaKamera = () => { const c = document.createElement('canvas'); c.width = 640; c.height = 480; const x = c.getContext('2d'); let i = 0;
    const t = setInterval(() => { x.fillStyle = 'hsl(' + (i++ * 5 % 360) + ' 60% 45%)'; x.fillRect(0, 0, 640, 480); }, 33), s = c.captureStream(30);
    s.getVideoTracks()[0].addEventListener('ended', () => clearInterval(t)); return s; };
  window.yashir = y => { if (y) Object.defineProperty(document, 'hidden', {get: () => true, configurable: true}); else delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); };
  window.yukq = () => $h('.yuk').map(e => (e.classList.contains('xato') ? '!' : '') + e.querySelector('.yukm b').textContent + ' | ' + e.querySelector('.yukh').textContent);
"""


async def tayyorla(w, b, s):
    qosh = H.qoshuvchi(b, s)
    qosh(170501, 1, "Assalomu alaykum!")
    await b._h_yangi(kelgan(170502, 1, "Video xabar yuboring"))
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Video xabar yuboring'))")


async def q_fayl(w, b, s):
    await tayyorla(w, b, s)
    v = await w.js("const m = await dvoch(); return {m, o: dvo(), t: $q('#qosht').title}")
    o = v["o"] if isinstance(v, dict) and isinstance(v.get("o"), dict) else {}
    belgi("«+» menyusida «Dumaloq video…»: oynachada ikki yo'l — video fayl yoki kamera; hali yuborib bo'lmaydi", isinstance(v, dict) and v["m"] == ["So'rovnoma…", "Stiker…", "Dumaloq video…"]
          and (o.get("s"), o.get("kim"), o.get("t"), o.get("ich"), o.get("jar"), o.get("x"), o.get("fok")) == ("Dumaloq video", "Kimga: Dilnoza Saidova", "++...-", "svg", False, "", "dvfayl")
          and o["h"].startswith("Video markazidan kvadrat") and "dumaloq video" in v["t"], "%s" % v)
    if S.RASM:
        await w.rasm("dumaloq_bosh")

    # --- video fayldan (keng video: 640x360)
    v = await w.js("""window.__f1 = await sinovVideo(2000, 640, 360); dvfayl(__f1); const a = await dvkut('...+.-', 6000), o1 = dvo(); await kut(600); const o2 = dvo();
      const t = await dvkut('....++', 9000); return {a: !!a, t: !!t, o1, o2, o3: dvo(), n: await dvnat(), tur: __blob && __blob.type}""")
    o1, o3, n = (v.get(k) or {} for k in ("o1", "o3", "n")) if isinstance(v, dict) else ({}, {}, {})
    belgi("video fayl tanlansa darrov tayyorlana boshlaydi: jarayoni ko'rinadi, «To'xtatish» fokusda", isinstance(v, dict) and v["a"] and (o1.get("ich"), o1.get("jar"), o1.get("fok"), o1.get("x")) == ("canvas", True, "dvtox", "")
          and re.fullmatch(r"Tayyorlanmoqda: 0:0[01] / 0:0[23]", o1.get("h", "")) and v["o2"]["h"].startswith("Tayyorlanmoqda: 0:0"), "%s" % v)
    belgi("video tugagach natija tayyor: 384x384, markazidan kesilgan, uzunligi asliniki; «Yuborish» ochiladi", isinstance(v, dict) and v["t"] and (o3.get("ich"), o3.get("jar"), o3.get("fok")) == ("video", False, "dvyub")
          and re.match(r"Tayyor: 0:0[23] · \d+ KB\. Ko'rish uchun doirani bosing\.", o3.get("h", "")) and (n.get("w"), n.get("h")) == (384, 384) and 1.4 <= n.get("dur", 0) <= 3.0
          and min(n.get("orta", [0])) > 190 and min(n.get("chet", [255])) < 150 and v["tur"] == "video/mp4", "%s" % v)
    if S.RASM:
        await w.rasm("dumaloq_tayyor")
    v = await w.js("""const d = $q('#dvdoira'); d.click(); const a = await kutil(() => d.classList.contains('ijroda')); await kut(150); const t = $q('#dvdoira video').currentTime;
      d.click(); const b = await kutil(() => !d.classList.contains('ijroda')); window.__natija1 = __blob; return [!!a, t > 0, !!b, $q('#dvdoira video').paused]""")
    belgi("doira bosilsa tayyor video o'ynaydi, yana bosilsa to'xtaydi", v == [True, True, True, True], "%s" % v)
    n0 = len(s.ketgan)
    v = await w.js("await kut(450); $q('#dvyub').click(); const a = await kutil(() => !$q('#dvq'), 6000); return [!!a, document.activeElement.id]")
    ok = await F.kutil(lambda: len(s.ketgan) == n0 + 1 and not b._yub)
    g = s.ketgan[-1] if ok else None
    m = g["media"][0] if g else None
    at = m.yuk.attributes if m else []
    belgi("«Yuborish»: oynacha yopiladi, Telegram'ga dumaloq video bo'lib boradi (muqovasi 320x320 rasm)", v == [True, "matn"] and ok and g["peer"] == P[1] and g["matn"] == [""] and len(at) == 1
          and (at[0].round_message, at[0].w, at[0].h) == (True, 384, 384) and at[0].duration in (2, 3) and m.yuk.mime_type == "video/mp4" and m.yuk.thumb is not None
          and jpeg_olcham(s.yig(m.yuk.thumb)) == (320, 320), "%s %s %s" % (v, ok, [a.to_dict() for a in at]))
    t = yaxlitmi(m.asl) if m else "yo'q"
    belgi("yuborilgan fayl — oddiy MP4: jadvali boshida, bo'laklarga bo'linmagan, H.264 tasvir va AAC ovoz", t is True and 1.4 <= mp4(m.asl)["uz"] <= 3.0, "%s" % t)
    v = await w.js("""const a = await kutil(() => $h('.xq .video.dumaloq').length === 1, 6000); return [!!a, yukq()]""")
    belgi("yozishmada dumaloq video bo'lib ko'rinadi, yuborish qatori yo'qoladi", v == [True, []], "%s" % v)
    if S.RASM:
        await w.rasm("dumaloq_suhbat")

    # --- uzunligi ma'lum video: «To'xtatish» shu yergacha kesadi; «Qaytadan»; yaroqsiz va juda qisqa fayl
    v = await w.js("""await dvoch(); dvfayl(new File([__natija1], 'tayyor.mp4', {type: 'video/mp4'})); await dvkut('...+.-', 6000); const o1 = dvo(); await kut(1100); $q('#dvtox').click();
      const t = await dvkut('....++', 6000); $q('#dvyub').click(); await kut(60); const erta = !!$q('#dvq'), n = await dvnat(); $q('#dvqayta').click(); await kut(80); const o2 = dvo();
      Object.defineProperty(HTMLVideoElement.prototype, 'duration', {get: () => Infinity, configurable: true});
      dvfayl(__f1); await dvkut('...+.-', 6000); const u = dvo().h; delete HTMLVideoElement.prototype.duration; const ut = await dvkut('....++', 9000); $q('#dvqayta').click(); await kut(80);
      return {t: !!t, o1, n, erta, o2, u, ut: !!ut}""")
    o1, o2, n = (v.get(k) or {} for k in ("o1", "o2", "n")) if isinstance(v, dict) else ({}, {}, {})
    belgi("«To'xtatish» shu yergacha bo'lgan qismini oladi; tayyor bo'lgan zahoti bosilgan «Yuborish» o'tmaydi; «Qaytadan» boshiga qaytaradi", isinstance(v, dict) and v["t"] and v["erta"]
          and re.fullmatch(r"Tayyorlanmoqda: 0:00 / 0:0[23]", o1.get("h", "")) and 0.7 <= n.get("dur", 0) <= 1.9 and (o2.get("t"), o2.get("ich"), o2.get("x"), o2.get("fok")) == ("++...-", "svg", "", "dvfayl")
          and len(s.ketgan) == n0 + 1, "%s" % v)
    belgi("uzunligi yozilmagan video ham oxirigacha tayyorlanadi (qancha qolgani ko'rsatilmaydi)", isinstance(v, dict) and re.fullmatch(r"Tayyorlanmoqda: 0:0[01]", v["u"]) and v["ut"], "%s %s" % (v.get("u"), v.get("ut")))
    # --- kompyuter band bo'lib kadrlar chizilmay qolsa (bu yerda: 0,7 soniyadan keyin kadr chizish to'xtab qoladi, ovoz esa davom etadi)
    v = await w.js("""dvfayl(__f1); await dvkut('...+.-', 6000); await kut(700); const asl = window.requestAnimationFrame, kutgan = [];
      window.requestAnimationFrame = f => { kutgan.push(f); return 1e9 + kutgan.length; };
      await kutil(() => dvo().t !== '...+.-', 9000); window.requestAnimationFrame = asl; kutgan.forEach(f => asl(f)); await kut(100);
      const o = dvo(), n = o.t === '....++' ? await dvnat() : null, y = n ? await yozuv() : ''; if (n) $q('#dvqayta').click(); await kut(80); return {o, n, y}""")
    try:
        r = mp4(base64.b64decode(v["y"]))
        uz = {z["tur"]: round(z["uz"], 3) for z in r["izlar"]}
    except Exception as e:
        r, uz = {"uz": 0}, {"xato": repr(e)}
    belgi("kompyuter band bo'lib oxirgi kadrlar chizilmay qolsa ham video butun chiqadi: uzunligi ovoz bo'yicha, oxirgi kadr ovoz tugaguncha turadi",
          isinstance(v, dict) and v["o"]["t"] == "....++" and re.match(r"Tayyor: 0:0[23] · ", v["o"]["h"]) and 1.6 <= r["uz"] <= 3.0 and v["n"]["dur"] >= 1.6
          and uz.get("soun", 0) >= 1.6 and abs(uz.get("vide", 0) - uz["soun"]) < 0.06, "%s %s %s" % (v.get("o") if isinstance(v, dict) else v, uz, r["uz"]))
    # --- ijro boshlangan zahoti sahifa 1,2 soniya qotib qolsa (band kompyuter): yozgich ijrodan oldin ishga tushgani uchun videoning boshi yo'qolmaydi
    v = await w.js("""const p0 = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { return p0.apply(this).then(r => { const t = performance.now(); while (performance.now() - t < 1200); return r; }); };
      dvfayl(__f1); await kutil(() => { const o = dvo(); return o.t === '....++' || o.x; }, 12000); HTMLMediaElement.prototype.play = p0;
      const o = dvo(), n = o.t === '....++' ? await dvnat() : null, y = n ? await yozuv() : ''; if (n) $q('#dvqayta').click(); await kut(80); return {o, n, y}""")
    try:
        r = mp4(base64.b64decode(v["y"]))
        uz = {z["tur"]: round(z["uz"], 3) for z in r["izlar"]}
    except Exception as e:
        r, uz = {"uz": 0}, {"xato": repr(e)}
    belgi("ijro boshlangan zahoti sahifa qotib qolsa ham videoning boshi yozuvdan tashqarida qolmaydi: ovoz to'liq yozilgan",
          isinstance(v, dict) and v["o"]["t"] == "....++" and re.match(r"Tayyor: 0:0[23] · ", v["o"]["h"]) and 1.7 <= uz.get("soun", 0) <= 3.6 and abs(uz.get("vide", 0) - uz["soun"]) < 0.3,
          "%s %s %s" % (v.get("o") if isinstance(v, dict) else v, uz, r["uz"]))
    v = await w.js("""dvfayl(__f1); await dvkut('...+.-', 6000); await kut(500); yashir(true); await kut(300); const h1 = dvo().h; await kut(1300); const h2 = dvo().h, t1 = dvo().t; yashir(false);
      const t = await dvkut('....++', 9000), n = await dvnat(); $q('#dvqayta').click(); await kut(80); return {h1, h2, t1, t: !!t, n}""")
    belgi("oyna yashirilganda video fayl tayyorlanishi to'xtab turadi, qaytganda davom etadi: yashirin vaqt videoga kirmaydi", isinstance(v, dict) and v["h1"] == v["h2"]
          and v["h1"].startswith("Tayyorlanmoqda: 0:0") and v["t1"] == "...+.-" and v["t"] and 1.5 <= (v["n"] or {}).get("dur", 0) <= 2.6, "%s" % v)
    v = await w.js("""dvfayl(new File([new Uint8Array(500)], 'buzuq.mp4', {type: 'video/mp4'})); await kutil(() => dvo().x, 8000); const a = dvo();
      dvfayl(await sinovVideo(350, 320, 320)); await kutil(() => dvo().x.startsWith('Juda'), 8000); return [a.x, a.t, dvo().x, dvo().t]""")
    belgi("o'qib bo'lmaydigan va juda qisqa video — tushunarli xabar, oynacha boshiga qaytadi", isinstance(v, list) and v[0].startswith("Bu videoni o'qib bo'lmadi") and v[2] == "Juda qisqa — video xabar saqlanmadi."
          and v[1] == v[3] == "++...-", "%s" % v)

    # --- MP4 yozib bo'lmaydigan kompyuter; yuborilmay qolgani
    v = await w.js("""tug(document.body, 'Escape'); await kutil(() => !$q('#dvq')); const asl = MediaRecorder.isTypeSupported; MediaRecorder.isTypeSupported = () => false; await dvoch(); const o = dvo(); MediaRecorder.isTypeSupported = asl;
      tug(document.body, 'Escape'); await kutil(() => !$q('#dvq')); return o""")
    belgi("brauzer qismi MP4 yoza olmasa — sababi yozilgan, tugmalar o'chiq", isinstance(v, dict) and v["t"] == "--...-" and v["h"].startswith("Bu kompyuterda MP4 video yozib bo'lmaydi") and v["fok"] == "Bekor qilish", "%s" % v)
    s.xatolar.append(("SendMedia", 0, errors.VoiceMessagesForbiddenError(request=None)))
    n0 = len(s.ketgan)
    v = await w.js("""await dvoch(); dvfayl(__f1); await dvkut('....++', 12000); await kut(450); $q('#dvyub').click(); await kutil(() => !$q('#dvq'), 6000);
      const a = await kutil(() => yukq().some(t => t.startsWith('!')), 8000); const q = yukq(); $q('.yuk.xato .ikon').click(); await kutil(() => !yukq().length); return [!!a, q, yukq()]""")
    belgi("odam video xabarni taqiqlagan bo'lsa — yuborish qatorida sababi turadi, olib tashlasa bo'ladi", isinstance(v, list) and v[0] and len(v[1]) == 1 and v[1][0].startswith("!Video xabar | ")
          and "video xabar qabul qilmaydi" in v[1][0] and v[2] == [] and len(s.ketgan) == n0 and F.vaqtincha(b) == [], "%s" % v)


async def q_kamera(w, b, s):
    await tayyorla(w, b, s)
    # --- kameradan, javob tariqasida
    v = await w.js("""await xmenyu('Video xabar yuboring', 'Javob berish'); await kutil(() => !$q('#javobq').hidden);
      await dvoch(); const kim = dvo().kim; $q('#dvkam').click(); const a = await dvkut('..+.+-', 8000), o1 = dvo(), m1 = ochiqMik(); await kut(300);
      $q('#dvyoz').click(); const y = await dvkut('...+.-', 4000), o2 = dvo(); await kut(1600); const o3 = dvo(); $q('#dvtox').click();
      const t = await dvkut('....++', 6000); return {kim, a: !!a, y: !!y, t: !!t, o1, o2, o3, o4: dvo(), m1, m2: ochiqMik(), n: await dvnat()}""")
    o1, o2, o3, o4, n = (v.get(k) or {} for k in ("o1", "o2", "o3", "o4", "n")) if isinstance(v, dict) else ({},) * 5
    belgi("«Kameradan yozish»: avval ko'rinish, «Yozishni boshlash» dan keyin vaqt yuradi va doira qizil hoshiyada", isinstance(v, dict) and v["a"] and v["y"] and v["kim"] == "Kimga: Dilnoza Saidova (javob tariqasida)"
          and (o1.get("ich"), o1.get("fok"), o1.get("sinf"), o1.get("jar")) == ("canvas", "dvyoz", "", False) and o1.get("h", "").startswith("Kamera tayyor") and v["m1"] == 2
          and (o2.get("sinf"), o2.get("jar"), o2.get("fok")) == ("yoz", True, "dvtox") and o2.get("h") == "Yozilmoqda: 0:00 / 1:00" and o3.get("h") == "Yozilmoqda: 0:01 / 1:00", "%s" % v)
    belgi("«To'xtatish»: kamera darrov bo'shaydi, yozilgani tayyor turadi", isinstance(v, dict) and v["t"] and v["m2"] == 0 and (o4.get("ich"), o4.get("fok")) == ("video", "dvyub")
          and (n.get("w"), n.get("h")) == (384, 384) and 1.2 <= n.get("dur", 0) <= 2.6, "%s" % v)
    n0 = len(s.ketgan)
    v = await w.js("await kut(450); tug($q('#dvyub'), 'Enter', {ctrlKey: true}); const a = await kutil(() => !$q('#dvq'), 6000); await kutil(() => $q('#javobq').hidden); return [!!a, $q('#javobq').hidden, document.activeElement.id]")
    ok = await F.kutil(lambda: len(s.ketgan) == n0 + 1 and not b._yub)
    g = s.ketgan[-1] if ok else None
    t = yaxlitmi(g["media"][0].asl) if g else "yo'q"
    belgi("Ctrl+Enter yuboradi: javob tariqasida ketadi, javob qatori tozalanadi; kameradan yozilgani ham oddiy MP4", v == [True, True, "matn"] and ok and g["javob"] == 170502
          and g["media"][0].yuk.attributes[0].round_message is True and t is True, "%s %s %s" % (v, ok, t))

    # --- kamera xatolari; mikrofonsiz kamera
    v = await w.js("""await dvoch(); const r = [];
      for (const n of ['NotFoundError', 'NotAllowedError', 'NotReadableError', 'Boshqa']) { window.mikrofon = async () => { throw new DOMException('x', n); }; $q('#dvkam').click(); await kutil(() => dvo().x); r.push(dvo().x.slice(0, 22), dvo().t); }
      window.mikrofon = async c => { if (c.audio) throw new DOMException('x', 'NotFoundError'); return soxtaKamera(); };
      $q('#dvkam').click(); await dvkut('..+.+-', 6000); const x = dvo().x; $q('#dvyoz').click(); await dvkut('...+.-', 4000); await kut(1300); $q('#dvtox').click();
      const t = await dvkut('....++', 6000); window.mikrofon = null; return {r, x, t: !!t, n: await dvnat(), fayl: await yozuv(), m: ochiqMik()}""")
    t = yaxlitmi(base64.b64decode(v["fayl"]), ("vide",)) if isinstance(v, dict) and v.get("fayl") else "yo'q"
    belgi("kamera yo'q, ruxsat berilmagan yoki band bo'lsa — tushunarli aytiladi", isinstance(v, dict) and v["r"] == ["Kamera topilmadi — uni", "++...-", "Brauzer kameraga ruxsa", "++...-", "Kamera ochilmadi — uni", "++...-",
                                                                                                         "Kamerani ochib bo'lmad", "++...-"], "%s" % (v.get("r") if isinstance(v, dict) else v))
    belgi("mikrofon bo'lmasa video ovozsiz yoziladi va bu oldindan aytiladi", isinstance(v, dict) and v["x"] == "Mikrofon topilmadi — video ovozsiz yoziladi." and v["t"] and t is True and v["m"] == 0
          and (v["n"] or {}).get("w") == 384, "%s %s" % ({k: x for k, x in v.items() if k != "fayl"} if isinstance(v, dict) else v, t))

    # --- 1 daqiqa chegarasi; oyna yashirilganda kamera ochiq qolmaydi
    v = await w.js("""$q('#dvqayta').click(); await kut(60); $q('#dvkam').click(); await dvkut('..+.+-', 8000); $q('#dvyoz').click(); await dvkut('...+.-', 4000); await kut(1300);
      surVaqt(61); const t = await dvkut('....++', 6000), a = dvo(); $q('#dvqayta').click(); await kut(60);
      $q('#dvkam').click(); await dvkut('..+.+-', 8000); const m0 = ochiqMik(); yashir(true); await kut(150); const b = dvo(), m1 = ochiqMik(); yashir(false); await kut(60);
      $q('#dvkam').click(); await dvkut('..+.+-', 8000); $q('#dvyoz').click(); await dvkut('...+.-', 4000); await kut(1600); yashir(true);
      const t2 = await dvkut('....++', 6000), m2 = ochiqMik(), n = await dvnat(); yashir(false); await kut(100); return {t: !!t, a, m0, b, m1, t2: !!t2, m2, n, c: dvo()}""")
    n = (v.get("n") or {}) if isinstance(v, dict) else {}
    belgi("yozish 1 daqiqaga yetganda o'zi to'xtaydi va tayyor bo'ladi", isinstance(v, dict) and v["t"] and v["a"]["h"].startswith("Tayyor: 0:0") and v["a"]["fok"] == "dvyub", "%s" % v)
    belgi("oyna yashirilsa ochib qo'yilgan kamera yopiladi va bu aytiladi", isinstance(v, dict) and v["m0"] > 0 and v["m1"] == 0 and v["b"]["t"] == "++...-"
          and v["b"]["x"] == "Oyna yashirilgani uchun kamera yopildi.", "%s" % ({k: v[k] for k in ("m0", "m1", "b")} if isinstance(v, dict) else v))
    belgi("yozish paytida oyna yashirilsa yozish shu yerda tugaydi: kamera bo'shaydi, yozilgani tayyor turadi", isinstance(v, dict) and v["t2"] and v["m2"] == 0 and 1.0 <= n.get("dur", 0) <= 2.6
          and v["c"]["t"] == "....++" and v["c"]["h"].startswith("Tayyor: 0:0"), "%s" % ({k: v[k] for k in ("t2", "m2", "n", "c")} if isinstance(v, dict) else v))

    # --- Esc: qisqa yozuv so'ralmasdan yopiladi, uzunrog'i so'raladi; kamera bo'shaydi
    v = await w.js("""$q('#dvqayta').click(); await kut(60); $q('#dvkam').click(); await dvkut('..+.+-', 8000); $q('#dvyoz').click(); await dvkut('...+.-', 4000); await kut(300); surVaqt(7);
      tug(document.body, 'Escape'); await kutil(() => $h('.parda').length === 2); const s1 = $h('.parda')[1].querySelector('h3').textContent, p1 = $h('.parda')[1].querySelector('p').textContent;
      $h('.parda')[1].querySelectorAll('.tugma')[0].click(); await kut(80); const a = [$h('.parda').length, dvo().t, ochiqMik()];
      tug(document.body, 'Escape'); await kutil(() => $h('.parda').length === 2); $h('.parda')[1].querySelector('.tugma.xavfli').click(); await kutil(() => !$q('#dvq'));
      const b1 = [$h('.parda').length, ochiqMik(), document.activeElement.id];
      await dvoch(); $q('#dvkam').click(); await dvkut('..+.+-', 8000); tug(document.body, 'Escape'); await kutil(() => !$q('#dvq')); return {s1, p1, a, b1, c: [$h('.parda').length, ochiqMik(), document.activeElement.id]}""")
    belgi("Esc: 5 soniyadan uzun yozuv so'ralmasdan o'chmaydi («Yo'q» — yozish davom etadi), qisqasi va ko'rinish darrov yopiladi; kamera bo'shaydi", isinstance(v, dict) and v["s1"] == "Video xabar o'chirilsinmi?"
          and re.match(r"0:0[78] yozildi\. Javob berguningizcha yozish davom etadi\.", v["p1"]) and v["a"] == [1, "...+.-", 2] and v["b1"] == [0, 0, "matn"] and v["c"] == [0, 0, "matn"], "%s" % v)

    if S.RASM:
        await w.js("""await dvoch(); $q('#dvkam').click(); await dvkut('..+.+-', 8000); $q('#dvyoz').click(); await dvkut('...+.-', 4000); await kut(700)""")
        await w.rasm("dumaloq_yozish")
        await w.js("$q('#dvtox').click(); await dvkut('....++', 6000); tug(document.body, 'Escape'); await kutil(() => !$q('#dvq'))")


async def main():
    os.makedirs(S.PAPKA)
    b, s = H.yangi_bot()
    n0 = None
    if S.QISM == "ichki":
        n0 = await ichki_sinov(b, s)
    il = I.Ilova(S.PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await api_sinovi(b, s, n0)
    elif S.EDGE:
        w = Sahifa()
        await w.och()
        for y in (F.YORDAM, T.YORDAM, H.YORDAM, U.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await (q_fayl if S.QISM == "fayl" else q_kamera)(w, b, s)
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
