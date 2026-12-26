# -*- coding: utf-8 -*-
"""Bot oynasi — botga yozganlar ro'yxati va yozishmalar (lokal ilova).

Ishga tushirish:  python ilova.py            (yoki «Bot oynasi.bat»)
  --port N         lokal port (standart 8930)
  --data PAPKA     ma'lumot papkasi (standart %USERPROFILE%\\BotOyna)
  --oynasiz        brauzer oynasini ochmaydi
  --qol            oyna yopilsa ham ishlab turadi
  --token-fayl F   F faylidagi bot tokeni bilan botni qo'shadi va chiqadi
  --ota PID        shu jarayon (ilova oynasi) tugasa, bu ham to'xtaydi

BOTOYNA_KALIT muhit o'zgaruvchisi berilsa (uni «Bot oynasi.exe» beradi), har so'rovda shu kalit
talab qilinadi: «bo» cookie yoki X-Bot-Kalit sarlavhasi — brauzerdan ochib bo'lmaydi.

Server faqat 127.0.0.1 da tinglaydi. Sessiya va yig'ilgan ma'lumot faqat shu
kompyuterda (ma'lumot papkasida) turadi; token saqlanmaydi.
"""
import argparse
import asyncio
import hmac
import json
import logging
import logging.handlers
import os
import re
import socket
import subprocess
import sys
import time
import webbrowser
from collections import deque
from urllib.parse import quote

JOY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, JOY)


def ogohlantir(matn):
    """Xatoni ko'rsatadi: konsol bo'lsa unga, konsolsiz (pythonw) ishga tushgan bo'lsa oynacha bilan."""
    if sys.stderr is not None:
        try:
            print(matn, file=sys.stderr, flush=True)
            return
        except Exception:
            pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, matn, "Bot oynasi", 0x10)
    except Exception:
        pass


try:
    from aiohttp import ClientError, web  # noqa: E402

    import baza as B  # noqa: E402
    import eksport as E  # noqa: E402
    from baza import TokenKerak, Xato  # noqa: E402
    from tg import AloqaXato, Bot  # noqa: E402
except ImportError as e:
    ogohlantir("Kerakli kutubxona topilmadi: %s\n\nBuyruq satrida bir marta bajaring:\n"
               "python -m pip install telethon aiohttp" % e)
    sys.exit(5)

log = logging.getLogger("botoyna")

PORT = 8930
QAYTA_BOSH, QAYTA_ENG = 5.0, 60.0     # ulanib bo'lmasa: qayta urinishlar orasi shuncha soniyadan boshlanib, shunchagacha uzayadi
VERSIYA = "2.8.0"
CHIQISH_KUT = 180          # shuncha soniya oyna so'rov yubormasa — ilova yopiladi
TOKEN_RE = re.compile(r"(?<![\w:-])(\d{6,12}):([A-Za-z0-9_-]{30,})(?![\w-])")
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "media-src 'self' blob:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
       "frame-ancestors 'none'")
STATIK = {"/": ("oyna.html", "text/html"), "/oyna.css": ("oyna.css", "text/css"),
          "/oyna.js": ("oyna.js", "text/javascript"), "/favicon.ico": ("belgi.ico", "image/x-icon")}
# faqat shu turlar brauzerda ochiladi, qolgani yuklab olinadi (begona fayl skript ishga tushirmasin)
ICHIDA = {"image/jpeg", "image/png", "image/gif", "image/webp", "audio/ogg", "audio/mpeg",
          "audio/mp4", "audio/x-m4a", "audio/aac", "audio/wav", "audio/x-wav", "audio/flac",
          "video/mp4", "video/webm", "video/quicktime"}
OCHIQ_GET = {"/api/fayl", "/api/avatar", "/api/csv", "/api/eksport", "/api/zaxira", "/api/stiker_rasm"}   # <img>/<a> orqali ochiladi
ZAXIRA_HAJM = 16 * 1024 * 1024    # belgilar zaxirasi faylining eng katta hajmi
ESKI_OYNA = ("<!doctype html><html lang=uz><meta charset=utf-8><title>Bot oynasi</title>"
             "<body style=\"font:16px/1.5 'Segoe UI',sans-serif;background:#0d1114;color:#e7ebef;"
             "display:grid;place-items:center;height:100vh;margin:0\"><div style=\"max-width:460px;padding:24px\">"
             "<h2 style=\"margin:0 0 8px\">Bot oynasi endi alohida ilova</h2>"
             "<p style=\"margin:0;color:#9da8b4\">Bu oynani yoping va ish stolidagi «Bot oynasi» yorlig'ini oching.</p>"
             "</div></body></html>")


def api_oqi(data):
    """api_id / api_hash: ma'lumot papkasi yoki ilova yonidagi fayldan."""
    for yol in (os.path.join(data, "api.txt"), os.path.join(JOY, "api.txt")):
        try:
            with open(yol, encoding="utf-8-sig") as f:
                t = f.read()
        except OSError:
            continue
        a = re.search(r"(?<!\d)(\d{5,10})(?!\d)", t)
        h = re.search(r"(?<![0-9a-fA-F])([0-9a-fA-F]{32})(?![0-9a-fA-F])", t)
        if a and h:
            return int(a.group(1)), h.group(1)
    return None


def qulfla(data):
    """Bitta ma'lumot papkasida bitta nusxa ishlashi uchun. Band bo'lsa None."""
    f = open(os.path.join(data, "qulf"), "a+b")
    try:
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except ImportError:
        pass
    except OSError:
        f.close()
        return None
    return f


def _brauzerlar():
    """Alohida oyna (--app) ocha oladigan brauzerlar; asosiy brauzer Chrome bo'lsa u birinchi."""
    pf, pf86, lad = (os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))
    edge = [os.path.join(p, r"Microsoft\Edge\Application\msedge.exe") for p in (pf86, pf) if p]
    chrome = [os.path.join(p, r"Google\Chrome\Application\chrome.exe") for p in (pf, pf86, lad) if p]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations"
                            r"\UrlAssociations\http\UserChoice") as k:
            asosiy = str(winreg.QueryValueEx(k, "ProgId")[0]).lower()
    except (ImportError, OSError):
        asosiy = ""
    return chrome + edge if "chrome" in asosiy else edge + chrome


def oyna_och(port):
    url = "http://127.0.0.1:%d/" % port
    for p in _brauzerlar():
        if os.path.exists(p):
            try:
                subprocess.Popen([p, "--app=" + url, "--window-size=1280,840"], close_fds=True)
                return
            except OSError:
                pass
    webbrowser.open(url)


def _json(d, status=200):
    return web.Response(text=json.dumps(d, ensure_ascii=False, separators=(",", ":")),
                        status=status, content_type="application/json", charset="utf-8")


class Ilova:
    def __init__(self, data, qol, kalit=None):
        self.data, self.qol, self.kalit = data, qol, kalit
        self.api = api_oqi(data)
        self.botlar = {}
        self.oxirgi = time.time()
        self.tugat = asyncio.Event()
        self.kirish_qulf = asyncio.Lock()
        self.jx = [0.0, 0]                  # oynadan kelgan xatolar: [daqiqa boshi, shu daqiqadagi soni]
        self.ulash = {}                     # bot id -> uni fonda ulayotgan vazifa (ulanib bo'lmasa o'zi qayta urinadi)
        self.hostlar = set()
        self.yangi = deque(maxlen=300)      # jonli kelgan kiruvchi xabarlar: ilova oynasi bildirishnoma uchun o'qiydi
        self.yangi_n = 0
        self.yangi_ev = asyncio.Event()

    def xabar_keldi(self, d):
        self.yangi_n += 1
        d["n"] = self.yangi_n
        self.yangi.append(d)
        ev, self.yangi_ev = self.yangi_ev, asyncio.Event()
        ev.set()

    def bot_yarat(self, bid):
        b = Bot(self.data, bid, self.api)
        b.xabarchi = self.xabar_keldi
        return b

    def boshla(self):
        if not self.api:
            return
        for f in sorted(os.listdir(self.data)):
            m = re.fullmatch(r"(\d{6,12})\.session", f)
            if m:
                b = self.bot_yarat(int(m.group(1)))
                self.botlar[b.id] = b
                self.ulan_boshla(b)

    def ulan_boshla(self, b):
        """Botni fonda ulaydi. Oldingi urinish navbatini kutib turgan bo'lsa, u to'xtatiladi va hoziroq qayta uriniladi."""
        self.ulan_toxtat(b)
        self.ulash[b.id] = asyncio.ensure_future(self.ulan(b))

    def ulan_toxtat(self, b):
        v = self.ulash.pop(b.id, None)
        if v is not None and not v.done():
            v.cancel()
        b.qayta = 0.0

    async def ulan(self, b):
        """Botni ulaydi. Vaqtinchalik xatoda (internet yo'q, Telegram javob bermadi) o'zi qayta urinadi: oraliq QAYTA_BOSH dan
        boshlanib QAYTA_ENG gacha uzayadi. Kompyuter yonganda ilova internetdan oldin ishga tushsa ham bot ulanmay qolib ketmaydi.
        Token yoki api_id xatosida urinilmaydi: uni foydalanuvchi tuzatadi."""
        kech, oldingi = QAYTA_BOSH, None
        while self.botlar.get(b.id) is b:
            try:
                await b.ulan()
                return
            except AloqaXato as e:
                k = max(kech, e.kut)
                kech = min(kech * 2, QAYTA_ENG)
                b.qayta = time.time() + k
                b._bildir(None)
                if k != oldingi:            # internet uzoq bo'lmasa jurnal bir xil qator bilan to'lmaydi
                    log.info("%s: ulanmadi (%s) — %.0f s dan keyin qayta uriniladi", b.id, e, k)
                    oldingi = k
                await asyncio.sleep(k)
            except (Xato, TokenKerak):
                return
            except Exception:
                log.exception("%s: ulanmadi", b.id)
                return

    async def kir(self, token):
        m = TOKEN_RE.fullmatch((token or "").strip())
        if not m:
            raise Xato("Token ko'rinishi noto'g'ri. Namuna: 123456789:AAE… (@BotFather beradi).")
        if not self.api:
            raise Xato("api_id va api_hash topilmadi: ilova papkasiga api.txt qo'ying "
                       "(my.telegram.org dan olinadi).")
        bid = int(m.group(1))
        async with self.kirish_qulf:
            b = self.botlar.get(bid)
            if b is not None and b.holat == "tayyor":
                return b
            if b is not None and b.holat == "ulanmoqda":
                raise Xato("Bu bot hozir ulanmoqda, biroz kuting.")
            yangi = b is None
            if yangi:
                b = self.bot_yarat(bid)
            else:
                self.ulan_toxtat(b)             # o'zi qayta urinishni kutayotgan bo'lsa: endi token bilan kiriladi
            try:
                await b.ulan(m.group(0))
            except (Xato, TokenKerak) as e:
                if yangi or b.baza is None:
                    await b.toxta()
                    b.sessiya_ochir()
                    self.botlar.pop(bid, None)
                if isinstance(e, TokenKerak):
                    raise Xato("Bu token bilan kirib bo'lmadi.")
                raise
            self.botlar[bid] = b
            return b

    async def yop(self):
        for v in self.ulash.values():
            v.cancel()
        self.ulash.clear()
        for b in list(self.botlar.values()):
            try:
                await b.toxta()
            except Exception:
                log.exception("%s: to'xtatishda xato", b.id)


# ---------------------------------------------------------------- HTTP

@web.middleware
async def qorovul(req, handler):
    il = req.app["il"]
    if req.headers.get("Host", "") not in il.hostlar:
        return web.Response(status=403, text="Ruxsat yo'q")
    if il.kalit:
        # ilova oynasi (Bot oynasi.exe) bergan kalitsiz hech narsa ochilmaydi
        berilgan = req.cookies.get("bo") or req.headers.get("X-Bot-Kalit") or ""
        if not hmac.compare_digest(berilgan.encode("utf-8", "replace"), il.kalit.encode("ascii")):
            if req.method == "GET" and req.path == "/":
                return web.Response(
                    text=ESKI_OYNA, status=403, content_type="text/html", charset="utf-8",
                    headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
                             "Cache-Control": "no-store"})
            return web.Response(status=403, text="Ruxsat yo'q")
    if req.path.startswith("/api/"):
        # boshqa saytdan kelgan so'rov (CSRF) o'tmasin
        if req.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
            return web.Response(status=403, text="Ruxsat yo'q")
        belgi = req.headers.get("X-Bot-Oyna") == "1"
        if req.method == "GET":
            if not belgi and req.path not in OCHIQ_GET:
                return web.Response(status=403, text="Ruxsat yo'q")
        elif not belgi and req.path != "/api/ketdi":
            return web.Response(status=403, text="Ruxsat yo'q")
        il.oxirgi = time.time()
    try:
        r = await handler(req)
    except Xato as e:
        r = _json({"xato": str(e)}, 400)
    except TokenKerak:
        r = _json({"xato": "Bot tokenini qayta kiriting.", "token": True}, 400)
    except web.HTTPException as e:
        r = e
    except (ValueError, KeyError, TypeError) as e:
        log.info("noto'g'ri so'rov %s: %r", req.path, e)
        r = _json({"xato": "Noto'g'ri so'rov."}, 400)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        log.exception("ichki xato: %s", req.path)
        r = _json({"xato": "Ichki xato: %s" % (e or type(e).__name__)}, 500)
    r.headers.setdefault("Cache-Control", "no-store")
    r.headers["X-Content-Type-Options"] = "nosniff"
    return r


def _bot(req, d=None):
    il = req.app["il"]
    try:
        bid = int((d or req.query)["bot"])
    except (KeyError, ValueError, TypeError):
        raise web.HTTPNotFound(text="bot ko'rsatilmagan")
    b = il.botlar.get(bid)
    if b is None:
        raise web.HTTPNotFound(text="bunday bot yo'q")
    return b


def _son(q, k, d=None):
    v = q.get(k)
    return int(v) if v not in (None, "") else d


def _butun(v):
    """So'rovdagi butun son (rost/yolg'on, kasr yoki matn emas)."""
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError("butun son emas: %r" % (v,))
    return v


async def h_statik(req):
    nom, tur = STATIK[req.path]
    try:
        with open(os.path.join(JOY, nom), "rb") as f:
            body = f.read()
    except OSError:
        raise web.HTTPNotFound()
    h = {"Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer"}
    return web.Response(body=body, content_type=tur, headers=h,
                        charset="utf-8" if tur.startswith("text/") else None)


async def h_holat(req):
    il = req.app["il"]
    return _json({"botlar": [b.qisqa() for b in il.botlar.values()], "api": bool(il.api),
                  "versiya": VERSIYA, "qobiq": bool(il.kalit),
                  "yuk": sum(b.yub_faol() for b in il.botlar.values())})        # ilova oynasi chiqishdan oldin so'raydi


async def h_kirish(req):
    d = await req.json()
    b = await req.app["il"].kir(d.get("token"))
    return _json({"bot": b.id})


async def h_ulan(req):
    d = await req.json()
    b = _bot(req, d)
    if b.holat == "xato":
        req.app["il"].ulan_boshla(b)
    return _json({"ok": True})


async def h_chiqish(req):
    d = await req.json()
    b = _bot(req, d)
    req.app["il"].botlar.pop(b.id, None)
    req.app["il"].ulan_toxtat(b)
    await b.chiq(bool(d.get("malumot")))
    return _json({"ok": True})


def _oyna_versiya():
    """Oyna fayllari (html/css/js) o'zgargan vaqt — ochiq oyna yangilanganini bilib, o'zini qayta yuklaydi."""
    v = 0
    for nom in ("oyna.html", "oyna.css", "oyna.js"):
        try:
            v = max(v, int(os.path.getmtime(os.path.join(JOY, nom))))
        except OSError:
            pass
    return v


async def h_kut(req):
    b = _bot(req)
    ozg = await b.kut(_son(req.query, "rev", 0))
    d = b.tola()
    d["rev"], d["ozgargan"], d["v"] = b.rev, ozg, _oyna_versiya()
    return _json(d)


async def h_suhbatlar(req):
    b, q = _bot(req), req.query
    if b.oq is None:
        return _json({"qatorlar": [], "jami": 0})
    return _json(B.suhbatlar(b.oq, q.get("q", ""), q.get("tartib", "oxirgi"),
                             max(0, _son(q, "offset", 0)), max(1, min(_son(q, "limit", 80), 600)),
                             q.get("tur", "hammasi")))


async def h_xabarlar(req):
    b, q = _bot(req), req.query
    if b.oq is None:
        return _json({"xabarlar": [], "yana": False, "suhbat": None})
    peer = int(q["peer"])
    d = B.xabarlar(b.oq, peer, oldin=_son(q, "oldin"), dan=_son(q, "dan"),
                   atrof=_son(q, "atrof"), keyin=_son(q, "keyin"))
    d["suhbat"] = B.suhbat(b.oq, peer)
    if peer > 0 and d["suhbat"] is not None and peer not in b._aniq and b.holat == "tayyor":
        # ro'yxati bot bazasidan olingan odam ochildi: ism/rasm/kalitini fonda bir marta so'raymiz
        asyncio.ensure_future(b.odam_aniqla(peer))
    return _json(d)


async def h_media(req):
    b, q = _bot(req), req.query
    if q.get("tur") not in B.MEDIA_TUR:
        raise ValueError("tur")
    if b.oq is None:
        return _json({"xabarlar": [], "yana": False, "sanoq": {}})
    return _json(B.media(b.oq, int(q["peer"]), q["tur"], _son(q, "oldin"), max(1, min(_son(q, "limit", 45), 300))))


async def h_yubor(req):
    d = await req.json()
    b = _bot(req, d)
    mid = await b.yubor(int(d["peer"]), d.get("matn"), d.get("javob"), d.get("bezak"))
    return _json({"id": mid})


async def h_tahrir(req):
    """Yuborilgan xabarni tahrirlash. matn berilmasa — faqat tekshiradi: «yoq» — Telegram nega tahrirlatmasligi (yoki null)."""
    d = await req.json()
    b, peer, mid, yoq = _bot(req, d), int(d["peer"]), int(d["id"]), None
    if d.get("matn") is None:
        yoq = await b.tahrir_tekshir(peer, mid)
    else:
        await b.tahrirla(peer, mid, d["matn"], d.get("bezak"))
    return _json({"yoq": yoq, "xabar": B.xabar_ol(b.oq, peer, mid)})


async def h_ochir(req):
    """Yuborilgan xabarni o'chirish: suhbatdoshning chatidan ham o'chadi."""
    d = await req.json()
    b, peer = _bot(req, d), int(d["peer"])
    if "idlar" in d:                    # bir nechta xabar: bitta so'rov bilan
        if not isinstance(d["idlar"], list):
            raise ValueError("idlar")
        ochgan = await b.xabarlar_ochir(peer, [_butun(x) for x in d["idlar"]])
        return _json({"ochgan": ochgan, "xabarlar": [x for x in (B.xabar_ol(b.oq, peer, i) for i in ochgan) if x]})
    mid = int(d["id"])
    await b.xabar_ochir(peer, mid)
    return _json({"xabar": B.xabar_ol(b.oq, peer, mid)})


async def h_uzat(req):
    """Xabarni boshqa suhbatga uzatish: kimdan — xabar turgan suhbat, peer — kimga."""
    d = await req.json()
    if "idlar" in d:                    # bir nechta xabar: bitta so'rov bilan, yozilgan tartibida
        if not isinstance(d["idlar"], list):
            raise ValueError("idlar")
        yangi = await _bot(req, d).uzat(int(d["peer"]), int(d["kimdan"]), [_butun(x) for x in d["idlar"]], bool(d.get("yashir")))
        return _json({"idlar": yangi})
    mid = await _bot(req, d).uzat(int(d["peer"]), int(d["kimdan"]), int(d["id"]), bool(d.get("yashir")))
    return _json({"id": mid})


async def h_sorovnoma(req):
    """So'rovnoma yuborish: savol, variantlar, anonim (odatda ha), kop — bir nechta javob, togri — viktorinada to'g'ri variant raqami."""
    d = await req.json()
    v, togri, javob = d.get("variantlar"), d.get("togri"), d.get("javob")
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v) or not isinstance(d.get("savol"), str):
        raise ValueError("sorovnoma")
    for k in ("anonim", "kop"):
        if not isinstance(d.get(k, False), bool):
            raise ValueError(k)
    if d.get("izoh") is not None and not isinstance(d["izoh"], str):
        raise ValueError("izoh")
    mid = await _bot(req, d).sorovnoma(int(d["peer"]), d["savol"], v, d.get("anonim", True), d.get("kop", False),
                                       None if togri is None else _butun(togri), d.get("izoh"), None if javob is None else _butun(javob))
    return _json({"id": mid})


async def h_sorovnoma_amal(req):
    """amal: "yop" — so'rovnomani yopish (odatdagi), "yangila" — natijasini Telegram'dan qayta so'rash."""
    d = await req.json()
    b, amal = _bot(req, d), d.get("amal", "yop")
    if amal not in ("yop", "yangila"):
        raise ValueError("amal")
    await (b.sorovnoma_yop if amal == "yop" else b.sorovnoma_yangila)(int(d["peer"]), _butun(d["id"]))
    return _json({"ok": True})


async def h_stiker(req):
    """Stiker to'plamlari. GET — ro'yxat, GET ?toplam=nom — to'plam tarkibi. POST amal: "qosh" (nom — havola yoki qisqa nom, yoxud
    xabar — kelgan stiker xabarining raqami), "ochir" (nom), "yubor" (peer, toplam, id, javob)."""
    if req.method == "GET":
        b, nom = _bot(req), req.query.get("toplam")
        return _json({"toplamlar": b.stiker_toplamlar()} if nom is None else await b.stiker_toplam(nom))
    d = await req.json()
    b, amal = _bot(req, d), d.get("amal")
    if amal == "qosh":
        if d.get("xabar") is not None:
            nom = await b.stiker_qosh(xabar=_butun(d["xabar"]))
        elif isinstance(d.get("nom"), str):
            nom = await b.stiker_qosh(d["nom"])
        else:
            raise ValueError("nom")
        return _json({"nom": nom, "toplamlar": b.stiker_toplamlar()})
    if amal == "ochir":
        if not isinstance(d.get("nom"), str):
            raise ValueError("nom")
        b.stiker_ochir(d["nom"])
        return _json({"toplamlar": b.stiker_toplamlar()})
    if amal == "yubor":
        javob = d.get("javob")
        if not isinstance(d.get("toplam"), str) or not isinstance(d.get("id"), str) or not d["id"].isascii() or not d["id"].isdigit():
            raise ValueError("stiker")
        return _json({"id": await b.stiker_yubor(int(d["peer"]), d["toplam"], int(d["id"]), None if javob is None else _butun(javob))})
    raise ValueError("amal")


async def h_stiker_rasm(req):
    """To'plamdagi stikerning rasmi (oynadagi <img> uchun): kichik ko'rinishi yoki katta=1 — o'zi."""
    b, q = _bot(req), req.query
    if not q["id"].isascii() or not q["id"].isdigit():
        raise ValueError("id")
    yol, mime = await b.stiker_rasm(q["toplam"], int(q["id"]), q.get("katta") == "1")
    return web.FileResponse(yol, headers={"Content-Type": mime, "Content-Security-Policy": "default-src 'none'; sandbox",
                                          "Cache-Control": "private, max-age=604800"})


async def h_tayyorlar(req):
    b = _bot(req)
    return _json({"tayyor": B.tayyorlar(b.oq) if b.oq is not None else []})


async def h_tayyor(req):
    """Tayyor javoblar: saqlash (yoz) va o'chirish (ochir). Telegram'ga yuborilmaydi."""
    d = await req.json()
    b, tid = _bot(req, d), d.get("id")
    tid = b.tayyor(str(d.get("amal")), None if tid is None else int(tid), d.get("nom"), d.get("matn"), d.get("bezak"))
    return _json({"id": tid, "tayyor": B.tayyorlar(b.oq)})


async def h_biriktir(req):
    """Yuboriladigan faylni oynadan qabul qiladi: xotiraga to'liq olinmaydi, bo'laklab diskka yoziladi."""
    b, hajm = _bot(req), _son(req.query, "hajm", 0)
    kalit, yol = b.biriktir_joy(hajm)
    n, butun = 0, False
    try:
        with open(yol, "wb") as f:
            async for qism in req.content.iter_chunked(1 << 20):
                n += len(qism)
                if n > hajm:
                    break
                await asyncio.to_thread(f.write, qism)
        butun = n == hajm
    except (ConnectionError, ClientError):
        log.info("biriktirish yarmida uzildi (%d / %d bayt)", n, hajm)
    finally:
        if not butun:
            try:
                os.remove(yol)
            except OSError:
                pass
    if not butun:
        raise Xato("Fayl to'liq o'qilmadi.")
    return _json({"kalit": kalit})


async def h_biriktir_ochir(req):
    d = await req.json()
    _bot(req, d).biriktir_ochir([str(k) for k in d["kalitlar"]][:200])
    return _json({"ok": True})


async def h_yubor_fayl(req):
    d = await req.json()
    b = _bot(req, d)
    ish = b.yubor_fayl(int(d["peer"]), d.get("matn"), d.get("javob"), d.get("fayllar"), d.get("bezak"))
    return _json({"ish": ish, "yub": b.yub_royxat()})


async def h_yub_amal(req):
    d = await req.json()
    b = _bot(req, d)
    b.yub_amal(int(d["ish"]), d.get("amal"))
    return _json({"yub": b.yub_royxat()})


def _peerlar(d):
    p = d.get("peers")
    if p is None:
        return None
    if not isinstance(p, list) or len(p) > 5000:
        raise ValueError("peers")
    return [int(x) for x in p]


async def h_belgi(req):
    """Suhbatlarning shu ilovadagi belgilari: o'qilgan/o'qilmagan, qadash, arxiv, ovozsiz, izoh. Telegram'ga yuborilmaydi."""
    d = await req.json()
    q = d.get("qiymat")
    amal = str(d.get("amal"))
    if q is not None:
        q = str(q) if amal == "izoh" else int(q)
    return _json({"ozgardi": _bot(req, d).belgi(amal, _peerlar(d), q, d.get("tur"))})


async def h_sozlama(req):
    """Botning shu ilovadagi sozlamalari: «bot javob bermasa ogohlantirish», kuzatuv so'zlari va boshqalar. Telegram'ga yuborilmaydi."""
    if req.method == "GET":
        b = _bot(req)
        return _json({"soz": B.sozlama(b.oq) if b.oq is not None else None})
    d = await req.json()
    return _json({"soz": _bot(req, d).sozla(d.get("kalit"), d.get("qiymat"))})


async def h_jild(req):
    """Jildlar: yaratish, nomini o'zgartirish, o'chirish, suhbat qo'shish/olib tashlash."""
    d = await req.json()
    jid = d.get("id")
    return _json({"id": _bot(req, d).jild(str(d.get("amal")), None if jid is None else int(jid), d.get("nom"),
                                          _peerlar(d) or [], bool(d.get("ichida", True)))})


async def h_sana(req):
    """Sanaga o'tish: shu vaqtdan keyingi birinchi xabar id si."""
    b, q = _bot(req), req.query
    return _json({"id": B.sana_xabari(b.oq, int(q["peer"]), int(q["vaqt"])) if b.oq is not None else None})


async def h_skan(req):
    """Eski xabarlarni o'qishni boshqarish: pauza / davom / yana / hammasi."""
    d = await req.json()
    b = _bot(req, d)
    b.skan_amal(str(d.get("amal")))
    return _json({"skan": b.skan()})


def _nom_sarlavha(tur, nom):
    return "%s; filename*=UTF-8''%s" % (tur, quote(nom, safe=""))


async def h_fayl(req):
    b, q = _bot(req), req.query
    yol, mime, nom = await b.fayl(int(q["id"]), q.get("kichik") == "1")
    mime = (mime or "application/octet-stream").split(";")[0].strip().lower()
    ichida = mime in ICHIDA
    h = {"Content-Type": mime if ichida else "application/octet-stream",
         "Content-Disposition": _nom_sarlavha("inline" if ichida else "attachment",
                                             nom or os.path.basename(yol)),
         "Content-Security-Policy": "default-src 'none'; sandbox",
         "Cache-Control": "private, max-age=604800"}
    return web.FileResponse(yol, headers=h)


async def h_avatar(req):
    b = _bot(req)
    yol = await b.avatar(int(req.query["peer"]))
    if not yol:
        return web.Response(status=404, headers={"Cache-Control": "private, max-age=300"})
    return web.FileResponse(yol, headers={"Content-Type": "image/jpeg",
                                          "Content-Security-Policy": "default-src 'none'; sandbox",
                                          "Cache-Control": "private, max-age=604800"})


async def h_kesh(req):
    """Ochib ko'rilgan rasm va fayllarning shu kompyuterdagi nusxalari. GET — soni va hajmi; POST {amal: "tozala"} — o'chiradi
    (fayllar Telegram'da turadi, ochilganda qayta yuklanadi)."""
    loop = asyncio.get_running_loop()
    if req.method == "POST":
        d = await req.json()
        b = _bot(req, d)
        if d.get("amal") != "tozala":
            raise Xato("Noma'lum buyruq.")
        n, bosh = await loop.run_in_executor(None, b.kesh_tozala, 0)
        log.info("%s: fayllar keshi tozalandi — %d ta fayl, %d MB", b.id, n, bosh // 1048576)
        return _json(dict(await loop.run_in_executor(None, b.kesh), ochirildi=n, boshadi=bosh))
    return _json(await loop.run_in_executor(None, _bot(req).kesh))


def _bir_qator(v, n):
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(v if v is not None else ""))[:n]


async def h_jurnal(req):
    """Oynadagi (sahifadagi) kutilmagan xato jurnalga yoziladi: aks holda u hech qayerda ko'rinmaydi. Daqiqasiga ko'pi bilan 20 ta."""
    d = await req.json()
    il, h = req.app["il"], time.monotonic()
    if h - il.jx[0] > 60:
        il.jx = [h, 0]
    il.jx[1] += 1
    if il.jx[1] <= 20:
        log.warning("oyna xatosi: %s [%s]", _bir_qator(d.get("matn"), 500), _bir_qator(d.get("joy"), 200))
    return _json({"ok": True})


async def h_csv(req):
    b = _bot(req)
    if b.oq is None:
        raise Xato("Ma'lumot hali yo'q.")
    nom = "bot_%s_%s.csv" % ((b.men or {}).get("username") or b.id, time.strftime("%Y-%m-%d"))
    return web.Response(body=B.royxat_csv(b.oq).encode("utf-8"),
                        headers={"Content-Type": "text/csv; charset=utf-8",
                                 "Content-Disposition": _nom_sarlavha("attachment", nom)})


def _yuklama(nom, tana):
    """Yuklab olinadigan fayl: brauzer uni hech qachon sahifa qilib ochmaydi."""
    return web.Response(body=tana, headers={"Content-Type": "application/octet-stream", "X-Content-Type-Options": "nosniff",
                                            "Cache-Control": "no-store", "Content-Disposition": _nom_sarlavha("attachment", nom)})


async def h_eksport(req):
    """Suhbatni faylga saqlash: tur=html (brauzerda yozishma ko'rinishida ochiladi) yoki txt (oddiy matn).
    Faqat ilovada bor xabarlar; alohida oqimda yig'iladi — katta suhbat ilovani to'xtatib qo'ymaydi."""
    b, q = _bot(req), req.query
    if b.oq is None or b.baza is None:
        raise Xato("Ma'lumot hali yo'q.")
    nom, tana, _ = await asyncio.to_thread(E.suhbat_fayli, b.baza.yol, int(q["peer"]), q.get("tur", "html"), b.men)
    return _yuklama(nom, tana)


async def h_zaxira(req):
    """Belgilar zaxirasi (qadalgan, arxiv, ovozsiz, izoh, jildlar, tayyor javoblar, kuzatuv so'zlari — hamma botlarniki bitta faylda).
    GET — fayl; POST — shunday fayldan tiklash: belgilar hozirgilariga qo'shiladi, hech narsa o'chirilmaydi."""
    il = req.app["il"]
    if req.method == "GET":
        botlar = [(bid, (b.men or {}).get("username"), b.oq) for bid, b in sorted(il.botlar.items()) if b.oq is not None]
        if not botlar:
            raise Xato("Ma'lumot hali yo'q.")
        return _yuklama(*E.zaxira_fayli(botlar, VERSIYA))
    tana = bytearray()
    async for qism in req.content.iter_chunked(1 << 16):
        tana += qism
        if len(tana) > ZAXIRA_HAJM:
            raise Xato("Fayl juda katta — bu belgilar zaxirasi emas.")
    try:
        d = json.loads(bytes(tana).decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise Xato("Bu «Bot oynasi» belgilar zaxirasi emas.") from None
    fayl = E.zaxira_oqi(d)                  # butun fayl avval tekshiriladi: buzilgan bo'lsa hech narsa yozilmaydi
    natija, yoq = [], []
    for bid, bolim in sorted(fayl.items()):
        b = il.botlar.get(bid)
        if b is None or b.baza is None:
            un = d["botlar"][str(bid)].get("username") if isinstance(d["botlar"].get(str(bid)), dict) else None
            yoq.append(("@" + un) if isinstance(un, str) and re.fullmatch(r"\w{3,40}", un) else "ID %d" % bid)
            continue
        natija.append(dict(b.zaxira_tikla(bolim), bot=bid, nom=("@" + b.men["username"]) if (b.men or {}).get("username") else "ID %d" % bid))
    return _json({"botlar": natija, "yoq": yoq})


async def h_qidir(req):
    """Xabar matni bo'yicha qidiruv (o'qilgan xabarlar ichida)."""
    b, q = _bot(req), req.query
    if b.oq is None:
        return _json({"qatorlar": [], "jami": 0})
    return _json(B.qidir(b.oq, q.get("q", ""), max(0, _son(q, "offset", 0)),
                         max(1, min(_son(q, "limit", 40), 200)), _son(q, "peer")))


def _stat_hisob(yol, kun):
    c = B.och(yol)
    try:
        return B.stat_toliq(c, kun)
    finally:
        c.close()


async def h_stat(req):
    """Statistika sahifasi uchun yig'ma ma'lumot: kun — davr uzunligi (0 = hammasi).
    Alohida oqimda hisoblanadi, har davr uchun 20 s keshlanadi."""
    b = _bot(req)
    if b.oq is None:
        raise Xato("Ma'lumot hali yo'q.")
    kun = max(0, min(_son(req.query, "kun", 30), 3660))
    kesh = getattr(b, "_stat_kesh", None)
    if kesh is None:
        kesh = b._stat_kesh = {}
    k = kesh.get(kun)
    if k and time.time() - k[0] < 20:
        return _json(k[1])
    d = await asyncio.get_running_loop().run_in_executor(None, _stat_hisob, b.db_yol, kun)
    kesh[kun] = (time.time(), d)
    return _json(d)


async def h_yangi(req):
    """Jonli kelgan kiruvchi xabarlar (bildirishnoma uchun): keyin=N dan keyingilarini kutib qaytaradi."""
    il = req.app["il"]
    keyin = _son(req.query, "keyin", -1)
    if keyin < 0 or keyin > il.yangi_n:
        return _json({"n": il.yangi_n, "hodisalar": []})
    if keyin == il.yangi_n:
        ev = il.yangi_ev
        try:
            await asyncio.wait_for(ev.wait(), 25)
        except asyncio.TimeoutError:
            pass
    return _json({"n": il.yangi_n, "hodisalar": [x for x in il.yangi if x["n"] > keyin]})


async def h_sinov_hodisa(req):
    """Faqat sinov uchun (BOTOYNA_SINOV=1): soxta «yangi xabar» hodisasi."""
    d = await req.json()
    req.app["il"].xabar_keldi({
        "bot": int(d.get("bot") or 0), "peer": int(d.get("peer") or 1), "id": 0,
        "ism": str(d.get("ism") or "Sinov")[:80], "matn": str(d.get("matn") or "sinov xabari")[:160],
        "tur": None, "vaqt": int(time.time()), "birinchi": bool(d.get("birinchi")),
        "majbur": bool(d.get("majbur")), "sarlavha": str(d.get("sarlavha") or "")[:80], "bolim": str(d.get("bolim") or "")[:20]})
    return _json({"ok": True})


async def h_ketdi(req):
    il = req.app["il"]
    il.oxirgi = time.time() - CHIQISH_KUT + 20      # oyna yopildi: 20 s ichida qaytmasa — chiqamiz
    return web.Response(status=204)


async def h_toxta(req):
    req.app["il"].tugat.set()
    return _json({"ok": True})


def ilova_qur(il):
    app = web.Application(middlewares=[qorovul], client_max_size=256 * 1024)
    app["il"] = il
    for yol in STATIK:
        app.router.add_get(yol, h_statik)
    app.router.add_get("/api/holat", h_holat)
    app.router.add_post("/api/kirish", h_kirish)
    app.router.add_post("/api/ulan", h_ulan)
    app.router.add_post("/api/chiqish", h_chiqish)
    app.router.add_get("/api/kut", h_kut)
    app.router.add_get("/api/suhbatlar", h_suhbatlar)
    app.router.add_get("/api/xabarlar", h_xabarlar)
    app.router.add_get("/api/media", h_media)
    app.router.add_post("/api/yubor", h_yubor)
    app.router.add_post("/api/tahrir", h_tahrir)
    app.router.add_post("/api/ochir", h_ochir)
    app.router.add_post("/api/uzat", h_uzat)
    app.router.add_get("/api/stiker", h_stiker)
    app.router.add_post("/api/stiker", h_stiker)
    app.router.add_get("/api/stiker_rasm", h_stiker_rasm)
    app.router.add_post("/api/sorovnoma", h_sorovnoma)
    app.router.add_post("/api/sorovnoma_amal", h_sorovnoma_amal)
    app.router.add_get("/api/tayyor", h_tayyorlar)
    app.router.add_post("/api/tayyor", h_tayyor)
    app.router.add_post("/api/biriktir", h_biriktir)
    app.router.add_post("/api/biriktir_ochir", h_biriktir_ochir)
    app.router.add_post("/api/yubor_fayl", h_yubor_fayl)
    app.router.add_post("/api/yub_amal", h_yub_amal)
    app.router.add_post("/api/belgi", h_belgi)
    app.router.add_post("/api/jild", h_jild)
    app.router.add_get("/api/sozlama", h_sozlama)
    app.router.add_post("/api/sozlama", h_sozlama)
    app.router.add_get("/api/sana", h_sana)
    app.router.add_post("/api/skan", h_skan)
    app.router.add_get("/api/fayl", h_fayl)
    app.router.add_get("/api/avatar", h_avatar)
    app.router.add_get("/api/csv", h_csv)
    app.router.add_get("/api/eksport", h_eksport)
    app.router.add_get("/api/zaxira", h_zaxira)
    app.router.add_post("/api/zaxira", h_zaxira)
    app.router.add_get("/api/kesh", h_kesh)
    app.router.add_post("/api/kesh", h_kesh)
    app.router.add_post("/api/jurnal", h_jurnal)
    app.router.add_post("/api/ketdi", h_ketdi)
    app.router.add_post("/api/toxta", h_toxta)
    app.router.add_get("/api/qidir", h_qidir)
    app.router.add_get("/api/stat", h_stat)
    app.router.add_get("/api/yangi", h_yangi)
    if os.environ.get("BOTOYNA_SINOV") == "1":
        app.router.add_post("/api/sinov_hodisa", h_sinov_hodisa)
    return app


def chiqar(*a):
    try:
        print(*a, flush=True)
    except Exception:
        pass


def _port_oqi(a):
    try:
        with open(os.path.join(a.data, "port.txt"), encoding="ascii") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return a.port


def _port_ochiq(port):
    try:
        socket.create_connection(("127.0.0.1", port), 0.3).close()
        return True
    except OSError:
        return False


def _ota_och(pid):
    """Ota jarayon (ilova oynasi) dastagi; ochib bo'lmasa None. Windows'da ishlaydi."""
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = ctypes.c_void_p
        k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k.WaitForSingleObject.restype = ctypes.c_uint32
        h = k.OpenProcess(0x00100000, 0, int(pid))          # SYNCHRONIZE
        if not h:
            # 87 = bunday jarayon yo'q (allaqachon tugagan); boshqa xatoda kuzatmaymiz
            return (k, None) if ctypes.get_last_error() == 87 else None
        return (k, h)
    except Exception:
        return None


def _ota_tirik(ota):
    k, h = ota
    if h is None:
        return False
    try:
        return k.WaitForSingleObject(h, 0) == 0x102          # WAIT_TIMEOUT: hali ishlayapti
    except Exception:
        return True


async def asosiy(a):
    il = Ilova(a.data, a.qol, a.kalit)

    if a.token_fayl:
        try:
            with open(a.token_fayl, encoding="utf-8-sig", errors="replace") as f:
                m = TOKEN_RE.search(f.read())
        except OSError as e:
            chiqar("Fayl o'qilmadi:", e)
            return 2
        if not m:
            chiqar("Faylda bot tokeni topilmadi.")
            return 2
        try:
            b = await il.kir(m.group(0))
        except Xato as e:
            chiqar("Kirib bo'lmadi:", e)
            return 1
        chiqar("Qo'shildi: @%s (id %s)" % (b.men.get("username"), b.id))
        await il.yop()
        return 0

    try:
        runner = web.AppRunner(ilova_qur(il), access_log=None, shutdown_timeout=1.0)
    except TypeError:
        runner = web.AppRunner(ilova_qur(il), access_log=None)
    await runner.setup()
    port = None
    for p in range(a.port, a.port + 20):
        try:
            await web.TCPSite(runner, "127.0.0.1", p).start()
            port = p
            break
        except OSError:
            continue
    if port is None:
        ogohlantir("Bo'sh port topilmadi (%d…%d)." % (a.port, a.port + 19))
        return 3
    il.hostlar = {"127.0.0.1:%d" % port, "localhost:%d" % port}
    with open(os.path.join(a.data, "port.txt"), "w", encoding="ascii") as f:
        f.write(str(port))
    log.info("ishga tushdi: http://127.0.0.1:%d/ (ma'lumot: %s)", port, a.data)
    chiqar("Bot oynasi: http://127.0.0.1:%d/" % port)
    il.boshla()
    if not a.oynasiz:
        oyna_och(port)
    ota = _ota_och(a.ota) if a.ota else None
    while not il.tugat.is_set():
        try:
            await asyncio.wait_for(il.tugat.wait(), 2 if ota else 3)
        except asyncio.TimeoutError:
            pass
        if not il.qol and time.time() - il.oxirgi > CHIQISH_KUT:
            log.info("oyna yopilgan — chiqamiz")
            break
        if ota is not None and not _ota_tirik(ota):
            log.info("ilova oynasi (jarayon %s) tugagan — chiqamiz", a.ota)
            break
    await il.yop()
    await runner.cleanup()
    return 0


def main():
    ap = argparse.ArgumentParser(description="Bot oynasi")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--data", default=os.environ.get("BOTOYNA_DATA")
                    or os.path.join(os.path.expanduser("~"), "BotOyna"))
    ap.add_argument("--oynasiz", action="store_true")
    ap.add_argument("--qol", action="store_true")
    ap.add_argument("--token-fayl")
    ap.add_argument("--ota", type=int)
    a = ap.parse_args()
    a.data = os.path.abspath(a.data)
    a.kalit = os.environ.pop("BOTOYNA_KALIT", "").strip() or None
    if a.kalit and not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", a.kalit):
        ogohlantir("BOTOYNA_KALIT noto'g'ri.")
        return 7
    os.makedirs(a.data, exist_ok=True)

    qulf = qulfla(a.data)
    if qulf is None and not a.token_fayl:
        # oldingi nusxa endigina to'xtayotgan bo'lishi mumkin (porti yopilgan, o'zi hali chiqmagan): biroz kutamiz
        for _ in range(24):
            if _port_ochiq(_port_oqi(a)):
                break
            time.sleep(0.5)
            qulf = qulfla(a.data)
            if qulf is not None:
                break
    if qulf is None:
        # ilova allaqachon ochiq: uning oynasini ko'rsatamiz
        if a.ota:
            chiqar("Ilova allaqachon ishlayapti.")
            return 6
        if a.token_fayl:
            chiqar("Ilova ochiq turibdi: avval uni yoping yoki tokenni oynada kiriting.")
            return 4
        port = _port_oqi(a)
        if not a.oynasiz:
            oyna_och(port)
        chiqar("Ilova allaqachon ishlayapti: http://127.0.0.1:%d/" % port)
        return 0

    h = logging.handlers.RotatingFileHandler(os.path.join(a.data, "jurnal.log"), maxBytes=1 << 20,
                                             backupCount=1, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[h])
    logging.getLogger("telethon").setLevel(logging.WARNING)
    try:
        return asyncio.run(asosiy(a))
    except KeyboardInterrupt:
        return 0
    except Exception as e:
        log.exception("ilova xato bilan to'xtadi")
        ogohlantir("Bot oynasi xato bilan to'xtadi: %s\n\nTafsilot: %s" % (
            e or type(e).__name__, os.path.join(a.data, "jurnal.log")))
        return 1
    finally:
        qulf.close()


if __name__ == "__main__":
    sys.exit(main())
