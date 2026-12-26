# -*- coding: utf-8 -*-
"""Aloqa uzilgandan keyingi tiklanishni sinaydi (2.7.2).
1) Telegram serverining o'z nosozligi («internal issues», «No workers running»): Telethon so'rovni olti marta takrorlab voz kechadi.
   25.12.2026 22:22 da shunday bo'lganda ilova jurnaliga to'rtta xato (traceback) yozilgan — endi bu vaqtinchalik holat deb olinadi.
2) Qayta ulanish yarim yo'lda bekor qilinsa mijoz «yarim ulangan» qolardi: so'rovlar ishlaydi, yangi xabar, tahrir va o'chirish
   hodisalari esa kelmaydi. Endi ulanish bekor qilinmaydi (fonda davom etadi), yarim ulangan mijoz esa o'zi tuzatiladi.
SOXTA Telegram bilan ishlaydi: tarmoqqa chiqmaydi. Ishlatish: python tiklanish_sinov.py <bo'sh sinov papkasi>
TIKLA_ESKI=1 bilan tuzatishdan oldingi tiklash yo'li qo'yiladi — shunda sinov XATO berishi kerak (xatoni ushlashining isboti)."""
import asyncio
import logging
import os
import shutil
import sys
import time

_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
sys.path.insert(0, _LOYIHA)
from telethon import errors, functions, types  # noqa: E402

import soxta_sinov as SS  # noqa: E402  (soxta Telegram; vaqtni ham tezlashtiradi)
import ilova as I  # noqa: E402
import tg  # noqa: E402

PAPKA = os.path.abspath(sys.argv[1])
BOT = SS.BOT
belgi, kut = SS.belgi, SS.kut
ESKI = bool(os.environ.get("TIKLA_ESKI"))


class Mijoz(SS.Soxta):
    """TelegramClient o'rnida. connect() Telethon'dagidek ikki bosqichli: avval tarmoqqa ulanadi (is_connected() True bo'ladi),
    keyin serverning birinchi javobini kutadi (ulan_kut soniya; None — javob hech qachon kelmaydi) va faqat shundan so'ng
    yangilanishlar tinglovchisini (_updates_handle) ishga tushiradi."""
    def __init__(self, sess=None, api_id=0, api_hash="", **k):
        super().__init__(300)
        self.ulangan, self.uzuq = False, False
        self._updates_handle = None
        self.ulan_kut = 0.0
        self.ulash = self.uzish = 0
        self.nosoz, self.nosoz_soni, self.faqat = 0, 0, None    # navbatdagi shuncha so'rov «Telethon voz kechdi» xatosi bilan tugaydi

    async def _tingla(self):
        await asyncio.Event().wait()

    async def connect(self):
        self.ulash += 1
        if self.ulangan and not self.uzuq:
            return                                  # Telethon ham shunday: ulangan bo'lsa hech narsa qilmaydi
        self.ulangan, self.uzuq = True, False       # tarmoqqa ulandi
        if self.ulan_kut is None:
            await asyncio.Event().wait()
        await asyncio.sleep(self.ulan_kut)
        self._updates_handle = asyncio.ensure_future(self._tingla())

    def is_connected(self):
        return self.ulangan and not self.uzuq

    async def disconnect(self):
        self.uzish += 1
        self.ulangan = False
        t = self._updates_handle
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait([t])

    def voz_kech(self):
        """Telethon qayta ulanishdan voz kechgan holat: so'rovlar xato beradi, tinglovchi tugaydi."""
        self.uzuq = True
        if self._updates_handle is not None:
            self._updates_handle.cancel()

    async def is_user_authorized(self):
        return True

    async def get_me(self):
        return types.User(id=BOT, bot=True, first_name="Sinov boti", username="sinov_bot")

    def add_event_handler(self, f, ev):
        pass

    async def __call__(self, req):
        if not self.is_connected():
            raise ConnectionError("Cannot send requests while disconnected")
        if self.nosoz > 0 and (self.faqat is None or self.faqat(req)):
            self.nosoz -= 1
            self.nosoz_soni += 1
            raise ValueError("Request was unsuccessful 6 time(s)")
        return await super().__call__(req)


class Yig(logging.Handler):
    def __init__(self):
        super().__init__()
        self.q = []

    def emit(self, r):
        self.q.append((r.levelno, r.getMessage()))

    def soni(self, bolak):
        return sum(1 for _, m in self.q if bolak in m)


async def urin(ish, vaqt):
    try:
        return await asyncio.wait_for(ish, vaqt), None
    except Exception as e:
        return None, e


async def yarim_qil(s):
    """Mijozni «yarim ulangan» holatga keltiradi: ulangan, tinglovchisi esa to'xtagan."""
    s._updates_handle.cancel()
    await asyncio.sleep(0.03)
    return tg._yarim_ulangan(s)


async def main():
    shutil.rmtree(PAPKA, ignore_errors=True)
    os.makedirs(PAPKA)
    open(os.path.join(PAPKA, "%d.session" % BOT), "ab").close()
    tg.TelegramClient = Mijoz
    tg.SOROV_KUT, tg.ALOQA_TIN = 0.4, 0.05
    tg.NOSOZ_TIN, tg.QOROVUL_TIN = (0.05, 0.05, 0.05, 0.05), 0.1
    tg.ULAN_KUT, tg.ULAN_ENG, tg.YARIM_ORA = 0.15, 0.6, 0.5
    tg.YUB_QAYTA = 0.05
    if ESKI:
        async def eski_tikla(self, c, toliq):
            try:
                if not c.is_connected():
                    await asyncio.wait_for(c.connect(), tg.ULAN_KUT)
            except Exception:
                pass

        async def hech(self):
            pass
        tg.Bot._tikla, tg.Bot._tinglovchi_tekshir = eski_tikla, hech
    il = I.Ilova(PAPKA, True)
    il.api = (1, "x")
    il.boshla()
    b = il.botlar[BOT]
    tayyor = await kut(lambda: b.holat == "tayyor", 10)
    s = b.client
    yig = Yig()
    jl = logging.getLogger("botoyna")
    jl.addHandler(yig)
    jl.setLevel(logging.DEBUG)
    belgi("bot ulandi, tinglovchisi ishlayapti", tayyor and s.is_connected() and not tg._yarim_ulangan(s))

    # ---------------------------------------------------------------- Telegram serverining o'z nosozligi
    nx = [getattr(errors, n) for n in ("RpcCallFailError", "ServerError") if hasattr(errors, n)]
    belgi("nosozlik turlari ajratiladi: Telethon voz kechgani va server xatolari — ha, boshqa ValueError va aloqa xatosi — yo'q",
          tg._nosozlik(ValueError("Request was unsuccessful 6 time(s)")) and not tg._nosozlik(ValueError("boshqa xato"))
          and not tg._nosozlik(ConnectionError("x")) and len(nx) == 2 and all(issubclass(x, tg._NOSOZ_XATO) for x in nx))

    req = functions.messages.GetMessagesRequest(id=[1, 2, 3])
    s.faqat, s.nosoz, n0 = (lambda r: r is req), 2, s.nosoz_soni
    r, x = await urin(b._sorov(req, False), 5)
    belgi("fon so'rovi nosozlikda o'zi qayta urinadi va javobni oladi (xato ko'tarilmaydi)",
          x is None and r is not None and len(r.messages) == 3 and s.nosoz_soni - n0 == 2 and b.aloqa and b._nosoz == 0
          and yig.soni("Telegram nosozligi") == 2, "%r, urinish %d, jurnal %d" % (x, s.nosoz_soni - n0, yig.soni("Telegram nosozligi")))

    req2 = functions.messages.GetMessagesRequest(id=[4, 5])
    s.faqat, s.nosoz, n0 = (lambda r: r is req2), 99, s.nosoz_soni
    r, x = await urin(b._sorov(req2, True), 5)
    belgi("odam kutib turgan so'rov %d urinishdan keyin tushunarli xato bilan qaytadi (cheksiz kutmaydi)" % tg.NOSOZ_URIN,
          isinstance(x, tg.AloqaXato) and s.nosoz_soni - n0 == tg.NOSOZ_URIN and "javob bermayapti" in str(x), "%r, urinish %d" % (x, s.nosoz_soni - n0))
    s.nosoz, s.faqat = 0, None
    r, x = await urin(b._sorov(functions.messages.GetMessagesRequest(id=[6]), True), 5)
    belgi("nosozlik o'tgach so'rovlar yana ishlaydi, «aloqa yo'q» belgisi olinadi", x is None and b.aloqa and b._nosoz == 0, repr(x))

    n = [0]

    async def fn():
        n[0] += 1
        if n[0] < 3:
            raise tg.AloqaXato("Telegram hozir javob bermayapti")
    k0 = yig.soni("kutib turadi")
    _, x = await urin(b._qorovul("sinov", fn), 5)
    belgi("fon vazifasi vaqtinchalik xatoda to'xtamaydi va jurnalga xato yozmaydi", x is None and n[0] == 3
          and yig.soni("kutib turadi") - k0 == 2 and not [m for lv, m in yig.q if lv >= logging.ERROR], "%r %d" % (x, n[0]))

    s.nosoz, s.faqat = 5, None                      # hamma so'rov: tepani tekshiruvchi fon vazifasi ham
    b._dum_soral()
    ok = await kut(lambda: s.nosoz == 0 and b.aloqa, 10)
    await asyncio.sleep(0.3)
    belgi("nosozlik paytida tepani tekshiruvchi vazifa tirik qoladi, jurnalda xato (traceback) yo'q",
          ok and all(not v.done() for v in b._vaz) and not [m for lv, m in yig.q if lv >= logging.ERROR],
          "%s %s" % (ok, [m for lv, m in yig.q if lv >= logging.ERROR][:2]))

    # ---------------------------------------------------------------- qayta ulanish bekor qilinmaydi
    m = Mijoz()
    m.ulan_kut = 0.4
    _, x = await urin(m.connect(), 0.1)             # eski usul: connect() ni vaqt chegarasi bilan bekor qilish
    belgi("soxta mijoz Telethon'dagi zaiflikni takrorlaydi: yarim yo'lda bekor qilingan connect() «yarim ulangan» qoldiradi",
          isinstance(x, asyncio.TimeoutError) and m.is_connected() and tg._yarim_ulangan(m))

    b._yarim_t = time.monotonic()                   # bu bo'limda «yarim ulangan»ni tuzatish aralashmasin
    s.ulan_kut, u0, z0 = 0.4, s.ulash, s.uzish      # qayta ulashdan oldin mijoz bir marta toza uziladi (eski tinglovchi qolmasin)
    s.voz_kech()
    t0 = time.monotonic()
    await asyncio.gather(b._tikla(s, True), b._tikla(s, False))
    dt = time.monotonic() - t0
    fon = getattr(b, "_ulanish", None) is not None and not b._ulanish.done()
    ok = await kut(lambda: s.is_connected() and s._updates_handle is not None and not s._updates_handle.done(), 3)
    belgi("sekin qayta ulanish bekor qilinmaydi: kutish %.2f s da tugaydi, ulanish fonda oxiriga yetadi va tinglovchi ishga tushadi" % tg.ULAN_KUT,
          fon and ok and not tg._yarim_ulangan(s) and s.ulash == u0 + 1 and s.uzish == z0 + 1 and dt < 0.35, "fonda=%s tugadi=%s ulash=%d dt=%.2f" % (fon, ok, s.ulash - u0, dt))

    # ---------------------------------------------------------------- yarim ulangan mijoz tuzatiladi
    s.ulan_kut = 0.0
    b._yarim_t = time.monotonic()                   # tormoz: fon tekshiruvi hozircha tuzatmasin
    z, d0 = await yarim_qil(s), s.uzish
    await b._tikla(s, False)                        # yuborish yo'li: o'qish qulfisiz, yarim ulanganga tegmaydi
    a = s.uzish == d0 and tg._yarim_ulangan(s)
    await b._tinglovchi_tekshir()                   # yaqinda tuzatilgan: YARIM_ORA ichida qayta uzib-ulanmaydi
    q = s.uzish == d0 and tg._yarim_ulangan(s)
    belgi("yarim ulangan mijozga yuborish yo'li tegmaydi, tuzatish ham %s soniyada bir martadan ko'p emas" % tg.YARIM_ORA, z and a and q, "%s %s %s" % (z, a, q))
    b._yarim_t = None
    await b._tinglovchi_tekshir()
    ok = await kut(lambda: s.is_connected() and not tg._yarim_ulangan(s), 3)
    belgi("yarim ulangan mijoz uzib-ulanadi: tinglovchi qayta ishlaydi (bir marta uziladi)", ok and s.uzish == d0 + 1
          and yig.soni("yarim ulangan") >= 1, "%s uzish=%d" % (ok, s.uzish - d0))

    await asyncio.sleep(tg.YARIM_ORA + 0.1)
    z, d0 = await yarim_qil(s), s.uzish
    ok = await kut(lambda: s.is_connected() and not tg._yarim_ulangan(s), 5)        # hech narsa chaqirilmaydi: fon vazifasi o'zi topadi
    belgi("yarim ulangan holatni fon vazifasi o'zi topib tuzatadi (ilovani qayta ochish shart emas)", z and ok and s.uzish == d0 + 1, "%s %s uzish=%d" % (z, ok, s.uzish - d0))

    await asyncio.sleep(tg.YARIM_ORA + 0.1)
    s.ulan_kut, d0 = None, s.uzish                  # serverning birinchi javobi umuman kelmaydi
    s.voz_kech()
    await b._tikla(s, True)
    qotgan = getattr(b, "_ulanish", None)
    q1 = qotgan is not None and not qotgan.done()
    s.ulan_kut = 0.0
    ok = await kut(lambda: q1 and qotgan.done() and s.is_connected() and not tg._yarim_ulangan(s), 6)
    belgi("qotib qolgan ulanish %.1f s dan keyin bekor qilinadi va mijoz toza uzib-ulanadi" % tg.ULAN_ENG,
          q1 and ok and qotgan.cancelled() and s.uzish == d0 + 2, "qotgan=%s tugadi=%s uzish=%d" % (q1, ok, s.uzish - d0))

    m2 = Mijoz()
    await b._tikla(m2, True)
    belgi("botga tegishli bo'lmagan (eski) mijoz qayta ulanmaydi", m2.ulash == 0 and not m2.is_connected())

    # ---------------------------------------------------------------- fon vazifasi va «begona» bekor qilish
    fut = asyncio.get_running_loop().create_future()
    n = [0]

    async def fn2():
        n[0] += 1
        if n[0] == 1:
            await fut                               # so'rov javobi: mijoz uzib-ulanganda Telethon uni bekor qiladi
    v = asyncio.ensure_future(b._qorovul("sinov", fn2))
    await asyncio.sleep(0.05)
    fut.cancel()
    _, x = await urin(v, 5)

    async def fn3():
        await asyncio.Event().wait()
    v2 = asyncio.ensure_future(b._qorovul("sinov", fn3))
    await asyncio.sleep(0.05)
    v2.cancel()
    await asyncio.gather(v2, return_exceptions=True)
    belgi("kutilayotgan so'rov bekor bo'lsa fon vazifasi davom etadi; vazifaning o'zi bekor qilinsa to'xtaydi",
          x is None and n[0] == 2 and not v.cancelled() and v2.cancelled(), "%r %d %s %s" % (x, n[0], v.cancelled(), v2.cancelled()))

    # ---------------------------------------------------------------- yuborish yo'li va to'xtatish
    await asyncio.sleep(tg.YARIM_ORA + 0.1)
    s.voz_kech()
    r, x = await urin(b._yub_sorov(functions.messages.GetMessagesRequest(id=[7]), {"kutish": 0.0}), 5)
    ok = await kut(lambda: s.is_connected() and not tg._yarim_ulangan(s), 3)
    belgi("yuborish paytida aloqa uzilsa ham mijoz to'liq tiklanadi", x is None and ok, "%r %s" % (x, ok))

    s.ulan_kut = None
    s.voz_kech()
    await b._tikla(s, True)
    t = getattr(b, "_ulanish", None)
    q1 = t is not None and not t.done()
    xatolar = [m for lv, m in yig.q if lv >= logging.ERROR]
    await il.yop()
    belgi("bot to'xtatilganda fondagi ulanish urinishi ham to'xtaydi", q1 and t.cancelled() and b._ulanish is None)
    belgi("butun sinov davomida jurnalga xato yozilmadi", not xatolar, str(xatolar[:2]))
    print("NATIJA: %d/%d" % (sum(SS.OK), len(SS.OK)))


if __name__ == "__main__":
    asyncio.run(main())
