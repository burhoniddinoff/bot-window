# -*- coding: utf-8 -*-
"""So'rovnoma: yuborish (oddiy, ochiq ovozli, bir nechta javobli, viktorina), natijaning yangilanishi, qo'lda yangilash va
yopish — ichki qism, API va sahifa (ko'rinmas Edge).
SOXTA Telegram va sun'iy ma'lumot bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar bormaydi, almashish buferiga tegmaydi.
Ishlatish: python sorov_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|sahifa]"""
import asyncio
import copy
import datetime
import json
import os
import sys

import aiohttp
from aiohttp import web
from telethon import errors, types

import belgi_sinov as S
import fayl_sinov as F                                         # sahifa yordamchilari
import tahrir_sinov as H                                       # xabarlarni yodda tutadigan soxta Telegram
import tugma_sinov as T                                        # haqiqiy klaviatura bosishlari
import uzat_sinov as U
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
E = I.E
QISMLAR = ("ichki", "sahifa")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 9021 + _N, 9397 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
UTC = datetime.timezone.utc


def tm(t):
    return types.TextWithEntities(text=t, entities=[])


class Telegram(H.Telegram):
    """So'rovnomani haqiqiysi kabi qabul qiladi: chegaralarni tekshiradi, yangi raqam beradi, ovozlarni sanaydi, yopadi.
    Yuborilgan zahoti natijani ham, to'g'ri javobni ham qaytarmaydi (oshkor=True bo'lmasa) — ilova o'zi eslab qolishi kerak."""

    def __init__(self):
        super().__init__()
        self.sn, self.pid, self.oshkor, self.kelgan_sorov = {}, 6100000000000000000, False, []

    def media_qil(self, m):
        if not isinstance(m, types.InputMediaPoll):
            return super().media_qil(m)
        p, n = m.poll, len(m.poll.answers)
        assert p.id == 0 and not p.closed and p.hash == 0
        matn = [a.text.text for a in p.answers]
        if not 1 <= len(p.question.text) <= 300:
            raise errors.PollQuestionInvalidError(request=None)
        if not 2 <= n <= 12 or len({bytes(a.option) for a in p.answers}) != n:
            raise errors.PollAnswersInvalidError(request=None)
        if any(not 1 <= len(t) <= 100 for t in matn):
            raise errors.PollAnswerInvalidError(request=None)
        if len({t.casefold() for t in matn}) != n:
            raise errors.PollOptionDuplicateError(request=None)
        if p.quiz:
            if p.multiple_choice:
                raise errors.QuizMultipleInvalidError(request=None)
            if not m.correct_answers:
                raise errors.QuizCorrectAnswersEmptyError(request=None)
            if len(m.correct_answers) > 1:
                raise errors.QuizCorrectAnswersTooMuchError(request=None)
            if not 0 <= m.correct_answers[0] < n:
                raise errors.QuizCorrectAnswerInvalidError(request=None)
        else:
            assert not m.correct_answers and not m.solution
        assert m.solution is None or (len(m.solution) <= 200 and m.solution.count("\n") <= 2)
        self.pid += 1
        yangi = types.Poll(id=self.pid, question=p.question, answers=list(p.answers), hash=0, public_voters=p.public_voters,
                           multiple_choice=p.multiple_choice, quiz=p.quiz)
        self.sn[self.pid] = {"poll": yangi, "ovoz": [0] * n, "jami": 0, "togri": list(m.correct_answers or []), "izoh": m.solution, "mid": None}
        self.kelgan_sorov.append(m)
        return self.media_poll(self.pid, True)

    def natija(self, pid, kam=False):
        d = self.sn[pid]
        if kam and not self.oshkor:
            return types.PollResults(min=True)
        ochiq = self.oshkor or d["poll"].closed
        return types.PollResults(results=[types.PollAnswerVoters(option=a.option, voters=d["ovoz"][i], correct=True if ochiq and i in d["togri"] else None)
                                          for i, a in enumerate(d["poll"].answers)], total_voters=d["jami"], solution=d["izoh"] if ochiq else None)

    def media_poll(self, pid, kam=False):
        return types.MessageMediaPoll(poll=copy.deepcopy(self.sn[pid]["poll"]), results=self.natija(pid, kam))

    def yubor(self, req, q, matnlar, ridlar):
        oldin = self.keyingi
        try:
            return super().yubor(req, q, matnlar, ridlar)
        finally:
            if self.keyingi > oldin and isinstance(q[0], types.InputMediaPoll):          # Telegram'da ham turadi: keyin yopiladi, qayta o'qiladi
                m = self.ketgan[-1]["media"][0]
                self.xabar[self.keyingi] = types.Message(id=self.keyingi, peer_id=types.PeerUser(req.peer.user_id), out=True, message="", media=copy.deepcopy(m),
                                                         date=datetime.datetime.now(UTC))
                self.sn[m.poll.id]["mid"] = self.keyingi

    def ovoz(self, pid, *variantlar, toliq=True):
        """Kimdir ovoz berdi. Qaytaradi: botga keladigan yangilanish (toliq=False — so'rovnomaning o'zisiz, faqat natija)."""
        d = self.sn[pid]
        for i in variantlar:
            d["ovoz"][i] += 1
        d["jami"] += 1
        if d["mid"] in self.xabar:
            self.xabar[d["mid"]].media = self.media_poll(pid)
        return types.UpdateMessagePoll(poll_id=pid, results=self.natija(pid), poll=copy.deepcopy(d["poll"]) if toliq else None)

    def tahrirla(self, req):
        if not isinstance(req.media, types.InputMediaPoll):
            return super().tahrirla(req)
        m, d = self.xabar.get(req.id), self.sn.get(req.media.poll.id)
        if m is None or d is None or d["mid"] != req.id:
            raise errors.MessageIdInvalidError(request=req)
        if not m.out:
            raise errors.MessageAuthorRequiredError(request=req)
        assert req.media.poll.closed and not req.message and not req.media.poll.answers
        if d["poll"].closed:
            raise errors.MessageNotModifiedError(request=req)
        d["poll"].closed = True
        m.media = self.media_poll(d["poll"].id)
        self.tahrir.append(req)
        self.pts += 1
        return types.Updates(updates=[types.UpdateEditMessage(message=copy.deepcopy(m), pts=self.pts, pts_count=1)], users=[], chats=[],
                             date=datetime.datetime.now(UTC), seq=0)


def qator(b, mid):
    r = b.baza.c.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    return None if r is None else dict(r, info=B._j(r["info"]))


async def xato_a(kutilgan):
    """Kutilgan — korutina; qaytaradi: Xato matni (xato chiqmasa None)."""
    try:
        await kutilgan
    except B.Xato as e:
        return str(e)
    return None


# ================================================================ 1. ichki qism
async def ichki_sinov(b, s):
    # --- yuborish
    n0, r0 = len(s.ketgan), b.rev
    mid = await b.sorovnoma(P[1], "  Qaysi kuni kelasiz?  ", ["Shanba", " Yakshanba ", "Kela   olmayman"])
    x, m = qator(b, mid), s.kelgan_sorov[-1]
    belgi("so'rovnoma yuboriladi: savol va variantlar tozalanib ketadi, har variantning o'z belgisi bor, odatda anonim",
          len(s.ketgan) == n0 + 1 and s.ketgan[-1]["peer"] == P[1] and s.ketgan[-1]["matn"] == [""] and m.poll.question.text == "Qaysi kuni kelasiz?"
          and [(a.text.text, a.option) for a in m.poll.answers] == [("Shanba", b"0"), ("Yakshanba", b"1"), ("Kela olmayman", b"2")]
          and m.poll.public_voters is None and m.poll.multiple_choice is None and m.poll.quiz is None and m.correct_answers is None and m.solution is None,
          "%s" % (m.to_dict() if m else None))
    pid = s.ketgan[-1]["media"][0].poll.id
    belgi("yuborilgan so'rovnoma bazada: turi, savoli, variantlari va raqami; natija hali noma'lum (ovozlar soni bo'sh)",
          x is not None and x["out"] == 1 and x["peer"] == P[1] and x["kind"] == "poll" and not x["text"]
          and x["info"] == {"q": "Qaysi kuni kelasiz?", "pid": str(pid), "v": [["Shanba", None, "30"], ["Yakshanba", None, "31"], ["Kela olmayman", None, "32"]]}
          and b.rev > r0, "%s" % (x and x["info"]))

    mid2 = await b.sorovnoma(P[1], "Qaysi tillarni bilasiz?", ["O'zbek", "Rus", "Ingliz"], anonim=False, kop=True, javob=mid)
    x2, m2 = qator(b, mid2), s.kelgan_sorov[-1]
    belgi("ochiq ovozli, bir nechta javobli so'rovnoma; javob tariqasida ham yuboriladi",
          m2.poll.public_voters is True and m2.poll.multiple_choice is True and m2.poll.quiz is None and s.ketgan[-1]["javob"] == mid and x2["reply_to"] == mid
          and x2["info"].get("ochiq") == 1 and x2["info"].get("kop") == 1 and "quiz" not in x2["info"], "%s %s" % (x2 and x2["info"], x2 and x2["reply_to"]))

    mid3 = await b.sorovnoma(P[2], "O'zbekiston poytaxti?", ["Samarqand", "Toshkent", "Buxoro"], togri=1, izoh="  1930-yildan beri\npoytaxt  ")
    x3, m3 = qator(b, mid3), s.kelgan_sorov[-1]
    pid3 = s.ketgan[-1]["media"][0].poll.id
    belgi("viktorina: to'g'ri javob tartib raqami bilan ketadi, izohi bilan; Telegram ularni qaytarmasa ham ilova eslab qoladi",
          m3.poll.quiz is True and m3.correct_answers == [1] and m3.solution == "1930-yildan beri\npoytaxt" and m3.solution_entities == []
          and x3["info"] == {"q": "O'zbekiston poytaxti?", "pid": str(pid3), "v": [["Samarqand", None, "30"], ["Toshkent", None, "31"], ["Buxoro", None, "32"]],
                             "quiz": 1, "togri": [1], "izoh": "1930-yildan beri\npoytaxt"}, "%s" % (x3 and x3["info"]))

    # --- noto'g'ri so'rovnoma Telegram'ga yetib bormaydi
    n1 = len(s.sorov)
    yomon = [
        (("  ", ["a", "b"]), {}, "savoli yozilmagan"), (("s" * 301, ["a", "b"]), {}, "300 belgidan"), (("Savol", ["a"]), {}, "2 tadan 12 tagacha"),
        (("Savol", [str(i) for i in range(13)]), {}, "2 tadan 12 tagacha"), (("Savol", ["a", "  "]), {}, "Bo'sh variant"),
        (("Savol", ["a", "b" * 101]), {}, "100 belgidan"), (("Savol", ["Ha", "yo'q", " HA "]), {}, "ikki marta"), (("Savol", "ab"), {}, "noto'g'ri"),
        (("Savol", ["a", 5]), {}, "noto'g'ri"), (("Savol", ["a", "b"]), {"togri": 2}, "to'g'ri javob belgilanmagan"),
        (("Savol", ["a", "b"]), {"togri": True}, "to'g'ri javob belgilanmagan"), (("Savol", ["a", "b"]), {"togri": 0, "kop": True}, "faqat bitta javob"),
        (("Savol", ["a", "b"]), {"togri": 0, "izoh": "i" * 201}, "Izoh 200"), (("Savol", ["a", "b"]), {"togri": 0, "izoh": "1\n2\n3\n4"}, "Izoh 200"),
    ]
    chiqdi = [await xato_a(b.sorovnoma(P[1], *a, **k)) for a, k, _ in yomon]
    belgi("noto'g'ri so'rovnoma (bo'sh yoki uzun savol, variantlar soni, bo'sh, uzun va takror variant, viktorina xatolari) tushunarli xabar bilan rad etiladi, Telegram'ga so'rov ketmaydi",
          all(c and k in c for c, (_, _, k) in zip(chiqdi, yomon)) and len(s.sorov) == n1, "%s" % [c for c, (_, _, k) in zip(chiqdi, yomon) if not c or k not in c])
    belgi("viktorina bo'lmasa izoh yuborilmaydi (Telegram uni faqat viktorinada qabul qiladi)",
          await b.sorovnoma(P[3], "Izohli?", ["a", "b"], izoh="keraksiz") and s.kelgan_sorov[-1].solution is None)

    # --- natija: ovoz berilganda o'zi yangilanadi
    r1 = b.rev
    await b._h_sorovnoma(s.ovoz(pid, 0))
    await b._h_sorovnoma(s.ovoz(pid, 0))
    await b._h_sorovnoma(s.ovoz(pid, 2))
    i = qator(b, mid)["info"]
    belgi("ovoz berilganda natija shu xabarga yoziladi va oynaga bildiriladi",
          i["v"] == [["Shanba", 2, "30"], ["Yakshanba", 0, "31"], ["Kela olmayman", 1, "32"]] and i["jami"] == 3 and b.rev == r1 + 3 and await b.kut(r1) == [P[1]], "%s" % i)
    r2 = b.rev
    await b._h_sorovnoma(s.ovoz(pid, 1, toliq=False))
    i = qator(b, mid)["info"]
    belgi("so'rovnomaning o'zisiz, faqat natija kelsa ham ovozlar variant belgisi bo'yicha qo'yiladi",
          [v[1] for v in i["v"]] == [2, 1, 1] and i["jami"] == 4 and i["q"] == "Qaysi kuni kelasiz?" and b.rev == r2 + 1, "%s" % i)
    r3 = b.rev
    await b._h_sorovnoma(types.UpdateMessagePoll(poll_id=pid, results=types.PollResults(min=True), poll=copy.deepcopy(s.sn[pid]["poll"])))
    await b._h_sorovnoma(types.UpdateMessagePoll(poll_id=77, results=s.natija(pid)))
    await b._h_sorovnoma(s.ovoz(pid, 1))
    s.sn[pid]["ovoz"][1] -= 1
    s.sn[pid]["jami"] -= 1
    await b._h_sorovnoma(types.UpdateMessagePoll(poll_id=pid, results=s.natija(pid), poll=copy.deepcopy(s.sn[pid]["poll"])))
    i = qator(b, mid)["info"]
    belgi("qisqartirilgan (ovozlarsiz) yangilanish bor natijani o'chirmaydi, begona so'rovnoma hech narsani o'zgartirmaydi, ovoz qaytarib olinsa son kamayadi",
          [v[1] for v in i["v"]] == [2, 1, 1] and i["jami"] == 4 and b.rev == r3 + 2, "%s rev+%d" % (i, b.rev - r3))
    await b._h_sorovnoma(s.ovoz(pid3, 1))
    i3 = qator(b, mid3)["info"]
    belgi("viktorinada natija kelganda eslab qolingan to'g'ri javob va izoh joyida qoladi",
          [v[1] for v in i3["v"]] == [0, 1, 0] and i3["togri"] == [1] and i3["izoh"] == "1930-yildan beri\npoytaxt" and i3["quiz"] == 1 and i3["jami"] == 1, "%s" % i3)

    # --- qo'lda yangilash: ilova yopiq turganda berilgan ovozlar
    s.ovoz(pid, 2), s.ovoz(pid, 2)                               # yangilanish «kelmadi»
    n2, r4 = len(s.sorov), b.rev
    await b.sorovnoma_yangila(P[1], mid)
    i = qator(b, mid)["info"]
    belgi("«Natijani yangilash»: bitta so'rov bilan hozirgi natija olinadi",
          s.sorov[n2:] == ["GetMessages"] and [v[1] for v in i["v"]] == [2, 1, 3] and i["jami"] == 6 and b.rev > r4, "%s %s" % (s.sorov[n2:], i))
    await b._h_yangi(kelgan(150201, 1, "oddiy xabar"))
    del s.xabar[mid2]
    xt = [await xato_a(b.sorovnoma_yangila(P[1], 150201)), await xato_a(b.sorovnoma_yangila(P[2], mid)), await xato_a(b.sorovnoma_yangila(P[1], 999)),
          await xato_a(b.sorovnoma_yangila(P[1], mid2))]
    belgi("yangilash: so'rovnoma bo'lmagan, boshqa suhbatdagi, yo'q va Telegram'dan o'chirilgan xabarda tushunarli xato; o'chirilgani belgilanadi",
          xt[0] == "Bu xabar so'rovnoma emas." and xt[1] == xt[2] == "Xabar topilmadi." and xt[3] and "o'chirilgan" in xt[3] and qator(b, mid2)["deleted"] == 1, "%s" % xt)

    # --- yopish
    n3, r5 = len(s.tahrir), b.rev
    await b.sorovnoma_yop(P[1], mid)
    i, t = qator(b, mid)["info"], s.tahrir[-1]
    belgi("so'rovnomani yopish: Telegram'ga faqat «yopilgan» belgisi ketadi, natija saqlanadi, xabar «tahrirlangan» bo'lib qolmaydi",
          len(s.tahrir) == n3 + 1 and t.id == mid and t.media.poll.id == pid and t.media.poll.closed is True and t.message is None
          and i.get("yopiq") == 1 and [v[1] for v in i["v"]] == [2, 1, 3] and i["jami"] == 6 and b.rev > r5 and qator(b, mid)["edited"] is None, "%s %s" % (i, qator(b, mid)["edited"]))
    await b.sorovnoma_yop(P[2], mid3)
    i3 = qator(b, mid3)["info"]
    belgi("yopilgan viktorinada Telegram bergan to'g'ri javob va izoh ham ko'rinadi", i3.get("yopiq") == 1 and i3["togri"] == [1] and i3["izoh"] and [v[1] for v in i3["v"]] == [0, 1, 0], "%s" % i3)
    await b._h_yangi(kelgan(150202, 1, "", media=types.MessageMediaPoll(
        poll=types.Poll(id=9001, question=tm("Begona so'rovnoma?"), answers=[types.PollAnswer(text=tm("Ha"), option=b"a"), types.PollAnswer(text=tm("Yo'q"), option=b"b")], hash=0, quiz=True),
        results=types.PollResults(results=[types.PollAnswerVoters(option=b"a", voters=7, correct=True), types.PollAnswerVoters(option=b"b", voters=3)], total_voters=10, solution="shunday"))))
    xk = qator(b, 150202)
    n4 = len(s.sorov)
    xt = [await xato_a(b.sorovnoma_yop(P[1], mid)), await xato_a(b.sorovnoma_yop(P[1], 150202)), await xato_a(b.sorovnoma_yop(P[1], 150201)), await xato_a(b.sorovnoma_yop(P[2], mid))]
    belgi("yopish: allaqachon yopilgan, begona (kelgan) va so'rovnoma bo'lmagan xabarda — tushunarli xato, Telegram'ga so'rov ketmaydi",
          xt[0] == "So'rovnoma allaqachon yopilgan." and xt[1] and "Faqat bot yuborgan" in xt[1] and xt[2] and "Faqat bot yuborgan" in xt[2] and xt[3] == "Xabar topilmadi."
          and len(s.sorov) == n4, "%s" % xt)
    belgi("kelgan (begona) so'rovnoma ham natijasi bilan o'qiladi: ovozlar, to'g'ri javob, izoh",
          xk["info"] == {"q": "Begona so'rovnoma?", "pid": "9001", "v": [["Ha", 7, "61"], ["Yo'q", 3, "62"]], "jami": 10, "quiz": 1, "togri": [0], "izoh": "shunday"}, "%s" % xk["info"])

    # --- Telegram'dagi holat boshqacha bo'lib chiqsa
    mid4 = await b.sorovnoma(P[4], "Boshqa joyda yopilgan?", ["a", "b"])
    pid4 = s.ketgan[-1]["media"][0].poll.id
    s.sn[pid4]["poll"].closed = True                              # bot dasturi yopib qo'ygan
    s.xabar[mid4].media = s.media_poll(pid4)
    await b.sorovnoma_yop(P[4], mid4)
    belgi("so'rovnoma boshqa joyda yopilgan bo'lsa — xato emas: ilovada ham yopilgan bo'lib ko'rinadi", qator(b, mid4)["info"].get("yopiq") == 1, "%s" % qator(b, mid4)["info"])
    await b._h_sorovnoma(s.ovoz(pid4, 0))
    belgi("yopilgandan keyin kelgan natija «yopilgan» belgisini saqlaydi", qator(b, mid4)["info"].get("yopiq") == 1 and qator(b, mid4)["info"]["v"][0][1] == 1)

    # --- aloqa uzilsa ikki marta ketmaydi
    s.javobsiz, n5 = 1, len(s.ketgan)
    x1 = await xato_a(b.sorovnoma(P[5], "Ikki marta ketmasin", ["bir", "ikki"]))
    x2_ = await b.sorovnoma(P[5], "Ikki marta ketmasin", ["bir", "ikki"])
    x3_ = await b.sorovnoma(P[5], "Ikki marta ketmasin", ["bir", "ikki"])
    belgi("javobi yo'lda yo'qolsa: qayta urinishda o'sha so'rovnoma ikkinchi marta bormaydi; keyingi safar esa yangi so'rovnoma bo'lib ketadi",
          x1 == "Aloqa uzildi — so'rovnoma yuborilmadi." and x2_ is None and len(s.ketgan) == n5 + 2 and isinstance(x3_, int)
          and len({k["rid"][0] for k in s.ketgan[n5:]}) == 2, "%s %s %s %d" % (x1, x2_, x3_, len(s.ketgan) - n5))
    s.blok.add(P[6])
    xb_ = await xato_a(b.sorovnoma(P[6], "Bloklagan", ["a", "b"]))
    s.xatolar.append(("SendMedia", 0, errors.PollAnswersInvalidError(request=None)))
    xp = await xato_a(b.sorovnoma(P[5], "Rad etiladi", ["a", "b"]))
    s.xatolar.append(("SendMedia", 0, errors.FloodWaitError(request=None, capture=17)))
    xf = await xato_a(b.sorovnoma(P[5], "Kutish", ["a", "b"]))
    belgi("Telegram rad etsa — sababi aytiladi (bloklagan, so'rovnoma qabul qilinmadi, kutish so'raldi), keyingi urinish yangi raqam bilan ketadi",
          xb_ and "bloklagan" in xb_ and xp and "so'rovnomani qabul qilmadi" in xp and xf and "17" in xf and "kutish" in xf
          and not [k for k in b._md_rid if "sorov" in k], "%s | %s | %s | %s" % (xb_, xp, xf, list(b._md_rid)))
    b.holat = "uzilgan"
    xu = await xato_a(b.sorovnoma(P[5], "Ulanmagan", ["a", "b"]))
    b.holat = "tayyor"
    belgi("bot ulanmagan paytda so'rovnoma yuborilmaydi", bool(xu), "%s" % xu)

    # --- eski yozuvlar va faylga saqlash
    b.baza.xabar_yoz([S.xb(150203, 1, "", kind="poll", info={"q": "Eski yozuv"})])
    b.baza.c.commit()
    await b._h_sorovnoma(types.UpdateMessagePoll(poll_id=0, results=types.PollResults(min=True)))
    e1 = E._media({"kind": "poll", "info": qator(b, mid)["info"]})
    e2 = E._media({"kind": "poll", "info": qator(b, mid3)["info"]})
    e3 = E._media({"kind": "poll", "info": {"q": "Eski yozuv"}})
    belgi("faylga saqlashda so'rovnoma savoli, variantlari va ovozlari bilan yoziladi; 2.7.0 dan oldingi (faqat savolli) yozuvlar ham buzilmaydi",
          e1 == "So'rovnoma (yopilgan) · Qaysi kuni kelasiz? · Shanba: 2; Yakshanba: 1; Kela olmayman: 3" and e2.startswith("Viktorina (yopilgan) · O'zbekiston poytaxti? · Samarqand: 0; Toshkent: 1")
          and e3 == "So'rovnoma · Eski yozuv" and qator(b, 150203)["info"] == {"q": "Eski yozuv"}, "%s | %s | %s" % (e1, e2, e3))
    ind = [r[1] for r in b.baza.c.execute("PRAGMA index_list(messages)")]
    reja = " ".join(r[3] for r in b.baza.c.execute("EXPLAIN QUERY PLAN SELECT id, peer, info FROM messages WHERE kind='poll' AND info LIKE ?", ("%x%",)))
    belgi("natijani yozishda xabarlar jadvali to'liq o'qilmaydi (so'rovnomalar uchun alohida ko'rsatkich bor)", "i_msg_sorov" in ind and "i_msg_sorov" in reja, "%s | %s" % (ind, reja))
    return {"mid": mid, "mid3": mid3, "pid": pid}


async def api_sinovi(b, s):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None):
            async with (h.get(ASOS + yol) if body is None else h.post(ASOS + yol, json=body)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)

        n = len(s.ketgan)
        k1, d1 = await J("/api/sorovnoma", {"bot": BOT, "peer": P[7], "savol": "API orqali?", "variantlar": ["Ha", "Yo'q"], "anonim": False, "kop": False, "togri": 0, "izoh": "sinov"})
        x = qator(b, d1.get("id")) if k1 == 200 else None
        belgi("API: so'rovnoma yuborish", k1 == 200 and len(s.ketgan) == n + 1 and x and x["info"].get("quiz") == 1 and x["info"].get("ochiq") == 1 and x["info"]["togri"] == [0]
              and s.kelgan_sorov[-1].solution == "sinov", "%s %s" % (k1, d1))
        k2, d2 = await J("/api/sorovnoma", {"bot": BOT, "peer": P[7], "savol": "Sodda", "variantlar": ["a", "b"]})
        belgi("API: faqat savol va variantlar berilsa — anonim, bitta javobli oddiy so'rovnoma", k2 == 200 and s.kelgan_sorov[-1].poll.public_voters is None
              and s.kelgan_sorov[-1].poll.quiz is None and s.kelgan_sorov[-1].poll.multiple_choice is None, "%s %s" % (k2, d2))
        asos = {"bot": BOT, "peer": P[7], "savol": "S", "variantlar": ["a", "b"]}
        yomon = [dict(asos, variantlar="ab"), dict(asos, variantlar=["a", 1]), dict(asos, savol=5), dict(asos, anonim="ha"), dict(asos, kop=1), dict(asos, togri="1"),
                 dict(asos, togri=True), dict(asos, togri=1.5), dict(asos, izoh=7), dict(asos, javob="x"), {k: v for k, v in asos.items() if k != "savol"},
                 {k: v for k, v in asos.items() if k != "peer"}]
        n1 = len(s.ketgan)
        kod = [(await J("/api/sorovnoma", d))[0] for d in yomon]
        k3, d3 = await J("/api/sorovnoma", dict(asos, variantlar=["a"]))
        k4, d4 = await J("/api/sorovnoma", dict(asos, bot=5))
        belgi("API: noto'g'ri turdagi maydonlar rad etiladi, chegaradan chiqqani — tushunarli xabar bilan, begona bot — 404",
              kod == [400] * len(yomon) and len(s.ketgan) == n1 and k3 == 400 and "2 tadan" in d3.get("xato", "") and k4 == 404, "%s %s %s %s" % (kod, k3, d3, k4))
        mid = d2["id"]
        pid = s.ketgan[-1]["media"][0].poll.id
        s.ovoz(pid, 1)
        k5, d5 = await J("/api/sorovnoma_amal", {"bot": BOT, "peer": P[7], "id": mid, "amal": "yangila"})
        v5 = [v[1] for v in qator(b, mid)["info"]["v"]]
        k6, d6 = await J("/api/sorovnoma_amal", {"bot": BOT, "peer": P[7], "id": mid})
        k7, d7 = await J("/api/sorovnoma_amal", {"bot": BOT, "peer": P[7], "id": mid, "amal": "yop"})
        kod = [(await J("/api/sorovnoma_amal", d))[0] for d in ({"bot": BOT, "peer": P[7], "id": mid, "amal": "och"}, {"bot": BOT, "peer": P[7], "id": "x"}, {"bot": BOT, "peer": P[7]},
                                                               {"bot": BOT, "peer": P[7], "id": True})]
        async with aiohttp.ClientSession() as h2:
            async with h2.post(ASOS + "/api/sorovnoma", json=asos) as r:
                k8 = r.status
        belgi("API: natijani yangilash va yopish; ikkinchi marta yopish, noto'g'ri amal va begona sahifadan kelgan so'rov rad etiladi",
              k5 == 200 and v5 == [0, 1] and k6 == 200 and qator(b, mid)["info"].get("yopiq") == 1 and k7 == 400 and "allaqachon" in d7.get("xato", "")
              and kod == [400] * 4 and k8 in (401, 403), "%s %s %s %s %s %s %s" % (k5, v5, k6, k7, d7, kod, k8))


# ================================================================ 2. sahifa
YORDAM = """
  window.sroyna = () => { const p = $q('#srq'); if (!p) return null; const k = id => { const e = p.querySelector('#' + id); return (e.checked ? '+' : '-') + (e.disabled ? 'x' : ''); };
    return {s: p.querySelector('h3').textContent, kim: p.querySelector('p').textContent, savol: p.querySelector('#srs').value,
      v: [...p.querySelectorAll('.srq')].map(e => (e._r.hidden ? '' : e._r.checked ? '(*) ' : '( ) ') + e._m.value + (e._o.hidden ? '' : ' ×')),
      nomi: [...p.querySelectorAll('.srq')].map(e => e._m.placeholder), qosh: !p.querySelector('#srqosh').disabled, anon: k('sranon'), kop: k('srkop'), vik: k('srvik'),
      izoh: p.querySelector('#srizoh').closest('.maydon').hidden ? null : p.querySelector('#srizoh').value, xato: p.querySelector('#srx').hidden ? '' : p.querySelector('#srx').textContent,
      yub: p.querySelector('#sryub').textContent + (p.querySelector('#sryub').disabled ? '-' : ''), fok: document.activeElement.id || document.activeElement.placeholder || document.activeElement.tagName}; };
  window.srv = n => $h('#srq .srq')[n];
  window.yoz2 = (el, t) => { el.value = t; el.dispatchEvent(new Event('input', {bubbles: true})); };
  window.sorovlar = () => $h('.xq .sorov').map(e => ({t: e.querySelector('.sorovt').textContent, s: e.querySelector('.sorovs').textContent,
    v: [...e.querySelectorAll('.sorovv')].map(q => (q.classList.contains('togri') ? '✓' : '') + q.querySelector('.sorovm').textContent + (q.querySelector('.sorovn') ? ' = ' + q.querySelector('.sorovn').textContent : '')),
    eni: [...e.querySelectorAll('.sorovv i')].map(q => q.style.width), j: [...e.querySelectorAll('.sorovj')].map(q => q.textContent), chiq: e.closest('.pufak').classList.contains('chiq')}));
  window.otug = nom => [...$h('.parda').pop().querySelectorAll('.tugma')].find(b => b.textContent === nom);
  window.sorovx = s => $h('.xq').find(e => e.querySelector('.sorovs') && e.querySelector('.sorovs').textContent === s);
  window.smenyu = async (s, nom) => { ong(sorovx(s).querySelector('.pufak')); await kut(30); const r = bandlar()[0]; if (nom) { band(nom).click(); await kut(30); } else { document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); } return r; };
"""


class Sahifa(T.Sahifa):
    pass


async def q_sahifa(w, b, s):
    qosh = H.qoshuvchi(b, s)
    qosh(150301, 1, "Assalomu alaykum, savolingiz bormi?")
    await b._h_yangi(kelgan(150302, 1, "Qachon ochilasiz?"))
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); await kutil(() => xab('Qachon ochilasiz'))")
    v = await w.js("const t = $q('#qosht'), y = [...$q('.yoz').children].filter(e => !e.hidden).map(e => e.id || e.className); t.click(); await kut(60); const m = bandlar()[0]; "
                   "band(\"So'rovnoma…\").click(); await kutil(() => $q('#srq')); return {y, title: t.title, m, o: sroyna()}")
    belgi("yozish maydoni yonida «+» tugmasi: menyusida «So'rovnoma…», u so'rovnoma oynachasini ochadi — ikki bo'sh variant, anonim belgilangan, kursor savolda",
          isinstance(v, dict) and "qosht" in v["y"] and v["y"].index("qosht") < v["y"].index("tjt") and v["m"] == ["So'rovnoma…", "Stiker…", "Dumaloq video…"] and v["o"]
          and v["o"]["s"] == "So'rovnoma" and v["o"]["kim"] == "Kimga: Dilnoza Saidova" and v["o"]["v"] == ["", ""] and v["o"]["nomi"] == ["Variant 1", "Variant 2"]
          and (v["o"]["anon"], v["o"]["kop"], v["o"]["vik"]) == ("+", "-", "-") and v["o"]["izoh"] is None and v["o"]["fok"] == "srs" and v["o"]["yub"] == "Yuborish", "%s" % v)
    if S.RASM:
        await w.js("yoz2($q('#srs'), 'Yetkazib berish qaysi kuni qulay?'); yoz2(srv(0)._m, 'Shanba'); yoz2(srv(1)._m, 'Yakshanba'); $q('#srqosh').click(); yoz2(srv(2)._m, 'Farqi yo\\'q'); await kut(60)")
        await w.rasm("sorov_oyna")
        await w.js("yoz2($q('#srs'), ''); srv(2)._o.click(); yoz2(srv(0)._m, ''); yoz2(srv(1)._m, ''); $q('#srs').focus(); await kut(40)")

    # --- tekshiruvlar oynachaning o'zida
    n0 = len(s.sorov)
    v = await w.js("const q = []; const b = async () => { $q('#sryub').click(); await kut(40); q.push([sroyna().xato, sroyna().fok]); };"
                   "await b(); yoz2($q('#srs'), 'Qaysi kuni qulay?'); await b(); yoz2(srv(0)._m, 'Shanba'); await b(); yoz2(srv(1)._m, ' shanba '); await b();"
                   "yoz2(srv(1)._m, 'Yakshanba'); $q('#srvik').click(); await kut(30); const o = sroyna(); await b(); return {q, o}")
    belgi("oynacha xatoni o'zi aytadi va kerakli joyga olib boradi: savol yo'q, variant kam, takror variant, viktorinada to'g'ri javob belgilanmagan — Telegram'ga hech narsa ketmaydi",
          isinstance(v, dict) and [x[0] for x in v["q"]] == ["Savolni yozing.", "Kamida 2 ta variant yozing.", "Kamida 2 ta variant yozing.", "«shanba» varianti ikki marta yozilgan.",
                                                             "To'g'ri javobni belgilang: variant yonidagi doirachani bosing."]
          and [x[1] for x in v["q"]][:4] == ["srs", "Variant 1", "Variant 2", "Variant 2"] and len(s.sorov) == n0, "%s" % v)
    belgi("«Viktorina» belgilansa: har variant yonida doiracha, «bir nechta javob» o'chadi, izoh maydoni chiqadi",
          isinstance(v, dict) and v["o"]["v"] == ["( ) Shanba", "( ) Yakshanba"] and (v["o"]["kop"], v["o"]["vik"]) == ("-x", "+") and v["o"]["izoh"] == "", "%s" % (v and v.get("o")))
    v = await w.js("$q('#srvik').click(); await kut(30); const a = sroyna(); srv(1)._m.focus(); return a")
    await w.bos("Enter")
    await w.ter("Dushanba")
    await w.bos("Enter")
    v2 = await w.js("const a = sroyna(); for (let i = 0; i < 12; i++) $q('#srqosh').click(); await kut(30); const b = sroyna(); "
                    "while ($h('#srq .srq').length > 3) srv(3)._o.click(); await kut(30); const c = sroyna(); srv(2)._o.click(); await kut(30); return {a, b: [b.v.length, b.qosh, b.nomi[11]], c, d: sroyna()}")
    belgi("variantlar: Enter keyingi variantga o'tadi (oxirgisida yangisi ochiladi), ko'pi 12 ta, ikkitadan kam qoldirib bo'lmaydi",
          isinstance(v, dict) and v["v"] == ["Shanba", "Yakshanba"] and v["izoh"] is None and v["kop"] == "-" and isinstance(v2, dict)
          and v2["a"]["v"] == ["Shanba ×", "Yakshanba ×", "Dushanba ×", " ×"] and v2["a"]["fok"] == "Variant 4" and v2["b"] == [12, False, "Variant 12"]
          and v2["c"]["v"] == ["Shanba ×", "Yakshanba ×", "Dushanba ×"] and v2["c"]["qosh"] is True and v2["d"]["v"] == ["Shanba", "Yakshanba"], "%s %s" % (v, v2))

    # --- yuborish
    n1 = len(s.ketgan)
    await w.js("$q('#srqosh').click(); yoz2(srv(2)._m, 'Farqi yo\\'q'); $q('#srqosh').click(); $q('#srs').focus()")
    await w.bos("Ctrl+Enter")
    v = await w.js("await kutil(() => !$q('#srq') && sorovlar().length); return {o: sroyna(), s: sorovlar(), fok: fok(), past: pastda()}")
    m = s.kelgan_sorov[-1] if s.kelgan_sorov else None
    belgi("Ctrl+Enter yuboradi: bo'sh qolgan variant tashlab ketiladi, oynacha yopiladi, so'rovnoma yozishmada ko'rinadi, kursor yozish maydoniga qaytadi",
          len(s.ketgan) == n1 + 1 and m is not None and m.poll.question.text == "Qaysi kuni qulay?" and [a.text.text for a in m.poll.answers] == ["Shanba", "Yakshanba", "Farqi yo'q"]
          and m.poll.public_voters is None and m.poll.quiz is None and isinstance(v, dict) and v["o"] is None and v["fok"] == "matn" and v["past"]
          and v["s"] == [{"t": "So'rovnoma · anonim", "s": "Qaysi kuni qulay?", "v": ["Shanba", "Yakshanba", "Farqi yo'q"], "eni": ["0%", "0%", "0%"], "j": [], "chiq": True}], "%s" % v)
    pid = s.ketgan[-1]["media"][0].poll.id

    # --- natija o'zi yangilanadi
    for i in (0, 0, 0, 2):
        await b._h_sorovnoma(s.ovoz(pid, i))
    v = await w.js("await kutil(() => sorovlar()[0] && sorovlar()[0].j.length && sorovlar()[0].j[0].startsWith('4'), 12000); return sorovlar()[0]")
    belgi("ovoz berilganda natija sahifada o'zi yangilanadi: har variantda foiz va soni, ostida necha kishi ovoz bergani",
          isinstance(v, dict) and v["v"] == ["Shanba = 75% · 3", "Yakshanba = 0% · 0", "Farqi yo'q = 25% · 1"] and v["eni"] == ["75%", "0%", "25%"] and v["j"] == ["4 kishi ovoz berdi"], "%s" % v)
    if S.RASM:
        await w.rasm("sorov_natija")

    # --- viktorina, javob tariqasida, xato
    await w.js("await xmenyu('Qachon ochilasiz', 'Javob berish'); await kutil(() => !$q('#javobq').hidden); $q('#qosht').click(); await kut(60); band(\"So'rovnoma…\").click(); await kutil(() => $q('#srq'));"
               "yoz2($q('#srs'), 'Do\\'kon nechida ochiladi?'); yoz2(srv(0)._m, '8:00'); yoz2(srv(1)._m, '9:00'); $q('#srvik').click(); $q('#sranon').click(); await kut(30); srv(1)._r.click(); yoz2($q('#srizoh'), 'Har kuni 9:00 dan');")
    kim = await w.js("return sroyna().kim")
    s.xatolar.append(("SendMedia", 0, errors.PollAnswersInvalidError(request=None)))
    v = await w.js("$q('#sryub').click(); await kutil(() => sroyna().xato); return sroyna()")
    n2 = len(s.ketgan)
    v2 = await w.js("$q('#sryub').click(); await kutil(() => !$q('#srq') && sorovlar().length === 2); return {s: sorovlar()[1], j: $q('#javobq').hidden}")
    m = s.kelgan_sorov[-1]
    belgi("Telegram rad etsa — xato oynachaning o'zida ko'rinadi, yozilgani joyida qoladi va qayta yuborsa bo'ladi",
          isinstance(v, dict) and "so'rovnomani qabul qilmadi" in v["xato"] and v["savol"] == "Do'kon nechida ochiladi?" and v["yub"] == "Yuborish"
          and v["v"] == ["( ) 8:00", "(*) 9:00"] and len(s.ketgan) == n2 + 1, "%s" % v)
    belgi("viktorina javob tariqasida, ochiq ovoz bilan ketadi: to'g'ri javob belgilangan, izohi bor; javob paneli yopiladi",
          kim == "Kimga: Dilnoza Saidova (javob tariqasida)" and m.poll.quiz is True and m.poll.public_voters is True and m.correct_answers == [1] and m.solution == "Har kuni 9:00 dan"
          and s.ketgan[-1]["javob"] == 150302 and isinstance(v2, dict) and v2["j"] is True
          and v2["s"] == {"t": "Viktorina · ochiq ovoz", "s": "Do'kon nechida ochiladi?", "v": ["8:00", "✓9:00"], "eni": ["0%", "0%"], "j": ["Izoh: Har kuni 9:00 dan"], "chiq": True},
          "%s %s %s" % (kim, v2, s.ketgan[-1]["javob"]))

    # --- xabar menyusi: yangilash va yopish
    s.ovoz(pid, 1)                                                # yangilanish kelmadi
    v = await w.js("const m = await smenyu('Qaysi kuni qulay?', 'Natijani yangilash'); await kutil(() => sorovlar()[0].j[0].startsWith('5')); return {m, s: sorovlar()[0], x: xabarcha()}")
    belgi("xabar menyusida «Natijani yangilash» va «So'rovnomani yopish»; yangilash kelmay qolgan ovozlarni ko'rsatadi",
          isinstance(v, dict) and v["m"] == ["Javob berish", "Uzatish…", "Tanlash", "Natijani yangilash", "So'rovnomani yopish", "O'chirish"]
          and v["s"]["v"] == ["Shanba = 60% · 3", "Yakshanba = 20% · 1", "Farqi yo'q = 20% · 1"] and v["s"]["j"] == ["5 kishi ovoz berdi"] and v["x"] == "Natija yangilandi", "%s" % v)
    n3 = len(s.tahrir)
    v = await w.js("await smenyu('Qaysi kuni qulay?', \"So'rovnomani yopish\"); await kutil(() => savol()); const a = savol(); otug('Bekor qilish').click(); await kut(80); return {a, s: sorovlar()[0].t}")
    v2 = await w.js("await smenyu('Qaysi kuni qulay?', \"So'rovnomani yopish\"); await kutil(() => savol()); otug('Yopish').click(); await kutil(() => sorovlar()[0].t.includes('yopilgan'));"
                    "const x = xabarcha(); toza(); return {s: sorovlar()[0], x, m: await smenyu('Qaysi kuni qulay?')}")
    belgi("yopishdan oldin so'raladi (qaytarib bo'lmaydi); bekor qilinsa hech narsa ketmaydi; yopilgach «yopilgan» deb ko'rinadi va menyuda yopish qolmaydi",
          isinstance(v, dict) and v["a"] and v["a"][0] == "So'rovnomani yopish" and v["s"] == "So'rovnoma · anonim" and isinstance(v2, dict) and len(s.tahrir) == n3 + 1
          and v2["s"]["t"] == "So'rovnoma · anonim · yopilgan" and v2["s"]["j"] == ["5 kishi ovoz berdi"] and v2["x"] == "So'rovnoma yopildi"
          and v2["m"] == ["Javob berish", "Uzatish…", "Tanlash", "Natijani yangilash", "O'chirish"], "%s %s" % (v, v2))

    # --- kelgan so'rovnoma, eski yozuv, zararli matn
    await b._h_yangi(kelgan(150310, 1, "", media=types.MessageMediaPoll(
        poll=types.Poll(id=9002, question=tm("<img src=x onerror=window.XSS=1>?"), answers=[types.PollAnswer(text=tm("<b>Ha</b>"), option=b"a"), types.PollAnswer(text=tm("Yo'q"), option=b"b")],
                        hash=0, multiple_choice=True, closed=True),
        results=types.PollResults(results=[types.PollAnswerVoters(option=b"a", voters=1), types.PollAnswerVoters(option=b"b", voters=2)], total_voters=2))))
    b.baza.xabar_yoz([S.xb(150311, 1, "", kind="poll", info={"q": "Eski yozuv"}, date=S.HOZIR)])
    b.baza.c.commit()
    b._bildir({P[1]})
    v = await w.js("await kutil(() => sorovlar().length === 4); const s = sorovlar(), t = q => s.find(x => x.s.startsWith(q)); "
                   "return {a: t('<img'), b: t('Eski yozuv'), m: await smenyu('Eski yozuv'), img: $h('.sorov img, .sorov b b').length}")
    belgi("kelgan so'rovnoma ham natijasi bilan ko'rinadi (bir nechta javobli bo'lsa foiz ovozlar yig'indisidan), matni kod sifatida ishlamaydi; eski yozuvda faqat savol, yopish taklif qilinmaydi",
          isinstance(v, dict) and v["a"] == {"t": "So'rovnoma · anonim · bir nechta javob · yopilgan", "s": "<img src=x onerror=window.XSS=1>?", "v": ["<b>Ha</b> = 33% · 1", "Yo'q = 67% · 2"],
                                             "eni": ["33%", "67%"], "j": ["2 kishi ovoz berdi"], "chiq": False}
          and v["b"] == {"t": "So'rovnoma", "s": "Eski yozuv", "v": [], "eni": [], "j": [], "chiq": False} and v["img"] == 0
          and v["m"] == ["Javob berish", "Uzatish…", "Tanlash", "Natijani yangilash"], "%s" % v)

    # --- Esc, boshqa suhbat, yozib bo'lmaydigan suhbat
    v = await w.js("$q('#qosht').click(); await kut(60); band(\"So'rovnoma…\").click(); await kutil(() => $q('#srq')); yoz2($q('#srs'), 'Yuborilmaydi'); return sroyna().savol")
    await w.bos("Escape")
    v2 = await w.js("await kut(60); return {o: sroyna(), fok: fok(), n: sorovlar().length}")
    belgi("Esc oynachani yopadi: hech narsa ketmaydi, kursor yozish maydoniga qaytadi", v == "Yuborilmaydi" and isinstance(v2, dict) and v2["o"] is None and v2["fok"] == "matn" and v2["n"] == 4
          and len(s.ketgan) == n2 + 1, "%s %s" % (v, v2))
    if S.RASM:
        await w.cdp("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        await w.js("$q('#xabarlar').scrollTop = 1e9; await kut(150)")
        await w.rasm("sorov_qorongi")
        await w.cdp("Emulation.setEmulatedMedia", features=[])
    b.holat = "uzilgan"
    b._bildir(())
    v = await w.js("await kutil(() => !$q('#qosht')); return {t: !!$q('#qosht'), m: await smenyu('Do\\'kon nechida ochiladi?')}")
    b.holat = "tayyor"
    b._bildir(())
    belgi("bot ulanmagan paytda «+» tugmasi ham, yopish va yangilash ham yo'q", isinstance(v, dict) and v["t"] is False and "So'rovnomani yopish" not in v["m"] and "Natijani yangilash" not in v["m"], "%s" % v)
    await w.js("await kutil(() => $q('#qosht'))")


async def main():
    os.makedirs(S.PAPKA)
    H.Telegram, H_asl = Telegram, H.Telegram
    b, s = H.yangi_bot()
    H.Telegram = H_asl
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
        for y in (F.YORDAM, T.YORDAM, H.YORDAM, U.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await q_sahifa(w, b, s)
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
