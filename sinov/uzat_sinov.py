# -*- coding: utf-8 -*-
"""Xabarni boshqa suhbatga uzatish, ovozli xabar yozish, suhbatdagi rasm-fayllar ro'yxati: ichki qism, API va sahifa (ko'rinmas Edge).
SOXTA Telegram va brauzerning SOXTA mikrofoni bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar bormaydi, haqiqiy mikrofon va
almashish buferiga tegmaydi.
Ishlatish: python uzat_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|uzat|ovoz|ovoz2|media]"""
import asyncio
import base64
import copy
import datetime
import json
import os
import re
import shutil
import struct
import subprocess
import sys

import aiohttp
from aiohttp import web
from telethon import errors, types

import belgi_sinov as S
import fayl_sinov as F                                         # sahifa yordamchilari
import tahrir_sinov as H                                       # xabarlarni yodda tutadigan soxta Telegram
import tugma_sinov as T                                        # haqiqiy klaviatura bosishlari
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "uzat", "ovoz", "ovoz2", "media")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 8991 + _N, 9367 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
UTC = datetime.timezone.utc


class Telegram(H.Telegram):
    """Uzatishni ham haqiqiysidek bajaradi: fayli o'sha-o'sha, kimdan ekani so'ralmasa yashirilmaydi, himoyalangan xabar uzatilmaydi."""

    def __init__(self):
        super().__init__()
        self.uzatildi = []                 # [(kimga, qaysi xabar, ismi yashirilganmi, yangi raqami)]

    async def __call__(self, req):
        if type(req).__name__ == "ForwardMessagesRequest":
            self.sorov.append("ForwardMessages")
            bytes(req)
            await asyncio.sleep(self.kech or 0.001)
            if self.xatolar and self.xatolar[0][0] == "ForwardMessages":
                raise self.xatolar.pop(0)[1]
            return self.uzatish(req)
        return await super().__call__(req)

    def uzatish(self, req):
        assert len(req.id) == len(req.random_id) == 1
        uid, m, r = req.to_peer.user_id, self.xabar.get(req.id[0]), req.random_id[0]
        if r in self.rid:
            raise errors.RandomIdDuplicateError(request=req)
        if uid in self.blok:
            raise errors.UserIsBlockedError(request=req)
        if m is None or m.peer_id.user_id != req.from_peer.user_id:
            raise errors.MessageIdInvalidError(request=req)
        if m.noforwards:
            raise errors.ChatForwardsRestrictedError(request=req)
        self.keyingi += 1
        y = types.Message(id=self.keyingi, peer_id=types.PeerUser(uid), out=True, message=m.message, media=m.media, entities=m.entities, date=datetime.datetime.now(UTC),
                          fwd_from=None if req.drop_author else m.fwd_from or types.MessageFwdHeader(date=m.date, from_id=types.PeerUser(BOT if m.out else m.peer_id.user_id)))
        self.rid[r], self.xabar[y.id] = y.id, y
        self.uzatildi.append((uid, m.id, bool(req.drop_author), y.id))
        if self.javobsiz:
            self.javobsiz -= 1
            raise ConnectionError("javob yo'lda yo'qoldi")
        i = P.index(uid)
        return types.Updates(updates=[types.UpdateMessageID(id=y.id, random_id=r), types.UpdateNewMessage(message=copy.deepcopy(y), pts=1, pts_count=1)],
                             users=[types.User(id=uid, access_hash=77 + i, first_name=S.ISMLAR[i].split(" ")[0], last_name=S.ISMLAR[i].partition(" ")[2] or None)],
                             chats=[], date=y.date, seq=0)


def rasmli(n=9):
    return types.MessageMediaPhoto(photo=types.Photo(id=n, access_hash=1, file_reference=b"r", date=datetime.datetime.now(UTC), dc_id=2,
                                                     sizes=[types.PhotoSize("m", 320, 240, 900)]))


def hujjat(n, nom, mime, hajm, *sifat, thumb=False):
    return types.MessageMediaDocument(document=types.Document(id=n, access_hash=1, file_reference=b"r", date=datetime.datetime.now(UTC), dc_id=2, mime_type=mime, size=hajm,
                                                              attributes=[*([types.DocumentAttributeFilename(nom)] if nom else []), *sifat],
                                                              thumbs=[types.PhotoSize("m", 320, 180, 900)] if thumb else None))


def oxirgisi(b, i):
    return B.xabarlar(b.oq, P[i])["xabarlar"][-1]


def tolqin_oqi(w):
    """Telegram to'lqini: 5 bitdan ketma-ket yozilgan 0–31 sonlar."""
    return [int.from_bytes(w, "little") >> 5 * i & 31 for i in range(len(w) * 8 // 5)]


def ogg(data):
    """OGG/Opus faylni oynadagi koddan mustaqil tekshiradi: sahifa nazorat yig'indilari, tartibi, vaqt hisobi. Qaytaradi: uzunligi (s)."""
    i, n, jami, paket, tashla = 0, 0, 0, [], 0
    while i < len(data):
        granula, seriya, raqam, crc = struct.unpack_from("<qIII", data, i + 6)
        k = data[i + 26]
        seg = data[i + 27:i + 27 + k]
        u = 27 + k + sum(seg)
        c = 0
        for x in data[i:i + 22] + bytes(4) + data[i + 26:i + u]:
            c ^= x << 24
            for _ in range(8):
                c = ((c << 1) ^ 0x04C11DB7 if c & 0x80000000 else c << 1) & 0xFFFFFFFF
        assert data[i:i + 5] == b"OggS\0" and c == crc and raqam == n and seg[-1] < 255 and i + u <= len(data), "sahifa %d buzuq" % n
        assert data[i + 5] == (2 if n == 0 else 4 if i + u == len(data) else 0), "sahifa %d belgisi" % n
        j, q = i + 27 + k, b""
        for s in seg:
            q += data[j:j + s]
            j += s
            if s < 255:
                paket.append(q)
                q = b""
        if n == 0:
            assert paket[0][:9] == b"OpusHead\x01" and len(paket) == 1 and granula == 0
            tashla, ser = struct.unpack_from("<H", paket[0], 10)[0], seriya
        elif n == 1:
            assert paket[1][:8] == b"OpusTags" and len(paket) == 2 and granula == 0
        else:
            for p in paket[2:]:
                t, m = p[0] >> 3, p[0] & 3
                bir = [480, 960, 1920, 2880][t & 3] if t < 12 else [480, 960][t & 1] if t < 16 else [120, 240, 480, 960][t & 3]
                jami += bir * (1 if m == 0 else 2 if m < 3 else p[1] & 63)
            del paket[2:]
            assert granula == jami, "sahifa %d vaqti %d, aslida %d" % (n, granula, jami)
        assert seriya == ser
        i, n = i + u, n + 1
    return (jami - tashla) / 48000


def ffmpeg(data):
    """Faylni ffmpeg bilan ham ochib ko'radi. Qaytaradi: (kodek, kanal, uzunligi, xato matni); ffmpeg yo'q bo'lsa — None."""
    if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
        return None
    yol = os.path.join(S.PAPKA, "yozuv.ogg")
    with open(yol, "wb") as fh:
        fh.write(data)
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", yol], capture_output=True, timeout=20).stdout)["streams"][0]
    x = subprocess.run(["ffmpeg", "-v", "error", "-i", yol, "-f", "null", "-"], capture_output=True, timeout=20).stderr.decode("utf-8", "replace")
    return r["codec_name"], r["channels"], float(r["duration"]), x.strip()


# ================================================================ 1. ichki qism va API
async def uzatish_ichki(b, s):
    qosh, U = H.qoshuvchi(b, s), b.uzat
    b.men = dict(b.men, id=BOT)
    qosh(150001, 1, "Yetkazib berish 2 kun", entities=[types.MessageEntityBold(0, 9)])
    qosh(150002, 1, "Mana chek", out=False, media=rasmli())
    qosh(150003, 1, "Himoyalangan kino", noforwards=True)
    qosh(150004, 1, "Boshqa odamdan", fwd_from=types.MessageFwdHeader(date=datetime.datetime.now(UTC), from_name="Yashirin ism"))
    b.baza.xabar_yoz([S.xb(150005, 1, "suhbat boshlandi", kind="service"), S.xb(150006, 1, "Telegram'da yo'q")])
    b.baza.c.commit()
    m1 = await U(P[2], P[1], 150001)
    x = oxirgisi(b, 2)
    belgi("matn: bezagi bilan uzatiladi, kimdan ekani ko'rinadi, suhbat ko'rilgan bo'ladi", s.uzatildi[-1] == (P[2], 150001, False, m1) and x["id"] == m1 and x["out"] == 1 and x["qol"] == 1
          and x["text"] == "Yetkazib berish 2 kun" and x["ent"] == [["b", 0, 9]] and (x["fwd"] or {}).get("u") == BOT and B.suhbat(b.oq, P[2])["oq"] == 0, "%s" % x)
    f1, f2 = await b.fayl(150002), await b.fayl(150002, True)
    n = s.sorov.count("GetMessages")
    m2 = await U(P[3], P[1], 150002, True)
    x, g1, g2 = oxirgisi(b, 3), await b.fayl(m2), await b.fayl(m2, True)
    belgi("rasm: ismi yashirilib uzatiladi, keshdagi fayli yangi xabarga ham o'tadi — Telegram'dan qayta so'ralmaydi", s.uzatildi[-1][2] and x["kind"] == "photo" and x["fwd"] is None
          and x["text"] == "Mana chek" and s.sorov.count("GetMessages") == n and open(g1[0], "rb").read() == open(f1[0], "rb").read() and open(g2[0], "rb").read() == open(f2[0], "rb").read()
          and g1[0] != f1[0] and g1[1] == "image/jpeg")
    m3 = await U(P[1], P[1], 150004)
    x = oxirgisi(b, 1)
    belgi("oldin uzatilgan xabarda asl egasi qoladi; o'sha suhbatning o'ziga ham uzatsa bo'ladi", x["id"] == m3 and x["fwd"] == {"n": "Yashirin ism"}, "%s" % x["fwd"])
    n = len(s.uzatildi)
    s.blok.add(P[4])
    r = [await H.xato(U(P[2], P[1], 150003)), await H.xato(U(P[2], P[1], 150005)), await H.xato(U(P[2], P[1], 150006)), await H.xato(U(P[2], P[1], 999)),
         await H.xato(U(P[2], P[3], 150001)), await H.xato(U(P[4], P[1], 150001))]
    b.baza.ochirilgan([150006])
    r.append(await H.xato(U(P[2], P[1], 150006)))
    b.holat = "xato"
    r.append(await H.xato(U(P[2], P[1], 150001)))
    b.holat = "tayyor"
    s.blok.clear()
    belgi("uzatib bo'lmaydiganlari tushunarli sababi bilan qaytadi", [k in (x or "") for k, x in zip(
        ("himoyalangan", "Xizmat", "o'chirilgan bo'lishi", "topilmadi", "topilmadi", "bloklagan", "o'chirilgan —", "ulanmagan"), r)] == [True] * 8
        and len(s.uzatildi) == n and B.suhbat(b.oq, P[4])["toxtatgan"], "%s" % r)
    s.javobsiz, n = 1, len(s.uzatildi)
    r = [await H.xato(U(P[5], P[1], 150001))]
    r += [await H.xato(U(P[5], P[1], 150001)), len(s.uzatildi) - n, b._dum_tekshir, dict(b._uz_rid)]
    m4 = await U(P[5], P[1], 150001)
    belgi("aloqa uzilib qayta urinilsa ikki marta bormaydi; keyin ataylab yana uzatsa bo'ladi", "uzatilmadi" in r[0] and r[1:] == [None, 1, True, {}] and len(s.uzatildi) == n + 2 and m4, "%s" % r)
    s.xatolar = [("ForwardMessages", errors.FloodWaitError(request=None, capture=300)), ("ForwardMessages", errors.VoiceMessagesForbiddenError(request=None))]
    r = [await H.xato(U(P[5], P[1], 150001)), await H.xato(U(P[5], P[1], 150001)), dict(b._uz_rid)]
    belgi("Telegram kutishni so'rasa yoki odam ovozli xabarni taqiqlagan bo'lsa — aytiladi", "5 daqiqa" in r[0] and "ovozli xabar qabul qilmaydi" in r[1] and r[2] == {}, "%s" % r)


async def ovoz_ichki(b, s):
    OGG, tolqin = b"OggS\0\2" + bytes(20) + b"\1\x13OpusHead\1\1" + bytes(3000), [i % 32 for i in range(100)]
    ovoz = lambda data=OGG, **k: F.fayl(b, data, "voice", "ovoz.ogg", "audio/ogg", **dict({"dur": 12, "tolqin": tolqin}, **k))  # noqa: E731
    b.yubor_fayl(P[7], "", 150001, [ovoz()])
    a = await F.tugat(b)
    y, x = s.ketgan[-1], oxirgisi(b, 7)
    m = y["media"][0].yuk
    v = m.attributes[0]
    f = await b.fayl(x["id"])
    belgi("ovozli xabar: Telegram uni ovozli deb taniydigan ko'rinishda, to'lqini va javobi bilan ketadi, fayli keshda qoladi", a and len(m.attributes) == 1 and m.mime_type == "audio/ogg"
          and (v.voice, v.duration, tolqin_oqi(v.waveform)) == (True, 12, tolqin) and y["matn"] == [""] and y["javob"] == 150001
          and x["kind"] == "voice" and x["info"]["dur"] == 12 and open(f[0], "rb").read() == OGG and f[1] == "audio/ogg" and "GetMessages" not in s.sorov[-3:], "%s %s" % (v, f))
    b.yubor_fayl(P[7], "", None, [ovoz(tolqin=[99, -5, "7"]), ovoz(tolqin=None)])
    a = await F.tugat(b)
    w = [z["media"][0].yuk.attributes[0].waveform for z in s.ketgan[-2:]]
    belgi("har biri alohida xabar bo'ladi; to'lqini buzuq yoki yo'q bo'lsa ham ketadi", a and tolqin_oqi(w[0])[:3] == [31, 0, 7] and w[1] is None and len(s.ketgan[-1]["idlar"]) == 1, "%s" % w)
    r = [S.xato_matni(b.yubor_fayl, P[7], "", None, [ovoz(d)]) for d in (b"\x1aE\xdf\xa3 webm OpusHead", b"OggS" + bytes(80), F.JPEG)]
    asl, tg.OVOZ_CHEGARA = tg.OVOZ_CHEGARA, 100
    r.append(S.xato_matni(b.yubor_fayl, P[7], "", None, [ovoz()]))
    tg.OVOZ_CHEGARA = asl
    belgi("OGG/Opus bo'lmagan yoki juda katta yozuv qabul qilinmaydi", all("qaytadan yozib" in (x or "") for x in r), "%s" % r)
    s.xatolar = [("SendMedia", 0, errors.VoiceMessagesForbiddenError(request=None))]
    b.yubor_fayl(P[7], "", None, [ovoz()])
    await F.kutil(lambda: b.yub_royxat() and b.yub_royxat()[0]["holat"] == "xato")
    q = b.yub_royxat()
    belgi("odam ovozli xabarni taqiqlagan bo'lsa sababi ko'rinadi", len(q) == 1 and "ovozli xabar qabul qilmaydi" in q[0]["xato"] and q[0]["tur"] == "voice", "%s" % q)
    b.yub_amal(q[0]["id"], "bekor")


def nomlar_sinovi():
    # bitta nom ikki joyda e'lon qilinsa keyingisi oldingisini jimgina almashtirib qo'yadi (JavaScript bunga xato demaydi)
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "oyna.js"), encoding="utf-8") as f:
        n = re.findall(r"^(?:async )?function\*? (\w+)|^(?:const|let) (\w+) =", f.read(), re.M)
    n = [a or c for a, c in n]
    belgi("oyna.js: bir nomli ikki funksiya yo'q", len(n) > 250 and len(n) == len(set(n)), "%d ta nom; takror: %s" % (len(n), sorted({x for x in n if n.count(x) > 1})))


def media_ichki(b, s):
    x = lambda n, matn="", **k: S.xb(160000 + n, 8, matn, **k)  # noqa: E731
    b.baza.xabar_yoz([x(1, kind="photo"), x(2, "izoh https://a.uz/1", kind="photo"), x(3, kind="video"), x(4, kind="gif"), x(5, kind="round"), x(6, kind="sticker"), x(7, kind="file", info={"name": "a.pdf"}),
                      x(8, kind="voice"), x(9, kind="audio"), x(10, "oddiy gap"), x(11, "bu yerda", ent=[["h", 0, 3, "https://b.uz/"]]), x(12, "sayt.uz ga kiring", ent=[["l", 0, 7]]),
                      x(13, "@kimdir", ent=[["m", 0, 7]]), x(14, "https://xizmat.uz", kind="service"), x(15, kind="photo"), S.xb(160016, 9, "", kind="photo")])
    b.baza.ochirilgan([160015])
    b.baza.c.commit()
    f = lambda tur, **k: B.media(b.oq, P[8], tur, **k)  # noqa: E731
    r = {t: [y["id"] - 160000 for y in f(t)["xabarlar"]] for t in B.MEDIA_TUR}
    d1, d2 = f("rasm", limit=2), f("rasm", limit=2, oldin=160004)
    belgi("ro'yxat: har bo'limda o'ziniki, yangisidan eskisiga; o'chirilgani, xizmat xabari va boshqa suhbatniki kirmaydi", r == {"rasm": [5, 4, 3, 2, 1], "fayl": [7], "ovoz": [9, 8], "havola": [12, 11, 2]}
          and d1["sanoq"] == {"rasm": 5, "fayl": 1, "ovoz": 2, "havola": 3}, "%s %s" % (r, d1["sanoq"]))
    belgi("bo'lib-bo'lib olinadi", ([y["id"] - 160000 for y in d1["xabarlar"]], d1["yana"]) == ([5, 4], True) and ([y["id"] - 160000 for y in d2["xabarlar"]], d2["yana"]) == ([3, 2], True)
          and f("rasm", limit=5)["yana"] is False and f("fayl")["xabarlar"][0]["info"] == {"name": "a.pdf"} and B.media(b.oq, 12345, "rasm") == {"xabarlar": [], "yana": False, "sanoq": dict.fromkeys(B.MEDIA_TUR, 0)})


async def api_sinovi(b, s):
    async with aiohttp.ClientSession() as h:
        async def J(yol, body=None, bosh={"X-Bot-Oyna": "1"}):
            async with (h.get(ASOS + yol, headers=bosh) if body is None else h.post(ASOS + yol, json=body, headers=bosh)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)
        A = {"bot": BOT, "peer": P[6], "kimdan": P[1], "id": 150001}
        s1, d1 = await J("/api/uzat", dict(A, yashir=True))
        s2, d2 = await J("/api/uzat", dict(A, id=150003))
        s3 = (await J("/api/uzat", A, {}))[0]
        s4 = [(await J("/api/uzat", d))[0] for d in ({"bot": BOT, "peer": P[6]}, dict(A, id="abc"), dict(A, kimdan=None))]
        belgi("API: uzatish; himoyalangani, begona sahifa va noto'g'ri so'rov rad etiladi", s1 == 200 and s.uzatildi[-1] == (P[6], 150001, True, d1["id"]) and s2 == 400 and "himoyalangan" in d2["xato"]
              and s3 == 403 and s4 == [400] * 3, "%s %s %s %s" % (s1, s2, s3, s4))
        s1, d1 = await J("/api/media?bot=%d&peer=%d&tur=havola&limit=2" % (BOT, P[8]))
        s2 = [(await J("/api/media?bot=%d&%s" % (BOT, x)))[0] for x in ("peer=1", "tur=rasm", "peer=1&tur=hammasi", "peer=abc&tur=rasm", "peer=1&tur=rasm&limit=x")]
        s3 = (await J("/api/media?bot=%d&peer=%d&tur=rasm" % (BOT, P[8]), None, {}))[0]
        belgi("API: rasm va fayllar ro'yxati; noto'g'ri so'rov rad etiladi", s1 == 200 and len(d1["xabarlar"]) == 2 and d1["yana"] and d1["sanoq"]["havola"] == 3 and s2 == [400] * 5 and s3 in (200, 401, 403), "%s %s %s" % (s1, s2, s3))


# ================================================================ 2. sahifa
class Sahifa(T.Sahifa):
    qosh = ("--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream")        # haqiqiy mikrofon o'rniga brauzerning «bip»lab turadigan soxtasi


YORDAM = """
  window.uzr = () => $q('.uzo') ? $h('.uzr .tjq').map(e => (e.classList.contains('tanlangan') ? '*' : '') + e.querySelector('b').textContent) : null;
  window.uzt = async (t, soz) => { await xmenyu(t, 'Uzatish…'); await kutil(() => $h('.uzr .tjq').length); if (soz) { yoz($q('.uzo input'), soz); tug($q('.uzo input'), 'Enter'); await kutil(() => !$q('.uzo') && $q('#matn')); await kut(60); } };
  window.__oqim = []; window.mikrofon = null;                                    // mikrofon — soxtasining o'rniga sinovning o'zi beradigani
  if (navigator.mediaDevices) { const asl = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async c => { const s = await (window.mikrofon || asl)(c); window.__oqim.push(s); return s; }; }
  const url = URL.createObjectURL.bind(URL); URL.createObjectURL = b => { window.__blob = b; return url(b); };
  window.ochiqMik = () => __oqim.flatMap(s => s.getTracks()).filter(t => t.readyState === 'live').length;
  window.ovq = () => { const q = $q('.ovozq'); return !q ? null : q.querySelector('canvas') ? 'yozilmoqda' : q.querySelector('audio') ? 'tayyor' : q.querySelector('.ovozm').textContent; };
  window.ovb = nom => $h('.ovozq button').find(b => (b.textContent || b.title).startsWith(nom));
  window.yozib = async ms => { $q('#ovozt').click(); await kutil(() => ovq() === 'yozilmoqda'); await kut(ms); };
  window.tingla = async ms => { await yozib(ms); ovb("To'xtatish").click(); await kutil(() => ovq() === 'tayyor'); };
  window.yozuv = async () => { const a = new Uint8Array(await __blob.arrayBuffer()); let t = ''; for (const x of a) t += String.fromCharCode(x); return btoa(t); };
  window.surVaqt = s => { const p = performance.now.bind(performance); performance.now = () => p() + s * 1000; };
  window.oxirgi = () => { const e = $h('.xq').pop(); return e ? [...e.querySelectorAll('.uzat, .matn')].map(x => x.textContent).join(' | ') : null; };
"""


async def q_uzat(w, b, s):
    qosh = H.qoshuvchi(b, s)
    qosh(150001, 1, "Yetkazib berish 2 kun ichida")
    qosh(150002, 1, "Mana chek", out=False, media=rasmli())
    qosh(150003, 1, "Himoyalangan kino", noforwards=True)
    b.baza.user_yoz([S.odam(9, deleted=1), S.odam(8, is_bot=1)])
    b.baza.belgila([P[7]], "arxiv")
    b.baza.xabar_yoz([S.xb(150004, 1, "o'chgan", out=1)])
    b.baza.ochirilgan([150004])
    b.baza.c.commit()
    k = kelgan(150007, 1, "Qachon keladi?")
    s.xabar[150007] = k.message
    await b._h_yangi(k)
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Qachon keladi'))")

    # --- menyu va tanlash oynachasi
    v = await w.js("const r = []; for (const t of ['Yetkazib', 'Qachon keladi', \"o'chgan\"]) { r.push((await xmenyu(t)).includes('Uzatish…')); tug($q('.km'), 'Escape'); await kut(20); } return r")
    belgi("«Uzatish…» botning ham, odamning ham xabarida bor, o'chirilganida yo'q", v == [True, True, False], "%s" % v)
    v = await w.js("await uzt('Qachon keladi'); return {sar: $q('.uzo h3').textContent, x: $q('.uzx').textContent, r: uzr(), n: uzr().length, fokus: document.activeElement === $q('.uzo input'), sig: $q('.uzo').getBoundingClientRect().bottom <= innerHeight}")
    odamlar = [n for i, n in enumerate(S.ISMLAR) if i not in (7, 8, 9)]
    belgi("kimga: ro'yxatda oxirgi yozganlar, botlar va o'chirilgan akkauntlar taklif qilinmaydi", isinstance(v, dict) and v["sar"] == "Kimga uzatiladi?" and v["x"] == "Qachon keladi?"
          and v["r"][0] == "*Dilnoza Saidova" and sorted(x.lstrip("*") for x in v["r"]) == sorted(odamlar) and v["fokus"] and v["sig"], "%s" % v)
    await w.rasm("uzat_1_kimga")
    await w.bos("ArrowDown*3", "ArrowUp")
    v = await w.js("return uzr().findIndex(x => x[0] === '*')")
    await w.ter("zarina")
    v = [v, await w.js("await kutil(() => uzr().length === 1); return uzr()")]
    await w.bos("Ctrl+KeyA")
    await w.ter("xyz")
    v += [await w.js("await kutil(() => !uzr().length); return $q('.uzr').textContent")]
    await w.bos("Escape")
    v += [await w.js("await kut(30); return [!!$q('.uzo'), $q('#sbosh b').textContent, $q('#yubt').textContent]")]
    belgi("klaviatura bilan yuriladi, qidirsa arxivdagi ham topiladi, Esc yopadi", v == [2, ["*Zarina Olimova"], "Topilmadi.", [False, "Dilnoza Saidova", "Yuborish"]], "%s" % v)

    # --- tanlandi: suhbat ochiladi, lekin hali hech narsa ketmaydi
    v = await w.js("await uzt('Qachon keladi', 'jas'); return [$q('#sbosh b').textContent, ...hol()]")
    n = len(s.uzatildi)
    belgi("tez yozib darrov Enter bosilsa ham to'g'ri odam tanlanadi; xabar yozish maydoni tepasida kutadi, o'zi ketmaydi", v == ["Jasur Aliyev", " ⟦⟧", "Uzatish",
          "Uzatiladi · Dilnoza Saidova yozgani: Qachon keladi?", "matn"] and n == 0, "%s" % v)
    await w.rasm("uzat_2_qator")
    await w.bos("Enter")
    v = await w.js("await kutil(() => $q('#yubt').textContent === 'Yuborish'); await kutil(() => (oxirgi() || '').includes('Qachon')); return [oxirgi(), hol(), pastda()]")
    belgi("Enter — uzatiladi: suhbatda «Uzatilgan» belgisi bilan ko'rinadi, maydon oddiy holatiga qaytadi", v == ["Uzatilgan: Dilnoza Saidova | Qachon keladi?", [" ⟦⟧", "Yuborish", "", "matn"], True]
          and s.uzatildi == [(P[2], 150007, False, s.uzatildi[0][3])], "%s" % v)

    # --- ismini yashirish va qo'shimcha gap
    await w.js("await och('Dilnoza'); await uzt('Mana chek', 'nigora')")
    v = [await w.js("$q('.uzy input').click(); await kut(30); return hol()")]
    await w.ter("shu chekni qarang")
    await w.bos("Enter")
    v += [await w.js("await kutil(() => $h('.pufak.chiq .rasmq').length); await kut(100); return [$h('.pufak.chiq').slice(-2).map(e => [...e.querySelectorAll('.uzat, .matn')].map(x => x.textContent).join(' | ')), hol()]")]
    x = [oxirgisi(b, 5), B.xabarlar(b.oq, P[5])["xabarlar"][-2]]
    belgi("yozilgan gap oldin, xabarning o'zi keyin boradi; ismi yashirilsa kimdan ekani ko'rinmaydi", v == [[" ⟦⟧", "Uzatish", "Uzatiladi · kimdan ekani ko'rinmaydi: Rasm · Mana chek", "matn"],
          [["shu chekni qarang", "Mana chek"], [" ⟦⟧", "Yuborish", "", "matn"]]] and x[0]["fwd"] is None and x[0]["kind"] == "photo" and x[1]["text"] == "shu chekni qarang"
          and x[1]["id"] < x[0]["id"] and s.uzatildi[-1][:3] == (P[5], 150002, True), "%s" % v)

    # --- bekor qilish, javob va tahrir bilan birga
    await w.js("await och('Malika'); await xmenyu('Narxi', 'Javob berish')")
    await w.ter("yarim javob")
    v = [await w.js("await och('Dilnoza'); await uzt('Yetkazib', 'malika'); return hol()")]
    await w.bos("Escape")
    v += [await w.js("await kut(30); return [hol(), !!S0()]".replace("S0()", "$q('#suhbat .xq')"))]
    await w.bos("Escape", "Ctrl+KeyA", "Delete")
    await w.js("await och('Dilnoza'); await uzt('Yetkazib', 'malika'); await och('Jasur')")
    v += [await w.js("await och('Malika'); return hol()")]
    belgi("Esc bekor qiladi va yozib turilgan javob qaytadi; boshqa suhbatga o'tilsa ham uzatilmaydi", v == [["yarim javob ⟦⟧", "Uzatish", "Uzatiladi · botning xabari: Yetkazib berish 2 kun ichida", "matn"],
          [["yarim javob ⟦⟧", "Yuborish", "Javob: Narxi qancha?", "matn"], True], [" ⟦⟧", "Yuborish", "", "body"]] and len(s.uzatildi) == 2, "%s" % v)
    v = await w.js("""await och('Dilnoza'); await uzt('Yetkazib', 'jas'); const a = [hol()[2]]; await xmenyu('Assalomu', 'Javob berish'); a.push(...hol().slice(1, 3)); tug(document.activeElement, 'Escape'); await kut(30);
      await och('Dilnoza'); await uzt('Yetkazib', 'dilnoza'); a.push(hol()[2]); await xmenyu('Yetkazib', 'Tahrirlash'); await kut(60); a.push(hol()[1]); await uzt('Mana chek', 'dilnoza'); a.push(hol()[1]); return a""")
    belgi("javob berish yoki tahrirlash boshlansa uzatish o'rnini oladi, uzatish boshlansa — ularning o'rnini", v == ["Uzatiladi · botning xabari: Yetkazib berish 2 kun ichida", "Yuborish",
          "Javob: Assalomu alaykum", "Uzatiladi · botning xabari: Yetkazib berish 2 kun ichida", "Saqlash", "Uzatish"], "%s" % v)
    await w.bos("Escape")

    # --- xatolar
    s.blok.add(P[2])
    v = await w.js("toza(); await uzt('Yetkazib', 'jas'); $q('#yubt').click(); await kutil(() => xabarcha()); const a = [xabarcha(), ...hol().slice(1, 3)]; toza(); return a")
    s.blok.clear()
    v += await w.js("$q('#yubt').click(); await kutil(() => $q('#yubt').textContent === 'Yuborish'); return [(await kutil(() => (oxirgi() || '').includes('Yetkazib'))) === true]")
    belgi("bot bloklangan bo'lsa sababi aytiladi, qator joyida qoladi va qayta urinsa bo'ladi", "bloklagan" in v[0] and v[1:] == ["Uzatish", "Uzatiladi · botning xabari: Yetkazib berish 2 kun ichida", True], "%s" % v)
    n, asl = len(s.uzatildi), s.send_message

    async def yiqil(*a, **k):
        raise ConnectionError("uzildi")
    s.send_message = yiqil
    await w.js("await och('Dilnoza'); await uzt('Yetkazib', 'jas')")
    await w.ter("gap")
    await w.bos("Enter")
    v = await w.js("await kutil(() => xabarcha()); await kut(80); const a = [xabarcha(), ...hol().slice(0, 2), $q('#yubt').disabled]; toza(); return a")
    s.send_message = asl
    v += [len(s.uzatildi) - n]
    await w.bos("Enter")
    v += await w.js("await kutil(() => $q('#yubt').textContent === 'Yuborish'); return [hol()[0]]")
    belgi("gap ketmasa xabar ham uzatilmaydi; qayta Enter bosilsa ikkalasi ham ketadi", "yuborilmadi" in v[0] and v[1:] == ["gap ⟦⟧", "Uzatish", False, 0, " ⟦⟧"] and len(s.uzatildi) == n + 1
          and s.yuborildi[-1][1] == "gap", "%s" % v)
    v = await w.js("toza(); await och('Dilnoza'); await uzt('Himoyalangan', 'jas'); $q('#yubt').click(); await kutil(() => xabarcha()); const a = [xabarcha()]; toza(); return a")
    belgi("himoyalangan xabar: sababi aytiladi", "himoyalangan" in v[0], "%s" % v)
    s.kech, n = 0.5, len(s.uzatildi)
    v = await w.js("await och('Dilnoza'); await uzt('Yetkazib', 'jas'); $q('#yubt').click(); await kut(60); const a = [$q('#yubt').textContent, $q('#yubt').disabled]; tug($q('#matn'), 'Enter'); tug($q('#matn'), 'Escape'); a.push(hol()[2] !== ''); await och('Aziz'); await kut(900); return [...a, xabarcha()]")
    s.kech = 0.0
    belgi("ketayotganda ikkinchi marta bosib ham, bekor qilib ham bo'lmaydi; boshqa suhbatga o'tilsa ham oxirigacha boradi", v == ["Uzatilmoqda…", True, True, ""] and len(s.uzatildi) == n + 1, "%s" % v)

    # --- ko'rgichdan
    v = await w.js("""await och('Dilnoza'); await kutil(() => $q('.rasmq')); $q('.rasmq').click(); await kut(60); const t = $h('.kust .ikon').map(e => e.title); $h('.kust .ikon').find(e => e.title === 'Uzatish').click();
      await kutil(() => $h('.uzr .tjq').length); return [t, !!$q('.korgich'), $q('.uzx').textContent]""")
    belgi("ochilgan rasmni ham uzatsa bo'ladi", v == [["Uzatish", "Kompyuterga yuklab olish (Ctrl+S)", "Yopish (Esc)"], False, "Rasm · Mana chek"], "%s" % v)
    await w.bos("Escape")

    # --- ilova yangilansa, kutib turgan uzatish yo'qolmaydi
    await w.js("await uzt('Yetkazib', 'jas'); window.__belgi = 1")
    asl_v, I._oyna_versiya = I._oyna_versiya, lambda: 12345
    b._bildir({P[2]})
    v = await w.js("await kut(1600); return window.__belgi === 1 && hol()[1]")
    I._oyna_versiya = asl_v
    belgi("uzatish kutib turganda oyna o'zini qayta yuklamaydi", v == "Uzatish", "%s" % v)


async def q_ovoz(w, b, s):
    qosh = H.qoshuvchi(b, s)
    qosh(150001, 1, "Yetkazib berish 2 kun ichida")
    belgi("sahifa ochildi", await w.bor())

    # --- yozish, tinglab ko'rish, yuborish
    v = await w.js("await och('Dilnoza'); await kutil(() => xab('Yetkazib')); await xmenyu('Narxi', 'Javob berish'); return $q('#ovozt').title")
    await w.ter("yarim gap")
    v = [v] + await w.js("await yozib(700); return [ovq(), $q('.yoz').offsetHeight, document.activeElement.textContent, document.title[0], ochiqMik(), $q('#javobq').hidden]")
    belgi("mikrofon tugmasi: yozish maydoni o'rnida yozuv qatori chiqadi, sarlavhada belgi turadi, javob beriladigan xabar qoladi", v == ["Ovozli xabar yozish (Ctrl+D)", "yozilmoqda", 0,
          "To'xtatish", "●", 1, False], "%s" % v)
    v = await w.js("await kut(700); const c = $q('.ovozq canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return [$q('.ovozv').textContent, n > 150, c.width === c.clientWidth]")
    belgi("vaqti va balandligi jonli ko'rinadi", v == ["0:01", True, True], "%s" % v)
    await w.rasm("ovoz_1_yozish")
    await w.bos("Enter")
    v = await w.js("await kutil(() => ovq() === 'tayyor'); const a = $q('.ovozq audio'); await kutil(() => a.duration > 0); await kutil(() => document.title[0] === 'B', 3000); window.__dur = a.duration; return [ochiqMik(), document.activeElement.textContent, document.title[0], a.duration > 1.3 && a.duration < 8, await yozuv()]")
    asl = base64.b64decode(v.pop())
    dur, ff = ogg(asl), ffmpeg(asl)
    d2 = await w.js("return __dur")
    belgi("Enter to'xtatadi: mikrofon darrov bo'shaydi, yozuvni tinglab ko'rsa bo'ladi", v == [0, "Yuborish", "B", True] and not s.ketgan, "%s" % v)
    belgi("yozuv — to'g'ri OGG/Opus: mustaqil tekshiruv, brauzer va ffmpeg uzunligini bir xil ko'radi, buzuq joyi yo'q", abs(dur - d2) < 0.03
          and (ff is None or (ff[0] == "opus" and abs(ff[2] - dur) < 0.03 and ff[3] == "")), "%.2f %.2f %s, %d bayt" % (dur, d2, ff, len(asl)))
    await w.rasm("ovoz_2_tinglash")
    await w.bos("Enter")
    v = await w.js("await kutil(() => !ovq()); await kutil(() => $h('.pufak.chiq .audio').length); return [hol(), ['.plt', '.plv'].map(k => { const e = $h('.xq').pop().querySelector('.pl ' + k); return e.title || e.textContent; }), pastda()]")
    y, x = s.ketgan[-1], oxirgisi(b, 1)
    a = y["media"][0].yuk.attributes[0]
    t = tolqin_oqi(a.waveform)
    belgi("yana Enter — yuboriladi: suhbatda ko'rinadi, javob bo'lib boradi, yarim yozilgan gap joyida qoladi", v == [["yarim gap ⟦⟧", "Yuborish", "", "matn"], ["Tinglash", "0:%02d" % round(dur)], True]
          and len(s.ketgan) == 1 and y["peer"] == P[1] and y["javob"] and x["kind"] == "voice", "%s" % v)
    belgi("tinglab ko'rilgan faylning aynan o'zi ketadi, to'lqini haqiqiy ovozga qarab chiziladi", y["media"][0].asl == asl and a.voice and a.duration == round(dur) and max(t) == 31 and min(t) < 12, "%s" % t)
    await w.bos("Ctrl+KeyA", "Delete")

    # --- to'xtatmasdan yuborish, Ctrl+D, qisqa yozuv, Esc
    v = await w.js("await yozib(900); ovb('Yuborish').click(); await kutil(() => !ovq()); await kutil(() => $h('.pufak.chiq .audio').length === 2); return hol()")
    v = [v, len(s.ketgan), s.ketgan[-1]["javob"]]
    belgi("yozilayotganda «Yuborish» bosilsa darrov ketadi", v == [[" ⟦⟧", "Yuborish", "", "matn"], 2, None], "%s" % v)
    await w.bos("Ctrl+KeyD")
    v = await w.js("await kutil(() => ovq() === 'yozilmoqda'); await kut(900); return ovq()")
    await w.bos("Ctrl+KeyD")
    v = [v, await w.js("await kutil(() => ovq() === 'tayyor'); return [ovq(), ochiqMik()]")]
    await w.bos("Ctrl+KeyD")
    await w.bos("Escape")
    v += [await w.js("await kut(50); return [ovq(), hol()[3], !!$q('.parda')]")]
    belgi("Ctrl+D yozishni boshlaydi va to'xtatadi, Esc qisqa yozuvni o'chiradi", v == ["yozilmoqda", ["tayyor", 0], [None, "matn", False]], "%s" % v)
    v = await w.js("toza(); await yozib(80); ovb(\"To'xtatish\").click(); await kutil(() => !ovq()); const a = [xabarcha(), hol()[3], ochiqMik()]; toza(); await yozib(600); tug(document.activeElement, 'Escape'); await kut(60); return [...a, ovq(), ochiqMik(), xabarcha(), $q('#sbosh b').textContent]")
    belgi("juda qisqa yozuv saqlanmaydi; yozilayotganda Esc — bekor", v == ["Juda qisqa — ovozli xabar saqlanmadi.", "matn", 0, None, 0, "", "Dilnoza Saidova"], "%s" % v)
    v = await w.js("""await yozib(300); surVaqt(8); tug(document.activeElement, 'Escape'); await kutil(savol); const a = [savol(), $q('.parda p').textContent.includes('davom etadi')]; $h('.parda button')[0].click(); await kut(300);
      a.push(ovq(), ochiqMik(), $q('.ovozv').textContent); tug(document.activeElement, 'Escape'); await kutil(savol); $h('.parda button')[1].click(); await kut(60); return [...a, ovq(), ochiqMik()]""")
    belgi("uzunroq yozuv so'ralmasdan o'chmaydi, javob berilguncha yozish davom etadi", v == [["Ovozli xabar o'chirilsinmi?", "Yo'q"], True, "yozilmoqda", 1, "0:08", None, 0] and len(s.ketgan) == 2, "%s" % v)

    await w.cdp("Emulation.setDeviceMetricsOverride", width=390, height=700, deviceScaleFactor=1, mobile=False)
    v = await w.js("await yozib(500); const r = () => $h('.ovozq > *').every(e => { const a = e.getBoundingClientRect(); return a.left >= 0 && a.right <= innerWidth && a.width > 5; }); const a = [r()]; await kut(400); ovb(\"To'xtatish\").click(); await kutil(() => ovq() === 'tayyor'); a.push(r()); ovb(\"O'chirish\").click(); return a")
    belgi("tor oynada ham sig'adi", v == [True, True], "%s" % v)


async def q_ovoz2(w, b, s):
    # --- boshqa suhbatga o'tish, ro'yxat, boshqa ishlar bilan birga
    qosh = H.qoshuvchi(b, s)
    qosh(150001, 1, "Yetkazib berish 2 kun ichida")
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Yetkazib')); $q('#matn').focus()")
    await w.ter("a")                                                             # haqiqiy tugma bosilgani: brauzer shundan keyin ovoz ochishga ruxsat beradi
    await w.bos("Backspace")
    v = await w.js("""await yozib(900); await och('Jasur'); await kutil(() => xabarcha()); await kut(200); const q = qat('Dilnoza').querySelector('.q2').textContent, a = [ochiqMik(), ovq(), xabarcha(), q];
      toza(); await och('Dilnoza'); a.push(ovq(), $q('.yoz').offsetHeight); return a""")
    belgi("boshqa suhbatga o'tilsa yozish to'xtaydi, yozilgani saqlanadi va ro'yxatda «Qoralama» bo'lib turadi", v == [0, None, "Ovoz yozish to'xtatildi. Yozilgani Dilnoza Saidova bilan suhbatda turibdi.", "Qoralama:ovozli xabar",
          "tayyor", 0], "%s" % v)
    v = await w.js("await xmenyu('Yetkazib', 'Tahrirlash'); const a = [xabarcha(), hol()[1]]; toza(); await och('Jasur'); await uzt('Assalomu', 'dilnoza'); a.push(xabarcha(), ovq(), hol()[1]); toza(); return a")
    belgi("yuborilmagan ovoz turganda tahrirlash va uzatish boshlanmaydi: avval ovoz", v == ["Avval ovozli xabarni yuboring yoki o'chiring.", "Yuborish", "Avval ovozli xabarni yuboring yoki o'chiring.", "tayyor", "Yuborish"], "%s" % v)
    await w.js("window.__belgi = 1")
    asl_v, I._oyna_versiya = I._oyna_versiya, lambda: 12345
    b._bildir({P[2]})
    v = [await w.js("await kut(1500); return window.__belgi === 1")]
    I._oyna_versiya = asl_v
    b._bildir({P[2]})
    v += await w.js("ovb('Yuborish').click(); await kutil(() => $h('.pufak.chiq .audio').length === 1); return [ovq()]")
    belgi("yuborilmagan ovoz turganda oyna o'zini qayta yuklamaydi; keyin yuborsa bo'ladi", v == [True, None] and len(s.ketgan) == 1, "%s" % v)
    v = await w.js("await xmenyu('Yetkazib', 'Tahrirlash'); await kut(60); const a = [$q('#ovozt').disabled]; tug($q('#matn'), 'd', {code: 'KeyD', ctrlKey: true}); await kut(100); a.push(ovq()); tug($q('#matn'), 'Escape'); await kut(60); return [...a, $q('#ovozt').disabled]")
    belgi("tahrirlash paytida ovoz yozish o'chiq", v == [True, None, False], "%s" % v)
    b.holat, v = "tayyor", [await w.js("await yozib(300); return ovq()")]
    b.holat = "ulanmoqda"
    b._bildir({P[1]})
    v += [await w.js("await kutil(() => $q('.yozyoq')); await kut(700); return [ovq(), ochiqMik()]")]
    b.holat = "tayyor"
    b._bildir({P[1]})
    v += [await w.js("await kutil(() => $q('#matn')); await kut(100); const a = [ovq(), $q('.yoz').offsetHeight]; await kut(300); $q('#botbosh button[title=Statistika]').click(); await kut(900); a.push(ovq(), ochiqMik()); tug(document.body, 'Escape'); await kutil(ovq); return [...a, ovq()]")]
    belgi("aloqa uzilib qaytsa yozish davom etadi; statistika ochilsa to'xtaydi, yozilgani suhbatda turadi", v == ["yozilmoqda", ["yozilmoqda", 1], ["yozilmoqda", 0, None, 0, "tayyor"]], "%s" % v)
    await w.js("ovb(\"O'chirish\").click(); await kutil(() => !ovq()); toza()")

    # --- mikrofon bilan bog'liq xatolar
    v = await w.js("""const r = []; for (const n of ['NotFoundError', 'NotAllowedError', 'NotReadableError', 'Boshqa']) { window.mikrofon = async () => { throw new DOMException('x', n); }; $q('#ovozt').click(); await kutil(xabarcha); r.push(xabarcha().split(' ').slice(0, 2).join(' '), ovq()); toza(); }
      return [...r, hol()[3]]""")
    belgi("mikrofon yo'q, ruxsat berilmagan yoki band bo'lsa — tushunarli aytiladi, yozish maydoni qaytadi", v == ["Mikrofon topilmadi", None, "Brauzer mikrofonga", None, "Mikrofon ochilmadi", None, "Ovoz yozib", None, "matn"], "%s" % v)
    v = await w.js("""let ber; window.mikrofon = () => new Promise(r => { ber = r; }); $q('#ovozt').click(); await kut(50); const a = [ovq(), ovb('Yuborish').disabled]; tug(document.body, 'Escape'); await kut(30); a.push(ovq(), hol()[3]);
      const s = new AudioContext().createMediaStreamDestination().stream; ber(s); await kut(60); a.push(s.getTracks()[0].readyState, ovq()); return a""")
    belgi("ruxsat so'ralib turganda bekor qilinsa, keyin ochilgan mikrofon darrov yopiladi", v == ["Mikrofon ochilmoqda…", True, None, "matn", "ended", None], "%s" % v)
    v = await w.js("""window.mikrofon = async () => { const c = new AudioContext(), o = c.createOscillator(), g = c.createGain(), d = c.createMediaStreamDestination(); g.gain.value = 0; o.connect(g).connect(d); o.start(); return d.stream; };
      await yozib(900); ovb('Yuborish').click(); await kutil(() => ovq() === 'tayyor'); await kut(150); const a = [xabarcha().includes('eshitilmadi'), ovq()]; toza(); ovb("O'chirish").click(); await kut(50);
      window.mikrofon = null; await yozib(900); __oqim[__oqim.length - 1].getTracks()[0].stop(); await kutil(() => ovq() === 'tayyor'); a.push(ovq(), !!(await kutil(() => $q('.ovozq audio').duration > 0.5))); ovb("O'chirish").click(); await kut(50); return [...a, ovq()]""")
    belgi("ovoz umuman eshitilmagan bo'lsa ogohlantiriladi va o'zi ketib qolmaydi; mikrofon uzilsa yozilgani saqlanadi", v == [True, "tayyor", "tayyor", True, None] and len(s.ketgan) == 1, "%s" % v)
    v = await w.js("toza(); await yozib(900); surVaqt(1900); await kutil(() => ovq() === 'tayyor'); const a = [xabarcha(), await kutil(() => $q('.ovozq audio').duration > 0.5 && $q('.ovozq audio').duration < 8)]; toza(); return a")
    belgi("30 daqiqaga yetganda yozish o'zi to'xtaydi, yozilgani saqlanadi", v == ["Yozish to'xtatildi: ovozli xabar 30 daqiqadan oshmaydi.", True], "%s" % v)

    # --- yuborishdagi xatolar
    asl_f = b.yubor_fayl

    def yiqil(*a, **k):
        raise B.Xato("Bot ulanmagan.")
    b.yubor_fayl = yiqil
    v = await w.js("ovb('Yuborish').click(); await kutil(xabarcha); await kut(50); const a = [xabarcha(), ovq(), ovb('Yuborish').disabled]; toza(); return a")
    b.yubor_fayl = asl_f
    s.xatolar = [("SendMedia", 0, errors.VoiceMessagesForbiddenError(request=None))]
    v += await w.js("ovb('Yuborish').click(); await kutil(() => $q('.yuk.xato')); const a = [ovq(), $q('.yuk b').textContent, $q('.yukh').textContent.includes('qabul qilmaydi')]; $q('.yuk .tugma').click(); await kutil(() => $h('.pufak.chiq .audio').length === 2); return [...a, !!$q('.yuk')]")
    belgi("yuborib bo'lmasa yozuv joyida qoladi; Telegram rad etsa sababi ko'rinadi va qayta urinsa bo'ladi", v == ["Bot ulanmagan.", "tayyor", False, None, "Ovozli xabar", True, False] and len(s.ketgan) == 2, "%s" % v)


async def q_media(w, b, s):
    qosh = H.qoshuvchi(b, s)
    asl_b, b._bildir = b._bildir, lambda *a: None                                  # to'ldirish payti oyna yo'q
    KUN = 86400
    for n in range(60):
        qosh(151000 + n, 1, "rasm %d" % n, out=n % 2 == 0, yosh=(60 - n) * KUN // 2 + 5 * KUN, media=rasmli(100 + n))
    vd = lambda i, **k: hujjat(i, None, "video/mp4", 5 << 20, types.DocumentAttributeVideo(duration=75, w=640, h=360, **k), thumb=i % 2 == 0)  # noqa: E731
    qosh(151060, 1, "", out=False, yosh=4 * KUN, media=vd(300))
    qosh(151061, 1, "", out=False, yosh=4 * KUN, media=vd(301))
    qosh(151062, 1, "", out=False, yosh=4 * KUN, media=vd(302, round_message=True))
    qosh(151063, 1, "Narxlar", yosh=3 * KUN, media=hujjat(400, "narxlar <b>2026</b>.xlsx", "application/vnd.ms-excel", 34567))
    qosh(151064, 1, "", out=False, yosh=3 * KUN, media=hujjat(401, "shartnoma.pdf", "application/pdf", 1 << 20))
    qosh(151065, 1, "", out=False, yosh=3 * KUN, media=hujjat(402, None, "audio/ogg", 9000, types.DocumentAttributeAudio(duration=8, voice=True)))
    qosh(151066, 1, "", yosh=2 * KUN, media=hujjat(403, "qoshiq.mp3", "audio/mpeg", 3 << 20, types.DocumentAttributeAudio(duration=200, title="Bahor", performer="Navo")))
    qosh(151067, 1, "Batafsil: https://www.example.com/narxlar/ va yana https://www.example.com/narxlar/ @kimdir", yosh=KUN, entities=[types.MessageEntityMention(83, 7)])
    qosh(151068, 1, "bu yerda ko'ring", out=False, yosh=KUN, entities=[types.MessageEntityTextUrl(0, 8, "https://kanal.uz/a%20b")])
    qosh(151069, 1, "https://t.me/kanal", yosh=KUN)
    qosh(152000, 2, "", media=hujjat(500, "faqat.zip", "application/zip", 100))
    for n in range(40):
        qosh(153000 + n, 4, "", yosh=(60 - n) * KUN, media=rasmli(700 + n))
    b._bildir = asl_b
    belgi("sahifa ochildi", await w.bor())

    # --- ochilishi: ustun, bo'limlar, kataklar; faqat ko'rinib turgani so'raladi
    n0 = s.sorov.count("GetMessages")
    v = await w.js("""await och('Dilnoza'); await kut(300); const x0 = $q('#xabarlar').clientWidth; $q('#mediat').click(); await kutil(() => $h('.mk').length); await kut(1200);
      const a = $q('#media').getBoundingClientRect(), k = $h('.mk')[0].getBoundingClientRect();
      return {tab: $h('.mtab button').map(e => e.textContent), n: $h('.mk').length, oy: $h('.moy').map(e => e.textContent), eni: Math.round(a.width), ong: Math.round(a.right), boy: Math.round(a.height), kvadrat: Math.abs(k.width - k.height) < 1 && $h('.mk').every((e, i, r) => i < 3 || e.getBoundingClientRect().top >= r[i - 3].getBoundingClientRect().bottom),
        uchta: $h('.mk').filter(e => Math.abs(e.getBoundingClientRect().top - k.top) < 2).length, suhbat: $q('#xabarlar').clientWidth < x0 && $q('#xabarlar').clientWidth > 500, rasm: $h('.mk img').length, belgi: $h('.mk').slice(0, 4).map(e => e.textContent), yoniq: $q('#mediat').className}""")
    n1 = s.sorov.count("GetMessages") - n0
    d = datetime.datetime.now()
    belgi("tugma bosilsa o'ngda ustun ochiladi: bo'limlar soni bilan, rasmlar oylarga ajratilgan", isinstance(v, dict) and v["tab"] == ["Rasm63", "Fayl2", "Ovoz2", "Havola3"] and v["n"] == 45
          and (v["eni"], v["ong"], v["boy"]) == (340, 1280, 860) and v["kvadrat"] and v["suhbat"] and len(v["oy"]) in (1, 2, 3) and v["oy"][0].endswith(str((d - datetime.timedelta(days=4)).year))
          and v["belgi"] == ["1:15", "1:15", "1:15", ""] and v["yoniq"] == "ikon yoniq", "%s" % v)
    belgi("rasmlarning kichik nusxasi faqat ko'rinib turganlariga so'raladi", isinstance(v, dict) and 15 <= v["rasm"] <= 27, "%s ta katak, yozishmaning o'zi bilan %d so'rov" % (v.get("rasm"), n1))
    await w.rasm("media_1_rasm")
    v = await w.js("""const m = $q('.mich'), e0 = $h('.mk')[3]; m.scrollTop = m.scrollHeight; await kutil(() => $h('.mk').length === 63); m.scrollTop = m.scrollHeight; await kutil(() => $h('.mk')[62].querySelector('img'), 8000); const r = $h('.mk');
      return [r.length, r[3] === e0, !!r[62].querySelector('img'), $h('.mich .royxatbosh').length]""")
    belgi("pastga surilsa eskirog'i ham yuklanadi, borlari qayta chizilmaydi", v == [63, True, True, 0], "%s" % v)

    # --- ko'rgich
    v = await w.js("""$h('.mk')[62].click(); await kut(80); const f = () => $q('.korgich .ksanoq').textContent, a = [f()]; tug(document.body, 'ArrowRight'); await kut(50); a.push(f(), $q('.korgich .kizoh').textContent); tug(document.body, 'Escape'); await kut(40);
      a.push(!!$q('.korgich'), !!$q('#media')); $q('#mediat').click(); await kut(30); $q('#mediat').click(); await kutil(() => $h('.mk').length === 45, 9000); $h('.mk')[43].click(); await kut(60); a.push(f()); tug(document.body, 'ArrowLeft'); await kutil(() => $h('.mk').length === 63);
      for (let i = 0; i < 9; i++) { tug(document.body, 'ArrowLeft'); await kut(15); } a.push(f(), $q('.korgich .kizoh').textContent); tug(document.body, 'Escape'); return a""")
    belgi("katak bosilsa ko'rgich ochiladi: ← → bilan yuriladi, hali yuklanmagan eskilari ham keladi", v == ["1 / 63", "2 / 63", "rasm 1", False, True, "20 / 63", "10 / 63", "rasm 9"], "%s" % v)

    # --- fayl, ovoz, havola bo'limlari va o'ng tugma menyusi
    v = await w.js("""const t = nom => { $h('.mtab button').find(e => e.textContent.startsWith(nom)).click(); }; t('Fayl'); await kutil(() => $h('.mf').length); const a = [$h('.mf b').map(e => e.textContent), $q('.mf .fayli').title, $q('.mf .fayli').disabled, $q('.mf .faylh').textContent.split(' · ').slice(0, 2)];
      ong($q('.mf')); await kut(30); a.push(bandlar()[0]); tug($q('.km'), 'Escape'); t('Ovoz'); await kutil(() => $h('.ma').length); a.push($h('.ma b').map(e => e.textContent), $h('.ma audio').length); return a""")
    belgi("fayl va ovozlar: nomi, hajmi, yuklab olish, joyida tinglash", isinstance(v, list) and v[:4] == [["shartnoma.pdf", "narxlar <b>2026</b>.xlsx"], "Yuklab olish", False, ["1,0 MB", "Dilnoza Saidova"]]
          and v[4] == ["Suhbatda ko'rsatish", "Uzatish…", "Faylni saqlash"] and v[5:] == [["Navo — Bahor", "Ovozli xabar"], 2], "%s" % v)
    await w.rasm("media_2_ovoz")
    v = await w.js("""$h('.mtab button')[3].click(); await kutil(() => $h('.mh').length); const a = $h('.mh').map(e => [[...e.querySelectorAll('a')].map(x => x.textContent + '=' + x.href), (e.querySelector('.mht') || {textContent: ''}).textContent.slice(0, 20)]);
      ong($h('.mh')[1]); await kut(30); const m = bandlar()[0]; band('Havoladan nusxa olish').click(); await kut(40); return [a, m, window.__nusxa]""")
    belgi("havolalar: takrorsiz, matni bilan, @nomlarsiz; nusxa olsa bo'ladi", v == [[[["t.me/kanal=https://t.me/kanal"], ""], [["kanal.uz/a b=https://kanal.uz/a%20b"], "bu yerda ko'ring"],
          [["example.com/narxlar=https://www.example.com/narxlar/"], "Batafsil: https://ww"]], ["Suhbatda ko'rsatish", "Uzatish…", "Havoladan nusxa olish"], "https://kanal.uz/a%20b"], "%s" % v)
    v = await w.js("""$h('.mtab button')[0].click(); await kutil(() => $h('.mk').length); const m = $q('.mich'); m.scrollTop = m.scrollHeight; await kutil(() => $h('.mk').length === 63); ong($h('.mk')[60]); await kut(30); band("Suhbatda ko'rsatish").click();
      await kutil(() => $q('.xq.topilgan')); return [$q('.xq.topilgan .matn').textContent, !!$q('#media')]""")
    belgi("«Suhbatda ko'rsatish» — yozishmaning o'sha joyi ochiladi, ustun joyida qoladi", v == ["rasm 2", True], "%s" % v)

    # --- yangilanib turishi
    await w.js("$q('.mich').scrollTop = 0; window.__e = $h('.mk')[0]; await kutil(() => $h('.mk')[2].querySelector('img')); window.__i = $h('.mk')[0].querySelector('img')")
    k = kelgan(151080, 1, "yangi rasm", media=rasmli(900))
    s.xabar[151080] = k.message
    await b._h_yangi(k)
    v = await w.js("await kutil(() => $h('.mk')[0] !== __e); await kut(300); return [$h('.mk')[1] === __e, !!__i && $h('.mk')[1].querySelector('img') === __i, $h('.mk').length, $q('.mtab .bls').textContent]")
    v += [len(b.baza.ochirilgan([151080]))]
    b.baza.c.commit()
    b._bildir({P[1]})
    v += await w.js("await kutil(() => $h('.mk')[0] === __e); return [$h('.mk').length, $q('.mtab .bls').textContent]")
    belgi("yangi rasm kelsa tepaga qo'shiladi, o'chirilgani ketadi, qolganlariga tegilmaydi", v == [True, True, 63, "64", 1, 63, "63"], "%s" % v)
    v = await w.js("""await och('Jasur'); await kutil(() => $h('.mf').length); const a = [$h('.mf b').map(e => e.textContent), $q('.mtab .joriy').textContent]; await och('Malika'); await kutil(() => $q('.mich .royxatbosh') && !$h('.mf').length); await kut(100);
      return [...a, $q('.mich').textContent, $h('.mtab .bls').length]""")
    belgi("boshqa suhbat ochilsa ustun unikiga almashadi: narsasi bor bo'lim ochiladi, bo'lmasa shunday deyiladi", v == [["faqat.zip"], "Fayl1", "Bu suhbatda fayl yo'q.", 0], "%s" % v)

    # --- kelib ulgurmagan rasmlar: ro'yxat yopilsa ham, tez surib o'tilsa ham so'rovi bekor bo'ladi
    await w.js("$q('#mediat').click(); await och('Sardor')")
    n0 = -1
    while n0 != s.sorov.count("GetMessages"):                                      # yozishmaning o'zidagi rasmlar kelib bo'lsin
        n0 = s.sorov.count("GetMessages")
        await asyncio.sleep(0.8)
    tez, H.tg.ORALIQ = H.tg.ORALIQ, 0.25                                            # haqiqiydagidek: sekundiga 4 ta so'rov
    v = await w.js("$q('#mediat').click(); await kutil(() => $h('.mk img').length > 8); const f = () => $h('.mk').map((e, i) => (e.querySelector('img') ? i : -1)).filter(i => i >= 0), a = f(), m = $q('.mich'); m.scrollTop = m.scrollHeight; await kut(900); const c = f().filter(i => !a.includes(i)); $q('#mediat').click(); return [a.length, c, $h('.mk').length]")
    n1 = s.sorov.count("GetMessages") - n0
    await asyncio.sleep(3)
    n2 = s.sorov.count("GetMessages") - n0
    H.tg.ORALIQ = tez
    belgi("ro'yxat yopilsa yoki surib o'tilsa, kelib ulgurmagan rasmlar so'ralmaydi", isinstance(v, list) and v[0] >= 9 and max(v[1] or [0]) >= 15 and sum(i < 15 for i in v[1]) < 3 and v[2] == 0 and n2 - n1 <= 3, "%s: yopilguncha %d, keyin yana %d" % (v, n1, n2 - n1))

    # --- klaviatura va boshqa oynalar
    v = await w.js("await och('Dilnoza'); $q('#mediat').click(); await kutil(() => $h('.mk').length); $h('.mtab button')[1].click(); await kutil(() => $h('.mf').length); await xmenyu(xab('kanal') || $h('.xq').pop(), 'Javob berish'); return [hol()[3], !!$q('#media')]")
    q = []
    for _ in range(3):
        await w.bos("Escape")
        q.append(await w.js("await kut(40); return [!$q('#javobq') || $q('#javobq').hidden, !!$q('#media'), !!$q('#matn')]"))
    belgi("Esc navbat bilan: javobni bekor qiladi, ustunni yopadi, suhbatni yopadi", v == ["matn", True] and q == [[True, True, True], [True, False, True], [True, False, False]], "%s %s" % (v, q))
    await w.js("await och('Dilnoza'); $q('#matn').focus()")
    await w.bos("Ctrl+KeyG")
    v = [await w.js("await kutil(() => $h('.mich > *').length > 1); return [!!$q('#media'), document.activeElement.id]")]
    await w.bos("Ctrl+KeyG")
    v += [await w.js("return !!$q('#media')")]
    v += [await w.js("$q('#mediat').click(); await kutil(() => $h('.mk').length); $q('#botbosh button[title=Statistika]').click(); await kut(100); return [!!$q('#media'), $q('#ilova').classList.contains('uch')]")]
    belgi("Ctrl+G ochadi va yopadi, yozish maydonidan chiqmaydi; statistika ochilsa yopiladi", v == [[True, "matn"], False, [False, False]], "%s" % v)

    # --- tor oyna, aloqa uzilishi
    await w.cdp("Emulation.setDeviceMetricsOverride", width=900, height=700, deviceScaleFactor=1, mobile=False)
    v = await w.js("""await och('Dilnoza'); const x0 = $q('#xabarlar').clientWidth; $q('#mediat').click(); await kutil(() => $h('.mk').length); const r = $q('#media').getBoundingClientRect(), a = [r.width, r.right, $q('#xabarlar').clientWidth === x0];
      $q('#matn').focus(); tug($q('#matn'), 'Escape'); await kut(40); a.push(!!$q('#media'), !!$q('#matn')); $q('#mediat').click(); await kutil(() => $h('.mk').length); ong($h('.mk')[20]); await kut(30); band("Suhbatda ko'rsatish").click(); await kutil(() => $q('.xq.topilgan')); return [...a, !!$q('#media')]""")
    await w.cdp("Emulation.setDeviceMetricsOverride", width=1280, height=860, deviceScaleFactor=1, mobile=False)
    belgi("tor oynada suhbat ustida ochiladi va xabarga o'tilganda o'zi yopiladi", v == [350, 900, True, False, True, False], "%s" % v)
    await w.js("await och('Dilnoza'); $q('#mediat').click(); await kutil(() => $h('.mk img').length)")
    b.holat = "ulanmoqda"
    b._bildir({P[2]})
    v = [await w.js("await kutil(() => $h('.mk').length && !$h('.mk img').length && $h('.mk')[0].disabled); return [$h('.mk').length, $h('.mk')[0].disabled]")]
    b.holat = "tayyor"
    b._bildir({P[2]})
    v += [await w.js("return [!!(await kutil(() => $h('.mk img').length > 5 && !$h('.mk')[0].disabled)), $h('.mk')[0].disabled]")]
    belgi("bot uzilganda rasmlar so'ralmaydi, ulangach o'zi yuklanadi", v == [[45, True], [True, False]], "%s" % v)


async def main():
    os.makedirs(S.PAPKA)
    H.Telegram, H_asl = Telegram, H.Telegram
    b, s = H.yangi_bot()
    H.Telegram = H_asl
    if S.QISM == "ichki":
        await uzatish_ichki(b, s)
        await ovoz_ichki(b, s)
        media_ichki(b, s)
        nomlar_sinovi()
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
        for y in (F.YORDAM, T.YORDAM, H.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await {"uzat": q_uzat, "ovoz": q_ovoz, "ovoz2": q_ovoz2, "media": q_media}[S.QISM](w, b, s)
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
