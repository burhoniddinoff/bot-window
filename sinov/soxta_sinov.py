# -*- coding: utf-8 -*-
"""Bot oynasining o'qish mantig'ini SOXTA Telegram bilan sinaydi (tarmoqqa chiqmaydi).
Soxta server Telegram'ning o'lchangan cheklovini taqlid qiladi: «qarz chelagi» — sig'imi 280 ta
xabar, sekundiga R ta to'ladi; manfiyga tushsa hamma so'rovga FLOOD qaytaradi.
Vaqt 50 marta tezlashtirilgan (TEZLIK 2 -> 100 xabar/s, chelak 6,7 -> 335 xabar/s).
Ishlatish: python soxta_sinov.py <bo'sh sinov papkasi>"""
import asyncio
import datetime
import os
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import shutil
import sys
import time
import types as pytypes

sys.path.insert(0, _LOYIHA)
import tg  # noqa: E402
from telethon import errors, functions, types  # noqa: E402

K = 50.0                                # vaqt tezlashtirish koeffitsienti
tg.TEZLIK = 2.0 * K
tg.ORALIQ = 0.25 / K
tg.TIN = 2.0
tg.FLOOD_QOSH = 0.2
tg.DUM_KUT = 1.0
tg.CHUQURLIK = 1000
tg.YANA = 500

PAPKA = sys.argv[1]
BOT = 1000000001
OK = []


def belgi(nom, shart, izoh=""):
    OK.append(bool(shart))
    print("%s  %s %s" % ("OK  " if shart else "XATO", nom, izoh), flush=True)


class Soxta:
    """Soxta Telegram: id -> xabar; qarz chelagi bilan."""
    SIGIM, R = 280.0, 6.7 * K

    def __init__(self, tepa):
        self.tepa = tepa
        self.yoq = {i for i in range(1, tepa + 1) if i % 20 == 7}      # 5% id bo'sh (o'chirilgan)
        self.chelak, self.t = self.SIGIM, time.monotonic()
        self.eng_kam = self.SIGIM
        self.jurnal = []            # (vaqt, id lar soni, bor xabarlar, flood)
        self.band = 0
        self.parallel = 0
        self.majbur_flood = 0

    def hozir(self):
        h = time.monotonic()
        self.chelak = min(self.SIGIM, self.chelak + (h - self.t) * self.R)
        self.t = h

    def xabar(self, i):
        uid = 5000 + i % 37
        return types.Message(id=i, peer_id=types.PeerUser(uid), out=bool(i % 3 == 0),
                             date=datetime.datetime.fromtimestamp(1700000000 + i * 60, datetime.timezone.utc),
                             message="xabar %d" % i)

    @staticmethod
    def odam(uid):
        return types.User(id=uid, access_hash=uid * 7, first_name="Odam%d" % uid)

    def is_connected(self):
        return True

    async def disconnect(self):
        pass

    async def __call__(self, req):
        self.band += 1
        self.parallel = max(self.parallel, self.band)
        try:
            await asyncio.sleep(0.004)                      # tarmoq kechikishi
            if isinstance(req, functions.updates.GetStateRequest):
                return pytypes.SimpleNamespace(pts=self.tepa + 5, qts=0, date=datetime.datetime.now(datetime.timezone.utc))
            if isinstance(req, functions.updates.GetDifferenceRequest):
                ids = [i for i in range(max(1, self.tepa - 50), self.tepa + 1) if i not in self.yoq]
                return pytypes.SimpleNamespace(new_messages=[self.xabar(i) for i in ids],
                                               users=[self.odam(u) for u in {5000 + i % 37 for i in ids}], chats=[])
            if isinstance(req, functions.messages.GetMessagesRequest):
                self.hozir()
                if self.majbur_flood:
                    s, self.majbur_flood = self.majbur_flood, 0
                    self.jurnal.append((time.monotonic(), len(req.id), 0, True))
                    raise errors.FloodWaitError(request=req, capture=s)
                if self.chelak < 0:
                    self.jurnal.append((time.monotonic(), len(req.id), 0, True))
                    raise errors.FloodWaitError(request=req, capture=int(-self.chelak / self.R) + 1)
                bor = [i for i in req.id if 1 <= i <= self.tepa and i not in self.yoq]
                self.chelak -= len(bor)
                self.eng_kam = min(self.eng_kam, self.chelak)
                self.jurnal.append((time.monotonic(), len(req.id), len(bor), False))
                return pytypes.SimpleNamespace(
                    messages=[self.xabar(i) if i in set(bor) else types.MessageEmpty(id=i, peer_id=None) for i in req.id],
                    chats=[], users=[self.odam(u) for u in {5000 + i % 37 for i in bor}])
            raise AssertionError("kutilmagan so'rov: %r" % req)
        finally:
            self.band -= 1


def sorovlar(s, n0):
    """n0 dan keyingi so'rovlar. Tepani vaqti-vaqti bilan tekshirish (50 id) hisobga kirmaydi: u sinovga istalgan paytda to'g'ri kelishi mumkin."""
    return [x for x in s.jurnal[n0:] if x[1] != 50]


def hodisa(m, odamlar=()):
    return pytypes.SimpleNamespace(message=m, _entities={u.id: u for u in odamlar})


async def kut(shart, s=30.0, qadam=0.02):
    t = time.monotonic()
    while time.monotonic() - t < s:
        if shart():
            return True
        await asyncio.sleep(qadam)
    return False


def bazada(b, a, z):
    return {r[0] for r in b.baza.c.execute("SELECT id FROM messages WHERE id BETWEEN ? AND ?", (a, z))}


async def main():
    shutil.rmtree(PAPKA, ignore_errors=True)
    os.makedirs(PAPKA)
    b = tg.Bot(PAPKA, BOT, (1, "x"))
    b._baza_och()
    s = Soxta(20000)
    b.client = s

    # 1) birinchi ulanish: katta botda faqat oxirgi CHUQURLIK id o'qiladi
    await b._boshla()
    b.holat = "tayyor"
    belgi("katta bot: chegara = tepa - CHUQURLIK", b.chegara == 19000 and b.ish == [[1, 20000]], "chegara %d" % b.chegara)
    belgi("getDifference xabarlari so'rovsiz yozildi", len(bazada(b, 19950, 20000)) == len([i for i in range(19950, 20001) if i not in s.yoq]),
          "%d ta" % len(bazada(b, 19950, 20000)))
    t0 = time.monotonic()
    vaz = [asyncio.ensure_future(b._qorovul("dum", b._dum_vaz)), asyncio.ensure_future(b._qorovul("skan", b._skan_vaz))]
    b._vaz = vaz
    b._dum_soral()
    tugadi = await kut(lambda: b.skan()["hol"] == "chegara", 40)
    dt = time.monotonic() - t0
    j = [x for x in s.jurnal]
    xab = sum(x[2] for x in j)
    kerak = {i for i in range(19001, 20001) if i not in s.yoq}
    belgi("doiradagi hamma xabar o'qildi, holat «chegara»", tugadi and bazada(b, 19001, 20000) == kerak,
          "%.1f s, %d so'rov, %d xabar, eski %d" % (dt, len(j), xab, b.skan()["eski"]))
    belgi("FLOOD bo'lmadi", not any(x[3] for x in j) and b.son["flood"] == 0)
    belgi("so'rovlar bittalab (parallel emas)", s.parallel == 1, "eng ko'p parallel %d" % s.parallel)
    tejam = [x for x in j if x[1] > 1]
    belgi("tejamkor bo'lak <= %d id (tepani tekshirish %d)" % (tg.SKAN_BOLAK, tg.DUM_BOLAK),
          max(x[1] for x in j) <= max(tg.SKAN_BOLAK, tg.DUM_BOLAK), "eng katta %d" % max(x[1] for x in j))
    # chelakdagi boshlang'ich zaxiradan (CHELAK) keyingi o'rtacha tezlik TEZLIK dan oshmasin
    tezlik = (xab - tg.CHELAK) / max(dt, 0.01)
    belgi("o'rtacha tezlik <= TEZLIK (+10%%)", tezlik <= tg.TEZLIK * 1.10, "%.0f xabar/s (ruxsat %.0f); haqiqiy vaqtda %.2f" % (tezlik, tg.TEZLIK, tezlik / K))
    belgi("server chelagi doim musbat qoldi (jonli botga joy)", s.eng_kam > 100, "eng kami %.0f, hozir %.0f / %.0f" % (s.eng_kam, s.chelak, s.SIGIM))
    belgi("chegaradan pasti o'qilmadi", not bazada(b, 1, 19000) and b.ish == [[1, 19000]], "%s" % b.ish)

    # 2) «yana»: YANA ta id qo'shiladi; pauza paytida so'rov ketmaydi
    b.skan_amal("yana")
    belgi("yana: chegara YANA ga pasaydi", b.chegara == 18500 and b.skan()["hol"] == "oqilmoqda", "chegara %d" % b.chegara)
    await kut(lambda: b.ish and b.ish[-1][1] < 18900, 20)
    b.skan_amal("pauza")
    await asyncio.sleep(0.05)                 # yo'ldagi (allaqachon yuborilgan) so'rov tugasin
    n0, ish0 = len(s.jurnal), [list(x) for x in b.ish]
    await asyncio.sleep(0.8)
    keyin = [x for x in s.jurnal[n0:] if x[2]]          # tepani tekshirish (bo'sh javob) hisobga kirmaydi
    belgi("pauza: o'qish so'rovi ketmadi", not keyin and b.ish == ish0 and b.skan()["hol"] == "pauza",
          "ish %s, bazada pauza=%s, keyingi %s" % (b.ish, b.baza.meta("pauza"), keyin))
    b.skan_amal("davom")
    belgi("davom: oxirigacha o'qildi", await kut(lambda: b.skan()["hol"] == "chegara", 30)
          and bazada(b, 18501, 20000) == {i for i in range(18501, 20001) if i not in s.yoq}, "ish %s" % b.ish)

    # 3) yangilanishdan kelgan xabar: so'rovsiz yoziladi
    n0, m0 = len(s.jurnal), dict(b.son)
    for i in (20001, 20002, 20003):
        s.tepa = i
        m = s.xabar(i)
        await b._h_yangi(hodisa(m, [s.odam(m.peer_id.user_id)]))
    ok = await kut(lambda: b.yuqori == 20003, 5)
    belgi("yangilanish: 3 xabar so'rovsiz yozildi, yuqori surildi", ok and bazada(b, 20001, 20003) == {20001, 20002, 20003}
          and not sorovlar(s, n0), "so'rovlar %d -> %d, hodisa %d" % (n0, len(s.jurnal), b.son["hodisa"] - m0["hodisa"]))

    # 4) egasi noma'lum xabar (qisqa yangilanish): bitta so'rov
    s.tepa = 20004
    m = types.Message(id=20004, peer_id=types.PeerUser(999001), out=False, date=datetime.datetime.now(datetime.timezone.utc), message="kim bu")
    n0 = len(s.jurnal)
    await b._h_yangi(hodisa(m))
    await kut(lambda: sorovlar(s, n0), 5)
    await asyncio.sleep(0.1)
    belgi("egasi noma'lum xabar: bitta 1 id li so'rov", [x[1] for x in sorovlar(s, n0)] == [1],
          "%s" % (s.jurnal[n0:],))

    # 5) kichik bo'shliq: tushib qolgan id lar bitta muhim so'rovda
    s.tepa = 20012
    n0, mu0 = len(s.jurnal), b.son["muhim"]
    m = s.xabar(20012)
    await b._h_yangi(hodisa(m, [s.odam(m.peer_id.user_id)]))
    await kut(lambda: b.yuqori == 20012, 5)
    yangi = sorovlar(s, n0)
    belgi("kichik bo'shliq: 7 id bitta so'rovda", len(yangi) == 1 and yangi[0][1] == 7 and b.son["muhim"] == mu0 + 1
          and bazada(b, 20005, 20012) == {i for i in range(20005, 20013) if i not in s.yoq}, "%s" % (yangi,))

    # 6) katta bo'shliq: tejamkor navbatga tushadi (muhim so'rov emas)
    s.tepa = 20400
    n0 = len(s.jurnal)
    m = s.xabar(20400)
    await b._h_yangi(hodisa(m, [s.odam(m.peer_id.user_id)]))
    ok = await kut(lambda: b.yuqori == 20400 and b.skan()["hol"] == "chegara", 20)
    yangi = [x for x in s.jurnal[n0:] if x[2]]          # xabar qaytargan so'rovlar
    belgi("katta bo'shliq: tejamkor navbatda, kichik bo'laklarda o'qildi", ok and max(x[1] for x in yangi) <= tg.SKAN_BOLAK
          and bazada(b, 20013, 20400) == {i for i in range(20013, 20401) if i not in s.yoq},
          "%d so'rov, eng katta %d id" % (len(yangi), max(x[1] for x in yangi)))

    # 7) ustuvorlik: o'qish ketayotganda muhim so'rov kutib qolmaydi
    b.skan_amal("yana")                        # yana 500 id — o'qish boshlanadi
    await kut(lambda: b._chelak < 5, 10)       # chelak bo'shab, tejamkor navbat kutishga o'tsin
    t1 = time.monotonic()
    await asyncio.gather(*[b._sorov(functions.messages.GetMessagesRequest(id=[i]), True) for i in (19990, 19991, 19992, 19993)])
    dt = time.monotonic() - t1
    belgi("muhim so'rovlar chelakni kutmadi", dt < 0.5, "4 ta so'rov %.3f s" % dt)

    # 8) FLOOD: to'liq kutiladi, o'qish TIN ga to'xtaydi, tezlik ikki baravar kamayadi
    await kut(lambda: b._chelak >= 1, 10)
    tz0 = b.tezlik_chek
    s.majbur_flood = 1
    await kut(lambda: b.son["flood"] == 1, 10)
    tf = time.monotonic()
    n0 = len(s.jurnal)
    sk = b.skan()
    belgi("FLOOD: tezlik ikki baravar pasaydi, «tin» yoqildi", b.tezlik_chek == tz0 / 2 and sk["tin"] > 0, "tezlik %.0f -> %.0f, tin %s s, kutish %s s" % (tz0, b.tezlik_chek, sk["tin"], sk["kutish"]))
    await asyncio.sleep(1.0)
    belgi("FLOOD kutilayotganda hech qanday so'rov ketmadi", len(s.jurnal) == n0, "%d" % (len(s.jurnal) - n0))
    # FLOOD kutishi (1,2 s) tugagach muhim so'rov o'tadi, tejamkori esa TIN (2 s) ni kutadi
    await b._sorov(functions.messages.GetMessagesRequest(id=[19995]), True)
    t_muhim = time.monotonic() - tf
    await kut(lambda: any(x[1] > 1 and x[2] for x in s.jurnal[n0:]), 10)      # birinchi o'qish bo'lagi
    t_tejam = time.monotonic() - tf
    belgi("FLOOD dan keyin: muhim %.2f s da, tejamkor TIN (%.1f s) dan keyin" % (t_muhim, tg.TIN),
          1.15 <= t_muhim < 1.9 and t_tejam >= tg.TIN - 0.05, "tejamkor %.2f s da" % t_tejam)
    b.skan_amal("pauza")

    # 9) qayta ochish: yopiq turgan paytdagi xabarlar bo'shliq bo'lib tejamkor navbatga tushadi
    for v in vaz:
        v.cancel()
    await asyncio.gather(*vaz, return_exceptions=True)
    ish0, ch0 = [list(x) for x in b.ish], b.chegara
    b.baza.yop()
    b.oq.close()
    b2 = tg.Bot(PAPKA, BOT, (1, "x"))
    s.tepa = 20700
    b2.client = s
    belgi("qayta ochilganda holat saqlangan", b2.ish == ish0 and b2.chegara == ch0 and b2.pauza and b2.yuqori == 20400,
          "ish %s, chegara %d, pauza %s" % (b2.ish, b2.chegara, b2.pauza))
    await b2._boshla()
    belgi("yopiq paytdagi xabarlar navbat boshiga qo'shildi", b2.ish[0] == [20401, 20700] and b2.yuqori == 20700 and b2.chegara == ch0,
          "ish %s" % b2.ish)
    b2.baza.yop()
    b2.oq.close()

    # 10) kichik bot: chegara qo'yilmaydi, hammasi o'qiladi
    P2 = PAPKA + "_kichik"
    shutil.rmtree(P2, ignore_errors=True)
    os.makedirs(P2)
    b3 = tg.Bot(P2, BOT, (1, "x"))
    b3._baza_och()
    s3 = Soxta(900)
    b3.client = s3
    await b3._boshla()
    b3.holat = "tayyor"
    v3 = [asyncio.ensure_future(b3._qorovul("dum", b3._dum_vaz)), asyncio.ensure_future(b3._qorovul("skan", b3._skan_vaz))]
    b3._dum_soral()
    ok = await kut(lambda: b3.skan()["tugadi"], 40)
    belgi("kichik bot: chegarasiz, hammasi o'qildi", ok and b3.chegara == 0 and bazada(b3, 1, 900) == {i for i in range(1, 901) if i not in s3.yoq}
          and b3.son["flood"] == 0, "%s" % {k: v for k, v in b3.skan().items() if k in ("hol", "qoldi", "eski", "son")})
    # 11) eski baza (chegara yozilmagan, o'qish yarmida): ko'chishda chegara qo'yiladi
    for v in v3:
        v.cancel()
    await asyncio.gather(*v3, return_exceptions=True)
    b3.baza.c.execute("DELETE FROM meta WHERE k IN ('chegara','pauza')")
    b3.baza.meta_yoz(ish="[[1, 15000]]", yuqori=20000)
    b3.baza.c.commit()
    b3.baza.yop()
    b3.oq.close()
    b4 = tg.Bot(P2, BOT, (1, "x"))
    s4 = Soxta(20100)
    b4.client = s4
    await b4._boshla()
    belgi("eski baza: chegara tepa - CHUQURLIK bo'ldi, eski oraliq kutadi", b4.chegara == 19100 and b4.ish == [[20001, 20100], [1, 15000]]
          and b4.skan()["hol"] == "oqilmoqda" and b4.skan()["qoldi"] == 100 and b4.skan()["eski"] == 15000,
          "chegara %d, ish %s, %s" % (b4.chegara, b4.ish, b4.skan()["hol"]))
    b4.baza.yop()
    b4.oq.close()
    print("NATIJA: %d/%d" % (sum(OK), len(OK)))


if __name__ == "__main__":      # ulanish_sinov.py shu fayldagi soxta Telegram'ni oladi
    asyncio.run(main())
