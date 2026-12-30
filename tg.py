# -*- coding: utf-8 -*-
"""Bot oynasi: Telegram tomoni (Telethon, MTProto).

Bot tokeni bilan kiriladi. Telegram botga «chatlar ro'yxati»ni bermaydi
(messages.getDialogs / getHistory faqat odamlar uchun), lekin messages.getMessages
botlarga ochiq, shaxsiy chat va oddiy guruh xabarlari esa bitta umumiy tartibda
raqamlanadi. Shuning uchun xabarlar id bo'yicha tepadan pastga o'qib chiqiladi va
har biridan suhbatdosh aniqlanadi.

Eski xabarlar asosan TEZKOR yo'l bilan olinadi — hodisalar tarixi bo'yicha (farq.py, 30.12.2026): so'rovda ≈100 ta xabar va
pastdagi limitga kirmaydi. Pastdagi yo'l — zaxira: tezkori yetmaydigan juda eski xabarlar va bo'sh qolgan raqamlar uchun.

Sinab aniqlangan (23.12.2026):
- bitta so'rovga 200 tagacha id (ortig'i kesiladi); parallel so'rovlar darrov FLOOD beradi;
- KATTA botda eski xabarlarni o'qishga Telegram kichik limit beradi: taxminan 200 ta xabar /
  30 s (≈6,7 xabar/s), boshida 300–500 ta zaxira bilan. Limit BOT bo'yicha umumiy: ilova uni
  tugatsa, jonli botning o'zi (Bot API) ham kutib qoladi — katta bir botda javoblar 29 s gacha
  kechikdi. Shuning uchun:
  * yangi xabarlar so'rovsiz, yangilanish (update) ichidan olinadi;
  * eski xabarlar limitning ~30% i bilan (TEZLIK), kichik bo'laklarda o'qiladi;
  * katta botda o'zi faqat oxirgi CHUQURLIK ta id o'qiladi, qolgani foydalanuvchi buyrug'i bilan;
  * FLOOD kelsa to'liq kutiladi va tezlik ikki baravar pasaytiriladi.
"""
import asyncio
import copy
import difflib
import glob
import hashlib
import itertools
import json
import logging
import os
import re
import secrets
import shutil
import sqlite3
import sys
import time
from types import SimpleNamespace

from telethon import TelegramClient, errors, events, functions, types, utils
from telethon.sessions import SQLiteSession

import baza as B
import farq
import profil
import yuklash
from baza import Baza, TokenKerak, Xato

log = logging.getLogger("botoyna")

BOLAK = 200                       # bitta so'rovdagi eng ko'p id
SKAN_BOLAK = 20                   # eski xabarlarni o'qishda bitta so'rovdagi id soni
DUM_BOLAK = 50                    # ehtiyot tekshiruvida tepadan yuqoriga qaraladigan id soni
DUM_KUT = 60                      # yangilanish kelmasa ham shuncha soniyada bir tekshiriladi
TEZLIK = 2.0                      # eski xabarlarni o'qish tezligi, xabar/s (o'lchangan limitning ~30%)
CHELAK = 100                      # kutmasdan, birdaniga o'qish mumkin bo'lgan xabarlar soni
TIN = 300                         # FLOOD dan keyin eski xabarlarni o'qish shuncha soniya to'xtaydi
FLOOD_QOSH = 5                    # Telegram so'ragan kutishga qo'shiladigan zaxira, s
CHUQURLIK = 20000                 # katta botda o'zi o'qiladigan oxirgi id lar soni (tezkor yo'lda ≈5 daqiqa)
YANA = 100000                     # «yana o'qish» buyrug'i shuncha id qo'shadi (tezkor yo'lda ≈20 daqiqa)
ORALIQ = 0.25                     # istalgan ikki so'rov orasidagi eng kam tanaffus, s
SOROV_KUT = 60                    # o'qishdagi bitta so'rovning javobi shuncha kutiladi, s; o'tsa aloqa uzilgan deb qayta uriniladi
ALOQA_TIN = 5.0                   # aloqa xatosidan keyin shu so'rovga qayta urinishgacha, s
MIJOZ_KUT = 150                   # Telethon ichidan ketadigan har bir so'rov (fayl bo'lagini yuklab olish ham) shundan uzoq kutilmaydi, s
ULAN_KUT = 30                     # uzilgan mijozni qayta ulash shuncha kutiladi, s; ulgurmasa urinish fonda davom etadi (yarim yo'lda bekor qilinmaydi)
ULAN_ENG = 150                    # fondagi qayta ulanish shundan uzoq cho'zilsa bekor qilinadi, s (qolgani «yarim ulangan» deb tuzatiladi)
YARIM_ORA = 600                   # «yarim ulangan» mijozni uzib-ulash ko'pi bilan shuncha soniyada bir marta
NOSOZ_TIN = (5.0, 15.0, 30.0, 60.0)   # Telegram serverining o'z nosozligida ketma-ket qayta urinishlar orasi, s
NOSOZ_URIN = 3                    # muhim (odam kutib turgan) so'rov nosozlikda shuncha urinishdan keyin tushunarli xato bilan qaytadi
QOROVUL_TIN = 30.0                # fon vazifasi vaqtinchalik aloqa xatosi bilan to'xtasa, shuncha soniyadan keyin davom etadi
FAYL_CHEGARA = 300 * 1024 * 1024  # bundan katta faylni yuklamaymiz
KESH_JAMI = 2 * 1024 ** 3         # ochib ko'rilgan rasm/fayllarning nusxalari (kesh) shundan oshsa, eng avval ochilganlari o'chiriladi
KESH_QOLADI = 0.75                # ...va chegaraning shu ulushigacha kamaytiriladi

# --- rasm va fayl yuborish
YUB_CHEGARA = 2000 * 1024 * 1024  # bitta fayl: Telegram 4000 ta 512 KB li bo'lakdan ortig'ini olmaydi
YUB_BOLAK = 512 * 1024            # bitta so'rovda ketadigan bo'lak
YUB_PARALLEL = 3                  # bir vaqtda yo'lda bo'ladigan bo'laklar
YUB_SONI = 30                     # bir yo'la biriktiriladigan fayllar
YUB_NAVBAT = 20                   # navbatda turadigan yuborishlar
YUB_ALBOM = 10                    # bitta albomdagi fayllar (Telegram chegarasi)
YUB_JOY = 300 * 1024 * 1024       # diskda kamida shuncha bo'sh joy qolsin
YUB_KUT = 60                      # Telegram bundan uzoq kutishni so'rasa kutilmaydi, xato ko'rsatiladi, s
YUB_URIN = 6                      # aloqa uzilganda bitta so'rovga urinishlar
YUB_QAYTA = 2.0                   # aloqa uzilgandan keyingi kutish, s (har urinishda uzayadi)
YUB_TIN = 1.0                     # bitta ishning albomlari orasidagi tanaffus, s
YUB_SOROV_KUT = 120               # yuborishdagi bitta so'rovning javobi shuncha kutiladi, s (512 KB li bo'lak sekin aloqada ham ulgursin)
MATN_MAKS = 4096                  # bitta xabar matni (Telegram chegarasi)
IZOH_MAKS = 1024                  # rasm yoki fayl ostidagi matn (Telegram chegarasi)
RASM_CHEGARA = 10 * 1024 * 1024   # «rasm» bo'lib yuboriladigan eng katta fayl (Telegram chegarasi)
MUQOVA_CHEGARA = 200 * 1024       # video muqovasi (Telegram chegarasi)
KESH_CHEGARA = 50 * 1024 * 1024   # yuborilgan fayl shundan katta bo'lsa keshda qoldirilmaydi
YUB_TUR = {"photo": 0, "video": 0, "audio": 1, "file": 2, "gif": 3, "voice": 4, "round": 5}     # tur -> qaysi albomga tushishi
YUB_YAKKA = (3, 4, 5)             # GIF, ovozli xabar va dumaloq video albomga tushmaydi, doim yakka ketadi
OVOZ_CHEGARA = 50 * 1024 * 1024   # ovozli xabar (yarim soatlisi ~7 MB)
DUMALOQ_CHEGARA = 20 * 1024 * 1024  # dumaloq video (bir daqiqalisi ~8 MB)
DUMALOQ_UZUN = 60                 # dumaloq videoning eng uzuni, s (Telegram chegarasi)
DUMALOQ_TOMON = 640               # ...va eng katta tomoni, piksel (Telegram chegarasi)

# --- yuborilgan xabarni tahrirlash va o'chirish
AMAL_KUT = 25                     # Telegram javobi shuncha kutiladi, s
TAHRIR_TUR = (None, "photo", "video", "gif", "audio", "voice", "file")      # matni yoki izohi o'zgartiriladigan turlar
OCHIR_MUDDAT = "Botlar faqat oxirgi 48 soat ichida yuborgan xabarini o'chira oladi."
SOROV_SAVOL, SOROV_VARIANT, SOROV_IZOH = 300, 100, 200     # so'rovnoma: savol, bitta variant va viktorina izohining uzunligi (Telegram chegaralari)
SOROV_KAM, SOROV_KOP = 2, 12      # so'rovnomadagi variantlar soni (Telegram chegarasi)
RID_MUDDAT = 600                  # javobi kelmay qolgan so'rovnoma/stikerning tasodifiy raqami shuncha soniya eslab turiladi
STIKER_TOPLAM = 30                # ilovada saqlanadigan stiker to'plamlari soni
STIKER_YANGI = 3600               # to'plam tarkibi shuncha soniyada bir marta Telegram'dan qayta so'raladi (fayl havolalari eskiradi)
STIKER_HAJM = 2 * 1024 * 1024     # oldindan ko'rish uchun yuklanadigan stiker faylining eng katta hajmi
STIKER_NOM_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
STIKER_HAVOLA_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:t|telegram)\.me/addstickers/([A-Za-z0-9_]+)/?(?:[?#].*)?|tg://addstickers/?\?set=([A-Za-z0-9_]+).*", re.I)
_RASTR = (types.PhotoSize, types.PhotoCachedSize, types.PhotoSizeProgressive)
KOP_MAKS = 100                    # bitta so'rovda uzatiladigan yoki o'chiriladigan xabarlar soni (Telegram chegarasi)
JV_TEK = 15                       # «Javobsiz» bo'limi shuncha soniyada bir tekshiriladi (javobsiz qolgan suhbat ro'yxatga o'zi chiqadi)
JV_OGOH_ORA = 600                 # «bot javob bermayapti» ogohlantirishlari orasi, s

KALIT_RE = re.compile(r"[0-9a-f]{32}")
MIME_RE = re.compile(r"[a-z0-9][a-z0-9.+-]{0,60}/[a-z0-9][a-z0-9.+-]{0,80}")


def _xatolar(*nomlar):
    return tuple(getattr(errors, n) for n in nomlar if hasattr(errors, n))


_TOKEN_XATO = _xatolar("AccessTokenInvalidError", "AccessTokenExpiredError")
_AUTH_XATO = _xatolar("AuthKeyUnregisteredError", "AuthKeyInvalidError", "SessionRevokedError",
                      "SessionExpiredError", "UserDeactivatedError", "UserDeactivatedBanError",
                      "AuthKeyDuplicatedError")
_API_XATO = _xatolar("ApiIdInvalidError", "ApiIdPublishedFloodError")
_ALOQA_XATO = (ConnectionError, OSError, asyncio.TimeoutError)
_NOSOZ_XATO = _xatolar("ServerError", "RpcCallFailError", "RpcMcgetFailError", "InterdcCallErrorError",
                       "InterdcCallRichErrorError", "TimedOutError")
_KUT_XATO = _xatolar("FloodWaitError", "FloodPremiumWaitError", "SlowModeWaitError")
_RASM_XATO = _xatolar("PhotoInvalidDimensionsError", "PhotoExtInvalidError", "PhotoInvalidError", "PhotoSaveFileInvalidError",
                      "PhotoContentTypeInvalidError", "ImageProcessFailedError")
_TUGMA_XATO = _xatolar("ReplyMarkupInvalidError", "ReplyMarkupTooLongError", "ButtonDataInvalidError", "ButtonUrlInvalidError",
                       "ButtonTypeInvalidError", "ButtonUserInvalidError", "ButtonUserPrivacyRestrictedError", "ButtonCopyTextInvalidError")
_OVOZ_XATO = _xatolar("VoiceMessagesForbiddenError", "ChatSendVoicesForbiddenError")


_YOQ = object()


def _nosozlik(e):
    """Telegram serverining o'z nosozligimi (vaqtinchalik: «internal issues», «No workers running» va h.k.).
    Telethon bunday xatoda so'rovni o'zi bir necha marta takrorlaydi va voz kechsa ValueError tashlaydi."""
    return isinstance(e, _NOSOZ_XATO) or (isinstance(e, ValueError) and "was unsuccessful" in str(e))


def _yarim_ulangan(c):
    """Mijoz «ulangan», lekin yangilanishlarni (yangi xabar, tahrir, o'chirish, ovoz) tinglaydigan vazifasi yo'q yoki to'xtagan.
    Shunday qoladi: connect() tarmoqqa ulanib, tinglovchini hali ishga tushirmasidan bekor qilinsa yoki tinglovchi Telethon
    ichidagi xato bilan to'xtasa. So'rovlar ishlayveradi, hodisalar esa kelmaydi."""
    try:
        if not c.is_connected():
            return False
        t = getattr(c, "_updates_handle", _YOQ)
    except Exception:
        return False
    if t is _YOQ:                           # sinovlardagi soxta mijoz
        return False
    return t is None or t.done()


def _xato_ol(f):
    """Fonda tugagan vazifaning xatosini «o'qib qo'yadi» (aks holda asyncio «Task exception was never retrieved» deb yozadi)."""
    if not f.cancelled():
        f.exception()


def _navbat_tozala(sender):
    """Javobi endi kutilmayotgan (bekor qilingan) so'rovlarni Telethon navbatidan olib tashlaydi. Telethon ularni o'zi
    tashlamaydi — aloqa tiklangach yuborib yuboradi: «ketmadi» deyilgan xabar keyinroq o'zicha ketib qolardi."""
    def tirik(s):
        if isinstance(s, (list, tuple)):
            return any(tirik(x) for x in s)
        f = getattr(s, "future", None)
        return f is None or not f.cancelled()
    try:
        d = sender._send_queue._deque
        q = [s for s in d if tirik(s)]
        if len(q) != len(d):
            d.clear()
            d.extend(q)
        p = sender._pending_state
        for k in [k for k, s in p.items() if not tirik(s)]:
            del p[k]
    except Exception:                       # Telethon'ning ichki tuzilishi o'zgargan bo'lsa — tozalashsiz ham ishlayveradi
        log.debug("Telethon navbatini tozalab bo'lmadi", exc_info=True)


class _Sessiya(SQLiteSession):
    """Telethon sessiyasi: ulanish kaliti va hodisalar holati. Telethon uni har daqiqada asosiy oqimda saqlaydi, odatdagi jurnalda esa bitta
    saqlash diskni bir necha marta kutadi — disk band payt ilova har daqiqada qotib-qotib qolardi. WAL da kutilmaydi
    (30.12.2026, bir xil band diskda: 312 ms o'rniga 0,4 ms)."""

    def _cursor(self):
        yangi = self._conn is None
        q = super()._cursor()
        if yangi and self.filename != ":memory:":
            try:
                q.execute("PRAGMA journal_mode=WAL")
                q.execute("PRAGMA synchronous=NORMAL")
            except sqlite3.OperationalError as e:           # fayl band: eskicha ham ishlayveradi
                log.debug("sessiya jurnali almashmadi: %r", e)
        return q


def _chegarala(c):
    """Mijozning har bir so'roviga vaqt chegarasi qo'yadi (MIJOZ_KUT).
    Sababi: Telethon qayta ulanayotgan paytda berilgan so'rov uning navbatida turadi; qayta ulanish muvaffaqiyatsiz tugasa, u faqat
    yuborib bo'lingan so'rovlarga xato qaytaradi, navbatdagisi esa abadiy javobsiz qoladi. 25.12.2026 da Telegram 2 soat ochilmay
    qolganda asosiy botning o'qish navbati shu tarzda 4 soat qulflanib turgan (ilova ochiq, lekin yangi xabar tushmaydi)."""
    asl = getattr(c, "_call", None)
    if asl is None:                         # sinovlardagi soxta mijoz
        return c

    async def chaqir(sender, *a, **k):
        try:
            return await asyncio.wait_for(asl(sender, *a, **k), MIJOZ_KUT)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            _navbat_tozala(sender)
            raise
    c._call = chaqir
    return c
_YOZ_XATO = _xatolar("PeerIdInvalidError", "UserIdInvalidError", "ChatWriteForbiddenError", "ChatIdInvalidError",
                     "ChatSendMediaForbiddenError", "ChatSendPhotosForbiddenError")


class AloqaXato(Xato):
    """Vaqtinchalik ulanish xatosi: internet yo'q, Telegram javob bermadi yoki kutishni so'radi. Bunda ilova o'zi qayta urinadi
    (ilova.py: Ilova.ulan). kut — Telegram so'ragan bo'lsa, eng kamida shuncha soniyadan keyin urinish mumkin."""

    def __init__(self, matn, kut=0):
        super().__init__(matn)
        self.kut = kut


def _ochildi(yol):
    """Keshdagi fayl yana ochildi: «oxirgi ochilgan» vaqti yangilanadi (o'zgargan vaqtiga tegilmaydi). Kesh to'lganda eng avval
    ochilgani birinchi o'chadi. Soatiga ko'pi bilan bir marta yoziladi."""
    try:
        st = os.stat(yol)
        if time.time() - st.st_atime > 3600:
            os.utime(yol, (time.time(), st.st_mtime))
    except OSError:
        pass


class _Toxtadi(Exception):
    """Eski xabarlarni o'qish so'rovi yuborilmasdan bekor qilindi (pauza bosildi)."""


def muddat(s):
    s = int(s)
    if s < 90:
        return "%d soniya" % s
    if s < 5400:
        return "%d daqiqa" % round(s / 60)
    return "%.1f soat" % (s / 3600)


def _telefon(t):
    r = "".join(ch for ch in str(t or "") if ch.isdigit())
    return ("+" + r) if r else None


def _matn(v):
    """Yangi qatlamlarda ba'zi maydonlar TextWithEntities."""
    return getattr(v, "text", v) or None


def _user(u):
    un = u.username
    if not un and getattr(u, "usernames", None):
        un = next((x.username for x in u.usernames if getattr(x, "active", True)), None)
    ph = u.photo if isinstance(u.photo, types.UserProfilePhoto) else None
    return {"id": u.id, "access_hash": None if u.min else u.access_hash,
            "first_name": u.first_name, "last_name": u.last_name, "username": un,
            "phone": _telefon(u.phone), "lang": u.lang_code, "is_bot": int(bool(u.bot)),
            "deleted": int(bool(u.deleted)), "premium": int(bool(getattr(u, "premium", False))),
            "photo_id": ph.photo_id if ph else None}


def _sorovnoma(p, r=None):
    """So'rovnoma -> tafsilot: savol, variantlar ([matn, ovozlar soni (noma'lum bo'lsa None), variant belgisi]), holati va natijasi."""
    ovoz = {bytes(a.option): a for a in (getattr(r, "results", None) or ())}
    info, v, togri = {"q": _matn(p.question) or "", "pid": str(p.id)}, [], []
    for i, a in enumerate(p.answers or ()):
        n = ovoz.get(bytes(a.option))
        v.append([_matn(a.text) or "", (n.voters or 0) if n is not None else (0 if ovoz else None), bytes(a.option).hex()])
        if n is not None and n.correct:
            togri.append(i)
    info["v"] = v
    if getattr(r, "total_voters", None) is not None:
        info["jami"] = r.total_voters
    for k, bor in (("quiz", p.quiz), ("kop", p.multiple_choice), ("ochiq", p.public_voters), ("yopiq", p.closed)):
        if bor:
            info[k] = 1
    if togri:
        info["togri"] = togri
    if getattr(r, "solution", None):
        info["izoh"] = r.solution
    return info


def _sorov_qosh(eski, yangi):
    """Yangi kelgan so'rovnoma tafsilotiga bazadagi eskisidan bu safar kelmagan qismlarni qo'shadi: to'g'ri javob va izohni
    Telegram botga har doim ham qaytarmaydi, qisqartirilgan natijada esa ovozlar soni bo'lmaydi."""
    if not isinstance(eski, dict) or eski.get("pid") != yangi.get("pid"):
        return yangi
    for k in ("togri", "izoh"):
        if k not in yangi and k in eski:
            yangi[k] = eski[k]
    ev, yv = eski.get("v") or [], yangi.get("v") or []
    if len(ev) == len(yv) and all(x[1] is None for x in yv) and any(len(x) > 1 and x[1] is not None for x in ev):
        for a, b in zip(yv, ev):
            a[1] = b[1]
        if "jami" not in yangi and "jami" in eski:
            yangi["jami"] = eski["jami"]
    return yangi


def _sorov_natija(eski, r):
    """So'rovnomaning o'zi kelmay, faqat natijasi kelgan yangilanish: ovozlar soni variant belgisi bo'yicha qo'yiladi."""
    yangi = json.loads(json.dumps(eski))
    ovoz = {bytes(a.option).hex(): a for a in (getattr(r, "results", None) or ())}
    togri = []
    for i, x in enumerate(yangi.get("v") or []):
        n = ovoz.get(x[2]) if len(x) > 2 else None
        if ovoz:
            x[1] = (n.voters or 0) if n is not None else 0
        if n is not None and n.correct:
            togri.append(i)
    if getattr(r, "total_voters", None) is not None:
        yangi["jami"] = r.total_voters
    if togri:
        yangi["togri"] = togri
    if getattr(r, "solution", None):
        yangi["izoh"] = r.solution
    return yangi


def _rasmli(d):
    """Hujjatning haqiqiy (rastr) kichik ko'rinishi bormi — chizma konturi (PhotoPathSize) hisobga kirmaydi."""
    return any(isinstance(t, _RASTR) for t in d.thumbs or ())


def _rasm_turi(data):
    """Rasm baytlari -> (mime, kengaytma); tanilmasa (None, None)."""
    b = bytes(data[:16])
    if b.startswith(b"RIFF") and b[8:12] == b"WEBP":
        return "image/webp", ".webp"
    if b.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if b.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    return None, None


def _media(md):
    """Qaytaradi: (tur, tafsilot)."""
    if md is None or isinstance(md, (types.MessageMediaEmpty, types.MessageMediaWebPage)):
        return None, None
    if isinstance(md, types.MessageMediaPhoto):
        eng = None
        p = md.photo
        if isinstance(p, types.Photo):
            for s in p.sizes:
                w, hh = getattr(s, "w", 0), getattr(s, "h", 0)
                if w and hh and (eng is None or w * hh > eng[0] * eng[1]):
                    eng = (w, hh)
        return "photo", ({"w": eng[0], "h": eng[1]} if eng else None)
    if isinstance(md, types.MessageMediaDocument):
        d = md.document
        if not isinstance(d, types.Document):
            return "file", None
        info = {"size": d.size, "mime": d.mime_type}
        stiker = gif = video = dumaloq = ovoz = audio = False
        for a in d.attributes:
            if isinstance(a, types.DocumentAttributeFilename):
                info["name"] = a.file_name
            elif isinstance(a, types.DocumentAttributeSticker):
                stiker = True
                if a.alt:
                    info["emoji"] = a.alt
                if isinstance(a.stickerset, types.InputStickerSetID):       # qaysi to'plamdan: «To'plamini qo'shish» uchun
                    info["tp"] = [str(a.stickerset.id), str(a.stickerset.access_hash)]
            elif isinstance(a, types.DocumentAttributeImageSize):
                info.setdefault("w", a.w)
                info.setdefault("h", a.h)
            elif isinstance(a, types.DocumentAttributeAnimated):
                gif = True
            elif isinstance(a, types.DocumentAttributeVideo):
                video, dumaloq = True, bool(a.round_message)
                info["dur"] = int(a.duration or 0)
                info["w"], info["h"] = a.w, a.h
            elif isinstance(a, types.DocumentAttributeAudio):
                audio, ovoz = True, bool(a.voice)
                info["dur"] = int(a.duration or 0)
                if a.title:
                    info["title"] = a.title
                if a.performer:
                    info["performer"] = a.performer
        tur = ("sticker" if stiker else "gif" if gif else "round" if dumaloq else "video" if video
               else "voice" if ovoz else "audio" if audio else "file")
        if d.thumbs and (tur != "sticker" or _rasmli(d)):
            info["thumb"] = 1
        return tur, info
    if isinstance(md, types.MessageMediaContact):
        nom = " ".join(x for x in (md.first_name, md.last_name) if x).strip()
        return "contact", {"phone": _telefon(md.phone_number), "name": nom or None,
                           "uid": md.user_id or None}
    if isinstance(md, (types.MessageMediaGeo, types.MessageMediaGeoLive, types.MessageMediaVenue)):
        g = md.geo
        info = {}
        if isinstance(g, types.GeoPoint):
            info = {"lat": round(g.lat, 6), "lon": round(g.long, 6)}
        if getattr(md, "title", None):
            info["title"] = md.title
        if getattr(md, "address", None):
            info["address"] = md.address
        return "geo", info or None
    if isinstance(md, types.MessageMediaPoll):
        return "poll", _sorovnoma(md.poll, md.results)
    if isinstance(md, types.MessageMediaDice):
        return "dice", {"emoji": md.emoticon, "value": md.value}
    if isinstance(md, types.MessageMediaInvoice):
        return "invoice", {"title": md.title, "sum": md.total_amount, "cur": md.currency}
    if isinstance(md, types.MessageMediaGame):
        return "game", {"title": md.game.title}
    return "other", {"t": type(md).__name__.replace("MessageMedia", "")}


_XIZMAT = {
    "ChatCreate": "guruh yaratildi",
    "ChatAddUser": "a'zo qo'shildi",
    "ChatDeleteUser": "a'zo chiqdi",
    "ChatJoinedByLink": "havola orqali qo'shildi",
    "ChatEditPhoto": "guruh rasmi o'zgardi",
    "ChatDeletePhoto": "guruh rasmi olib tashlandi",
    "PinMessage": "xabar qadaldi",
    "ChatMigrateTo": "guruh superguruhga aylandi (keyingi xabarlar bu yerda ko'rinmaydi)",
    "BotAllowed": "botga yozishga ruxsat berildi",
    "HistoryClear": "tarix tozalandi",
    "ScreenshotTaken": "skrinshot olindi",
    "WebViewDataSentMe": "Mini App ma'lumot yubordi",
    "WebViewDataSent": "Mini App ma'lumot yubordi",
    "RequestedPeer": "tanlangan chat yuborildi",
    "RequestedPeerSentMe": "tanlangan chat yuborildi",
}


def _xizmat(a):
    n = type(a).__name__.replace("MessageAction", "")
    if n == "ChatEditTitle":
        return "guruh nomi o'zgardi: %s" % a.title
    if n in ("PaymentSentMe", "PaymentSent"):
        return "to'lov qilindi: %s %s" % (("%.2f" % (a.total_amount / 100)).rstrip("0").rstrip("."),
                                         a.currency)
    if n in ("WebViewDataSentMe",) and getattr(a, "text", None):
        return "Mini App ma'lumot yubordi: %s" % a.text
    return _XIZMAT.get(n, n)


def _tugma(rm):
    if isinstance(rm, types.ReplyInlineMarkup):
        return [[b.text for b in q.buttons][:8] for q in rm.rows][:12] or None
    return None


_BEZAK = {"Bold": "b", "Italic": "i", "Underline": "u", "Strike": "s", "Code": "c", "Pre": "p", "Spoiler": "y",
          "Blockquote": "q", "Url": "l", "Email": "e", "Mention": "m", "TextUrl": "h"}


def _bezak(m):
    """Matn bezagi: [[tur, boshi, uzunligi(, havola)], …]. Joylar UTF-16 birligida — JS satridagi bilan bir xil."""
    t = []
    for e in (getattr(m, "entities", None) or ())[:200]:
        k = _BEZAK.get(type(e).__name__.replace("MessageEntity", ""))
        if k and e.length > 0 and e.offset >= 0:
            t.append([k, e.offset, e.length] + ([(e.url or "")[:2000]] if k == "h" else []))
    return t or None


_BEZAK_TG = {"b": types.MessageEntityBold, "i": types.MessageEntityItalic, "u": types.MessageEntityUnderline, "s": types.MessageEntityStrike,
             "c": types.MessageEntityCode, "y": types.MessageEntitySpoiler, "q": types.MessageEntityBlockquote, "h": types.MessageEntityTextUrl}


def _bezakli(matn, bezak):
    """Oynada yozilgan matn va bezagi -> (chetlaridagi bo'sh joysiz matn, Telegram bezaklari). Joylar UTF-16 birligida."""
    if matn is not None and not isinstance(matn, str):
        raise ValueError("matn")
    matn = matn or ""
    toza, uz = matn.strip(), lambda s: len(s.encode("utf-16-le", "surrogatepass")) // 2
    bosh, jami, r = uz(matn[:len(matn) - len(matn.lstrip())]), uz(toza), []
    for e in bezak if isinstance(bezak, list) else ():
        try:
            tur, a, n = _BEZAK_TG[e[0]], int(e[1]) - bosh, int(e[2])
        except (KeyError, IndexError, TypeError, ValueError):
            raise Xato("Matn bezagi noto'g'ri.")
        a, z = max(a, 0), min(a + n, jami)
        if z <= a:
            continue
        if e[0] == "h":
            if len(e) < 4 or not isinstance(e[3], str) or len(e[3]) > 2048 or not re.match(r"(https?://|tg://|ton://|mailto:|tel:)\S+$", e[3], re.I):
                raise Xato("Havola noto'g'ri yozilgan.")
            r.append(tur(a, z - a, e[3]))
        else:
            r.append(tur(a, z - a))
    if len(r) > 100:
        raise Xato("Bezak juda ko'p: bitta xabarda ko'pi bilan 100 ta bo'ladi.")
    return toza, r


# ---------------------------------------------------------------- tahrirlash: xabarning asl qismlari saqlanib qoladi
# Tahrir so'rovida nima yuborilmasa, Telegram uni o'chirib tashlaydi. Shuning uchun xabar ostidagi tugmalar va yozish maydoni
# ko'rsata olmaydigan bezaklar (premium emoji, kod bloki, ismga havola) asl xabardan olinib, qayta yuboriladi.
_ASL_BEZAK = tuple(getattr(types, n) for n in ("MessageEntityCustomEmoji", "MessageEntityPre", "MessageEntityMentionName",
                                               "MessageEntityFormattedDate") if hasattr(types, n))


def _kochirgich(eski, yangi):
    """Eski matndagi bo'lak yangi matnda qayerda turganini topadigan funksiya: f(boshi, uzunligi) ->
    (boshi, uzunligi, o'zgarmaganmi) yoki None. Joylar UTF-16 birligida."""
    a, b = (re.findall(r"\w+|\W", s) for s in (eski, yangi))
    ja, jb = ([0] + list(itertools.accumulate(len(x.encode("utf-16-le", "surrogatepass")) // 2 for x in q)) for q in (a, b))
    eng, n, k = min(len(a), len(b)), 0, 0
    while n < eng and a[n] == b[n]:
        n += 1
    while k < eng - n and a[-1 - k] == b[-1 - k]:
        k += 1
    orta = difflib.SequenceMatcher(None, a[n:len(a) - k], b[n:len(b) - k], False).get_matching_blocks()
    bir = [(0, 0, n)] + [(n + x, n + y, s) for x, y, s in orta] + [(len(a) - k, len(b) - k, k)]
    bir = [(ja[x], jb[y], ja[x + s] - ja[x]) for x, y, s in bir if s]

    def joy(p):
        return next((y + p - x for x, y, s in bir if x <= p < x + s), None)

    def f(p, uz):
        z = p + uz
        q, w = joy(p), joy(z - 1)
        butun = q is not None and w is not None and w + 1 - q == uz
        if q is None:               # bo'lakning boshi o'zgargan: undan oldingi belgidan keyin boshlanadi
            q = 0 if p == 0 else joy(p - 1)
            q = q + 1 if q is not None and p else q
        w = w + 1 if w is not None else jb[-1] if z >= ja[-1] else joy(z)
        return None if q is None or w is None or w <= q else (q, w - q, butun)
    return f


def _asl_bezak(m, matn, bezak, kalit):
    """Yangi matn bezagiga asl xabardagi, yozish maydonida ko'rinmaydigan bezaklarni qo'shadi. kalit(uid) — odamning access_hash i."""
    kerak = [e for e in m.entities or () if isinstance(e, _ASL_BEZAK) or getattr(e, "collapsed", False)]
    if not kerak:
        return bezak
    kochir = _kochirgich(m.message or "", matn)
    eski, yangi = (memoryview(s.encode("utf-16-le", "surrogatepass")).cast("H") for s in (m.message or "", matn))
    for e in kerak:
        j = kochir(e.offset, e.length)
        if j is None:
            continue
        p, n, butun = j
        if isinstance(e, types.MessageEntityPre):                   # kod bloki butun qatorlardan iborat: chetiga yozilgani ham ichida
            a, z = e.offset, e.offset + e.length
            while p > 0 and yangi[p - 1] != 10 and (a == 0 or eski[a - 1] == 10):
                p, n = p - 1, n + 1
            while p + n < len(yangi) and yangi[p + n] != 10 and (z >= len(eski) or eski[z] == 10):
                n += 1
        if isinstance(e, types.MessageEntityBlockquote):            # yig'iladigan iqtibos yig'iladiganligicha qoladi
            for x in bezak:
                if isinstance(x, types.MessageEntityBlockquote) and (x.offset, x.length) == (p, n):
                    x.collapsed = True
            continue
        if isinstance(e, types.MessageEntityCustomEmoji) and not butun:
            continue                                                # emojining o'zi almashtirilgan
        if isinstance(e, types.MessageEntityMentionName):
            bezak.append(types.InputMessageEntityMentionName(p, n, types.InputUser(e.user_id, kalit(e.user_id))))
            continue
        x = copy.copy(e)
        x.offset, x.length = p, n
        bezak.append(x)
    return sorted(bezak, key=lambda e: (e.offset, -e.length))


def _asl_tugma(rm, kalit):
    """Xabar ostidagi tugmalar — qayta yuboriladigan ko'rinishda."""
    if not isinstance(rm, types.ReplyInlineMarkup):
        return None
    for q in rm.rows:
        for b in q.buttons:
            t = b.type
            if isinstance(t, types.InlineButtonTypeUserProfile):
                b.type = types.InputInlineButtonTypeUserProfile(types.InputUser(t.user_id, kalit(t.user_id)))
            elif isinstance(t, types.InlineButtonTypeUrlAuth):
                b.type = types.InputInlineButtonTypeUrlAuth(t.url, fwd_text=t.fwd_text)
    return rm


def _asl_havola(m, matn, bezak):
    """Havola ko'rinishi (preview) sozlamasi asl xabardagidek qoladi. Qaytaradi: EditMessage so'rovining maydonlari."""
    md = m.media
    if not isinstance(md, types.MessageMediaWebPage):
        bor = any(isinstance(e, (types.MessageEntityUrl, types.MessageEntityTextUrl)) for e in m.entities or ())
        return {"no_webpage": True} if bor else {}                  # havolasi bor edi, ko'rinishi yo'q edi — chiqib qolmasin
    r, url = {"invert_media": True} if m.invert_media else {}, getattr(md.webpage, "url", None)
    if url and (md.manual or md.force_large_media or md.force_small_media):
        def qisqa(s):
            return re.sub(r"^\w+://", "", s or "").rstrip("/").casefold()
        if md.manual or qisqa(url) in matn.casefold() or any(qisqa(getattr(e, "url", "")) == qisqa(url) for e in bezak):
            r["media"] = types.InputMediaWebPage(url, force_large_media=md.force_large_media, force_small_media=md.force_small_media,
                                                 optional=True)
    return r


def _tahrir_yoq(m):
    """Telegram shu xabarni nega tahrirlatmaydi (tahrirlasa bo'lsa — None)."""
    if m is None:
        return "Bu xabar Telegram'da o'chirilgan."
    if m.fwd_from is not None:
        return "Uzatilgan xabarni tahrirlab bo'lmaydi."
    if m.reply_markup is not None and not isinstance(m.reply_markup, types.ReplyInlineMarkup):
        return "Bu xabar pastki klaviatura bilan birga yuborilgan. Telegram bunday xabarni tahrirlashga ruxsat bermaydi."
    if getattr(m, "rich_message", None) is not None or _media(m.media)[0] not in TAHRIR_TUR:
        return "Bu turdagi xabarning matnini o'zgartirib bo'lmaydi."
    return None


def _xabar(m, nom):
    """Telethon xabari -> baza qatori (kanal xabari bo'lsa None)."""
    p = m.peer_id
    if isinstance(p, types.PeerUser):
        peer = p.user_id
    elif isinstance(p, types.PeerChat):
        peer = -p.chat_id
    else:
        return None
    x = {"id": m.id, "peer": peer,
         "from_id": m.from_id.user_id if isinstance(m.from_id, types.PeerUser) else None,
         "out": int(bool(m.out)), "date": int(m.date.timestamp()) if m.date else 0,
         "text": None, "kind": None, "info": None, "reply_to": None, "fwd": None,
         "edited": None, "buttons": None, "ent": None}
    if isinstance(m, types.MessageService):
        x["kind"], x["text"] = "service", _xizmat(m.action)
        return x
    x["text"], x["ent"] = m.message or None, _bezak(m)
    x["kind"], x["info"] = _media(m.media)
    rt = m.reply_to
    if isinstance(rt, types.MessageReplyHeader) and rt.reply_to_msg_id:
        x["reply_to"] = rt.reply_to_msg_id
    f = m.fwd_from
    if f is not None:
        d = {}
        if isinstance(f.from_id, types.PeerUser):
            d["u"] = f.from_id.user_id
        elif f.from_id is not None:
            cid = getattr(f.from_id, "channel_id", None) or getattr(f.from_id, "chat_id", None)
            if nom.get(cid):
                d["n"] = nom[cid]
        if f.from_name and "n" not in d:
            d["n"] = f.from_name
        x["fwd"] = d or {"x": 1}
    if m.edit_date and not getattr(m, "edit_hide", False):
        x["edited"] = int(m.edit_date.timestamp())
    x["buttons"] = _tugma(m.reply_markup)
    return x


def _olcham(photo, kichik):
    """Rasmning kerakli o'lchami (type harfi); kichik = suhbat ichidagi ko'rinish (~800 px)."""
    sz = [s for s in photo.sizes if getattr(s, "w", 0) and getattr(s, "h", 0)
          and not isinstance(s, (types.PhotoCachedSize, types.PhotoStrippedSize))]
    if not sz:
        return None
    sz.sort(key=lambda s: max(s.w, s.h))
    if kichik:
        for s in sz:
            if max(s.w, s.h) >= 600:
                return s.type
    return sz[-1].type


def _fayl_nomi(nom):
    """Fayl nomini tozalaydi: papka yo'li, ko'rinmas va yozuv yo'nalishini o'zgartiradigan belgilar olinadi."""
    nom = " ".join(str(nom or "").replace("\\", "/").rsplit("/", 1)[-1].split())
    nom = "".join(ch for ch in nom if ch.isprintable() and ch not in '"<>:|?*').strip(" .")
    if len(nom) > 120:
        bosh, kg = os.path.splitext(nom)
        nom = bosh[:120 - len(kg)] + kg if len(kg) <= 12 else nom[:120]
    return nom or "fayl"


def _kengaytma(nom, zaxira=".bin"):
    k = os.path.splitext(nom or "")[1]
    return k if 1 < len(k) <= 12 and k[1:].isalnum() else zaxira


def _guruhla(fayllar):
    """Bitta albomga rasm va video birga tushadi, audio — alohida, fayllar — alohida; GIF, ovozli xabar va dumaloq video doim yakka ketadi."""
    r = []
    for s in sorted(set(YUB_TUR.values())):
        q = [f for f in fayllar if YUB_TUR[f["tur"]] == s]
        n = 1 if s in YUB_YAKKA else YUB_ALBOM
        r += [q[i:i + n] for i in range(0, len(q), n)]
    return r


def _ochir(*yollar):
    for y in yollar:
        if y:
            try:
                os.remove(y)
            except OSError:
                pass


class Bot(farq.Farq, yuklash.Yuklash, profil.Profil):
    """Bitta bot: ulanish, o'qish (skan), jonli yangilanish, yuborish, fayllar. Eski xabarlarni tez o'qish — farq.py, fayllarni
    kompyuterga yuklab olish — yuklash.py, profil oynasi — profil.py."""

    def __init__(self, papka, bot_id, api):
        self.papka, self.id, self.api = papka, int(bot_id), api
        self.sess = os.path.join(papka, "%d" % self.id)
        self.db_yol = os.path.join(papka, "%d.db" % self.id)
        self.client = None
        self.baza = None        # yozuvchi ulanish
        self.oq = None          # o'quvchi ulanish (HTTP so'rovlari uchun)
        self.men = None
        self.holat, self.xato = "yangi", None
        self.qayta = 0.0        # ulanib bo'lmagan: ilova shu vaqtda (time.time) o'zi qayta urinadi; 0 — urinmaydi
        self.rev = 1
        self._ozg = {}
        self._kut = asyncio.Event()
        self.yuqori = 0         # shu id gacha (pastdagi «ish» oraliqlaridan tashqari) o'qilgan
        self.ish = []           # hali o'qilmagan [past, yuqori] oraliqlar, yuqoridan pastga
        self.chegara = 0        # shu id va undan pasti hozircha o'qilmaydi (foydalanuvchi kengaytiradi)
        self.pauza = False      # eski xabarlarni o'qish to'xtatilgan
        self.kutish = 0.0       # FLOOD: shu vaqtgacha kutiladi
        self.aloqa = True
        self.tezlik_chek = TEZLIK           # hozir ruxsat etilgan tezlik (FLOOD dan keyin kamayadi)
        self._chelak, self._chelak_t = float(CHELAK), time.monotonic()
        self._flood_t = 0.0
        self._disk = False      # tez o'qish disk bo'shashini kutyapti (baza yozuvlari asosiy faylga ko'chirilyapti)
        self._tin = 0.0         # FLOOD dan keyin: shu vaqtgacha (monotonic) eski xabarlar o'qilmaydi
        self.son = {"muhim": 0, "tejam": 0, "xabar": 0, "flood": 0, "hodisa": 0}   # sessiya hisobi
        self._oqildi = [0, 0]   # [so'ralgan id, ulardan bori] — qolgan vaqtni baholash uchun
        self._gacha_kesh = (None, None)
        self._muhim = 0         # navbatda kutayotgan muhim so'rovlar soni
        self._qulf = asyncio.Lock()
        self._keyingi = 0.0
        self._ulanish, self._ulanish_t = None, 0.0     # fonda davom etayotgan qayta ulanish va u boshlangan vaqt
        self._yarim_t = None    # «yarim ulangan» mijoz oxirgi marta uzib-ulangan vaqt
        self._nosoz = 0         # Telegram nosozligi bilan ketma-ket tugagan so'rovlar soni
        self._skan_ev = asyncio.Event()
        self._dum_ev = asyncio.Event()
        self._dum_gacha = 0
        self._dum_tekshir = False
        self._yangila = set()
        self._vaz = []
        self._fq = {}
        self._qism_n = 0
        self._kesh_hajm = None  # ochilgan fayllar nusxalarining jami hajmi (None — hali sanalmagan)
        self._kesh_ish = False  # kesh hozir fonda kamaytirilyapti
        self._ava_sem = asyncio.Semaphore(3)
        self._ava_kut = 0.0
        self._ava_yoq = set()
        self._aniq = set()      # Telegram'dan so'rab ko'rilgan (ro'yxat bot bazasidan olingan) odamlar
        self._ava_yangi = set() # profil rasmi eskirgan deb ma'lumoti bir marta yangilangan odamlar
        self.xabarchi = None    # jonli kelgan kiruvchi xabar haqida ilovaga xabar beradigan funksiya
        self._yub = []          # rasm/fayl yuborish navbati (ishlar)
        self._yub_vaz = None    # navbatni yurituvchi vazifa (ish bo'lgandagina ishlaydi)
        self._yub_ish = None    # hozir ketayotgan ish vazifasi (bekor qilish uchun)
        self._yub_n, self._yub_t = 0, 0.0
        self._uz_rid = {}       # javobi kelmay qolgan uzatishlar: qayta urinilganda ham xabar ikki marta bormasin
        self._md_rid = {}       # xuddi shunday, so'rovnoma va stiker uchun: {kalit: (tasodifiy raqam, qachon)}
        self._stiker = {}       # xotiradagi stiker to'plamlari: {qisqa nomi (kichik harfda): {"vaqt", "nom", "sarlavha", "hujjat", "tartib"}}
        self._st_sem = asyncio.Semaphore(3)
        self._jv_aytilgan, self._jv_vaqt = 0, 0.0      # «bot javob bermayapti»: oxirgi ogohlantirishdagi suhbatlar soni va vaqti
        self.tarix_band = False # tarix fayli qo'shilayotgan payt (tarix.py)
        self._farq_boshla()
        self._yuk_boshla()
        self._prof_boshla()
        shutil.rmtree(self._yub_papka(), ignore_errors=True)      # avval yarim qolgan yuborishlardan qolganlari
        if os.path.exists(self.db_yol):
            self._baza_och()

    # ------------------------------------------------------------ holat
    def qisqa(self):
        return {"id": self.id, "men": self.men, "holat": self.holat, "xato": self.xato,
                "qayta": int(self.qayta) if self.holat == "xato" else 0}

    def skan(self):
        """Eski xabarlarni o'qish holati. qoldi — hozirgi doirada (chegaradan yuqorida) qolgan id lar, jami — shu doiradagi hammasi,
        eski — chegaradan pastda, foydalanuvchi buyrug'ini kutayotgan id lar. bosqich: «yangi» — ilova yopiq turgan davr (pauzaga
        qaramaydi), «eski» — bot tarixining eski qismi."""
        jami = sum(h - l + 1 for l, h in self.ish)
        chek = self.chegara + 1
        qism = [(max(l, chek), h, self._eskimi(iv)) for iv in self.ish for l, h in (iv,) if h >= chek]
        xom = sum(h - l + 1 for l, h, _ in qism)
        yangi = sum(h - l + 1 for l, h, e in qism if not e)
        o, vq, oyna = self._oyna, self._voqea_ish if self._voqea else None, 0
        if o:                                           # hozirgi oynaning o'qib bo'lingan qismi
            oyna = sum(max(0, min(h, o[1]) - max(l, o[0]) + 1) for l, h, _ in qism)
        elif vq and self._voqea > self._voqea_bosh:     # yopiq turgan davr: hodisalar bo'yicha qanchasi o'tdi
            oyna = int((vq[1] - vq[0] + 1) * min(1.0, (self.pts - self._voqea_bosh) / (self._voqea - self._voqea_bosh)))
        qoldi = max(xom - oyna, 1 if xom else 0)
        k = self.kutish - time.time()
        zich = self._oqildi[1] / self._oqildi[0] if self._oqildi[0] >= 200 else 0.95
        if not jami:
            hol = "tugadi"
        elif not xom:
            hol = "chegara"
        elif self.pauza and not yangi:
            hol = "pauza"
        else:
            hol = "oqilmoqda"
        if hol != "oqilmoqda":
            self._olchov.clear()
        tez = self._farq_tayyor() and not (self.ish and self.ish[-1][1] <= self._farq_yetmas)
        tz = self._tez(qoldi) if hol == "oqilmoqda" else None
        eski_tz = max(self.tezlik_chek, 0.1) / zich     # eski usul tezligi, id/s
        bosh_tz = (tz or farq.TEZ_TAXMIN) if tez else eski_tz
        tin = self._tin - time.monotonic()
        # foiz: avval yopiq turgan davr o'qiladi va u alohida sanaladi, keyin eski qismi
        self._yangi_jami = max(self._yangi_jami, yangi) if yangi else 0
        doira = self._yangi_jami or max(self.yuqori - self.chegara, qoldi)
        if yangi:
            qoldi = max(yangi - oyna, 1)
        return {"tepa": self.yuqori, "qoldi": qoldi, "eski": jami - xom, "hol": hol, "bosqich": "yangi" if yangi else "eski",
                "jami": doira, "sana": self._sana if hol == "oqilmoqda" else None,
                "kutish": int(k) + 1 if k > 0 else 0, "tugadi": not jami,
                "tin": int(tin) + 1 if tin > 0 and hol == "oqilmoqda" else 0,
                "disk": bool(self._disk and hol == "oqilmoqda" and self.baza is not None and self.baza.band()),
                "qolgan_s": int(qoldi / max(tz or eski_tz, 0.05)), "eski_s": int((jami - xom) / max(bosh_tz, 0.05)),
                "tezlik": round(self.tezlik_chek, 2), "tez": bool(tez), "yana": YANA, "gacha": self._gacha(),
                "son": dict(self.son), "aloqa": self.aloqa}

    def _gacha(self):
        """Qaysi sanadan beri yozilganlar to'liq o'qilgan (eng eski o'qilmagan oraliq tepasidan keyingi xabar)."""
        if not self.ish or self.oq is None:
            return None
        t = self.ish[-1][1]
        if self._gacha_kesh[0] != t:
            r = self.oq.execute("SELECT date FROM messages WHERE id > ? ORDER BY id LIMIT 1", (t,)).fetchone()
            self._gacha_kesh = (t, r[0] if r else None)
        return self._gacha_kesh[1]

    def skan_amal(self, amal, soni=None):
        """Foydalanuvchi buyrug'i: pauza / davom / yana (yana `soni` yoki YANA ta id) / hammasi."""
        if self.baza is None:
            raise Xato("Bot hali ulanmagan.")
        if amal == "pauza":
            self.pauza = True
        elif amal == "davom":
            self.pauza = False
        elif amal == "yana":
            tub = min([self.chegara] + [h for _, h in self.ish[-1:]])
            self.chegara, self.pauza = max(0, tub - (max(1000, int(soni)) if soni else YANA)), False
        elif amal == "hammasi":
            self.chegara, self.pauza = 0, False
        else:
            raise Xato("Noma'lum buyruq.")
        self.baza.meta_yoz(chegara=self.chegara, pauza=int(self.pauza))
        self.baza.c.commit()
        self._skan_ev.set()
        self._bildir(())

    def tola(self):
        d = self.qisqa()
        d["skan"] = self.skan()
        d["yub"] = self.yub_royxat()
        d["stat"] = B.statistika(self.oq) if self.oq else None
        d["soz"] = B.sozlama(self.oq) if self.oq else None
        return d

    def _bildir(self, peers=()):
        """O'zgarish bo'ldi: kutayotgan oynalarni uyg'otadi. peers=None — «hammasi»."""
        self.rev += 1
        self._ozg[self.rev] = None if peers is None else set(peers)
        if len(self._ozg) > 400:
            for k in sorted(self._ozg)[:100]:
                del self._ozg[k]
        ev, self._kut = self._kut, asyncio.Event()
        ev.set()

    async def kut(self, rev, vaqt=25):
        """rev dan keyingi o'zgarishni kutadi. Qaytaradi: o'zgargan peerlar yoki None (noma'lum)."""
        if rev == self.rev:
            ev = self._kut
            try:
                await asyncio.wait_for(ev.wait(), vaqt)
            except asyncio.TimeoutError:
                pass
        if rev == self.rev:
            return []
        if rev > self.rev or rev < 1:
            return None
        peers = set()
        for r in range(rev + 1, self.rev + 1):
            s = self._ozg.get(r, 0)
            if s is None or s == 0:
                return None
            peers |= s
        return sorted(peers)

    # ------------------------------------------------------------ ulanish
    def _baza_och(self):
        self.baza = Baza(self.db_yol)
        self.oq = B.och(self.db_yol)
        try:
            self.men = json.loads(self.baza.meta("men") or "null") or self.men
        except ValueError:
            pass
        self.yuqori = self.baza.meta_int("yuqori", 0)
        self.chegara = self.baza.meta_int("chegara", 0)
        self.pauza = self.baza.meta("pauza") == "1"
        try:
            self.ish = [[int(a), int(b)] for a, b in json.loads(self.baza.meta("ish") or "[]")]
        except (ValueError, TypeError):
            self.ish = []
        self._farq_och()
        self._yuk_och()

    def _saqla(self, **kv):
        self.baza.meta_yoz(yuqori=self.yuqori, ish=json.dumps(self.ish), **dict(self._farq_meta(), **kv))
        self.baza.c.commit()

    def _vazifalar(self):
        """Fondagi hamma vazifalarni qaytaradi (to'xtatish uchun) va ro'yxatini bo'shatadi."""
        vaz, self._vaz = self._vaz, []
        if self._yub_vaz is not None:
            vaz.append(self._yub_vaz)
            self._yub_vaz = None
        vaz += self._yuk_toxta()
        if self._ulanish is not None:
            if not self._ulanish.done():
                vaz.append(self._ulanish)
            self._ulanish = None
        return vaz

    async def _uz(self):
        vaz = self._vazifalar()
        for v in vaz:
            v.cancel()
        for v in vaz:
            try:
                await v
            except BaseException:
                pass
        c, self.client = self.client, None
        if c is not None:
            try:
                await c.disconnect()
            except Exception:
                pass

    async def toxta(self):
        await self._uz()
        self._yub_tashla()
        if self.baza:
            self.baza.yop()
            self.baza = None
        if self.oq:
            self.oq.close()
            self.oq = None

    async def ulan(self, token=None):
        """Ulanadi (kerak bo'lsa token bilan kiradi) va o'qishni boshlaydi."""
        await self._uz()
        self.holat, self.xato, self.qayta = "ulanmoqda", None, 0.0
        self._bildir(None)
        try:
            await self._ulan(token)
        except TokenKerak:
            await self._uz()
            self.holat, self.xato = "token", "Sessiya tugagan — bot tokenini qayta kiriting."
            self._bildir(None)
            raise
        except Xato as e:
            await self._uz()
            self.holat, self.xato = "xato", str(e)
            self._bildir(None)
            raise
        except Exception as e:
            log.exception("%s: ulanishda xato", self.id)
            await self._uz()
            self.holat, self.xato = "xato", "Kutilmagan xato: %s" % (e or type(e).__name__)
            self._bildir(None)
            raise Xato(self.xato)

    async def _ulan(self, token):
        c = _chegarala(TelegramClient(_Sessiya(self.sess), self.api[0], self.api[1], device_model="Bot oynasi",
                                      system_version="Windows", app_version="1.0", flood_sleep_threshold=0))
        self.client = c
        try:
            await asyncio.wait_for(c.connect(), 40)
        except _ALOQA_XATO:
            raise AloqaXato("Telegram'ga ulanib bo'lmadi. Internetni tekshiring.")
        try:
            if not await c.is_user_authorized():
                if not token:
                    raise TokenKerak()
                await c.sign_in(bot_token=token)
            me = await c.get_me()
        except _TOKEN_XATO:
            raise Xato("Token noto'g'ri yoki bekor qilingan.")
        except _AUTH_XATO:
            if token:
                raise Xato("Bu token bilan kirib bo'lmadi.")
            raise TokenKerak()
        except _KUT_XATO as e:
            raise AloqaXato("Telegram %s kutishni so'radi, keyinroq urinib ko'ring." % muddat(e.seconds), e.seconds + 1)
        except _API_XATO:
            raise Xato("api_id yoki api_hash noto'g'ri (api.txt faylini tekshiring).")
        except _ALOQA_XATO:
            raise AloqaXato("Telegram bilan aloqa uzildi. Qayta urinib ko'ring.")
        if me is None or not me.bot:
            raise Xato("Bu token botniki emas.")
        if me.id != self.id:
            raise Xato("Sessiya boshqa botniki bo'lib chiqdi.")
        if self.baza is None:
            self._baza_och()
        ism = " ".join(x for x in (me.first_name, me.last_name) if x).strip()
        self.men = {"id": me.id, "ism": ism or me.username, "username": me.username}
        rasm = getattr(me, "photo", None)
        if isinstance(rasm, types.UserProfilePhoto):
            self.men["rasm"] = rasm.photo_id            # sarlavhada botning o'z rasmi ko'rinadi
        self.baza.meta_yoz(men=json.dumps(self.men, ensure_ascii=False), tarixdan=None)      # endi o'zining sessiyasi bor
        self.baza.c.commit()
        c.add_event_handler(self._h_yangi, events.NewMessage())
        c.add_event_handler(self._h_tahrir, events.MessageEdited())
        c.add_event_handler(self._h_ochirildi, events.MessageDeleted())
        c.add_event_handler(self._h_toxtatdi, events.Raw(types.UpdateBotStopped))
        c.add_event_handler(self._h_sorovnoma, events.Raw(types.UpdateMessagePoll))
        self.aloqa = True
        self.tezlik_chek, self._flood_t = TEZLIK, 0.0
        self._chelak, self._chelak_t = float(CHELAK), time.monotonic()
        await self._boshla()
        self.holat = "tayyor"
        log.info("%s: ulandi (@%s)", self.id, me.username)
        self._bildir(None)
        self._vaz = [asyncio.ensure_future(self._qorovul("dum", self._dum_vaz)),
                     asyncio.ensure_future(self._qorovul("skan", self._skan_vaz)),
                     asyncio.ensure_future(self._qorovul("javobsiz", self._jv_vaz))]
        self._dum_soral()
        self._yub_yurit()               # ulanish uzilganda to'xtab qolgan yuborishlar va yuklab olishlar davom etadi
        self._yuk_yurit()

    async def chiq(self, malumot_ham=False):
        """Botni ilovadan olib tashlaydi: sessiyani Telegram'da ham yopadi."""
        vaz = self._vazifalar()
        for v in vaz:
            v.cancel()
        for v in vaz:
            try:
                await v
            except BaseException:
                pass
        c, self.client = self.client, None
        if c is not None:
            try:
                if c.is_connected():
                    await asyncio.wait_for(c.log_out(), 20)
                else:
                    await c.disconnect()
            except Exception:
                try:
                    await c.disconnect()
                except Exception:
                    pass
        self._yub_tashla()
        if malumot_ham:
            await self._kochish_kut()                   # baza faylini ko'chirish oqimi ushlab turgan bo'lsa uni o'chirib bo'lmaydi
        if self.baza:
            self.baza.meta_yoz(tarixdan=None)           # ma'lumoti qolsa ham ro'yxatda o'zi paydo bo'lib qolmasin
            self.baza.yop()
            self.baza = None
        if self.oq:
            self.oq.close()
            self.oq = None
        self.sessiya_ochir()
        if malumot_ham:
            for yol in (self.db_yol, self.db_yol + "-wal", self.db_yol + "-shm"):
                try:
                    os.remove(yol)
                except OSError:
                    pass
            for p in ("fayl", "rasm"):
                shutil.rmtree(os.path.join(self.papka, p, str(self.id)), ignore_errors=True)

    def sessiya_ochir(self):
        for yol in [self.sess + ".session" + k for k in ("", "-journal", "-wal", "-shm")]:
            try:
                os.remove(yol)
            except OSError:
                pass

    async def _qorovul(self, nom, fn):
        while True:
            try:
                await fn()
                return
            except asyncio.CancelledError:
                v = asyncio.current_task()
                if self.client is None or v is None or v.cancelling():
                    raise
                # vazifaning o'zi bekor qilinmagan: u kutayotgan so'rov mijoz uzib-ulanganda bekor bo'lgan — vazifa davom etadi
                log.info("%s: %s vazifasidagi so'rov bekor bo'ldi (mijoz qayta ulandi)", self.id, nom)
                await asyncio.sleep(1)
            except TokenKerak:
                self.holat, self.xato = "token", "Sessiya tugagan — bot tokenini qayta kiriting."
                self._bildir(None)
                return
            except AloqaXato as e:              # vaqtinchalik: Telegram javob bermayapti — xato deb yozilmaydi
                log.info("%s: %s vazifasi kutib turadi: %s", self.id, nom, e)
                await asyncio.sleep(QOROVUL_TIN)
            except Exception:
                log.exception("%s: %s vazifasida xato", self.id, nom)
                await asyncio.sleep(5)

    # ------------------------------------------------------------ o'qish
    def _chelak_hozir(self):
        """Tejamkor o'qish «chelagi»: TEZLIK bilan to'ladi, har o'qilgan xabar bittasini oladi."""
        h = time.monotonic()
        if self._flood_t and h - self._flood_t > 1800 and self.tezlik_chek < TEZLIK:
            self.tezlik_chek = min(TEZLIK, self.tezlik_chek * 1.5)      # FLOOD dan yarim soat o'tdi
            self._flood_t = h
        self._chelak = min(float(CHELAK), self._chelak + (h - self._chelak_t) * self.tezlik_chek)
        self._chelak_t = h
        return self._chelak

    def _flood(self, s, req):
        """Telegram kutishni so'radi — demak botning umumiy limitiga urildik (jonli bot ham kutishi
        mumkin). To'liq kutamiz, ustiga tanaffus qo'shamiz va tezlikni ikki baravar pasaytiramiz."""
        h = time.monotonic()
        self._keyingi = h + s + FLOOD_QOSH
        self.kutish = time.time() + s + FLOOD_QOSH
        self._tin = h + max(TIN, s + FLOOD_QOSH)
        self.tezlik_chek = max(0.25, self.tezlik_chek / 2)
        self._chelak_hozir()
        self._chelak = min(self._chelak, 0.0)
        self._flood_t = h
        self.son["flood"] += 1
        log.warning("%s: FLOOD %s s (%s) — eski xabarlarni o'qish %d s ga to'xtatildi, "
                    "tezlik %.2f xabar/s ga tushirildi",
                    self.id, s, type(req).__name__, max(TIN, s + FLOOD_QOSH), self.tezlik_chek)

    async def _tikla(self, c, toliq):
        """Aloqa xatosidan keyin mijozni tiklaydi: uzilgan bo'lsa qayta ulaydi; toliq=True (o'qish qulfi ushlab turilganda) —
        «yarim ulangan» bo'lsa ham (uzib, qayta ulaydi). connect() yarim yo'lda BEKOR QILINMAYDI: u tarmoqqa ulanib, yangilanishlar
        tinglovchisini hali ishga tushirmagan paytda bekor qilinsa, mijoz yarim ulangan qoladi (so'rovlar ishlaydi, yangi xabar, tahrir
        va o'chirish hodisalari kelmaydi). ULAN_KUT ichida ulgurmasa urinish fonda davom etadi, keyingi chaqiruv o'shani kutadi."""
        t = self._ulanish
        if t is not None and not t.done() and time.monotonic() - self._ulanish_t > ULAN_ENG:
            t.cancel()                              # qotib qolgan urinish; undan qolgani pastda «yarim ulangan» deb tuzatiladi
            await asyncio.wait([t], timeout=5)
        if t is None or t.done():
            if c is not self.client:
                return                              # bot uzilgan yoki boshqa mijozga o'tgan — eskisi qayta ulanmaydi
            yarim = _yarim_ulangan(c)
            if c.is_connected():
                h = time.monotonic()
                if not (yarim and toliq) or (self._yarim_t is not None and h - self._yarim_t < YARIM_ORA):
                    return
                self._yarim_t = h
            self._ulanish_t = time.monotonic()
            t = self._ulanish = asyncio.ensure_future(self._qayta_ulan(c, yarim))
            t.add_done_callback(_xato_ol)
        try:
            await asyncio.wait_for(asyncio.shield(t), ULAN_KUT)
        except Exception:                           # ulgurmadi yoki ulanmadi — keyingi urinishda davom etadi
            pass

    async def _qayta_ulan(self, c, yarim):
        """Mijozni toza uzib, qayta ulaydi. Avval uzish shart: Telethon'ning eski yangilanish tinglovchisi hali tugamagan bo'lishi mumkin,
        connect() esa har safar yangisini ishga tushiradi — ikkita tinglovchi bitta navbatni talashib qolmasin."""
        if yarim:
            log.warning("%s: mijoz yarim ulangan (yangilanishlar kelmayapti) — uzib, qayta ulanadi", self.id)
        try:
            await c.disconnect()
        except Exception:
            log.debug("%s: uzishda xato", self.id, exc_info=True)
        await c.connect()
        if yarim:
            log.info("%s: yangilanishlar tinglovchisi tiklandi", self.id)

    async def _tinglovchi_tekshir(self):
        """Mijoz «yarim ulangan» bo'lib qolgan bo'lsa tuzatadi. Odatda hech narsa qilmaydi (uchta maydonni o'qiydi)."""
        c = self.client
        if c is None:
            return
        t = self._ulanish
        if t is not None and not t.done():
            if time.monotonic() - self._ulanish_t <= ULAN_ENG:
                return                              # qayta ulanish hali ketyapti
        elif not _yarim_ulangan(c):
            return
        async with self._qulf:                      # o'qish so'rovlari yo'lda bo'lmasin: uzish ularni bekor qilib yuboradi
            await self._tikla(c, True)

    async def _sorov(self, req, muhim=False, skan=False):
        """Hamma so'rov shu yerdan, bittalab o'tadi (FLOOD kutishi, aloqa uzilsa qayta urinish).
        muhim=True — yangi xabar yoki foydalanuvchi ochgan rasm: navbatda oldinga o'tadi va
        tejamkor tezlikni kutmaydi. muhim=False — eski xabarlarni o'qish: chelak bo'shasa kutadi.
        skan=True — pauza bosilsa, hali yuborilmagan so'rov bekor bo'ladi (_Toxtadi)."""
        if muhim:
            self._muhim += 1
        urin = 0
        try:
            while True:
                if skan and self.pauza:
                    raise _Toxtadi()
                h = time.monotonic()
                kech = self._keyingi - h
                if not muhim:
                    kech = max(kech, self._tin - h)
                    if self._muhim:
                        kech = max(kech, 0.05)
                    ch = self._chelak_hozir()
                    if ch < 1:
                        kech = max(kech, (1 - ch) / self.tezlik_chek)
                if kech > 0:
                    await asyncio.sleep(min(kech, 0.5))
                    continue
                async with self._qulf:
                    h = time.monotonic()
                    if self._keyingi > h or (not muhim and (self._muhim or self._tin > h)) \
                            or (skan and self.pauza):
                        continue                    # navbat kutilguncha holat o'zgardi
                    c = self.client
                    if c is None:
                        raise asyncio.CancelledError()
                    try:
                        # vaqt chegarasi shart: javobsiz qolgan so'rov qulfni ushlab, botning hamma so'rovini abadiy to'xtatib qo'yadi
                        r = await asyncio.wait_for(c(req), SOROV_KUT)
                    except _KUT_XATO as e:
                        self._flood(e.seconds, req)
                    except _AUTH_XATO:
                        raise TokenKerak()
                    except _ALOQA_XATO as e:
                        log.info("%s: aloqa xatosi %r", self.id, e)
                        self.aloqa = False
                        self._keyingi = time.monotonic() + ALOQA_TIN
                        await self._tikla(c, True)
                    except Exception as e:
                        if not _nosozlik(e):
                            raise
                        # Telegram serverining o'z nosozligi; Telethon o'zi bir necha marta urinib bo'lgan — shoshmasdan qayta uriniladi
                        self._nosoz += 1
                        urin += 1
                        tin = NOSOZ_TIN[min(self._nosoz, len(NOSOZ_TIN)) - 1]
                        log.info("%s: Telegram nosozligi (%s) — %d s dan keyin qayta uriniladi", self.id, e, tin)
                        self.aloqa = False
                        self._keyingi = time.monotonic() + tin
                        if muhim and urin >= NOSOZ_URIN:
                            self._bildir(())
                            raise AloqaXato("Telegram hozir javob bermayapti (o'zidagi nosozlik). Birozdan keyin urinib ko'ring.", tin)
                    else:
                        self._nosoz = 0
                        self._keyingi = time.monotonic() + ORALIQ
                        self.son["muhim" if muhim else "tejam"] += 1
                        if isinstance(req, functions.messages.GetMessagesRequest):
                            n = sum(1 for m in getattr(r, "messages", ())
                                    if not isinstance(m, types.MessageEmpty))
                            if n:
                                self.son["xabar"] += n
                                self._chelak_hozir()
                                self._chelak = max(self._chelak - n, -200.0)
                        ozgardi = bool(self.kutish) or not self.aloqa
                        if not self.aloqa:
                            log.info("%s: aloqa tiklandi", self.id)
                        self.kutish, self.aloqa = 0.0, True
                        if ozgardi:
                            self._bildir(())
                        return r
                self._bildir(())
        finally:
            if muhim:
                self._muhim -= 1

    def _yoz(self, xabarlar, users=(), chats=()):
        """Xabarlar va ularning egalarini bazaga yozadi.
        Qaytaradi: (eng katta bor id, o'zgargan peerlar, bor xabarlar soni)."""
        b = self.baza
        nom, odam, guruh = {}, [], []
        for u in users:
            if isinstance(u, types.User):
                odam.append(_user(u))
        for ch in chats:
            if isinstance(ch, types.User):
                continue
            if getattr(ch, "title", None):
                nom[ch.id] = ch.title
            if isinstance(ch, (types.Chat, types.ChatForbidden)):
                guruh.append({"id": ch.id, "title": ch.title,
                              "members": getattr(ch, "participants_count", None)})
        qator, bosh, tel, eng, bor = [], [], [], 0, 0
        for m in xabarlar:
            if isinstance(m, types.MessageEmpty):
                bosh.append(m.id)
                continue
            eng = max(eng, m.id)
            bor += 1
            x = _xabar(m, nom)
            if x is None:
                continue
            qator.append(x)
            i = x["info"] or {}
            if x["kind"] == "poll" and i:           # to'g'ri javob va oldin kelgan natija yo'qolmasin
                eski = b.c.execute("SELECT info FROM messages WHERE id=? AND kind='poll'", (x["id"],)).fetchone()
                if eski and eski[0]:
                    x["info"] = _sorov_qosh(B._j(eski[0]), i)
            if x["kind"] == "contact" and not x["out"] and i.get("phone") and i.get("uid") == x["peer"]:
                tel.append((x["peer"], i["phone"]))
        b.user_yoz(odam)
        b.guruh_yoz(guruh)
        peers, _ = b.xabar_yoz(qator)
        for uid, t in tel:
            b.telefon_yoz(uid, t)
        if bosh:
            peers |= b.ochirilgan(bosh)
        b.c.commit()
        return eng, peers, bor

    async def _ol(self, ids, muhim=False, skan=False, hisob=True):
        """Shu id lardagi xabarlarni so'rab bazaga yozadi. Qaytaradi: (eng katta bor id, peerlar)."""
        ids = list(ids)
        if not ids:
            return 0, set()
        r = await self._sorov(functions.messages.GetMessagesRequest(id=ids), muhim, skan)
        eng, peers, bor = self._yoz(getattr(r, "messages", ()), getattr(r, "users", ()),
                                    getattr(r, "chats", ()))
        if hisob and not muhim:
            self._oqildi[0] += len(ids)
            self._oqildi[1] += bor
        return eng, peers

    def _yoqlari(self, a, b):
        """[a, b] oralig'idagi bazada hali yo'q id lar."""
        bor = {r[0] for r in self.baza.c.execute(
            "SELECT id FROM messages WHERE id BETWEEN ? AND ?", (a, b))}
        return [i for i in range(a, b + 1) if i not in bor]

    async def _zond(self, past, tepa):
        """(past, tepa] ichidagi eng katta bor id ni siyrak so'rovlar bilan topadi (taxminan)."""
        eng = past
        while tepa - eng > DUM_BOLAK:
            qadam = -(-(tepa - eng) // 20)
            ids = list(range(eng + qadam, tepa + 1, qadam))[:20]
            r = await self._sorov(functions.messages.GetMessagesRequest(id=ids), True)
            bor = [m.id for m in getattr(r, "messages", ()) if not isinstance(m, types.MessageEmpty)]
            if bor:
                eng = max(bor)
                tepa = min(tepa, eng + qadam - 1)
            else:
                tepa = eng + qadam - 1
        return eng

    async def _boshla(self):
        """Eng yangi xabar id sini topadi va o'qilmagan oraliqlarni belgilaydi."""
        st = await self._sorov(functions.updates.GetStateRequest(), True)
        tepa, holat, birinchi = 0, None, True
        try:
            for orqa in (60, 600, 4000):            # odatda birinchisi yetadi: oxirgi hodisalar ichida xabar bor
                p = max(st.pts - orqa, 1)
                while st.pts > 1:
                    d = await self._sorov(functions.updates.GetDifferenceRequest(pts=p, date=st.date, qts=st.qts), True)
                    yangi = farq.shaxsiy(getattr(d, "new_messages", ()))
                    if yangi:       # bular tayyor keldi — alohida so'rab o'tirmaymiz
                        tepa = max(tepa, max(m.id for m in yangi))
                        self._yoz(yangi, getattr(d, "users", ()), getattr(d, "chats", ()))
                    if birinchi:
                        self._toxtatganlar(getattr(d, "other_updates", ()))
                        birinchi = False
                    s = getattr(d, "intermediate_state", None)
                    if s is None or s.pts <= p or s.pts >= st.pts:
                        s = s or getattr(d, "state", None)
                        holat = s.pts if s is not None else holat
                        break
                    p = s.pts
                if tepa or p <= 1:
                    break
        except TokenKerak:
            raise
        except Exception as e:
            log.info("%s: getDifference bermadi: %r", self.id, e)
        if tepa and holat:
            self._farq_ulandi(st, holat, tepa)
        if not tepa:
            # pts xabarlar sonidan kichik bo'lmaydi — yuqori chegara sifatida ishlatamiz
            tepa = await self._zond(self.yuqori, max(st.pts, self.yuqori))
        if not self.baza.meta("boshlangan"):
            self.yuqori = tepa
            self.ish = [[1, tepa]] if tepa >= 1 else []
        elif tepa > self.yuqori:
            self.ish.insert(0, [self.yuqori + 1, tepa])
            self.yuqori = tepa
        if self.baza.meta("chegara") is None:
            # katta botda o'zimiz faqat oxirgi CHUQURLIK ta id ni o'qiymiz, qolgani tugma bilan
            self.chegara = tepa - CHUQURLIK if tepa > CHUQURLIK * 1.2 else 0
        self.baza.oqil_asos_qoy(tepa)       # yangi qo'shilgan bot: shu paytgacha yozilganlar «o'qilgan» hisoblanadi
        self._saqla(boshlangan=1, chegara=self.chegara, pauza=int(self.pauza))

    def _toxtatganlar(self, hodisalar):
        """Ilova yopiq turganda botni to'xtatgan (yoki qayta yoqqan) odamlar."""
        ozg = set()
        for u in hodisalar or ():
            if isinstance(u, types.UpdateBotStopped):
                t = int(u.date.timestamp()) if u.date else int(time.time())
                ozg |= self.baza.toxtatgan_yoz(u.user_id, t if u.stopped else None)
        if ozg:
            self._belgilandi(ozg)

    def _navbat(self):
        """O'qiladigan navbatdagi oraliq (chegaradan yuqoridagisi); bo'lmasa — None. Pauza faqat tarixning eski qismini to'xtatadi:
        ilova yopiq turgan paytda yozilganlari baribir o'qiladi."""
        for iv in self.ish:
            if iv[1] > self.chegara and not (self.pauza and self._eskimi(iv)):
                return iv
        return None

    async def _skan_vaz(self):
        """Eski xabarlarni yangisidan eskisiga qarab o'qiydi: avval tezkor usulda (farq.py), u yetmagan joyda — tejamkor tezlikda.
        Bazada bor (yangilanish bilan kelgan) id lar qayta so'ralmaydi. To'xtasa keyin davom etadi."""
        while True:
            if self.tarix_band:                         # tarix fayli qo'shilyapti: oraliqlar almashadi
                await asyncio.sleep(0.2)
                continue
            try:
                if self._voqea and self._farq_tayyor():
                    await self._farq_ehtiyot(self._voqea_qadam())
                    continue
                iv = self._navbat()
                if iv is None:
                    self._skan_ev.clear()
                    if self._navbat() is None:
                        await self._skan_ev.wait()
                    continue
                past, tepa, eski, f = max(iv[0], self.chegara + 1), iv[1], self._eskimi(iv), self._farq_oraliq
                if f and f[0] <= tepa <= f[1]:          # tezkor usulda o'qilgan: faqat bo'sh qolgan raqamlar ko'rib chiqiladi
                    a, ids = self._teshiklar(max(past, f[0]), tepa)
                    _, peers = await self._ol(ids, skan=eski, hisob=False)
                elif tepa > self._farq_yetmas and self._farq_tayyor():
                    await self._farq_ehtiyot(self._farq_oyna(iv), tepa)
                    continue
                else:
                    a = max(past, tepa - SKAN_BOLAK + 1)
                    _, peers = await self._ol(self._yoqlari(a, tepa), skan=eski)
            except _Toxtadi:
                continue
            if a <= iv[0]:
                self.ish = [x for x in self.ish if x is not iv]
            else:
                iv[1] = a - 1
            self._saqla()
            self._farq_bildir(peers, self._navbat() is None or not self._farq_tayyor())

    def _dum_soral(self, gacha=0):
        """gacha — shu id gacha hammasi bazada bo'lishi kerak; 0 — tepani bir tekshirib qo'y."""
        if gacha:
            self._dum_gacha = max(self._dum_gacha, gacha)
        else:
            self._dum_tekshir = True
        self._dum_ev.set()

    async def _dum_vaz(self):
        """Yangi xabarlar yangilanish (update) bilan tayyor keladi va shu zahoti yoziladi; bu vazifa
        faqat orada tushib qolganlarini so'raydi va «yuqori» belgisini suradi. Yangilanish kelmasa
        ham har DUM_KUT soniyada tepaga bir qaraydi (yangilanish o'tkazib yuborilgan bo'lsa)."""
        while True:
            try:
                await asyncio.wait_for(self._dum_ev.wait(), DUM_KUT)
                await asyncio.sleep(1.0)            # ketma-ket kelayotganlari yetib olsin
            except asyncio.TimeoutError:
                self._dum_tekshir = True
            self._dum_ev.clear()
            await self._tinglovchi_tekshir()
            gacha, self._dum_gacha = self._dum_gacha, 0
            tekshir, self._dum_tekshir = self._dum_tekshir, False
            ozg = set()
            while gacha > self.yuqori:              # yangilanishlar orasidagi bo'shliq
                a = self.yuqori + 1
                b = min(gacha, a + 999)
                yoq = self._yoqlari(a, b)
                if len(yoq) > DUM_BOLAK:            # katta bo'shliq — shoshilmay, tejamkor navbatda
                    self.ish.insert(0, [a, b])
                    self.yuqori = max(self.yuqori, b)
                    self._saqla()                   # «Javobsiz» bo'limi shu oraliq o'qilmaganini darrov bilsin
                    self._skan_ev.set()
                elif yoq:
                    _, peers = await self._ol(yoq, True)
                    ozg |= peers
                self.yuqori = max(self.yuqori, b)
            birinchi = True
            while tekshir:                          # tepadan yuqorida ko'rilmagan xabar bormi
                a = self.yuqori + 1
                # birinchi qarash darrov; topilsa (yangilanish o'tkazib yuborilgan) davomi tejamkor
                eng, peers = await self._ol(range(a, a + DUM_BOLAK), birinchi)
                birinchi = False
                ozg |= peers
                if not eng:
                    break
                self.yuqori = max(self.yuqori, eng)
                self._saqla()
            ids, self._yangila = sorted(self._yangila), set()
            for i in range(0, len(ids), BOLAK):     # egasi haqida ma'lumot kelmagan xabarlar
                _, peers = await self._ol(ids[i:i + BOLAK], True)
                ozg |= peers
            self._saqla()
            if ozg:
                self._bildir(ozg)

    def _hodisa(self, ev):
        """Yangilanish ichida tayyor kelgan xabarni so'rovsiz, to'g'ridan-to'g'ri yozadi."""
        m = ev.message
        if self.baza is None or not isinstance(m.peer_id, (types.PeerUser, types.PeerChat)):
            return None
        ents = list((getattr(ev, "_entities", None) or {}).values())
        self.son["hodisa"] += 1
        _, peers, _ = self._yoz([m], ents, ents)
        if isinstance(m.peer_id, types.PeerUser) and not self.baza.c.execute(
                "SELECT 1 FROM users WHERE id=? AND access_hash IS NOT NULL",
                (m.peer_id.user_id,)).fetchone():
            self._yangila.add(m.id)                 # egasi haqida ma'lumot kelmadi — bitta so'rov
        if peers:
            self._bildir(peers)
        return m

    async def _h_yangi(self, ev):
        yangi_odam = None
        try:
            m0 = ev.message
            if (self.xabarchi and self.baza is not None and not m0.out
                    and isinstance(getattr(m0, "peer_id", None), types.PeerUser)):
                yangi_odam = self.baza.c.execute("SELECT 1 FROM dialogs WHERE peer=?",
                                                 (m0.peer_id.user_id,)).fetchone() is None
        except Exception:
            yangi_odam = None
        try:
            m = self._hodisa(ev)
        except Exception:
            log.exception("%s: yangilanishni yozishda xato", self.id)
            m = ev.message if isinstance(getattr(ev.message, "peer_id", None),
                                         (types.PeerUser, types.PeerChat)) else None
        if m is not None:
            self._pts_kor(ev, m.id)
            self._dum_soral(m.id)
            if yangi_odam is not None:
                self._xabar_ber(m, yangi_odam)

    def _xabar_ber(self, m, yangi_odam):
        """Jonli kelgan kiruvchi xabar haqida ilovaga xabar beradi (bildirishnoma uchun)."""
        try:
            peer = m.peer_id.user_id
            r = self.baza.c.execute(
                "SELECT x.text, x.kind, u.first_name, u.last_name, u.username, d.ovozsiz FROM messages x "
                "LEFT JOIN users u ON u.id=x.peer LEFT JOIN dialogs d ON d.peer=x.peer WHERE x.id=?", (m.id,)).fetchone()
            if r is None or self.xabarchi is None or B.jimmi(r["ovozsiz"]):
                return
            ism = " ".join(v for v in (r["first_name"], r["last_name"]) if v).strip()
            ism = ism or (("@" + r["username"]) if r["username"] else "ID %d" % peer)
            d = {"bot": self.id, "peer": peer, "id": m.id, "ism": ism[:80],
                 "matn": (r["text"] or "")[:160], "tur": r["kind"],
                 "vaqt": int(time.time()), "birinchi": bool(yangi_odam)}
            soz = self.baza.kuzat_soz(r["text"]) if B._soz_int(self.baza.c, "kuzat_bildir") else None
            if soz:             # kuzatuv so'zi uchradi: bildirishnoma rejimi «o'chiq» bo'lsa ham chiqadi
                d.update(majbur=True, sarlavha="Kuzatuv «%s»: %s" % (soz[:24], ism[:40]), bolim="kuzatuv")
            self.xabarchi(d)
        except Exception:
            log.exception("%s: bildirishnoma tayyorlashda xato", self.id)

    async def _h_tahrir(self, ev):
        try:
            m = self._hodisa(ev)
            if m is not None:
                self._pts_kor(ev)
                if self._voqea:
                    self._jonli_tahrir.add(m.id)
                if self._yangila:
                    self._dum_ev.set()
        except Exception:
            log.exception("%s: tahrirni yozishda xato", self.id)
            if isinstance(getattr(ev.message, "peer_id", None), (types.PeerUser, types.PeerChat)):
                self._yangila.add(ev.message.id)
                self._dum_ev.set()

    async def _h_ochirildi(self, ev):
        if ev.is_channel or not self.baza:
            return
        peers = self.baza.ochirilgan(ev.deleted_ids)
        self.baza.c.commit()
        self._pts_kor(ev)
        if peers:
            self._bildir(peers)

    async def _h_toxtatdi(self, ev):
        """Odam botni to'xtatdi (blokladi) yoki qayta yoqdi."""
        if self.baza is None:
            return
        try:
            t = int(ev.date.timestamp()) if ev.date else int(time.time())
            self._belgilandi(self.baza.toxtatgan_yoz(ev.user_id, t if ev.stopped else None))
        except Exception:
            log.exception("%s: «botni to'xtatdi» hodisasini yozishda xato", self.id)

    async def _h_sorovnoma(self, u):
        """So'rovnomada ovoz berildi yoki u yopildi: natija shu so'rovnoma turgan xabarga yoziladi (Telegram'ga so'rov ketmaydi)."""
        if self.baza is None:
            return
        try:
            def yangi(eski):
                if u.poll is not None:
                    return _sorov_qosh(eski, _sorovnoma(u.poll, u.results))
                return _sorov_natija(eski, u.results)
            peers = self.baza.sorovnoma_yoz(str(u.poll_id), yangi)
            self.baza.c.commit()
            if peers:
                self._bildir(peers)
        except Exception:
            log.exception("%s: so'rovnoma natijasini yozishda xato", self.id)

    # ------------------------------------------------------------ ilovadagi belgilar (Telegram'ga yuborilmaydi)
    def _belgilandi(self, peers):
        self.baza.c.commit()
        if peers:
            self._bildir(peers)
        return sorted(peers)

    def _bazali(self):
        if self.baza is None:
            raise Xato("Bot hali ulanmagan.")

    def belgi(self, amal, peers=None, qiymat=None, tur=None):
        """oqildi (peers=None — «tur» bo'limining hammasi, qiymat — shu xabar id sigacha) | oqilmadi | qada | yech | arxiv | arxivdan |
        ovozsiz (qiymat: 0, 1 yoki unix vaqt) | izoh (qiymat — matn). Qaytaradi: o'zgargan suhbatlar."""
        self._bazali()
        if amal == "oqildi":
            return self._belgilandi(self.baza.oqildi(peers, qiymat, tur))
        if amal == "javob_kerakmas":            # «Javobsiz» bo'limidan olish (peers=None — hammasini)
            return self._belgilandi(self.baza.javob_kerakmas(peers))
        if amal == "kuzat_korildi":             # kuzatuv so'zi uchragan xabar ko'rildi (peers=None — hammasi)
            return self._belgilandi(self.baza.kuzat_korildi(peers))
        if amal not in ("oqilmadi", "qada", "yech", "arxiv", "arxivdan", "ovozsiz", "izoh") or not peers:
            raise Xato("Noma'lum buyruq.")
        if amal == "izoh":
            return self._belgilandi(self.baza.izoh_yoz(peers[0], qiymat))
        return self._belgilandi(self.baza.belgila(peers, amal, qiymat))

    def zaxira_tikla(self, d):
        """Belgilar zaxirasidan shu botga tegishli bo'limni qo'shadi (d — B.zaxira_tekshir natijasi). Qaytaradi: hisobot."""
        self._bazali()
        try:
            h, _ = self.baza.zaxira_tikla(d)
        finally:
            self.baza.c.commit()            # qo'shib tiklanadi: yarmida to'xtasa ham yozilgani zarar qilmaydi
        self._jv_aytilgan = 0
        self._bildir(None)
        return h

    def sozla(self, kalit, qiymat):
        """Botning shu ilovadagi sozlamasi (Telegram'ga yuborilmaydi): B.SOZ dagi kalitlar va «kuzat» — so'zlar ro'yxati.
        Qaytaradi: hamma sozlamalar."""
        self._bazali()
        self.baza.soz_yoz(str(kalit), qiymat)
        self.baza.c.commit()
        self._jv_aytilgan = 0           # ogohlantirish muddati o'zgargan bo'lishi mumkin: qaytadan hisoblanadi
        self._bildir(None)
        return B.sozlama(self.oq)

    async def _jv_vaz(self):
        """«Javobsiz» bo'limi vaqtga bog'liq: xabar kelgan lahzada suhbat u yerda yo'q, B.JAVOB_KUT soniya javob bo'lmasagina tushadi.
        Shu vazifa o'sha lahzani ushlab oynani yangilaydi va (yoqilgan bo'lsa) «bot javob bermayapti» deb ogohlantiradi."""
        oldin = None
        while True:
            await asyncio.sleep(JV_TEK)
            if self.baza is None:
                continue
            hozir = self.baza.javobsizlar()
            if oldin is not None and hozir - oldin:
                self._bildir(hozir - oldin)
            oldin = hozir
            self._jv_ogoh()

    def _jv_ogoh(self):
        """Bot belgilangan muddat ichida javob bermagan suhbatlar paydo bo'lsa (yoki ko'paysa) bitta bildirishnoma beradi."""
        daq = B._soz_int(self.baza.c, "jv_ogoh")
        if not daq or self.xabarchi is None:
            self._jv_aytilgan = 0
            return
        n, r = self.baza.javob_kutgan(daq * 60)
        self._jv_aytilgan = min(self._jv_aytilgan, n)
        hozir = time.time()
        if n <= self._jv_aytilgan or (self._jv_aytilgan and hozir - self._jv_vaqt < JV_OGOH_ORA):
            return
        self._jv_aytilgan, self._jv_vaqt = n, hozir
        ism = " ".join(v for v in (r["first_name"], r["last_name"]) if v).strip()
        ism = ism or (("@" + r["username"]) if r["username"] else "ID %d" % r["peer"])
        bot = ("@" + self.men["username"]) if (self.men or {}).get("username") else "Bot"
        kutdi = max(daq, int((hozir - (r["last_date"] or hozir)) // 60))
        if n == 1:
            sarlavha, matn = "%s javob bermadi: %s" % (bot, ism[:40]), (r["text"] or "")[:160]
        else:
            sarlavha, matn = bot + " javob bermayapti", "%d ta suhbat javobsiz. Eng uzoq kutgani: %s, %d daqiqa." % (n, ism[:60], kutdi)
        log.info("%s: %d ta suhbat %d daqiqadan beri javobsiz — ogohlantirildi", self.id, n, daq)
        self.xabarchi({"bot": self.id, "peer": r["peer"], "id": 0, "ism": ism[:80], "matn": matn, "tur": r["kind"] if n == 1 else None,
                       "vaqt": int(hozir), "birinchi": False, "majbur": True, "sarlavha": sarlavha, "bolim": "javobsiz"})

    def jild(self, amal, jid=None, nom=None, peers=(), ichida=True):
        """yoz (jid=None — yangi jild; peers berilsa darrov ichiga qo'shiladi) | ochir | azo."""
        self._bazali()
        if amal == "yoz":
            jid = self.baza.jild_yoz(nom, jid)
            if peers:
                self.baza.jild_azo(jid, peers, True)
        elif amal == "ochir":
            self.baza.jild_ochir(jid)
        elif amal == "azo" and peers:
            self.baza.jild_azo(jid, peers, ichida)
        else:
            raise Xato("Noma'lum buyruq.")
        self.baza.c.commit()
        self._bildir(peers)
        return jid

    def tayyor(self, amal, tid=None, nom=None, matn=None, bezak=None):
        """Tayyor javoblar: yoz (tid=None — yangisi) | ochir. Qaytaradi: tayyor javob id si."""
        self._bazali()
        if amal == "yoz":
            matn, bz = _bezakli(matn, bezak)
            if len(matn) > MATN_MAKS:
                raise Xato("Matn %d belgidan uzun." % MATN_MAKS)
            tid = self.baza.tayyor_yoz(nom, matn, _bezak(SimpleNamespace(entities=bz)), tid)
        elif amal == "ochir":
            self.baza.tayyor_ochir(tid)
        else:
            raise Xato("Noma'lum buyruq.")
        self.baza.c.commit()
        return tid

    # ------------------------------------------------------------ yuborish
    async def odam_aniqla(self, peer, qayta=False):
        """Ro'yxati botning o'z bazasidan olingan, Telegram ma'lumoti hali yo'q odamni bitta so'rov bilan
        aniqlaydi: ism, username, profil rasmi va yozish uchun kalit (bot uchun access_hash=0 yetarli).
        Har odam uchun bir marta uriniladi (qayta=True — yana bir marta)."""
        if peer <= 0 or self.holat != "tayyor" or self.baza is None or self.oq is None:
            return False
        r = self.oq.execute("SELECT access_hash FROM users WHERE id=?", (peer,)).fetchone()
        if r is not None and r[0] is not None:
            return True
        if peer in self._aniq and not qayta:
            return False
        self._aniq.add(peer)
        try:
            us = await self._sorov(functions.users.GetUsersRequest([types.InputUser(peer, 0)]), True)
            odam = [_user(u) for u in us if isinstance(u, types.User) and u.id == peer
                    and u.access_hash is not None and not getattr(u, "min", False)]
            if not odam or self.baza is None:
                return False
            self.baza.user_yoz(odam)
            self.baza.c.commit()
            self._bildir({peer})
            return True
        except (asyncio.CancelledError, TokenKerak):
            raise
        except Exception as e:
            log.info("%s: odam aniqlanmadi (%s): %r", self.id, peer, e)
            return False

    async def _kirish_peer(self, peer):
        if peer < 0:
            return types.InputPeerChat(-peer)
        r = self.oq.execute("SELECT access_hash FROM users WHERE id=?", (peer,)).fetchone()
        if r and r[0] is not None:
            return types.InputPeerUser(peer, r[0])
        if await self.odam_aniqla(peer, True):
            r = self.oq.execute("SELECT access_hash FROM users WHERE id=?", (peer,)).fetchone()
            if r and r[0] is not None:
                return types.InputPeerUser(peer, r[0])
        try:
            return await asyncio.wait_for(self.client.get_input_entity(types.PeerUser(peer)), AMAL_KUT)
        except Exception:
            raise Xato("Bu suhbatdosh ma'lumoti hali to'liq yuklanmagan.")

    def _tayyormi(self):
        if self.holat != "tayyor" or self.client is None or self.baza is None:
            raise Xato("Bot hali ulanmagan.")

    async def yubor(self, peer, matn, javob=None, bezak=None):
        self._tayyormi()
        matn, bz = _bezakli(matn, bezak)
        if not matn:
            raise Xato("Xabar bo'sh.")
        if len(matn) > MATN_MAKS:
            raise Xato("Xabar %d belgidan uzun." % MATN_MAKS)
        ip = await self._kirish_peer(peer)
        try:
            m = await asyncio.wait_for(self.client.send_message(ip, matn, parse_mode=None, formatting_entities=bz or None, reply_to=javob or None), AMAL_KUT)
        except (errors.RPCError,) + _ALOQA_XATO as e:
            raise self._yub_xato(e, peer, "xabar yuborilmadi")
        x = _xabar(m, {})
        if x:
            peers, _ = self.baza.xabar_yoz([x])
            self.baza.qol_yoz([m.id])
            # javob yozilgan suhbat ko'rilgan hisoblanadi; xabar yetib borgan bo'lsa odam botni bloklamagan
            self._belgilandi(peers | self.baza.oqildi([peer]) | self.baza.toxtatgan_yoz(peer, None))
        self._dum_soral(m.id)
        return m.id

    # ------------------------------------------------------------ yuborilgan xabarni tahrirlash va o'chirish
    def _oz_xabari(self, peer, mid):
        """Shu suhbatdagi, bot yuborgan va o'chirilmagan xabar ekanini tekshiradi."""
        r = self.baza.c.execute("SELECT peer, out, deleted FROM messages WHERE id=?", (mid,)).fetchone()
        if r is None or r["peer"] != peer:
            raise Xato("Xabar topilmadi.")
        if not r["out"]:
            raise Xato("Faqat bot yuborgan xabarni o'zgartirish yoki o'chirish mumkin.")
        if r["deleted"]:
            raise Xato("Bu xabar allaqachon o'chirilgan.")

    async def _asl_xabar(self, mid):
        """Xabarning Telegram'dagi hozirgi holati (o'chirilgan bo'lsa — None). Bazadagi nusxasi ham yangilanadi."""
        try:
            r = await asyncio.wait_for(self._sorov(functions.messages.GetMessagesRequest(id=[mid]), True), AMAL_KUT)
        except asyncio.TimeoutError:
            s = self.kutish - time.time()
            raise Xato("Telegram %s kutishni so'radi." % muddat(s) if s > 0 else "Telegram javob bermadi — internetni tekshiring.")
        xab = getattr(r, "messages", ())
        _, peers, _ = self._yoz(xab, getattr(r, "users", ()), getattr(r, "chats", ()))
        if peers:
            self._bildir(peers)
        return next((m for m in xab if m.id == mid and not isinstance(m, types.MessageEmpty)), None)

    async def _amal(self, req, mid):
        """Tahrirlash yoki o'chirish so'rovi: o'qish navbatini kutmaydi. Javob kelmay qolsa (Telegram bajargan bo'lishi ham
        mumkin), aloqa tiklangach shu xabar qayta o'qiladi — ilova haqiqiy holatni ko'rsatadi."""
        self._tayyormi()
        try:
            return await asyncio.wait_for(self.client(req), AMAL_KUT)
        except _ALOQA_XATO:
            self._yangila.update(mid if isinstance(mid, (list, tuple)) else [mid])
            self._dum_ev.set()
            raise

    async def tahrir_tekshir(self, peer, mid):
        """Tahrir boshlanganda so'raladi: matn yozib bo'lingach emas, oldindan ma'lum bo'lsin. Qaytaradi: nega bo'lmasligi yoki None."""
        self._tayyormi()
        self._oz_xabari(peer, mid)
        try:
            return _tahrir_yoq(await self._asl_xabar(mid))
        except errors.RPCError as e:
            raise self._yub_xato(e, peer, "xabar o'qilmadi")

    async def tahrirla(self, peer, mid, matn, bezak=None):
        """Bot yuborgan xabarning matnini (rasm yoki faylda — ostidagi izohini) o'zgartiradi."""
        self._tayyormi()
        matn, bz = _bezakli(matn, bezak)
        self._oz_xabari(peer, mid)
        try:
            m = await self._asl_xabar(mid)
            yoq = _tahrir_yoq(m)
            if yoq:
                raise Xato(yoq)
            izoh = _media(m.media)[0] is not None
            if not matn and not izoh:
                raise Xato("Xabar bo'sh. Kerak bo'lmasa, uni o'chirish mumkin.")
            if len(matn) > (IZOH_MAKS if izoh else MATN_MAKS):
                raise Xato("%s %d belgidan uzun." % (("Izoh", IZOH_MAKS) if izoh else ("Xabar", MATN_MAKS)))
            bz, tugma = _asl_bezak(m, matn, bz, self._kalit), _asl_tugma(m.reply_markup, self._kalit)
            asl = {"invert_media": m.invert_media or None} if izoh else _asl_havola(m, matn, bz)
            r = await self._amal(functions.messages.EditMessageRequest(
                peer=await self._kirish_peer(peer), id=mid, message=matn, entities=bz or None, reply_markup=tugma, **asl), mid)
        except _xatolar("MessageNotModifiedError"):
            return                                      # Telegram'dagisi ham aynan shunday
        except (errors.RPCError,) + _ALOQA_XATO as e:
            raise self._tahrir_xato(e, peer)
        yan = getattr(r, "updates", None) or [getattr(r, "update", None)]
        xab = [u.message for u in yan if isinstance(u, types.UpdateEditMessage) and u.message.id == mid]
        if not xab:
            await self._asl_xabar(mid)
            return
        _, peers, _ = self._yoz(xab, getattr(r, "users", ()), getattr(r, "chats", ()))
        if peers:
            self._bildir(peers)

    async def xabar_ochir(self, peer, mid):
        """Bot yuborgan xabarni suhbatdoshning chatidan ham o'chiradi. Ilovada matni «o'chirilgan» belgisi bilan qoladi."""
        self._tayyormi()
        self._oz_xabari(peer, mid)
        try:
            r = await self._amal(functions.messages.DeleteMessagesRequest(id=[mid], revoke=True), mid)
            if not getattr(r, "pts_count", 0) and await self._asl_xabar(mid) is not None:
                raise Xato("Telegram xabarni o'chirmadi. " + OCHIR_MUDDAT)
        except _xatolar("MessageDeleteForbiddenError"):
            raise Xato("Telegram bu xabarni o'chirishga ruxsat bermadi. " + OCHIR_MUDDAT)
        except (errors.RPCError,) + _ALOQA_XATO as e:
            raise self._yub_xato(e, peer, "xabar o'chirilmadi")
        self._belgilandi(self.baza.ochirilgan([mid]))

    async def xabarlar_ochir(self, peer, idlar):
        """Bot yuborgan bir nechta xabarni bitta so'rov bilan o'chiradi. Qaytaradi: haqiqatan o'chganlarining raqamlari."""
        self._tayyormi()
        ids = sorted({int(i) for i in idlar})
        if not ids:
            raise Xato("Xabar tanlanmagan.")
        if len(ids) > KOP_MAKS:
            raise Xato("Bir martada %d tagacha xabar o'chiriladi." % KOP_MAKS)
        for mid in ids:
            self._oz_xabari(peer, mid)
        try:
            r = await self._amal(functions.messages.DeleteMessagesRequest(id=ids, revoke=True), ids)
            ochgan = ids
            if getattr(r, "pts_count", 0) != len(ids):
                # hammasi o'chmadi (masalan, ayrimlari 48 soatdan eski): qaysilari qolganini Telegram'ning o'zidan so'raymiz
                j = await asyncio.wait_for(self._sorov(functions.messages.GetMessagesRequest(id=ids), True), AMAL_KUT)
                xab = getattr(j, "messages", ())
                _, peers, _ = self._yoz(xab, getattr(j, "users", ()), getattr(j, "chats", ()))
                if peers:
                    self._bildir(peers)
                qolgan = {m.id for m in xab if not isinstance(m, types.MessageEmpty)}
                ochgan = [i for i in ids if i not in qolgan]
                if not ochgan:
                    raise Xato("Telegram xabarlarni o'chirmadi. " + OCHIR_MUDDAT)
        except _xatolar("MessageDeleteForbiddenError"):
            raise Xato("Telegram bu xabarlarni o'chirishga ruxsat bermadi. " + OCHIR_MUDDAT)
        except asyncio.TimeoutError:
            raise Xato("Telegram javob bermadi — internetni tekshiring.")
        except (errors.RPCError,) + _ALOQA_XATO as e:
            raise self._yub_xato(e, peer, "xabarlar o'chirilmadi")
        self._belgilandi(self.baza.ochirilgan(ochgan))
        return ochgan

    def _kalit(self, uid):
        r = self.baza.c.execute("SELECT access_hash FROM users WHERE id=?", (uid,)).fetchone()
        return r[0] if r and r[0] is not None else 0    # botlarga 0 ham yetadi

    def _tahrir_xato(self, e, peer):
        for nomlar, matn in ((("MessageEditTimeExpiredError",), "Bu xabarni tahrirlash muddati o'tgan."),
                             (("MessageAuthorRequiredError", "InlineBotRequiredError"), "Faqat bot yuborgan xabarni tahrirlash mumkin."),
                             (("MessageIdInvalidError", "MsgIdInvalidError"), "Telegram bu xabarni tahrirlashga ruxsat bermadi."),
                             (("MessageTooLongError",), "Xabar %d belgidan uzun." % MATN_MAKS),
                             (("MediaCaptionTooLongError",), "Izoh %d belgidan uzun." % IZOH_MAKS),
                             (("MessageEmptyError",), "Xabar bo'sh bo'lib qoldi.")):
            if isinstance(e, _xatolar(*nomlar)):
                return Xato(matn)
        if isinstance(e, _TUGMA_XATO):
            return Xato("Xabar ostidagi tugmalarni Telegram qayta qabul qilmadi, shuning uchun xabar o'zgartirilmadi.")
        return self._yub_xato(e, peer, "o'zgartirish saqlanmadi")

    def _yub_xato(self, e, peer, nima="fayl yuborilmadi"):
        """Yuborishdagi Telegram xatosi -> odam tushunadigan xabar."""
        if isinstance(e, _KUT_XATO):
            return Xato("Telegram %s kutishni so'radi." % muddat(e.seconds))
        if isinstance(e, _xatolar("UserIsBlockedError")):
            self._belgilandi(self.baza.toxtatgan_yoz(peer, int(time.time())))
            return Xato("Bu odam botni bloklagan — xabar yetib bormaydi.")
        if isinstance(e, _xatolar("InputUserDeactivatedError", "UserDeactivatedError")):
            return Xato("Bu akkaunt o'chirilgan.")
        if isinstance(e, _YOZ_XATO):
            return Xato("Bu suhbatga yozib bo'lmaydi.")
        if isinstance(e, _OVOZ_XATO):
            return Xato("Bu odam ovozli xabar qabul qilmaydi (o'zining maxfiylik sozlamasida taqiqlagan).")
        if isinstance(e, _RASM_XATO):
            return Xato("Telegram bu rasmni qabul qilmadi — «Fayl qilib yuborish» ni belgilab ko'ring.")
        if isinstance(e, _ALOQA_XATO):
            return Xato("Aloqa uzildi — %s." % nima)
        return Xato("Telegram rad etdi: %s" % (getattr(e, "message", None) or type(e).__name__))

    # ------------------------------------------------------------ so'rovnoma
    async def _media_yubor(self, peer, media, kalit, javob=None, nima="xabar yuborilmadi", xato=None):
        """Tayyor mediani (so'rovnoma, stiker) bitta so'rov bilan yuboradi. Tasodifiy raqami `kalit` bo'yicha eslab qolinadi:
        javobi kelmay qolib qayta urinilsa, xabar ikki marta bormaydi. Qaytaradi: yangi xabar raqami (Telegram qaytarmasa None)."""
        ip = await self._kirish_peer(peer)
        kalit, hozir = (peer,) + tuple(kalit), time.monotonic()
        for k in [k for k, (_, t) in self._md_rid.items() if hozir - t > RID_MUDDAT]:
            del self._md_rid[k]                         # eskirgan: endi bu — yangi xabar
        rid = self._md_rid.setdefault(kalit, (int.from_bytes(secrets.token_bytes(8), "big", signed=True), hozir))[0]
        try:
            j = await asyncio.wait_for(self.client(functions.messages.SendMediaRequest(
                peer=ip, media=media, message="", random_id=rid,
                reply_to=types.InputReplyToMessage(reply_to_msg_id=int(javob)) if javob else None)), AMAL_KUT)
        except _xatolar("RandomIdDuplicateError"):
            self._md_rid.pop(kalit, None)
            self._dum_soral()                           # oldingi urinishda yetib borgan ekan (javobi yo'lda yo'qolgan)
            return None
        except _ALOQA_XATO as e:
            self._dum_soral()
            raise self._yub_xato(e, peer, nima)
        except errors.RPCError as e:
            self._md_rid.pop(kalit, None)
            raise (xato(e) if xato else None) or self._yub_xato(e, peer, nima)
        self._md_rid.pop(kalit, None)
        m = self._ketgani(peer, j).get(rid)
        return m.id if m is not None else None

    async def sorovnoma(self, peer, savol, variantlar, anonim=True, kop=False, togri=None, izoh=None, javob=None):
        """So'rovnoma yuboradi. togri — viktorina: to'g'ri variantning tartib raqami (0 dan), izoh — noto'g'ri javob berganga
        ko'rinadigan tushuntirish. Qaytaradi: xabar raqami."""
        self._tayyormi()
        savol = str(savol or "").strip()
        if not savol:
            raise Xato("So'rovnoma savoli yozilmagan.")
        if len(savol) > SOROV_SAVOL:
            raise Xato("Savol %d belgidan uzun bo'lmasin." % SOROV_SAVOL)
        if not isinstance(variantlar, (list, tuple)) or not all(isinstance(v, str) for v in variantlar):
            raise Xato("Variantlar noto'g'ri.")
        var = [" ".join(v.split()) for v in variantlar]
        if not SOROV_KAM <= len(var) <= SOROV_KOP:
            raise Xato("Variantlar soni %d tadan %d tagacha bo'lsin." % (SOROV_KAM, SOROV_KOP))
        ko = set()
        for v in var:
            if not v:
                raise Xato("Bo'sh variant bor — to'ldiring yoki olib tashlang.")
            if len(v) > SOROV_VARIANT:
                raise Xato("«%s…»: variant %d belgidan uzun bo'lmasin." % (v[:20], SOROV_VARIANT))
            if v.casefold() in ko:
                raise Xato("«%s» varianti ikki marta yozilgan." % v[:40])
            ko.add(v.casefold())
        quiz = togri is not None
        if quiz:
            if isinstance(togri, bool) or not isinstance(togri, int) or not 0 <= togri < len(var):
                raise Xato("Viktorinada to'g'ri javob belgilanmagan.")
            if kop:
                raise Xato("Viktorinada faqat bitta javob tanlanadi.")
        izoh = str(izoh or "").strip() if quiz else ""
        if len(izoh) > SOROV_IZOH or izoh.count("\n") > 2:
            raise Xato("Izoh %d belgidan va 3 qatordan oshmasin." % SOROV_IZOH)
        tm = lambda t: types.TextWithEntities(text=t, entities=[])      # noqa: E731
        media = types.InputMediaPoll(
            poll=types.Poll(id=0, question=tm(savol), answers=[types.PollAnswer(text=tm(v), option=str(i).encode()) for i, v in enumerate(var)],
                            hash=0, public_voters=(not anonim) or None, multiple_choice=bool(kop) or None, quiz=quiz or None),
            correct_answers=[togri] if quiz else None, solution=izoh or None, solution_entities=[] if izoh else None)

        def xato(e):
            n = type(e).__name__
            if n.startswith(("Poll", "Quiz")) or "PublicVoters" in n:
                return Xato("Telegram bu so'rovnomani qabul qilmadi (%s) — variantlar soni va uzunligini tekshiring."
                            % (getattr(e, "message", None) or n))
            return None
        mid = await self._media_yubor(peer, media, ("sorov", savol, tuple(var), bool(anonim), bool(kop), togri, izoh, javob),
                                      javob, "so'rovnoma yuborilmadi", xato)
        if mid is not None and quiz:        # to'g'ri javobni Telegram botga qaytarmasligi mumkin — o'zimiz yozib qo'yamiz
            def qosh(eski):
                return dict(eski, togri=eski.get("togri") or [togri], **({"izoh": izoh} if izoh and not eski.get("izoh") else {}))
            r = self.baza.c.execute("SELECT info FROM messages WHERE id=? AND kind='poll'", (mid,)).fetchone()
            eski = B._j(r[0]) if r and r[0] else None
            if isinstance(eski, dict) and qosh(eski) != eski:
                self.baza.c.execute("UPDATE messages SET info=? WHERE id=?", (B._dumps(qosh(eski)), mid))
                self.baza.c.commit()
                self._bildir({peer})
        return mid

    async def sorovnoma_yop(self, peer, mid):
        """Bot yuborgan so'rovnomani yopadi: endi ovoz berib bo'lmaydi. Qaytarib bo'lmaydi."""
        self._tayyormi()
        self._oz_xabari(peer, mid)
        r = self.baza.c.execute("SELECT kind, info FROM messages WHERE id=?", (mid,)).fetchone()
        i = B._j(r["info"]) if r and r["kind"] == "poll" else None
        if not isinstance(i, dict) or not str(i.get("pid") or "").lstrip("-").isdigit():
            raise Xato("Bu xabar so'rovnoma emas.")
        if i.get("yopiq"):
            raise Xato("So'rovnoma allaqachon yopilgan.")
        try:
            j = await self._amal(functions.messages.EditMessageRequest(
                peer=await self._kirish_peer(peer), id=mid, media=types.InputMediaPoll(poll=types.Poll(
                    id=int(i["pid"]), question=types.TextWithEntities(text="", entities=[]), answers=[], hash=0, closed=True))), mid)
        except _xatolar("MessageNotModifiedError"):
            j = None
        except (errors.RPCError,) + _ALOQA_XATO as e:
            raise self._tahrir_xato(e, peer)
        yan = getattr(j, "updates", None) or [getattr(j, "update", None)]
        xab = [u.message for u in yan if isinstance(u, types.UpdateEditMessage) and u.message.id == mid]
        peers = set()
        if xab:
            _, peers, _ = self._yoz(xab, getattr(j, "users", ()), getattr(j, "chats", ()))
            for u in yan:                               # natija alohida yangilanish bo'lib ham keladi
                if isinstance(u, types.UpdateMessagePoll):
                    await self._h_sorovnoma(u)
        elif j is not None:
            await self._asl_xabar(mid)
        ok = self.baza.sorovnoma_yoz(str(i["pid"]), lambda e: dict(e, yopiq=1))      # javobda belgisi kelmagan bo'lsa ham yopilgan
        self.baza.c.commit()
        if peers or ok:
            self._bildir(peers | ok)

    async def sorovnoma_yangila(self, peer, mid):
        """So'rovnomaning hozirgi natijasini Telegram'dan so'raydi (bitta so'rov): ilova yopiq turganda berilgan ovozlar
        o'zi kelmaydi — shu yo'l bilan ko'rinadi."""
        self._tayyormi()
        r = self.baza.c.execute("SELECT peer, kind, deleted FROM messages WHERE id=?", (mid,)).fetchone()
        if r is None or r["peer"] != peer:
            raise Xato("Xabar topilmadi.")
        if r["kind"] != "poll":
            raise Xato("Bu xabar so'rovnoma emas.")
        if r["deleted"]:
            raise Xato("Bu xabar allaqachon o'chirilgan.")
        try:
            m = await self._asl_xabar(mid)
        except errors.RPCError as e:
            raise self._yub_xato(e, peer, "natija o'qilmadi")
        except _ALOQA_XATO as e:
            raise self._yub_xato(e, peer, "natija o'qilmadi")
        if m is None:
            raise Xato("Xabar Telegram'da topilmadi — o'chirilgan bo'lishi mumkin.")

    # ------------------------------------------------------------ stiker
    # Botning o'z stikerlar ro'yxati bo'lmaydi: foydalanuvchi to'plamni havolasi bilan qo'shadi, ro'yxati bot bazasida saqlanadi.
    # To'plam tarkibi (hujjatlar) xotirada turadi; rasmlari kerak bo'lganda yuklanib, umumiy fayl keshiga tushadi.
    def _stiker_royxat(self):
        try:
            r = json.loads(self.baza.meta("stiker") or "[]")
        except ValueError:
            r = []
        return [x for x in r if isinstance(x, list) and len(x) == 3 and isinstance(x[0], str) and isinstance(x[1], str) and isinstance(x[2], int)] \
            if isinstance(r, list) else []

    def stiker_toplamlar(self):
        """Ilovaga qo'shilgan stiker to'plamlari (oxirgi qo'shilgani birinchi)."""
        return [{"nom": n, "sarlavha": s, "soni": k} for n, s, k in self._stiker_royxat()]

    def _stiker_royxatda(self, nom):
        n = next((x[0] for x in self._stiker_royxat() if isinstance(nom, str) and x[0].lower() == nom.lower()), None)
        if n is None:
            raise Xato("Bu to'plam ro'yxatda yo'q.")
        return n

    @staticmethod
    def _stiker_nomi(matn):
        """Havola yoki qisqa nom -> to'plamning qisqa nomi."""
        t = str(matn or "").strip()
        m = STIKER_HAVOLA_RE.fullmatch(t)
        if m:
            t = m.group(1) or m.group(2)
        if not STIKER_NOM_RE.fullmatch(t):
            raise Xato("To'plam havolasi noto'g'ri. Telegram'da to'plamni ochib, «Ulashish» havolasini qo'ying — masalan, t.me/addstickers/Animals.")
        return t

    async def _stiker_ol(self, manba, yangi=False):
        """To'plamni Telegram'dan oladi yoki (yaqinda olingan bo'lsa) xotiradagisini beradi. manba — qisqa nomi yoki InputStickerSetID."""
        t = self._stiker.get(manba.lower()) if isinstance(manba, str) else None
        if t and not yangi and time.monotonic() - t["vaqt"] < STIKER_YANGI:
            return t
        req = functions.messages.GetStickerSetRequest(
            stickerset=types.InputStickerSetShortName(short_name=manba) if isinstance(manba, str) else manba, hash=0)
        try:
            # o'qish navbatidan (_sorov) o'tmaydi: bu xabar o'qish emas, kutish so'ralsa eski xabarlarni o'qish sekinlashmasin
            r = await asyncio.wait_for(self.client(req), AMAL_KUT)
        except _xatolar("StickersetInvalidError"):
            raise Xato("Bunday stiker to'plami topilmadi — havolani tekshiring.")
        except _KUT_XATO as e:
            raise Xato("Telegram %s kutishni so'radi." % muddat(e.seconds))
        except errors.RPCError as e:
            raise Xato("Telegram rad etdi: %s" % (getattr(e, "message", None) or type(e).__name__))
        except _ALOQA_XATO:
            raise Xato("Aloqa uzildi — to'plam o'qilmadi.")
        s = getattr(r, "set", None)
        if not isinstance(r, types.messages.StickerSet) or not isinstance(s, types.StickerSet):
            raise Xato("To'plamni o'qib bo'lmadi.")
        if s.emojis:
            raise Xato("Bu maxsus emoji to'plami — stiker qilib yuborib bo'lmaydi.")
        hujjat = [d for d in r.documents if isinstance(d, types.Document)]
        t = {"vaqt": time.monotonic(), "nom": s.short_name, "sarlavha": s.title or s.short_name,
             "hujjat": {d.id: d for d in hujjat}, "tartib": [d.id for d in hujjat]}
        self._stiker[s.short_name.lower()] = t
        return t

    @staticmethod
    def _stiker_tavsif(d):
        emoji, w, hh = "", 0, 0
        for a in d.attributes:
            if isinstance(a, types.DocumentAttributeSticker):
                emoji = a.alt or ""
            elif isinstance(a, (types.DocumentAttributeImageSize, types.DocumentAttributeVideo)):
                w, hh = a.w, a.h
        tur = {"application/x-tgsticker": "anim", "video/webm": "video"}.get(d.mime_type, "rasm")
        return {"id": str(d.id), "emoji": emoji, "tur": tur, "w": w, "h": hh, "rasm": 1 if _rasmli(d) or (tur == "rasm" and (d.size or 0) <= STIKER_HAJM) else 0}

    async def stiker_toplam(self, nom):
        """To'plam tarkibi (oyna uchun): stikerlar tartibi bilan."""
        self._tayyormi()
        t = await self._stiker_ol(self._stiker_royxatda(nom))
        return {"nom": t["nom"], "sarlavha": t["sarlavha"], "stikerlar": [self._stiker_tavsif(t["hujjat"][i]) for i in t["tartib"]]}

    async def stiker_qosh(self, matn=None, xabar=None):
        """To'plamni ro'yxatga qo'shadi: havolasi yoki qisqa nomi bo'yicha, yoxud kelgan stiker xabari (xabar — raqami) bo'yicha.
        Qaytaradi: to'plamning qisqa nomi."""
        self._tayyormi()
        if xabar is not None:
            r = self.baza.c.execute("SELECT kind, info FROM messages WHERE id=?", (xabar,)).fetchone()
            tp = (B._j(r["info"]) or {}).get("tp") if r and r["kind"] == "sticker" and r["info"] else None
            try:
                manba = types.InputStickerSetID(id=int(tp[0]), access_hash=int(tp[1]))
            except (TypeError, ValueError, IndexError):
                raise Xato("Bu stikerning to'plami noma'lum.")
        else:
            manba = self._stiker_nomi(matn)
        t = await self._stiker_ol(manba, True)
        if not t["tartib"]:
            raise Xato("Bu to'plam bo'sh.")
        royxat = [x for x in self._stiker_royxat() if x[0].lower() != t["nom"].lower()]
        if len(royxat) >= STIKER_TOPLAM:
            raise Xato("Ko'pi bilan %d ta to'plam saqlanadi — avval keraksizini olib tashlang." % STIKER_TOPLAM)
        royxat.insert(0, [t["nom"], t["sarlavha"], len(t["tartib"])])
        self.baza.meta_yoz(stiker=B._dumps(royxat))
        self.baza.c.commit()
        return t["nom"]

    def stiker_ochir(self, nom):
        """To'plamni ilovadagi ro'yxatdan olib tashlaydi (Telegram'dagi to'plamga tegilmaydi)."""
        n = self._stiker_royxatda(nom)
        self.baza.meta_yoz(stiker=B._dumps([x for x in self._stiker_royxat() if x[0] != n]))
        self.baza.c.commit()
        self._stiker.pop(n.lower(), None)

    async def _stiker_yukla(self, nom, did, fn):
        """fn(hujjat) ni bajaradi; fayl havolasi eskirgan bo'lsa to'plam yangilanib, yana bir marta uriniladi."""
        for urinish in (0, 1):
            t = await self._stiker_ol(nom, urinish == 1)
            d = t["hujjat"].get(did)
            if d is None:
                raise Xato("Stiker topilmadi — to'plam o'zgargan bo'lishi mumkin.")
            try:
                return await fn(d)
            except _xatolar("FileReferenceExpiredError", "FileReferenceInvalidError", "FileReferenceEmptyError"):
                if urinish:
                    raise Xato("Stikerni olib bo'lmadi — keyinroq urinib ko'ring.")

    async def stiker_rasm(self, nom, did, katta=False):
        """Stikerning rasmi: kichik ko'rinishi yoki (katta=True) o'zi — oddiy rasm va video stikerlarda. Qaytaradi: (yo'l, mime)."""
        self._tayyormi()
        nom = self._stiker_royxatda(nom)
        papka = os.path.join(self.papka, "fayl", str(self.id))
        os.makedirs(papka, exist_ok=True)
        ild = os.path.join(papka, "st%d%s" % (did, "" if katta else "_k"))
        MIME = {".webp": "image/webp", ".jpg": "image/jpeg", ".png": "image/png", ".webm": "video/webm"}

        def keshda():
            for f in glob.glob(glob.escape(ild) + ".*"):
                if not f.endswith(".qism") and os.path.splitext(f)[1] in MIME:
                    return f
            return None

        async def yukla(d):
            butun = katta or not _rasmli(d)             # kichik ko'rinishi yo'q oddiy stikerda — o'zi
            if butun and (d.mime_type == "application/x-tgsticker" or (d.size or 0) > STIKER_HAJM):
                raise Xato("Bu stikerning ko'rinishi yo'q.")
            return await self.client.download_media(d, file=bytes, thumb=None if butun else -1), d

        async with self._fq.setdefault(("st", did, katta), asyncio.Lock()):
            f = keshda()
            if f:
                _ochildi(f)
                return f, MIME[os.path.splitext(f)[1]]
            try:
                async with self._st_sem:
                    data, d = await self._stiker_yukla(nom, did, yukla)
            except _KUT_XATO as e:
                raise Xato("Telegram %s kutishni so'radi." % muddat(e.seconds))
            except errors.RPCError as e:
                raise Xato("Telegram rad etdi: %s" % (getattr(e, "message", None) or type(e).__name__))
            except _ALOQA_XATO:
                raise Xato("Aloqa uzildi — stiker yuklanmadi.")
            mime, keng = ("video/webm", ".webm") if data and d.mime_type == "video/webm" and data[:4] == b"\x1a\x45\xdf\xa3" else _rasm_turi(data or b"")
            if not mime:
                raise Xato("Stikerni yuklab bo'lmadi.")
            self._qism_n += 1
            qism = "%s.%d.qism" % (ild, self._qism_n)
            with open(qism, "wb") as fh:
                fh.write(data)
            os.replace(qism, ild + keng)
            return self._kesh_hisob(ild + keng), mime

    async def stiker_yubor(self, peer, nom, did, javob=None):
        """To'plamdagi stikerni yuboradi. Qaytaradi: xabar raqami."""
        self._tayyormi()
        nom = self._stiker_royxatda(nom)

        def xato(e):
            if isinstance(e, _xatolar("FileReferenceExpiredError", "FileReferenceInvalidError", "FileReferenceEmptyError")):
                return e                                # _stiker_yukla to'plamni yangilab, qayta urinadi
            if isinstance(e, _xatolar("ChatSendStickersForbiddenError")):
                return Xato("Bu suhbatga stiker yuborish taqiqlangan.")
            if isinstance(e, _xatolar("MediaEmptyError", "DocumentInvalidError", "StickerDocumentInvalidError", "StickerIdInvalidError", "StickerInvalidError")):
                return Xato("Telegram bu stikerni qabul qilmadi — to'plamni olib tashlab, qaytadan qo'shib ko'ring.")
            return None

        async def yubor(d):
            media = types.InputMediaDocument(id=types.InputDocument(id=d.id, access_hash=d.access_hash, file_reference=d.file_reference))
            return await self._media_yubor(peer, media, ("stiker", did, javob), javob, "stiker yuborilmadi", xato), d

        mid, d = await self._stiker_yukla(nom, did, yubor)
        if mid is not None:
            # yozishmada darrov ko'rinsin: oynada ko'rilgan kichik rasm shu xabarniki ham (Telegram'dan qayta so'ralmaydi)
            ild = os.path.join(self.papka, "fayl", str(self.id))
            for f in glob.glob(glob.escape(os.path.join(ild, "st%d_k" % did)) + ".*"):
                if not f.endswith(".qism"):
                    try:
                        os.link(f, os.path.join(ild, "%d_k%s" % (mid, os.path.splitext(f)[1])))
                    except OSError:
                        pass
        return mid

    # ------------------------------------------------------------ xabarni boshqa suhbatga uzatish
    async def uzat(self, peer, kimdan, mid, yashir=False):
        """Xabarni (matn, rasm, video, fayl, …) boshqa suhbatga uzatadi: fayl qayta yuklanmaydi. yashir=True — kimdan ekani
        ko'rinmaydi. mid — bitta xabar raqami yoki bir nechtasining ro'yxati (bitta so'rov bilan, yozilgan tartibida ketadi).
        Qaytaradi: yangi xabar raqami (ro'yxat berilgan bo'lsa — ro'yxat); Telegram qaytarmagani — None."""
        self._tayyormi()
        kop = isinstance(mid, (list, tuple))
        ids = sorted({int(i) for i in mid}) if kop else [int(mid)]
        if not ids:
            raise Xato("Xabar tanlanmagan.")
        if len(ids) > KOP_MAKS:
            raise Xato("Bir martada %d tagacha xabar uzatiladi." % KOP_MAKS)
        bu = "Tanlangan xabarlardan biri" if len(ids) > 1 else "Bu xabar"
        for i in ids:
            r = self.baza.c.execute("SELECT peer, kind, deleted FROM messages WHERE id=?", (i,)).fetchone()
            if r is None or r["peer"] != kimdan:
                raise Xato("Xabar topilmadi.")
            if r["deleted"]:
                raise Xato(bu + " o'chirilgan — uni uzatib bo'lmaydi.")
            if r["kind"] == "service":
                raise Xato("Xizmat xabarini uzatib bo'lmaydi.")
        ip, manba, kal = await self._kirish_peer(peer), await self._kirish_peer(kimdan), [(peer, i, bool(yashir)) for i in ids]
        rids = [self._uz_rid.setdefault(k, int.from_bytes(secrets.token_bytes(8), "big", signed=True)) for k in kal]

        def unut():
            for k in kal:
                self._uz_rid.pop(k, None)
        try:
            j = await asyncio.wait_for(self.client(functions.messages.ForwardMessagesRequest(
                from_peer=manba, id=ids, to_peer=ip, random_id=rids, drop_author=bool(yashir) or None)), AMAL_KUT)
        except _xatolar("RandomIdDuplicateError"):
            unut()
            self._dum_soral()                           # oldingi urinishda yetib borgan ekan (javobi yo'lda yo'qolgan)
            return [None] * len(ids) if kop else None
        except _ALOQA_XATO as e:
            self._dum_soral()
            raise self._yub_xato(e, peer, "xabar uzatilmadi")
        except errors.RPCError as e:
            unut()
            if isinstance(e, _xatolar("ChatForwardsRestrictedError")):
                raise Xato(bu + " himoyalangan: bot uni «uzatib bo'lmaydigan» qilib yuborgan.")
            if isinstance(e, _xatolar("MessageIdInvalidError", "MsgIdInvalidError")):
                raise Xato("Telegram %s uzatmadi — u o'chirilgan bo'lishi mumkin." % ("xabarlarni" if len(ids) > 1 else "bu xabarni"))
            raise self._yub_xato(e, peer, "xabar uzatilmadi")
        unut()
        ketgan, yangi = self._ketgani(peer, j), []
        for i, rid in zip(ids, rids):
            m = ketgan.get(rid)
            if m is not None:
                self._kesh_nusxa(i, m.id)
            yangi.append(m.id if m is not None else None)
        return yangi if kop else yangi[0]

    def _ketgani(self, peer, r):
        """Telegram qaytargan, bot nomidan hozirgina ketgan xabarlarni bazaga yozadi. Qaytaradi: {tasodifiy raqam: xabar}."""
        yan = getattr(r, "updates", None) or ()
        xab = {u.message.id: u.message for u in yan if isinstance(u, types.UpdateNewMessage) and isinstance(u.message, types.Message)}
        eng, peers, _ = self._yoz(xab.values(), getattr(r, "users", ()), getattr(r, "chats", ()))
        self.baza.qol_yoz(list(xab))
        self._belgilandi(peers | self.baza.oqildi([peer]) | self.baza.toxtatgan_yoz(peer, None))
        self._dum_soral(eng)
        return {u.random_id: xab[u.id] for u in yan if isinstance(u, types.UpdateMessageID) and u.id in xab}

    def _kesh_nusxa(self, eski, yangi):
        """Uzatilgan xabarning fayli o'sha-o'sha: keshda bo'lsa, yangi xabar ham shuni ko'rsatadi (diskda qo'shimcha joy olmaydi)."""
        ild = os.path.join(self.papka, "fayl", str(self.id))
        for q in ("", "_k"):
            for f in glob.glob(glob.escape(os.path.join(ild, "%d%s" % (eski, q))) + ".*"):
                if not f.endswith(".qism"):
                    try:
                        os.link(f, os.path.join(ild, "%d%s%s" % (yangi, q, os.path.splitext(f)[1])))
                    except OSError:
                        pass                            # kerak bo'lganda Telegram'dan olinadi

    # ------------------------------------------------------------ rasm va fayl yuborish
    # Yo'li: oyna faylni ichki qismga beradi (biriktir_joy) -> navbatga «ish» qo'yiladi (yubor_fayl) -> fayl Telegram'ga
    # bo'laklab yuklanadi (_yukla; buni hali hech kim ko'rmaydi) -> bitta so'rov bilan odamga yuboriladi (_guruh_yubor).
    # Har xabarning tasodifiy raqami (rid) oldindan belgilanadi: aloqa uzilib qayta urinilganda ham ikki marta bormaydi.
    def _yub_papka(self):
        return os.path.join(self.papka, "fayl", str(self.id), "yubor")

    def _kalit_yol(self, kalit):
        yol = os.path.join(self._yub_papka(), kalit) if isinstance(kalit, str) and KALIT_RE.fullmatch(kalit) else None
        return yol if yol and os.path.isfile(yol) else None

    def biriktir_joy(self, hajm):
        """Oynadan keladigan faylga vaqtinchalik joy ajratadi. Qaytaradi: (kalit, yo'l)."""
        self._tayyormi()
        if hajm <= 0:
            raise Xato("Bo'sh faylni yuborib bo'lmaydi.")
        if hajm > YUB_CHEGARA:
            raise Xato("Fayl juda katta: Telegram 2 GB dan oshig'ini qabul qilmaydi.")
        p = self._yub_papka()
        os.makedirs(p, exist_ok=True)
        if shutil.disk_usage(p).free < hajm + YUB_JOY:
            raise Xato("Diskda joy yetmaydi.")
        kalit = secrets.token_hex(16)
        return kalit, os.path.join(p, kalit)

    def biriktir_ochir(self, kalitlar):
        """Yuborish bekor bo'ldi: oyna bergan fayllar o'chiriladi (navbatdagi ishlarnikiga tegilmaydi)."""
        band = {y for i in self._yub for y in self._ish_yollari(i)}
        _ochir(*(y for y in (self._kalit_yol(k) for k in kalitlar) if y and y not in band))

    @staticmethod
    def _ish_yollari(ish):
        return [y for g in ish["guruh"] for f in g["fayl"] for y in (f["yol"], f["muqova"]) if y]

    def _fayl_ol(self, d):
        """Oyna bergan fayl ma'lumotini tekshiradi."""
        if not isinstance(d, dict) or d.get("tur") not in YUB_TUR:
            raise ValueError("fayl")
        yol, tur = self._kalit_yol(d.get("kalit")), d["tur"]
        if yol is None:
            raise Xato("Fayl topilmadi — qaytadan biriktiring.")
        hajm = os.path.getsize(yol)

        def bosh(y, n=4):
            with open(y, "rb") as fh:
                return fh.read(n)

        def son(k, maks):
            return max(0, min(int(d.get(k) or 0), maks))

        if tur == "photo" and (hajm > RASM_CHEGARA or not bosh(yol).startswith(b"\xff\xd8\xff")):
            raise Xato("Rasmni o'qib bo'lmadi — «Fayl qilib yuborish» ni belgilab ko'ring.")
        tolqin = None
        if tur == "voice":
            # Telegram ovozli xabar deb faqat OGG ichidagi Opus'ni ko'rsatadi; tolqin — suhbatda chiziladigan balandliklar (0–31)
            b = bosh(yol, 64)
            if hajm > OVOZ_CHEGARA or not b.startswith(b"OggS") or b"OpusHead" not in b:
                raise Xato("Ovoz yozuvini o'qib bo'lmadi — qaytadan yozib ko'ring.")
            tolqin = utils.encode_waveform(bytes(max(0, min(int(x), 31)) for x in list(d.get("tolqin") or ())[:100])) or None
        if tur == "round":
            # Telegram faqat kvadrat va bir daqiqadan oshmaydigan MP4 ni dumaloq ko'rsatadi; boshqasi oddiy video bo'lib qoladi
            if (hajm > DUMALOQ_CHEGARA or bosh(yol, 12)[4:8] != b"ftyp" or not 0 < son("w", 20000) == son("h", 20000) <= DUMALOQ_TOMON
                    or not 0 < son("dur", 10 ** 6) <= DUMALOQ_UZUN):
                raise Xato("Dumaloq videoni o'qib bo'lmadi — qaytadan tayyorlab ko'ring.")
            d = dict(d, mime="video/mp4", nom="video.mp4")
        muq = self._kalit_yol(d.get("muqova"))
        if muq and (os.path.getsize(muq) > MUQOVA_CHEGARA or not bosh(muq).startswith(b"\xff\xd8\xff")):
            muq = None
        mime = str(d.get("mime") or "").lower()
        return {"yol": yol, "hajm": hajm, "tur": tur, "nom": _fayl_nomi(d.get("nom")), "muqova": muq, "tolqin": tolqin,
                "mime": mime if MIME_RE.fullmatch(mime) else "application/octet-stream",
                "w": son("w", 20000), "h": son("h", 20000), "dur": son("dur", 10 ** 6)}

    def yubor_fayl(self, peer, matn, javob, fayllar, bezak=None):
        """Rasm/fayllarni yuborish navbatiga qo'yadi, ish raqamini qaytaradi. Qanday ketayotgani oynaga kut() bilan boradi."""
        self._tayyormi()
        matn, bz = _bezakli(matn, bezak)
        if len(matn) > IZOH_MAKS:
            raise Xato("Izoh %d belgidan uzun." % IZOH_MAKS)
        if not isinstance(fayllar, list) or not fayllar:
            raise Xato("Fayl tanlanmagan.")
        if len(fayllar) > YUB_SONI:
            raise Xato("Bir yo'la ko'pi bilan %d ta fayl yuboriladi." % YUB_SONI)
        if len(self._yub) >= YUB_NAVBAT:
            raise Xato("Navbatda yuborishlar ko'p — avval ular tugasin.")
        fayllar = [self._fayl_ol(d) for d in fayllar]
        if any(f["tur"] == "round" for f in fayllar) and (len(fayllar) > 1 or matn):
            raise Xato("Dumaloq video izohsiz va yakka o'zi yuboriladi.")
        guruh = [{"fayl": g, "matn": "", "bezak": None, "izoh": 0, "javob": None, "hajm": sum(f["hajm"] for f in g),
                  "rid": [int.from_bytes(secrets.token_bytes(8), "big", signed=True) for _ in g]} for g in _guruhla(fayllar)]
        # izoh va «javob» birinchi albomda: rasm/videoda — birinchisining, fayllarda — oxirgisining ostida (Telegram'dagidek)
        g = guruh[0]
        g["matn"], g["bezak"], g["javob"] = matn, bz or None, int(javob) if javob else None
        g["izoh"] = 0 if g["fayl"][0]["tur"] in ("photo", "video") else len(g["fayl"]) - 1
        self._yub_n += 1
        self._yub.append({"id": self._yub_n, "peer": peer, "guruh": guruh, "holat": "navbat", "xato": None, "bekor": False,
                          "jami": sum(x["hajm"] for x in guruh), "tugagan": 0, "ketdi": 0, "kutish": 0.0})
        self._yub_yurit()
        self._bildir(())
        return self._yub_n

    def yub_royxat(self):
        """Ketayotgan va yuborilmay qolgan ishlar (oyna uchun)."""
        r = []
        for i in self._yub:
            f = [x for g in i["guruh"] for x in g["fayl"]]
            tur = {x["tur"] for x in f}
            r.append({"id": i["id"], "peer": i["peer"], "holat": i["holat"], "xato": i["xato"], "jami": i["jami"],
                      "ketdi": min(i["ketdi"], i["jami"]), "n": len(f), "tur": tur.pop() if len(tur) == 1 else "aralash",
                      "nom": f[0]["nom"] if len(f) == 1 else None, "kutish": max(0, int(i["kutish"] - time.time() + 0.99))})
        return r

    def yub_faol(self):
        """Hali yuborib bo'linmagan ishlar soni (xato bo'lib to'xtaganlaridan tashqari)."""
        return sum(i["holat"] != "xato" for i in self._yub)

    def yub_amal(self, ish, amal):
        """bekor — to'xtatadi (odamga hali bormagan bo'lsa) yoki ro'yxatdan olib tashlaydi; qayta — yana urinib ko'radi."""
        i = next((x for x in self._yub if x["id"] == ish), None)
        if i is None:
            raise Xato("Bu fayl allaqachon yuborilgan.")
        if amal == "bekor":
            if i["holat"] == "yub":
                raise Xato("Fayl yuborib bo'lindi, endi bekor qilib bo'lmaydi.")
            i["bekor"] = True
            if i["holat"] == "yuk" and self._yub_ish is not None:
                self._yub_ish.cancel()              # qolganini navbat vazifasi tozalaydi
            else:
                self._yub_olib(i)
        elif amal == "qayta":
            self._tayyormi()
            if i["holat"] == "xato":
                i["holat"], i["xato"], i["ketdi"] = "navbat", None, i["tugagan"]
                self._yub_yurit()
        else:
            raise Xato("Noma'lum buyruq.")
        self._bildir(())

    def _yub_olib(self, ish):
        if ish in self._yub:
            self._yub.remove(ish)
        _ochir(*self._ish_yollari(ish))

    def _yub_tashla(self):
        """Ilova yopilyapti yoki bot olib tashlanyapti: yuborilmaganlari o'chiriladi."""
        self._yub = []
        shutil.rmtree(self._yub_papka(), ignore_errors=True)

    def _yub_bildir(self, darrov=False):
        h = time.monotonic()
        if darrov or h - self._yub_t >= 0.5:
            self._yub_t = h
            self._bildir(())

    def _yub_yurit(self):
        if self.holat == "tayyor" and (self._yub_vaz is None or self._yub_vaz.done()) \
                and any(i["holat"] == "navbat" for i in self._yub):
            self._yub_vaz = asyncio.ensure_future(self._yub_aylan())

    async def _yub_aylan(self):
        """Navbatdagi ishlarni birma-bir bajaradi; navbat bo'shagach tugaydi."""
        while True:
            ish = next((i for i in self._yub if i["holat"] == "navbat"), None)
            if ish is None:
                return
            ish["holat"], ish["ketdi"] = "yuk", ish["tugagan"]
            self._yub_bildir(True)
            self._yub_ish = asyncio.ensure_future(self._yub_bajar(ish))
            xato = None
            try:
                await self._yub_ish
            except asyncio.CancelledError:
                toxta = asyncio.current_task().cancelling() > 0
                if ish["bekor"]:
                    self._yub_olib(ish)
                elif toxta:
                    ish["holat"] = "navbat"             # ulanish yangilanyapti: keyin davom etadi
                else:
                    xato = "Aloqa uzildi — fayl yuborilmadi."
                if toxta:
                    raise
            except TokenKerak:
                ish["holat"], ish["xato"] = "xato", "Sessiya tugagan — bot tokenini qayta kiriting."
                self.holat, self.xato = "token", ish["xato"]
                self._bildir(None)
                return
            except Xato as e:
                xato = str(e)
            except Exception as e:
                log.exception("%s: fayl yuborishda xato", self.id)
                xato = "Kutilmagan xato: %s" % type(e).__name__
            else:
                self._yub_olib(ish)
            finally:
                self._yub_ish = None
            if xato:
                log.info("%s: fayl yuborilmadi: %s", self.id, xato)
                ish["holat"], ish["xato"], ish["ketdi"] = "xato", xato, ish["tugagan"]
            ish["kutish"] = 0.0
            self._yub_bildir(True)

    async def _yub_bajar(self, ish):
        try:
            ip = await self._kirish_peer(ish["peer"])
            while ish["guruh"]:
                g = ish["guruh"][0]
                media = [await self._media_qur(f, ish) for f in g["fayl"]]
                await self._guruh_yubor(ish, g, ip, media)
                ish["guruh"].pop(0)                     # shu albom ketdi: qayta urinishda takrorlanmaydi
                _ochir(*(y for f in g["fayl"] for y in (f["yol"], f["muqova"]) if y))
                ish["tugagan"] += g["hajm"]
                ish["ketdi"], ish["holat"] = ish["tugagan"], "yuk"
                if ish["guruh"]:
                    await asyncio.sleep(YUB_TIN)
        except (errors.RPCError,) + _ALOQA_XATO as e:
            if isinstance(e, _OVOZ_XATO) and ish["guruh"] and ish["guruh"][0]["fayl"][0]["tur"] == "round":
                raise Xato("Bu odam video xabar qabul qilmaydi (o'zining maxfiylik sozlamasida taqiqlagan).")
            raise self._yub_xato(e, ish["peer"])

    async def _yub_sorov(self, req, ish):
        """Yuborishga oid so'rov. O'qish navbatidan (_sorov) o'tmaydi: uzoq yuklanadigan fayl suhbatlarni to'sib qo'ymasin.
        Aloqa uzilsa qayta uriniladi, Telegram qisqa kutishni so'rasa kutiladi."""
        n = 0
        while True:
            c = self.client
            if c is None:
                raise Xato("Bot ulanmagan.")
            try:
                r = await asyncio.wait_for(c(req), YUB_SOROV_KUT)
                ish["kutish"] = 0.0
                return r
            except _KUT_XATO as e:
                if e.seconds > YUB_KUT:
                    raise
                log.info("%s: yuborishda Telegram %s s kutishni so'radi (%s)", self.id, e.seconds, type(req).__name__)
                ish["kutish"] = time.time() + e.seconds + 1
                self._yub_bildir(True)
                await asyncio.sleep(e.seconds + 1)
            except _AUTH_XATO:
                raise TokenKerak()
            except _ALOQA_XATO as e:
                n += 1
                if n >= YUB_URIN:
                    raise
                log.info("%s: yuborishda aloqa xatosi (%d): %r", self.id, n, e)
                await asyncio.sleep(min(YUB_QAYTA * n, 8))
                await self._tikla(c, False)

    async def _yukla(self, yol, nom, hajm, ish, sanoq=True):
        """Faylni Telegram serveriga bo'laklab yuklaydi (hali hech kimga yuborilmaydi)."""
        fid = int.from_bytes(secrets.token_bytes(8), "big", signed=True)
        soni, katta, md5 = (hajm + YUB_BOLAK - 1) // YUB_BOLAK, hajm > 10 * 1024 * 1024, hashlib.md5()

        async def bolak(i, data):
            await self._yub_sorov(functions.upload.SaveBigFilePartRequest(fid, i, soni, data) if katta
                                  else functions.upload.SaveFilePartRequest(fid, i, data), ish)
            if sanoq:
                ish["ketdi"] += len(data)
                self._yub_bildir()

        yolda = set()
        try:
            with open(yol, "rb") as fh:
                for i in range(soni):
                    data = await asyncio.to_thread(fh.read, YUB_BOLAK)
                    if len(data) != min(YUB_BOLAK, hajm - i * YUB_BOLAK):
                        raise Xato("Faylni o'qib bo'lmadi.")
                    if not katta:
                        md5.update(data)
                    while len(yolda) >= YUB_PARALLEL:
                        tayyor, yolda = await asyncio.wait(yolda, return_when=asyncio.FIRST_COMPLETED)
                        await asyncio.gather(*tayyor)               # bittasi xato bo'lsa — yuklash to'xtaydi
                    yolda.add(asyncio.ensure_future(bolak(i, data)))
            if yolda:
                await asyncio.gather(*yolda)
        except BaseException:
            for t in yolda:
                t.cancel()
            await asyncio.gather(*yolda, return_exceptions=True)
            raise
        return types.InputFileBig(fid, soni, nom) if katta else types.InputFile(fid, soni, nom, md5.hexdigest())

    async def _media_qur(self, f, ish):
        """Faylni yuklab, xabarga qo'yiladigan «media» qiladi."""
        tur = f["tur"]
        fh = await self._yukla(f["yol"], "rasm.jpg" if tur == "photo" else f["nom"], f["hajm"], ish)
        if tur == "photo":
            return types.InputMediaUploadedPhoto(file=fh)
        if tur == "voice":
            return types.InputMediaUploadedDocument(file=fh, mime_type="audio/ogg", attributes=[
                types.DocumentAttributeAudio(duration=f["dur"], voice=True, waveform=f["tolqin"])])
        muq = None
        if f["muqova"]:
            muq = await self._yukla(f["muqova"], "muqova.jpg", os.path.getsize(f["muqova"]), ish, False)
        if tur == "round":
            return types.InputMediaUploadedDocument(file=fh, mime_type="video/mp4", thumb=muq, attributes=[
                types.DocumentAttributeVideo(duration=f["dur"], w=f["w"], h=f["h"], round_message=True)])
        at = [types.DocumentAttributeFilename(f["nom"])]
        if tur == "video":
            at.append(types.DocumentAttributeVideo(duration=f["dur"], w=f["w"], h=f["h"], supports_streaming=True))
        elif tur == "audio":
            at.append(types.DocumentAttributeAudio(duration=f["dur"]))
        elif tur == "gif":
            at.append(types.DocumentAttributeAnimated())
        return types.InputMediaUploadedDocument(file=fh, mime_type=f["mime"], attributes=at, thumb=muq,
                                                force_file=tur == "file" or None, nosound_video=tur == "video" or None)

    async def _guruh_yubor(self, ish, g, ip, media):
        """Yuklangan fayllarni odamga yuboradi: bittasi — oddiy xabar, bir nechtasi — albom."""
        jav = types.InputReplyToMessage(reply_to_msg_id=g["javob"]) if g["javob"] else None
        if len(media) == 1:
            req = functions.messages.SendMediaRequest(peer=ip, media=media[0], message=g["matn"], entities=g["bezak"], random_id=g["rid"][0], reply_to=jav)
        else:
            # albomga faqat Telegram'da tayyor turgan media qo'yiladi: har biri avval aylantiriladi (hali yuborilmaydi)
            q = []
            for n, m in enumerate(media):
                r = await self._yub_sorov(functions.messages.UploadMediaRequest(peer=ip, media=m), ish)
                m = (types.InputMediaPhoto(id=utils.get_input_photo(r.photo)) if isinstance(r, types.MessageMediaPhoto)
                     else types.InputMediaDocument(id=utils.get_input_document(r.document)))
                bor = n == g["izoh"]
                q.append(types.InputSingleMedia(media=m, message=g["matn"] if bor else "", entities=g["bezak"] if bor else None, random_id=g["rid"][n]))
            req = functions.messages.SendMultiMediaRequest(peer=ip, multi_media=q, reply_to=jav)
        ish["holat"] = "yub"                            # bundan buyog'iga bekor qilib bo'lmaydi
        self._yub_bildir(True)
        try:
            r = await self._yub_sorov(req, ish)
        except _xatolar("RandomIdDuplicateError"):
            self._dum_soral()                           # oldingi urinishda yetib borgan ekan (javobi yo'lda yo'qolgan)
            return
        self._yuborildi(ish["peer"], g, r)

    def _yuborildi(self, peer, g, r):
        """Telegram qaytargan tayyor xabarlarni bazaga yozadi, fayllarini keshga o'tkazadi."""
        if self.baza is None:
            return
        bor = self._ketgani(peer, r)
        for f, rid in zip(g["fayl"], g["rid"]):
            if rid in bor:
                self._keshga(f, bor[rid])

    def _keshga(self, f, m):
        """Yuborilgan faylning o'zi keshga o'tadi: suhbatda darrov ko'rinadi, Telegram'dan qayta so'ralmaydi."""
        ild = os.path.join(self.papka, "fayl", str(self.id), str(m.id))
        try:
            if f["tur"] == "photo":
                shutil.copyfile(f["yol"], ild + "_k.jpg")
                os.replace(f["yol"], ild + ".jpg")
                self._kesh_hisob(ild + "_k.jpg")
                self._kesh_hisob(ild + ".jpg")
                return
            d = getattr(m.media, "document", None)
            if f["muqova"]:
                os.replace(f["muqova"], ild + "_k.jpg")
                self._kesh_hisob(ild + "_k.jpg")
            # GIF ni Telegram videoga aylantiradi: hajmi boshqa bo'lsa bu endi o'sha fayl emas
            if isinstance(d, types.Document) and d.size == f["hajm"] <= KESH_CHEGARA:
                os.replace(f["yol"], ild + _kengaytma(f["nom"]))
                self._kesh_hisob(ild + _kengaytma(f["nom"]))
        except OSError as e:
            log.info("%s: yuborilgan fayl keshga o'tmadi: %r", self.id, e)

    # ------------------------------------------------------------ ochilgan fayllar nusxasi (kesh)
    def _kesh_fayllar(self):
        """[(oxirgi ochilgan vaqti, hajmi, yo'li)] — yarim yuklanganlaridan tashqari."""
        r = []
        try:
            with os.scandir(os.path.join(self.papka, "fayl", str(self.id))) as it:
                for f in it:
                    if f.name.endswith(".qism") or not f.is_file():
                        continue
                    st = f.stat()
                    r.append((max(st.st_atime, st.st_mtime), st.st_size, f.path))
        except OSError:
            pass
        return r

    def kesh(self):
        """Ochib ko'rilgan rasm va fayllarning shu kompyuterdagi nusxalari: soni, hajmi va chegarasi."""
        fl = self._kesh_fayllar()
        return {"n": len(fl), "hajm": sum(x[1] for x in fl), "chegara": KESH_JAMI}

    def kesh_tozala(self, gacha=0):
        """Keshni `gacha` baytgacha kamaytiradi: eng avval ochilganidan boshlab o'chiradi (0 — hammasini).
        Fayllarning o'zi Telegram'da turadi: kerak bo'lsa qayta yuklanadi. Qaytaradi: (o'chirilgan fayllar soni, bo'shagan bayt)."""
        fl = sorted(self._kesh_fayllar())
        jami = sum(x[1] for x in fl)
        n = bosh = 0
        for _, hajm, yol in fl:
            if jami <= gacha:
                break
            try:
                os.remove(yol)
            except OSError:
                continue                    # hozir ochib turilgan fayl: keyingi safar o'chadi
            jami, n, bosh = jami - hajm, n + 1, bosh + hajm
        self._kesh_hajm = jami
        return n, bosh

    def _kesh_hisob(self, yol):
        """Yangi fayl keshga qo'shildi (yuklandi yoki yuborilgani ko'chdi). Jami hajm chegaradan oshsa, eng avval ochilganlari fonda o'chiriladi."""
        try:
            hajm = os.path.getsize(yol)
        except OSError:
            return yol
        if self._kesh_hajm is None:
            self._kesh_hajm = sum(x[1] for x in self._kesh_fayllar())      # bu fayl ham shuning ichida
        else:
            self._kesh_hajm += hajm
        if self._kesh_hajm > KESH_JAMI and not self._kesh_ish:
            self._kesh_ish = True
            asyncio.ensure_future(self._kesh_siq())
        return yol

    async def _kesh_siq(self):
        try:
            n, bosh = await asyncio.get_running_loop().run_in_executor(None, self.kesh_tozala, int(KESH_JAMI * KESH_QOLADI))
            log.info("%s: fayllar keshi chegaradan oshdi — %d ta eski fayl o'chirildi (%d MB)", self.id, n, bosh // 1048576)
        except Exception:
            log.exception("%s: keshni kamaytirishda xato", self.id)
        finally:
            self._kesh_ish = False

    def kesh_idlar(self):
        """Qaysi xabarlarning rasm yoki fayli shu kompyuterda bor: id -> 1 (kichik ko'rinishi) | 2 (o'zi). Bot ulanmaganda (masalan, tarixi
        fayldan ochilgan, tokeni hali kiritilmagan) oyna faqat shularni ko'rsata oladi."""
        r = {}
        try:
            for f in os.scandir(os.path.join(self.papka, "fayl", str(self.id))):
                m = re.fullmatch(r"(\d+)(_k)?\.\w+", f.name)
                if m and not f.name.endswith(".qism"):
                    r[int(m.group(1))] = r.get(int(m.group(1)), 0) | (1 if m.group(2) else 2)
        except OSError:
            pass
        return r

    def _keshda(self, mid, kichik=False):
        """Ochib ko'rish uchun oldin olingan nusxasi (yo'li) yoki None."""
        for f in glob.glob(glob.escape(os.path.join(self.papka, "fayl", str(self.id), "%d%s" % (mid, "_k" if kichik else ""))) + ".*"):
            if not f.endswith(".qism"):
                return f
        return None

    # ------------------------------------------------------------ fayllar
    async def fayl(self, mid, kichik=False):
        """Xabardagi rasm/faylni yuklab (keshlab) beradi. Qaytaradi: (yo'l, mime, nom). Oldin olingani bot ulanmagan bo'lsa ham beriladi."""
        if self.oq is None:
            raise Xato("Bot hali ulanmagan.")
        papka = os.path.join(self.papka, "fayl", str(self.id))
        os.makedirs(papka, exist_ok=True)
        ild = os.path.join(papka, "%d%s" % (mid, "_k" if kichik else ""))
        q = self._fq.setdefault((mid, kichik), asyncio.Lock())
        self._qism_n += 1
        qism = "%s.%d.qism" % (ild, self._qism_n)      # har urinishga alohida vaqtinchalik fayl
        async with q:
            try:
                f = self._keshda(mid, kichik)
                if f is None and self.holat != "tayyor":
                    # ulanmagan: rasmning so'ralgan o'lchami yo'q, lekin boshqasi bo'lsa — o'sha
                    if (self.oq.execute("SELECT kind FROM messages WHERE id=?", (mid,)).fetchone() or [None])[0] == "photo":
                        f = self._keshda(mid, not kichik)
                    if f is None:
                        self._tayyormi()
                if f:
                    _ochildi(f)
                    mime = {".webp": "image/webp", ".png": "image/png"}.get(os.path.splitext(f)[1], "image/jpeg") if kichik else None
                    if not kichik:
                        r = self.oq.execute("SELECT kind, info FROM messages WHERE id=?", (mid,)).fetchone()
                        i = json.loads(r["info"]) if r and r["info"] else {}
                        mime = "image/jpeg" if r and r["kind"] == "photo" else i.get("mime")
                        return f, mime, i.get("name")
                    return f, mime, None
                # umumiy navbat orqali (oldinga o'tadi; cheklov bo'lsa xato bermay, kutadi)
                m = await self._yuk_xabar(mid)
                md = m.media
                if isinstance(md, types.MessageMediaPhoto) and isinstance(md.photo, types.Photo):
                    tur = _olcham(md.photo, kichik)
                    data = await self.client.download_media(m, file=bytes, thumb=tur)
                    if not data:
                        raise Xato("Rasmni yuklab bo'lmadi.")
                    with open(qism, "wb") as fh:
                        fh.write(data)
                    os.replace(qism, ild + ".jpg")
                    return self._kesh_hisob(ild + ".jpg"), "image/jpeg", None
                if isinstance(md, types.MessageMediaDocument) and isinstance(md.document, types.Document):
                    d = md.document
                    if kichik:
                        if not _rasmli(d):
                            raise Xato("Kichik ko'rinish yo'q.")
                        data = await self.client.download_media(m, file=bytes, thumb=-1)
                        if not data:
                            raise Xato("Kichik ko'rinishni yuklab bo'lmadi.")
                        mime, keng = _rasm_turi(data)   # stikerlarniki WEBP bo'ladi
                        mime, keng = (mime, keng) if mime else ("image/jpeg", ".jpg")
                        with open(qism, "wb") as fh:
                            fh.write(data)
                        os.replace(qism, ild + keng)
                        return self._kesh_hisob(ild + keng), mime, None
                    if d.size and d.size > FAYL_CHEGARA:
                        raise Xato("Fayl juda katta (%d MB)." % (d.size // 1048576))
                    nom = next((a.file_name for a in d.attributes
                                if isinstance(a, types.DocumentAttributeFilename)), None)
                    kengaytma = (os.path.splitext(nom)[1] if nom else "") or utils.get_extension(md) or ".bin"
                    if len(kengaytma) > 12 or not kengaytma[1:].isalnum():
                        kengaytma = ".bin"
                    self._fayl_hol[mid] = h = {"olindi": 0, "hajm": d.size or 0, "tez": 0, "belgi": []}
                    with open(qism, "wb") as fh:
                        await self._yuk_ol(m, d.size or 0, fh, h)
                    os.replace(qism, ild + kengaytma)
                    return self._kesh_hisob(ild + kengaytma), d.mime_type, nom
                raise Xato("Bu xabarda yuklanadigan fayl yo'q.")
            except _KUT_XATO as e:
                raise Xato("Telegram %s kutishni so'radi." % muddat(e.seconds))
            except _ALOQA_XATO:
                raise Xato("Aloqa uzildi — fayl yuklanmadi.")
            finally:
                self._fq.pop((mid, kichik), None)
                if not kichik:
                    self._fayl_hol.pop(mid, None)
                try:
                    os.remove(qism)         # yarim yuklangan bo'lak qolmasin
                except OSError:
                    pass

    async def _rasm_yangila(self, peer, access_hash):
        """Profil rasmi belgisi eskirgan (odam rasmini almashtirgan): ma'lumotini bir marta yangilaydi."""
        if peer in self._ava_yangi or self.baza is None:
            return
        self._ava_yangi.add(peer)
        try:
            us = await self._sorov(functions.users.GetUsersRequest([types.InputUser(peer, access_hash)]), True)
            odam = [_user(u) for u in us if isinstance(u, types.User) and u.id == peer
                    and u.access_hash is not None and not getattr(u, "min", False)]
            if odam and self.baza is not None:
                self.baza.user_yoz(odam)
                self.baza.c.commit()
                self._bildir({peer})
        except (asyncio.CancelledError, TokenKerak):
            raise
        except Exception as e:
            log.info("%s: odam ma'lumoti yangilanmadi (%s): %s", self.id, peer, type(e).__name__)

    async def avatar(self, peer):
        """Suhbatdoshning kichik profil rasmi (keshlanadi). Yo'q bo'lsa None."""
        if peer <= 0 or self.oq is None:
            return None
        if peer == self.id:                                 # botning o'zi: rasmi ulanishda ma'lum bo'lgan
            r, egasi = {"photo_id": (self.men or {}).get("rasm"), "access_hash": 0}, types.InputPeerSelf()
        else:
            r = self.oq.execute("SELECT access_hash, photo_id FROM users WHERE id=?", (peer,)).fetchone()
            egasi = types.InputPeerUser(peer, r["access_hash"]) if r and r["access_hash"] is not None else None
        if not r or not r["photo_id"]:
            return None
        papka = os.path.join(self.papka, "rasm", str(self.id))
        yol = os.path.join(papka, "%d_%d.jpg" % (peer, r["photo_id"]))
        if os.path.exists(yol):
            return yol
        if egasi is None or self.client is None or self.holat != "tayyor":
            return None
        kalit = (peer, r["photo_id"])
        if kalit in self._ava_yoq or time.time() < self._ava_kut:
            return None
        async with self._ava_sem:
            if os.path.exists(yol):
                return yol
            if time.time() < self._ava_kut:
                return None
            joy = types.InputPeerPhotoFileLocation(peer=egasi, photo_id=r["photo_id"], big=False)
            yukla = getattr(self.client, "_download_file", None) or self.client.download_file
            try:
                data = await yukla(joy, bytes)
            except _KUT_XATO as e:
                self._ava_kut = time.time() + e.seconds + 1
                return None
            except Exception as e:
                nom = type(e).__name__
                log.info("%s: profil rasmi olinmadi (%s): %s", self.id, peer, nom)
                self._ava_yoq.add(kalit)
                if peer != self.id and ("FileId" in nom or "FileReference" in nom or "PhotoId" in nom):
                    asyncio.ensure_future(self._rasm_yangila(peer, r["access_hash"]))
                return None
            if not data:
                self._ava_yoq.add(kalit)
                return None
            os.makedirs(papka, exist_ok=True)
            with open(yol + ".qism", "wb") as fh:
                fh.write(data)
            os.replace(yol + ".qism", yol)
            for eski in glob.glob(os.path.join(glob.escape(papka), "%d_*.jpg" % peer)):
                if eski != yol:             # odam rasmini almashtirgan: eskisi diskda qolib ketmaydi
                    try:
                        os.remove(eski)
                    except OSError:
                        pass
            return yol


farq.T = yuklash.T = profil.T = sys.modules[__name__]      # ular shu fayldagi umumiy sozlama va xato turlarini ishlatadi
