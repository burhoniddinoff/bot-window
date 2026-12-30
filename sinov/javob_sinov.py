# -*- coding: utf-8 -*-
"""«Javobsiz» bo'limi (odam yozgan, bot javob bermagan suhbatlar), «bot javob bermayapti» ogohlantirishi, kuzatuv so'zlari va
botning shu ilovadagi sozlamalari: baza, ichki qism, API va sahifa (ko'rinmas Edge).
SOXTA Telegram va sun'iy ma'lumot bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar bormaydi, almashish buferiga tegmaydi.
Ishlatish: python javob_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|javobsiz|kuzatuv]"""
import asyncio
import json
import os
import sys
import time

import aiohttp
from aiohttp import web

import belgi_sinov as S
import fayl_sinov as F                                         # sahifa yordamchilari
import tahrir_sinov as H                                       # xabarlarni yodda tutadigan soxta Telegram
import tugma_sinov as T                                        # haqiqiy klaviatura bosishlari
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "javobsiz", "kuzatuv")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 9001 + _N, 9377 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
HOZIR = int(time.time())


def eski(mid, i, matn, yosh, out=0, **k):
    """Bazaga to'g'ridan-to'g'ri yoziladigan xabar: `yosh` soniya oldin yozilgan."""
    return S.xb(mid, i, matn, out=out, date=int(time.time()) - yosh, **k)


# ================================================================ 1. baza
def baza_sinovi():
    yol = os.path.join(S.PAPKA, "jv.db")
    b = B.Baza(yol)
    c = B.och(yol)
    b.user_yoz([S.odam(i) for i in range(10)])
    b.guruh_yoz([{"id": 777, "title": "Guruh", "members": 5}]) if hasattr(b, "guruh_yoz") else None
    b.xabar_yoz([eski(1, 0, "salom", 500), eski(2, 0, "javob", 499, out=1),         # javob berilgan
                 eski(3, 1, "savol bor", 300),                                      # javobsiz
                 eski(4, 2, "hozirgina", 10),                                       # kutish muddati o'tmagan
                 eski(5, 3, "bloklagan", 400), eski(6, 4, "o'chirilgan", 400), eski(7, 5, "kerak emas", 400),
                 eski(8, 6, "arxivdagi", 400), eski(9, 7, "ovozsiz", 4000),
                 eski(10, 8, "xizmat", 400), eski(11, 8, "to'lov o'tdi", 399, kind="service"),
                 dict(eski(12, 0, "guruhda", 400), peer=-777)])
    b.toxtatgan_yoz(P[3], HOZIR - 100)
    b.ochirilgan([6])
    b.belgila([P[6]], "arxiv")
    b.belgila([P[7]], "ovozsiz", 1)
    b.c.commit()
    jv = lambda: sorted(P.index(x) for x in b.javobsizlar())  # noqa: E731
    a1 = jv()
    belgi("javobsiz: oxirgi xabari odamniki va bir daqiqadan beri javob yo'q (bloklagan, o'chirilgan xabar, guruh, yangi kelgani — kirmaydi)",
          a1 == [1, 5, 7] and B.sanoq(c)["javobsiz"] == 3 and B.suhbat(c, P[1])["jv"] == 1 and B.suhbat(c, P[0])["jv"] == 0
          and B.suhbat(c, P[2])["jv"] == 0, "%s %s" % (a1, B.sanoq(c)))
    r = B.suhbatlar(c, tur="javobsiz")
    belgi("«Javobsiz» bo'limi: ro'yxat, qatordagi belgi; boshqa bo'limlarda ham belgi bor",
          sorted(P.index(x["peer"]) for x in r["qatorlar"]) == [1, 5, 7] and r["jami"] == 3 and all(x["jv"] for x in r["qatorlar"])
          and {x["peer"]: x["jv"] for x in B.suhbatlar(c)["qatorlar"]}.get(P[1]) == 1 and {x["peer"]: x["jv"] for x in B.suhbatlar(c)["qatorlar"]}.get(-777) == 0
          and next(x for x in B.suhbatlar(c)["qatorlar"] if x["peer"] == P[0])["jv"] == 0)
    k1 = b.javob_kerakmas([P[5], P[0], 999])
    b.c.commit()
    a2 = jv()
    b.xabar_yoz([eski(20, 5, "yana yozdi", 70)])
    b.c.commit()
    a3 = jv()
    belgi("«javob kerak emas»: suhbat bo'limdan chiqadi, odam yana yozsa qaytadi", k1 == {P[0], P[5]} and a2 == [1, 7] and a3 == [1, 5, 7], "%s %s %s" % (k1, a2, a3))
    n1, n2, n3 = b.javob_kutgan(120), b.javob_kutgan(360), b.javob_kutgan(3600)
    belgi("ogohlantirish uchun sanoq: muddati yetganlari, ovozsiz suhbat kirmaydi, eng uzoq kutgani birinchi",
          n1[0] == 1 and n1[1]["peer"] == P[1] and n1[1]["text"] == "savol bor" and n1[1]["first_name"] == "Dilnoza" and n2 == (0, None) and n3 == (0, None), "%s" % (n1[0],))
    b.meta_yoz(ish=json.dumps([[4, 8], [1, 2]]))
    b.c.commit()
    a4 = jv()
    b.meta_yoz(ish="buzuq")
    b.c.commit()
    a5 = jv()
    b.meta_yoz(ish="[]")
    b.c.commit()
    belgi("hali o'qilmagan xabarlar oralig'idan pastdagi suhbat javobsiz deb ko'rsatilmaydi (javob o'sha oraliqda bo'lishi mumkin)",
          a4 == [5, 7] and a5 == [1, 5, 7], "%s %s" % (a4, a5))
    b.xabar_yoz([eski(21, 1, "bot javobi", 5, out=1)])
    k2 = b.javob_kerakmas()
    b.c.commit()
    belgi("bot javob bersa suhbat bo'limdan chiqadi; «hammasiga javob kerak emas»", k2 == {P[5], P[7]} and jv() == [] and B.sanoq(c)["javobsiz"] == 0, "%s" % k2)

    # --- kuzatuv so'zlari
    rx, asl = B.kuzat_re(["Admin", "to'lov", "pul qaytar"])
    mos = [B.kuzat_mos(rx, t) for t in ("Adminga yozdim", "badmin", "TOʻLOV qildim", "tolovni", "pul   qaytaring", "pulqaytar", "salom", "", None)]
    belgi("so'z xabardagi so'zning boshidan mos keladi; katta-kichik harf, apostrof turi va bo'shliqlar farq qilmaydi",
          mos == ["admin", None, "tolov", "tolov", "pul qaytar", None, None, None, None] and asl["tolov"] == "to'lov" and B.kuzat_re([])[0] is None, "%s" % mos)
    s1 = b.kuzat_yoz(["  to'lov ", "Admin", "admin", "ADMIN", "pul   qaytar", ""])
    b.c.commit()
    xt = [S.xato_matni(b.kuzat_yoz, y) for y in (["a"], ["x" * 41], ["s%d" % i for i in range(31)])]
    b.c.rollback()
    belgi("so'zlar ro'yxati: takrorlar tashlanadi, juda qisqa, juda uzun va 30 tadan ko'pi rad etiladi",
          s1 == ["to'lov", "Admin", "pul qaytar"] and B.kuzat_sozlar(c) == s1 and all(xt) and "2 ta" in xt[0] and "30" in xt[2], "%s / %s" % (s1, xt))
    b.xabar_yoz([eski(30, 0, "Toʻlov qildim, tekshiring", 5), eski(31, 1, "adminga aytaman", 3), eski(32, 2, "eski tolov", 200000), eski(33, 3, "badmin", 1),
                 eski(34, 4, "tolov haqida", 1, out=1), eski(35, 5, "pul qaytarilsin", 2, kind="service")])
    b.c.commit()
    r = B.suhbatlar(c, tur="kuzatuv")
    belgi("kiruvchi xabarda so'z uchrasa suhbat «Kuzatuv» ga tushadi: eng yangisi tepada, qatorda o'sha xabar; eski xabar «ko'rilgan» bo'lib tushadi; bot yozgani va xizmat xabari — yo'q",
          [(P.index(x["peer"]), x["kz"], x["text"], x["kuzat"], x.get("kuzatuv")) for x in r["qatorlar"]]
          == [(2, 0, "eski tolov", 32, 1), (1, 1, "adminga aytaman", 31, 1), (0, 1, "Toʻlov qildim, tekshiring", 30, 1)]
          and (r["sanoq"]["kuzatuv"], r["sanoq"]["kuzatuv_jami"], r["sanoq"]["kuzat_bor"]) == (2, 3, True), "%s" % [(P.index(x["peer"]), x["kz"], x["text"]) for x in r["qatorlar"]])
    belgi("uchragan so'z foydalanuvchi yozgan ko'rinishda qaytadi", (b.kuzat_soz("Assalomu alaykum, TOLOVNI qachon"), b.kuzat_soz("pul  qaytaring"), b.kuzat_soz("yo'q")) == ("to'lov", "pul qaytar", None))
    b.xabar_yoz([dict(eski(31, 1, "aytmayman", 3), edited=HOZIR), dict(eski(36, 6, "salom", 2))])
    b.xabar_yoz([dict(eski(36, 6, "salom, admin bormi", 2), edited=HOZIR)])
    b.c.commit()
    belgi("tahrirlangan xabarda so'z paydo bo'lsa ham ushlanadi", B.suhbat(c, P[6])["kz"] == 1 and B.suhbat(c, P[6])["kuzat"] == 36)
    k1 = b.kuzat_korildi([P[0], P[2], 999])
    b.c.commit()
    a1 = (B.sanoq(c)["kuzatuv"], B.suhbat(c, P[0])["kz"], B.suhbat(c, P[1])["kz"])
    k2 = b.kuzat_korildi()
    b.c.commit()
    belgi("ko'rildi: bittasi va hammasi", k1 == {P[0]} and a1 == (2, 0, 1) and k2 == {P[1], P[6]} and B.sanoq(c)["kuzatuv"] == 0, "%s %s %s" % (k1, a1, k2))
    b.xabar_yoz([eski(40, 0, "tolov yana", 2)])
    b.c.commit()
    b.kuzat_yoz(["admin", "salom"])
    b.c.commit()
    r = B.suhbatlar(c, tur="kuzatuv")
    q = {P.index(x["peer"]): (x["kz"], x["text"]) for x in r["qatorlar"]}
    belgi("so'zlar o'zgarsa hamma suhbat qayta belgilanadi: olib tashlangan so'znikilar chiqadi, yangi so'z topilgan eski xabarlar «ko'rilgan» bo'lib kiradi",
          q == {0: (0, "salom"), 6: (0, "salom, admin bormi")} and r["sanoq"]["kuzatuv"] == 0, "%s" % q)
    b.xabar_yoz([eski(41, 6, "admin!", 1)])
    b.c.commit()
    b.kuzat_yoz(["admin", "salom", "kino"])
    b.c.commit()
    belgi("so'z qo'shilganda ko'rilmagan xabar ko'rilmaganligicha qoladi", B.suhbat(c, P[6])["kz"] == 1 and B.sanoq(c)["kuzatuv"] == 1)
    b.kuzat_yoz([])
    b.c.commit()
    s = B.sanoq(c)
    belgi("so'zlar olib tashlansa bo'lim bo'shaydi", (s["kuzat_bor"], s["kuzatuv"], s["kuzatuv_jami"]) == (False, 0, 0) and B.suhbatlar(c, tur="kuzatuv")["jami"] == 0
          and b.kuzat is None)

    # --- «bot javob bergani o'qilgan» sozlamasi
    b.oqil_asos_qoy(41)
    b.xabar_yoz([eski(50, 0, "savol 1", 50), eski(51, 0, "savol 2", 49), eski(52, 1, "savol", 48), eski(53, 1, "bot javobi", 47, out=1),
                 eski(54, 2, "birinchi", 46), eski(55, 2, "javob", 45, out=1), eski(56, 2, "ikkinchi", 44)])
    b.c.commit()
    oq = lambda: tuple(B.suhbat(c, P[i])["oq"] for i in (0, 1, 2))  # noqa: E731
    a1, n1 = oq(), B.sanoq(c)["oqilmagan"]
    b.soz_yoz("oq_javob", 1)
    b.c.commit()
    a2, n2, kr = oq(), B.sanoq(c)["oqilmagan"], B.suhbat(c, P[2])["korilgan"]
    r = {P.index(x["peer"]) for x in B.suhbatlar(c, tur="oqilmagan")["qatorlar"]}
    b.belgila([P[1]], "oqilmadi")
    k = b.oqildi([P[2]])
    b.c.commit()
    belgi("«bot javob bergani o'qilgan»: bot javob bergan suhbat o'qilgan sanaladi, sanoqqa faqat javobdan keyingi xabarlar kiradi",
          a1 == (2, 1, 2) and n1 == 3 and a2 == (2, 0, 1) and n2 == 2 and r == {0, 2} and kr == 55 and k == {P[2]} and oq() == (2, 0, 0)
          and B.sanoq(c)["oqilmagan"] == 2 and B.sozlama(c)["oq_javob"] == 1, "%s %s %s %s %s" % (a1, n1, a2, n2, kr))
    b.soz_yoz("oq_javob", 0)
    xt = [S.xato_matni(b.soz_yoz, *y) for y in (("oq_javob", 5), ("yoq", 1), ("jv_ogoh", "x"), ("jv_ogoh", 3), ("kuzat", "abc"), ("kuzat", None))]
    b.soz_yoz("jv_ogoh", "5")
    b.c.commit()
    belgi("sozlama: noma'lum kalit va qiymat rad etiladi, to'g'risi saqlanadi", all(xt) and B.sozlama(c) == {"jv_ogoh": 5, "oq_javob": 0, "kuzat_bildir": 1, "kuzat": []}, "%s %s" % (xt, B.sozlama(c)))
    c.close()
    b.yop()


# ================================================================ 2. ichki qism
async def ichki_sinov(b, s):
    hodisa = []
    b.xabarchi = hodisa.append
    oxiri = b.baza.max_id()
    belgi("boshida javobsiz suhbat yo'q, sozlamalar oynaga beriladi", b.baza.javobsizlar() == set() and b.tola()["soz"] == {"jv_ogoh": 0, "oq_javob": 0, "kuzat_bildir": 1, "kuzat": []})
    # --- kuzatuvchi vazifa: javobsiz qolgan suhbat ro'yxatga o'zi chiqadi
    await b._h_yangi(kelgan(oxiri + 1, 2, "Salom, kimdir bormi?"))
    r0, a0 = b.rev, B.suhbat(b.oq, P[2])["jv"]
    for _ in range(60):
        if b.rev != r0:
            break
        await asyncio.sleep(0.1)
    belgi("xabar kelgan zahoti suhbat javobsiz emas; muddat o'tgach kuzatuvchi oynani o'zi yangilaydi",
          a0 == 0 and b.rev == r0 + 1 and await b.kut(r0) == [P[2]] and B.suhbat(b.oq, P[2])["jv"] == 1 and B.sanoq(b.oq)["javobsiz"] == 1, "%s %s" % (a0, b.rev - r0))
    r1 = b.rev
    await asyncio.sleep(1.2)
    belgi("o'zgarish bo'lmasa kuzatuvchi oynani bezovta qilmaydi", b.rev == r1 and hodisa[-1]["peer"] == P[2] and not hodisa[-1].get("majbur"))
    # --- ogohlantirish
    hodisa.clear()
    z = b.sozla("jv_ogoh", 2)
    b.baza.xabar_yoz([eski(oxiri + 2, 3, "Buyurtmam qani?", 200)])
    b.baza.c.commit()
    await asyncio.sleep(1.0)
    h1 = list(hodisa)
    belgi("bot belgilangan vaqt javob bermasa bitta ogohlantirish chiqadi (bildirishnoma rejimidan qat'i nazar)",
          z["jv_ogoh"] == 2 and len(h1) == 1 and h1[0]["majbur"] is True and h1[0]["bolim"] == "javobsiz" and h1[0]["peer"] == P[3]
          and h1[0]["sarlavha"] == "@sinov_bot javob bermadi: Malika Rahimova" and h1[0]["matn"] == "Buyurtmam qani?", "%s" % h1)
    b.baza.xabar_yoz([eski(oxiri + 3, 4, "Men ham kutyapman", 300)])
    b.baza.c.commit()
    await asyncio.sleep(1.0)
    belgi("javobsizlar ko'paysa ham ogohlantirish ketma-ket chiqavermaydi", len(hodisa) == 1)
    b._jv_vaqt = 0.0
    await asyncio.sleep(1.0)
    h2 = hodisa[-1]
    belgi("oradan vaqt o'tgach yangi ogohlantirish: nechta suhbat va eng uzoq kutgani", len(hodisa) == 2 and h2["sarlavha"] == "@sinov_bot javob bermayapti"
          and h2["matn"].startswith("2 ta suhbat javobsiz. Eng uzoq kutgani: Sardor Nazarov, 5 daqiqa") and h2["peer"] == P[4] and h2["bolim"] == "javobsiz", "%s" % h2)
    b.belgi("ovozsiz", [P[5]], 1)
    b.baza.xabar_yoz([eski(oxiri + 4, 5, "ovozsiz suhbatdan", 400)])
    b.baza.c.commit()
    b._jv_vaqt = 0.0
    await asyncio.sleep(1.0)
    belgi("ovozsiz suhbat ogohlantirishga sabab bo'lmaydi (bo'limda esa turadi)", len(hodisa) == 2 and P[5] in b.baza.javobsizlar())
    r0 = b.rev
    oz = b.belgi("javob_kerakmas", [P[3]])
    await b.yubor(P[4], "Uzr, hozir javob beraman")
    await asyncio.sleep(1.0)
    a1 = (len(hodisa), b._jv_aytilgan, sorted(P.index(x) for x in b.baza.javobsizlar()))
    b.belgi("javob_kerakmas", None)
    await asyncio.sleep(0.8)
    b.baza.xabar_yoz([eski(oxiri + 6, 6, "Yana bir savol", 130)])
    b.baza.c.commit()
    await asyncio.sleep(1.0)
    belgi("javob berilsa yoki «javob kerak emas» deyilsa hisob kamayadi; hammasi yopilgach yangi javobsiz suhbat yana darrov ogohlantiradi",
          oz == [P[3]] and b.rev > r0 and a1 == (2, 0, [2, 5]) and len(hodisa) == 3 and hodisa[-1]["peer"] == P[6] and "Bekzod" in hodisa[-1]["sarlavha"], "%s %s" % (a1, len(hodisa)))
    b.sozla("jv_ogoh", 0)
    b.baza.xabar_yoz([eski(oxiri + 7, 7, "Javob bering", 500)])
    b.baza.c.commit()
    await asyncio.sleep(1.0)
    belgi("ogohlantirish o'chirilgan bo'lsa chiqmaydi", len(hodisa) == 3 and b._jv_aytilgan == 0)
    b.belgi("javob_kerakmas", None)
    xt = [S.xato_matni(b.sozla, *y) for y in (("jv_ogoh", 7), ("nimadir", 1), ("kuzat", "x"))]
    belgi("noto'g'ri sozlama rad etiladi", all(xt), "%s" % xt)

    # --- kuzatuv so'zi uchraganda bildirishnoma
    hodisa.clear()
    r0 = b.rev
    z = b.sozla("kuzat", ["to'lov", "Admin"])
    belgi("kuzatuv so'zlari saqlanadi va oynaga bildiriladi", z["kuzat"] == ["to'lov", "Admin"] and b.rev == r0 + 1 and b.tola()["soz"]["kuzat"] == ["to'lov", "Admin"])
    await b._h_yangi(kelgan(oxiri + 10, 8, "Tolovni qildim, tekshirib bering"))
    await b._h_yangi(kelgan(oxiri + 11, 9, "Rahmat sizga"))
    await b._h_yangi(kelgan(oxiri + 12, 5, "ADMIN kerak"))                    # ovozsiz suhbat
    h = {x["peer"]: x for x in hodisa}
    belgi("so'z uchragan xabar alohida bildirishnoma bo'lib chiqadi (qaysi so'z va kimdan), oddiy xabar — odatdagidek, ovozsiz suhbatdan — yo'q",
          set(h) == {P[8], P[9]} and h[P[8]]["majbur"] is True and h[P[8]]["bolim"] == "kuzatuv" and h[P[8]]["sarlavha"] == "Kuzatuv «to'lov»: Otabek Sobirov"
          and h[P[8]]["matn"].startswith("Tolovni qildim") and not h[P[9]].get("majbur") and B.suhbat(b.oq, P[5])["kz"] == 1 and B.sanoq(b.oq)["kuzatuv"] == 2, "%s" % hodisa)
    hodisa.clear()
    b.sozla("kuzat_bildir", 0)
    await b._h_yangi(kelgan(oxiri + 13, 10, "admin bormi"))
    belgi("so'z uchrasa bildirishnoma o'chirilsa — oddiy xabar bo'lib keladi, suhbat baribir «Kuzatuv» da", len(hodisa) == 1 and not hodisa[0].get("majbur")
          and B.suhbat(b.oq, P[10])["kz"] == 1)
    oz = b.belgi("kuzat_korildi", [P[8]])
    a1 = B.sanoq(b.oq)["kuzatuv"]
    b.belgi("kuzat_korildi", None)
    belgi("ko'rilgan qilish: bittasi va hammasi", oz == [P[8]] and a1 == 2 and B.sanoq(b.oq)["kuzatuv"] == 0)
    b.sozla("kuzat", [])
    b.sozla("kuzat_bildir", 1)
    b.belgi("ovozsiz", [P[5]], 0)
    b.belgi("javob_kerakmas", None)
    b.xabarchi = None


async def api_sinovi(b, s):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None):
            async with (h.get(ASOS + yol) if body is None else h.post(ASOS + yol, json=body)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)

        s1, d1 = await J("/api/sozlama?bot=%d" % BOT)
        s2, d2 = await J("/api/sozlama", {"bot": BOT, "kalit": "kuzat", "qiymat": ["narx", "zarafshon"]})
        s3, d3 = await J("/api/suhbatlar?bot=%d&tur=kuzatuv" % BOT)
        s4, d4 = await J("/api/kut?bot=%d&rev=0" % BOT)
        belgi("API: sozlamani o'qish va yozish, «Kuzatuv» bo'limi, sozlamalar /api/kut javobida",
              (s1, s2, s3) == (200, 200, 200) and d1["soz"]["kuzat"] == [] and d2["soz"]["kuzat"] == ["narx", "zarafshon"] and d3["jami"] >= 4
              and d3["sanoq"]["kuzat_bor"] is True and d3["sanoq"]["kuzatuv"] == 0 and all(x["kuzatuv"] == 1 for x in d3["qatorlar"])
              and d4["soz"]["kuzat"] == ["narx", "zarafshon"], "%s %s" % (d2, d3.get("jami")))
        b.baza.xabar_yoz([eski(b.baza.max_id() + 1, 11, "API orqali savol", 100)])
        b.baza.c.commit()
        s1, d1 = await J("/api/suhbatlar?bot=%d&tur=javobsiz" % BOT)
        s2, d2 = await J("/api/belgi", {"bot": BOT, "amal": "javob_kerakmas", "peers": None})
        s3, d3 = await J("/api/suhbatlar?bot=%d&tur=javobsiz" % BOT)
        belgi("API: «Javobsiz» bo'limi va «hammasiga javob kerak emas»", (s1, s2) == (200, 200) and [x["peer"] for x in d1["qatorlar"]] == [P[11]]
              and d1["sanoq"]["javobsiz"] == 1 and d2 == {"ozgardi": [P[11]]} and d3["jami"] == 0, "%s %s" % (d1.get("jami"), d2))
        yomon = [{"bot": BOT, "kalit": "kuzat", "qiymat": "abc"}, {"bot": BOT, "kalit": "kuzat", "qiymat": ["a"]}, {"bot": BOT, "kalit": "jv_ogoh", "qiymat": 3},
                 {"bot": BOT, "kalit": "yoq", "qiymat": 1}, {"bot": BOT}, {"bot": 5, "kalit": "jv_ogoh", "qiymat": 2}]
        kod = [(await J("/api/sozlama", y))[0] for y in yomon]
        belgi("API: noto'g'ri sozlama so'rovlari rad etiladi", kod == [400, 400, 400, 400, 400, 404], "%s" % kod)
        await J("/api/sozlama", {"bot": BOT, "kalit": "kuzat", "qiymat": []})
    async with aiohttp.ClientSession() as h:
        async with h.post(ASOS + "/api/sozlama", json={"bot": BOT, "kalit": "jv_ogoh", "qiymat": 2}) as r:
            belgi("API: belgisiz (boshqa saytdan bo'lishi mumkin) so'rov rad etiladi", r.status == 403 and B.sozlama(b.oq)["jv_ogoh"] == 0)


# ================================================================ 3. sahifa
YORDAM = """
  window.chiplar = () => $h('#bolim button').filter(b => b.querySelector('.bln')).map(b => b.querySelector('.bln').textContent + (b.querySelector('.bls') ? ' ' + b.querySelector('.bls').textContent : '') + (b.classList.contains('joriy') ? '*' : ''));
  window.chip = nom => $h('#bolim button').find(b => b.querySelector('.bln') && b.querySelector('.bln').textContent === nom);
  window.qatorlar = () => $h('#royxat .qator').map(q => q.querySelector('.qism').textContent.split(' ')[0]);
  window.ustt = () => $h('#royxat .royxatust button').map(b => b.textContent);
  window.sozb = () => $h('#sozq .sbolim h4').map(e => e.textContent);
  window.sozk = nom => $h('#sozq .katak').find(k => k.querySelector('b').textContent.startsWith(nom));
"""


class Sahifa(T.Sahifa):
    pass


async def q_javobsiz(w, b, s):
    qosh = H.qoshuvchi(b, s)
    oxiri = b.baza.max_id()
    belgi("sahifa ochildi", await w.bor())
    v = await w.js("return {ch: chiplar(), ik: $h('.qikon.jv').length}")
    belgi("javobsiz suhbat bo'lmasa bo'lim ko'rinmaydi", v == {"ch": ["Hammasi*", "O'qilmagan"], "ik": 0}, "%s" % v)
    k = kelgan(oxiri + 1, 2, "Salom, kimdir bormi?")
    s.xabar[oxiri + 1] = k.message
    await b._h_yangi(k)
    v0 = await w.js("await kutil(() => qat('Jasur').textContent.includes('kimdir bormi')); return chiplar()")
    v = await w.js("await kutil(() => chip('Javobsiz'), 9000); const q = qat('Jasur'); return {ch: chiplar(), ik: !!q.querySelector('.qikon.jv'), izoh: (q.querySelector('.qikon.jv') || {}).title, boshqa: $h('.qikon.jv').length, "
                   "rang: getComputedStyle(chip('Javobsiz').querySelector('.bls')).backgroundColor !== getComputedStyle(chip(\"O'qilmagan\").querySelector('.bls')).backgroundColor}")
    belgi("xabar kelgach bir oz kutilsa «Javobsiz 1» o'zi paydo bo'ladi, qatorda soat belgisi", v0 == ["Hammasi*", "O'qilmagan 1"]
          and v == {"ch": ["Hammasi*", "O'qilmagan 1", "Javobsiz 1"], "ik": True, "izoh": "Bot javob bermagan", "boshqa": 1, "rang": True}, "%s %s" % (v0, v))
    b.baza.xabar_yoz([eski(oxiri + 2, 3, "Buyurtmam qani?", 200), eski(oxiri + 3, 5, "Narxini ayting", 300)])
    b.baza.c.commit()
    b._bildir({P[3], P[5]})
    v = await w.js("await kutil(() => chiplar().includes('Javobsiz 3')); chip('Javobsiz').click(); await kutil(() => qatorlar().length === 3 && chiplar().includes('Javobsiz 3*')); "
                   "return {q: qatorlar(), ust: ustt(), izoh: chip('Javobsiz').title}")
    belgi("bo'lim ochiladi: faqat javobsiz suhbatlar, eng oxirgi yozgani tepada, tepada «Hammasiga javob kerak emas»",
          v == {"q": ["Jasur", "Malika", "Nigora"], "ust": ["Hammasiga javob kerak emas"], "izoh": "Odam yozgan, bot hali javob bermagan suhbatlar"}, "%s" % v)
    await w.rasm("javobsiz")
    v = await w.js("ong(qat('Malika')); await kut(40); const m = bandlar()[0]; band('Javob kerak emas').click(); await kutil(() => qatorlar().length === 2); return {m, q: qatorlar(), ch: chiplar()}")
    belgi("o'ng tugma menyusi: «Javob kerak emas» — suhbat bo'limdan chiqadi", "Javob kerak emas" in v["m"] and v["m"].index("Javob kerak emas") == 1
          and v["q"] == ["Jasur", "Nigora"] and "Javobsiz 2*" in v["ch"], "%s" % v)
    qosh(oxiri + 10, 2, "Ha, eshitaman")
    v = await w.js("await kutil(() => qatorlar().length === 1); return {q: qatorlar(), ch: chiplar()}")
    belgi("bot javob bersa suhbat o'zi chiqib ketadi", v == {"q": ["Nigora"], "ch": ["Hammasi", "O'qilmagan 3", "Javobsiz 1*"]}, "%s" % v)
    v = await w.js("await och('Nigora'); $q('#sbosh .ikon:last-child').click(); await kut(40); const m = bandlar()[0]; tug($q('.km'), 'Escape'); return m")
    belgi("ochiq suhbat menyusida ham «Javob kerak emas» bor", "Javob kerak emas" in (v or []), "%s" % v)
    v = await w.js("ustt(); $h('#royxat .royxatust button')[0].click(); await kutil(() => savol()); const sv = savol(), mt = $h('.parda').pop().querySelector('p').textContent; "
                   "$h('.parda .tugma').find(t => t.textContent === 'Bekor qilish').click(); await kut(60); const q1 = qatorlar(); "
                   "$h('#royxat .royxatust button')[0].click(); await kutil(() => savol()); $h('.parda .tugma').find(t => t.textContent === 'Javob kerak emas').click(); "
                   "await kutil(() => !qatorlar().length); return {sv, mt, q1, q: qatorlar(), ch: chiplar(), bosh: ($q('.royxatbosh') || {}).textContent, ust: ustt()}")
    belgi("«Hammasiga javob kerak emas»: avval so'raydi, keyin bo'lim bo'shaydi (bo'lim ochiq turgani uchun yo'qolmaydi)",
          isinstance(v, dict) and v["sv"][0] == "Hammasiga javob kerak emas" and "1 ta suhbat" in v["mt"] and v["q1"] == ["Nigora"] and v["q"] == []
          and v["ch"] == ["Hammasi", "O'qilmagan 2", "Javobsiz*"] and v["bosh"] == "Javobsiz suhbat yo'q: bot hammaga javob bergan." and v["ust"] == [], "%s" % v)
    v = await w.js("chip('Hammasi').click(); await kutil(() => chiplar().includes('Hammasi*')); return chiplar()")
    belgi("boshqa bo'limga o'tilsa bo'sh «Javobsiz» yo'qoladi", v == ["Hammasi*", "O'qilmagan 2"], "%s" % v)
    # --- klaviatura: bo'limlar orasida yurish
    b.baza.xabar_yoz([eski(oxiri + 20, 6, "Yana savol", 90)])
    b.baza.c.commit()
    b._bildir({P[6]})
    await w.js("await kutil(() => chiplar().includes('Javobsiz 1'))")
    await w.bos("Ctrl+Shift+ArrowDown*2")
    v1 = await w.js("await kutil(() => chiplar().includes('Javobsiz 1*') && qatorlar().length === 1); return [chiplar(), qatorlar()]")
    await w.bos("Ctrl+Digit1")
    v2 = await w.js("await kutil(() => chiplar().includes('Hammasi*')); return chiplar()")
    await w.bos("Ctrl+Digit3")
    v3 = await w.js("await kutil(() => chiplar().includes('Javobsiz 1*')); return chiplar()")
    belgi("Ctrl+Shift+↓ va Ctrl+raqam «Javobsiz» ga ham o'tadi", v1 == [["Hammasi", "O'qilmagan 3", "Javobsiz 1*"], ["Bekzod"]] and v2[0] == "Hammasi*" and v3[2] == "Javobsiz 1*", "%s %s %s" % (v1, v2, v3))
    # --- sozlamalar
    v = await w.js("$q('#menyut') ? $q('#menyut').click() : $h('.ikon').find(b => b.title === 'Botlar va sozlamalar').click(); await kut(60); $h('.menyu button, #menyu button').find(b => b.textContent === 'Sozlamalar').click(); "
                   "await kutil(() => sozb().length >= 3); return {b: sozb(), sel: !!$q('#jvogoh'), k: !!sozk('Bot javob bergan'), b2: !!sozk(\"So'z uchrasa\"), kzt: ($q('#kzt') || {}).textContent}")
    belgi("sozlamalarda «Javobsiz suhbatlar» va «Kuzatuv so'zlari» bo'limlari bor (bildirishnomaga oid qismlari faqat ilova oynasida)",
          isinstance(v, dict) and v["b"] == ["Ko'rinish", "Javobsiz suhbatlar — @sinov_bot", "Kuzatuv so'zlari — @sinov_bot", "Yozishmalar tarixi", "Belgilar zaxirasi", "Yuklangan rasm va fayllar"]
          and v["sel"] is False and v["k"] and not v["b2"] and v["kzt"] == "So'z qo'shish…", "%s" % v)
    await w.rasm("javob_sozlama")
    qosh(oxiri + 30, 1, "Savolingizga javob")                       # Dilnoza: odam yozgan (o'qilmagan), keyin bot javob bergan
    b.baza.xabar_yoz([eski(oxiri + 29, 1, "Dilnozaning savoli", 30)])
    b.baza.c.commit()
    b._bildir({P[1]})
    v1 = await w.js("await kutil(() => chiplar().includes(\"O'qilmagan 4\")); return chiplar()")
    # o'qilmaganlar: Jasur va Dilnoza (bot javob bergan), Malika (javob kerak emas deyilgan, lekin ochilmagan), Bekzod (javobsiz)
    v = await w.js("sozk('Bot javob bergan').querySelector('input').click(); await kutil(() => chiplar().includes(\"O'qilmagan 2\")); const a = chiplar(); const bel = sozk('Bot javob bergan').querySelector('input').checked; "
                   "sozk('Bot javob bergan').querySelector('input').click(); await kutil(() => chiplar().includes(\"O'qilmagan 4\")); return {a, bel, b: chiplar(), bel2: sozk('Bot javob bergan').querySelector('input').checked}")
    belgi("«Bot javob bergan suhbatlar o'qilgan hisoblansin»: yoqilsa o'qilmaganlar ichida faqat bot javobsiz qoldirganlari qoladi, o'chirilsa qaytadi",
          isinstance(v, dict) and v1[1] == "O'qilmagan 4" and v["a"][1] == "O'qilmagan 2" and v["bel"] is True and v["b"][1] == "O'qilmagan 4" and v["bel2"] is False, "%s %s" % (v1, v))
    await w.js("$q('#sozq')._yop()")


async def q_kuzatuv(w, b, s):
    oxiri = b.baza.max_id()
    belgi("sahifa ochildi", await w.bor())
    v = await w.js("ong(chip('Hammasi')); await kut(40); const m = bandlar()[0]; band(\"Kuzatuv so'zlari…\").click(); await kutil(() => $q('.parda textarea')); "
                   "return {ch: chiplar(), m, sar: $q('.parda h3').textContent, izoh: $q('.parda p').textContent, fokus: document.activeElement === $q('.parda textarea')}")
    belgi("so'z kiritilmagan bo'lsa «Kuzatuv» bo'limi yo'q; so'zlar oynachasi bo'lim menyusidan ochiladi",
          isinstance(v, dict) and v["ch"] == ["Hammasi*", "O'qilmagan"] and v["m"] == ["Yangi jild…", "Kuzatuv so'zlari…"] and v["sar"] == "Kuzatuv so'zlari"
          and "Har qatorga bitta" in v["izoh"] and v["fokus"], "%s" % v)
    await w.rasm("kuzatuv_sozlar")
    v = await w.js("const t = $q('.parda textarea'); yoz(t, 'a\\nnarx'); $h('.parda .tugma').find(x => x.textContent === 'Saqlash').click(); "
                   "await kutil(() => xabarcha().includes('2 ta harf')); const x = xabarcha(); await kutil(() => $q('.parda textarea')); return {x, qiymat: ($q('.parda textarea') || {}).value, ch: chiplar()}")
    belgi("noto'g'ri so'z rad etiladi, yozilgani yo'qolmaydi", isinstance(v, dict) and "kamida 2 ta harf" in v["x"] and v["qiymat"] == "a\nnarx" and v["ch"] == ["Hammasi*", "O'qilmagan"], "%s" % v)
    v = await w.js("toza(); const t = $q('.parda textarea'); yoz(t, 'narx, Tolov\\n  pul qaytar \\nNARX'); tug(t, 'Enter', {ctrlKey: true}); await kutil(() => chip('Kuzatuv')); "
                   "return {x: xabarcha(), ch: chiplar(), parda: $h('.parda').length}")
    belgi("so'zlar saqlanadi (vergul yoki yangi qator bilan, takrori tashlanadi), «Kuzatuv» bo'limi paydo bo'ladi — eski xabarlar sanoqni oshirmaydi",
          v == {"x": "Saqlandi: 3 ta so'z", "ch": ["Hammasi*", "O'qilmagan", "Kuzatuv"], "parda": 0} and B.kuzat_sozlar(b.oq) == ["narx", "Tolov", "pul qaytar"], "%s" % v)
    kutilgan = sorted(n.split(" ")[0] for i, n in enumerate(S.ISMLAR) if any((n2 + i) % 4 == 1 for n2 in (0, 2, 4)))
    v = await w.js("chip('Kuzatuv').click(); await kutil(() => chiplar().includes('Kuzatuv*') && ustt().length); return {q: qatorlar().sort(), ust: ustt(), nuqta: $h('#royxat .soni.nuqta').length, "
                   "matn: [...new Set($h('#royxat .qator .parcha').map(e => e.textContent))]}")
    belgi("bo'limda so'z uchragan eski suhbatlar turadi: qatorda o'sha xabar, «yangi» belgisisiz; tepada «So'zlar…»",
          isinstance(v, dict) and v["q"] == kutilgan and v["ust"] == ["So'zlar…"] and v["nuqta"] == 0 and v["matn"] == ["Narxi qancha?"], "%s / %s" % (v, kutilgan))
    k = kelgan(oxiri + 1, 9, "Assalomu alaykum. Toʻlovni qildim, tekshirib bering")
    s.xabar[oxiri + 1] = k.message
    await b._h_yangi(k)
    k = kelgan(oxiri + 2, 9, "Kutyapman")
    s.xabar[oxiri + 2] = k.message
    await b._h_yangi(k)
    v = await w.js("await kutil(() => chiplar().includes('Kuzatuv 1*')); const q = $q('#royxat .qator'); return {ch: chiplar(), birinchi: qatorlar()[0], matn: q.querySelector('.parcha').textContent, "
                   "nuqta: !!q.querySelector('.soni.nuqta'), ust: ustt()}")
    belgi("yangi xabarda so'z uchradi: «Kuzatuv 1», suhbat tepada, qatorda oxirgi xabar emas — so'z uchragan xabar",
          v == {"ch": ["Hammasi", "O'qilmagan 1", "Kuzatuv 1*"], "birinchi": "Gulnora", "matn": "Assalomu alaykum. Toʻlovni qildim, tekshirib bering", "nuqta": True,
                "ust": ["So'zlar…", "Hammasini ko'rilgan qilish"]}, "%s" % v)
    await w.rasm("kuzatuv")
    v = await w.js("chip('Hammasi').click(); await kutil(() => chiplar().includes('Hammasi*') && qatorlar().length === 16 && !ustt().length); const q = qat('Gulnora'); "
                   "const r = {koz: !!q.querySelector('.qikon.kz'), matn: q.querySelector('.parcha').textContent, boshqa: $h('.qikon.kz').length}; ong(q); await kut(40); r.m = bandlar()[0]; tug($q('.km'), 'Escape'); return r")
    belgi("boshqa bo'limlarda ham qatorda ko'z belgisi va menyuda «Kuzatuvda ko'rilgan qilish» bor", isinstance(v, dict) and v["koz"] and v["matn"] == "Kutyapman" and v["boshqa"] == 1
          and "Kuzatuvda ko'rilgan qilish" in v["m"], "%s" % v)
    v = await w.js("chip('Kuzatuv').click(); await kutil(() => chiplar().includes('Kuzatuv 1*') && ustt().length && qatorlar()[0] === 'Gulnora'); $q('#royxat .qator').click(); "
                   "await kutil(() => $q('#sbosh') && $q('#sbosh').textContent.includes('Gulnora') && xab('Toʻlovni qildim')); await kutil(() => chiplar().includes('Kuzatuv*')); "
                   "const e = xab('Toʻlovni qildim'), r = e.getBoundingClientRect(), k = $q('#xabarlar').getBoundingClientRect(); "
                   "return {ch: chiplar(), korinadi: r.top >= k.top - 2 && r.bottom <= k.bottom + 2, nuqta: $h('#royxat .soni.nuqta').length, birinchi: qatorlar()[0]}")
    belgi("qator bosilsa yozishma so'z uchragan xabar joyidan ochiladi va belgi olinadi (suhbat bo'limda qoladi)",
          isinstance(v, dict) and "Kuzatuv*" in v["ch"] and v["korinadi"] and v["nuqta"] == 0 and v["birinchi"] == "Gulnora", "%s" % v)
    for n, (i, matn) in enumerate(((10, "pul  qaytaring iltimos"), (11, "narxi qancha boʻladi"), (12, "badnarx"))):
        k = kelgan(oxiri + 5 + n, i, matn)
        s.xabar[oxiri + 5 + n] = k.message
        await b._h_yangi(k)
    v = await w.js("await kutil(() => chiplar().includes('Kuzatuv 2*')); const q0 = qatorlar().slice(0, 2); ong(qat('Sherzod')); await kut(40); band(\"Kuzatuvda ko'rilgan qilish\").click(); "
                   "await kutil(() => chiplar().includes('Kuzatuv 1*')); const ch = chiplar(); $h('#royxat .royxatust button')[1].click(); await kutil(() => chiplar().includes('Kuzatuv*')); "
                   "return {q0, ch, ch2: chiplar(), ust: ustt(), nuqta: $h('#royxat .soni.nuqta').length}")
    belgi("ibora va so'z boshi mos kelgan xabarlar ushlanadi (so'z o'rtasidagisi — yo'q); «ko'rilgan qilish» bittasiga va hammasiga",
          isinstance(v, dict) and v["q0"] == ["Madina", "Sherzod"] and "Kuzatuv 1*" in v["ch"] and "Kuzatuv*" in v["ch2"] and v["ust"] == ["So'zlar…"] and v["nuqta"] == 0
          and B.suhbat(b.oq, P[12])["kuzat"] is None, "%s" % v)
    # --- sozlamalar oynasidan
    v = await w.js("$h('.ikon').find(b => b.title === 'Botlar va sozlamalar').click(); await kut(60); $h('button').find(b => b.textContent === 'Sozlamalar').click(); "
                   "await kutil(() => $q('#kzsoz')); const r = {soz: $q('#kzsoz').textContent, t: $q('#kzt').textContent}; $q('#kzt').click(); await kutil(() => $h('.parda textarea').length); "
                   "r.qiymat = $q('.parda textarea').value; yoz($q('.parda textarea'), 'zarafshon'); $h('.parda').pop().querySelector('.tugma.asosiy').click(); "
                   "await kutil(() => $q('#kzsoz') && $q('#kzsoz').textContent === 'zarafshon'); r.soz2 = $q('#kzsoz').textContent; $q('#sozq')._yop(); await kutil(() => qatorlar().length === 1); "
                   "r.q = qatorlar(); r.matn = $q('#royxat .qator .parcha').textContent; return r")
    belgi("sozlamalarda so'zlar ko'rinadi va o'zgartiriladi: ro'yxat yangi so'zlarga qarab qayta tuziladi",
          v == {"soz": "narx, Tolov, pul qaytar", "t": "So'zlarni o'zgartirish…", "qiymat": "narx\nTolov\npul qaytar", "soz2": "zarafshon", "q": ["Aziz"], "matn": "zarafshon haqida savol"}, "%s" % v)
    v = await w.js("toza(); $h('#royxat .royxatust button')[0].click(); await kutil(() => $q('.parda textarea')); yoz($q('.parda textarea'), ''); $h('.parda .tugma').find(x => x.textContent === 'Saqlash').click(); "
                   "await kutil(() => chiplar().includes('Hammasi*') && qatorlar().length); return {ch: chiplar(), x: xabarcha(), n: qatorlar().length}")
    belgi("so'zlar o'chirilsa bo'lim yo'qoladi va «Hammasi» ga qaytiladi", isinstance(v, dict) and v["ch"][0] == "Hammasi*" and not any(x.startswith("Kuzatuv") for x in v["ch"]) and v["x"] == "Kuzatuv so'zlari olib tashlandi"
          and v["n"] == len(P), "%s" % v)


async def main():
    os.makedirs(S.PAPKA)
    if S.QISM == "ichki":
        baza_sinovi()
    B.JAVOB_KUT, tg.JV_TEK = 2, 0.3                # bundan keyin daqiqalab kutilmaydi: ikki soniyada «javobsiz»
    b, s = H.yangi_bot()
    b._vaz.append(asyncio.ensure_future(b._qorovul("javobsiz", b._jv_vaz)))
    if S.QISM == "ichki":
        await ichki_sinov(b, s)
    il = I.Ilova(S.PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await api_sinovi(b, s)
    elif S.EDGE:
        w = Sahifa()
        await w.och()
        for y in (F.YORDAM, T.YORDAM, H.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await {"javobsiz": q_javobsiz, "kuzatuv": q_kuzatuv}[S.QISM](w, b, s)
            v = await w.js("return {xato: window.__xato, xss: window.XSS === undefined, obyekt: document.body.innerText.includes('[object ')}")
            belgi("skript va CSP xatosi yo'q", v == {"xato": [], "xss": True, "obyekt": False} and not w.buyruq_xato, "%s %s" % (v, w.buyruq_xato))
        finally:
            await w.yop()
    else:
        print("OGOH: Edge topilmadi — sahifa sinovi o'tkazib yuborildi")
    b._bildir(())                          # kutib turgan so'rov darrov tugaydi: yopilish 25 soniya kutmaydi
    await r.cleanup()
    await b.toxta()
    print("NATIJA: %d/%d" % (sum(S.OK), len(S.OK)))


if __name__ == "__main__":
    if S.QISM:
        asyncio.run(main())
    else:
        sys.exit(S.hammasi(__file__, QISMLAR))
