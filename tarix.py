# -*- coding: utf-8 -*-
"""Bot oynasi: tarix fayli (.bottarix) — botning o'qib olingan hamma yozishmasini bitta faylga saqlash va boshqa kompyuterda ochish.

Shu bilan boshqa kompyuterda eski xabarlar Telegram'dan qayta o'qilmaydi: fayl ochiladi, bot tokeni kiritiladi va faqat fayl saqlangandan
keyingi hodisalar olinadi (farq.py: oxirgi ko'rilgan hodisa raqami ham faylda ketadi).

Fayl — oddiy zip (nazorat yig'indisi bilan): tarif.json (qachon, qaysi botlar, nechta xabar) va har bot uchun papka —
holat.json, odamlar.jsonl, guruhlar.jsonl, xabarlar.jsonl, suhbatlar.jsonl, belgilar.json, rasm/ (profil rasmlari), fayl/ (ochib ko'rilganlar,
ixtiyoriy). Bot TOKENI va kirish sessiyasi faylga HECH QACHON kirmaydi: bitta sessiya ikki kompyuterda ishlatilsa Telegram uni yopib qo'yadi.

Ochishda fayl avval boshidan oxirigacha tekshiriladi (buzilgan bo'lsa hech narsa yozilmaydi), keyin bor ma'lumotga QO'SHILADI: ilovadagi
xabar, belgi va izohlar o'chmaydi; bir xil xabarning yangiroq ko'rinishi qoladi.
"""
import asyncio
import itertools
import json
import logging
import os
import re
import shutil
import time
import zipfile
import zlib

import baza as B
from baza import Xato

log = logging.getLogger("botoyna")

TUR, FAYL_VER, KENG = "bot-oynasi-tarix", 1, ".bottarix"
QATOR_MAKS = 1 << 20              # bitta yozuvning eng uzuni, bayt
PORSIYA = 400                     # bazaga bir yo'la yoziladigan qatorlar (orasida ilova boshqa ishini qiladi)
BOTLAR_MAKS = 100
RASM_MAKS, FAYL_MAKS = 2 << 20, 2 << 30
JOY_ZAXIRA = 200 << 20            # diskda kamida shuncha bo'sh joy qolsin
HOLAT = ("yuqori", "ish", "chegara", "pauza", "pts", "langar", "oqil_asos", "men", "boshlangan")
ODAM = ("id", "access_hash", "first_name", "last_name", "username", "phone", "lang", "is_bot", "deleted", "premium", "photo_id", "updated",
        "toxtatgan", "bio", "toliq", "toliq_t")
GURUH = ("id", "title", "members", "updated")
XABAR = ("id", "peer", "from_id", "out", "date", "text", "kind", "info", "reply_to", "fwd", "edited", "buttons", "ent", "deleted", "qol")
SUHBAT = ("peer", "last_date", "first_date", "korilgan", "belgi", "javob_k", "kuzat", "kuzat_k")
JADVAL = {"odamlar": ("users", ODAM, "id"), "guruhlar": ("groups", GURUH, "id"), "suhbatlar": ("dialogs", SUHBAT, "peer"), "xabarlar": ("messages", XABAR, "id")}
RASM_RE = re.compile(r"\d{1,20}_\d{1,20}\.jpg")
FAYL_RE = re.compile(r"\d{1,19}(_k)?\.[A-Za-z0-9]{1,11}")


class Bekor(Exception):
    """Foydalanuvchi to'xtatdi."""


def _nom(men, bid):
    return (men or {}).get("username") or "bot%d" % bid


def fayl_nomi(botlar):
    """Bitta bot — «Namuna bot tarixi 30.12.2026.bottarix», bir nechta — «3 ta bot tarixi …»."""
    kim = _nom(botlar[0][2], botlar[0][0]) if len(botlar) == 1 else "%d ta bot" % len(botlar)
    return "%s tarixi %s%s" % (re.sub(r"[^\w-]+", "_", kim) if len(botlar) == 1 else kim, time.strftime("%d.%m.%Y"), KENG)


def _papka_hajmi(p):
    try:
        with os.scandir(p) as it:
            return sum(f.stat().st_size for f in it if f.is_file() and not f.name.endswith(".qism"))
    except OSError:
        return 0


def hisob(bot):
    """Saqlash oynasi uchun: botda nima bor (bot — tg.Bot)."""
    c, m = bot.oq, bot.men or {}
    r = c.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM messages").fetchone()
    return {"id": bot.id, "nom": m.get("ism"), "username": m.get("username"), "xabar": r[0], "dan": r[1], "gacha": r[2],
            "odam": c.execute("SELECT COUNT(*) FROM dialogs WHERE peer>0").fetchone()[0], "baza": os.path.getsize(bot.db_yol),
            "rasm": _papka_hajmi(os.path.join(bot.papka, "rasm", str(bot.id))), "fayl": _papka_hajmi(os.path.join(bot.papka, "fayl", str(bot.id)))}


# ---------------------------------------------------------------- saqlash
def saqla(yol, botlar, versiya, rasm=True, fayl=False, hol=None):
    """Tarix faylini yozadi (alohida oqimda ishlaydi). botlar: [(id, baza yo'li, men, ma'lumot papkasi)]; hol — {"foiz", "matn", "bekor"}:
    qanchasi tayyorligi shu yerga yoziladi. Yozilayotgan fayl vaqtinchalik nomda turadi. Qaytaradi: hajmi."""
    hol = hol if hol is not None else {}
    qism = yol + ".yozilmoqda"
    ulushlar, tarif = [], {"tur": TUR, "versiya": FAYL_VER, "ilova": versiya, "yaratildi": int(time.time()), "botlar": []}
    ulanish = []
    try:
        for bid, db, men, papka in botlar:
            c = B.och(db)
            c.execute("BEGIN")                          # bitta lahzadagi ko'rinish: o'qish davom etayotgan bo'lsa ham fayl ichida hammasi mos
            n = c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            ulanish.append((bid, c, men, papka, n))
            ulushlar.append(n + 500)
        jami, otdi = float(sum(ulushlar)), 0
        with zipfile.ZipFile(qism, "w", zipfile.ZIP_DEFLATED, allowZip64=True, compresslevel=6) as z:
            for (bid, c, men, papka, n), ulush in zip(ulanish, ulushlar):
                r = c.execute("SELECT MIN(date), MAX(date) FROM messages").fetchone()
                tb = {"id": bid, "username": (men or {}).get("username"), "ism": (men or {}).get("ism"), "xabar": n, "dan": r[0], "gacha": r[1],
                      "odam": c.execute("SELECT COUNT(*) FROM dialogs WHERE peer>0").fetchone()[0], "ustun": {}}
                hol["matn"] = "@%s: xabarlar yozilyapti" % _nom(men, bid)
                m = dict(c.execute("SELECT k, v FROM meta WHERE k IN (%s)" % ",".join("?" * len(HOLAT)), HOLAT).fetchall())
                z.writestr("%d/holat.json" % bid, json.dumps(m, ensure_ascii=False))
                z.writestr("%d/belgilar.json" % bid, json.dumps(B.zaxira_ol(c), ensure_ascii=False))
                for nom, (jadval, ustun, kalit) in JADVAL.items():
                    tb["ustun"][nom] = list(ustun)
                    with z.open("%d/%s.jsonl" % (bid, nom), "w", force_zip64=True) as f:
                        k = 0
                        q = c.execute("SELECT %s FROM %s ORDER BY %s" % (",".join(ustun), jadval, kalit))
                        while True:
                            rows = q.fetchmany(1000)
                            if not rows:
                                break
                            f.write("".join(json.dumps(list(x), ensure_ascii=False, separators=(",", ":")) + "\n" for x in rows).encode("utf-8"))
                            k += len(rows)
                            if hol.get("bekor"):
                                raise Bekor()
                            if nom == "xabarlar":
                                hol["foiz"] = min(94, int((otdi + k) * 95 / jami))
                for p, bor, naqsh in (("rasm", rasm, RASM_RE), ("fayl", fayl, FAYL_RE)):
                    joy = os.path.join(papka, p, str(bid))
                    if not bor or not os.path.isdir(joy):
                        continue
                    hol["matn"] = "@%s: %s qo'shilyapti" % (_nom(men, bid), "profil rasmlari" if p == "rasm" else "ochilgan rasm va fayllar")
                    for f in sorted(os.listdir(joy)):
                        if hol.get("bekor"):
                            raise Bekor()
                        if naqsh.fullmatch(f):
                            try:
                                z.write(os.path.join(joy, f), "%d/%s/%s" % (bid, p, f), zipfile.ZIP_STORED)
                            except OSError:             # shu payt keshdan o'chirilgan
                                continue
                            tb[p] = tb.get(p, 0) + 1
                otdi += ulush
                tarif["botlar"].append(tb)
            z.writestr("tarif.json", json.dumps(tarif, ensure_ascii=False))
        hol["foiz"] = 99
        os.replace(qism, yol)
        return os.path.getsize(yol)
    finally:
        for _, c, *_ in ulanish:
            c.close()
        try:
            os.remove(qism)
        except OSError:
            pass


# ---------------------------------------------------------------- o'qish va tekshirish
def _buz(nima=""):
    raise Xato("Tarix fayli buzilgan%s. Uni qaytadan saqlab yoki ko'chirib ko'ring." % (" (%s)" % nima if nima else ""))


def _json_oqi(z, nom, chek=8 << 20):
    try:
        i = z.getinfo(nom)
        if i.file_size > chek:
            _buz(nom)
        return json.loads(z.read(nom).decode("utf-8"))
    except KeyError:
        _buz("%s yo'q" % nom)
    except (ValueError, RecursionError, zipfile.BadZipFile, zlib.error, OSError, EOFError, NotImplementedError, RuntimeError):
        _buz(nom)


def korish(yol):
    """Fayl ichida nima borligi: {"yaratildi", "ilova", "botlar": [{"id", "username", "ism", "xabar", "odam", "dan", "gacha", "rasm", "fayl"}]}."""
    try:
        with zipfile.ZipFile(yol) as z:
            t = _json_oqi(z, "tarif.json", 1 << 20)
    except (zipfile.BadZipFile, OSError):
        raise Xato("Bu «Bot oynasi» tarix fayli emas yoki u to'liq ko'chirilmagan.") from None
    if not isinstance(t, dict) or t.get("tur") != TUR:
        raise Xato("Bu «Bot oynasi» tarix fayli emas.")
    if not isinstance(t.get("versiya"), int) or t["versiya"] > FAYL_VER:
        raise Xato("Bu fayl ilovaning yangiroq versiyasida saqlangan. Avval shu kompyuterdagi ilovani yangilang.")
    botlar = t.get("botlar")
    if not isinstance(botlar, list) or not 0 < len(botlar) <= BOTLAR_MAKS:
        _buz("botlar")
    r, bor = [], set()

    def son(v):
        return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 1 << 53 else 0
    for b in botlar:
        if not isinstance(b, dict) or not 10 ** 5 <= son(b.get("id")) < 10 ** 12 or b["id"] in bor or not isinstance(b.get("ustun"), dict):
            _buz("botlar")
        bor.add(b["id"])
        un, ism = b.get("username"), b.get("ism")
        r.append({"id": b["id"], "username": un if isinstance(un, str) and re.fullmatch(r"\w{3,40}", un) else None, "ism": ism[:80] if isinstance(ism, str) else None,
                  "xabar": son(b.get("xabar")), "odam": son(b.get("odam")), "dan": son(b.get("dan")), "gacha": son(b.get("gacha")),
                  "rasm": son(b.get("rasm")), "fayl": son(b.get("fayl"))})
    return {"yaratildi": son(t.get("yaratildi")), "ilova": str(t.get("ilova") or "")[:20], "botlar": r}


def _butun(v, past=0, yuq=1 << 62):
    return v if isinstance(v, int) and not isinstance(v, bool) and past <= v < yuq else None


def _matn(v, uzun):
    return v[:uzun] if isinstance(v, str) else None


def _ich(v, tur):
    """Xabarning ichki (JSON) maydoni: kutilgan ko'rinishda bo'lmasa — tashlab yuboriladi, xabarning o'zi qoladi."""
    if not isinstance(v, str) or len(v) > 1 << 18:
        return None
    try:
        d = json.loads(v)
    except (ValueError, RecursionError):
        return None
    return d if isinstance(d, tur) and d else None


def _bezakmi(e):
    return (isinstance(e, list) and 3 <= len(e) <= 4 and isinstance(e[0], str) and len(e[0]) <= 2 and all(_butun(q, 0, 1 << 20) is not None for q in e[1:3])
            and (len(e) == 3 or e[3] is None or (isinstance(e[3], str) and len(e[3]) <= 4096)))


def _odam(d):
    i = _butun(d["id"], 1)
    if i is None:
        return None
    ah = d["access_hash"]
    un = _matn(d["username"], 40)
    return {"id": i, "access_hash": ah if isinstance(ah, int) and not isinstance(ah, bool) and -(1 << 63) <= ah < 1 << 63 else None,
            "first_name": _matn(d["first_name"], 256), "last_name": _matn(d["last_name"], 256), "username": un if un and re.fullmatch(r"\w+", un) else None,
            "phone": _matn(d["phone"], 32), "lang": _matn(d["lang"], 16), "is_bot": int(d["is_bot"] == 1), "deleted": int(d["deleted"] == 1), "premium": int(d["premium"] == 1),
            "photo_id": _butun(d["photo_id"], -(1 << 63), 1 << 63), "updated": _butun(d["updated"]) or 0, "toxtatgan": _butun(d["toxtatgan"], 1),
            "bio": _matn(d["bio"], 1000), "toliq": B._dumps(_ich(d["toliq"], dict)), "toliq_t": _butun(d["toliq_t"])}


def _guruh(d):
    i = _butun(d["id"], 1)
    return None if i is None else {"id": i, "title": _matn(d["title"], 256) or "Guruh", "members": _butun(d["members"]), "updated": _butun(d["updated"]) or 0}


def _xabar(d):
    i, p = _butun(d["id"], 1), _butun(d["peer"], -(1 << 62))
    if i is None or not p:
        return None
    k, ent = d["kind"], _ich(d["ent"], list)
    return {"id": i, "peer": p, "from_id": _butun(d["from_id"], 1), "out": int(d["out"] == 1), "date": _butun(d["date"], 0, 1 << 40) or 0,
            "text": _matn(d["text"], 20000), "kind": k if isinstance(k, str) and re.fullmatch(r"[a-z_]{1,20}", k) else None, "info": _ich(d["info"], dict),
            "reply_to": _butun(d["reply_to"], 1), "fwd": _ich(d["fwd"], dict), "edited": _butun(d["edited"], 1, 1 << 40), "buttons": _ich(d["buttons"], list),
            "ent": ent if ent and len(ent) <= 500 and all(_bezakmi(e) for e in ent) else None, "deleted": int(d["deleted"] == 1), "qol": 1 if d["qol"] == 1 else None}


def _suhbat(d):
    p = _butun(d["peer"], -(1 << 62))
    return None if not p else dict({k: _butun(d[k]) for k in SUHBAT[1:]}, peer=p, belgi=int(d["belgi"] == 1))


_OQI = {"odamlar": _odam, "guruhlar": _guruh, "suhbatlar": _suhbat, "xabarlar": _xabar}


def qatorlar(z, bid, nom, ustun):
    """Fayldagi bitta jadval qatorlari — tekshirilgan ko'rinishda (yaroqsiz qator bo'lsa butun fayl rad etiladi)."""
    asl, oqi = JADVAL[nom][1], _OQI[nom]
    if not isinstance(ustun, list) or not all(isinstance(u, str) for u in ustun) or asl[0] not in ustun:
        _buz(nom)
    try:
        with z.open("%d/%s.jsonl" % (bid, nom)) as f:
            while True:
                q = f.readline(QATOR_MAKS)
                if not q:
                    return
                if not q.endswith(b"\n"):
                    _buz(nom)
                v = json.loads(q.decode("utf-8"))
                if not isinstance(v, list) or len(v) != len(ustun):
                    _buz(nom)
                if b"\\u" in q:
                    json.dumps(v, ensure_ascii=False).encode("utf-8")        # yarim qolgan belgi (surrogat) bazaga sig'maydi: xato beradi
                d = dict.fromkeys(asl)
                d.update((u, x) for u, x in zip(ustun, v) if u in d)
                d = oqi(d)
                if d is None:
                    _buz(nom)
                yield d
    except KeyError:
        _buz("%s yo'q" % nom)
    except (ValueError, RecursionError, zipfile.BadZipFile, zlib.error, OSError, EOFError, NotImplementedError, RuntimeError) as e:
        if isinstance(e, Xato):
            raise
        _buz(nom)


def holat_oqi(z, bid):
    """Botning o'qish holati: qaysi raqamlar o'qilgan, oxirgi ko'rilgan hodisa va h.k."""
    m = _json_oqi(z, "%d/holat.json" % bid)
    if not isinstance(m, dict):
        _buz("holat")

    def son(k):
        try:
            return max(0, int(m.get(k) or 0))
        except (TypeError, ValueError):
            return 0

    def juft(k):
        try:
            v = json.loads(m.get(k) or "[]")
            return [[int(a), int(b)] for a, b in v][:5000]
        except (TypeError, ValueError):
            return []
    try:
        men = json.loads(m.get("men") or "null")
    except (TypeError, ValueError):
        men = None
    return {"yuqori": son("yuqori"), "chegara": son("chegara"), "pts": son("pts"), "oqil_asos": son("oqil_asos"), "pauza": m.get("pauza") == "1",
            "boshlangan": bool(m.get("boshlangan")), "ish": [[a, b] for a, b in juft("ish") if 1 <= a <= b], "langar": [[a, b] for a, b in juft("langar") if a > 0 and b >= 0],
            "men": men if isinstance(men, dict) and men.get("id") == bid else None}


def tekshir(yol, bot_idlari, hol):
    """Butun faylni boshidan oxirigacha o'qib chiqadi (alohida oqimda). Qaytaradi: {bot id: xabarlar soni}."""
    sanoq = {}
    with zipfile.ZipFile(yol) as z:
        t = _json_oqi(z, "tarif.json", 1 << 20)
        kerak = [b for b in t["botlar"] if b["id"] in bot_idlari]
        jami, n = max(1, sum(b.get("xabar") or 0 for b in kerak)), 0
        for b in kerak:
            holat_oqi(z, b["id"])
            B.zaxira_tekshir(_json_oqi(z, "%d/belgilar.json" % b["id"], 64 << 20))
            for nom in JADVAL:
                for _ in qatorlar(z, b["id"], nom, b["ustun"].get(nom)):
                    if nom == "xabarlar":
                        n += 1
                        sanoq[b["id"]] = sanoq.get(b["id"], 0) + 1
                        if n % 2000 == 0:
                            hol["foiz"] = min(30, n * 30 // jami)
                            if hol.get("bekor"):
                                raise Bekor()
    return sanoq


# ---------------------------------------------------------------- oraliqlar
def _toldirgich(ish, yuqori, tepa):
    """O'qilmagan oraliqlar [1…tepa] ichida: shu bazada noma'lum raqamlar."""
    q = [[a, min(b, tepa)] for a, b in ish if a <= tepa]
    if yuqori < tepa:
        q.append([yuqori + 1, tepa])
    q.sort()
    r = []
    for a, b in q:
        if r and a <= r[-1][1] + 1:
            r[-1][1] = max(r[-1][1], b)
        else:
            r.append([a, b])
    return r


def oraliq_qosh(ish1, yuq1, ish2, yuq2):
    """Ikki bazada ham o'qilmagan raqamlar (qolgani kamida bittasida bor). Qaytaradi: (oraliqlar tepadan pastga, umumiy tepa)."""
    tepa = max(yuq1, yuq2)
    a, b, r, i, j = _toldirgich(ish1, yuq1, tepa), _toldirgich(ish2, yuq2, tepa), [], 0, 0
    while i < len(a) and j < len(b):
        l, h = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if l <= h:
            r.append([l, h])
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return r[::-1], tepa


# ---------------------------------------------------------------- ochish (bazaga qo'shish)
async def _porsiya(gen):
    """Generatordan navbatdagi PORSIYA ta qator (o'qish va tekshirish alohida oqimda)."""
    return await asyncio.to_thread(lambda: list(itertools.islice(gen, PORSIYA)))


async def och(bot, yol, hol, ulush=(30, 100)):
    """Fayldagi shu botning tarixini uning bazasiga qo'shadi (bot — tg.Bot; ulangan bo'lishi ham, bo'lmasligi ham mumkin).
    Ilova bu paytda ishlab turadi. Qaytaradi: hisobot."""
    b, bid = bot.baza, bot.id
    h = {"bot": bid, "xabar": 0, "yangilandi": 0, "odam": 0, "suhbat": 0, "rasm": 0, "fayl": 0}
    bot.tarix_band = True                           # shu payt eski xabarlar o'qilmaydi: oraliqlar almashadi
    try:
        with zipfile.ZipFile(yol) as z:
            t = next(x for x in _json_oqi(z, "tarif.json", 1 << 20)["botlar"] if x["id"] == bid)
            ust, hz = t["ustun"], holat_oqi(z, bid)
            yangi_baza = not b.meta("boshlangan") and not b.max_id()
            if yangi_baza and hz["oqil_asos"]:
                b.meta_yoz(oqil_asos=hz["oqil_asos"])
            asos, asos_f = B._asos(b.c) or 0, hz["oqil_asos"]
            # guruh va odamlar
            g = qatorlar(z, bid, "guruhlar", ust.get("guruhlar"))
            while True:
                rows = await _porsiya(g)
                if not rows:
                    break
                bor = {r[0]: r[1] or 0 for r in b.c.execute("SELECT id, updated FROM groups")}
                b.guruh_yoz([r for r in rows if r["updated"] > bor.get(r["id"], -1)])
            g = qatorlar(z, bid, "odamlar", ust.get("odamlar"))
            while True:
                rows = await _porsiya(g)
                if not rows:
                    break
                h["odam"] += _odam_yoz(b, rows)
                b.c.commit()
                await bot._kochish_kut(hol)
                await asyncio.sleep(0)
            # xabarlar
            eski_dlg = set() if yangi_baza else {r[0] for r in b.c.execute("SELECT peer FROM dialogs WHERE n>0")}
            g, n, jami = qatorlar(z, bid, "xabarlar", ust.get("xabarlar")), 0, max(1, t.get("xabar") or 1)
            while True:
                rows = await _porsiya(g)
                if not rows:
                    break
                y, o = _xabar_yoz(b, rows)
                b.c.commit()
                await bot._kochish_kut(hol)
                h["xabar"] += y
                h["yangilandi"] += o
                n += len(rows)
                hol["foiz"] = int(ulush[0] + (ulush[1] - ulush[0]) * 0.85 * min(1.0, n / jami))
                hol["matn"] = "@%s: xabarlar qo'shilyapti — %d / %d" % (_nom(hz["men"], bid), n, jami)
                await asyncio.sleep(0)
            # suhbat ma'lumoti va belgilar
            g = qatorlar(z, bid, "suhbatlar", ust.get("suhbatlar"))
            while True:
                rows = await _porsiya(g)
                if not rows:
                    break
                _suhbat_yoz(b, rows, eski_dlg, asos, asos_f)
                b.c.commit()
                await bot._kochish_kut(hol)
                await asyncio.sleep(0)
            b.zaxira_tikla(B.zaxira_tekshir(_json_oqi(z, "%d/belgilar.json" % bid, 64 << 20)))
            h["suhbat"] = b.c.execute("SELECT COUNT(*) FROM dialogs").fetchone()[0]
            _holat_qosh(bot, hz)
            bot._saqla(boshlangan=1, chegara=bot.chegara, pauza=int(bot.pauza))
            hol["matn"] = "@%s: rasmlar ko'chirilyapti" % _nom(hz["men"], bid)
            hol["foiz"] = int(ulush[0] + (ulush[1] - ulush[0]) * 0.9)
            h["rasm"], h["fayl"] = await asyncio.to_thread(_fayl_chiqar, z, bid, bot.papka)
            bot._kesh_hajm = None
    finally:
        bot.tarix_band = False
        bot._gacha_kesh = (None, None)
        bot._skan_ev.set()
        bot._bildir(None)
    log.info("%s: tarix fayli ochildi — %d xabar, %d odam qo'shildi, %d xabar yangilandi", bid, h["xabar"], h["odam"], h["yangilandi"])
    return h


def _odam_yoz(b, rows):
    """Odamlar: yo'g'i qo'shiladi; bori — fayldagisi yangiroq bo'lsa yangilanadi. Qaytaradi: qo'shilganlar soni."""
    bor = {}
    ids = [r["id"] for r in rows]
    for i in range(0, len(ids), 500):
        q = ids[i:i + 500]
        bor.update((r[0], (r[1] or 0, r[2])) for r in b.c.execute("SELECT id, updated, access_hash FROM users WHERE id IN (%s)" % ",".join("?" * len(q)), q))
    yoz = [r for r in rows if r["id"] not in bor or r["updated"] > bor[r["id"]][0] or (bor[r["id"]][1] is None and r["access_hash"] is not None)]
    b.user_yoz(yoz)
    b.c.executemany("UPDATE users SET updated=:updated, toxtatgan=COALESCE(toxtatgan, CASE WHEN :yangi=1 THEN :toxtatgan END), bio=COALESCE(:bio, bio), "
                    "toliq=COALESCE(:toliq, toliq), toliq_t=COALESCE(:toliq_t, toliq_t) WHERE id=:id", [dict(r, yangi=int(r["id"] not in bor)) for r in yoz])
    return sum(1 for r in yoz if r["id"] not in bor)


def _xabar_yoz(b, rows):
    """Xabarlar: yo'g'i qo'shiladi; bori — fayldagi nusxasi keyinroq tahrirlangan bo'lsa yangilanadi, o'chirilgani belgilanadi."""
    ids = [r["id"] for r in rows]
    bor = {r[0]: r for r in b.c.execute("SELECT id, edited, deleted FROM messages WHERE id IN (%s)" % ",".join("?" * len(ids)), ids)}
    yangi = [r for r in rows if r["id"] not in bor]
    tahrir = [r for r in rows if r["id"] in bor and (r["edited"] or 0) > (bor[r["id"]][1] or 0)]
    ochgan = [r["id"] for r in rows if r["deleted"] and (r["id"] not in bor or not bor[r["id"]][2])]
    saqla_ochgan = [r["id"] for r in tahrir if bor[r["id"]][2]]              # yozish «o'chirilgan» belgisini olib tashlaydi — joyiga qaytariladi
    b.xabar_yoz(yangi + tahrir)
    if ochgan or saqla_ochgan:
        b.ochirilgan(ochgan + saqla_ochgan)
    b.qol_yoz([r["id"] for r in rows if r["qol"]])
    return len(yangi), len(set(r["id"] for r in tahrir) | {i for i in ochgan if i in bor})


def _suhbat_yoz(b, rows, eski, asos, asos_f):
    """Suhbat ma'lumoti: bot bazasidan olingan (xabari yo'q) odamlar ham ro'yxatga tushadi; o'qilganlik — qaysi kompyuterda ko'proq ko'rilgan bo'lsa."""
    b.c.executemany(B._A_DLG, [{"id": r["peer"], "faol": r["last_date"], "qoshilgan": r["first_date"]} for r in rows])
    for r in rows:
        if r["peer"] not in eski:
            b.c.execute("UPDATE dialogs SET korilgan=:korilgan, belgi=:belgi, javob_k=:javob_k, kuzat=:kuzat, kuzat_k=:kuzat_k WHERE peer=:peer",
                        dict(r, korilgan=r["korilgan"] if r["korilgan"] is not None or asos_f == asos else asos_f))
            continue
        k = b.c.execute("SELECT korilgan FROM dialogs WHERE peer=?", (r["peer"],)).fetchone()[0]
        bu, u = asos if k is None else k, asos_f if r["korilgan"] is None else r["korilgan"]
        b.c.execute("UPDATE dialogs SET korilgan=?, javob_k=NULLIF(MAX(COALESCE(javob_k,0), ?), 0), kuzat_k=CASE WHEN kuzat IS NULL THEN kuzat_k "
                    "ELSE NULLIF(MAX(COALESCE(kuzat_k,0), ?), 0) END WHERE peer=?", (k if u <= bu else u, r["javob_k"] or 0, r["kuzat_k"] or 0, r["peer"]))


def _holat_qosh(bot, f):
    """O'qilgan oraliqlar, chegara va oxirgi ko'rilgan hodisa birlashtiriladi."""
    b = bot.baza
    if not b.meta("boshlangan"):
        bot.ish, bot.yuqori, bot.chegara, bot.pauza, bot.pts = [list(x) for x in f["ish"]], f["yuqori"], f["chegara"], f["pauza"], f["pts"]
        bot.langar = f["langar"]
        if f["men"]:
            bot.men = bot.men or f["men"]
            b.meta_yoz(men=json.dumps(bot.men, ensure_ascii=False))
    else:
        bot.ish, bot.yuqori = oraliq_qosh(bot.ish, bot.yuqori, f["ish"], f["yuqori"])
        bot.chegara = min(bot.chegara, f["chegara"])
        bot.langar = bot.langar + [x for x in f["langar"] if x not in bot.langar]
        if f["pts"] and bot.pts and f["pts"] < bot.pts and bot._langar_tepa is None:
            bot.pts = f["pts"]                      # fayl eskiroq: undan keyingi tahrir va o'chirishlar qayta ko'rib chiqiladi
    if bot._langar_tepa is None:                    # hali ulanmagan: _saqla bularni yozmaydi
        b.meta_yoz(langar=json.dumps(bot.langar), pts=bot.pts)
    bot._farq_oraliq, bot._oyna, bot._farq_yetmas = None, None, 0


def _fayl_chiqar(z, bid, papka):
    """Profil rasmlari va (bo'lsa) ochib ko'rilgan fayllar nusxasi — faqat yo'qlari."""
    sanoq = {"rasm": 0, "fayl": 0}
    bosh = "%d/" % bid
    for i in z.infolist():
        q = i.filename.split("/")
        if not i.filename.startswith(bosh) or len(q) != 3 or q[1] not in sanoq:
            continue
        tur, nom = q[1], q[2]
        if not (RASM_RE if tur == "rasm" else FAYL_RE).fullmatch(nom) or i.file_size > (RASM_MAKS if tur == "rasm" else FAYL_MAKS):
            continue
        joy = os.path.join(papka, tur, str(bid))
        yol = os.path.join(joy, nom)
        if os.path.exists(yol):
            continue
        try:
            os.makedirs(joy, exist_ok=True)
            with z.open(i) as f, open(yol + ".qism", "wb") as t:
                shutil.copyfileobj(f, t, 1 << 20)
            os.replace(yol + ".qism", yol)
            sanoq[tur] += 1
        except (OSError, zipfile.BadZipFile, zlib.error, EOFError):
            log.info("%s: tarix faylidagi %s ko'chirilmadi", bid, tur)
    return sanoq["rasm"], sanoq["fayl"]


def nusxa(manba, yol, foiz):
    """Bosilgan tarix faylidan nusxa oladi; foiz(n) — necha foizi ko'chgani. Qaytaradi: ko'chgan hajmi."""
    hajm, n = os.path.getsize(manba), 0
    with open(manba, "rb") as f, open(yol, "wb") as g:
        while True:
            q = f.read(4 << 20)
            if not q:
                return n
            g.write(q)
            n += len(q)
            foiz(min(99, n * 100 // max(1, hajm)))


def joy_tekshir(papka, kerak):
    bosh = shutil.disk_usage(papka).free
    if bosh < kerak + JOY_ZAXIRA:
        raise Xato("Diskda joy yetmaydi: %d MB kerak, bo'sh joy %d MB." % ((kerak + JOY_ZAXIRA) // 1048576, bosh // 1048576))
