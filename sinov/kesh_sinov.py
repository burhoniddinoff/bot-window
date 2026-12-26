# -*- coding: utf-8 -*-
"""2.5.1 tuzatishlari: ochilgan fayllar keshi (hajmi, tozalash, chegara), 600 dan uzun ro'yxatning yangilanishi, statistika so'rovlari,
oynadagi xatolarning jurnalga yozilishi, ulanmagan botning holat satri — ichki qism, API va sahifa (ko'rinmas Edge).
SOXTA Telegram bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar bormaydi.
Ishlatish: python kesh_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|sahifa]"""
import asyncio
import json
import logging
import os
import sys
import time
from collections import Counter

import aiohttp
from aiohttp import web

import belgi_sinov as S
import fayl_sinov as F
import tahrir_sinov as H
import tugma_sinov as T
import uzat_sinov as U
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "sahifa")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 8997 + _N, 9373 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
L = len(H.RASM)                              # soxta Telegram har rasm uchun shu baytlarni beradi
kutil = F.kutil


class Telegram(U.Telegram):
    async def download_file(self, joy, tur):       # profil rasmi
        return H.RASM


class Yozuvlar(logging.Handler):
    """Ilova jurnaliga yozilganlarni yig'adi."""

    def __init__(self):
        super().__init__()
        self.q = []

    def emit(self, r):
        self.q.append((r.levelname, r.getMessage()))


def kesh_papka():
    return os.path.join(S.PAPKA, "fayl", str(BOT))


# ================================================================ 1. ichki qism
async def kesh_ichki(b, s):
    qosh = H.qoshuvchi(b, s)
    belgi("kesh: hali hech narsa ochilmagan — bo'sh", b.kesh() == {"n": 0, "hajm": 0, "chegara": tg.KESH_JAMI} and tg.KESH_JAMI == 2 * 1024 ** 3, "%s" % b.kesh())
    for n in range(6):
        qosh(170000 + n, 1, "rasm %d" % n, media=U.rasmli(500 + n))
    yol = [(await b.fayl(170000 + n))[0] for n in range(6)]
    open(os.path.join(kesh_papka(), "170009.7.qism"), "wb").write(b"x" * 500)          # yarim yuklangan bo'lak
    k = b.kesh()
    belgi("kesh: ochilgan 6 rasm sanaladi, yarim yuklangani sanalmaydi", k["n"] == 6 and k["hajm"] == 6 * L and b._kesh_hajm == 6 * L, "%s, ichki hisob %s" % (k, b._kesh_hajm))

    hozir = time.time()
    for i, y in enumerate(yol):                                   # 0-rasm 2 kun oldin ochilgan, ..., 5-rasm 7 kun oldin
        os.utime(y, (hozir - (i + 2) * 86400, hozir - 30 * 86400))
    await b.fayl(170005)                                          # eng eskisi yana ochildi
    st = os.stat(yol[5])
    belgi("kesh: qayta ochilgan faylning «oxirgi ochilgan» vaqti yangilanadi, o'zgargan vaqtiga tegilmaydi",
          hozir - st.st_atime < 60 and abs(st.st_mtime - (hozir - 30 * 86400)) < 5, "atime %.0f s oldin" % (hozir - st.st_atime))
    n, bosh = b.kesh_tozala(3 * L)
    qoldi = sorted(os.path.basename(y) for y in yol if os.path.exists(y))
    belgi("kesh: kamaytirganda eng avval ochilganlari o'chadi, yarim yuklangan bo'lakka tegilmaydi", (n, bosh) == (3, 3 * L) and qoldi == ["170000.jpg", "170001.jpg", "170005.jpg"]
          and os.path.exists(os.path.join(kesh_papka(), "170009.7.qism")) and b._kesh_hajm == 3 * L, "%s %s %s" % (n, bosh, qoldi))

    # chegara: 5,5 ta rasm sig'adi; 6-si yuklanganda eng avval ochilgan ikkitasi o'zi o'chadi (0,75 × 5,5 = 4,1 → 4 ta qoladi)
    asl, tg.KESH_JAMI = tg.KESH_JAMI, int(5.5 * L)
    for n in (6, 7, 8):
        qosh(170000 + n, 1, "rasm %d" % n, media=U.rasmli(500 + n))
        await b.fayl(170000 + n)
    await kutil(lambda: not b._kesh_ish and b.kesh()["n"] == 4, 5)
    qoldi = sorted(f for f in os.listdir(kesh_papka()) if f.endswith(".jpg"))
    belgi("kesh: chegaradan oshsa eski fayllar o'zi o'chadi, yangi yuklangani qoladi", qoldi == ["170005.jpg", "170006.jpg", "170007.jpg", "170008.jpg"] and b._kesh_hajm == 4 * L, "%s, hisob %s" % (qoldi, b._kesh_hajm))
    tg.KESH_JAMI = asl

    ochiq = open(os.path.join(kesh_papka(), "170006.jpg"), "rb")               # hozir ochib turilgan fayl (Windows uni o'chirtirmaydi)
    n, bosh = b.kesh_tozala(0)
    ochiq.close()
    belgi("kesh: hammasini tozalash — ochiq turgan fayl qoladi, xato bermaydi", n == 3 and b.kesh() == {"n": 1, "hajm": L, "chegara": asl} and b._kesh_hajm == L, "%s %s" % (n, b.kesh()))
    y, mime, _ = await b.fayl(170000)
    belgi("kesh: o'chirilgan fayl ochilganda qayta yuklanadi", os.path.exists(y) and mime == "image/jpeg" and b.kesh()["n"] == 2 and b._kesh_hajm == 2 * L)

    b.baza.user_yoz([S.odam(2, photo_id=111)])
    b.baza.c.commit()
    y1 = await b.avatar(P[2])
    b.baza.user_yoz([S.odam(2, photo_id=222), S.odam(3, photo_id=333)])
    b.baza.c.commit()
    y2, y3 = await b.avatar(P[2]), await b.avatar(P[3])
    rasmlar = sorted(os.listdir(os.path.join(S.PAPKA, "rasm", str(BOT))))
    belgi("profil rasmi almashsa eskisi diskda qolmaydi (boshqa odamnikiga tegilmaydi)", y1 and y2 and y3 and y1 != y2 and rasmlar == ["%d_222.jpg" % P[2], "%d_333.jpg" % P[3]], "%s" % rasmlar)


def stat_ichki(b):
    """Statistika so'rovlari: natijasi oddiy hisob bilan bir xil va hech biri suhbat indeksi bo'ylab butun jadvalni kezmaydi."""
    hozir = int(time.time())
    q, mid = [], 180000
    for i in range(14):                                           # 14 kishi, har xil sonda va har xil kunda yozgan
        for n in range(i + 1):
            mid += 1
            q.append(S.xb(mid, i, "savol", out=n % 4 == 3, date=hozir - (n * 5 + i) * 86400 // 3))
    q.append(S.xb(mid + 1, 15, "", kind="service", date=hozir - 60))
    b.baza.xabar_yoz(q)
    b.baza.c.commit()
    sqllar = []
    b.oq.set_trace_callback(sqllar.append)
    d = B.stat_toliq(b.oq, 30)
    b.oq.set_trace_callback(None)
    dan = d["davr"]["dan"]
    qator = [r for r in b.oq.execute("SELECT peer, out, date, kind FROM messages") if not r["out"] and r["peer"] > 0 and r["kind"] != "service" and r["date"] >= dan]
    son = Counter(r["peer"] for r in qator)
    oxirgi = {p: max(r["date"] for r in qator if r["peer"] == p) for p in son}
    kutilgan = sorted(son, key=lambda p: (-son[p], -oxirgi[p]))[:10]
    belgi("statistika: yozgan odamlar soni va eng faollar oddiy hisob bilan bir xil", d["davr"]["yozgan"] == len(son) and [(x["peer"], x["n_in"]) for x in d["top"]] == [(p, son[p]) for p in kutilgan]
          and len(son) >= 14, "yozgan %s/%d, top %s" % (d["davr"]["yozgan"], len(son), [x["n_in"] for x in d["top"]]))
    xabarli = [x for x in sqllar if "messages" in x and x.lstrip().upper().startswith("SELECT")]
    yomon = [x[:90] for x in xabarli if any("i_msg_peer (peer>" in r[3] for r in b.oq.execute("EXPLAIN QUERY PLAN " + x))]
    belgi("statistika: so'rovlar suhbat indeksi bo'ylab butun jadvalni kezmaydi", len(xabarli) >= 6 and not yomon, "%d so'rov, yomoni %s" % (len(xabarli), yomon))


async def api_sinovi(b, s, yozuv):
    async with aiohttp.ClientSession() as h:
        async def J(yol, body=None, bosh={"X-Bot-Oyna": "1"}):
            async with (h.get(ASOS + yol, headers=bosh) if body is None else h.post(ASOS + yol, json=body, headers=bosh)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)
        s1, d1 = await J("/api/kesh?bot=%d" % BOT)
        s2 = [(await J(y, body, bosh))[0] for y, body, bosh in (("/api/kesh?bot=%d" % BOT, None, {}), ("/api/kesh", {"bot": BOT, "amal": "tozala"}, {}), ("/api/kesh?bot=5", None, {"X-Bot-Oyna": "1"}),
                                                              ("/api/kesh", {"bot": BOT, "amal": "boshqa"}, {"X-Bot-Oyna": "1"}), ("/api/kesh", {"amal": "tozala"}, {"X-Bot-Oyna": "1"}))]
        s3, d3 = await J("/api/kesh", {"bot": BOT, "amal": "tozala"})
        belgi("API: kesh hajmi va tozalash; begona sahifa va noto'g'ri so'rov rad etiladi", s1 == 200 and d1 == {"n": 2, "hajm": 2 * L, "chegara": tg.KESH_JAMI} and s2 == [403, 403, 404, 400, 404]
              and s3 == 200 and d3 == {"n": 0, "hajm": 0, "chegara": tg.KESH_JAMI, "ochirildi": 2, "boshadi": 2 * L} and os.listdir(kesh_papka()) == ["170009.7.qism"]
              and any("keshi tozalandi" in m for _, m in yozuv.q), "%s %s %s %s %s" % (s1, d1, s2, s3, d3))

        yozuv.q.clear()
        s1, _ = await J("/api/jurnal", {"matn": "Cannot read properties of undefined\n(reading 'x')\x07", "joy": "oyna.js:10:5"})
        s2 = (await J("/api/jurnal", {"matn": "begona"}, {}))[0]
        s4 = (await J("/api/jurnal", {"matn": "y" * 5000, "joy": "z" * 5000}))[0]
        q = [m for d, m in yozuv.q if d == "WARNING"]
        belgi("API: oynadagi xato jurnalga bir qator bo'lib yoziladi; begona sahifaniki yozilmaydi, uzuni qisqartiriladi", (s1, s2, s4) == (200, 403, 200) and len(q) == 2
              and q[0] == "oyna xatosi: Cannot read properties of undefined (reading 'x')  [oyna.js:10:5]" and len(q[1]) < 760, "%s %s %s %s" % (s1, s2, s4, [x[:90] for x in q]))
        for i in range(30):
            await J("/api/jurnal", {"matn": "takror %d" % i})
        n = len([m for d, m in yozuv.q if d == "WARNING"])
        belgi("API: xatolar toshqini jurnalni to'ldirmaydi (daqiqasiga 20 ta)", n == 20, "%d" % n)


# ================================================================ 2. sahifa
async def sozlama_och(w):
    await w.js("$q('[title=\"Botlar va sozlamalar\"]').click(); await kutil(() => $q('#menyu')); [...$h('#menyu button')].find(x => x.textContent === 'Sozlamalar').click(); await kutil(() => $q('#sozq #keshh') && $q('#keshh').textContent !== 'sanalmoqda…')")


async def q_sahifa(w, b, s, il, yozuv):
    qosh = H.qoshuvchi(b, s)
    for n in range(3):
        qosh(171000 + n, 1, "surat %d" % n, out=False, media=U.rasmli(600 + n))
    await w.bor()

    # --- kesh: sozlamalardagi bo'lim
    await sozlama_och(w)
    v = await w.js("return [$q('#keshh').textContent, $q('#kesht').disabled, $q('#sozq').innerText.includes('2.00 GB dan oshsa')]")
    belgi("sozlamalar: kesh bo'sh — «bo'sh», tugma o'chiq, chegara yozilgan", v == ["bo'sh", True, True], "%s" % v)
    await w.js("$q('#sozq .tugma.asosiy').click(); await kutil(() => !$q('#sozq')); qat('Dilnoza').click(); await kutil(() => $h('#xabarlar img').filter(i => i.complete && i.naturalWidth).length >= 3)")
    n_fayl = len([f for f in os.listdir(kesh_papka()) if f.endswith(".jpg")]) if os.path.isdir(kesh_papka()) else 0
    await sozlama_och(w)
    v = await w.js("return [$q('#keshh').textContent, $q('#kesht').disabled]")
    await w.rasm("kesh_sozlama")
    belgi("sozlamalar: ochilgan rasmlar hajmi va soni ko'rinadi", n_fayl >= 3 and v[0].endswith("(%d ta)" % n_fayl) and ("KB" in v[0] or " B" in v[0]) and v[1] is False, "%s, diskda %d" % (v, n_fayl))
    await w.js("$q('#kesht').click(); await kutil(() => $h('.parda').length === 2)")
    v = await w.js("const p = $h('.parda')[1]; return [p.querySelector('h3').textContent, p.querySelector('p').textContent.includes('%d ta rasm va fayl'), document.activeElement.textContent]" % n_fayl)
    await w.bos("Escape")
    v2 = await w.js("await kut(150); return [$h('.parda').length, !!$q('#sozq'), $q('#keshh').textContent.includes('ta)')]")
    belgi("tozalash: avval so'raydi, kursor «Bekor qilish»da; Esc — faqat savol yopiladi, hech narsa o'chmaydi", v == ["Yuklangan fayllarni tozalash", True, "Bekor qilish"] and v2 == [1, True, True]
          and len(os.listdir(kesh_papka())) == n_fayl, "%s %s" % (v, v2))
    await w.js("$q('#kesht').click(); await kutil(() => $h('.parda').length === 2); $h('.parda')[1].querySelector('.tugma.xavfli').click(); await kutil(() => $q('#keshh').textContent === \"bo'sh\")")
    v = await w.js("return [$q('#keshh').textContent, $q('#kesht').disabled, ($q('.xabarcha') || {}).textContent, $h('.parda').length]")
    belgi("tozalash: fayllar o'chdi, hajm «bo'sh» bo'ldi, natija aytildi", v[:2] == ["bo'sh", True] and (v[2] or "").startswith("Tozalandi: ") and v[3] == 1 and os.listdir(kesh_papka()) == [], "%s %s" % (v, os.listdir(kesh_papka())))
    await w.js("$q('#sozq .tugma.asosiy').click(); await kutil(() => !$q('#sozq'))")
    # brauzerning o'z xotirasida ham nusxa bor, shuning uchun ilovadan to'g'ridan-to'g'ri (brauzer xotirasini chetlab) so'raymiz
    v = await w.js("const r = await fetch('/api/fayl?bot=%d&id=171000&kichik=1', {cache: 'reload', headers: {'X-Bot-Oyna': '1'}}); return [r.status, (await r.blob()).size]" % BOT)
    belgi("tozalashdan keyin fayl so'ralsa Telegram'dan qayta yuklanadi", v == [200, L] and os.listdir(kesh_papka()) == ["171000_k.jpg"], "%s, diskda %s" % (v, os.listdir(kesh_papka())))

    # --- 600 dan uzun ro'yxat: yangilanganda qisqarmaydi, turgan joy sakramaydi
    asl_b, b._bildir = b._bildir, lambda *a: None
    hozir = int(time.time())
    b.baza.user_yoz([dict(S.odam(0), id=7000000000 + i, first_name="Mijoz", last_name="%04d" % i, username=None) for i in range(760)])
    b.baza.xabar_yoz([dict(S.xb(0, 0, "savol %d" % i), id=190000 + i, peer=7000000000 + i, date=hozir - 90000 - i * 60) for i in range(760)])
    b.baza.c.commit()
    b._bildir = asl_b
    b._bildir(None)
    v = await w.js("""
      const r = $q('#royxat'); let n = 0;
      await kutil(() => $h('#royxat .qator').length >= 80);
      for (let i = 0; i < 12 && n < 776; i++) { r.scrollTop = r.scrollHeight; await kutil(() => $h('#royxat .qator').length > n, 3000); n = $h('#royxat .qator').length; }
      r.scrollTop = r.scrollHeight - r.clientHeight - 900; await kut(250);
      window.__joy = [n, Math.round(r.scrollTop), $h('#royxat .qator').filter(q => q.getBoundingClientRect().top >= r.getBoundingClientRect().top)[0].querySelector('.qism').textContent];
      return window.__joy;""")
    await b._h_yangi(kelgan(191001, 1, "yangi savol keldi"))
    v2 = await w.js("""
      await kutil(() => qat('Dilnoza') && qat('Dilnoza').querySelector('.parcha').textContent.includes('yangi savol keldi'), 6000); await kut(300);
      const r = $q('#royxat'), q = $h('#royxat .qator');
      return [q.length, Math.round(r.scrollTop), q.filter(x => x.getBoundingClientRect().top >= r.getBoundingClientRect().top)[0].querySelector('.qism').textContent,
              new Set(q.map(x => x.querySelector('.qism').textContent)).size, q[0].querySelector('.qism').textContent];""")
    belgi("uzun ro'yxat (776 qator): yangi xabar kelganda qisqarmaydi, turgan joy sakramaydi, qator takrorlanmaydi", v[0] == 776 and v2[0] == 776 and v2[1] == v[1] and v2[2] == v[2] and v2[3] == 776
          and v2[4].startswith("Dilnoza"), "%s -> %s" % (v, v2))
    # pastdagi (700-qatordan keyingi) suhbatga xabar keldi: u tepaga chiqadi, ro'yxat uzunligi o'sha-o'sha
    await b._h_yangi(pytypes_xabar(191002, 7000000000 + 740, "pastdagi mijoz yozdi"))
    v3 = await w.js("""
      await kutil(() => $h('#royxat .qator')[0].querySelector('.qism').textContent === 'Mijoz 0740', 6000); await kut(300);
      const q = $h('#royxat .qator');
      return [q.length, q[0].querySelector('.qism').textContent, q.filter(x => x.querySelector('.qism').textContent === 'Mijoz 0740').length, new Set(q.map(x => x.querySelector('.qism').textContent)).size];""")
    belgi("uzun ro'yxat: pastdagi suhbatga xabar kelsa u tepaga chiqadi, ikki marta ko'rinmaydi", v3 == [776, "Mijoz 0740", 1, 776], "%s" % v3)
    await w.js("$q('#royxat').scrollTop = 0")

    # --- ulanmagan bot: holat satri
    chaqirildi = []
    asl_ulan, il.ulan_boshla = il.ulan_boshla, lambda bot: chaqirildi.append(bot.id)
    b.holat, b.xato, b.qayta = "xato", "Telegram'ga ulanib bo'lmadi. Internetni tekshiring.", time.time() + 30
    b._bildir(None)
    v = await w.js("await kutil(() => $q('#skan .ogoh')); return [$q('#skan .ogoh span').textContent, $q('#skan .ogoh button').textContent]")
    await w.rasm("ulanmagan")
    await w.js("$q('#skan .ogoh button').click(); await kut(300)")
    b.qayta = 0.0
    b._bildir(None)
    v2 = await w.js("await kutil(() => $q('#skan .ogoh button').textContent === 'Qayta ulanish'); return [$q('#skan .ogoh span').textContent, $q('#skan .ogoh button').textContent]")
    belgi("ulanmagan bot: o'zi qayta urinishi aytiladi, tugma «Hozir urinish»; urinilmaydigan xatoda — «Qayta ulanish»",
          v == ["Telegram'ga ulanib bo'lmadi. Internetni tekshiring. Ilova o'zi qayta urinib turadi.", "Hozir urinish"] and chaqirildi == [BOT]
          and v2 == ["Telegram'ga ulanib bo'lmadi. Internetni tekshiring.", "Qayta ulanish"], "%s %s %s" % (v, chaqirildi, v2))
    il.ulan_boshla = asl_ulan
    b.holat, b.xato = "tayyor", None
    b._bildir(None)
    await w.js("await kutil(() => !$q('#skan .ogoh'))")

    # --- oynadagi kutilmagan xato jurnalga yoziladi
    yozuv.q.clear()
    await w.js("""
      setTimeout(() => { throw new Error('sinov xatosi 123'); }, 0);
      Promise.reject(new Error('sinov radi 456'));
      Promise.reject(Object.assign(new Error("Ilova bilan aloqa yo'q."), { aloqa: true }));
      await kut(700); window.__xato = [];""")
    q = [m for d, m in yozuv.q if d == "WARNING" and m.startswith("oyna xatosi")]
    belgi("oynadagi kutilmagan xato ilova jurnaliga yoziladi (aloqa uzilishi — yo'q)", len(q) == 2 and any("sinov xatosi 123" in m and "oyna.js" not in m.split("[")[0] for m in q)
          and any("sinov radi 456" in m for m in q) and not any("aloqa yo'q" in m for m in q), "%s" % [x[:110] for x in q])


def pytypes_xabar(mid, peer, matn):
    """Ro'yxatdagi istalgan odamdan jonli kelgan xabar."""
    import datetime
    import types as pt
    from telethon import types
    m = types.Message(id=mid, peer_id=types.PeerUser(peer), out=False, message=matn, date=datetime.datetime.now(datetime.timezone.utc))
    return pt.SimpleNamespace(message=m, _entities={})


async def main():
    os.makedirs(S.PAPKA)
    H.Telegram, asl = Telegram, H.Telegram
    b, s = H.yangi_bot()
    H.Telegram = asl
    yozuv = Yozuvlar()
    logging.getLogger("botoyna").addHandler(yozuv)
    logging.getLogger("botoyna").setLevel(logging.INFO)
    if S.QISM == "ichki":
        await kesh_ichki(b, s)
        stat_ichki(b)
    il = I.Ilova(S.PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await api_sinovi(b, s, yozuv)
    elif S.EDGE:
        w = T.Sahifa()
        await w.och()
        for y in (F.YORDAM, T.YORDAM, H.YORDAM, U.YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await q_sahifa(w, b, s, il, yozuv)
            v = await w.js("return {xato: window.__xato, xss: window.XSS === undefined, obyekt: document.body.innerText.includes('[object ')}")
            belgi("skript va CSP xatosi yo'q", v == {"xato": [], "xss": True, "obyekt": False} and not w.buyruq_xato, "%s %s" % (v, w.buyruq_xato))
        finally:
            await w.yop()
    else:
        print("OGOH: Edge topilmadi — sahifa sinovi o'tkazib yuborildi")
    b._bildir(())
    await r.cleanup()
    await b.toxta()
    print("NATIJA: %d/%d" % (sum(S.OK), len(S.OK)))


if __name__ == "__main__":
    if S.QISM:
        asyncio.run(main())
    else:
        sys.exit(S.hammasi(__file__, QISMLAR))
