# -*- coding: utf-8 -*-
"""So'rov javobsiz qolsa bot osilib qolmasligini sinaydi.
25.12.2026 hodisasi: Telegram 2 soat ochilmadi. Telethon qayta ulanayotgan paytda berilgan so'rov uning navbatida qolib ketdi
(qayta ulanish muvaffaqiyatsiz tugasa Telethon faqat yuborib bo'lingan so'rovlarga xato qaytaradi), ilovada esa vaqt chegarasi
yo'q edi — asosiy botning o'qish navbati 4 soat qulflanib turdi: ilova ochiq, lekin yangi xabar tushmaydi.
SOXTA Telegram bilan ishlaydi: tarmoqqa chiqmaydi. Ishlatish: python osilish_sinov.py <bo'sh sinov papkasi>
OSILISH_CHEGARASIZ=1 bilan vaqt chegaralari o'chiriladi (tuzatishdan oldingi holat) — shunda sinov XATO berishi kerak."""
import asyncio
import collections
import logging
import os
import shutil
import sys
import time

_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
sys.path.insert(0, _LOYIHA)
from telethon import functions, types  # noqa: E402
from telethon.network import MTProtoSender  # noqa: E402

import soxta_sinov as SS  # noqa: E402  (soxta Telegram; vaqtni ham tezlashtiradi)
import ilova as I  # noqa: E402
import tg  # noqa: E402

PAPKA = os.path.abspath(sys.argv[1])
BOT = SS.BOT
belgi, kut = SS.belgi, SS.kut
CHEGARASIZ = bool(os.environ.get("OSILISH_CHEGARASIZ"))
KUT = 3600 if CHEGARASIZ else None          # chegarasiz rejimda hamma kutish «cheksiz»


class Mijoz(SS.Soxta):
    """TelegramClient o'rnida. osil > 0 bo'lsa navbatdagi shuncha so'rov hech qachon javob olmaydi — Telethon navbatida qolib ketgan
    so'rov kabi (mijoz o'zini «ulangan» deb biladi). uzilgan — Telethon qayta ulanishdan voz kechgan holat."""
    def __init__(self, sess, api_id, api_hash, **k):
        super().__init__(300)
        self.ulangan, self.uzilgan, self.osil, self.osilgan, self.ulash = False, False, 0, 0, 0
        self.faqat = None                   # berilsa, faqat shu shartga to'g'ri kelgan so'rovlar osiladi (fon so'rovlari hisobni buzmasin)

    async def connect(self):
        self.ulash += 1
        await asyncio.sleep(0.01)
        self.ulangan, self.uzilgan = True, False

    def is_connected(self):
        return self.ulangan and not self.uzilgan

    async def disconnect(self):
        self.ulangan = False

    async def is_user_authorized(self):
        return True

    async def get_me(self):
        return types.User(id=BOT, bot=True, first_name="Sinov boti", username="sinov_bot")

    def add_event_handler(self, f, ev):
        pass

    async def __call__(self, req):
        if self.uzilgan:
            raise ConnectionError("Cannot send requests while disconnected")
        if self.osil > 0 and (self.faqat is None or self.faqat(req)):
            self.osil -= 1
            self.osilgan += 1
            await asyncio.Event().wait()                    # javob hech qachon kelmaydi
        return await super().__call__(req)

    async def send_message(self, *a, **k):
        self.osilgan += 1
        await asyncio.Event().wait()


async def urin(ish, vaqt):
    """Qaytaradi: (natija, xato). Belgilangan vaqtda tugamasa — xato o'rnida «osildi»."""
    try:
        return await asyncio.wait_for(ish, vaqt), None
    except asyncio.TimeoutError as e:
        return None, e
    except Exception as e:
        return None, e


async def main():
    shutil.rmtree(PAPKA, ignore_errors=True)
    os.makedirs(PAPKA)
    open(os.path.join(PAPKA, "%d.session" % BOT), "ab").close()
    tg.TelegramClient = Mijoz
    tg.SOROV_KUT, tg.ALOQA_TIN = KUT or 0.4, 0.3
    il = I.Ilova(PAPKA, True)
    il.api = (1, "x")
    il.boshla()
    b = il.botlar[BOT]
    tayyor = await kut(lambda: b.holat == "tayyor", 10)
    s = b.client
    oqildi = await kut(lambda: len(SS.bazada(b, 1, 300)) >= 285, 30)
    belgi("bot ulandi va bor xabarlarni o'qib bo'ldi", tayyor and oqildi and b.aloqa, "%s, %d ta" % (b.holat, len(SS.bazada(b, 1, 300))))

    # 1. hodisaning o'zi: so'rov javobsiz qoldi, mijoz esa o'zini ulangan deb biladi
    n0, s.osil, s.tepa = s.osilgan, 1, 305
    osildi = await kut(lambda: s.osilgan == n0 + 1, 5)
    uzildi = await kut(lambda: b.aloqa is False, 3)
    belgi("so'rov javobsiz qoldi: vaqt chegarasi o'tgach bot buni aloqa uzilishi deb biladi", osildi and uzildi, "osildi %s, aloqa %s" % (osildi, b.aloqa))
    tiklandi = await kut(lambda: b.aloqa is True and len(SS.bazada(b, 301, 305)) == 5, 6)
    belgi("...va o'zi qayta urinib, orada kelgan xabarlarni o'qiydi (osilib qolmaydi)", tiklandi, "aloqa %s, o'qilgani %d/5" % (b.aloqa, len(SS.bazada(b, 301, 305))))

    # 2. osilgan so'rov qulfni ushlab turganda berilgan boshqa so'rov ham javob oladi
    n0, s.osil, s.tepa = s.osilgan, 1, 310
    await kut(lambda: s.osilgan == n0 + 1, 5)
    t = time.monotonic()
    r, x = await urin(b._sorov(functions.messages.GetMessagesRequest(id=[1, 2, 3]), True), 6)
    belgi("osilgan so'rov navbatni to'sib qo'ymaydi: keyingi so'rov javob oladi", x is None and len(r.messages) == 3 and time.monotonic() - t < 4,
          "%r, %.1f s" % (x, time.monotonic() - t))
    belgi("...orada kelgan xabarlar ham o'qiladi", await kut(lambda: len(SS.bazada(b, 306, 310)) == 5, 6), "%d/5" % len(SS.bazada(b, 306, 310)))
    s.osil = 0

    # 3. Telethon qayta ulanishdan voz kechgan: so'rov darrov xato beradi — bot mijozni o'zi qayta ulaydi
    u0, s.tepa = s.ulash, 315
    s.uzilgan = True
    tiklandi = await kut(lambda: s.ulash > u0 and b.aloqa and len(SS.bazada(b, 311, 315)) == 5, 8)
    belgi("mijoz uzilgan bo'lsa bot uni o'zi qayta ulaydi va o'qishda davom etadi", tiklandi and not s.uzilgan,
          "ulash %d -> %d, aloqa %s, o'qilgani %d/5" % (u0, s.ulash, b.aloqa, len(SS.bazada(b, 311, 315))))

    # 4. yuborish navbati (fayl bo'laklari, media): javobsiz so'rov qayta uriniladi; hammasi javobsiz qolsa — xato
    tg.YUB_SOROV_KUT, tg.YUB_QAYTA = KUT or 0.3, 0.05
    ish = {"kutish": 1.0}
    s.faqat = lambda q: getattr(q, "id", None) == [1]
    s.osil, t = 2, time.monotonic()
    r, x = await urin(b._yub_sorov(functions.messages.GetMessagesRequest(id=[1]), ish), 6)
    belgi("yuborish: javobsiz qolgan so'rov qayta uriniladi (2 marta osildi, 3-urinishda o'tdi)", x is None and len(r.messages) == 1 and ish["kutish"] == 0.0
          and 0.6 <= time.monotonic() - t < 4, "%r, %.1f s" % (x, time.monotonic() - t))
    s.osil, t = 50, time.monotonic()
    r, x = await urin(b._yub_sorov(functions.messages.GetMessagesRequest(id=[1]), ish), 12)
    belgi("...hamma urinish javobsiz qolsa xato beradi, abadiy kutmaydi", isinstance(x, asyncio.TimeoutError) and s.osil == 50 - tg.YUB_URIN and time.monotonic() - t < 8,
          "%r, qolgan %d, %.1f s" % (x, s.osil, time.monotonic() - t))
    s.osil, s.faqat = 0, None

    # 5. matn yuborish: Telegram javob bermasa tushunarli xato
    tg.AMAL_KUT = KUT or 0.3
    peer = b.baza.c.execute("SELECT id FROM users WHERE access_hash IS NOT NULL ORDER BY id LIMIT 1").fetchone()[0]
    t = time.monotonic()
    r, x = await urin(b.yubor(peer, "salom"), 6)
    belgi("matn yuborish: javob kelmasa «Aloqa uzildi» deydi, abadiy kutmaydi", isinstance(x, tg.Xato) and str(x) == "Aloqa uzildi — xabar yuborilmadi." and time.monotonic() - t < 3,
          "%r, %.1f s" % (x, time.monotonic() - t))

    # 6. mijoz darajasi (haqiqiy Telethon navbati bilan): vaqti o'tgan yoki bekor qilingan so'rov navbatdan olinadi
    sender = MTProtoSender(None, loggers=collections.defaultdict(lambda: logging.getLogger("osilish")))
    sender._user_connected = True                            # «qayta ulanmoqda»: so'rov navbatga tushadi, lekin ketmaydi

    class K:
        async def _call(self, sender, request, ordered=False, flood_sleep_threshold=None):
            return await sender.send(request, ordered=ordered)
    k = tg._chegarala(K())
    tg.MIJOZ_KUT = KUT or 0.3
    tirik = sender.send(functions.PingRequest(ping_id=1))    # javobi hali kutilayotgan boshqa so'rov
    r, x = await urin(k._call(sender, functions.PingRequest(ping_id=2)), 4)
    q = list(sender._send_queue._deque)
    belgi("mijoz: javobsiz so'rov chegaradan keyin uziladi va Telethon navbatidan olinadi (keyin o'zicha ketib qolmaydi)",
          isinstance(x, asyncio.TimeoutError) and len(q) == 1 and q[0].future is tirik and not tirik.done(), "%r, navbatda %d" % (x, len(q)))
    tg.MIJOZ_KUT = 3600
    v = asyncio.ensure_future(k._call(sender, functions.PingRequest(ping_id=3)))
    await asyncio.sleep(0.05)
    sender._pending_state[777] = sender._send_queue._deque.pop()        # «yuborildi, javobi kutilyapti» holatiga o'tkazamiz
    v.cancel()
    await asyncio.gather(v, return_exceptions=True)
    belgi("mijoz: voz kechilgan so'rov «javobi kutilayotganlar»dan ham olinadi (aloqa tiklanganda qayta yuborilmaydi)",
          v.cancelled() and 777 not in sender._pending_state and list(sender._send_queue._deque) == q, "%s %s" % (list(sender._pending_state), len(sender._send_queue._deque)))
    belgi("soxta mijozga (ichki _call yo'q) tegilmaydi", tg._chegarala(s) is s and not hasattr(s, "_call"))
    tirik.cancel()
    await il.yop()
    print("NATIJA: %d/%d" % (sum(SS.OK), len(SS.OK)))


if __name__ == "__main__":
    asyncio.run(main())
