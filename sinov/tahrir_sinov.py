# -*- coding: utf-8 -*-
"""Yuborilgan xabarni tahrirlash va o'chirish, tayyor javoblar: ichki qism, API va sahifa (ko'rinmas Edge).
SOXTA Telegram bilan ishlaydi: tarmoqqa chiqmaydi, hech kimning xabari o'zgarmaydi, almashish buferiga tegmaydi.
Ishlatish: python tahrir_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|tahrir|tayyor]"""
import asyncio
import copy
import datetime
import json
import os
import random
import struct
import sys
import types as pytypes
import zlib

import aiohttp
from aiohttp import web
from telethon import errors, types, utils

import belgi_sinov as S
import fayl_sinov as F                                         # sahifa yordamchilari
import tugma_sinov as T                                        # haqiqiy klaviatura bosishlari
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "tahrir", "tayyor")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 8987 + _N, 9363 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
tg.ORALIQ, tg.AMAL_KUT = 0.0, 3.0                           # sinovda tanaffuslar qisqa
UTC = datetime.timezone.utc
E = types.MessageEntityBold, types.MessageEntityCustomEmoji
u16 = lambda s: len(s.encode("utf-16-le", "surrogatepass")) // 2  # noqa: E731
_BOLAK = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))  # noqa: E731
RASM = b"\x89PNG\r\n\x1a\n" + _BOLAK(b"IHDR", struct.pack(">IIBBBBB", 320, 240, 8, 2, 0, 0, 0)) + _BOLAK(b"IDAT", zlib.compress((b"\0" + b"\x2b\xb3\xa4" * 320) * 240)) + _BOLAK(b"IEND", b"")


def joy(matn, parcha, qaysi=0):
    """Parchaning UTF-16 dagi joyi: (boshi, uzunligi)."""
    i = -1
    for _ in range(qaysi + 1):
        i = matn.index(parcha, i + 1)
    return u16(matn[:i]), u16(parcha)


def kesim(matn, p, n):
    return matn.encode("utf-16-le")[2 * p:2 * (p + n)].decode("utf-16-le", "replace")


class Telegram(F.Telegram):
    """Soxta Telegram: yuborilgan xabarlarni saqlaydi va haqiqiysi kabi tutadi — tahrirda yuborilmagan tugma va bezak o'chadi,
    o'zgarmagan matn rad etiladi, 48 soatdan eski xabar o'chirilmaydi."""

    def __init__(self):
        super().__init__()
        self.xabar, self.tahrir, self.ochirish, self.sorov, self.xatolar, self.pts = {}, [], [], [], [], 1
        self.kech = 0.0
        self.jim = False                 # o'chirish so'roviga «0 ta o'chdi» deb javob beradi

    def qosh(self, mid, i, matn, out=True, yosh=60, **k):
        """Telegram'dagi xabar (yosh — necha soniya oldin yuborilgan)."""
        k.setdefault("date", datetime.datetime.now(UTC) - datetime.timedelta(seconds=yosh))
        self.xabar[mid] = types.Message(id=mid, peer_id=types.PeerUser(P[i]), out=out, message=matn, **k)
        return self.xabar[mid]

    async def send_message(self, ip, matn, **k):
        m = await super().send_message(ip, matn, **k)
        self.xabar[m.id] = m
        return m

    async def get_input_entity(self, x):
        return x

    async def download_media(self, m, file=None, thumb=None, progress_callback=None):
        if hasattr(file, "write"):
            file.write(RASM)
            return None
        return RASM

    async def __call__(self, req):
        nom = type(req).__name__.replace("Request", "")
        self.sorov.append(nom)
        await req.resolve(self, utils)   # haqiqiy mijoz ham shunday qiladi: raqam va odamlar Telegram ko'rinishiga keltiriladi
        bytes(req)                       # so'rov haqiqatan Telegram tiliga o'girila oladimi
        if self.kech:
            await asyncio.sleep(self.kech)
        if self.xatolar and self.xatolar[0][0] == nom and len(self.xatolar[0]) == 2:
            raise self.xatolar.pop(0)[1]
        if nom == "GetMessages":
            return pytypes.SimpleNamespace(messages=[copy.deepcopy(self.xabar[i.id]) if i.id in self.xabar else types.MessageEmpty(id=i.id, peer_id=None) for i in req.id],
                                           users=[], chats=[])
        if nom == "EditMessage":
            return self.tahrirla(req)
        if nom == "DeleteMessages":
            return self.ochir(req)
        return await super().__call__(req)

    def tahrirla(self, req):
        m = self.xabar.get(req.id)
        if m is None:
            raise errors.MessageIdInvalidError(request=req)
        if not m.out:
            raise errors.MessageAuthorRequiredError(request=req)
        assert req.message == req.message.strip()
        yangi = (req.message, repr(req.entities or []), repr(req.reply_markup))
        eski = (m.message, repr([e for e in m.entities or [] if not isinstance(e, (types.MessageEntityUrl, types.MessageEntityMention))]), repr(m.reply_markup))
        if yangi == eski and req.media is None:
            raise errors.MessageNotModifiedError(request=req)
        self.tahrir.append(req)
        m.message, m.entities, m.reply_markup = req.message, req.entities, req.reply_markup
        m.edit_date = datetime.datetime.now(UTC)
        m.edit_hide = None if req.reply_markup else True         # haqiqiysi ham shunday (jonli sinov, 24.12): tugmasiz xabarda «tahrirlangan» belgisi yashiriladi
        self.pts += 1
        return types.Updates(updates=[types.UpdateEditMessage(message=copy.deepcopy(m), pts=self.pts, pts_count=1)],
                             users=[], chats=[], date=m.edit_date, seq=0)

    def ochir(self, req):
        self.ochirish.append((list(req.id), req.revoke))
        n = 0
        for i in req.id:
            m = self.xabar.get(i)
            if m is not None and (datetime.datetime.now(UTC) - m.date).total_seconds() > 48 * 3600:
                raise errors.MessageDeleteForbiddenError(request=req)
        for i in req.id:
            if not self.jim and self.xabar.pop(i, None) is not None:
                n += 1
        self.pts += n
        return types.messages.AffectedMessages(pts=self.pts, pts_count=n)


async def xato(koro):
    """Amal bergan xato matni (xatosiz tugasa None)."""
    try:
        await koro
    except (B.Xato, ValueError, TypeError) as e:
        return str(e) or type(e).__name__
    return None


def yangi_bot():
    b = tg.Bot(S.PAPKA, BOT, (1, "x"))
    b._baza_och()
    S.tarix(b.baza)
    b.men = {"id": BOT, "ism": "Sinov boti", "username": "sinov_bot"}
    b.baza.oqil_asos_qoy(b.baza.max_id())
    b.baza.meta_yoz(yuqori=b.baza.max_id(), boshlangan=1)
    b.baza.c.commit()
    b.yuqori = b.baza.max_id()
    s = Telegram()
    b.client, b.holat = s, "tayyor"
    return b, s


# ================================================================ 1. ichki qism
def kochirish_sinovi():
    """Bezak ko'chirgich: tasodifiy tahrirlarda ham joyi adashmaydi."""
    r = random.Random(7)
    sz = ["🎬", "👨‍👩‍👧", "Kino", "narxi", " ", "  ", "\n", "185 000", "so'm", ".", ",", "🔥", "❤️", "yangi", "ўзбек", "a"]
    yomon, butun_soni, jami = [], 0, 0
    for _ in range(1500):
        eski = "".join(r.choice(sz) for _ in range(r.randint(1, 25)))
        ch = list(eski)
        for _ in range(r.randint(0, 4)):
            q = r.randrange(len(ch) + 1)
            k = r.choice("qoa")
            if k == "q":
                ch[q:q] = list(r.choice(sz))
            elif k == "o":
                del ch[q:q + r.randint(1, 4)]
            else:
                ch[q:q + 1] = list(r.choice(sz))
        yangi = "".join(ch)
        f, uz = tg._kochirgich(eski, yangi), u16(yangi)
        for _ in range(4):
            x = r.randrange(len(eski))
            y = r.randint(x + 1, len(eski))
            p, n = u16(eski[:x]), u16(eski[x:y])
            j = f(p, n)
            jami += 1
            if j is None:
                if eski == yangi:
                    yomon.append(("yo'qoldi", eski, x, y))
                continue
            if not (0 <= j[0] and j[1] > 0 and j[0] + j[1] <= uz):
                yomon.append(("chegaradan chiqdi", eski, yangi, j))
            if j[2]:
                butun_soni += 1
                if eski == yangi and j[:2] != (p, n):
                    yomon.append(("siljidi", eski, x, y))
                if len(eski[x:y]) == 1 and kesim(yangi, j[0], j[1]) != eski[x:y]:
                    yomon.append(("boshqa belgi", eski, yangi, j))
    belgi("bezak ko'chirgich: 1500 tasodifiy tahrirda adashmaydi", not yomon and butun_soni > jami * 0.4, "%d bo'lak, %d tasi butun %s" % (jami, butun_soni, yomon[:2]))


def tugmalar():
    K, T = types.KeyboardButton, types
    return types.ReplyInlineMarkup(rows=[
        types.KeyboardInlineButtonRow(buttons=[K("Buyurtma", T.InlineButtonTypeCallback(b"buy:15")),
                                               K("Sayt", T.InlineButtonTypeUrl("https://example.com/a"), T.KeyboardButtonStyle(bg_success=True, icon=5368))]),
        types.KeyboardInlineButtonRow(buttons=[K("Sotuvchi", T.InlineButtonTypeUserProfile(P[3])), K("Kirish", T.InlineButtonTypeUrlAuth("https://example.com/k", 1))]),
        types.KeyboardInlineButtonRow(buttons=[K("Ilova", T.InlineButtonTypeWebView("https://example.com/app")), K("Nusxa", T.InlineButtonTypeCopy("QISH10"))])])


async def ichki_sinov(b, s):
    kochirish_sinovi()
    c, q = b.oq, lambda i: B.xabar_ol(b.oq, P[1], i)
    H = 120000                                      # sinov xabarlarining boshlang'ich raqami

    def tayyorla(mid, i, matn, **k):
        m = s.qosh(mid, i, matn, **k)
        b._yoz([copy.deepcopy(m)])
        return m

    # --- oddiy matn
    tayyorla(H + 1, 1, "Narxi 185 000 so'm")
    n, r0 = len(s.tahrir), b.rev
    await b.tahrirla(P[1], H + 1, "  Narxi 175 000 so'm, chegirma bilan  ", [["b", 8, 11], ["h", 21, 8, "https://example.com/x"]])
    x, r = q(H + 1), s.tahrir[-1]
    belgi("matn va bezak o'zgaradi: Telegram'ga aynan shu xabar uchun boradi, chetidagi bo'sh joysiz", len(s.tahrir) == n + 1 and r.id == H + 1 and r.peer.user_id == P[1]
          and r.message == "Narxi 175 000 so'm, chegirma bilan" and [(type(e).__name__[13:], e.offset, e.length) for e in r.entities] == [("Bold", 6, 11), ("TextUrl", 19, 8)]
          and r.entities[1].url == "https://example.com/x")
    belgi("bazada ham yangilanadi: matni, bezagi, qidiruv; «tahrirlangan» belgisini Telegram yashirsa, ilova ham qo'ymaydi", x["text"] == r.message and x["ent"] == [["b", 6, 11], ["h", 19, 8, "https://example.com/x"]] and x["edited"] is None
          and B.qidir(c, "chegirma")["jami"] == 1 and B.qidir(c, "185")["jami"] == 0 and b.rev > r0 and B.suhbatlar(c)["qatorlar"][0]["text"] == r.message)

    # --- tugmalar va ko'rinmaydigan bezaklar
    tayyorla(H + 2, 1, "Buyurtmangiz qabul qilindi", reply_markup=tugmalar())
    await b.tahrirla(P[1], H + 2, "Buyurtmangiz yo'lda")
    r = s.tahrir[-1].reply_markup
    t = [k for w in r.rows for k in w.buttons] if r else []
    belgi("xabar ostidagi tugmalar joyida qoladi (vazifasi, havolasi, rangi va belgisi bilan)", [k.text for k in t] == ["Buyurtma", "Sayt", "Sotuvchi", "Kirish", "Ilova", "Nusxa"]
          and t[0].type.data == b"buy:15" and t[1].type.url == "https://example.com/a" and t[1].style.icon == 5368 and t[1].style.bg_success
          and isinstance(t[2].type, types.InputInlineButtonTypeUserProfile) and (t[2].type.user_id.user_id, t[2].type.user_id.access_hash) == (P[3], 80)
          and isinstance(t[3].type, types.InputInlineButtonTypeUrlAuth) and t[5].type.copy_text == "QISH10" and q(H + 2)["buttons"] == [["Buyurtma", "Sayt"], ["Sotuvchi", "Kirish"], ["Ilova", "Nusxa"]])

    asl = "🎬 Kino: Qish\n⭐️ Baho: 8.1\n🎞 Sifat: 1080p\nMuallif: Dilnoza\npip install yt\nUzun izoh shu yerda"
    ent = [types.MessageEntityCustomEmoji(*joy(asl, "🎬"), document_id=11), types.MessageEntityCustomEmoji(*joy(asl, "⭐️"), document_id=22), types.MessageEntityBold(*joy(asl, "Baho")),
           types.MessageEntityCustomEmoji(*joy(asl, "🎞"), document_id=33), types.MessageEntityMentionName(*joy(asl, "Dilnoza"), user_id=P[1]),
           types.MessageEntityPre(*joy(asl, "pip install yt"), language="bash"), types.MessageEntityBlockquote(*joy(asl, "Uzun izoh shu yerda"), collapsed=True)]
    tayyorla(H + 3, 1, asl, entities=ent)
    x = q(H + 3)
    yangi = asl.replace("Qish", "Qish ertagi 2").replace("8.1", "8.4").replace("🎞", "📀").replace("install yt", "install yt-dlp")
    # yozish maydoni faqat o'zi biladigan bezaklarni qaytaradi
    await b.tahrirla(P[1], H + 3, yangi, [["b", *joy(yangi, "Baho")], ["q", *joy(yangi, "Uzun izoh shu yerda")]])
    r = {(type(e).__name__.replace("MessageEntity", ""), kesim(yangi, e.offset, e.length)): e for e in s.tahrir[-1].entities}
    belgi("premium emoji, kod bloki, ismga havola va yig'iladigan iqtibos bir necha joyi tahrirlangan matnda ham saqlanadi",
          set(r) == {("CustomEmoji", "🎬"), ("CustomEmoji", "⭐️"), ("Bold", "Baho"), ("InputMentionName", "Dilnoza"), ("Pre", "pip install yt-dlp"), ("Blockquote", "Uzun izoh shu yerda")}
          and r[("CustomEmoji", "🎬")].document_id == 11 and r[("CustomEmoji", "⭐️")].document_id == 22 and r[("Pre", "pip install yt-dlp")].language == "bash"
          and r[("InputMentionName", "Dilnoza")].user_id.access_hash == 78 and r[("Blockquote", "Uzun izoh shu yerda")].collapsed, "%s" % sorted(r))
    kod = "Ishga tushirish:\npip install yt\nTayyor"
    tayyorla(H + 9, 1, kod, entities=[types.MessageEntityPre(*joy(kod, "pip install yt"), language="bash")])
    bl = []
    for t in (kod.replace("pip", "sudo pip"), kod.replace("pip install yt\n", "pip install yt\npip check\n"), kod.replace("pip install yt", "python -m venv"), "Tayyor"):
        s.xabar[H + 9].message, s.xabar[H + 9].entities = kod, [types.MessageEntityPre(*joy(kod, "pip install yt"), language="bash")]
        await b.tahrirla(P[1], H + 9, t)
        bl.append([kesim(t, e.offset, e.length) for e in s.tahrir[-1].entities or []])
    belgi("kod bloki: chetiga yozilgani ham blok ichida qoladi, o'chirilsa bezagi ham yo'qoladi", bl == [["sudo pip install yt"], ["pip install yt"], ["python -m venv"], []], "%s" % bl)
    await b.tahrirla(P[1], H + 3, yangi + "!", [["b", *joy(yangi, "Baho")], ["q", *joy(yangi, "Uzun izoh shu yerda")]])
    o = [e.offset for e in s.tahrir[-1].entities]
    belgi("bezaklar tartib bilan boradi", o == sorted(o))

    # --- havola ko'rinishi
    hv = "Batafsil: https://example.com/a va yana"
    he = [types.MessageEntityUrl(*joy(hv, "https://example.com/a"))]
    tayyorla(H + 4, 1, hv, entities=he)
    await b.tahrirla(P[1], H + 4, hv + " bir gap")
    a1 = s.tahrir[-1]
    wp = lambda **k: types.MessageMediaWebPage(webpage=types.WebPageEmpty(id=5, url="https://example.com/a"), **k)  # noqa: E731
    tayyorla(H + 5, 1, hv, entities=he, media=wp(force_large_media=True), invert_media=True)
    await b.tahrirla(P[1], H + 5, hv + "!")
    a2 = s.tahrir[-1]
    await b.tahrirla(P[1], H + 5, "Havolasiz matn")
    a3 = s.tahrir[-1]
    tayyorla(H + 6, 1, hv, entities=he, media=wp())
    await b.tahrirla(P[1], H + 6, hv + "?")
    a4 = s.tahrir[-1]
    tayyorla(H + 7, 1, "Havolasiz edi")
    await b.tahrirla(P[1], H + 7, "Endi https://example.com/b bor")
    a5 = s.tahrir[-1]
    belgi("havola ko'rinishi asl xabardagidek qoladi: yo'q bo'lsa chiqib qolmaydi, kattasi katta, tepadagisi tepada", (a1.no_webpage, a1.media) == (True, None)
          and a2.media.url == "https://example.com/a" and a2.media.force_large_media and a2.invert_media and not a2.no_webpage and a3.media is None
          and (a4.media, a4.no_webpage, a4.invert_media) == (None, None, None) and not a5.no_webpage)

    # --- rasm izohi
    rasm = types.MessageMediaPhoto(photo=types.Photo(id=9, access_hash=1, file_reference=b"r", date=datetime.datetime.now(UTC), dc_id=2, sizes=[types.PhotoSize("m", 320, 240, 900)]))
    tayyorla(H + 8, 1, "Eski izoh", media=rasm)
    await b.tahrirla(P[1], H + 8, "Yangi izoh")
    x1, a = q(H + 8), s.tahrir[-1]
    await b.tahrirla(P[1], H + 8, "   ")
    x2 = q(H + 8)
    belgi("rasm izohi o'zgaradi, butunlay olib tashlasa ham bo'ladi; rasmning o'zi joyida", (x1["kind"], x1["text"]) == ("photo", "Yangi izoh") and a.media is None and a.message == "Yangi izoh"
          and (x2["kind"], x2["text"]) == ("photo", None) and x2["info"] == {"w": 320, "h": 240} and s.tahrir[-1].message == "")

    # --- rad etiladigan holatlar
    n = len(s.tahrir)
    tayyorla(H + 10, 1, "mijoz yozgan", out=False)
    tayyorla(H + 11, 1, "uzatilgan", fwd_from=types.MessageFwdHeader(date=datetime.datetime.now(UTC), from_name="Kimdir"))
    tayyorla(H + 12, 1, "menyu", reply_markup=types.ReplyKeyboardMarkup(rows=[types.KeyboardButtonRow(buttons=[types.KeyboardButton("Bosh", types.ButtonTypeDefault())])]))
    tayyorla(H + 13, 1, "", media=types.MessageMediaDice(value=3, emoticon="🎲"))
    tayyorla(H + 14, 1, "o'chadi")
    del s.xabar[H + 14]
    rr = {k: await xato(b.tahrirla(*v)) for k, v in {
        "kiruvchi": (P[1], H + 10, "a"), "boshqa suhbat": (P[2], H + 1, "a"), "yo'q": (P[1], 999999, "a"), "uzatilgan": (P[1], H + 11, "a"), "klaviatura": (P[1], H + 12, "a"),
        "zar": (P[1], H + 13, "a"), "o'chirilgan": (P[1], H + 14, "a"), "yana": (P[1], H + 14, "a"), "bo'sh": (P[1], H + 1, "  "), "uzun": (P[1], H + 1, "x" * 4097),
        "uzun izoh": (P[1], H + 8, "x" * 1025), "bezak": (P[1], H + 1, "abc", [["z", 0, 1]])}.items()}
    b.holat = "ulanmoqda"
    rr["ulanmagan"] = await xato(b.tahrirla(P[1], H + 1, "a"))
    b.holat = "tayyor"
    belgi("bo'lmaydigan holatlar tushunarli rad etiladi, Telegram'ga so'rov ketmaydi", all(rr.values()) and len(s.tahrir) == n and "klaviatura" in rr["klaviatura"] and "4096" in rr["uzun"]
          and "1024" in rr["uzun izoh"] and "o'chirilgan" in rr["o'chirilgan"] and q(H + 14)["deleted"] == 1, "%s" % {k: v and v[:40] for k, v in rr.items()})
    tk = [await b.tahrir_tekshir(P[1], H + i) for i in (1, 2, 8, 11, 12, 13)]
    s.xabar[H + 1].message = "Boshqa joydan o'zgargan"
    tk2, x = await b.tahrir_tekshir(P[1], H + 1), q(H + 1)["text"]
    belgi("oldindan tekshirish: mumkinligini aytadi va matnning eng yangisini olib keladi", [bool(x) for x in tk] == [False, False, False, True, True, True] and tk2 is None
          and x == "Boshqa joydan o'zgargan" and len(s.tahrir) == n)
    s.xabar[H + 1].entities = None
    e = await xato(b.tahrirla(P[1], H + 1, "Boshqa joydan o'zgargan"))
    belgi("hech narsa o'zgarmagan bo'lsa xato emas", e is None and len(s.tahrir) == n)

    # --- aloqa va Telegram xatolari
    s.xatolar = [("EditMessage", ConnectionError("uzildi"))]
    e1 = await xato(b.tahrirla(P[1], H + 1, "aloqasiz"))
    y1, b._yangila = set(b._yangila), set()
    s.kech, tg.AMAL_KUT = 0.4, 0.1
    e2 = await xato(b.tahrirla(P[1], H + 1, "sekin"))
    s.kech, tg.AMAL_KUT = 0.0, 3.0
    s.xatolar = [("EditMessage", errors.FloodWaitError(request=None, capture=40))]
    e3 = await xato(b.tahrirla(P[1], H + 1, "ko'p"))
    s.xatolar = [("EditMessage", errors.ReplyMarkupInvalidError(request=None))]
    e4 = await xato(b.tahrirla(P[1], H + 1, "tugma"))
    s.xatolar = [("EditMessage", errors.MessageEditTimeExpiredError(request=None))]
    e5 = await xato(b.tahrirla(P[1], H + 1, "kech"))
    s.xatolar = [("GetMessages", errors.MsgIdInvalidError(request=None))]
    e6 = await xato(b.tahrirla(P[1], H + 1, "raqam"))
    belgi("aloqa uzilsa sababi aytiladi va xabar keyin qayta o'qiladi (Telegram qabul qilib ulgurgan bo'lishi mumkin)", e1 == "Aloqa uzildi — o'zgartirish saqlanmadi." and y1 == {H + 1} and "internet" in e2,
          "%s / %s" % (e1, e2))
    belgi("Telegram xatolari odam tushunadigan matnda", "40 soniya" in e3 and "tugmalarni" in e4 and "muddati" in e5 and e6 and q(H + 1)["text"] == "Boshqa joydan o'zgargan", "%s" % [e3, e4, e5, e6])

    # --- o'chirish
    tayyorla(H + 20, 4, "adashib yozildi")
    r0 = b.rev
    await b.xabar_ochir(P[4], H + 20)
    x = B.xabar_ol(c, P[4], H + 20)
    sq = next(r for r in B.suhbatlar(c)["qatorlar"] if r["peer"] == P[4])
    belgi("o'chirish: suhbatdoshda ham o'chadi, ilovada matni «o'chirilgan» belgisi bilan qoladi", s.ochirish[-1] == ([H + 20], True) and H + 20 not in s.xabar and x["deleted"] == 1 and x["text"] == "adashib yozildi"
          and sq["mdel"] == 1 and b.rev > r0)
    n = len(s.ochirish)
    tayyorla(H + 21, 4, "uch kunlik", yosh=3 * 86400)
    e1 = await xato(b.xabar_ochir(P[4], H + 21))
    tayyorla(H + 22, 4, "jimgina")
    s.jim = True
    e2 = await xato(b.xabar_ochir(P[4], H + 22))
    del s.xabar[H + 22]
    e3 = await xato(b.xabar_ochir(P[4], H + 22))
    s.jim = False
    belgi("48 soatdan eski xabar: nega bo'lmasligi aytiladi, bazada «o'chirilgan» bo'lib qolmaydi", "48 soat" in e1 and B.xabar_ol(c, P[4], H + 21)["deleted"] == 0 and "48 soat" in e2, "%s" % e1)
    belgi("Telegram'da allaqachon o'chgan xabar ilovada ham o'chirilgan bo'ladi", e3 is None and B.xabar_ol(c, P[4], H + 22)["deleted"] == 1)
    e4, e5 = await xato(b.xabar_ochir(P[1], H + 10)), await xato(b.xabar_ochir(P[4], H + 20))
    s.xatolar = [("DeleteMessages", ConnectionError("uzildi"))]
    b._yangila = set()
    e6 = await xato(b.xabar_ochir(P[1], H + 7))
    belgi("odam yozgan xabar va o'chirilgani qayta o'chirilmaydi; aloqa uzilsa aytiladi", e4 and e5 and len(s.ochirish) == n + 3 and e6 == "Aloqa uzildi — xabar o'chirilmadi." and b._yangila == {H + 7}, "%s / %s" % (e4, e5))

    # --- qo'lda yozilgani belgilanadi
    m1 = await b.yubor(P[5], "qo'lda yozdim")
    await b._h_yangi(kelgan(m1 + 1, 5, "rahmat"))
    b._yoz([s.qosh(m1 + 2, 5, "bot dasturi yozdi")])
    await b.tahrirla(P[5], m1, "qo'lda yozdim, tuzatdim")
    belgi("ilovadan yozilgan xabar bot dasturi yozganidan farqlanadi, tahrirdan keyin ham", [B.xabar_ol(c, P[5], m1 + i)["qol"] for i in range(3)] == [1, None, None])

    # --- tayyor javoblar
    t1 = b.tayyor("yoz", nom="  Salom   berish ", matn="  Assalomu alaykum, {ism}! ", bezak=[["b", 2, 16]])
    t2 = b.tayyor("yoz", nom="Narx", matn="Narxi 185 000 so'm")
    r = B.tayyorlar(c)
    belgi("tayyor javob nomi, matni va bezagi bilan saqlanadi, tartibi qo'shilgani bo'yicha", [(x["id"], x["nom"], x["matn"], x["ent"]) for x in r] ==
          [(t1, "Salom berish", "Assalomu alaykum, {ism}!", [["b", 0, 16]]), (t2, "Narx", "Narxi 185 000 so'm", None)], "%s" % r)
    xt = [S.xato_matni(b.tayyor, "yoz", **k) for k in ({"nom": "NARX", "matn": "x"}, {"nom": " ", "matn": "x"}, {"nom": "Bo'sh", "matn": "  "}, {"nom": "Uzun", "matn": "x" * 4097},
                                                       {"nom": "a", "matn": "x", "tid": 999}, {"nom": "Salom berish", "matn": "x", "tid": t2})] + [S.xato_matni(b.tayyor, "ochir", 999), S.xato_matni(b.tayyor, "boshqa")]
    b.tayyor("yoz", t2, "narx", "Narxi 175 000 so'm", [["b", 6, 11]])
    b.tayyor("ochir", t1)
    r = B.tayyorlar(c)
    belgi("tayyor javob o'zgartiriladi va o'chiriladi; bir xil nom, bo'sh va juda uzuni rad etiladi", all(xt) and [(x["id"], x["nom"], x["matn"], x["ent"]) for x in r] == [(t2, "narx", "Narxi 175 000 so'm", [["b", 6, 11]])], "%s" % [x and x[:30] for x in xt])
    for n in range(300):
        x = S.xato_matni(b.tayyor, "yoz", nom="javob %d" % n, matn="m")
        if x:
            break
    belgi("tayyor javoblar soni cheklangan", x and str(B.TAYYOR_MAKS) in x and len(B.tayyorlar(c)) == B.TAYYOR_MAKS)
    for x in B.tayyorlar(c):
        b.tayyor("ochir", x["id"])

    # --- 2.3 dagi baza
    yol = os.path.join(S.PAPKA, "eski.db")
    e = B.Baza(yol)
    S.tarix(e)
    e.c.execute("ALTER TABLE messages DROP COLUMN qol")
    e.c.execute("DROP TABLE tayyor")
    e.c.commit()
    e.yop()
    e = B.Baza(yol)
    t = e.tayyor_yoz("Salom", "Assalomu alaykum")
    e.c.commit()
    ec = B.och(yol)
    belgi("2.3 dagi baza o'zi yangilanadi", [x["nom"] for x in B.tayyorlar(ec)] == ["Salom"] and t and B.xabarlar(ec, P[0])["xabarlar"][-1]["qol"] is None)
    ec.close()
    e.yop()


# ================================================================ 2. API
async def api_sinovi(b, s):
    async with aiohttp.ClientSession() as h:
        async def J(yol, body=None, bosh={"X-Bot-Oyna": "1"}):
            async with (h.get(ASOS + yol, headers=bosh) if body is None else h.post(ASOS + yol, json=body, headers=bosh)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)
        m = s.qosh(300001, 6, "API orqali", reply_markup=tugmalar())
        b._yoz([copy.deepcopy(m)])
        A = {"bot": BOT, "peer": P[6], "id": 300001}
        s1, d1 = await J("/api/tahrir", dict(A))
        s2, d2 = await J("/api/tahrir", dict(A, matn="API orqali tuzatildi", bezak=[["b", 0, 3]]))
        s3, d3 = await J("/api/tahrir", dict(A, matn="x" * 5000))
        s4, d4 = await J("/api/ochir", dict(A))
        s5, d5 = await J("/api/tahrir", dict(A, matn="kech"))
        belgi("API: tekshirish, tahrirlash va o'chirish xabarning yangi holatini qaytaradi", (s1, d1["yoq"], d1["xabar"]["text"]) == (200, None, "API orqali")
              and (s2, d2["xabar"]["text"], d2["xabar"]["ent"], d2["xabar"]["buttons"][0]) == (200, "API orqali tuzatildi", [["b", 0, 3]], ["Buyurtma", "Sayt"]) and d2["xabar"]["edited"]
              and s3 == 400 and "4096" in d3["xato"] and s4 == 200 and d4["xabar"]["deleted"] == 1 and s5 == 400 and "o'chirilgan" in d5["xato"], "%s" % [s1, s2, s3, s4, s5])
        s1, d1 = await J("/api/tayyor", {"bot": BOT, "amal": "yoz", "nom": "Salom", "matn": "Assalomu alaykum!", "bezak": [["i", 0, 8]]})
        s2, d2 = await J("/api/tayyor?bot=%d" % BOT)
        s3, d3 = await J("/api/tayyor", {"bot": BOT, "amal": "yoz", "nom": "salom", "matn": "x"})
        s4, d4 = await J("/api/tayyor", {"bot": BOT, "amal": "ochir", "id": d1["id"]})
        belgi("API: tayyor javobni saqlash, ro'yxati, o'chirish", s1 == 200 and d1["tayyor"] == d2["tayyor"] == [{"id": d1["id"], "nom": "Salom", "matn": "Assalomu alaykum!", "ent": [["i", 0, 8]]}]
              and s3 == 400 and "bor" in d3["xato"] and s4 == 200 and d4["tayyor"] == [], "%s" % [s1, s2, s3, s4])
        y = [(await J(yol, {"bot": BOT, "peer": P[1], "id": 1, "matn": "a", "amal": "yoz", "nom": "x"}, {}))[0] for yol in ("/api/tahrir", "/api/ochir", "/api/tayyor")]
        z = [(await J(yol, d))[0] for yol, d in (("/api/tahrir", {"bot": BOT}), ("/api/ochir", {"bot": BOT, "peer": "abc", "id": 1}), ("/api/tayyor", {"bot": BOT, "amal": "ochir"}), ("/api/tahrir", dict(A, matn=["ro'yxat"])))]
        belgi("API: begona sahifadan va noto'g'ri so'rov rad etiladi", y == [403] * 3 and z == [400] * 4, "%s %s" % (y, z))


# ================================================================ 3. sahifa (haqiqiy klaviatura bilan)
YORDAM = """
  window.xab = t => $h('.xq').find(e => e.querySelector('.matn') && e.querySelector('.matn').textContent.includes(t));
  window.xmenyu = async (t, nom) => { const e = typeof t === 'string' ? xab(t) : t; ong(e.querySelector('.pufak')); await kut(30); const r = bandlar()[0]; if (nom) { band(nom).click(); await kut(30); } return r; };
  window.hol = () => [mat(), $q('#yubt').textContent, $q('#javobq').hidden ? '' : $q('#javobq b').textContent + ': ' + $q('#javobq span').textContent, fok()];
  window.savol = () => { const p = $h('.parda').pop(); return p ? [p.querySelector('h3').textContent, document.activeElement.textContent] : null; };
  window.tjr = () => $q('#tj') ? $h('#tj .tjq').map(e => (e.classList.contains('tanlangan') ? '*' : '') + e.querySelector('b').textContent) : null;
  window.toza = () => $h('.xabarcha').forEach(e => e.remove());
  window.pastda = () => { const x = $q('#xabarlar'); return x.scrollHeight - x.clientHeight - x.scrollTop < 4; };
"""


def qoshuvchi(b, s):
    """Bot dasturi (yoki ilova) yuborgan xabar: Telegram'da ham, bazada ham bor."""
    def f(mid, i, matn, qol=False, **k):
        _, peers, _ = b._yoz([copy.deepcopy(s.qosh(mid, i, matn, **k))])
        if qol:
            b.baza.qol_yoz([mid])
        b.baza.c.commit()
        b._bildir(peers)
    return f


async def q_tahrir(w, b, s):
    qosh, KL = qoshuvchi(b, s), types.ReplyKeyboardMarkup(rows=[types.KeyboardButtonRow(buttons=[types.KeyboardButton("Bosh", types.ButtonTypeDefault())])])
    qosh(150001, 1, "Yetkazib berish 2 kun ichida", qol=True, entities=[types.MessageEntityBold(16, 5)])
    qosh(150002, 1, "Asosiy menyu", reply_markup=KL)
    qosh(150003, 1, "Boshqadan uzatilgan", fwd_from=types.MessageFwdHeader(date=datetime.datetime.now(UTC), from_name="Kimdir"))
    qosh(150004, 1, "Eski e'lon", yosh=3 * 86400)
    qosh(150005, 1, "Rasm ostidagi yozuv", media=types.MessageMediaPhoto(photo=types.Photo(id=9, access_hash=1, file_reference=b"r", date=datetime.datetime.now(UTC), dc_id=2, sizes=[types.PhotoSize("m", 320, 240, 900)])))
    qosh(150006, 1, "Buyurtmangiz qabul qilindi", reply_markup=tugmalar())
    await b._h_yangi(kelgan(150007, 1, "Qachon keladi?"))
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Qachon keladi'))")

    # --- menyu bandlari
    v = await w.js("""const r = []; for (const t of ['Yetkazib berish', 'Qachon keladi', 'uzatilgan', 'Rasm ostidagi']) { r.push(await xmenyu(t)); tug($q('.km'), 'Escape'); await kut(20); } return r""")
    belgi("xabar menyusi: bot xabarida tahrirlash va o'chirish bor, odam yozganida yo'q, uzatilganida faqat o'chirish", v == [
        ["Javob berish", "Tahrirlash", "Uzatish…", "Nusxa olish", "Tayyor javob qilib saqlash", "Tanlash", "O'chirish"], ["Javob berish", "Uzatish…", "Nusxa olish", "Tayyor javob qilib saqlash", "Tanlash"],
        ["Javob berish", "Uzatish…", "Nusxa olish", "Tayyor javob qilib saqlash", "Tanlash", "O'chirish"],
        ["Javob berish", "Tahrirlash", "Uzatish…", "Matnidan nusxa olish", "Rasmdan nusxa olish", "Rasmni saqlash", "Tayyor javob qilib saqlash", "Tanlash", "O'chirish"]], "%s" % v)

    # --- boshlash: yozib turilgan javob va uning «javob»i saqlanib turadi
    await w.js("await xmenyu('Qachon keladi', 'Javob berish')")
    await w.yur("=Hozir ", "Ctrl+KeyB", "=aniqlayman")
    a = [await w.js("return hol()")]
    await w.js("await xmenyu('Yetkazib berish', 'Tahrirlash')")
    a += [await w.js("return [...hol(), $q('.biriktir').disabled]")]
    await w.rasm("1_tahrir")
    await w.bos("Escape")
    a += [await w.js("return [...hol(), $q('.biriktir').disabled, $h('.parda').length]")]
    QOR = ["Hozir aniqlayman ⟦b 6 10⟧", "Yuborish", "Javob: Qachon keladi?", "matn"]
    TAH = ["Yetkazib berish 2 kun ichida ⟦b 16 5⟧", "Saqlash", "Tahrirlash: Yetkazib berish 2 kun ichida", "matn"]
    belgi("tahrirlash: matn bezagi bilan maydonga tushadi; Esc bosilsa yozib turilgan javob o'z joyiga qaytadi", a == [QOR, TAH + [True], QOR + [False, 0]], "%s" % a)

    # --- o'zgartirib saqlash
    n = len(s.tahrir)
    await w.js("await xmenyu('Yetkazib berish', 'Tahrirlash')")
    await w.yur("End", "Ctrl+Shift+ArrowLeft", "Backspace", "=ichida bepul", "Enter")
    ok = await F.kutil(lambda: len(s.tahrir) > n)
    v = await w.js("await kutil(() => xab('bepul')); await kutil(() => $q('#yubt').textContent === 'Yuborish'); const e = xab('bepul'); return [e.querySelector('.matn').innerHTML, e.querySelector('.ost').textContent.includes('tahrirlangan'), ...hol()]")
    r = s.tahrir[-1]
    belgi("Enter — saqlaydi: xabar o'sha joyda o'zgaradi, belgisi Telegram'dagidek (tugmasiz xabarda chiqmaydi), maydonga yozib turilgan javob qaytadi", ok and (r.id, r.message) == (150001, "Yetkazib berish 2 kun ichida bepul")
          and T.qisqa(r.entities) == [("Bold", 16, 5)] and v == ["Yetkazib berish <b>2 kun</b> ichida bepul", False] + QOR and not s.yuborildi, "%s" % v)
    await w.js("await xmenyu('bepul', 'Tahrirlash')")
    await w.bos("Enter")
    a = [await w.js("return hol()")]
    await w.js("await xmenyu('bepul', 'Tahrirlash')")
    await w.yur("= x", "Backspace*2", "Enter")
    a += [await w.js("await kut(100); return hol()")]
    belgi("hech narsa o'zgarmagan bo'lsa Enter shunchaki yopadi, Telegram'ga so'rov ketmaydi", a == [QOR, QOR] and len(s.tahrir) == n + 1, "%s" % a)

    # --- bekor qilish: o'zgartirilgan matn so'ralmasdan yo'qolmaydi
    await w.js("await xmenyu('bepul', 'Tahrirlash')")
    await w.yur("=!!", "Escape")
    a = [await w.js("await kutil(savol); return savol()")]
    await w.bos("Escape")
    a += [await w.js("await kut(40); return [savol(), hol()[0], fok()]")]
    await w.js("$q('#javobq .ikon').click(); await kutil(savol)")
    await w.bos("Enter")
    a += [await w.js("await kut(40); return [savol(), ...hol()]")]
    belgi("Esc yoki ✕: o'zgarish bo'lsa so'raladi, «Yo'q» desa davom etadi, tasdiqlansa tashlab yuboriladi", a == [
        ["Tahrirni bekor qilasizmi?", "Ha, bekor qilish"], [None, "Yetkazib berish 2 kun ichida bepul!! ⟦b 16 5⟧", "matn"], [None] + QOR] and len(s.tahrir) == n + 1, "%s" % a)

    # --- boshqa suhbatga o'tib qaytish
    await w.js("await xmenyu('Buyurtmangiz', 'Tahrirlash')")
    await w.yur("=. Rahmat", "Alt+ArrowDown")
    a = [await w.js("await kutil(() => kim() !== 'Dilnoza' && $q('#matn')); return [hol()[0], hol()[1], $q('.biriktir').disabled]")]
    await w.yur("Alt+ArrowUp")
    a += [await w.js("await kutil(() => kim() === 'Dilnoza' && xab('Buyurtmangiz')); $q('#matn').focus(); return hol()")]
    await w.js("$q('#botbosh button[title=\"Statistika\"]').click(); await kutil(() => $q('#statb'))")
    await w.bos("Escape")
    a += [await w.js("await kutil(() => $q('#sbosh') && $h('.xq').length); $q('#matn').focus(); return hol()")]
    n = len(s.tahrir)
    await w.bos("Enter")
    await F.kutil(lambda: len(s.tahrir) > n)
    a += [await w.js("await kutil(() => $q('#yubt').textContent === 'Yuborish'); return [hol()[0], xab('qilindi. Rahmat').querySelectorAll('.tugmalar span').length]")]
    T2 = ["Buyurtmangiz qabul qilindi. Rahmat ⟦⟧", "Saqlash", "Tahrirlash: Buyurtmangiz qabul qilindi", "matn"]
    belgi("chala tahrir boshqa suhbat yoki statistikadan qaytganda ham turadi; xabar tugmalari saqlanadi", a == [[" ⟦⟧", "Yuborish", False], T2, T2, [QOR[0], 6]]
          and s.tahrir[-1].reply_markup is not None, "%s" % a)

    # --- Telegram ruxsat bermaydigan xabar, boshqa joyda o'zgargan matn
    v = await w.js("await xmenyu('Asosiy menyu', 'Tahrirlash'); await kutil(xabarcha); return [xabarcha().includes('pastki klaviatura'), ...hol()]")
    belgi("tahrirlab bo'lmaydigan xabarda sababi darrov aytiladi, yozib turilgan javob qaytadi", v == [True] + QOR, "%s" % v)
    s.xabar[150001].message, s.xabar[150001].entities = "Yetkazib berish bugun", None
    v = await w.js("await xmenyu('bepul', 'Tahrirlash'); await kutil(() => mat().includes('bugun')); return [...hol(), !!xab('Yetkazib berish bugun')]")
    await w.bos("Escape")
    belgi("bot xabarini o'zi o'zgartirgan bo'lsa tahrir eng yangi matndan boshlanadi", v == ["Yetkazib berish bugun ⟦⟧", "Saqlash", "Tahrirlash: Yetkazib berish bugun", "matn", True], "%s" % v)

    # --- sekin aloqa va xato
    await w.js("await xmenyu('berish bugun', 'Tahrirlash'); await kut(60)")
    s.kech, n = 0.35, len(s.tahrir)
    await w.yur("= soat 18 da", "Enter*2", "=zzz", "Escape")
    a = [await w.js("return [mat(), $q('#yubt').textContent, $q('#yubt').disabled, $q('#matn').readOnly, savol()]")]
    a += [await w.js("await kutil(() => $q('#yubt').textContent === 'Yuborish'); return [hol()[0], fok(), !!xab('soat 18 da')]")]
    s.kech = 0.0
    belgi("saqlanayotganda maydon qulflanadi: ikki marta ketmaydi, ortiqcha harf qo'shilmaydi, keyin kursor qaytadi", a == [["Yetkazib berish bugun soat 18 da ⟦⟧", "Saqlanmoqda…", True, True, None], [QOR[0], "matn", True]]
          and len(s.tahrir) == n + 1, "%s" % a)
    s.xatolar = [("EditMessage", errors.FloodWaitError(request=None, capture=40))]
    await w.js("toza(); await xmenyu('soat 18 da', 'Tahrirlash'); await kut(60)")
    await w.yur("= aniq", "Enter")
    a = [await w.js("await kutil(xabarcha); return [xabarcha(), ...hol(), $q('#matn').readOnly]")]
    await w.yur("=!", "Enter")
    a += [await w.js("await kutil(() => xab('aniq!')); await kut(40); return hol()")]
    belgi("saqlanmasa sababi aytiladi va yozilgani joyida qoladi, yana Enter bosilsa o'tadi", a == [
        ["Telegram 40 soniya kutishni so'radi.", "Yetkazib berish bugun soat 18 da aniq ⟦⟧", "Saqlash", "Tahrirlash: Yetkazib berish bugun soat 18 da", "matn", False], QOR], "%s" % a)
    s.kech, n = 0.3, len(s.tahrir)
    await w.js("await xmenyu('aniq!', 'Tahrirlash'); await kut(350)")
    await w.yur("=!", "Enter", "Alt+ArrowDown", "Ctrl+KeyK")
    ok = await F.kutil(lambda: len(s.tahrir) > n)
    v = await w.js("await kut(400); const r = [kim() !== 'Dilnoza', fok(), hol()[0], hol()[1]]; await och('Dilnoza'); $q('#matn').focus(); return [...r, ...hol(), !!xab('aniq!!')]")
    s.kech = 0.0
    belgi("saqlab darrov boshqa suhbatga o'tilsa ham saqlanadi, kursor tortib olinmaydi", ok and v == [True, "q", " ⟦⟧", "Yuborish"] + QOR + [True], "%s" % v)

    # --- fayl, javob tugmalari tahrirda ishlamaydi
    await w.js("await xmenyu('aniq!!', 'Tahrirlash'); await kut(60)")
    await w.bos("Ctrl+ArrowUp", "Ctrl+KeyO")
    v = await w.js("""toza(); const p = quy([await rasm(40, 40, 'red', 'image.png')]); await kut(60); const r = [p, !!$q('.bk'), xabarcha().includes('Tahrirlash paytida')];
      const d = new DataTransfer(); d.items.add(await rasm(40, 40, 'red', 'a.png')); $q('#suhbat').dispatchEvent(new DragEvent('dragenter', {dataTransfer: d, bubbles: true, cancelable: true})); return [...r, !!$q('.tashla'), ...hol()]""")
    await w.bos("Escape")
    belgi("tahrir paytida fayl qo'shib bo'lmaydi va javob belgilanmaydi", v[:4] == [True, False, True, False] and v[5:7] == ["Saqlash", "Tahrirlash: Yetkazib berish bugun soat 18 da aniq!!"], "%s" % v)

    # --- rasm izohi bo'sh qolishi mumkin, matnli xabar esa o'chirishni so'raydi
    await w.js("await xmenyu('Rasm ostidagi', 'Tahrirlash'); await kut(60)")
    n = len(s.tahrir)
    await w.bos("Ctrl+KeyA", "Delete")
    v = await w.js("return [getComputedStyle($q('#matn'), '::before').content.includes('Izoh'), $q('#javobq span').textContent]")
    await w.bos("Enter")
    ok = await F.kutil(lambda: len(s.tahrir) > n)
    v += await w.js("await kutil(() => !xab('Rasm ostidagi')); await kut(40); return [!!xab('Rasm ostidagi'), $h('.xq .rasmq').length, hol()[0]]")
    belgi("rasm izohini butunlay olib tashlash mumkin", ok and s.tahrir[-1].message == "" and v == [True, "Rasm · Rasm ostidagi yozuv", False, 1, QOR[0]], "%s" % v)
    await w.js("await xmenyu('aniq!!', 'Tahrirlash'); await kut(60)")
    n = len(s.tahrir)
    await w.bos("Ctrl+KeyA", "Delete", "Enter")
    a = [await w.js("await kutil(savol); return savol()")]
    await w.bos("Enter")
    a += [await w.js("await kut(60); return [savol(), ...hol().slice(0, 2)]")]
    await w.bos("Escape", "Enter")
    a += [await w.js("await kut(60); return hol()")]
    belgi("matnli xabar bo'sh qolsa — xabarning o'zini o'chirish so'raladi (Enter hech narsani o'chirmaydi)", a == [["Xabarni o'chirish", "Bekor qilish"], [None, " ⟦⟧", "Saqlash"], QOR]
          and len(s.tahrir) == n and not s.ochirish, "%s" % a)

    # --- o'chirish
    v = await w.js("await xmenyu('Buyurtmangiz', \"O'chirish\"); await kutil(savol); return [...savol(), $q('.parda p').textContent.includes('chatidan ham')]")
    await w.rasm("2_ochirish")
    await w.bos("Enter")
    v += [len(s.ochirish)]
    v += await w.js("await xmenyu('Buyurtmangiz', \"O'chirish\"); await kutil(savol); $h('.parda .tugma').pop().click(); await kutil(() => xab('Buyurtmangiz').querySelector('.ochgan')); const e = xab('Buyurtmangiz'); ong(e.querySelector('.pufak')); await kut(30); const m = bandlar()[0]; tug($q('.km'), 'Escape'); return [e.querySelector('.ost').textContent.includes(\"o'chirilgan\"), m, ...hol()]")
    belgi("o'chirish: avval so'raydi (Enter — bekor), keyin suhbatdoshda ham o'chadi, ilovada belgisi bilan qoladi", v == ["Xabarni o'chirish", "Bekor qilish", True, 0, True, ["Nusxa olish", "Tayyor javob qilib saqlash", "Tanlash"]] + QOR
          and s.ochirish == [([150006], True)], "%s %s" % (v, s.ochirish))
    v = await w.js("await xmenyu(\"Eski e'lon\", \"O'chirish\"); await kutil(savol); const r = [...savol(), $q('.parda p').textContent.includes('48 soat')]; document.activeElement.click(); await kut(80); return [...r, ...hol().slice(0, 3)]")
    await w.bos("Escape")
    belgi("48 soatdan eski xabar: nega bo'lmasligi aytiladi, o'rniga tahrirlash taklif qilinadi", v == ["Bu xabarni o'chirib bo'lmaydi", "Tahrirlash", True, "Eski e'lon ⟦⟧", "Saqlash", "Tahrirlash: Eski e'lon"]
          and len(s.ochirish) == 1, "%s" % v)
    s.xatolar = [("DeleteMessages", errors.MessageDeleteForbiddenError(request=None))]
    v = await w.js("toza(); await xmenyu('uzatilgan', \"O'chirish\"); await kutil(savol); $h('.parda .tugma').pop().click(); await kutil(xabarcha); return [xabarcha().includes('48 soat'), !!xab('uzatilgan').querySelector('.ochgan')]")
    belgi("Telegram o'chirmasa sababi aytiladi, xabar «o'chirilgan» bo'lib qolmaydi", v == [True, False], "%s" % v)

    # --- tahrirlanayotgan xabarni bot o'chirib yubordi
    qosh(150010, 1, "Vaqtincha xabar")
    await w.js("await kutil(() => xab('Vaqtincha')); await xmenyu('Vaqtincha', 'Tahrirlash'); await kut(80); toza()")
    b._belgilandi(b.baza.ochirilgan([150010]))
    v = await w.js("await kutil(xabarcha); return [xabarcha(), ...hol()]")
    qosh(150011, 1, "Yana vaqtincha")
    await w.js("await kutil(() => xab('Yana vaqtincha')); await xmenyu('Yana vaqtincha', 'Tahrirlash'); await kut(60)")
    await w.yur("= emas")
    b._belgilandi(b.baza.ochirilgan([150011]))
    v += await w.js("await kutil(() => xab('Yana vaqtincha').querySelector('.ochgan')); await kut(60); return hol().slice(0, 2)")
    await w.bos("Escape")
    await w.js("await kutil(savol)")
    await w.bos("Enter")
    belgi("tahrirlanayotgan xabar o'chib ketsa tahrir yopiladi, yozib qo'yilgan narsa bo'lsa — yo'qolmaydi", v == ["Bu xabar o'chirilgan."] + QOR + ["Yana vaqtincha emas ⟦⟧", "Saqlash"], "%s" % v)

    # --- ↑ bo'sh maydonda: qo'lda yozilgan oxirgi xabar
    await w.bos("Ctrl+KeyA", "ArrowUp")
    a = [await w.js("const r = hol()[1]; return r")]
    await w.bos("Escape", "Ctrl+KeyA", "Delete", "ArrowUp")
    a += [await w.js("await kut(80); return [...hol(), $h('.xq.topilgan').map(e => e.querySelector('.matn').textContent)]")]
    await w.bos("Escape")
    s0 = len(s.yuborildi)
    await w.yur("=Yana savolingiz bormi", "Enter")
    await F.kutil(lambda: len(s.yuborildi) > s0)
    await w.js("await kutil(() => mat() === ' ⟦⟧' && xab('Yana savolingiz')); await kut(60)")
    await w.yur("ArrowUp", "=?", "Enter")
    a += [await w.js("await kutil(() => xab('bormi?')); await kut(40); return hol()")]
    belgi("bo'sh maydonda ↑ — o'zingiz yozgan oxirgi xabar tahrirga olinadi (bot dasturi yuborganlari emas); matn bor bo'lsa ↑ — kursor", a[0] == "Yuborish" and a[1] ==
          ["Yetkazib berish bugun soat 18 da aniq!! ⟦⟧", "Saqlash", "Tahrirlash: Yetkazib berish bugun soat 18 da aniq!!", "matn", ["Yetkazib berish bugun soat 18 da aniq!!"]]
          and a[2] == [" ⟦⟧", "Yuborish", "", "matn"] and s.tahrir[-1].message == "Yana savolingiz bormi?", "%s" % a)
    n = await w.js("await och('Aziz'); $q('#matn').focus(); await kutil(pastda); return $q('#xabarlar').scrollTop")
    await w.bos("ArrowUp")
    v = await w.js("await kut(60); return [Math.round(%s - $q('#xabarlar').scrollTop), ...hol().slice(1, 3)]" % n)
    belgi("qo'lda yozilgani bo'lmasa ↑ avvalgidek yozishmani suradi", v == [60, "Yuborish", ""], "%s" % v)

    # --- xabar ketayotganda, yozishmaning eski joyida, uzun matnda
    await w.js("await och('Dilnoza'); $q('#matn').focus()")
    T.Telegram.kechik = 0.0
    asl = s.send_message

    async def sekin(*a, **k):
        await asyncio.sleep(0.5)
        return await asl(*a, **k)
    s.send_message = sekin
    await w.yur("=ketmoqda", "Enter")
    v = await w.js("toza(); await xmenyu('bormi?', 'Tahrirlash'); const r = [xabarcha().includes('hali ketyapti'), hol()[1]]; await kutil(() => mat() === ' ⟦⟧'); return [...r, hol()[0], !!(await kutil(() => xab('ketmoqda')))]")
    s.send_message = asl
    belgi("oldingi xabar ketib bo'lmaguncha tahrir boshlanmaydi: matnlar aralashib ketmaydi", v == [True, "Yuborish", " ⟦⟧", True], "%s" % v)
    qosh(150020, 0, "Uzun e'lon. " + "Bu gap takrorlanadi. " * 40)
    v = await w.js("await och('Aziz'); await kutil(() => xab(\"Uzun e'lon\") && pastda()); await xmenyu(\"Uzun e'lon\", 'Tahrirlash'); await kut(80); const r = [pastda(), Math.round($q('#matn').getBoundingClientRect().height)]; $q('#matn').focus(); return r")
    await w.bos("Escape")
    v += await w.js("await kut(80); return [pastda()]")
    belgi("maydon kattalashganda ham oxirgi xabar ko'rinib turadi", v == [True, 160, True], "%s" % v)
    await w.js("$q('#matn').blur()")
    await w.bos("Ctrl+KeyF")
    await w.yur("=eski savol 13", "Enter")
    await w.js("await kutil(() => $q('.xq.topilgan'))")
    x = B.och(b.db_yol).execute("SELECT id FROM messages WHERE peer=? AND text='eski savol 13'", (P[0],)).fetchone()[0]
    s.qosh(x, 0, "eski savol 13")
    v = await w.js("await xmenyu('eski savol 13', 'Tahrirlash'); await kut(60); return hol().slice(0, 2)")
    await w.yur("=!", "Enter")
    v += [await w.js("return !!(await kutil(() => xab('eski savol 13!') && $q('#yubt').textContent === 'Yuborish'))")]
    belgi("qidiruvdan topilgan eski xabar ham tahrirlanadi va joyida yangilanadi", v == ["eski savol 13 ⟦⟧", "Saqlash", True], "%s" % v)
    await w.bos("Escape")

    # --- ulanish uzilib qaytishi, ilova yangilanishi
    await w.js("await och('Dilnoza'); await xmenyu('bormi?', 'Tahrirlash'); await kut(60)")
    await w.yur("=!")
    b.holat = "ulanmoqda"
    b._bildir({P[1]})
    v = [await w.js("await kutil(() => !$q('#matn')); return $q('.yozyoq').textContent.includes('ulanmagan')")]
    b.holat = "tayyor"
    b._bildir({P[1]})
    v += [await w.js("await kutil(() => $q('#matn')); $q('#matn').focus(); return hol().slice(0, 2)")]
    await w.bos("Ctrl+KeyA", "Delete")
    asl_v, I._oyna_versiya = I._oyna_versiya, lambda: 12345
    await w.js("window.__belgi = 1")
    b._bildir({P[2]})
    v += [await w.js("await kut(1600); return window.__belgi === 1 && hol()[1]")]
    await w.bos("Escape")
    await w.js("await kutil(savol)")
    await w.bos("Enter")
    b._bildir({P[3]})
    for _ in range(60):
        if await w.js("return window.__belgi === undefined && document.readyState === 'complete'"):
            break
        await asyncio.sleep(0.1)
    v += [await w.js("return window.__belgi === undefined")]
    I._oyna_versiya = asl_v
    belgi("aloqa uzilib qaytsa ham chala tahrir turadi; ilova yangilansa oyna tahrir tugaguncha o'zini qayta yuklamaydi", v == [True, ["Yana savolingiz bormi?! ⟦⟧", "Saqlash"], "Saqlash", True], "%s" % v)


async def q_tayyor(w, b, s):
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); $q('#matn').focus()")

    # --- birinchi tayyor javob: chaqmoq tugmasi, oynacha, bezak va {ism}
    v = await w.js("$q('#tjt').click(); await kut(60); const r = [tjr(), $q('.tjy').textContent.startsWith(\"Hali tayyor javob yo'q\"), document.activeElement === $q('#tj input'), $q('#tjt').getAttribute('aria-expanded')]; $q('#tj .tugma').click(); await kut(40); return [...r, $q('.parda h3').textContent, document.activeElement.placeholder]")
    await w.yur("=Salomlashish", "Enter", "Ctrl+KeyB", "=Assalomu alaykum", "Ctrl+KeyB", "=, {ism}! Sizga qanday yordam beray?")
    await w.rasm("3_oynacha")
    await w.bos("Ctrl+Enter")
    v += await w.js("await kutil(() => !$q('.parda')); return [tjr(), document.activeElement === $q('#tj input'), $q('.tjm span').textContent]")
    belgi("chaqmoq tugmasi ro'yxatni ochadi, bo'shida nima uchunligi yozilgan; yangi javob shu yerning o'zida qo'shiladi", v == [[], True, True, "true", "Yangi tayyor javob", "Nomi, masalan: Narxlar",
          ["*Salomlashish"], True, "Assalomu alaykum, {ism}! Sizga qanday yordam beray?"] and B.tayyorlar(b.oq)[0]["ent"] == [["b", 0, 16]], "%s" % v)
    await w.bos("Enter")
    a = [await w.js("return [...hol(), $q('#tj'), $q('#tjt').getAttribute('aria-expanded')]")]
    await w.bos("Ctrl+KeyZ")
    a += [await w.js("return mat()")]
    await w.bos("Ctrl+KeyY", "Enter")
    ok = await F.kutil(lambda: s.yuborildi)
    belgi("Enter — maydonga bezagi va ismi bilan qo'yadi (o'zi yuborilmaydi), Ctrl+Z qaytaradi, keyingi Enter yuboradi", a == [
        ["Assalomu alaykum, Dilnoza! Sizga qanday yordam beray? ⟦b 0 16⟧", "Yuborish", "", "matn", None, "false"], " ⟦⟧"] and ok and len(s.yuborildi) == 1
          and s.yuborildi[0][:2] == (P[1], "Assalomu alaykum, Dilnoza! Sizga qanday yordam beray?") and T.qisqa(s.bezak) == [("Bold", 0, 16)], "%s %s" % (a, s.yuborildi))

    # --- «/»
    for nom, matn in (("Yetkazib berish", "Toshkent bo'ylab bepul, viloyatlarga 25 000 so'm."), ("To'lov", "To'lovni karta orqali qilsangiz bo'ladi.\nKarta raqamini hozir yuboraman."),
                      ("Narxlar", "Narxlar ro'yxati: https://example.com/narx"), ("Komanda", "/start"), ("<img src=x onerror=window.XSS=1>", "<b>teg</b> {ISM}")):
        b.tayyor("yoz", nom=nom, matn=matn)
    await w.js("await kutil(() => mat() === ' ⟦⟧'); $q('#matn').focus()")
    await w.bos("Slash")
    a = [await w.js("await kutil(() => tjr() && tjr().length === 6); return [tjr(), fok(), $q('#tj input')]")]
    await w.rasm("4_royxat")
    await w.yur("=tolov")
    a += [await w.js("return [mat(), tjr()]")]
    await w.bos("Enter")
    a += [await w.js("return [mat(), tjr()]")]
    await w.bos("Ctrl+KeyA", "Delete")
    await w.yur("=/", "ArrowDown*2", "ArrowUp*4", "Tab")
    a += [await w.js("return [mat(), fok()]")]
    belgi("xabar boshida «/»: ro'yxat chiqadi, yozgan sari saralanadi (o' va ' belgisisiz ham), ↑ ↓ tanlaydi, Enter yoki Tab qo'yadi", a == [
        [["*Salomlashish", "Yetkazib berish", "To'lov", "Narxlar", "Komanda", "<img src=x onerror=window.XSS=1>"], "matn", None], ["/tolov ⟦⟧", ["*To'lov"]],
        ["To'lovni karta orqali qilsangiz bo'ladi.\nKarta raqamini hozir yuboraman. ⟦⟧", None], ["/start ⟦⟧", "matn"]], "%s" % a)
    n = len(s.yuborildi)
    await w.bos("Enter")
    ok = await F.kutil(lambda: len(s.yuborildi) > n)
    await w.js("await kutil(() => mat() === ' ⟦⟧')")
    await w.yur("=/start bosing", "Enter")
    ok = ok and await F.kutil(lambda: len(s.yuborildi) > n + 1)
    await w.js("await kutil(() => mat() === ' ⟦⟧')")
    await w.yur("=/kom", "Escape")
    a = [await w.js("return [...hol(), tjr(), kim()]")]
    await w.yur("=a", "Enter")
    ok = ok and await F.kutil(lambda: len(s.yuborildi) > n + 2)
    await w.js("await kutil(() => mat() === ' ⟦⟧')")
    await w.yur("=narxi 1/2", "Shift+Enter", "=/")
    a += [await w.js("return tjr()")]
    await w.bos("Ctrl+KeyA", "Delete", "Slash")
    a += [await w.js("return !!tjr()")]
    await w.bos("Backspace")
    a += [await w.js("return tjr()")]
    belgi("«/» bilan boshlangan oddiy matn ham yuborilaveradi; Esc faqat ro'yxatni yopadi; gap o'rtasidagi «/» ro'yxat ochmaydi", ok and [x[1] for x in s.yuborildi[n:]] == ["/start", "/start bosing", "/koma"]
          and a == [["/kom ⟦⟧", "Yuborish", "", "matn", None, "Dilnoza"], None, True, None], "%s %s" % (a, s.yuborildi[n:]))

    # --- chaqmoq tugmasi: kursor turgan joyga qo'yiladi, matnidan ham qidiradi
    await w.yur("=Salom! Keyin yozaman", "ArrowLeft*14")
    await w.js("$q('#tjt').click(); await kutil(tjr)")
    await w.yur("=viloyat 25")
    a = [await w.js("return tjr()")]
    await w.yur("=zzz")
    a += [await w.js("return [tjr(), $q('.tjy').textContent]")]
    await w.bos("Enter", "Backspace*3", "Enter")
    a += [await w.js("return [mat(), fok()]")]
    await w.bos("Ctrl+KeyZ")
    a += [await w.js("return mat()")]
    belgi("chaqmoq: matni bo'yicha ham topadi, kursor turgan joyga qo'shadi, yozib turilgani yo'qolmaydi", a == [["*Yetkazib berish"], [[], "Topilmadi."],
          ["Salom! Toshkent bo'ylab bepul, viloyatlarga 25 000 so'm. Keyin yozaman ⟦⟧", "matn"], "Salom! Keyin yozaman ⟦⟧"], "%s" % a)

    # --- yopilishi
    v = await w.js("""const r = [], och1 = async () => { $q('#tjt').click(); await kutil(tjr); }; const bosq = el => { el.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true})); el.click(); };
      await och1(); bosq($q('#tjt')); r.push(tjr()); await och1(); bosq($q('.xabarlar')); r.push(tjr()); await och1(); $q('#matn').dispatchEvent(new PointerEvent('pointerdown', {bubbles: true})); r.push(tjr()); await och1(); return r""")
    await w.bos("Escape")
    v += await w.js("return [tjr(), fok(), kim()]")
    await w.js("$q('#tjt').click(); await kutil(tjr)")
    await w.bos("Ctrl+KeyK")
    v += await w.js("return [tjr(), fok()]")
    # xabar yuborilgan suhbat ro'yxatning tepasiga chiqadi (1 soniyagacha) — keyin pastidagisiga o'tiladi
    await w.js("await kutil(() => $h('#royxat .qator')[0] === qat('Dilnoza')); $q('#tjt').click(); await kutil(tjr)")
    await w.bos("Alt+ArrowDown")
    v += await w.js("await kut(80); const r = [tjr(), kim() !== 'Dilnoza']; await och('Dilnoza'); $q('#matn').focus(); return [...r, mat()]")
    belgi("ro'yxat tashqariga bosilsa, Esc, qidiruv yoki boshqa suhbatga o'tilsa yopiladi", v == [None, None, None, None, "matn", "Dilnoza", None, "q", None, True, "Salom! Keyin yozaman ⟦⟧"], "%s" % v)

    # --- o'zgartirish, o'chirish, xatolar
    await w.js("$q('#tjt').click(); await kutil(() => tjr().length === 6); $h('.tjq .ikon')[3].click(); await kutil(savol)")
    a = [await w.js("return [$q('.parda h3').textContent, $q('.parda input').value, mat($q('.parda .matnq')), document.activeElement === $q('.parda .matnq')]")]
    await w.yur("= yangilandi", "Shift+Tab", "Ctrl+KeyA", "=salomlashish", "Ctrl+Enter")
    a += [await w.js("await kutil(xabarcha); const r = [xabarcha(), !!$q('.parda')]; toza(); return r")]
    await w.yur("Ctrl+KeyA", "=Narxlar 2027", "Ctrl+Enter")
    a += [await w.js("await kutil(() => !$q('.parda')); return [tjr()[3], $h('.tjm span')[3].textContent, document.activeElement === $q('#tj input')]")]
    belgi("qalamcha: nomi va matni o'zgaradi; bor nom berilsa aytiladi va oynacha ochiq qoladi", a == [["Tayyor javobni o'zgartirish", "Narxlar", "Narxlar ro'yxati: https://example.com/narx ⟦⟧", True],
          ["Bunday nomli tayyor javob bor.", True], ["Narxlar 2027", "Narxlar ro'yxati: https://example.com/narx yangilandi", True]], "%s" % a)
    await w.js("$h('.tjq .ikon')[4].click(); await kutil(savol)")
    await w.yur("=x", "Escape")
    a = [await w.js("await kutil(() => $h('.parda').length === 2); return savol()")]
    await w.bos("Escape")
    a += [await w.js("await kut(40); return [$h('.parda').length, mat($q('.parda .matnq'))]")]
    await w.bos("Escape", "Enter")
    a += [await w.js("await kut(40); return [$h('.parda').length, $h('.tjm span')[4].textContent]")]
    await w.js("$h('.tjq .ikon')[4].click(); await kutil(savol); $q('.parda .tugma.xavfli').click(); await kutil(() => $h('.parda').length === 2)")
    a += [await w.js("return savol()")]
    await w.bos("Enter")
    a += [await w.js("await kut(40); const r = $h('.parda').length; $q('.parda .tugma.xavfli').click(); await kutil(() => $h('.parda').length === 2); $h('.parda')[1].querySelector('.xavfli').click(); await kutil(() => !$q('.parda')); return [r, tjr()]")]
    belgi("saqlanmagan o'zgarish so'raladi; o'chirishda Enter — bekor, tasdiqlansa o'chadi", a == [["Saqlamasdan yopilsinmi?", "Ha, yopilsin"], [1, "/startx ⟦⟧"], [0, "/start"], ["«Komanda» o'chirilsinmi?", "Bekor qilish"],
          [1, ["*Salomlashish", "Yetkazib berish", "To'lov", "Narxlar 2027", "<img src=x onerror=window.XSS=1>"]]], "%s" % a)
    await w.bos("Escape")

    # --- xabardan saqlash
    b._yoz([s.qosh(160001, 1, "Ish vaqti: 9:00 dan 18:00 gacha", entities=[types.MessageEntityBold(0, 9)])])
    b._bildir({P[1]})
    v = await w.js("await kutil(() => xab('Ish vaqti')); await xmenyu('Ish vaqti', 'Tayyor javob qilib saqlash'); return [mat($q('.parda .matnq')), document.activeElement.placeholder]")
    await w.bos("Ctrl+Enter")
    v += await w.js("await kutil(xabarcha); const r = [xabarcha(), !!$q('.parda'), document.activeElement.placeholder]; toza(); return r")
    await w.yur("=Ish vaqti", "Ctrl+Enter")
    v += await w.js("await kutil(() => !$q('.parda') && xabarcha()); return [xabarcha().includes('«/»'), hol()[0]]")
    belgi("istalgan xabarni bezagi bilan tayyor javob qilib saqlash mumkin; nomsiz saqlanmaydi", v == ["Ish vaqti: 9:00 dan 18:00 gacha ⟦b 0 9⟧", "Nomi, masalan: Narxlar", "Tayyor javobga nom bering.", True,
          "Nomi, masalan: Narxlar", True, "Salom! Keyin yozaman ⟦⟧"] and B.tayyorlar(b.oq)[-1]["ent"] == [["b", 0, 9]], "%s" % v)

    # --- {ism}: ismsiz odam, bosh harfsiz {ISM}, teg yozilgan matn
    b.tayyor("yoz", nom="Ism o'rtada", matn="Hurmatli {ism}, buyurtma tayyor. Rahmat, {ism}!\n{ism}, kutamiz", bezak=[["b", 0, 14], ["i", 48, 5]])
    b.baza.c.execute("UPDATE users SET first_name=NULL, last_name=NULL WHERE id=?", (P[4],))
    b.baza.c.commit()
    b._bildir({P[4]})
    await w.js("await kutil(() => qat('@odam_4'))")
    a = []
    for i in (0, 4):
        await w.js("await och(%s); $q('#matn').focus()" % json.dumps("@odam_4" if i else "Aziz"))
        await w.yur("=/ism")
        await w.js("await kutil(tjr)")
        await w.bos("Enter")
        a += [await w.js("return mat()")]
        await w.yur("Ctrl+KeyA", "Delete", "=/<img", "Enter")
        a += [await w.js("const r = mat(); $q('#matn').value = ''; $q('#matn').dispatchEvent(new Event('input')); return r")]
    belgi("{ism} o'rniga suhbatdoshning ismi tushadi, ismi yo'q bo'lsa vergul bilan birga tushib qoladi, bezak joyi adashmaydi", a == [
        "Hurmatli Aziz, buyurtma tayyor. Rahmat, Aziz!\nAziz, kutamiz ⟦b 0 13, i 46 4⟧", "<b>teg</b> Aziz ⟦⟧",
        "Hurmatli, buyurtma tayyor. Rahmat!\nkutamiz ⟦b 0 8⟧", "<b>teg</b> ⟦⟧"], "%s" % a)

    # --- uzun ro'yxat, tor oyna, tahrir paytida
    for n in range(40):
        b.tayyor("yoz", nom="Javob %02d" % n, matn="Uzun matn " * 30)
    await w.js("await och('Dilnoza'); $q('#matn').focus()")
    await w.yur("Ctrl+KeyA", "Delete", "=/")
    await w.js("await kutil(() => tjr().length === 47)")
    await w.bos("ArrowUp")
    v = [await w.js("const e = $q('.tjq.tanlangan').getBoundingClientRect(), q = $q('.tjr').getBoundingClientRect(), p = $q('#tj').getBoundingClientRect(); return [$q('.tjq.tanlangan b').textContent, e.bottom <= q.bottom + 1 && e.top >= q.top, p.top > 0 && p.bottom < $q('.yoz').getBoundingClientRect().top, $q('#tj').scrollWidth <= $q('#tj').clientWidth, Math.round(p.left) === Math.round($q('.yoz').getBoundingClientRect().left + 18)]")]
    await w.js("$h('.tjq')[45].click()")
    v += [await w.js("return [mat().startsWith('Uzun matn'), fok()]")]
    await w.bos("Ctrl+KeyA", "Delete")
    await w.cdp("Emulation.setDeviceMetricsOverride", width=560, height=620, deviceScaleFactor=1, mobile=False)
    v += [await w.js("$q('#tjt').click(); await kutil(tjr); await kut(60); const p = $q('#tj').getBoundingClientRect(); return [p.left >= 0 && p.right <= innerWidth && p.top >= 0, document.documentElement.scrollWidth <= innerWidth]")]
    await w.rasm("5_tor")
    await w.cdp("Emulation.setDeviceMetricsOverride", width=1280, height=860, deviceScaleFactor=1, mobile=False)
    await w.bos("Escape")
    belgi("uzun ro'yxat aylanadi, tanlangani ko'rinib turadi, sichqoncha bilan ham qo'yiladi; tor oynaga sig'adi", v == [["Javob 39", True, True, True, True], [True, "matn"], [True, True]], "%s" % v)
    await w.js("await kutil(() => innerWidth === 1280); await kut(150); await xmenyu('Ish vaqti', 'Tahrirlash'); await kut(60)")      # oyna o'lchami o'zgarsa menyu yopiladi
    await w.yur("Ctrl+KeyA", "=/")
    a = [await w.js("return [tjr(), hol()[1]]")]
    await w.bos("Ctrl+KeyA", "Delete")
    await w.js("$q('#tjt').click(); await kutil(tjr)")
    await w.yur("=tolov", "Enter")
    a += [await w.js("return hol()")]
    n = len(s.tahrir)
    await w.bos("Enter")
    ok = await F.kutil(lambda: len(s.tahrir) > n)
    belgi("tahrirlash paytida «/» — oddiy belgi, chaqmoq tugmasi esa ishlayveradi", ok and a[0] == [None, "Saqlash"] and a[1][0].startswith("To'lovni karta") and a[1][1:] == ["Saqlash", "Tahrirlash: Ish vaqti: 9:00 dan 18:00 gacha", "matn"]
          and s.tahrir[-1].message.startswith("To'lovni karta"), "%s" % a)


async def main():
    os.makedirs(S.PAPKA)
    b, s = yangi_bot()
    if S.QISM == "ichki":
        await ichki_sinov(b, s)
    il = I.Ilova(S.PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await api_sinovi(b, s)
    elif S.EDGE:
        w = T.Sahifa()
        await w.och()
        for y in (F.YORDAM, T.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await {"tahrir": q_tahrir, "tayyor": q_tayyor}[S.QISM](w, b, s)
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
