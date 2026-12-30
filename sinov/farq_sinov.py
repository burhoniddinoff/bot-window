# -*- coding: utf-8 -*-
"""Tezkor o'qish (farq.py — hodisalar tarixi) sinovi, SOXTA Telegram bilan (tarmoqqa chiqmaydi).
Soxta server haqiqiysidek ishlaydi: har hodisa (yangi xabar, tahrir, o'chirish, boshqa) o'z raqami (pts) bilan; javobda ≈100 ta hodisa;
yangi xabarlar OXIRGI ko'rinishida, o'chirilgani umuman yo'q, tahrir hodisasi esa O'SHA PAYTDAGI matn bilan keladi (eng og'ir hol).
Ishlatish: python farq_sinov.py <bo'sh sinov papkasi>"""
import asyncio
import datetime
import json
import os
import random
import shutil
import sys
import time
import types as pytypes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import soxta_sinov as S  # noqa: E402  (vaqtni 50 marta tezlashtiradi)
from soxta_sinov import belgi, kut, OK  # noqa: E402
import farq  # noqa: E402
import tg  # noqa: E402
from telethon import errors, functions, types  # noqa: E402

farq.FARQ_ORALIQ, farq.FARQ_TIN, farq.BILDIR_ORA = 0.004, 0.25, 0.01
tg.TIN, tg.FLOOD_QOSH = 0.4, 0.05
PAPKA, BOT = sys.argv[1], 1000000001
UTC = datetime.timezone.utc


class Server:
    """Soxta Telegram: hodisalar jurnali bilan."""

    def __init__(self, urug=1):
        self.r = random.Random(urug)
        self.hod = []                   # [(tur, id, matn)], pts = indeks + 1
        self.x = {}                     # id -> [matn, tahrir vaqti yoki None] (hozir bor xabarlar)
        self.tepa = 0
        self.eng_eski = 0               # shundan eski hodisani so'rasa — «juda uzoq»
        self.farqlar = []               # so'rovlar: (pts, soni, javob turi)
        self.olish = []                 # getMessages: (so'ralgan, bor)
        self.flood = 0
        self.xato = 0
        self.kech = 0.002
        self.ulangan = True
        self.kuzatuv = None

    # --- voqealar
    def yoz(self, n=1):
        for _ in range(n):
            self.tepa += 1
            self.hod.append(("yangi", self.tepa, None))
            self.x[self.tepa] = ["xabar %d" % self.tepa, None]
            z = self.r.random()
            if z < 0.35:
                self.hod.append(("boshqa", 0, None))
            if z < 0.12 and self.tepa > 5:                  # bot eski menyusini o'chiradi
                self.ochir(self.r.randint(max(1, self.tepa - 60), self.tepa))
            elif z > 0.88:                                  # ...yoki tahrirlaydi
                self.tahrir(self.r.randint(max(1, self.tepa - 60), self.tepa))
        return self.tepa

    def ochir(self, i):
        if i in self.x:
            del self.x[i]
            self.hod.append(("ochir", i, None))

    def tahrir(self, i, matn=None):
        if i in self.x:
            m = matn or "tahrir %d/%d" % (i, len(self.hod))
            self.x[i] = [m, 1700000000 + i * 60 + 30]
            self.hod.append(("tahrir", i, m))

    @property
    def pts(self):
        return len(self.hod) + 1

    # --- javoblar
    def xabar(self, i, matn=None):
        uid, (m, t) = 5000 + i % 41, self.x.get(i, [matn, 1700000000 + i * 60 + 30])
        return types.Message(id=i, peer_id=types.PeerUser(uid), out=bool(i % 3 == 0),
                             date=datetime.datetime.fromtimestamp(1700000000 + i * 60, UTC), message=matn or m,
                             edit_date=datetime.datetime.fromtimestamp(t, UTC) if (t or matn) else None)

    @staticmethod
    def odamlar(ids):
        return [types.User(id=u, access_hash=u * 7, first_name="Odam%d" % u) for u in {5000 + i % 41 for i in ids}]

    def is_connected(self):
        return self.ulangan

    async def connect(self):
        self.ulangan = True

    async def disconnect(self):
        self.ulangan = False

    async def __call__(self, req):
        await asyncio.sleep(self.kech)
        if not self.ulangan:
            raise ConnectionError("uzilgan")
        if isinstance(req, functions.updates.GetStateRequest):
            return types.updates.State(pts=self.pts, qts=77, date=datetime.datetime.now(UTC), seq=1, unread_count=0)
        if isinstance(req, functions.updates.GetDifferenceRequest):
            return self.farq(req)
        if isinstance(req, functions.messages.GetMessagesRequest):
            bor = [i for i in req.id if i in self.x]
            self.olish.append((len(req.id), len(bor)))
            return pytypes.SimpleNamespace(messages=[self.xabar(i) if i in self.x else types.MessageEmpty(id=i, peer_id=None) for i in req.id],
                                           chats=[], users=self.odamlar(bor))
        raise AssertionError("kutilmagan so'rov: %r" % req)

    def farq(self, req):
        assert req.qts == 77, "qts navbati surilmasligi kerak"
        if self.flood:
            s, self.flood = self.flood, 0
            self.farqlar.append((req.pts, req.pts_limit, "flood"))
            raise errors.FloodWaitError(request=req, capture=s)
        if self.xato:
            self.xato -= 1
            self.farqlar.append((req.pts, req.pts_limit, "xato"))
            raise errors.RPCError(request=req, message="PERSISTENT_TIMESTAMP_INVALID", code=400)
        if req.pts < self.eng_eski or self.pts - req.pts > (req.pts_total_limit or 1000000):
            self.farqlar.append((req.pts, req.pts_limit, "uzoq"))
            return types.updates.DifferenceTooLong(pts=self.pts)
        a = req.pts - 1
        b = min(len(self.hod), a + (max(1, req.pts_limit // 2) if req.pts_limit else self.r.randint(88, 100)))
        q = self.hod[a:b]
        ids = [i for t, i, _ in q if t == "yangi" and i in self.x]
        self.farqlar.append((req.pts, req.pts_limit, len(ids)))
        if self.kuzatuv:
            self.kuzatuv(req)
        yan = [types.UpdateDeleteMessages(messages=[i], pts=a + 1 + k, pts_count=1) if t == "ochir"
               else types.UpdateEditMessage(message=self.xabar(i, m), pts=a + 1 + k, pts_count=1)
               for k, (t, i, m) in enumerate(q) if t in ("ochir", "tahrir")]
        st = types.updates.State(pts=b + 1, qts=77, date=datetime.datetime.now(UTC), seq=1, unread_count=0)
        if not q:
            return types.updates.DifferenceEmpty(date=datetime.datetime.now(UTC), seq=1)
        j = dict(new_messages=[self.xabar(i) for i in ids], new_encrypted_messages=[], other_updates=yan, chats=[], users=self.odamlar(ids))
        return types.updates.Difference(state=st, **j) if b >= len(self.hod) else types.updates.DifferenceSlice(intermediate_state=st, **j)


def yangi_bot(papka, s):
    b = tg.Bot(papka, BOT, (1, "x"))
    if b.baza is None:
        b._baza_och()
    b.client = s
    return b


async def yurgiz(b):
    await b._boshla()
    b.holat = "tayyor"
    b._vaz = [asyncio.ensure_future(b._qorovul("dum", b._dum_vaz)), asyncio.ensure_future(b._qorovul("skan", b._skan_vaz))]


async def toxtat(b):
    v, b._vaz = b._vaz, []
    for x in v:
        x.cancel()
    await asyncio.gather(*v, return_exceptions=True)
    b.baza.yop()
    b.oq.close()


def baza(b, a=1, z=1 << 60):
    return {r[0]: (r[1], r[2]) for r in b.baza.c.execute("SELECT id, text, deleted FROM messages WHERE id BETWEEN ? AND ?", (a, z))}


def tengmi(b, s, a=1, z=1 << 60):
    """Bazadagi o'chirilmagan xabarlar serverdagi bilan bir xilmi (matni ham)."""
    q = {i: m for i, (m, d) in baza(b, a, z).items() if not d}
    h = {i: m for i, (m, _) in s.x.items() if a <= i <= z}
    farqi = [(i, q.get(i), h.get(i)) for i in sorted(set(q) | set(h)) if q.get(i) != h.get(i)]
    return not farqi, farqi[:4]


def dlg(b):
    """Suhbatlar hisobi xabarlarga mosmi."""
    return b.baza.c.execute("SELECT COUNT(*) FROM dialogs d WHERE n<>(SELECT COUNT(*) FROM messages m WHERE m.peer=d.peer) "
                            "OR last_id<>(SELECT MAX(id) FROM messages m WHERE m.peer=d.peer)").fetchone()[0] == 0


def papka(nom):
    p = os.path.join(PAPKA, nom)
    shutil.rmtree(p, ignore_errors=True)
    os.makedirs(p)
    return p


async def birinchi():
    """Yangi bot: hammasi tezkor usulda, to'liq va limitga tegmasdan o'qiladi."""
    s = Server(1)
    s.yoz(900)
    b = yangi_bot(papka("a"), s)
    await yurgiz(b)
    holatlar = []
    ok = await kut(lambda: (holatlar.append(b.skan()) or b.skan()["tugadi"]), 20)
    t = tengmi(b, s)
    belgi("yangi bot: hamma xabar o'qildi va serverdagi bilan bir xil", ok and t[0] and dlg(b), "%d xabar, %d farq so'rovi %s" % (len(s.x), len(s.farqlar), t[1]))
    belgi("so'rov ≈100 xabardan: eski usuldagidan bir necha barobar kam", len(s.farqlar) <= s.pts / 88 + 6, "%d so'rov, %d hodisa" % (len(s.farqlar), s.pts))
    belgi("getMessages faqat bo'sh raqamlarni so'radi — jonli bot bilan umumiy limit sarflanmadi", sum(x[1] for x in s.olish) == 0 and s.olish,
          "%d so'rov, ulardan bor xabar %d" % (len(s.olish), sum(x[1] for x in s.olish)))
    q = [h["qoldi"] for h in holatlar]
    belgi("qolgani faqat kamayadi, sana va tezlik aytiladi", all(x >= y for x, y in zip(q, q[1:])) and any(h["sana"] for h in holatlar) and holatlar[0]["tez"]
          and all(0 <= h["qoldi"] <= h["jami"] for h in holatlar if h["hol"] == "oqilmoqda"), "%s … %s" % (q[:3], q[-3:]))
    belgi("holat saqlandi: pts va nuqta", b.baza.meta_int("pts") == s.pts and json.loads(b.baza.meta("langar"))[0] == [s.pts, max(s.x)], "%s %s" % (b.baza.meta("pts"), b.baza.meta("langar")))

    # ilova yopiq turganda: yangi xabarlar, eski xabarlarning tahriri va o'chirilishi
    await toxtat(b)
    s.tahrir(10, "yopiqda-1")
    s.yoz(260)
    s.tahrir(10, "yopiqda-2")
    s.ochir(12)
    s.ochir(905)
    n = len(s.farqlar)
    b = yangi_bot(os.path.join(PAPKA, "a"), s)
    b.pauza = True                      # pauza yopiq turgan davrga tegishli emas
    await yurgiz(b)
    h = b.skan()
    ok = await kut(lambda: b.skan()["tugadi"] and not b._voqea, 20)
    t = tengmi(b, s)
    belgi("yopiq turgan davr: yangi, tahrir va o'chirishlar bilan tiklandi (pauza bo'lsa ham)", ok and t[0] and dlg(b) and h["bosqich"] == "yangi" and h["hol"] == "oqilmoqda",
          "%d so'rov, %s %s" % (len(s.farqlar) - n, h["bosqich"], t[1]))
    q = baza(b, 1, 20)
    belgi("ikki marta tahrirlangani — oxirgi matni bilan, o'chirilgani — matni saqlanib, belgi bilan", q[10] == ("yopiqda-2", 0) and q[12][1] == 1 and q[12][0], "%s %s" % (q[10], q[12]))

    # jonli hodisalar: pts suriladi, keyingi ochilishda faqat undan keyingisi so'raladi
    i = s.yoz()
    ev = pytypes.SimpleNamespace(message=s.xabar(i), _entities={u.id: u for u in s.odamlar([i])}, original_update=pytypes.SimpleNamespace(pts=s.pts))
    await b._h_yangi(ev)
    await kut(lambda: b.yuqori == i, 5)
    belgi("jonli xabar pts ni suradi", b.pts == s.pts and b._langar_tepa == [s.pts, i], "%s %s" % (b.pts, b._langar_tepa))
    await toxtat(b)
    n = len(s.farqlar)
    b = yangi_bot(os.path.join(PAPKA, "a"), s)
    await yurgiz(b)
    await asyncio.sleep(0.1)
    belgi("hech narsa o'zgarmagan bo'lsa ortiqcha so'rov ketmaydi", len(s.farqlar) - n == 1 and b.skan()["tugadi"], "%d" % (len(s.farqlar) - n))
    await toxtat(b)


async def katta():
    """Katta bot: chegara, «yana», pauza, yarmida yopish, oraliq nuqtasini topish."""
    tg.CHUQURLIK, tg.YANA = 1500, 1000
    s = Server(2)
    s.yoz(9000)
    b = yangi_bot(papka("b"), s)
    await yurgiz(b)
    ok = await kut(lambda: b.skan()["hol"] == "chegara", 20)
    h = b.skan()
    belgi("katta bot: faqat chegaragacha o'qildi", ok and b.chegara == max(s.x) - 1500 and tengmi(b, s, b.chegara + 1)[0] and b.ish == [[1, b.chegara]],
          "chegara %d, ish %s" % (b.chegara, b.ish))
    belgi("qolgani uchun vaqt aytiladi", h["eski"] == b.chegara and 0 < h["eski_s"] < 3600 and h["qoldi"] == 0, "%s" % {k: h[k] for k in ("eski", "eski_s", "qoldi", "jami")})
    b.skan_amal("yana", 2000)
    c1 = b.chegara
    await kut(lambda: b.ish[-1][1] < c1 + 1300, 10)
    b.skan_amal("pauza")
    await asyncio.sleep(0.05)
    n, m = len(s.farqlar), len(s.olish)
    await asyncio.sleep(0.4)
    belgi("pauza: so'rov ketmaydi", len(s.farqlar) == n and len(s.olish) - m <= 1 and b.skan()["hol"] == "pauza", "%d %d" % (len(s.farqlar) - n, len(s.olish) - m))
    s.yoz(150)                          # pauzada, ustiga ilova ham yopiq
    await toxtat(b)
    b = yangi_bot(os.path.join(PAPKA, "b"), s)
    await yurgiz(b)
    ok = await kut(lambda: b.skan()["hol"] == "pauza", 10)
    belgi("pauzada ochilsa: yopiq davr o'qiladi, eskisi kutib turadi", ok and len(b.ish) == 1 and tengmi(b, s, b.ish[-1][1] + 1)[0], "ish %s" % b.ish)
    n = len(s.farqlar)
    b.skan_amal("davom")
    ok = await kut(lambda: b.skan()["hol"] == "chegara", 20)
    zond = [x for x in s.farqlar[n:] if x[1]]
    belgi("davom: qolgan joyidan (nuqta saqlangan, qidirilmaydi)", ok and tengmi(b, s, c1 + 1)[0] and b.chegara == c1 and len(zond) <= 1, "%d zond" % len(zond))
    # eski bazadan ko'chish: nuqtalar yo'q, oraliq o'rtada
    await toxtat(b)
    b = yangi_bot(os.path.join(PAPKA, "b"), s)
    b.baza.c.execute("DELETE FROM meta WHERE k IN ('pts','langar')")
    b.baza.c.execute("DELETE FROM messages WHERE id<=4000")
    b.baza.meta_yoz(ish="[[1, 4000]]", chegara=0)
    b.baza.c.commit()
    await b.toxta()
    b = yangi_bot(os.path.join(PAPKA, "b"), s)
    n = len(s.farqlar)
    await yurgiz(b)
    ok = await kut(lambda: b.skan()["tugadi"], 30)
    zond = [x for x in s.farqlar[n:] if x[1]]
    t = tengmi(b, s, 1, 4000)
    belgi("eski baza (nuqtasiz): kerakli joy bir necha so'rovda topildi, oxirigacha o'qildi", ok and t[0] and 1 <= len(zond) <= 12, "%d zond, jami %d so'rov %s" % (len(zond), len(s.farqlar) - n, t[1]))
    await toxtat(b)


async def chegarada():
    """Telegram juda eskisini bermasa — u yog'i eski usulda; FLOOD, xato va uzilish."""
    tg.CHUQURLIK, tg.YANA = 20000, 1000
    s = Server(3)
    s.yoz(1100)
    s.eng_eski = 700
    b = yangi_bot(papka("c"), s)
    await yurgiz(b)
    ok = await kut(lambda: b.skan()["tugadi"], 40)
    t = tengmi(b, s)
    olindi = sum(x[1] for x in s.olish)
    belgi("tarix yetmagan joyi eski usulda, kichik bo'laklarda o'qildi", ok and t[0] and dlg(b) and 200 < olindi < 700 and b._farq_yetmas, "getMessages bergani %d, chegara id %s %s" % (olindi, b._farq_yetmas, t[1]))
    belgi("yetmaydigan joy qayta-qayta so'ralmadi", sum(1 for x in s.farqlar if x[2] == "uzoq") <= 14, "%d" % sum(1 for x in s.farqlar if x[2] == "uzoq"))
    await toxtat(b)

    s = Server(4)
    s.yoz(700)
    s.flood = 0
    b = yangi_bot(papka("d"), s)
    await b._boshla()
    b.holat = "tayyor"
    s.flood = 1
    b._vaz = [asyncio.ensure_future(b._qorovul("skan", b._skan_vaz))]
    await kut(lambda: b.son["flood"] == 1, 5)
    n, t0 = len(s.farqlar), time.monotonic()
    h = b.skan()
    await kut(lambda: len(s.farqlar) > n, 5)
    dt = time.monotonic() - t0
    ok = await kut(lambda: b.skan()["tugadi"], 20)
    belgi("FLOOD: to'liq kutildi, so'rovlar siyraklashdi, keyin oxiriga yetdi", ok and dt >= 0.9 and h["tin"] > 0 and b._farq_ora == farq.FARQ_ORALIQ * 2 and tengmi(b, s)[0], "%.2f s, tin %s" % (dt, h["tin"]))
    await toxtat(b)

    # --- disk band: baza yozuvlari asosiy faylga ko'chirilyapti (baza.py: Yozuvchi) — tez o'qish tugashini kutadi
    s = Server(41)
    s.yoz(900)
    b = yangi_bot(papka("d2"), s)
    await b._boshla()
    b.holat = "tayyor"
    farq.DISK_AYT, asl = 0.05, farq.DISK_AYT
    b._vaz = [asyncio.ensure_future(b._qorovul("skan", b._skan_vaz))]
    await kut(lambda: len(s.farqlar) >= 2, 5)
    b.baza.c.kochmoqda = time.monotonic()
    await asyncio.sleep(0.12)                           # yo'ldagi so'rov tugasin
    n, m, h = len(s.farqlar), b.son["xabar"], b.skan()
    await asyncio.sleep(0.5)
    tek = len(s.farqlar) == n and b.son["xabar"] == m and b.skan()["disk"]
    b.baza.c.kochmoqda = 0.0
    ochiq = b.skan()["disk"]
    ok = await kut(lambda: b.skan()["tugadi"], 20)
    belgi("disk band bo'lsa so'rov ketmaydi va oynada aytiladi, bo'shasa o'zi oxirigacha o'qiydi", tek and not ochiq and ok and not b._disk and h["hol"] == "oqilmoqda" and tengmi(b, s)[0], "%s %s %s %s" % (tek, ochiq, ok, h))
    farq.DISK_AYT = asl
    await toxtat(b)

    s = Server(5)
    s.yoz(400)
    b = yangi_bot(papka("e"), s)
    await b._boshla()
    b.holat = "tayyor"
    s.xato = 3
    b._vaz = [asyncio.ensure_future(b._qorovul("skan", b._skan_vaz))]
    farq_uxla = farq.asyncio.sleep
    ok = await kut(lambda: b.skan()["tugadi"], 30)
    belgi("Telegram so'rovni 3 marta rad etsa — eski usulga o'tadi va baribir oxirigacha o'qiydi", ok and b._farq_yoq and tengmi(b, s)[0], "getMessages %d so'rov" % len(s.olish))
    await toxtat(b)

    # aloqa uzilib qoldi: xato bermay kutadi va davom etadi
    s = Server(6)
    s.yoz(800)
    b = yangi_bot(papka("f"), s)
    tg.ALOQA_TIN = 0.05
    await yurgiz(b)
    await kut(lambda: len(s.farqlar) > 4, 5)
    s.ulangan = False
    ok = await kut(lambda: b.skan()["tugadi"], 20)
    belgi("aloqa uzilsa qayta ulanib davom etadi", ok and tengmi(b, s)[0] and b.aloqa, "")
    await toxtat(b)


async def jonli_tahrir():
    """Yopiq davr o'qilayotgan paytda jonli kelgan tahrir eskirog'i bilan almashib qolmaydi."""
    s = Server(7)
    s.yoz(300)
    b = yangi_bot(papka("g"), s)
    await yurgiz(b)
    await kut(lambda: b.skan()["tugadi"], 10)
    await toxtat(b)
    s.yoz(150)
    s.tahrir(20, "yopiqda")
    s.yoz(150)
    b = yangi_bot(os.path.join(PAPKA, "g"), s)
    bir = []

    def jonli(req):                     # birinchi farq javobidan keyin, tahrir hali o'qilmasidan — jonli tahrir keladi
        if b._voqea and not bir:
            bir.append(1)
            s.tahrir(20, "jonli")
            ev = pytypes.SimpleNamespace(message=s.xabar(20), _entities={}, original_update=pytypes.SimpleNamespace(pts=s.pts))
            asyncio.ensure_future(b._h_tahrir(ev))
    s.kuzatuv = jonli
    await yurgiz(b)
    ok = await kut(lambda: b.skan()["tugadi"] and not b._voqea, 10)
    belgi("jonli tahrir ustidan yopiq davrdagi eski tahrir yozilmadi", ok and bir and baza(b, 20, 20)[20] == ("jonli", 0) and b.pts == s.pts and tengmi(b, s)[0], "%s" % (baza(b, 20, 20),))
    await toxtat(b)


async def main():
    shutil.rmtree(PAPKA, ignore_errors=True)
    os.makedirs(PAPKA)
    qism = {"birinchi": birinchi, "katta": katta, "chegarada": chegarada, "jonli": jonli_tahrir}
    for nom, fn in qism.items():
        if len(sys.argv) < 3 or nom in sys.argv[2:]:
            await fn()
    print("NATIJA: %d/%d" % (sum(OK), len(OK)))


if __name__ == "__main__":
    asyncio.run(main())
