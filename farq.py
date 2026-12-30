# -*- coding: utf-8 -*-
"""Bot oynasi: eski xabarlarni TEZ o'qish — hodisalar tarixi (updates.getDifference) bo'yicha.

Telegram har botning hodisalarini (yangi xabar, tahrir, o'chirish) ketma-ket raqamlaydi: pts. «Shu pts dan keyin nima bo'lgan»
degan so'rovga bir yo'la ≈100 ta hodisani beradi va xabarlarni OXIRGI ko'rinishida qaytaradi. 30.12.2026 da ikki botda o'lchandi:
- bitta so'rov 0,15–0,7 s; 27 s ichida ketma-ket 60 ta so'rov (3 557 xabar) — FLOOD yo'q;
- u messages.getMessages limitidan (≈200 xabar / 30 s, jonli bot bilan umumiy) ALOHIDA: oldin 60 ta so'rov ketgan bo'lsa ham getMessages darrov ishladi;
- to'liq: kichik botning 1…735 oralig'idagi har bir id yo xabar bo'lib keldi, yo o'chirilgan deb aytildi; katta botda ham bo'sh qolgan
  raqamlar tekshirildi — hammasi haqiqatan yo'q edi. Baribir bo'sh raqamlar getMessages bilan bir ko'rib chiqiladi (yo'q xabar limitni yemaydi);
- qanchalik eskisini beradi: kichik botda boshigacha, katta botda kamida 2 yil (undan pastda «juda uzoq» deydi — u yog'i eski usulda o'qiladi).
qts (botni to'xtatish kabi hodisalar) navbati HECH QACHON oldinga surilmaydi: doim holatdagi qiymat yuboriladi.

Uch bosqich: (1) ilova yopiq turgan davr — oxirgi ko'rilgan hodisadan hozirgacha, tahrir va o'chirishlari bilan; pauzaga qaramaydi;
(2) eski oraliqlar — tepadan pastga, FARQ_OYNA hodisalik oynalar bilan; (3) har oynadan keyin bo'sh qolgan raqamlar tekshiriladi.
"""
import asyncio
import json
import logging
import time

from telethon import errors, functions, types

T = None                    # tg.py o'zini shu yerga qo'yadi (umumiy sozlamalar va xato turlari uchun)

log = logging.getLogger("botoyna")

FARQ_ORALIQ = 0.4           # so'rovlar orasidagi tanaffus, s
FARQ_OYNA = 900             # bitta oynadagi hodisalar (≈10 so'rov): shuncha hodisadan keyin joyi saqlanadi
FARQ_JAMI = 2147483647      # «farq juda katta» chegarasi (aks holda Telegram 1 mln hodisadan eskisini bermaydi)
FARQ_YAQIN = 300            # xabar raqamidan hodisa raqamini topishda yetarli aniqlik (id)
FARQ_TIN = 60               # FLOOD dan keyingi eng kam tanaffus, s
FARQ_XATO = 3               # ketma-ket shuncha tushunarsiz xatodan keyin shu ochilishda eski usulga o'tiladi
TESHIK = 100                # bo'sh qolgan raqamlarni tekshirishda bitta so'rovdagi id lar
TESHIK_ORA = 5000           # ...ularni qidirishda bir qadamda qaraladigan oraliq
DISK_AYT = 2.0              # disk shundan uzoq kuttirsa oynada aytiladi, s
BILDIR_ORA = 1.2            # oynaga «o'zgardi» xabari shundan tez-tez yuborilmaydi, s
TEZ_TAXMIN = 70.0           # hali o'lchanmagan tezlik, id/s (qolgan vaqtni aytish uchun)

_YIROQ = types.updates.DifferenceTooLong
_SHAXSIY = (types.PeerUser, types.PeerChat)


def shaxsiy(xabarlar):
    """Faqat shaxsiy chat va oddiy guruh xabarlari (kanal xabarlarining raqamlari alohida)."""
    return [m for m in xabarlar or () if isinstance(getattr(m, "peer_id", None), _SHAXSIY)]


class Farq:
    """tg.Bot ning tezkor o'qish qismi."""

    def _farq_boshla(self):
        self.pts = 0                    # shu hodisagacha hammasi (xabar, tahrir, o'chirish) bazada
        self._pts_jonli = 0             # jonli kelgan eng yangi hodisa
        self._voqea = 0                 # ilova yopiq turgan davr shu hodisagacha o'qiladi (0 — o'qib bo'lingan)
        self._voqea_bosh = 0
        self._voqea_ish = None          # ...o'sha davrdagi xabar raqamlari (a, b)
        self._jonli_tahrir = set()      # o'sha davr o'qilayotganda jonli tahrirlangan xabarlar: eskiroq tahrir ustidan yozilmasin
        self.langar = []                # [[pts, id], …]: shu pts gacha id ≤ … bo'lgan xabarlar yozilgan
        self._langar_tepa = None        # eng yangi xabarniki
        self._farq_st = None            # (sana, qts) — ulangandagi holat
        self._farq_past = 0             # shundan eski hodisalarni Telegram bermaydi
        self._farq_yoq = False          # bu yo'l ishlamayapti — shu ochilishda eski usul
        self._farq_xato = 0
        self._farq_yetmas = 0           # tepasi shu id gacha bo'lgan oraliqlarga bu yo'l yetmaydi
        self._farq_keyingi = 0.0
        self._farq_ora = FARQ_ORALIQ
        self._farq_oraliq = None        # (a, b): shu id lar o'qilgan — faqat bo'sh qolganlari tekshiriladi
        self._oyna = None               # hozirgi oyna: [eng past id, hozirgacha o'qilgani]
        self._sana = None               # hozir o'qilayotgan xabarlar sanasi
        self._yangi_jami = 0            # ilova yopiq turgan davrda jami nechta raqam bor edi (foizi uchun)
        self._olchov = []               # [(vaqt, qoldi), …] — haqiqiy tezlik
        self._bildir_t, self._bildir_p = 0.0, set()

    def _farq_och(self):
        """Bazadan: oxirgi ko'rilgan hodisa va ma'lum nuqtalar."""
        self.pts = self.baza.meta_int("pts", 0)
        try:
            self.langar = [[int(a), int(b)] for a, b in json.loads(self.baza.meta("langar") or "[]")]
        except (ValueError, TypeError):
            self.langar = []

    def _farq_meta(self):
        """Saqlanadigan holat (eski usulda ishlayotgan bo'lsa — hech narsa)."""
        if self._langar_tepa is None:
            return {}
        return {"pts": self.pts, "langar": json.dumps([self._langar_tepa] + self._langar_kerak())}

    def _langar_kerak(self):
        """Keraksiz nuqtalarni tashlaydi: har oraliq tepasidan yuqoridagi va pastdagi eng yaqinlari qoladi."""
        nuq, kerak = self.langar, []
        for _, h in self.ish:
            y = min((x for x in nuq if x[1] >= h), key=lambda x: x[0], default=None)
            p = max((x for x in nuq if x[1] < h), key=lambda x: x[0], default=None)
            kerak += [x for x in (y, p) if x is not None and x not in kerak]
        self.langar = kerak
        return kerak

    def _farq_ulandi(self, st, pts, tepa):
        """Ulanish: pts — Telegram aytgan holat, tepa — o'sha paytdagi eng yangi xabar."""
        self._farq_st = (st.date, st.qts)
        self._langar_tepa = [pts, tepa]
        self._pts_jonli = max(pts, self._pts_jonli)
        if self.baza.meta("boshlangan") and 0 < self.pts < pts:
            self._voqea, self._voqea_bosh = pts, self.pts
            self._voqea_ish = (self.yuqori + 1, tepa) if tepa > self.yuqori else None
        else:
            self.pts, self._voqea = pts, 0

    def _pts_kor(self, ev, mid=0):
        """Jonli hodisa keldi: uning pts si — bepul nuqta (ilova yopilib ochilganda aynan shu joydan davom etiladi)."""
        p = getattr(getattr(ev, "original_update", None), "pts", None)
        if not isinstance(p, int) or p <= self._pts_jonli or self._langar_tepa is None:
            return
        self._pts_jonli = p
        if mid > self._langar_tepa[1]:
            self._langar_tepa = [p, mid]
        if not self._voqea:
            self.pts = p

    def _eskimi(self, iv):
        """Bu oraliq — bot tarixining boshigacha boradigan eski qismi (pauza va chegara faqat shunga tegishli)."""
        return iv[0] <= 1 and iv is self.ish[-1]

    # --- so'rov
    async def _farq_sorov(self, pts, soni=None, eski=False):
        """Shu hodisadan keyingi bitta bo'lak. O'qish navbati (_qulf) va «chelak»dan tashqarida: bu so'rov ularning limitiga kirmaydi.
        eski=True — pauza bosilsa bekor bo'ladi."""
        req = functions.updates.GetDifferenceRequest(pts=max(int(pts), 1), date=self._farq_st[0], qts=self._farq_st[1],
                                                     pts_limit=soni, qts_limit=1, pts_total_limit=FARQ_JAMI)
        nosoz, disk = 0, 0.0
        while True:
            if eski and self.pauza:
                raise T._Toxtadi()
            h = time.monotonic()
            if self.baza is not None and self.baza.band():      # o'qilganlar diskka ko'chirilyapti: tugagach davom etadi (ilova shu payt qotmaydi)
                disk = disk or h
                if not self._disk and h - disk > DISK_AYT:
                    self._disk = True
                    self._bildir(())
                await asyncio.sleep(0.1)
                continue
            if self._disk:
                self._disk = False
                self._bildir(())
            kech = max(self._farq_keyingi - h, (self._keyingi - h) if self.kutish else 0)      # getMessages FLOOD bo'lsa bu ham kutadi
            if kech > 0:
                await asyncio.sleep(min(kech, 0.5))
                continue
            c = self.client
            if c is None:
                raise asyncio.CancelledError()
            try:
                r = await asyncio.wait_for(c(req), T.SOROV_KUT)
            except T._KUT_XATO as e:
                tin = max(FARQ_TIN, e.seconds + T.FLOOD_QOSH)
                self._farq_keyingi = time.monotonic() + tin
                self._farq_ora = min(self._farq_ora * 2, 6.0)
                self._tin = max(self._tin, self._farq_keyingi)
                self.son["flood"] += 1
                log.warning("%s: tezkor o'qishda FLOOD %s s — %d s tanaffus, so'rovlar orasi %.1f s bo'ldi", self.id, e.seconds, tin, self._farq_ora)
                self._bildir(())
            except T._AUTH_XATO:
                raise T.TokenKerak()
            except T._ALOQA_XATO as e:
                log.info("%s: aloqa xatosi (tezkor o'qish) %r", self.id, e)
                self.aloqa = False
                self._farq_keyingi = time.monotonic() + T.ALOQA_TIN
                self._bildir(())
                async with self._qulf:
                    await self._tikla(c, True)
            except Exception as e:
                if not T._nosozlik(e):
                    raise
                nosoz += 1
                self.aloqa = False
                self._farq_keyingi = time.monotonic() + T.NOSOZ_TIN[min(nosoz, len(T.NOSOZ_TIN)) - 1]
                self._bildir(())
            else:
                self._farq_keyingi = time.monotonic() + self._farq_ora
                self.son["tez"] = self.son.get("tez", 0) + 1
                if not self.aloqa:
                    self.aloqa = True
                    self._bildir(())
                return r

    async def _kochish_kut(self, hol=None):
        """Baza yozuvlari asosiy faylga ko'chirilayotgan bo'lsa tugashini kutadi: odatda bir lahza, disk band bo'lsa bir necha soniya."""
        t = time.monotonic()
        while self.baza is not None and self.baza.band():
            await asyncio.sleep(0.05)
            if hol is not None and time.monotonic() - t > DISK_AYT:
                hol["matn"] = "Disk band, bo'shashi kutilyapti…"

    def _farq_yoz(self, r, tahrir):
        """Javobdagi xabar va o'chirishlarni yozadi. tahrir=True — tahrirlar ham (ilova yopiq turgan davr); eski davrda ular kerak emas:
        xabarning o'zi oxirgi ko'rinishida keladi. Qaytaradi: (xabar raqamlari, o'zgargan suhbatlar)."""
        odam, guruh = getattr(r, "users", ()), getattr(r, "chats", ())
        xs = shaxsiy(getattr(r, "new_messages", ()))
        _, peers, bor = self._yoz(xs, odam, guruh)
        ochgan = []
        for u in getattr(r, "other_updates", ()) or ():
            if isinstance(u, types.UpdateDeleteMessages):
                ochgan += u.messages
            elif tahrir and isinstance(u, types.UpdateEditMessage) and shaxsiy([u.message]) and u.message.id not in self._jonli_tahrir:
                peers |= self._yoz([u.message], odam, guruh)[1]
        if ochgan:
            peers |= self.baza.ochirilgan(ochgan)
            self.baza.c.commit()
        self.son["xabar"] += bor
        if xs:
            d = getattr(xs[0], "date", None)
            self._sana = int(d.timestamp()) if d else self._sana
        return [m.id for m in xs], peers

    def _farq_bildir(self, peers, darrov=False):
        """Tez-tez o'zgarish: oynaga BILDIR_ORA da bir marta aytiladi (ro'yxat pirpiramasin)."""
        self._bildir_p |= peers
        h = time.monotonic()
        if darrov or h - self._bildir_t >= BILDIR_ORA:
            p, self._bildir_p, self._bildir_t = self._bildir_p, set(), h
            self._bildir(p)

    # --- (1) ilova yopiq turgan davr
    async def _voqea_qadam(self):
        r = await self._farq_sorov(self.pts)
        s, tugadi = getattr(r, "intermediate_state", None), True
        if isinstance(r, _YIROQ):
            log.info("%s: yopiq turgan davr juda uzoq — xabarlar oraliq bo'yicha o'qiladi", self.id)
            self._voqea_ish = None
        else:
            _, peers = self._farq_yoz(r, True)
            tugadi = s is None or s.pts <= self.pts or s.pts >= self._voqea
            if not tugadi:
                self.pts = s.pts
            self._bildir_p |= peers
        if tugadi:
            if self._voqea_ish:
                self._farq_oraliq, self._oyna = self._voqea_ish, list(self._voqea_ish)
            self.pts, self._voqea, self._voqea_ish = max(self._voqea, self._pts_jonli), 0, None
            self._jonli_tahrir.clear()
        self._saqla()
        self._farq_bildir(set(), tugadi)

    # --- (2) eski oraliqlar
    async def _farq_zond(self, p, eski):
        """Shu hodisadan keyingi birinchi xabar raqami; None — boshqa xabar yo'q, -1 — Telegram bunchalik eskisini bermaydi."""
        soni = 20
        for _ in range(40):
            r = await self._farq_sorov(p, soni, eski)
            if isinstance(r, _YIROQ):
                return -1
            ids = [m.id for m in shaxsiy(getattr(r, "new_messages", ()))]
            if ids:
                return min(ids)
            s = getattr(r, "intermediate_state", None)
            if s is None or s.pts <= p:
                return None
            p, soni = s.pts, None
        return None

    async def _langar_top(self, tepa, eski):
        """Shu raqamli xabar yozilgan hodisani (sal yuqorirog'ini) topadi: ma'lum nuqtalar orasidan taxmin qilib, kichik so'rovlar bilan
        aniqlashtiradi (odatda 0–6 ta). Qaytaradi: [pts, id] yoki None."""
        nuq = [self._langar_tepa] + self.langar
        yuq = min((x for x in nuq if x[1] >= tepa), key=lambda x: x[0], default=None)
        if yuq is None:
            return None
        past = max((x for x in nuq if x[1] < tepa and x[0] < yuq[0]), key=lambda x: x[0], default=[1, 0])
        if past[0] < self._farq_past:
            past = [self._farq_past, past[1]]
        n = 0
        while yuq[1] - tepa > FARQ_YAQIN and yuq[0] - past[0] > 200 and n < 40:
            n += 1
            if n % 3:
                p = past[0] + int((yuq[0] - past[0]) * (tepa - past[1] + FARQ_YAQIN // 2) / max(1, yuq[1] - past[1]))
            else:
                p = (past[0] + yuq[0]) // 2
            p = min(max(p, past[0] + 20), yuq[0] - 20)
            m = await self._farq_zond(p, eski)
            if m == -1:
                self._farq_past = max(self._farq_past, p)
                past = [p, past[1]]
            elif m is None:
                yuq = [p, yuq[1]]
            elif m > tepa:
                yuq = [p, m - 1]
            else:
                past = [p, m - 1]
        return yuq

    async def _farq_oyna(self, iv):
        """Oraliq tepasidagi bitta oynani o'qiydi: oynaning pastidan tepasiga, har so'rovda ≈100 xabar.
        Qaytaradi: False — bu yo'l bu yergacha yetmaydi (eski usul davom ettiradi)."""
        tepa, eski = iv[1], self._eskimi(iv)
        lg = await self._langar_top(tepa, eski)
        if lg is None:
            return False
        ph = lg[0]
        pl = max(ph - FARQ_OYNA, 1)
        if self._farq_past:
            pl = max(pl, min(self._farq_past + 1, ph - 1))
        past, p = None, pl
        self._oyna = None
        while p < ph:
            r = await self._farq_sorov(p, eski=eski)
            if isinstance(r, _YIROQ):
                self._farq_past = max(self._farq_past, p)
                if past is None and ph - p > 100:
                    pl = p = (p + ph) // 2
                    continue
                return False
            ids, peers = self._farq_yoz(r, False)
            if ids:
                past = min(ids) if past is None else min(past, min(ids))
                self._oyna = [past, min(max(ids), tepa)]
            self._farq_bildir(peers)
            s = getattr(r, "intermediate_state", None)
            if s is None or s.pts <= p:
                break
            p = s.pts
        if pl <= 1:
            past = 1                                    # tarixning boshi
        elif past is None or past > tepa:
            past = tepa + 1                             # bu oynada bizga kerakli xabar yo'q ekan — nuqta pastga suriladi
        if lg in self.langar:
            self.langar.remove(lg)
        self.langar.append([pl, past - 1])
        self._farq_oraliq = (past, tepa)
        return True

    async def _farq_ehtiyot(self, ish, tepa=0):
        """Tezkor o'qishning bitta qadami. Telegram bunday so'rovni rad etaversa — shu ochilishda eski usulga o'tiladi."""
        try:
            if await ish is False:
                self._farq_yetmas = max(self._farq_yetmas, tepa)
                log.info("%s: hodisalar tarixi %d-xabargacha yetmaydi — undan eskisi eski usulda o'qiladi", self.id, tepa)
            self._farq_xato = 0
        except errors.RPCError as e:
            self._farq_xato += 1
            self._farq_yoq = self._farq_xato >= FARQ_XATO
            log.warning("%s: tezkor o'qish so'rovi o'tmadi (%d-marta): %r%s", self.id, self._farq_xato, e, " — eski usulga o'tildi" if self._farq_yoq else "")
            await asyncio.sleep(2.0)

    # --- (3) bo'sh qolgan raqamlar
    def _teshiklar(self, a, b):
        """O'qilgan oraliqda bazada yo'q raqamlar (tepadan, ko'pi bilan TESHIK ta). Qaytaradi: (shu id gacha ko'rildi, raqamlar)."""
        a = max(a, b - TESHIK_ORA + 1)
        ids = self._yoqlari(a, b)[-TESHIK:]
        return (ids[0] if len(ids) == TESHIK else a), ids

    # --- ko'rsatish uchun
    def _farq_tayyor(self):
        return self._farq_st is not None and self._langar_tepa is not None and not self._farq_yoq

    def _tez(self, qoldi):
        """Haqiqiy tezlik (id/s) — oxirgi 90 soniya bo'yicha; hali o'lchanmagan bo'lsa taxmin."""
        h, o = time.monotonic(), self._olchov
        if o and qoldi > o[-1][1]:
            o.clear()                                   # ish ko'paydi (yana o'qish buyurildi) — hisob yangidan
        if not o or h - o[-1][0] >= 1.0:
            o.append((h, qoldi))
        while len(o) > 2 and h - o[0][0] > 90:
            o.pop(0)
        dt, dn = h - o[0][0], o[0][1] - qoldi
        if dt >= 4 and dn > 0:
            return dn / dt
        return TEZ_TAXMIN if self._farq_tayyor() else None
