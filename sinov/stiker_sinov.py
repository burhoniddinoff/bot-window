# -*- coding: utf-8 -*-
"""Stiker yuborish: to'plamni havolasi bilan qo'shish, tarkibini ko'rish, rasmlarini keshlash, yuborish, ro'yxatdan olib tashlash —
ichki qism, API va sahifa (ko'rinmas Edge).
SOXTA Telegram va sun'iy ma'lumot bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar bormaydi, almashish buferiga tegmaydi.
Ishlatish: python stiker_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|sahifa]"""
import asyncio
import base64
import copy
import datetime
import io
import json
import os
import sys

import aiohttp
from aiohttp import web
from telethon import errors, types

import belgi_sinov as S
import fayl_sinov as F                                         # sahifa yordamchilari
import tahrir_sinov as H                                       # xabarlarni yodda tutadigan soxta Telegram
import tugma_sinov as T                                        # haqiqiy klaviatura bosishlari
import uzat_sinov as U
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "sahifa")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 9023 + _N, 9399 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
UTC = datetime.timezone.utc
KICHIK_WEBP = base64.b64decode("UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==")      # 1x1 nuqta: rasm kutubxonasi bo'lmasa shu ishlatiladi
EMOJI = ["😀", "😂", "😍", "😎", "🤔", "😴", "🥳", "😡", "👍", "🙏", "🔥", "❤️", "🎬", "🍿", "⭐", "✅"]


def stiker_rasmi(n, olcham=128):
    """Sinov stikerining rasmi (WEBP). Pillow bo'lsa — rangli doira ichida raqam, bo'lmasa — bitta nuqta."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return KICHIK_WEBP
    rang = [(15, 118, 110), (232, 98, 42), (99, 102, 241), (202, 138, 4), (190, 24, 93), (22, 163, 74)][n % 6]
    im = Image.new("RGBA", (olcham, olcham), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((6, 6, olcham - 6, olcham - 6), fill=rang + (255,))
    d.ellipse((olcham * 0.28, olcham * 0.32, olcham * 0.42, olcham * 0.46), fill=(255, 255, 255, 255))
    d.ellipse((olcham * 0.58, olcham * 0.32, olcham * 0.72, olcham * 0.46), fill=(255, 255, 255, 255))
    d.arc((olcham * 0.28, olcham * 0.38, olcham * 0.72, olcham * 0.78), 20 + n * 7 % 40, 160 - n * 7 % 40, fill=(255, 255, 255, 255), width=max(3, olcham // 26))
    b = io.BytesIO()
    im.save(b, "WEBP", lossless=True)
    return b.getvalue()


class Telegram(H.Telegram):
    """Stiker to'plamlarini biladi: tarkibini beradi, rasmini yuklatadi, stikerni yuboradi. Fayl havolalari «avlod» bilan:
    avlod oshsa, eski havola bilan kelgan so'rov rad etiladi (haqiqiysida ham havolalar eskiradi)."""

    def __init__(self):
        super().__init__()
        self.toplam, self.hujjat, self.avlod, self.yuklandi, self.did = {}, {}, 1, [], 880000

    def toplam_qosh(self, nom, sarlavha, soni, sid, emoji=False, turlar=()):
        """turlar — {tartib raqami: "anim" | "video" | "kontur"} (qolgani oddiy rasm; kontur — kichik rastr ko'rinishi yo'q)."""
        tp, docs = types.InputStickerSetID(id=sid, access_hash=sid * 3), []
        for i in range(soni):
            self.did += 1
            tur = dict(turlar).get(i, "rasm")
            mime = {"anim": "application/x-tgsticker", "video": "video/webm"}.get(tur, "image/webp")
            at = [types.DocumentAttributeSticker(alt=EMOJI[i % len(EMOJI)], stickerset=tp), types.DocumentAttributeFilename("sticker" + {"anim": ".tgs", "video": ".webm"}.get(tur, ".webp"))]
            at.append(types.DocumentAttributeVideo(duration=2.5, w=512, h=512) if tur == "video" else types.DocumentAttributeImageSize(w=512, h=512))
            thumbs = [types.PhotoPathSize(type="j", bytes=b"\x01\x02")] + ([] if tur == "kontur" else [types.PhotoSize(type="m", w=128, h=128, size=900)])
            d = types.Document(id=self.did, access_hash=self.did * 7, file_reference=b"", date=datetime.datetime.now(UTC), mime_type=mime,
                               size=9000 + i, dc_id=2, attributes=at, thumbs=thumbs)
            d.tartib = i
            docs.append(d)
            self.hujjat[d.id] = d
        self.toplam[nom.lower()] = {"set": types.StickerSet(id=sid, access_hash=sid * 3, title=sarlavha, short_name=nom, count=soni, hash=1, emojis=emoji or None), "docs": docs}

    def _havola(self):
        return b"avlod%d" % self.avlod

    def toplam_ol(self, req):
        t = req.stickerset
        if isinstance(t, types.InputStickerSetShortName):
            q = self.toplam.get(t.short_name.lower())
        elif isinstance(t, types.InputStickerSetID):
            q = next((x for x in self.toplam.values() if x["set"].id == t.id and x["set"].access_hash == t.access_hash), None)
        else:
            q = None
        if q is None:
            raise errors.StickersetInvalidError(request=req)
        docs = []
        for d in q["docs"]:
            d = copy.copy(d)
            d.file_reference = self._havola()
            docs.append(d)
        return types.messages.StickerSet(set=copy.copy(q["set"]), packs=[], keywords=[], documents=docs)

    async def download_media(self, m, file=None, thumb=None, progress_callback=None):
        if not isinstance(m, types.Document) or m.id not in self.hujjat:
            return await super().download_media(m, file, thumb)
        await asyncio.sleep(0.002)
        if m.file_reference != self._havola():
            raise errors.FileReferenceExpiredError(request=None)
        self.yuklandi.append((m.id, thumb))
        asl = self.hujjat[m.id]
        if thumb is None and asl.mime_type == "video/webm":
            return b"\x1a\x45\xdf\xa3" + b"\0" * 60
        if thumb is None and asl.mime_type == "application/x-tgsticker":
            return b"\x1f\x8b\x08" + b"\0" * 60
        return stiker_rasmi(asl.tartib, 128 if thumb is not None else 256)

    def media_qil(self, m):
        if isinstance(m, types.InputMediaDocument) and m.id.id in self.hujjat:
            d = self.hujjat[m.id.id]
            if m.id.access_hash != d.access_hash:
                raise errors.MediaEmptyError(request=None)
            if m.id.file_reference != self._havola():
                raise errors.FileReferenceExpiredError(request=None)
            d = copy.copy(d)
            d.file_reference = self._havola()
            return types.MessageMediaDocument(document=d)
        return super().media_qil(m)

    def yubor(self, req, q, matnlar, ridlar):
        oldin = self.keyingi
        try:
            return super().yubor(req, q, matnlar, ridlar)
        finally:
            if self.keyingi > oldin and isinstance(q[0], types.InputMediaDocument) and q[0].id.id in self.hujjat:      # Telegram'da ham turadi
                self.xabar[self.keyingi] = types.Message(id=self.keyingi, peer_id=types.PeerUser(req.peer.user_id), out=True, message="",
                                                         media=copy.copy(self.ketgan[-1]["media"][0]), date=datetime.datetime.now(UTC))

    async def __call__(self, req):
        if type(req).__name__ == "GetStickerSetRequest":
            self.sorov.append("GetStickerSet")
            bytes(req)
            await asyncio.sleep(0.001)
            if self.xatolar and self.xatolar[0][0] == "GetStickerSet":
                raise self.xatolar.pop(0)[-1]
            return self.toplam_ol(req)
        return await super().__call__(req)


def qator(b, mid):
    r = b.baza.c.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    return None if r is None else dict(r, info=B._j(r["info"]))


async def xato_a(kutilgan):
    try:
        await kutilgan
    except B.Xato as e:
        return str(e)
    return None


def xato_s(fn, *a):
    try:
        fn(*a)
    except B.Xato as e:
        return str(e)
    return None


def kesh_fayl(b, nom):
    return [f for f in os.listdir(os.path.join(S.PAPKA, "fayl", str(BOT))) if f.startswith(nom)] if os.path.isdir(os.path.join(S.PAPKA, "fayl", str(BOT))) else []


def toplamlar_qur(s):
    s.toplam_qosh("Hayvonlar", "Hayvonlar olami", 14, 5001, turlar={3: "anim", 5: "video", 7: "kontur"})
    s.toplam_qosh("KinoFan", "Kino ishqibozlari <b>", 30, 5002)
    s.toplam_qosh("EmojiPack", "Maxsus emoji", 5, 5003, emoji=True)
    s.toplam_qosh("Bosh", "Bo'sh to'plam", 0, 5004)


# ================================================================ 1. ichki qism
async def ichki_sinov(b, s):
    toplamlar_qur(s)
    nom = b._stiker_nomi
    yaxshi = [nom(x) for x in ("https://t.me/addstickers/Hayvonlar", "t.me/addstickers/Hayvonlar/", "  http://telegram.me/addstickers/Hayvonlar?x=1 ", "tg://addstickers?set=Hayvonlar",
                               "https://www.t.me/addstickers/Hayvonlar#a", "Hayvonlar")]
    yomon = [xato_s(nom, x) for x in ("", "https://t.me/Hayvonlar", "t.me/addstickers/", "9lar", "ikki so'z", "a" * 65, "https://evil.example/addstickers/Hayvonlar", None, "t.me/addstickers/a/b")]
    belgi("to'plam havolasi: t.me/addstickers/…, tg://addstickers?set=… va qisqa nomning o'zi tushuniladi; boshqa narsa tushunarli xato bilan rad etiladi",
          yaxshi == ["Hayvonlar"] * 6 and all(x and "havolasi noto'g'ri" in x for x in yomon), "%s %s" % (yaxshi, yomon))

    n0 = len(s.sorov)
    r1 = await b.stiker_qosh("https://t.me/addstickers/hayvonlar")
    belgi("to'plam qo'shiladi: bitta so'rov, ro'yxatda haqiqiy nomi, sarlavhasi va stikerlar soni bilan turadi",
          r1 == "Hayvonlar" and s.sorov[n0:] == ["GetStickerSet"] and b.stiker_toplamlar() == [{"nom": "Hayvonlar", "sarlavha": "Hayvonlar olami", "soni": 14}], "%s %s %s" % (r1, s.sorov[n0:], b.stiker_toplamlar()))
    await b.stiker_qosh("KinoFan")
    await b.stiker_qosh("HAYVONLAR")
    belgi("yana qo'shilsa takrorlanmaydi — ro'yxat boshiga o'tadi; ro'yxat bazada saqlanadi (ilova qayta ochilganda ham turadi)",
          [t["nom"] for t in b.stiker_toplamlar()] == ["Hayvonlar", "KinoFan"] and json.loads(b.baza.meta("stiker")) == [["Hayvonlar", "Hayvonlar olami", 14], ["KinoFan", "Kino ishqibozlari <b>", 30]],
          "%s" % b.baza.meta("stiker"))
    xt = [await xato_a(b.stiker_qosh("Yoqtoplam")), await xato_a(b.stiker_qosh("EmojiPack")), await xato_a(b.stiker_qosh("Bosh"))]
    s.xatolar.append(("GetStickerSet", errors.FloodWaitError(request=None, capture=23)))
    xt += [await xato_a(b.stiker_qosh("KinoFan")), await xato_a(b.stiker_toplam("Yoqtoplam")), xato_s(b.stiker_ochir, "Yoqtoplam")]
    belgi("yo'q to'plam, maxsus emoji to'plami, bo'sh to'plam va Telegram kutish so'ragani — tushunarli xato; ro'yxat o'zgarmaydi",
          xt[0] and "topilmadi" in xt[0] and xt[1] and "emoji" in xt[1] and xt[2] == "Bu to'plam bo'sh." and xt[3] and "23" in xt[3] and xt[4] == xt[5] == "Bu to'plam ro'yxatda yo'q."
          and [t["nom"] for t in b.stiker_toplamlar()] == ["Hayvonlar", "KinoFan"], "%s" % xt)

    n1 = len(s.sorov)
    t = await b.stiker_toplam("hayvonlar")
    st = t["stikerlar"]
    belgi("to'plam tarkibi xotiradan beriladi (qayta so'ralmaydi): stikerlar tartibi, emojisi, turi (oddiy, jonli, video) va rasmi bor-yo'qligi",
          s.sorov[n1:] == [] and t["nom"] == "Hayvonlar" and t["sarlavha"] == "Hayvonlar olami" and len(st) == 14 and [x["emoji"] for x in st[:3]] == EMOJI[:3]
          and [x["tur"] for x in st[:8]] == ["rasm", "rasm", "rasm", "anim", "rasm", "video", "rasm", "rasm"] and all(isinstance(x["id"], str) and x["id"].isdigit() for x in st)
          and st[0]["w"] == st[5]["w"] == 512 and all(x["rasm"] == 1 for x in st), "%s" % st[:8])
    id0, anim, video, kontur = int(st[0]["id"]), int(st[3]["id"]), int(st[5]["id"]), int(st[7]["id"])

    # --- rasmlar
    n2 = len(s.yuklandi)
    y1, m1 = await b.stiker_rasm("Hayvonlar", id0)
    y2, m2 = await b.stiker_rasm("Hayvonlar", id0)
    k1 = b.kesh()
    belgi("stikerning kichik rasmi bir marta yuklanadi va fayllar keshiga tushadi; ikkinchi safar keshdan beriladi",
          y1 == y2 and os.path.basename(y1) == "st%d_k.webp" % id0 and m1 == m2 == "image/webp" and s.yuklandi[n2:] == [(id0, -1)] and k1["n"] >= 1
          and open(y1, "rb").read(4) == b"RIFF", "%s %s %s %s" % (y1, m1, s.yuklandi[n2:], k1))
    y3, m3 = await b.stiker_rasm("Hayvonlar", id0, True)
    y4, m4 = await b.stiker_rasm("Hayvonlar", video, True)
    y5, m5 = await b.stiker_rasm("Hayvonlar", kontur)
    xt = [await xato_a(b.stiker_rasm("Hayvonlar", anim, True)), await xato_a(b.stiker_rasm("Hayvonlar", 1)), await xato_a(b.stiker_rasm("Yoq", id0))]
    belgi("stikerning o'zi ham olinadi (oddiy — rasm, video stiker — video); kichik ko'rinishi yo'q oddiy stikerda o'zi beriladi; jonli stikerning o'zi va yo'q stiker — xato",
          os.path.basename(y3) == "st%d.webp" % id0 and m3 == "image/webp" and os.path.basename(y4) == "st%d.webm" % video and m4 == "video/webm"
          and os.path.basename(y5) == "st%d_k.webp" % kontur and s.yuklandi[-1] == (kontur, None) and xt[0] == "Bu stikerning ko'rinishi yo'q." and xt[1] and "topilmadi" in xt[1]
          and xt[2] == "Bu to'plam ro'yxatda yo'q.", "%s %s %s %s %s" % (y3, y4, y5, s.yuklandi[-1], xt))
    s.avlod += 1                                                  # fayl havolalari eskirdi
    n3, n4 = len(s.sorov), len(s.yuklandi)
    id1 = int(st[1]["id"])
    y6, m6 = await b.stiker_rasm("Hayvonlar", id1)
    belgi("fayl havolasi eskirgan bo'lsa — to'plam bir marta yangilanib, rasm baribir olinadi", s.sorov[n3:] == ["GetStickerSet"] and s.yuklandi[n4:] == [(id1, -1)] and m6 == "image/webp",
          "%s %s" % (s.sorov[n3:], s.yuklandi[n4:]))
    birga = await asyncio.gather(*(b.stiker_rasm("Hayvonlar", int(x["id"])) for x in st[8:14]), b.stiker_rasm("Hayvonlar", int(st[8]["id"])))
    belgi("bir vaqtda so'ralgan rasmlar ham to'g'ri olinadi, bitta stiker ikki marta yuklanmaydi", len({y for y, _ in birga}) == 6 and len(s.yuklandi) == n4 + 7, "%d ta yuklash" % (len(s.yuklandi) - n4))

    # --- yuborish
    n5, r0 = len(s.ketgan), b.rev
    mid = await b.stiker_yubor(P[1], "hayvonlar", id0)
    x, k = qator(b, mid), s.ketgan[-1]
    belgi("stiker yuboriladi: Telegram'ga to'plamdagi hujjatning o'zi ketadi (fayl qayta yuklanmaydi), matnsiz",
          len(s.ketgan) == n5 + 1 and k["peer"] == P[1] and k["matn"] == [""] and k["media"][0].document.id == id0 and k["javob"] is None and isinstance(mid, int), "%s" % k)
    belgi("yuborilgan stiker bazada: emojisi, o'lchami, to'plami va «rasmi bor» belgisi bilan",
          x and x["kind"] == "sticker" and x["out"] == 1 and x["info"]["emoji"] == EMOJI[0] and x["info"]["tp"] == ["5001", "15003"] and x["info"]["w"] == 512 and x["info"].get("thumb") == 1
          and x["info"]["mime"] == "image/webp" and b.rev > r0, "%s" % (x and x["info"]))
    n6 = len(s.sorov)
    yf, mf, _ = await b.fayl(mid, True)
    belgi("yuborilgan stikerning rasmi yozishmada darrov bor: oynada ko'rilgani ishlatiladi, Telegram'dan qayta so'ralmaydi",
          s.sorov[n6:] == [] and os.path.basename(yf) == "%d_k.webp" % mid and mf == "image/webp" and os.path.samefile(yf, y1), "%s %s %s" % (s.sorov[n6:], yf, mf))
    mid2 = await b.stiker_yubor(P[1], "Hayvonlar", kontur, javob=mid)
    x2 = qator(b, mid2)
    belgi("javob tariqasida ham yuboriladi; kichik ko'rinishi yo'q stikerda «rasmi bor» belgisi qo'yilmaydi (yozishmada emojisi ko'rinadi)",
          s.ketgan[-1]["javob"] == mid and x2["reply_to"] == mid and "thumb" not in x2["info"], "%s" % (x2 and x2["info"]))
    s.avlod += 1
    n7, n8 = len(s.sorov), len(s.ketgan)
    mid3 = await b.stiker_yubor(P[2], "Hayvonlar", id1)
    belgi("yuborishda fayl havolasi eskirgan bo'lsa — to'plam yangilanib, stiker bir marta ketadi",
          s.sorov[n7:].count("GetStickerSet") == 1 and s.sorov[n7] == s.sorov[-1] == "SendMedia" and len(s.ketgan) == n8 + 1 and isinstance(mid3, int), "%s %d" % (s.sorov[n7:], len(s.ketgan) - n8))
    s.javobsiz, n9 = 1, len(s.ketgan)
    x1 = await xato_a(b.stiker_yubor(P[3], "Hayvonlar", id0))
    q2 = await b.stiker_yubor(P[3], "Hayvonlar", id0)
    q3 = await b.stiker_yubor(P[3], "Hayvonlar", id0)
    belgi("javobi yo'lda yo'qolsa: qayta urinishda o'sha stiker ikkinchi marta bormaydi; keyingisi yangi xabar bo'lib ketadi",
          x1 == "Aloqa uzildi — stiker yuborilmadi." and q2 is None and isinstance(q3, int) and len(s.ketgan) == n9 + 2, "%s %s %s %d" % (x1, q2, q3, len(s.ketgan) - n9))
    s.blok.add(P[6])
    n10 = len(s.sorov)
    xt = [await xato_a(b.stiker_yubor(P[6], "Hayvonlar", id0)), await xato_a(b.stiker_yubor(P[1], "Hayvonlar", 12345)), await xato_a(b.stiker_yubor(P[1], "Yoq", id0))]
    s.xatolar.append(("SendMedia", 0, errors.MediaEmptyError(request=None)))
    xt.append(await xato_a(b.stiker_yubor(P[1], "Hayvonlar", id0)))
    b.holat = "uzilgan"
    xt.append(await xato_a(b.stiker_yubor(P[1], "Hayvonlar", id0)))
    b.holat = "tayyor"
    belgi("yuborilmasa sababi aytiladi: bloklagan, yo'q stiker, ro'yxatda yo'q to'plam, Telegram qabul qilmagani, bot ulanmagani",
          xt[0] and "bloklagan" in xt[0] and xt[1] and "topilmadi" in xt[1] and xt[2] == "Bu to'plam ro'yxatda yo'q." and xt[3] and "qabul qilmadi" in xt[3] and xt[4]
          and not b._md_rid, "%s %s" % (xt, list(b._md_rid)))

    # --- kelgan stikerdan to'plamni qo'shish
    kino = s.toplam["kinofan"]["docs"][2]
    d = copy.copy(kino)
    d.file_reference = b"x"
    await b._h_yangi(kelgan(150401, 4, "", media=types.MessageMediaDocument(document=d)))
    await b._h_yangi(kelgan(150402, 4, "", media=types.MessageMediaDocument(document=types.Document(
        id=1, access_hash=1, file_reference=b"", date=datetime.datetime.now(UTC), mime_type="image/webp", size=10, dc_id=2,
        attributes=[types.DocumentAttributeSticker(alt="🙂", stickerset=types.InputStickerSetEmpty())], thumbs=[types.PhotoPathSize(type="j", bytes=b"\x01")]))))
    b.stiker_ochir("kinofan")
    a1 = [t["nom"] for t in b.stiker_toplamlar()]
    r2 = await b.stiker_qosh(xabar=150401)
    xt = [await xato_a(b.stiker_qosh(xabar=150402)), await xato_a(b.stiker_qosh(xabar=mid + 99999)), await xato_a(b.stiker_qosh(xabar=150201))]
    belgi("to'plamni ro'yxatdan olib tashlash; kelgan stiker xabaridan to'plamini qo'shish (to'plamsiz stikerda — xato)",
          a1 == ["Hayvonlar"] and r2 == "KinoFan" and [t["nom"] for t in b.stiker_toplamlar()] == ["KinoFan", "Hayvonlar"] and qator(b, 150401)["info"]["tp"] == ["5002", "15006"]
          and "tp" not in qator(b, 150402)["info"] and "thumb" not in qator(b, 150402)["info"] and all(x == "Bu stikerning to'plami noma'lum." for x in xt), "%s %s %s" % (a1, r2, xt))

    # --- chegara, kesh, qayta ochish
    for i in range(tg.STIKER_TOPLAM + 2):
        s.toplam_qosh("Toplam%d" % i, "To'plam %d" % i, 1, 6000 + i)
    kod = [await xato_a(b.stiker_qosh("Toplam%d" % i)) for i in range(tg.STIKER_TOPLAM)]
    belgi("ko'pi bilan %d ta to'plam saqlanadi: ortig'i tushunarli xabar bilan rad etiladi" % tg.STIKER_TOPLAM,
          kod[:tg.STIKER_TOPLAM - 2] == [None] * (tg.STIKER_TOPLAM - 2) and all(x and "avval keraksizini" in x for x in kod[tg.STIKER_TOPLAM - 2:]) and len(b.stiker_toplamlar()) == tg.STIKER_TOPLAM, "%s" % kod[-3:])
    k2 = b.kesh()
    nk, _ = b.kesh_tozala(0)
    n11 = len(s.yuklandi)
    y7, _ = await b.stiker_rasm("Hayvonlar", id0)
    belgi("stiker rasmlari umumiy fayl keshida: «Yuklangan rasm va fayllar» hisobiga kiradi, tozalansa keyin qayta yuklanadi",
          k2["n"] >= 10 and nk == k2["n"] and not kesh_fayl(b, "st%d_k" % id1) and os.path.exists(y7) and s.yuklandi[n11:] == [(id0, -1)], "%s %d %s" % (k2, nk, s.yuklandi[n11:]))
    b2 = tg.Bot(S.PAPKA, BOT, (1, "x"))
    b2._baza_och() if b2.baza is None else None
    belgi("ilova qayta ochilganda to'plamlar ro'yxati joyida", [t["nom"] for t in b2.stiker_toplamlar()][-2:] == ["KinoFan", "Hayvonlar"] and len(b2.stiker_toplamlar()) == tg.STIKER_TOPLAM)
    b2.baza.yop() if hasattr(b2.baza, "yop") else b2.baza.c.close()
    for t in b.stiker_toplamlar():
        if t["nom"].startswith("Toplam"):
            b.stiker_ochir(t["nom"])
    t0 = b._stiker["hayvonlar"]["vaqt"]
    b._stiker["hayvonlar"]["vaqt"] = t0 - tg.STIKER_YANGI - 1
    n12 = len(s.sorov)
    await b.stiker_toplam("Hayvonlar")
    await b.stiker_toplam("Hayvonlar")
    belgi("to'plam tarkibi vaqti-vaqti bilan (soatda bir) yangilanadi, har ochishda emas", s.sorov[n12:] == ["GetStickerSet"], "%s" % s.sorov[n12:])
    return id0


async def api_sinovi(b, s, id0):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None):
            async with (h.get(ASOS + yol) if body is None else h.post(ASOS + yol, json=body)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)

        k1, d1 = await J("/api/stiker?bot=%d" % BOT)
        k2, d2 = await J("/api/stiker?bot=%d&toplam=Hayvonlar" % BOT)
        belgi("API: to'plamlar ro'yxati va to'plam tarkibi", k1 == 200 and [t["nom"] for t in d1["toplamlar"]] == ["KinoFan", "Hayvonlar"] and k2 == 200 and len(d2["stikerlar"]) == 14
              and d2["stikerlar"][0]["id"] == str(id0), "%s %s %s" % (k1, d1, k2))
        s.toplam_qosh("Yangi", "Yangi to'plam", 3, 5010)
        k3, d3 = await J("/api/stiker", {"bot": BOT, "amal": "qosh", "nom": "t.me/addstickers/Yangi"})
        k4, d4 = await J("/api/stiker", {"bot": BOT, "amal": "ochir", "nom": "Yangi"})
        n = len(s.ketgan)
        k5, d5 = await J("/api/stiker", {"bot": BOT, "amal": "yubor", "peer": P[7], "toplam": "Hayvonlar", "id": str(id0)})
        belgi("API: to'plam qo'shish, olib tashlash va stiker yuborish", k3 == 200 and d3["nom"] == "Yangi" and d3["toplamlar"][0]["nom"] == "Yangi" and k4 == 200
              and [t["nom"] for t in d4["toplamlar"]] == ["KinoFan", "Hayvonlar"] and k5 == 200 and isinstance(d5["id"], int) and len(s.ketgan) == n + 1 and qator(b, d5["id"])["kind"] == "sticker",
              "%s %s %s %s %s" % (k3, d3.get("nom"), k4, k5, d5))
        asos = {"bot": BOT, "amal": "yubor", "peer": P[7], "toplam": "Hayvonlar", "id": str(id0)}
        yomon = [dict(asos, id=id0), dict(asos, id="-5"), dict(asos, id="1e3"), dict(asos, id="٣"), dict(asos, toplam=5), dict(asos, javob="x"), dict(asos, amal="boshqa"), {"bot": BOT},
                 {"bot": BOT, "amal": "qosh"}, {"bot": BOT, "amal": "qosh", "nom": 5}, {"bot": BOT, "amal": "qosh", "xabar": "1"}, {"bot": BOT, "amal": "ochir"}, {k: v for k, v in asos.items() if k != "peer"}]
        n1 = len(s.ketgan)
        kod = [(await J("/api/stiker", d))[0] for d in yomon]
        k6, d6 = await J("/api/stiker", {"bot": BOT, "amal": "qosh", "nom": "https://t.me/addstickers/"})
        k7, _ = await J("/api/stiker?bot=5")
        k8, d8 = await J("/api/stiker?bot=%d&toplam=Yoq" % BOT)
        belgi("API: noto'g'ri so'rovlar rad etiladi, hech narsa ketmaydi; tushunarli xatolar matni bilan",
              kod == [400] * len(yomon) and len(s.ketgan) == n1 and k6 == 400 and "havolasi noto'g'ri" in d6.get("xato", "") and k7 == 404 and k8 == 400 and "ro'yxatda yo'q" in d8.get("xato", ""),
              "%s %s %s %s %s" % (kod, k6, d6, k7, k8))
    async with aiohttp.ClientSession() as h2:                    # <img> shunday so'raydi: maxsus sarlavhasiz
        async def R(yol):
            async with h2.get(ASOS + yol) as r:
                return r.status, dict(r.headers), await r.read()
        k1, h1, t1 = await R("/api/stiker_rasm?bot=%d&toplam=Hayvonlar&id=%d" % (BOT, id0))
        k2, h2_, t2 = await R("/api/stiker_rasm?bot=%d&toplam=Hayvonlar&id=%d&katta=1" % (BOT, id0))
        kod = [(await R(y))[0] for y in ("/api/stiker_rasm?bot=%d&toplam=Hayvonlar&id=abc" % BOT, "/api/stiker_rasm?bot=%d&toplam=Hayvonlar&id=1" % BOT, "/api/stiker_rasm?bot=%d&toplam=Yoq&id=%d" % (BOT, id0),
                                             "/api/stiker_rasm?bot=%d&id=%d" % (BOT, id0), "/api/stiker_rasm?bot=5&toplam=Hayvonlar&id=%d" % id0, "/api/stiker_rasm?bot=%d&toplam=Hayvonlar&id=-1" % BOT)]
        async with h2.get(ASOS + "/api/stiker?bot=%d" % BOT) as r:
            k3 = r.status
        belgi("API: stiker rasmi <img> uchun beriladi (rasm turi bilan, ichida kod ishlamaydigan qilib); noto'g'ri raqam va yo'q stiker — xato; ro'yxat esa faqat ilova sahifasiga",
              k1 == k2 == 200 and h1["Content-Type"] == "image/webp" and "sandbox" in h1["Content-Security-Policy"] and t1[:4] == b"RIFF" and t2[:4] == b"RIFF" and len(t2) >= len(t1)
              and kod == [400, 400, 400, 400, 404, 400] and k3 in (401, 403), "%s %s %s %s" % (k1, h1.get("Content-Type"), kod, k3))


# ================================================================ 2. sahifa
YORDAM = """
  window.stoyna = () => { const p = $q('#stq'); if (!p) return null;
    return {s: p.querySelector('h3').textContent, kim: p.querySelector('p').textContent, tab: $h('#sttab button').map(b => (b.classList.contains('joriy') ? '*' : '') + b.textContent),
      qosh: $q('#stqq').hidden ? null : $q('#sthav').value, panja: $h('#stpanja .stk').length, bosh: ($q('#stpanja .stbosh') || {}).textContent || '',
      tanl: $h('#stpanja .stk').findIndex(b => b.classList.contains('tanlangan')), xato: $q('#stx').hidden ? '' : $q('#stx').textContent,
      yub: $q('#styub').textContent + ($q('#styub').disabled ? '-' : ''), olib: !$q('#stolib').hidden, fok: document.activeElement.id || document.activeElement.className || document.activeElement.tagName}; };
  window.stk = n => $h('#stpanja .stk')[n];
  window.strasm = () => $h('#stpanja .stk').map(b => { const i = b.querySelector('img'); return (i ? (i.complete && i.naturalWidth ? 'R' : 'r') : 'E') + (b.querySelector('.stkt') ? ':' + b.querySelector('.stkt').textContent : ''); });
  window.yoz2 = (el, t) => { el.value = t; el.dispatchEvent(new Event('input', {bubbles: true})); };
  window.stochish = async () => { $q('#qosht').click(); await kut(60); const m = bandlar()[0]; band('Stiker…').click(); await kutil(() => $q('#stq')); return m; };
  window.stxabar = () => $h('.xq').filter(e => e.querySelector('.stikerr, .stiker')).map(e => { const i = e.querySelector('.stikerr');
    return (e.querySelector('.pufak').classList.contains('chiq') ? '>' : '<') + (i ? (i.complete && i.naturalWidth ? 'rasm' : 'rasm?') : e.querySelector('.stiker').textContent); });
  window.otug = nom => [...$h('.parda').pop().querySelectorAll('.tugma')].find(b => b.textContent === nom);
"""


class Sahifa(T.Sahifa):
    pass


async def q_sahifa(w, b, s):
    toplamlar_qur(s)
    qosh = H.qoshuvchi(b, s)
    qosh(150501, 1, "Assalomu alaykum!")
    await b._h_yangi(kelgan(150502, 1, "Stiker bormi?"))
    kino = copy.copy(s.toplam["kinofan"]["docs"][4])
    kino.file_reference = b"x"
    s.xabar[150503] = types.Message(id=150503, peer_id=types.PeerUser(P[1]), out=False, message="", media=types.MessageMediaDocument(document=kino), date=datetime.datetime.now(UTC))
    await b._h_yangi(kelgan(150503, 1, "", media=types.MessageMediaDocument(document=kino)))
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Stiker bormi'))")
    v = await w.js("const m = await stochish(); await kutil(() => stoyna().bosh.startsWith('Hali')); return {m, o: stoyna(), t: $q('#qosht').title}")
    belgi("«+» menyusida «Stiker…»; to'plam bo'lmasa oynacha buni tushuntiradi va havola maydonini ochib qo'yadi",
          isinstance(v, dict) and v["m"] == ["So'rovnoma…", "Stiker…", "Dumaloq video…"] and v["o"]["s"] == "Stiker" and v["o"]["kim"] == "Kimga: Dilnoza Saidova" and v["o"]["tab"] == ["*To'plam qo'shish"]
          and v["o"]["qosh"] == "" and v["o"]["bosh"] == "Hali stiker to'plami qo'shilmagan." and v["o"]["yub"] == "Yuborish-" and not v["o"]["olib"] and v["o"]["fok"] == "sthav", "%s" % v)
    if S.RASM:
        await w.rasm("stiker_bosh")
    v = await w.js("yoz2($q('#sthav'), 'https://t.me/Hayvonlar'); $q('#stqosh').click(); await kutil(() => stoyna().xato); const a = stoyna(); "
                   "yoz2($q('#sthav'), 't.me/addstickers/Yoqtoplam'); $q('#stqosh').click(); await kutil(() => stoyna().xato.includes('topilmadi')); return {a, b: stoyna()}")
    belgi("noto'g'ri havola va yo'q to'plam — xato oynachaning o'zida, yozilgani joyida qoladi",
          isinstance(v, dict) and "havolasi noto'g'ri" in v["a"]["xato"] and v["a"]["qosh"] == "https://t.me/Hayvonlar" and "topilmadi" in v["b"]["xato"] and v["b"]["tab"] == ["*To'plam qo'shish"], "%s" % v)
    await w.js("yoz2($q('#sthav'), 'https://t.me/addstickers/Hayvonlar'); $q('#sthav').focus()")
    await w.bos("Enter")
    v = await w.js("await kutil(() => stoyna().panja === 14 && strasm().filter(x => x[0] === 'R').length >= 12); return {o: stoyna(), r: strasm()}")
    belgi("havola yozib Enter bosilsa to'plam qo'shiladi: stikerlari rasmlari bilan chiqadi, jonli va video stiker belgilangan, kichik rasmi yo'g'i ham ko'rinadi",
          isinstance(v, dict) and v["o"]["tab"] == ["*Hayvonlar olami", "To'plam qo'shish"] and v["o"]["qosh"] is None and v["o"]["panja"] == 14 and v["o"]["xato"] == "" and v["o"]["olib"]
          and v["r"][:8] == ["R", "R", "R", "R:jonli", "R", "R:video", "R", "R"] and v["o"]["yub"] == "Yuborish-", "%s" % v)
    if S.RASM:
        await w.js("stk(2).click(); await kut(80)")
        await w.rasm("stiker_oyna")

    # --- tanlash va yuborish
    n0 = len(s.ketgan)
    v = await w.js("stk(1).click(); await kut(40); const a = stoyna(); stk(4).click(); await kut(40); return {a, b: stoyna()}")
    belgi("stiker bosilsa tanlanadi (hali yuborilmaydi), boshqasi bosilsa tanlov o'tadi, «Yuborish» faollashadi",
          isinstance(v, dict) and v["a"]["tanl"] == 1 and v["a"]["yub"] == "Yuborish" and v["b"]["tanl"] == 4 and len(s.ketgan) == n0, "%s" % v)
    v = await w.js("$q('#styub').click(); await kutil(() => !$q('#stq') && stxabar().filter(x => x[0] === '>').length === 1); await kutil(() => stxabar().includes('>rasm'), 3000);"
                   "return {o: stoyna(), x: stxabar(), fok: fok(), past: pastda()}")
    st = (await b.stiker_toplam("Hayvonlar"))["stikerlar"]
    belgi("«Yuborish» tanlangan stikerni yuboradi: oynacha yopiladi, stiker yozishmada rasmi bilan ko'rinadi, kursor yozish maydoniga qaytadi",
          len(s.ketgan) == n0 + 1 and s.ketgan[-1]["media"][0].document.id == int(st[4]["id"]) and s.ketgan[-1]["peer"] == P[1] and isinstance(v, dict) and v["o"] is None
          and ">rasm" in v["x"] and v["fok"] == "matn" and v["past"], "%s" % v)
    v0 = await w.js("return stxabar()")
    belgi("kelgan stiker ham yozishmada rasmi bilan ko'rinadi", isinstance(v0, list) and "<rasm" in v0, "%s" % v0)

    # --- ikkinchi to'plam: kelgan stikerdan
    v = await w.js("const e = $h('.xq').find(q => q.querySelector('.pufak.kir .stikerr, .pufak.kir .stiker')); ong(e.querySelector('.pufak')); await kut(40); const m = bandlar()[0];"
                   "band(\"Stiker to'plamini qo'shish\").click(); await kutil(() => $q('#stq') && stoyna().panja === 30); return {m, o: stoyna()}")
    belgi("kelgan stiker menyusidagi «Stiker to'plamini qo'shish» to'plamini qo'shib, oynachani shu to'plamda ochadi; sarlavhadagi belgilar kod bo'lib ishlamaydi",
          isinstance(v, dict) and "Stiker to'plamini qo'shish" in v["m"] and v["o"]["tab"] == ["*Kino ishqibozlari <b>", "Hayvonlar olami", "To'plam qo'shish"] and v["o"]["panja"] == 30, "%s" % v)
    await w.js("await xmenyu('Stiker bormi', null)")
    await w.bos("Escape")
    v = await w.js("await kut(40); return {o: stoyna() && stoyna().tab, m: !!$q('.km')}")
    belgi("Esc avval ochiq menyuni, keyin oynachani yopadi", isinstance(v, dict) and v["o"] is not None and v["m"] is False, "%s" % v)
    await w.bos("Escape")
    v = await w.js("await kut(60); await xmenyu('Stiker bormi', 'Javob berish'); await kutil(() => !$q('#javobq').hidden); await stochish(); await kutil(() => stoyna().panja === 30);"
                   "const a = stoyna(); $h('#sttab button')[1].click(); await kutil(() => stoyna().panja === 14); return {yopildi: true, a, b: stoyna()}")
    belgi("oynacha oxirgi qo'shilgan to'plamda ochiladi; to'plamlar orasida o'tiladi; javob berilayotgani ko'rsatiladi",
          isinstance(v, dict) and v["a"]["kim"] == "Kimga: Dilnoza Saidova (javob tariqasida)" and v["a"]["tab"][0] == "*Kino ishqibozlari <b>" and v["b"]["tab"][1] == "*Hayvonlar olami"
          and v["b"]["tanl"] == -1 and v["b"]["yub"] == "Yuborish-", "%s" % v)
    n1 = len(s.ketgan)
    s.blok.add(P[1])
    v = await w.js("const e = stk(0); e.click(); e.dispatchEvent(new MouseEvent('dblclick', {bubbles: true})); await kutil(() => stoyna().xato); return stoyna()")
    s.blok.discard(P[1])
    belgi("yuborilmasa (odam botni bloklagan) — xato oynachada ko'rinadi, tanlov va oynacha joyida qoladi",
          isinstance(v, dict) and "bloklagan" in v["xato"] and v["tanl"] == 0 and v["yub"] == "Yuborish" and len(s.ketgan) == n1, "%s" % v)
    v = await w.js("stk(6).dispatchEvent(new MouseEvent('click', {bubbles: true})); stk(6).dispatchEvent(new MouseEvent('dblclick', {bubbles: true}));"
                   "await kutil(() => !$q('#stq') && stxabar().filter(x => x[0] === '>').length === 2); return {x: stxabar(), j: $q('#javobq').hidden}")
    belgi("ikki marta bosish darrov yuboradi; javob tariqasida ketadi va javob paneli yopiladi",
          len(s.ketgan) == n1 + 1 and s.ketgan[-1]["javob"] == 150502 and s.ketgan[-1]["media"][0].document.id == int(st[6]["id"]) and isinstance(v, dict) and v["j"] is True, "%s %s" % (v, s.ketgan[-1]["javob"]))

    # --- olib tashlash, Ctrl+Enter, uzilgan holat
    v = await w.js("await stochish(); await kutil(() => stoyna().panja === 30); $q('#stolib').click(); await kutil(() => savol()); const a = savol(); otug('Bekor qilish').click(); await kut(60); const b = stoyna().tab.length;"
                   "$q('#stolib').click(); await kutil(() => savol()); otug('Olib tashlash').click(); await kutil(() => stoyna() && stoyna().tab.length === 2 && stoyna().panja === 14); return {a, b, c: stoyna()}")
    belgi("«To'plamni olib tashlash» so'rab olib tashlaydi (faqat ilovadagi ro'yxatdan) va keyingi to'plamga o'tadi",
          isinstance(v, dict) and v["a"] and v["a"][0] == "To'plamni olib tashlash" and v["b"] == 3 and v["c"]["tab"] == ["*Hayvonlar olami", "To'plam qo'shish"]
          and [t["nom"] for t in b.stiker_toplamlar()] == ["Hayvonlar"], "%s" % v)
    n2 = len(s.ketgan)
    await w.js("stk(9).click(); stk(9).focus()")
    await w.bos("Ctrl+Enter")
    v = await w.js("await kutil(() => !$q('#stq') && stxabar().filter(x => x[0] === '>').length === 3); return stxabar()")
    belgi("Ctrl+Enter ham tanlangan stikerni yuboradi", len(s.ketgan) == n2 + 1 and s.ketgan[-1]["media"][0].document.id == int(st[9]["id"]), "%s" % v)
    v = await w.js("await stochish(); await kutil(() => stoyna().panja === 14); $q('#stolib').click(); await kutil(() => savol()); otug('Olib tashlash').click();"
                   "await kutil(() => stoyna() && stoyna().bosh.startsWith('Hali')); return stoyna()")
    await w.bos("Escape")
    belgi("oxirgi to'plam ham olib tashlansa — yana bo'sh holat: havola maydoni ochiq", isinstance(v, dict) and v["tab"] == ["*To'plam qo'shish"] and v["qosh"] == "" and v["panja"] == 0 and not v["olib"], "%s" % v)
    if S.RASM:
        await w.cdp("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        await w.js("$q('#xabarlar').scrollTop = 1e9; await kut(200)")
        await w.rasm("stiker_qorongi")
        await w.cdp("Emulation.setEmulatedMedia", features=[])
    b.holat = "uzilgan"
    b._bildir(())
    v = await w.js("await kutil(() => !$q('#qosht')); const e = $h('.xq').find(q => q.querySelector('.pufak.kir .stikerr, .pufak.kir .stiker')); ong(e.querySelector('.pufak')); await kut(40);"
                   "const m = bandlar()[0] || []; document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); return {m, x: stxabar()}")
    b.holat = "tayyor"
    b._bildir(())
    belgi("bot ulanmagan paytda «+» tugmasi yo'q, to'plam qo'shish taklif qilinmaydi; yuklangan stikerlar ko'rinib turaveradi",
          isinstance(v, dict) and "Stiker to'plamini qo'shish" not in v["m"] and len(v["x"]) == 4, "%s" % v)
    await w.js("await kutil(() => $q('#qosht'))")


async def main():
    os.makedirs(S.PAPKA)
    H.Telegram, H_asl = Telegram, H.Telegram
    b, s = H.yangi_bot()
    H.Telegram = H_asl
    id0 = None
    if S.QISM == "ichki":
        id0 = await ichki_sinov(b, s)
    il = I.Ilova(S.PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await api_sinovi(b, s, id0)
    elif S.EDGE:
        w = Sahifa()
        await w.och()
        for y in (F.YORDAM, T.YORDAM, H.YORDAM, U.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await q_sahifa(w, b, s)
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
