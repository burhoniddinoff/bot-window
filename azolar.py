# -*- coding: utf-8 -*-
"""Bot oynasi: botning O'Z bazasidagi foydalanuvchilar ro'yxatini ilovaga qo'shadi.

Telegram botga «kim yozgan» ro'yxatini bermaydi, eski xabarlarni esa juda sekin beradi. Lekin deyarli
har bir bot o'z bazasida foydalanuvchilarini saqlaydi — shu ro'yxatni ilovaga qo'shsak, yozishmasi
hali o'qilmagan odamlar ham ro'yxatda, qidiruvda va CSV faylda ko'rinadi.

  python azolar.py <bot> <fayl> [--data PAPKA]

  <bot>   bot id si yoki @username (ilovaga allaqachon qo'shilgan bot)
  <fayl>  ro'yxat fayli; «-» bo'lsa standart kirishdan o'qiladi. Ikki ko'rinishdan biri:
          * JSON qatorlar: {"id": 1, "ism": "...", "username": "...", "qoshilgan": 1700000000, "faol": 1700000000}
          * sarlavhali CSV/TSV: id; ism (yoki name / first_name + last_name); username;
            qoshilgan (joined / created); faol (seen / last_seen) — sana unix soniya,
            «DD.MM.YYYY HH:MM» yoki «YYYY-MM-DD HH:MM:SS» bo'lishi mumkin.

Ilova ochiq turganda ham ishlatsa bo'ladi. Qayta ishlatish xavfsiz: bor odamlar takrorlanmaydi,
Telegram'dan kelgan to'liq ma'lumot va o'qilgan yozishmalar o'zgarmaydi.
"""
import argparse
import csv
import glob
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from baza import Baza  # noqa: E402

_ID = ("id", "user_id", "uid", "tg_id", "telegram_id", "chat_id")
_ISM = ("ism", "name", "full_name", "fullname", "first_name")
_FAM = ("familiya", "last_name")
_UN = ("username", "user_name", "login")
_QOSH = ("qoshilgan", "joined", "created", "created_at", "date", "reg_date", "registered")
_FAOL = ("faol", "seen", "last_seen", "last_active", "updated", "updated_at")


def _vaqt(v):
    """Sana -> unix soniya (tushunilmasa None)."""
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    try:
        t = float(s)
        return int(t / 1000 if t > 1e11 else t)        # millisekund bo'lsa ham
    except ValueError:
        pass
    s = s.replace("T", " ").split(".")[0].split("+")[0].strip() if s[:4].isdigit() and s[4:5] == "-" else s
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return int(time.mktime(time.strptime(s, f)))
        except ValueError:
            continue
    return None


def _ol(d, nomlar):
    for n in nomlar:
        if d.get(n) not in (None, ""):
            return d[n]
    return None


def qatorlar(matn):
    """Fayl matni -> {"id","ism","username","qoshilgan","faol"} lug'atlari."""
    matn = matn.lstrip("\ufeff")
    birinchi = next((q for q in matn.splitlines() if q.strip()), "")
    if birinchi.lstrip().startswith("{"):
        for q in matn.splitlines():
            q = q.strip()
            if not q:
                continue
            try:
                d = json.loads(q)
            except ValueError:
                yield {}
                continue
            d = {str(k).strip().lower(): v for k, v in d.items()} if isinstance(d, dict) else {}
            yield _bir(d)
        return
    ajrat = max("\t;,", key=birinchi.count)
    for d in csv.DictReader(io.StringIO(matn), delimiter=ajrat):
        yield _bir({str(k or "").strip().lower(): v for k, v in d.items()})


def _bir(d):
    ism = " ".join(str(x) for x in (_ol(d, _ISM), _ol(d, _FAM)) if x not in (None, ""))
    return {"id": _ol(d, _ID), "ism": ism, "username": _ol(d, _UN),
            "qoshilgan": _vaqt(_ol(d, _QOSH)), "faol": _vaqt(_ol(d, _FAOL))}


def baza_top(papka, bot):
    """Bot id si yoki @username bo'yicha ilova bazasi faylini topadi."""
    bot = str(bot).strip()
    if bot.lstrip("-").isdigit():
        yol = os.path.join(papka, "%d.db" % int(bot))
        return yol if os.path.exists(yol) else None
    izla = bot.lstrip("@").casefold()
    import sqlite3
    for yol in glob.glob(os.path.join(glob.escape(papka), "*.db")):
        try:
            c = sqlite3.connect("file:%s?mode=ro" % yol.replace("\\", "/"), uri=True)
            r = c.execute("SELECT v FROM meta WHERE k='men'").fetchone()
            c.close()
            if r and (json.loads(r[0]) or {}).get("username", "").casefold() == izla:
                return yol
        except (sqlite3.Error, ValueError, AttributeError):
            continue
    return None


def main():
    ap = argparse.ArgumentParser(description="Botning o'z bazasidagi foydalanuvchilar ro'yxatini ilovaga qo'shadi.")
    ap.add_argument("bot", help="bot id si yoki @username")
    ap.add_argument("fayl", help="ro'yxat fayli (JSON qatorlar yoki CSV/TSV); «-» — standart kirish")
    ap.add_argument("--data", default=os.environ.get("BOTOYNA_DATA")
                    or os.path.join(os.path.expanduser("~"), "BotOyna"))
    a = ap.parse_args()
    yol = baza_top(os.path.abspath(a.data), a.bot)
    if not yol:
        print("Bu bot ilovada topilmadi: %s (avval ilovaga qo'shing)" % a.bot, file=sys.stderr)
        return 2
    if a.fayl == "-":
        matn = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
    else:
        with open(a.fayl, encoding="utf-8-sig", errors="replace") as f:
            matn = f.read()
    b = Baza(yol)
    b.c.yol = None              # yozuvlarni asosiy faylga ko'chirish — ilovaning ishi: u ham ochiq bo'lsa ikki dastur baravar ko'chirmasin
    try:
        oldin = b.c.execute("SELECT COUNT(*) FROM dialogs WHERE peer>0").fetchone()[0]
        yangi, qabul, tashlandi = b.azolar_yoz(qatorlar(matn))
        b.meta_yoz(azolar_soni=qabul, azolar_vaqt=int(time.time()))
        b.c.commit()
        keyin = b.c.execute("SELECT COUNT(*) FROM dialogs WHERE peer>0").fetchone()[0]
    finally:
        b.yop()
    print("O'qildi: %d qator (tashlab ketildi: %d). Ro'yxatga yangi qo'shildi: %d. Ro'yxatda: %d -> %d kishi."
          % (qabul, tashlandi, yangi, oldin, keyin))
    return 0 if qabul else 1


if __name__ == "__main__":
    sys.exit(main())
