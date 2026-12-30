# -*- coding: utf-8 -*-
"""Bot oynasi: profil oynasi uchun ma'lumot — odam yoki guruh haqida hammasi bir joyda.

Ikki qismda keladi: hisob() — bazadan, darrov (yozishma soni, faolligi, rasm-fayllari, umumiy guruhlari); profil_tg() — Telegram'dan
(o'zi haqida, tug'ilgan kuni, kanali, profil rasmlari) — bitta-ikkita so'rov, javobi bazada qoladi: keyin internetsiz ham ko'rinadi.
"""
import asyncio
import logging
import os
import time
from datetime import datetime, timedelta

from telethon import errors, functions, types

import baza as B

T = None                    # tg.py o'zini shu yerga qo'yadi

log = logging.getLogger("botoyna")

PROFIL_YANGI = 600          # Telegram'dan olingan ma'lumot shuncha soniya qayta so'ralmaydi
PROFIL_RASM = 30            # ko'rsatiladigan profil rasmlari soni
ODDIY_SOAT = 20             # «odatda qaysi soatlarda yozadi» — kamida shuncha xabar bo'lsa aytiladi


def _ustunlar(c, peer, bosh, oxir):
    """Faollik grafigi: qisqa yozishma — kunma-kun, uzunrog'i — haftama-hafta, yildan ko'prog'i — oyma-oy.
    Qaytaradi: {"birlik": "kun|hafta|oy", "ustun": [[boshlanish vaqti, u yozgan, bot yozgan], …]}."""
    a, z = datetime.fromtimestamp(bosh), datetime.fromtimestamp(max(oxir, bosh))
    kunlar = (z.date() - a.date()).days + 1
    bugun = z.replace(hour=0, minute=0, second=0, microsecond=0)
    chek = []
    if kunlar <= 31:
        birlik, n = "kun", max(kunlar, 7)
        chek = [bugun - timedelta(days=n - 1 - i) for i in range(n)]
    elif kunlar <= 370:
        birlik = "hafta"
        dush = bugun - timedelta(days=bugun.weekday())
        n = (dush.date() - a.date()).days // 7 + 2
        chek = [dush - timedelta(days=7 * (n - 1 - i)) for i in range(n)]
    else:
        birlik, n = "oy", min(24, (z.year - a.year) * 12 + z.month - a.month + 1)
        y, m = z.year, z.month
        for _ in range(n):
            chek.append(datetime(y, m, 1))
            y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        chek.reverse()
    vaqt = [int(x.timestamp()) for x in chek]
    ust, k = [[t, 0, 0] for t in vaqt], 0
    for d, chiq, son in c.execute("SELECT date/3600*3600, out, COUNT(*) FROM messages WHERE peer=? AND date>=? AND kind IS NOT 'service' "
                                  "GROUP BY 1, 2 ORDER BY 1", (peer, vaqt[0])):
        while k + 1 < len(ust) and d >= ust[k + 1][0]:
            k += 1
        ust[k][2 if chiq else 1] += son
    return {"birlik": birlik, "ustun": ust}


def _odatda(c, peer):
    """Odam ko'proq qaysi soatlarda yozadi: xabarlarining kamida yarmi tushadigan eng qisqa oraliq (boshi, oxiri) yoki None."""
    s = [0] * 24
    for soat, n in c.execute("SELECT CAST(strftime('%H', date, 'unixepoch', 'localtime') AS INTEGER), COUNT(*) FROM messages "
                             "WHERE peer=? AND out=0 AND kind IS NOT 'service' GROUP BY 1", (peer,)):
        s[soat] = n
    jami = sum(s)
    if jami < ODDIY_SOAT:
        return None
    for uzun in range(2, 9):
        eng, bosh = max((sum(s[(b + i) % 24] for i in range(uzun)), -b) for b in range(24))
        if eng * 2 >= jami:
            return [-bosh, (-bosh + uzun) % 24]
    return None


def hisob(yol, peer):
    """Bazadagi hamma ma'lumot (alohida oqimda, o'z ulanishi bilan). Odam bazada umuman bo'lmasa — None."""
    c = B.och(yol)
    try:
        d = B.suhbat(c, peer)
        u = c.execute("SELECT * FROM users WHERE id=?", (peer,)).fetchone() if peer > 0 else None
        if d is None and u is None:
            return None
        r = {"peer": peer, "suhbat": d is not None}
        for k in ("first_name", "last_name", "username", "phone", "lang", "is_bot", "premium", "photo_id", "toxtatgan", "bio"):
            r[k] = u[k] if u is not None else None
        r["udel"] = u["deleted"] if u is not None else 0
        r["toliq"] = B._j(u["toliq"]) if u is not None else None
        for k in ("title", "members", "n", "n_in", "last_id", "last_date", "first_date", "izoh", "qadalgan", "arxiv", "ovozsiz", "jim", "jildlar", "oq", "belgi", "jv", "kz"):
            r[k] = d.get(k) if d else None
        if d and d["n"]:
            r["media"] = B.media(c, peer, "rasm", limit=1)["sanoq"]
            a = c.execute("SELECT MIN(date), MAX(date), MAX(CASE WHEN out=0 AND kind IS NOT 'service' THEN date END) FROM messages WHERE peer=? AND date>0", (peer,)).fetchone()
            r["birinchi"], r["oxirgi"], r["oxirgi_kirgan"] = a[0], a[1], a[2]
            if a[0]:
                r["faollik"] = _ustunlar(c, peer, a[0], int(time.time()))
            if peer > 0:
                r["odatda"] = _odatda(c, peer)
        if peer > 0:
            r["guruhlar"] = [{"peer": x[0], "title": x[1], "n": x[2]} for x in c.execute(
                "SELECT m.peer, g.title, COUNT(*) FROM messages m LEFT JOIN groups g ON g.id=-m.peer WHERE m.peer<0 AND m.from_id=? "
                "GROUP BY m.peer ORDER BY 3 DESC LIMIT 20", (peer,))]
        else:
            r["azolar"] = [dict(x) for x in c.execute(
                "SELECT m.from_id AS peer, u.first_name, u.last_name, u.username, u.photo_id, COUNT(*) AS n FROM messages m "
                "LEFT JOIN users u ON u.id=m.from_id WHERE m.peer=? AND m.out=0 AND m.from_id IS NOT NULL AND m.kind IS NOT 'service' "
                "GROUP BY m.from_id ORDER BY n DESC LIMIT 12", (peer,))]
        return r
    finally:
        c.close()


class Profil:
    """tg.Bot ning profil qismi."""

    def _prof_boshla(self):
        self._prof = {}             # peer -> {"vaqt", "rasm": [Photo, …], "jami"}

    async def _prof_sorov(self, req):
        """Limitga kirmaydigan bitta so'rov (o'qish navbatidan tashqarida)."""
        try:
            return await asyncio.wait_for(self.client(req), T.AMAL_KUT)
        except T._KUT_XATO as e:
            raise T.Xato("Telegram %s kutishni so'radi." % T.muddat(e.seconds))
        except T._AUTH_XATO:
            raise T.Xato("Bot ulanmagan.")
        except T._ALOQA_XATO:
            raise T.Xato("Telegram javob bermadi. Internetni tekshiring.")

    async def profil_tg(self, peer):
        """Telegram'dagi ma'lumot: «o'zi haqida», tug'ilgan kuni, shaxsiy kanali, profil rasmlari soni. Bazadagi nusxasi ham yangilanadi."""
        self._tayyormi()
        p = self._prof.get(peer)
        if p is None or time.time() - p["vaqt"] > PROFIL_YANGI:
            if peer > 0:
                await self._profil_odam(peer)
            else:
                await self._profil_guruh(peer)
        r = self.oq.execute("SELECT first_name, last_name, username, phone, lang, is_bot, premium, photo_id, deleted AS udel, bio, toliq FROM users WHERE id=?", (peer,)).fetchone() \
            if peer > 0 else self.oq.execute("SELECT title, members FROM groups WHERE id=?", (-peer,)).fetchone()
        d = dict(r) if r else {}
        if "toliq" in d:
            d["toliq"] = B._j(d["toliq"])
        d["rasmlar"] = len(self._prof.get(peer, {}).get("rasm", ()))
        if peer < 0:
            d["bio"] = self._prof.get(peer, {}).get("bio")
        return d

    async def _profil_odam(self, peer):
        ip = await self._kirish_peer(peer)
        iu = types.InputUser(ip.user_id, ip.access_hash)
        try:
            f = await self._prof_sorov(functions.users.GetFullUserRequest(iu))
        except errors.RPCError as e:
            log.info("%s: to'liq profil olinmadi (%s)", self.id, type(e).__name__)
            raise T.Xato("Telegram bu odam haqida ma'lumot bermadi.")
        if self.baza is None:
            return
        self._yoz([], f.users, f.chats)
        u, t = f.full_user, {}
        dr = getattr(u, "birthday", None)
        if dr is not None and dr.day and dr.month:
            t["tugilgan"] = [dr.day, dr.month, getattr(dr, "year", None)]
        kid = getattr(u, "personal_channel_id", None)
        kan = next((x for x in f.chats if x.id == kid), None) if kid else None
        if kan is not None and getattr(kan, "title", None):
            t["kanal"] = {"nom": kan.title, "username": getattr(kan, "username", None)}
        rasm = []
        if isinstance(getattr(u, "profile_photo", None), types.Photo) or self.baza.c.execute("SELECT photo_id FROM users WHERE id=?", (peer,)).fetchone()[0]:
            try:
                q = await self._prof_sorov(functions.photos.GetUserPhotosRequest(user_id=iu, offset=0, max_id=0, limit=PROFIL_RASM))
                rasm = [x for x in q.photos if isinstance(x, types.Photo)]
            except (errors.RPCError, T.Xato) as e:
                log.info("%s: profil rasmlari ro'yxati olinmadi (%s)", self.id, type(e).__name__)
        if not rasm and isinstance(getattr(u, "profile_photo", None), types.Photo):
            rasm = [u.profile_photo]
        t["rasm"] = len(rasm)
        if self.baza is None:
            return
        self.baza.c.execute("UPDATE users SET bio=?, toliq=?, toliq_t=? WHERE id=?", ((u.about or "").strip() or None, B._dumps(t), int(time.time()), peer))
        self.baza.c.commit()
        self._prof[peer] = {"vaqt": time.time(), "rasm": rasm}
        self._bildir({peer})

    async def _profil_guruh(self, peer):
        try:
            f = await self._prof_sorov(functions.messages.GetFullChatRequest(-peer))
        except errors.RPCError:
            raise T.Xato("Telegram bu guruh haqida ma'lumot bermadi (bot guruhdan chiqqan bo'lishi mumkin).")
        if self.baza is None:
            return
        self._yoz([], f.users, f.chats)
        ph = getattr(f.full_chat, "chat_photo", None)
        self._prof[peer] = {"vaqt": time.time(), "rasm": [ph] if isinstance(ph, types.Photo) else [], "bio": (getattr(f.full_chat, "about", "") or "").strip() or None}

    async def profil_rasm(self, peer, n=0):
        """Profil rasmining katta ko'rinishi (keshlanadi): n — nechanchisi (0 — hozirgisi). Yo'q bo'lsa None."""
        if self.oq is None:
            return None
        papka = os.path.join(self.papka, "rasm", str(self.id), "katta")
        r = self.oq.execute("SELECT access_hash, photo_id FROM users WHERE id=?", (peer,)).fetchone() if peer > 0 else None
        ro = self._prof.get(peer, {}).get("rasm", [])
        pid = ro[n].id if n < len(ro) else (r["photo_id"] if r is not None and n == 0 else None)
        if not pid:
            return None
        yol = os.path.join(papka, "%d_%d.jpg" % (peer, pid))
        if os.path.exists(yol):
            return yol
        if self.client is None or self.holat != "tayyor":
            return None
        try:
            if n < len(ro):
                data = await asyncio.wait_for(self.client.download_media(ro[n], file=bytes), 60)
            elif r["access_hash"] is None:
                return None
            else:
                yukla = getattr(self.client, "_download_file", None) or self.client.download_file
                data = await asyncio.wait_for(yukla(types.InputPeerPhotoFileLocation(peer=types.InputPeerUser(peer, r["access_hash"]), photo_id=pid, big=True), bytes), 60)
        except (errors.RPCError,) + T._ALOQA_XATO as e:
            log.info("%s: profil rasmi (katta) olinmadi: %s", self.id, type(e).__name__)
            return None
        if not data:
            return None
        os.makedirs(papka, exist_ok=True)
        with open(yol + ".qism", "wb") as fh:
            fh.write(data)
        os.replace(yol + ".qism", yol)
        return yol
