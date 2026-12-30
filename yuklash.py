# -*- coding: utf-8 -*-
"""Bot oynasi: fayllarni kompyuterga yuklab olish — joyi, foizi, tezligi, bekor qilish, ochish.

Fayl to'g'ridan-to'g'ri «Yuklanmalar\\Bot oynasi» papkasiga, o'z nomi bilan tushadi; yuklanayotganda nomi oxirida «.yuklanmoqda» turadi.
Ilgari suhbatdagi faylni bosganda ilova uni avval to'liq o'ziga olar, keyingina brauzerga berar edi: shu vaqt ichida hech narsa
ko'rinmasdi. Bundan tashqari Telethon'ning o'zi 128 KB li bo'laklarni bittadan so'raydi; 30.12.2026 da o'lchandi (70 MB li PDF):
bittadan 128 KB — 0,7 MB/s, bittadan 512 KB — 2,6 MB/s, uchtadan 512 KB — 7,7 MB/s, oltitadan — Telegram darrov 3 s kutishni so'raydi.
Shuning uchun 512 KB dan uchtadan olinadi; kutish so'ralsa kutiladi va bir vaqtdagi bo'laklar kamayadi.
"""
import asyncio
import collections
import ctypes
import json
import logging
import os
import shutil
import subprocess
import time

from telethon import errors, functions, types, utils

T = None                            # tg.py o'zini shu yerga qo'yadi (umumiy sozlamalar va xato turlari uchun)

log = logging.getLogger("botoyna")

YUK_BOLAK = 512 * 1024              # bitta so'rovda olinadigan bo'lak
YUK_PARALLEL = 3                    # bitta faylning bir vaqtda olinadigan bo'laklari
YUK_ORA = 0.085                     # botning ikki bo'lak so'rovi orasi, s (≈6 MB/s). 30.12.2026 da o'lchandi: chegarasiz (≈8 MB/s) 5–6 s da FLOOD keladi
YUK_ORA_ENG = 1.0                   # FLOOD dan keyin oraliq uzayadi (ko'pi bilan shuncha), keyin asta o'z holiga qaytadi
YUK_BIRGA = 2                       # bir vaqtda yuklanadigan fayllar (bitta botda)
YUK_NAVBAT = 100                    # navbatdagi fayllar
YUK_JOY = 300 * 1024 * 1024         # diskda kamida shuncha bo'sh joy qolsin
YUK_URIN = 8                        # aloqa uzilganda ketma-ket urinishlar
YUK_KUT = 90                        # bitta bo'lak shuncha kutiladi, s
YUK_ESLA = 200                      # ro'yxatda eslab turiladigan yuklangan fayllar
YUK_QOSH = ".yuklanmoqda"
PAPKA_NOM = "Bot oynasi"
# Ochilganda dastur bo'lib ishga tushadigan turlar: ilova ichidan ochilmaydi, faqat papkada ko'rsatiladi
XAVFLI = frozenset((".exe .com .scr .pif .bat .cmd .ps1 .psm1 .psd1 .vbs .vbe .js .jse .wsf .wsh .hta .msi .msp .msc .cpl .jar .reg .lnk .url .scf "
                    ".inf .gadget .application .appref-ms .appx .msix .appinstaller .dll .sys .chm .hlp .iso .img .vhd .vhdx .xll .settingcontent-ms "
                    ".library-ms .diagcab .py .pyw .pyz .sh .ade .adp .mde .xbap .website .search-ms .one .apk").split())
_BAND_NOM = {"con", "prn", "aux", "nul"} | {"%s%d" % (a, i) for a in ("com", "lpt") for i in range(10)}
_TUR_NOM = {"photo": "rasm", "video": "video", "gif": "gif", "round": "dumaloq video", "voice": "ovozli xabar", "audio": "audio", "sticker": "stiker"}


def yuklanmalar():
    """Windows'dagi «Yuklanmalar» (Downloads) papkasi — foydalanuvchi uni boshqa joyga ko'chirgan bo'lsa ham o'sha joyi."""
    try:
        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]
        g = GUID(0x374DE290, 0x123F, 0x4565, (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0 and p.value:
            yol = p.value
            ctypes.windll.ole32.CoTaskMemFree(ctypes.cast(p, ctypes.c_void_p))
            return yol
    except (AttributeError, OSError, ValueError):
        pass
    return os.path.join(os.path.expanduser("~"), "Downloads")


def bosh_yol(papka, nom):
    """Papkada band bo'lmagan nom: «hisobot.pdf» bor bo'lsa «hisobot (2).pdf»."""
    asl, kg = os.path.splitext(nom)
    if asl.split(".")[0].strip().lower() in _BAND_NOM:
        asl = "_" + asl
    for i in range(1, 10000):
        yol = os.path.join(papka, (asl if i == 1 else "%s (%d)" % (asl, i)) + kg)
        if not os.path.exists(yol) and not os.path.exists(yol + YUK_QOSH):
            return yol
    raise T.Xato("Papkada shu nomli fayllar juda ko'p.")


def internetdan(yol):
    """Windows'ga «bu fayl internetdan» deb belgi qo'yadi (brauzerlar ham shunday qiladi): Office uni himoyalangan ko'rinishda ochadi."""
    try:
        with open(yol + ":Zone.Identifier", "w", encoding="ascii") as f:
            f.write("[ZoneTransfer]\r\nZoneId=3\r\n")
    except OSError:
        pass


def fayl_och(yol):
    os.startfile(yol)                                    # shu turdagi fayl ochiladigan dastur bilan


def papkada(yol):
    if os.path.exists(yol):
        subprocess.Popen('explorer /select,"%s"' % os.path.abspath(yol))
    else:
        os.startfile(yol if os.path.isdir(yol) else os.path.dirname(yol))


class Yuklash:
    """tg.Bot ning yuklab olish qismi."""
    yuk_papka = None                                     # None — «Yuklanmalar\\Bot oynasi»

    def _yuk_boshla(self):
        self._yk = collections.OrderedDict()             # xabar id si -> ish
        self._yk_vaz = {}                                # xabar id si -> ketayotgan vazifa
        self._fayl_hol = {}                              # ochib ko'rish uchun olinayotgan fayllar: xabar id si -> [olindi, hajmi]
        self._yk_bor = {}                                # yuklangan fayl joyidami: yo'l -> (qachon qaralgan, bormi)
        self._yk_ora, self._yk_keyingi = YUK_ORA, 0.0    # bo'lak so'rovlari orasi va keyingisi qachon ketishi mumkinligi (hamma fayllarga umumiy)
        self._yk_ok = 0.0                                # oraliq oxirgi marta qachon o'zgargan

    def _yuk_och(self):
        """Avval yuklanganlar ro'yxati; yuklanish yarmida ilova yopilgan bo'lsa — to'xtagan deb ko'rsatiladi."""
        try:
            rows = json.loads(self.baza.meta("yuklangan") or "[]")
        except ValueError:
            rows = []
        for i in rows if isinstance(rows, list) else ():
            if not isinstance(i, dict) or not isinstance(i.get("id"), int) or not isinstance(i.get("nom"), str):
                continue
            if i.get("hol") not in ("tayyor", "xato"):
                T._ochir((i.get("yol") or "") + YUK_QOSH if i.get("yol") else None)
                i.update(hol="xato", xato="Ilova yopilgani uchun to'xtab qolgan.", olindi=0)
            i.update(tez=0, belgi=[])
            self._yk[i["id"]] = i

    def _yuk_saqla(self):
        if self.baza is None:
            return
        rows = [{k: v for k, v in i.items() if k not in ("tez", "belgi")} for i in self._yk.values()][-YUK_ESLA:]
        self.baza.meta_yoz(yuklangan=json.dumps(rows, ensure_ascii=False))
        self.baza.c.commit()

    def _yuk_joyi(self):
        p = self.yuk_papka or os.path.join(yuklanmalar(), PAPKA_NOM)
        try:
            os.makedirs(p, exist_ok=True)
        except OSError:
            raise T.Xato("«%s» papkasini ochib bo'lmadi." % p)
        return p

    def yuk_royxat(self):
        """Oynaga: yuklanayotgan va yuklangan fayllar (yangisi oldinda)."""
        r, h = [], time.monotonic()
        for i in reversed(self._yk.values()):
            d = {k: i.get(k) for k in ("id", "peer", "nom", "hajm", "olindi", "hol", "xato", "vaqt", "yol", "tur")}
            d.update(bot=self.id, tez=int(i.get("tez") or 0), xavfli=os.path.splitext(i["nom"])[1].lower() in XAVFLI)
            if i["hol"] == "tayyor":
                b = self._yk_bor.get(i["yol"])
                if b is None or h - b[0] > 5:
                    b = self._yk_bor[i["yol"]] = (h, os.path.isfile(i["yol"]))
                d["bor"] = b[1]
            r.append(d)
        return r

    # --- buyruqlar
    def yukla(self, mid):
        """Xabardagi faylni navbatga qo'yadi. Allaqachon yuklangan (va joyida) bo'lsa o'shani qaytaradi."""
        if self.oq is None or self._keshda(mid) is None:       # ochib ko'rilgan faylni saqlash uchun Telegram kerak emas
            self._tayyormi()
        eski = self._yk.get(mid)
        if eski and (eski["hol"] in ("navbat", "yuklanmoqda") or (eski["hol"] == "tayyor" and os.path.isfile(eski["yol"]))):
            return eski
        if sum(1 for i in self._yk.values() if i["hol"] == "navbat") >= YUK_NAVBAT:
            raise T.Xato("Navbatda fayllar juda ko'p — avvalgilari tugasin.")
        r = self.oq.execute("SELECT peer, kind, info, date, deleted FROM messages WHERE id=?", (mid,)).fetchone()
        if r is None or not r["kind"] or r["kind"] in ("service", "poll", "contact", "geo"):
            raise T.Xato("Bu xabarda yuklanadigan fayl yo'q.")
        i = T.B._j(r["info"])
        i = i if isinstance(i, dict) else {}
        self._yk.pop(mid, None)
        self._yk[mid] = ish = {"id": mid, "peer": r["peer"], "nom": self._yuk_nomi(mid, r["kind"], i, r["date"]), "tur": r["kind"],
                               "hajm": i["size"] if isinstance(i.get("size"), int) else 0, "olindi": 0, "hol": "navbat", "xato": None,
                               "vaqt": int(time.time()), "yol": None, "tez": 0, "belgi": []}
        self._yuk_yurit()
        self._bildir(())
        return ish

    @staticmethod
    def _yuk_nomi(mid, tur, i, sana):
        nom = i.get("name")
        if isinstance(nom, str) and nom.strip():
            return T._fayl_nomi(nom)
        kg = {"photo": ".jpg", "video": ".mp4", "gif": ".mp4", "round": ".mp4", "voice": ".ogg", "audio": ".mp3", "sticker": ".webp"}.get(tur, "")
        if not kg and isinstance(i.get("mime"), str):
            kg = utils.mimetypes.guess_extension(i["mime"]) or ""
        return "%s %s %d%s" % (_TUR_NOM.get(tur, "fayl"), time.strftime("%d.%m.%Y", time.localtime(sana or 0)), mid, kg)

    def yuk_amal(self, mid, amal):
        """bekor | qayta | och | papka | olib (ro'yxatdan, fayl joyida qoladi) | tozala (tugaganlarining hammasini ro'yxatdan)."""
        if amal == "tozala":
            for k in [k for k, i in self._yk.items() if i["hol"] in ("tayyor", "xato")]:
                del self._yk[k]
            self._yuk_saqla()
            self._bildir(())
            return
        i = self._yk.get(mid)
        if i is None:
            raise T.Xato("Bu fayl ro'yxatda yo'q.")
        if amal in ("bekor", "olib"):
            v = self._yk_vaz.pop(mid, None)
            if v is not None:
                v.cancel()                               # yarim fayl vazifaning o'zida o'chadi
            self._yk.pop(mid, None)
            self._yuk_saqla()
            self._yuk_yurit()
            self._bildir(())
        elif amal == "qayta":
            if i["hol"] in ("tayyor", "xato"):
                i["hol"] = "xato"
                self.yukla(mid)
        elif amal in ("och", "papka"):
            if i["hol"] != "tayyor":
                raise T.Xato("Fayl hali to'liq yuklanmagan.")
            if not os.path.isfile(i["yol"]):
                self._yk_bor.pop(i["yol"], None)
                self._bildir(())
                raise T.Xato("Fayl bu joyda yo'q: ko'chirilgan yoki o'chirilgan. Qayta yuklab olsangiz bo'ladi.")
            if amal == "och" and os.path.splitext(i["yol"])[1].lower() in XAVFLI:
                raise T.Xato("Bu fayl dastur bo'lib ishga tushadi, shuning uchun ilova ichidan ochilmaydi. Papkada ko'rsatish mumkin.")
            try:
                fayl_och(i["yol"]) if amal == "och" else papkada(i["yol"])
            except OSError:
                raise T.Xato("Windows bu faylni ochadigan dasturni topmadi. Papkada ko'rsatib ko'ring.")
        else:
            raise T.Xato("Noma'lum buyruq.")

    # --- ishning o'zi
    def _yuk_yurit(self):
        """Navbatdan bo'sh joyga yangi yuklashlarni qo'yadi."""
        for mid, i in list(self._yk.items()):
            if len(self._yk_vaz) >= YUK_BIRGA or self.baza is None:
                break
            if i["hol"] == "navbat" and mid not in self._yk_vaz and (self.holat == "tayyor" or self._keshda(mid)):
                self._yk_vaz[mid] = asyncio.ensure_future(self._yuk_ishi(mid, i))

    def _yuk_toxta(self):
        """Ilova yopilyapti yoki bot uzildi: ketayotgan yuklashlar to'xtaydi (navbatda qoladi)."""
        vaz, self._yk_vaz = list(self._yk_vaz.values()), {}
        return vaz

    async def _yuk_ishi(self, mid, i):
        qism = None
        try:
            i.update(hol="yuklanmoqda", olindi=0, xato=None, tez=0, belgi=[(time.monotonic(), 0)])
            self._bildir(())
            papka = self._yuk_joyi()
            tayyor = self._keshda(mid)                   # oldin ochib ko'rilgan: qayta yuklanmaydi
            m = None if tayyor else await self._yuk_xabar(mid)
            i["hajm"] = os.path.getsize(tayyor) if tayyor else _hajm(m) or i["hajm"]
            bosh = shutil.disk_usage(papka).free
            if bosh < i["hajm"] + YUK_JOY:
                raise T.Xato("Diskda joy yetmaydi: fayl %d MB, bo'sh joy %d MB." % (-(-i["hajm"] // 1048576), bosh // 1048576))
            i["yol"] = bosh_yol(papka, i["nom"])
            qism = i["yol"] + YUK_QOSH
            self._yuk_saqla()                            # yarmida yopilsa — keyingi ochilishda yarim fayl o'chiriladi
            if tayyor:
                await asyncio.get_running_loop().run_in_executor(None, shutil.copyfile, tayyor, qism)
            else:
                with open(qism, "wb") as fh:
                    await self._yuk_ol(m, i["hajm"], fh, i)
            os.replace(qism, i["yol"])
            internetdan(i["yol"])
            i.update(hol="tayyor", hajm=os.path.getsize(i["yol"]), vaqt=int(time.time()), tez=0)
            i["olindi"] = i["hajm"]
            self._yk_bor.pop(i["yol"], None)
            log.info("%s: fayl yuklandi (%d MB)", self.id, i["hajm"] // 1048576)
        except asyncio.CancelledError:
            if self._yk.get(mid) is i:                   # foydalanuvchi bekor qilmagan: ilova yopilyapti yoki aloqa qayta o'rnatilyapti
                i.update(hol="navbat", olindi=0, tez=0)
            raise
        except T.TokenKerak:
            i.update(hol="xato", xato="Bot ulanmagan.")
        except T.Xato as e:
            i.update(hol="xato", xato=str(e))
        except T._KUT_XATO as e:
            i.update(hol="xato", xato="Telegram %s kutishni so'radi." % T.muddat(e.seconds))
        except errors.RPCError as e:
            log.warning("%s: Telegram faylni bermadi: %r", self.id, e)
            i.update(hol="xato", xato="Telegram bu faylni bermadi.")
        except T._ALOQA_XATO as e:
            i.update(hol="xato", xato="Diskka yozib bo'lmadi." if isinstance(e, (PermissionError, FileNotFoundError)) else "Aloqa uzildi.")
        except Exception as e:
            log.exception("%s: faylni yuklashda xato", self.id)
            i.update(hol="xato", xato="Yuklab bo'lmadi (%s)." % type(e).__name__)
        finally:
            T._ochir(qism)
            if self._yk_vaz.get(mid) is asyncio.current_task():
                del self._yk_vaz[mid]
            self._yuk_saqla()
            self._bildir(())
            if not asyncio.current_task().cancelling():
                self._yuk_yurit()

    async def _yuk_xabar(self, mid):
        """Xabarning o'zi (fayl havolasi eskirmagan bo'lsin uchun har safar yangidan so'raladi)."""
        r = await self._sorov(functions.messages.GetMessagesRequest(id=[mid]), True)
        m = r.messages[0] if getattr(r, "messages", None) else None
        if isinstance(m, types.MessageEmpty) and self.baza:
            peers = self.baza.ochirilgan([mid])
            self.baza.c.commit()
            if peers:
                self._bildir(peers)
        if not isinstance(m, types.Message) or m.media is None:
            raise T.Xato("Fayl topilmadi (xabar o'chirilgan bo'lishi mumkin).")
        return m

    async def _yuk_ol(self, m, hajm, fh, i):
        """Xabardagi faylni fh ga yuklaydi. i["olindi"] va i["tez"] yangilanib turadi (i=None — kerak emas)."""
        i = i if i is not None else {"olindi": 0, "tez": 0, "belgi": []}
        hujjat = isinstance(m.media, types.MessageMediaDocument) and isinstance(m.media.document, types.Document)
        if hujjat and hajm > YUK_BOLAK and hasattr(self.client, "iter_download"):
            try:
                await self._yuk_bolaklab(m.media, hajm, fh, i)
                return
            except T._KUT_XATO:                          # uzoq kutish: boshqa yo'l ham o'sha cheklovga tushadi
                raise
            except (errors.RPCError, ValueError, TypeError, AttributeError) as e:      # bo'laklab bo'lmasa — Telethon'ning o'z yo'li
                log.info("%s: faylni bo'laklab yuklab bo'lmadi (%r) — oddiy usulda", self.id, e)
                fh.seek(0)
                fh.truncate()
                i["olindi"] = 0
        tur = T._olcham(m.media.photo, False) if isinstance(m.media, types.MessageMediaPhoto) and isinstance(m.media.photo, types.Photo) else None

        def hisob(n, jami):
            i["olindi"] = n
            if jami:
                i["hajm"] = jami
            self._yuk_tezlik(i)
        bos = fh.tell()
        await self.client.download_media(m, file=fh, thumb=tur, progress_callback=hisob)
        if fh.tell() <= bos:
            raise T.Xato("Telegram faylni bermadi.")

    async def _yuk_bolaklab(self, media, hajm, fh, i):
        navbat = collections.deque(range(-(-hajm // YUK_BOLAK)))
        hol = {"kut": 0.0, "ulan": 0}

        async def ishchi():
            while navbat:
                h = time.monotonic()
                kut = max(hol["kut"], self._yk_keyingi) - h
                if kut > 0:
                    await asyncio.sleep(min(kut, 0.5))
                    continue
                self._yk_keyingi = h + self._yk_ora
                k = navbat.popleft()
                try:
                    c = self.client
                    if c is None:
                        raise asyncio.CancelledError()
                    q = await asyncio.wait_for(self._yuk_bolak(c, media, k * YUK_BOLAK, hajm), YUK_KUT)
                    if len(q) != min(YUK_BOLAK, hajm - k * YUK_BOLAK):
                        raise ValueError("bo'lak to'liq emas: %d" % len(q))
                    fh.seek(k * YUK_BOLAK)
                    fh.write(q)
                    i["olindi"] += len(q)
                    hol["ulan"] = 0
                    self._yuk_tezlik(i)
                    if self._yk_ora > YUK_ORA and time.monotonic() - self._yk_ok > 8:
                        self._yk_ora, self._yk_ok = max(YUK_ORA, self._yk_ora / 1.4), time.monotonic()
                except T._KUT_XATO as e:
                    navbat.appendleft(k)
                    if e.seconds > 120:
                        raise
                    h = time.monotonic()
                    if self._yk_keyingi < h + e.seconds:         # yo'ldagi boshqa bo'laklar ham shu javobni oladi — bittasi hisoblanadi
                        self._yk_ora, self._yk_ok = min(self._yk_ora * 1.5, YUK_ORA_ENG), h
                        self._yk_keyingi = h + e.seconds + 0.5
                        log.info("%s: fayl yuklashda FLOOD %s s — bo'laklar orasi %.2f s bo'ldi", self.id, e.seconds, self._yk_ora)
                except T._ALOQA_XATO as e:
                    navbat.appendleft(k)
                    hol["ulan"] += 1
                    if hol["ulan"] > YUK_URIN or isinstance(e, (PermissionError, FileNotFoundError)):
                        raise
                    i["tez"] = 0
                    hol["kut"] = time.monotonic() + min(2.0 * hol["ulan"], 10.0)
        vaz = [asyncio.ensure_future(ishchi()) for _ in range(min(YUK_PARALLEL, len(navbat)))]
        try:
            await asyncio.gather(*vaz)
        finally:
            for v in vaz:
                v.cancel()
            await asyncio.gather(*vaz, return_exceptions=True)
        if navbat:
            raise ValueError("bo'laklar qolib ketdi")
        fh.flush()

    @staticmethod
    async def _yuk_bolak(c, media, bosh, hajm):
        q = b""
        async for x in c.iter_download(media, offset=bosh, limit=1, chunk_size=YUK_BOLAK, request_size=YUK_BOLAK, file_size=hajm):
            q += bytes(x)
        return q

    def _yuk_tezlik(self, i):
        """Tezlik — oxirgi 3 soniya bo'yicha; oynaga 0,3 s da bir marta aytiladi."""
        h, b = time.monotonic(), i["belgi"]
        if b and h - b[-1][0] < 0.3:
            return
        b.append((h, i["olindi"]))
        while len(b) > 2 and h - b[0][0] > 3:
            b.pop(0)
        dt = h - b[0][0]
        i["tez"] = (i["olindi"] - b[0][1]) / dt if dt > 0.2 else 0
        self._bildir(())


def _hajm(m):
    d = getattr(m.media, "document", None)
    if isinstance(d, types.Document):
        return d.size or 0
    p = getattr(m.media, "photo", None)
    if isinstance(p, types.Photo):
        n = [max(getattr(s, "sizes", None) or [getattr(s, "size", 0) or 0]) for s in p.sizes]
        return max(n, default=0)
    return 0
