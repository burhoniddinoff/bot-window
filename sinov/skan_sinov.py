# -*- coding: utf-8 -*-
"""Eski xabarlarni o'qish kartasi (chap ustun tepasi): holatlari, jonli turishi, tugmalari va oynachalari — ko'rinmas Edge'da.
Holatlar qo'lda beriladi (o'qishning o'zi farq_sinov.py va soxta_sinov.py da sinaladi). Tarmoqqa chiqmaydi.
Ishlatish: python skan_sinov.py <bo'sh sinov papkasi> [--rasm <papka>]"""
import asyncio
import json
import os
import time

from aiohttp import web

import belgi_sinov as S
import tahrir_sinov as H
import tugma_sinov as T
from belgi_sinov import belgi

B, I, BOT = S.B, S.I, S.BOT
S.PORT, S.CDP = 9131, 9511
YORDAM = T.YORDAM + """
  window.skt = () => { const e = $q('#skan .sk'); return e ? [...e.querySelectorAll('.skm > *')].map(x => x.textContent.replace(/\\u00a0/g, ' ')).filter(Boolean) : null; };
  window.skf = () => $q('.skh span').textContent;
  window.ska = () => { const a = $q('.sk > button:last-child'); return a.hidden ? null : (a.textContent || a.title); };
  window.yur = () => getComputedStyle($q('.skh .hl')).animationPlayState;
  window.oy = () => { const p = $h('.parda').pop(); return p ? { s: p.querySelector('h3').textContent, m: [...p.querySelectorAll('.oynai p')].map(x => x.textContent.replace(/\\u00a0/g, ' ')), t: [...p.querySelectorAll('.oynat button')].map(x => x.textContent),
    v: [...p.querySelectorAll('.tnv button')].map(x => [...x.querySelectorAll('b, span')].map(y => y.textContent.replace(/\\u00a0/g, ' ')).join(' | ')) } : null; };
"""


async def main():
    os.makedirs(S.PAPKA)
    b, _ = H.yangi_bot()
    b.client = H.Telegram()
    hol = {"tepa": 99999, "qoldi": 0, "eski": 0, "hol": "tugadi", "bosqich": "eski", "jami": 0, "sana": None, "kutish": 0, "tugadi": True, "tin": 0, "qolgan_s": 0, "eski_s": 0, "tezlik": 2,
           "tez": True, "yana": 100000, "gacha": None, "son": {}, "aloqa": True}
    kun = int(time.mktime((2025, 3, 12, 15, 0, 0, 0, 0, -1)))
    buyruq = []

    def qoy(**k):
        hol.update({"kutish": 0, "tin": 0, "disk": False, "aloqa": True, "tugadi": False, "sana": None, "gacha": None, "bosqich": "eski"})
        hol.update(k)
        b._bildir(())

    def amal(a, soni=None):
        buyruq.append((a, soni))
        qoy(hol={"pauza": "pauza"}.get(a, "oqilmoqda"), gacha=kun if a == "pauza" else None, sana=None if a == "pauza" else kun)
    b.skan, b.skan_amal = (lambda: dict(hol)), amal
    il = I.Ilova(S.PAPKA, True)
    il.botlar, il.hostlar = {BOT: b}, {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    w = T.Sahifa()
    await w.och()
    await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=YORDAM)
    try:
        belgi("sahifa ochildi; hammasi o'qilgan bo'lsa karta yo'q", await w.bor() and await w.js("return skt() === null"))
        # --- qisqa ish: karta chiqib-o'chib turmaydi
        qoy(hol="oqilmoqda", bosqich="yangi", qoldi=40, jami=60, qolgan_s=1)
        v = await w.js("await kutil(() => $q('#skan .jarayon')); return [skt(), $q('#skan .jarayon').textContent, !!$q('#skan .jarayon .hl')]")
        belgi("bir necha soniyalik ishda karta chiqmaydi, bir qator yozuv yetadi", v == [None, "Yangi xabarlar olinmoqda…", True], "%s" % v)
        # --- yopiq turgan davr
        qoy(hol="oqilmoqda", bosqich="yangi", qoldi=2800, jami=4000, qolgan_s=30)
        v = await w.js("await kutil(() => skt()); return [skt(), skf(), ska(), yur()]")
        belgi("ilova yopiq turgan davr: foizi bor, to'xtatish tugmasi yo'q", v[0][0] == "Yangi xabarlar olinmoqda" and v[0][1] == "1 200 / 4 000 ta" and v[0][2] == "30 soniya qoldi" and v[1:] == ["30%", None, "running"], "%s" % v)
        # --- eski xabarlar
        qoy(hol="oqilmoqda", qoldi=14640, jami=25000, qolgan_s=240, sana=kun)
        v = await w.js("await kutil(() => skt()[0].startsWith('Eski')); return [skt(), skf(), ska(), yur(), getComputedStyle($q('.skh .hl')).animationName]")
        await w.rasm("1_oqilmoqda")
        belgi("o'qilmoqda: nechtadan nechtasi, foizi, qolgan vaqti va hozir qaysi kun", v[0] == ["Eski xabarlar o'qilmoqda", "10 360 / 25 000 ta", "4 daqiqa qoldi · hozir 12-mart 2025"] and v[1:] == ["41%", "To'xtatib turish", "running", "aylan"], "%s" % v)
        v = await w.js("$q('.sk')._shu = 1; const o = () => Number(skt()[1].split(' / ')[0].replace(' ', '')); const a = o(); await kut(2300); return [a, o()]")
        belgi("serverdan yangilik kelmasa ham soni har soniyada yurib turadi (tezligiga mos)", 60 <= v[1] - v[0] <= 190, "%s" % v)
        await w.js("await kut(1200)")
        v2 = await w.js("const a = skt()[1]; await kut(1500); return [a, skt()[1]]")
        belgi("lekin bir bo'lakdan ortiq oldinga ketmaydi", v2[0] == v2[1] and v2[0].startswith("10 480"), "%s" % v2)
        qoy(hol="oqilmoqda", qoldi=12000, jami=25000, qolgan_s=180, sana=kun)
        v = await w.js("await kutil(() => skf() === '52%'); return [!!$q('.sk')._shu, skt()[1]]")
        belgi("yangi ma'lumotda karta qayta qurilmaydi (halqa aylanishi uzilmaydi)", v == [True, "13 000 / 25 000 ta"], "%s" % v)
        qoy(hol="oqilmoqda", qoldi=7000000, jami=8045180, qolgan_s=36000, sana=kun)
        v = await w.js("await kutil(() => skf() === '12,9%'); const e = $q('.skh'), s = $q('.skh span'); return [skt()[1], skt()[2], s.offsetWidth <= 38, $q('#skan').scrollWidth <= $q('#skan').clientWidth]")
        await w.rasm("2_katta")
        belgi("juda katta bot: foizi o'ndan biri bilan, yozuvlar sig'adi", v == ["1 045 180 / 8 045 180 ta", "10,0 soat qoldi · hozir 12-mart 2025", True, True], "%s" % v)
        # --- tanaffus, uzilish
        qoy(hol="oqilmoqda", qoldi=9000, jami=25000, qolgan_s=4000, tin=540)
        v = await w.js("await kutil(() => skt()[0].startsWith('Telegram')); const a = [skt(), yur()]; await kut(2200); return [...a, skt()[2]]")
        await w.rasm("3_tanaffus")
        belgi("Telegram tanaffus so'rasa: qachon davom etishi aytiladi, halqa to'xtab turadi", v[0][0] == "Telegram tanaffus so'radi" and v[0][2] == "9 daqiqadan keyin o'zi davom etadi" and v[1] == "paused", "%s" % v)
        qoy(hol="oqilmoqda", qoldi=9000, jami=25000, qolgan_s=90, disk=True)
        v = await w.js("await kutil(() => skt()[0].startsWith('Disk')); const a = [skt(), yur()]; await kut(1500); return [...a, skt()[1], ska()]")
        belgi("kompyuter diski band bo'lsa ham shu yerda aytiladi, soni yurmaydi, to'xtatib turish mumkin", v == [["Disk band, kutilyapti", "16 000 / 25 000 ta", "bo'shashi bilan o'zi davom etadi"], "paused", "16 000 / 25 000 ta", "To'xtatib turish"], "%s" % v)
        qoy(hol="oqilmoqda", qoldi=9000, jami=25000, qolgan_s=4000, kutish=20)
        v = await w.js("await kutil(() => skt()[2].includes('soniya')); const a = skt()[2]; await kutil(() => /^1[5-8]/.test(skt()[2]), 6000); return [a, skt()[2]]")
        belgi("qisqa kutishda soniyalari sanab turiladi", v[0].startswith(("20", "19")) and v[1].startswith(("18", "17", "16", "15")), "%s" % v)
        qoy(hol="oqilmoqda", qoldi=9000, jami=25000, qolgan_s=400, aloqa=False)
        v = await w.js("await kutil(() => skt()[0] === 'Aloqa uzildi'); return [skt(), yur()]")
        belgi("aloqa uzilsa ham qayergacha o'qilgani ko'rinib turadi", v == [["Aloqa uzildi", "16 000 / 25 000 ta", "tiklansa o'zi davom etadi"], "paused"], "%s" % v)
        # --- to'xtatish va davom ettirish
        qoy(hol="oqilmoqda", qoldi=9000, jami=25000, qolgan_s=90, sana=kun)
        v = await w.js("""await kutil(() => ska() === "To'xtatib turish" && yur() === 'running'); $q('.sk > button:last-child').click(); await kutil(() => ska() === "O'qishni davom ettirish"); return [skt(), skf(), yur()]""")
        await w.rasm("4_toxtatilgan")
        x = await w.js("$q('.sk > button:last-child').click(); await kutil(() => ska() === \"To'xtatib turish\"); return yur()")
        belgi("to'xtatib turish va davom ettirish", v == [["O'qish to'xtatib turilibdi", "16 000 / 25 000 ta", "12-mart 2025 gacha yetdi"], "64%", "paused"] and x == "running" and buyruq == [("pauza", None), ("davom", None)], "%s %s" % (v, buyruq))
        # --- tor oyna: hech narsa kesilmaydi
        TOR = "const e = $q('.sk'), k = e.getBoundingClientRect(); return [e.scrollWidth <= e.clientWidth, [...e.querySelectorAll('.skm > *, button, .skh')].filter(x => !x.hidden && x.offsetWidth).every(x => { const r = x.getBoundingClientRect(); return r.left >= k.left && r.right <= k.right + .5 && (x.className === 'skh' || x.scrollWidth <= x.clientWidth + 1); }), Math.round(k.width), Math.round(k.height)]"
        v = []
        for en in (704, 960):
            await w.cdp("Emulation.setDeviceMetricsOverride", width=en, height=520, deviceScaleFactor=1, mobile=False)
            for bosh, k in (("Eski x", dict(hol="oqilmoqda", qoldi=7000000, jami=8045180, qolgan_s=36000, sana=kun)), ("O'qish to", dict(hol="pauza", qoldi=9000, jami=25000, gacha=kun)),
                            ("8", dict(hol="chegara", qoldi=0, jami=20000, eski=8045180, eski_s=90000, gacha=kun)), ("Telegram", dict(hol="oqilmoqda", qoldi=9000, jami=25000, qolgan_s=4000, tin=540))):
                qoy(**k)
                await w.js("await kutil(() => skt()[0].startsWith(%s)); await kut(60)" % json.dumps(bosh))
                v.append(await w.js(TOR))
                if en == 960:
                    await w.rasm("8_tor_%d" % (len(v) - 4))
        await w.cdp("Emulation.clearDeviceMetricsOverride")
        belgi("tor oynada ham yozuvlar sig'adi, tugma chetga chiqmaydi", all(x[0] and x[1] and x[3] <= 110 for x in v), "%s" % v)
        # --- izohi
        qoy(hol="oqilmoqda", qoldi=9000, jami=25000, qolgan_s=90, sana=kun)
        v = await w.js("await kutil(() => skt()[0].startsWith('Eski') && yur() === 'running'); $q('.skm').click(); await kutil(() => oy()); return oy()")
        await w.rasm("5_izoh")
        belgi("kartaning o'zi bosilsa nima bo'layotgani tushuntiriladi", v["s"] == "Eski xabarlar nega o'qiladi?" and len(v["m"]) == 4 and "sekundiga taxminan 100 ta" in v["m"][2] and "sekinlashmaydi" in v["m"][2] and v["t"] == ["Tarix faylini ochish…", "Tushunarli"], "%s" % v)
        await w.bos("Escape")
        qoy(hol="oqilmoqda", qoldi=9000, jami=25000, qolgan_s=4500, tez=False)
        v = await w.js("await kutil(() => !oy() && skt()[2].includes('soat') || skt()[2].includes('daqiqa')); await kut(1300); $q('.skm').click(); await kutil(() => oy()); const a = oy().m[2]; tug(document.body, 'Escape'); return a")
        belgi("eski usulda nega sekinligi aytiladi", "sekundiga 2 tadan" in v, "%s" % v)
        # --- chegara
        qoy(hol="chegara", qoldi=0, jami=20000, eski=8045180, eski_s=90000, tez=True, gacha=kun)
        v = await w.js("await kutil(() => skt()[0].includes('eskirog')); return [skt(), skf(), ska(), ($q('.xabarcha') || {innerText: ''}).innerText]")
        await w.rasm("6_chegara")
        belgi("o'qib bo'lingach faylga saqlash taklif qilinadi; eskirog'i borligi ko'rinib turadi", v[0] == ["8 045 180 ta eskirog'i o'qilmagan", "12-mart 2025 dan berisi o'qilgan"] and v[1:3] == ["", "O'qish…"] and "o'qib bo'lindi" in v[3] and "Faylga saqlash…" in v[3], "%s" % v)
        v = await w.js("$q('.sk > button:last-child').click(); await kutil(() => oy()); return oy()")
        await w.rasm("7_tanlov")
        belgi("qancha o'qish tanlanadi: har birining vaqti yonida", v["v"] == ["Yana 20 000 ta | 4 daqiqa", "Yana 100 000 ta | 19 daqiqa", "Yana 500 000 ta | 1,6 soat", "Hammasi: 8 045 180 ta | 25,0 soat"] and "12-mart 2025" in v["m"][0] and v["t"] == ["Bekor qilish"], "%s" % v)
        await w.js("$h('.tnv button')[1].click(); await kut(80)")
        qoy(hol="chegara", qoldi=0, jami=20000, eski=900, eski_s=12, gacha=kun)
        v = await w.js("await kutil(() => ska() === 'O\\'qish…'); $q('.sk > button:last-child').click(); await kutil(() => oy()); const a = oy().v; $q('.tnv button').click(); await kut(80); return a")
        belgi("tanlangani yuboriladi; oz qolgan bo'lsa bitta yo'l", v == ["Hammasi: 900 ta | 12 soniya"] and buyruq[2:] == [("yana", 100000), ("hammasi", None)], "%s %s" % (v, buyruq))
        qoy(hol="tugadi", tugadi=True, qoldi=0, eski=0)
        v = await w.js("await kutil(() => !$q('.sk')); return $q('#skan').innerText.trim().split('\\n').length")
        belgi("hammasi o'qilgach karta ketadi", v == 1, "%s" % v)
        await w.cdp("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        belgi("sahifada xato chiqmadi", not w.xato and not w.buyruq_xato, "%s %s" % (w.xato[:3], w.buyruq_xato[:3]))
    finally:
        await w.yop()
    b._bildir(())
    await r.cleanup()
    await b.toxta()
    print("NATIJA: %d/%d" % (sum(S.OK), len(S.OK)))


if __name__ == "__main__":
    asyncio.run(main())
