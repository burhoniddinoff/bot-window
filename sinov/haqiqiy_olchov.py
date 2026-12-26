# -*- coding: utf-8 -*-
"""Haqiqiy bazaning NUSXASIDA yangi kod bilan ko'chirish (qidiruv jadvali) va statistika tezligini o'lchash.
Asl bazaga faqat o'qish uchun ulanadi; nusxa ish tugagach o'chiriladi. Shaxsiy ma'lumot chiqarilmaydi — faqat sonlar.
Ishlatish: python haqiqiy_olchov.py <ma'lumot papkasi> <vaqtinchalik papka> [kod papkasi]"""
import os
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import shutil
import sqlite3
import sys
import time

manba, vaqt = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
KOD = sys.argv[3] if len(sys.argv) > 3 else _LOYIHA
sys.path.insert(0, KOD)
import baza as B  # noqa: E402

shutil.rmtree(vaqt, ignore_errors=True)
os.makedirs(vaqt)
try:
    for nom in sorted(f for f in os.listdir(manba) if f.endswith(".db")):
        asl = os.path.join(manba, nom)
        nusxa = os.path.join(vaqt, nom)
        t = time.time()
        a = sqlite3.connect("file:%s?mode=ro" % asl.replace("\\", "/"), uri=True, timeout=10)
        n = sqlite3.connect(nusxa)
        a.backup(n)
        n.close()
        a.close()
        print("== %s: nusxa %.2f s, %.1f MB" % (nom, time.time() - t, os.path.getsize(nusxa) / 1e6), flush=True)

        c = sqlite3.connect(nusxa)
        jad = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY 1")]
        son = lambda q: c.execute(q).fetchone()[0]  # noqa: E731
        print("   jadvallar:", ", ".join(j for j in jad if not j.startswith("xq_")))
        print("   odam %d, suhbat %d, xabar %d (matnli %d), meta kalitlari: %s" % (
            son("SELECT COUNT(*) FROM users"), son("SELECT COUNT(*) FROM dialogs"), son("SELECT COUNT(*) FROM messages"),
            son("SELECT COUNT(*) FROM messages WHERE text IS NOT NULL AND text<>''"),
            ", ".join(r[0] for r in c.execute("SELECT k FROM meta ORDER BY 1"))))
        mm = c.execute("SELECT MIN(date), MAX(date) FROM messages WHERE date IS NOT NULL").fetchone()
        if mm[0]:
            print("   xabarlar oralig'i: %s .. %s" % tuple(time.strftime("%d.%m.%Y %H:%M", time.localtime(x)) for x in mm))
        c.close()

        t = time.time()
        b = B.Baza(nusxa)                      # yangi kod: sxema yangilanadi, qidiruv jadvali quriladi
        print("   yangi kod bilan ochish (ko'chirish): %.2f s, qidiruv darajasi %s, qidiruv jadvalida %d qator" % (
            time.time() - t, b.fts, b.c.execute("SELECT COUNT(*) FROM xq").fetchone()[0]), flush=True)
        t = time.time()
        b2 = None
        b.yop()
        b2 = B.Baza(nusxa)
        print("   ikkinchi marta ochish: %.2f s" % (time.time() - t))
        b2.yop()

        oq = B.och(nusxa)
        for kun in (7, 30, 90, 0):
            t = time.time()
            s = B.stat_toliq(oq, kun)
            dv = s["davr"]
            print("   statistika kun=%-3s %.3f s | kishi %s, kunlar %d, davrda yozgan %s, oldingi davr: %s, top %d, til %d" % (
                kun, time.time() - t, s["kishi"], len(s["kunlar"]), dv["yozgan"],
                "bor" if dv["oldin"] else "yo'q", len(s["top"]), len(s["til"])), flush=True)
        for soz in ("salom", "kino", "rahmat"):
            t = time.time()
            r = B.qidir(oq, soz, 0, 40)
            if r is not None:
                jami = r.get("jami") if isinstance(r, dict) else len(r)
                print("   qidiruv «%s»: %s ta, %.3f s" % (soz, jami, time.time() - t))
        oq.close()
finally:
    shutil.rmtree(vaqt, ignore_errors=True)
    print("vaqtinchalik nusxa o'chirildi:", not os.path.exists(vaqt))
