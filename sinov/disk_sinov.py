# -*- coding: utf-8 -*-
"""Disk band paytda ilova qotmasligini sinaydi (30.12.2026): baza yozuvlarini asosiy faylga ko'chirish alohida oqimda ketadi (baza.py: Yozuvchi),
Telethon sessiyasi esa diskni kutmay saqlanadi (tg.py: _Sessiya). Tarmoqqa chiqmaydi. Ishlatish: python disk_sinov.py <bo'sh sinov papkasi> [--qism oqim|holat|zarba|sessiya|bot]
KOCHIR_ESKI=1 bilan ko'chirish avvalgidek asosiy oqimda qilinadi — shunda sinov XATO berishi kerak (xatoni ushlashining isboti)."""
import asyncio
import datetime
import logging
import os
import re
import sqlite3
import sys
import threading
import time

_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
sys.path.insert(0, _LOYIHA)
from telethon import types  # noqa: E402
from telethon.sessions import SQLiteSession  # noqa: E402

import baza as B  # noqa: E402
import tg  # noqa: E402

PAPKA, BOT = os.path.abspath(sys.argv[1]), 1000000001
QISMLAR = ("oqim", "holat", "zarba", "sessiya", "bot")
ESKI, OK = bool(os.environ.get("KOCHIR_ESKI")), []
asl_kochir = B.kochir
BOSH = dict.fromkeys(re.findall(r":(\w+)", B._X_INS))      # xabarning hamma maydoni, bo'sh


def belgi(nom, shart, izoh=""):
    OK.append(bool(shart))
    print(("OK   " if shart else "XATO ") + nom + ("  — " + izoh if izoh and not shart else ""), flush=True)


def yol(nom):
    p = os.path.join(PAPKA, nom)
    os.makedirs(p, exist_ok=True)
    return os.path.join(p, "%d.db" % BOT)


def yoz(b, a, n, uzun=700):
    """n ta xabar bitta tranzaksiyada (har biri ≈1 KB). Qaytaradi: commit qancha to'xtatgani."""
    b.xabar_yoz([dict(BOSH, id=i, peer=5000 + i % 40, out=i % 2, date=1700000000 + i, text="x%d " % i + "matn " * (uzun // 5)) for i in range(a, a + n)])
    t = time.perf_counter()
    b.c.commit()
    return time.perf_counter() - t


def butun(y, n):
    c = sqlite3.connect(y)
    r = c.execute("PRAGMA integrity_check").fetchone()[0], c.execute("SELECT COUNT(*), COALESCE(SUM(id), 0) FROM messages").fetchone()
    c.close()
    return r == ("ok", (n, n * (n + 1) // 2)), r


class Sekin:
    """B.kochir o'rnida: band diskka o'xshab har ko'chirish `s` soniya cho'ziladi; qanday boshlangani yozib boriladi."""
    def __init__(self, s):
        self.s, self.ish, self.hozir, self.kop = s, [], 0, 0

    def __call__(self, y):
        self.hozir += 1
        self.kop = max(self.kop, self.hozir)
        self.ish.append((threading.current_thread() is threading.main_thread(),) + B.wal_hol(y))
        time.sleep(self.s)
        r = asl_kochir(y)
        self.hozir -= 1
        return r


def oqim_sinovi():
    y, sek = yol("a"), Sekin(1.0)
    B.kochir, B.WAL_BET, B.KOCHIR_ORA = sek, 1000, 0.3
    b = B.Baza(y)
    if ESKI:                                        # avvalgi yo'l: ko'chirishni yozayotgan ulanishning o'zi qiladi
        b.c._kochir = lambda q: B.Yozuvchi._kochir(b.c, q)
        B.threading = type("T", (), {"Thread": lambda target, args, **k: type("O", (), {"start": lambda self: target(*args)})()})
    n, eng, t0, band = 0, 0.0, time.monotonic(), 0
    while time.monotonic() - t0 < 6:
        eng = max(eng, yoz(b, n + 1, 100))
        n += 100
        band += b.band()
        time.sleep(0.02)
    belgi("ko'chirish paytida ham yoziladi: 1 soniyalik ko'chirish yozuvchini to'xtatmaydi", eng < 0.4 and band > 10 and n > 3000, "eng uzun commit %.2f s, %d xabar, band %d" % (eng, n, band))
    belgi("ko'chirish doim alohida oqimda, bir vaqtda bittadan ko'p emas", len(sek.ish) >= 3 and not any(x[0] for x in sek.ish) and sek.kop == 1, "%s, bir vaqtda %d" % (sek.ish, sek.kop))
    sek.s, t0, past, oldin = 0.2, time.monotonic(), 0, 0
    while time.monotonic() - t0 < 3:                # tez o'qish va tarix faylini ochish shunday yozadi: ko'chirish tugashini kutib
        yoz(b, n + 1, 100)
        n += 100
        while b.band():
            time.sleep(0.01)
        bet = B.wal_hol(y)[0]
        past += bet < oldin
        oldin = bet
    belgi("ko'chirish kutilsa jurnal boshidan boshlanadi — fayli cheksiz o'smaydi", past >= 2, "%d marta, hozir %s bet" % (past, B.wal_hol(y)))
    belgi("faqat ko'chirilmagan bet bor paytda boshlanadi (SQLite xatosining sharti yuzaga kelmaydi)", all(x[1] > x[2] and x[1] >= B.WAL_BET for x in sek.ish), "%s" % sek.ish)
    B.WAL_BET, t0 = 1, time.monotonic()
    while (b.c.kochmoqda or B.wal_hol(y)[0] > B.wal_hol(y)[1]) and time.monotonic() - t0 < 20:
        b.c._keyin = 0.0
        b.c.commit()                                # qolgani ham ko'chsin
        time.sleep(0.02)
    soni, hol = len(sek.ish), B.wal_hol(y)
    for _ in range(30):
        b.c._keyin = 0.0
        b.c.commit()
    belgi("yangi yozuv bo'lmasa ko'chirish boshlanmaydi", len(sek.ish) == soni and hol[0] == hol[1], "%d -> %d, %s" % (soni, len(sek.ish), hol))
    b.yop()
    r = butun(y, n)
    belgi("baza butun, hamma yozuv joyida; yopilgach bitta fayl qoladi", r[0] and os.listdir(os.path.dirname(y)) == [os.path.basename(y)], "%s %s" % (r[1], os.listdir(os.path.dirname(y))))


def boshqa_holatlar():
    y = yol("b")
    B.WAL_BET, B.KOCHIR_ORA = 200, 1.0
    # uzoq o'qiyotgan ulanish: hammasi ko'chmaydi, lekin ketma-ket urinib ham turmaydi
    sek = B.kochir = Sekin(0.0)
    b = B.Baza(y)
    yoz(b, 1, 50)
    c = B.och(y)
    c.execute("BEGIN")
    c.execute("SELECT COUNT(*) FROM messages").fetchone()
    n, t0 = 50, time.monotonic()
    while time.monotonic() - t0 < 3.2:
        yoz(b, n + 1, 50)
        n += 50
        time.sleep(0.02)
    belgi("uzoq o'qiyotgan ulanish bor bo'lsa ketma-ket urinilmaydi", 2 <= len(sek.ish) <= 5, "%d marta" % len(sek.ish))
    c.rollback()
    c.close()
    # ko'chirib bo'lmasa ham ilova ishlayveradi
    jurnal = []
    h = logging.Handler()
    h.emit = lambda r: jurnal.append(r.getMessage())
    logging.getLogger("botoyna").addHandler(h)

    def xato(q):
        raise sqlite3.OperationalError("disk I/O error")
    B.kochir = xato
    b.c._keyin = 0.0
    eng = max(yoz(b, n + 1 + 50 * i, 50) for i in range(20))
    n += 1000
    t0 = time.monotonic()
    while b.c.kochmoqda and time.monotonic() - t0 < 3:
        time.sleep(0.02)
    belgi("ko'chirishda xato chiqsa jurnalga yoziladi, yozish davom etadi", jurnal and "disk I/O error" in jurnal[0] and not b.band() and eng < 0.4, "%s %.2f" % (jurnal[:2], eng))
    belgi("ehtiyot chorasi: oqim ishlamasa ulanishning o'zi ko'chiradi", b.c.execute("PRAGMA wal_autocheckpoint").fetchone()[0] == B.WAL_BET_ENG >= 20000)
    # ko'chirish ketayotganda yopish
    sek = B.kochir = Sekin(1.0)
    b.c._keyin = 0.0
    yoz(b, n + 1, 50)
    n += 50
    t = time.perf_counter()
    band = b.band()
    b.yop()
    t = time.perf_counter() - t
    while sek.hozir:
        time.sleep(0.02)
    time.sleep(0.2)
    r = butun(y, n)
    belgi("ko'chirish ketayotganda yopilsa kutmaydi, baza butun qoladi", band and t < 0.5 and r[0], "%s %.2f s %s" % (band, t, r[1]))


def zarba_sinovi(s=9):
    """Eng tez-tez ko'chirish va jurnalning boshidan boshlanishi: yozuvchi, ikki o'quvchi va ko'chirish bir vaqtda, to'xtovsiz."""
    y = yol("c")
    asl_qara, son = B.QARA_ORA, [0, 0, 0]
    B.WAL_BET, B.KOCHIR_ORA, B.QARA_ORA = 1, 0.0, 0.0

    def sana(q):
        son[0] += 1
        return asl_kochir(q)
    B.kochir = sana
    b = B.Baza(y)
    yoz(b, 1, 20, 50)
    toxta, xato = threading.Event(), []

    def oqi():
        c = B.och(y)
        try:
            while not toxta.is_set():
                n, m = c.execute("SELECT COUNT(*), MAX(id) FROM messages").fetchone()
                son[1] += 1
                if n != m:
                    xato.append((n, m))
        except sqlite3.Error as e:
            xato.append(repr(e))
        c.close()
    ip = [threading.Thread(target=oqi) for _ in range(2)]
    for t in ip:
        t.start()
    n, t0, oldin = 20, time.monotonic(), 0
    while time.monotonic() - t0 < s:
        yoz(b, n + 1, 1 + n % 7, 50)
        n += 1 + n % 7
        while n % 3 and b.band():                   # goh ko'chirish bilan birga yozadi, goh uni kutib — jurnal boshidan boshlansin
            pass
        bet = B.wal_hol(y)[0]
        son[2] += bet < oldin
        oldin = bet
    toxta.set()
    for t in ip:
        t.join()
    while b.c.kochmoqda:
        time.sleep(0.01)
    b.yop()
    r = butun(y, n)
    B.QARA_ORA = asl_qara
    belgi("to'xtovsiz yozish, o'qish va ko'chirish birga: baza butun, o'quvchilar doim to'g'ri ko'radi", r[0] and not xato and son[0] > 50 and son[2] > 20,
          "%s %s; ko'chirish %d, jurnal boshidan %d marta" % (r[1], xato[:3], son[0], son[2]))
    print("     (%d xabar, %d ko'chirish, jurnal %d marta boshidan boshlandi, %d o'qish)" % (n, son[0], son[2], son[1]))


def sessiya_sinovi():
    p = os.path.join(PAPKA, "ses")
    os.makedirs(p)
    y = os.path.join(p, str(BOT))
    s = SQLiteSession(y)                            # oldingi versiyada kirilgan sessiya
    s.set_dc(4, "149.154.167.91", 443)
    s.set_update_state(0, types.updates.State(777, 1, datetime.datetime.now(), 1, unread_count=0))
    s.save()
    s.close()
    s = tg._Sessiya(y)
    pr = lambda: tuple(s._execute("PRAGMA " + x)[0] for x in ("journal_mode", "synchronous"))
    belgi("eski sessiya saqlanib qoladi, jurnali almashadi", pr() == ("wal", 1) and (s.dc_id, s.server_address) == (4, "149.154.167.91") and s.get_update_state(0).pts == 777, "%s %s" % (pr(), s.dc_id))
    s.set_update_state(0, types.updates.State(778, 1, datetime.datetime.now(), 1, unread_count=0))
    s.save()
    s.close()
    bir = os.listdir(p) == ["%d.session" % BOT]
    belgi("uzilib qayta ulanganda ham shunday; yopilganda bitta fayl qoladi", bir and s.get_update_state(0).pts == 778 and pr() == ("wal", 1), "%s %s" % (os.listdir(p), pr()))
    k = s.clone()
    belgi("rasm va fayl olinadigan yordamchi ulanishlar ham ishlaydi", k.filename == ":memory:" and k.get_update_state(0) is None)
    b = tg.Bot(p, BOT, (1, "x"))
    s.close()
    for q in ("", "-journal", "-wal", "-shm"):
        open(b.sess + ".session" + q, "ab").close()
    b.sessiya_ochir()
    belgi("bot olib tashlansa sessiyadan hech narsa qolmaydi", os.listdir(p) == [], "%s" % os.listdir(p))


async def bot_sinovi():
    y = yol("d")
    B.WAL_BET, B.KOCHIR_ORA = 20, 1.0
    sek = B.kochir = Sekin(2.6)
    b = tg.Bot(os.path.dirname(y), BOT, (1, "x"))
    b._baza_och()
    yoz(b.baza, 1, 200)
    hol, t = {}, time.monotonic()
    band = b.baza.band()
    eng = [0.0]

    async def yurak():
        while True:
            q = time.monotonic()
            await asyncio.sleep(0.01)
            eng[0] = max(eng[0], time.monotonic() - q)
    v = asyncio.ensure_future(yurak())
    await b._kochish_kut(hol)
    dt = time.monotonic() - t
    belgi("ko'p yozadigan ish ko'chirish tugashini kutadi va buni aytadi, ilova esa ishlab turadi", band and 2.4 < dt < 4 and "Disk band" in hol.get("matn", "") and eng[0] < 0.4, "%s %.2f s %s, qotish %.2f" % (band, dt, hol, eng[0]))
    sek = B.kochir = Sekin(1.0)
    b.baza.c._keyin = 0.0
    yoz(b.baza, 201, 200)
    band = b.baza.band()
    await b.chiq(True)
    v.cancel()
    belgi("ko'chirish paytida bot olib tashlansa baza fayli ham o'chadi", band and sek.hozir == 0 and os.listdir(os.path.dirname(y)) == [], "%s %s" % (band, os.listdir(os.path.dirname(y))))


def main():
    os.makedirs(PAPKA)
    logging.getLogger("botoyna").propagate = False
    qism = sys.argv[sys.argv.index("--qism") + 1:] if "--qism" in sys.argv else QISMLAR
    for nom, f in zip(QISMLAR, (oqim_sinovi, boshqa_holatlar, zarba_sinovi, sessiya_sinovi, lambda: asyncio.run(bot_sinovi()))):
        if nom in qism:
            f()
    print("NATIJA: %d/%d" % (sum(OK), len(OK)), flush=True)
    os._exit(0 if all(OK) else 1)


main()
