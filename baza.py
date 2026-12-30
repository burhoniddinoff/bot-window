# -*- coding: utf-8 -*-
"""Bot oynasi: bitta botning lokal bazasi (SQLite, WAL).

Yozuvchi bitta — asyncio oqimi (Baza sinfi). O'quvchilar har so'rovda och() bilan
o'z ulanishini oladi. peer: foydalanuvchi = +id, oddiy guruh = -id.
"""
import csv
import io
import json
import logging
import re
import sqlite3
import struct
import threading
import time
from datetime import date, timedelta


class Xato(Exception):
    """Foydalanuvchiga ko'rsatiladigan xato matni."""


class TokenKerak(Exception):
    """Sessiya yo'q yoki tugagan — token kiritilishi kerak."""


SXEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, access_hash INTEGER, first_name TEXT, last_name TEXT,
  username TEXT, phone TEXT, lang TEXT, is_bot INTEGER NOT NULL DEFAULT 0,
  deleted INTEGER NOT NULL DEFAULT 0, premium INTEGER NOT NULL DEFAULT 0,
  photo_id INTEGER, q TEXT, updated INTEGER);
CREATE TABLE IF NOT EXISTS groups(
  id INTEGER PRIMARY KEY, title TEXT, members INTEGER, q TEXT, updated INTEGER);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, peer INTEGER NOT NULL, from_id INTEGER,
  out INTEGER NOT NULL DEFAULT 0, date INTEGER, text TEXT, kind TEXT, info TEXT,
  reply_to INTEGER, fwd TEXT, edited INTEGER, buttons TEXT,
  deleted INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS i_msg_peer ON messages(peer, id);
CREATE INDEX IF NOT EXISTS i_msg_sorov ON messages(id) WHERE kind='poll';
CREATE TABLE IF NOT EXISTS dialogs(
  peer INTEGER PRIMARY KEY, last_id INTEGER, last_date INTEGER, first_date INTEGER,
  n INTEGER NOT NULL DEFAULT 0, n_in INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS i_dlg_last ON dialogs(last_date);
CREATE INDEX IF NOT EXISTS i_dlg_first ON dialogs(first_date);
CREATE TABLE IF NOT EXISTS jild(id INTEGER PRIMARY KEY, nom TEXT NOT NULL, tartib INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS jild_azo(jild INTEGER NOT NULL, peer INTEGER NOT NULL, PRIMARY KEY(jild, peer));
CREATE INDEX IF NOT EXISTS i_jild_peer ON jild_azo(peer);
CREATE TABLE IF NOT EXISTS tayyor(id INTEGER PRIMARY KEY, nom TEXT NOT NULL, matn TEXT NOT NULL, ent TEXT,
  tartib INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS belgi_kut(peer INTEGER PRIMARY KEY, v TEXT NOT NULL);
"""

# Keyin qo'shilgan ustunlar (eski bazalarga ham o'zi qo'shiladi). dialogs dagilari — faqat shu ilovadagi belgilar:
# Telegram'ga yuborilmaydi, botning ishiga ta'sir qilmaydi.
_USTUN = {
    "dialogs": (("last_in", "INTEGER"),                      # oxirgi kiruvchi xabar id si
                ("korilgan", "INTEGER"),                     # shu id gacha ko'rilgan (NULL — meta «oqil_asos» gacha)
                ("belgi", "INTEGER NOT NULL DEFAULT 0"),     # qo'lda «o'qilmagan» deb belgilangan
                ("qadalgan", "INTEGER"),                     # qadalgan vaqti, ms (kattasi yuqorida); NULL — qadalmagan
                ("arxiv", "INTEGER NOT NULL DEFAULT 0"),
                ("ovozsiz", "INTEGER NOT NULL DEFAULT 0"),   # 0 — yo'q, 1 — doim, kattaroq son — shu vaqtgacha (unix)
                ("izoh", "TEXT"),
                ("javob_k", "INTEGER"),                      # shu id gacha «javob kerak emas» deyilgan (Javobsiz bo'limidan olingan)
                ("kuzat", "INTEGER"),                        # kuzatuv so'zi uchragan eng yangi kiruvchi xabar id si
                ("kuzat_k", "INTEGER")),                     # shu id gacha ko'rilgan (undan kattasi — «yangi»)
    "users": (("toxtatgan", "INTEGER"),                      # botni to'xtatgan (bloklagan) vaqti
              ("bio", "TEXT"),                               # «o'zi haqida» (profil ochilganda Telegram'dan olinadi)
              ("toliq", "TEXT"),                             # profilning qolgani: {"tugilgan", "kanal", "rasm"}
              ("toliq_t", "INTEGER")),                       # ...qachon olingani
    "messages": (("ent", "TEXT"),                            # matn bezagi: [[tur, boshi, uzunligi, havola], …]
                 ("qol", "INTEGER")),                        # 1 — shu ilovadan qo'lda yozilgan (botning dasturi emas)
}
JILD_MAKS = 20
JILD_NOM = 40                     # jild nomining uzunligi
IZOH_UZUN = 2000                  # suhbat izohining uzunligi
ZAXIRA_SUHBAT = 200000            # belgilar zaxirasi faylidagi suhbatlar soni chegarasi
TAYYOR_MAKS = 200                 # tayyor javoblar soni
TAYYOR_NOM = 60                   # tayyor javob nomining uzunligi
JAVOB_KUT = 60                    # kiruvchi xabarga shuncha soniya javob bo'lmasa suhbat «Javobsiz» bo'limiga tushadi
KUZAT_MAKS = 30                   # kuzatuv so'zlari (iboralari) soni
KUZAT_UZUN = 40                   # bittasining uzunligi
KUZAT_ESKI = 86400                # bundan eski xabardagi so'z «yangi» sanalmaydi (eski tarix o'qilganda sanoq o'smasin)
# Botning shu ilovadagi sozlamalari (meta jadvalida «s_» bilan): kalit -> ruxsat etilgan qiymatlar, birinchisi — boshlang'ich
SOZ = {"jv_ogoh": (0, 2, 5, 15, 60),      # bot shuncha daqiqa javob bermasa ogohlantirish (0 — o'chiq)
       "oq_javob": (0, 1),                # 1 — bot javob bergan xabarlar o'qilgan hisoblanadi
       "kuzat_bildir": (1, 0)}            # kuzatuv so'zi uchrasa bildirishnoma


def _kengaytir(c):
    """Eski bazaga yangi ustunlarni qo'shadi va o'qilmaganlar sanog'ining boshlanish nuqtasini qo'yadi."""
    for jadval, ustunlar in _USTUN.items():
        bor = {r[1] for r in c.execute("PRAGMA table_info(%s)" % jadval)}
        for nom, tur in ustunlar:
            if nom in bor:
                continue
            c.execute("ALTER TABLE %s ADD COLUMN %s %s" % (jadval, nom, tur))
            if nom == "last_in":
                c.execute("UPDATE dialogs SET last_in=(SELECT MAX(m.id) FROM messages m "
                          "WHERE m.peer=dialogs.peer AND m.out=0 AND m.kind IS NOT 'service')")
    # Shu paytgacha yig'ilganlar «o'qilgan» hisoblanadi: sanoq shundan keyin kelgan xabarlardan boshlanadi.
    # Bo'sh (yangi) bazada nuqtani birinchi ulanishda tg.py qo'yadi — eski tarix o'qilganda sanoqqa qo'shilmasin.
    if _asos(c) is None:
        m = c.execute("SELECT MAX(id) FROM messages").fetchone()[0]
        if m:
            c.execute("INSERT INTO meta(k,v) VALUES('oqil_asos',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (str(m),))
    c.commit()


def _asos(c):
    r = c.execute("SELECT v FROM meta WHERE k='oqil_asos'").fetchone()
    try:
        return int(r[0])
    except (TypeError, ValueError):
        return None


def _soz_int(c, k):
    """Botning sozlamasi (son): saqlanmagan yoki noto'g'ri bo'lsa — boshlang'ich qiymat."""
    r = c.execute("SELECT v FROM meta WHERE k=?", ("s_" + k,)).fetchone()
    try:
        v = int(r[0])
    except (TypeError, ValueError):
        v = None
    return v if v in SOZ[k] else SOZ[k][0]


_OXIRGI_JAVOB = "COALESCE((SELECT p.id FROM messages p WHERE p.peer=d.peer AND p.out=1 ORDER BY p.id DESC LIMIT 1),0)"
_KZ_YANGI = "(d.kuzat IS NOT NULL AND d.kuzat>COALESCE(d.kuzat_k,0))"        # kuzatuv so'zi uchragan, hali ko'rilmagan


def _oq_sql(c):
    """(suhbatda o'qilmagan xabar bormi, nechta) — SQL ifodalari; d — dialogs."""
    a = _asos(c)
    chek = "COALESCE(d.korilgan,%d)" % (1 << 62 if a is None else a)
    if _soz_int(c, "oq_javob"):
        # «bot javob bergani o'qilgan»: faqat oxirgi xabari odamniki bo'lgan suhbat o'qilmagan,
        # sanoqqa esa botning oxirgi javobidan keyin yozilganlari kiradi
        return ("(d.belgi=1 OR (COALESCE(d.last_in,0)>%s AND d.last_in=d.last_id))" % chek,
                "(CASE WHEN d.last_in=d.last_id THEN (SELECT COUNT(*) FROM messages o WHERE o.peer=d.peer AND o.id>MAX(%s,%s) "
                "AND o.out=0 AND o.kind IS NOT 'service') ELSE 0 END)" % (chek, _OXIRGI_JAVOB))
    return ("(d.belgi=1 OR COALESCE(d.last_in,0)>%s)" % chek,
            "(SELECT COUNT(*) FROM messages o WHERE o.peer=d.peer AND o.id>%s AND o.out=0 "
            "AND o.kind IS NOT 'service')" % chek)


def _jv_past(c):
    """Shu id va undan pastda hali o'qilmagan xabarlar bor (ilova yopiq turganda yozilganlari yetib olinmoqda yoki eski tarix
    o'qilmagan): oxirgi xabari shundan past suhbatga bot javob berganmi-yo'qmi — hozircha noma'lum."""
    r = c.execute("SELECT v FROM meta WHERE k='ish'").fetchone()
    try:
        return max((int(iv[1]) for iv in json.loads(r[0])), default=0) if r and r[0] else 0
    except (ValueError, TypeError, IndexError):
        return 0


def _jv_sql(c, kut=None, hozir=None):
    """Suhbat «javobsiz»mi (SQL sharti; d — dialogs): oxirgi xabari odamniki, unga `kut` soniyadan beri javob yo'q,
    «javob kerak emas» deyilmagan, xabar o'chirilmagan va odam botni to'xtatmagan. Guruhlar kirmaydi."""
    return ("(d.peer>0 AND d.last_in IS NOT NULL AND d.last_in=d.last_id AND d.last_in>COALESCE(d.javob_k,0) "
            "AND COALESCE(d.last_date,0)<=%d AND d.last_id>%d "
            "AND NOT EXISTS(SELECT 1 FROM messages jx WHERE jx.id=d.last_in AND jx.deleted=1) "
            "AND NOT EXISTS(SELECT 1 FROM users ju WHERE ju.id=d.peer AND ju.toxtatgan IS NOT NULL))"
            % (int(time.time() if hozir is None else hozir) - int(JAVOB_KUT if kut is None else kut), _jv_past(c)))


def _bolim(c, tur, bormi, hozir=None):
    """Ro'yxat bo'limi sharti: hammasi (arxivdan tashqari) | oqilmagan | javobsiz | kuzatuv | arxiv | jild:<id>."""
    m = re.fullmatch(r"jild:(\d{1,9})", tur or "")
    if m:
        return "EXISTS(SELECT 1 FROM jild_azo a WHERE a.jild=? AND a.peer=d.peer)", [int(m.group(1))]
    if tur == "javobsiz":
        return "d.arxiv=0 AND " + _jv_sql(c, hozir=hozir), []
    return {"arxiv": "d.arxiv=1", "oqilmagan": "d.arxiv=0 AND " + bormi,
            "kuzatuv": "d.arxiv=0 AND d.kuzat IS NOT NULL"}.get(tur, "d.arxiv=0"), []


# --- kuzatuv so'zlari: kiruvchi xabarda shu so'zlardan biri uchrasa suhbat «Kuzatuv» bo'limiga tushadi
def kuzat_sozlar(c):
    r = c.execute("SELECT v FROM meta WHERE k='s_kuzat'").fetchone()
    try:
        v = json.loads(r[0]) if r and r[0] else []
    except ValueError:
        v = []
    return [s for s in v if isinstance(s, str)][:KUZAT_MAKS] if isinstance(v, list) else []


def _kuzat_toza(s):
    """Solishtirish uchun ko'rinish: kichik harf, apostrofsiz (to'lov = tolov = toʻlov), bo'shliqlar bittadan."""
    return re.sub(r"\s+", " ", _fts_matn(s).casefold()).strip()


def kuzat_re(sozlar):
    """(ifoda, {tozalangani: asli}). So'z matndagi so'zning BOSHIDAN mos kelishi kerak: «admin» — «adminga» ham, lekin «badmin» emas."""
    asl = {}
    for s in sozlar:
        asl.setdefault(_kuzat_toza(s), s)
    asl.pop("", None)
    if not asl:
        return None, {}
    return re.compile(r"(?<!\w)(?:%s)" % "|".join(re.escape(k) for k in sorted(asl, key=len, reverse=True))), asl


def kuzat_mos(rx, matn):
    """Matnda uchragan birinchi kuzatuv so'zi (tozalangan ko'rinishda) yoki None."""
    if rx is None or not matn:
        return None
    m = rx.search(_kuzat_toza(matn))
    return m.group(0) if m else None


def sozlama(c):
    """Botning shu ilovadagi sozlamalari (oynaga beriladi)."""
    d = {k: _soz_int(c, k) for k in SOZ}
    d["kuzat"] = kuzat_sozlar(c)
    return d


def jimmi(v, hozir=None):
    """Ovozsiz qilinganmi (muddati o'tmagan bo'lsa)."""
    v = v or 0
    return v == 1 or v > (hozir or time.time())


_U_UPS = """
INSERT INTO users(id,access_hash,first_name,last_name,username,phone,lang,is_bot,deleted,premium,photo_id,q,updated)
VALUES(:id,:access_hash,:first_name,:last_name,:username,:phone,:lang,:is_bot,:deleted,:premium,:photo_id,:q,:updated)
ON CONFLICT(id) DO UPDATE SET
  access_hash = COALESCE(excluded.access_hash, access_hash),
  first_name = CASE WHEN excluded.deleted=1 THEN first_name ELSE excluded.first_name END,
  last_name  = CASE WHEN excluded.deleted=1 THEN last_name  ELSE excluded.last_name  END,
  username   = CASE WHEN excluded.deleted=1 THEN username   ELSE excluded.username   END,
  q = CASE WHEN excluded.deleted=1 THEN q
           WHEN excluded.phone IS NULL AND phone IS NOT NULL THEN excluded.q || ' ' || phone
           ELSE excluded.q END,
  phone = COALESCE(excluded.phone, phone),
  lang = COALESCE(excluded.lang, lang),
  is_bot = excluded.is_bot, deleted = excluded.deleted, premium = excluded.premium,
  photo_id = excluded.photo_id, updated = excluded.updated
"""
_G_UPS = """
INSERT INTO groups(id,title,members,q,updated) VALUES(:id,:title,:members,:q,:updated)
ON CONFLICT(id) DO UPDATE SET title=excluded.title, members=COALESCE(excluded.members, members),
  q=excluded.q, updated=excluded.updated
"""
_X_INS = """
INSERT OR IGNORE INTO messages(id,peer,from_id,out,date,text,kind,info,reply_to,fwd,edited,buttons,ent)
VALUES(:id,:peer,:from_id,:out,:date,:text,:kind,:info,:reply_to,:fwd,:edited,:buttons,:ent)
"""
_X_UPD = """
UPDATE messages SET text=:text, kind=:kind, info=:info, edited=:edited, buttons=:buttons, ent=:ent, deleted=0
WHERE id=:id AND (text IS NOT :text OR kind IS NOT :kind OR info IS NOT :info OR ent IS NOT :ent
                  OR edited IS NOT :edited OR buttons IS NOT :buttons OR deleted=1)
"""
_D_UPS = """
INSERT INTO dialogs(peer,last_id,last_date,first_date,n,n_in,last_in)
VALUES(:peer,:id,:date,:date,1,:kirgan,CASE WHEN :kirgan=1 AND :kind IS NOT 'service' THEN :id END)
ON CONFLICT(peer) DO UPDATE SET
  n = n + 1, n_in = n_in + excluded.n_in,
  last_in = CASE WHEN excluded.last_in IS NULL THEN last_in ELSE MAX(COALESCE(last_in, 0), excluded.last_in) END,
  -- arxivdagi suhbatga yangi xabar kelsa u asosiy ro'yxatga qaytadi (ovozsiz qilingan bo'lsa — yo'q), Telegram'dagidek
  arxiv = CASE WHEN arxiv=1 AND excluded.last_in IS NOT NULL AND excluded.last_id > COALESCE(last_id, 0)
                    AND NOT (ovozsiz=1 OR ovozsiz>:hozir) THEN 0 ELSE arxiv END,
  last_date = MAX(COALESCE(last_date, 0), COALESCE(excluded.last_date, 0)),
  first_date = MIN(COALESCE(first_date, excluded.first_date), excluded.first_date),
  last_id = MAX(COALESCE(last_id, 0), excluded.last_id)
"""
# Botning o'z bazasidan olingan a'zo: Telegram'dan to'liq ma'lumot kelmagan (access_hash yo'q) bo'lsagina yoziladi
_A_USER = """
INSERT INTO users(id,access_hash,first_name,last_name,username,phone,lang,is_bot,deleted,premium,photo_id,q,updated)
VALUES(:id,NULL,:ism,NULL,:username,NULL,NULL,0,0,0,NULL,:q,:updated)
ON CONFLICT(id) DO UPDATE SET first_name=excluded.first_name, username=excluded.username,
  q=excluded.q, updated=excluded.updated
WHERE users.access_hash IS NULL
"""
_A_DLG = """
INSERT INTO dialogs(peer,last_id,last_date,first_date,n,n_in) VALUES(:id,0,:faol,:qoshilgan,0,0)
ON CONFLICT(peer) DO UPDATE SET
  first_date = CASE WHEN excluded.first_date IS NULL THEN first_date
                    WHEN first_date IS NULL OR excluded.first_date < first_date THEN excluded.first_date
                    ELSE first_date END,
  last_date = CASE WHEN excluded.last_date IS NULL THEN last_date
                   WHEN last_date IS NULL OR excluded.last_date > last_date THEN excluded.last_date
                   ELSE last_date END
"""


# Yozuvlar avval -wal fayliga tushadi, shuncha bet (4 KB) yig'ilgach asosiy faylga ko'chiriladi. Ko'chirish diskni kutadi: disk band payt (video
# yig'ilyapti, katta fayl ko'chyapti) bittasi 10–35 soniya oladi. SQLite odatida buni yozayotgan ulanishning o'zi qiladi va ilova shu payt qotib
# turardi — shuning uchun alohida oqimda qilinadi (30.12.2026, bir xil band diskda: 12,7 s o'rniga 0,7 s).
# QOIDA: ko'chirish faqat Yozuvchi._qara dan, ya'ni yozuvchi oqimdan, commit tugagach va jurnalda hali ko'chirilmagan bet bor paytda boshlanadi; bir vaqtda
# bittadan ko'p emas. SQLite 3.51.3 gacha bo'lgan xato (sqlite.org/wal.html, 11-bo'lim; ilovada 3.50.4) hammasi ko'chirib bo'lingan jurnalda ko'chirish
# boshlanib, ayni lahzada yozuvchi jurnalni boshidan boshlasagina bazani buzadi — bu qoida bilan bunday lahza bo'lmaydi. Boshqa joydan ko'chirma.
WAL_BET = 4000                  # 16 MB
WAL_BET_ENG = 50000             # ehtiyot chorasi: alohida oqim ishlamay qolsa ulanishning o'zi ko'chiradi (200 MB)
QARA_ORA = 0.5                  # jurnal kattaligi shundan tez-tez qaralmaydi, s
KOCHIR_ORA = 1.0                # ikki ko'chirish orasi, s: uzoq o'qiyotgan ulanish tufayli hammasi ko'chmagan bo'lsa ham ketma-ket urinilmaydi
KOCHIR_KUT = 60                 # ko'chirish shundan uzoq cho'zilsa tez o'qish uni kutib o'tirmaydi, s


def wal_hol(yol):
    """-wal dagi betlar soni va ulardan asosiy faylga ko'chirilgani — SQLite o'zi yuritadigan -shm sarlavhasidan (sqlite.org/walformat.html)."""
    with open(yol + "-shm", "rb", buffering=0) as f:        # faqat sarlavhasi: undan keyingi baytlarni SQLite qulflab turadi
        d = f.read(100)
    return struct.unpack_from("=I", d, 16)[0], struct.unpack_from("=I", d, 96)[0]


def kochir(yol):
    """-wal dagi yozuvlarni asosiy faylga ko'chiradi (o'z ulanishi bilan, yozuvchini to'smaydi). Qaytaradi: (band, betlar, ko'chirilgani)."""
    c = sqlite3.connect(yol, timeout=0)
    try:
        return tuple(c.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone())
    finally:
        c.close()


class Yozuvchi(sqlite3.Connection):
    """Yozuvchi ulanish: commit'dan keyin jurnal kattalashganini tekshirib, ko'chirishni alohida oqimga topshiradi."""
    yol = None                  # None — ko'chirish boshlanmaydi (baza ochilyapti yoki yopilyapti)
    kochmoqda = 0.0             # ko'chirish boshlangan vaqt; 0 — hozir yo'q
    _keyin = 0.0

    def commit(self):
        super().commit()
        if self.yol and not self.kochmoqda:
            self._qara()

    def _qara(self):
        h = time.monotonic()
        if h < self._keyin or self.in_transaction:
            return
        self._keyin = h + QARA_ORA
        try:
            bet, kochgan = wal_hol(self.yol)
        except (OSError, struct.error):
            return
        if bet < WAL_BET or bet == kochgan:     # ko'chirish payti yozilgani qolgan bo'lsa u ham ko'chadi: shundagina jurnal boshidan boshlanadi
            return
        self.kochmoqda = h
        try:
            threading.Thread(target=self._kochir, args=(self.yol,), name="kochirish", daemon=True).start()
        except RuntimeError:                    # yangi oqim ochilmadi
            self._keyin, self.kochmoqda = h + 30, 0.0

    def _kochir(self, yol):
        try:
            kochir(yol)
        except Exception as e:
            logging.getLogger("botoyna").warning("baza yozuvlarini asosiy faylga ko'chirib bo'lmadi: %r", e)
        finally:
            self._keyin = time.monotonic() + KOCHIR_ORA
            self.kochmoqda = 0.0


def och(yol):
    c = sqlite3.connect(yol, timeout=20)
    c.row_factory = sqlite3.Row
    return c


def _q(*qismlar):
    return " ".join(str(x) for x in qismlar if x not in (None, "")).casefold()


def _dumps(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":")) if v else None


def _j(v):
    if not v:
        return None
    try:
        return json.loads(v)
    except ValueError:
        return None


class Baza:
    """Yozuvchi tomoni (bitta oqimdan ishlatiladi)."""

    def __init__(self, yol):
        self.yol = yol
        self.c = sqlite3.connect(yol, timeout=20, factory=Yozuvchi)
        self.c.row_factory = sqlite3.Row
        self.c.execute("PRAGMA journal_mode=WAL")
        self.c.execute("PRAGMA synchronous=NORMAL")
        self.c.execute("PRAGMA wal_autocheckpoint=%d" % WAL_BET_ENG)
        self.c.executescript(SXEMA)
        self.c.commit()
        _kengaytir(self.c)
        self.kuzat, self.kuzat_asl = kuzat_re(kuzat_sozlar(self.c))       # kuzatuv so'zlari: tayyor ifoda va so'zlarning asl yozilishi
        self.belgi_kut = {r[0] for r in self.c.execute("SELECT peer FROM belgi_kut")}    # zaxiradan tiklangan, suhbati hali yo'q belgilar
        self.fts = _fts_tayyorla(self.c)    # xabar matni bo'yicha qidiruv: 2 — to'liq, 1 — tahrirsiz, 0 — yo'q
        self.c.yol = yol                    # endi jurnal kattalashsa ko'chirish alohida oqimda boshlanaveradi

    def band(self):
        """Yozuvlar hozir asosiy faylga ko'chirilyaptimi — ko'p yozadigan ishlar (tez o'qish, tarix faylini ochish) shu payt kutib turadi."""
        return bool(self.c.kochmoqda) and time.monotonic() - self.c.kochmoqda < KOCHIR_KUT

    def yop(self):
        self.c.yol = None
        try:
            self.c.commit()
            self.c.close()
        except sqlite3.Error:
            pass

    # --- meta
    def meta(self, k, d=None):
        r = self.c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r[0] if r and r[0] is not None else d

    def meta_int(self, k, d=None):
        try:
            return int(self.meta(k))
        except (TypeError, ValueError):
            return d

    def meta_yoz(self, **kv):
        self.c.executemany(
            "INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
            [(k, None if v is None else str(v)) for k, v in kv.items()])

    def max_id(self):
        return self.c.execute("SELECT COALESCE(MAX(id),0) FROM messages").fetchone()[0]

    # --- yozish
    def user_yoz(self, rows):
        hozir = int(time.time())
        for u in rows:
            q = _q(u["first_name"], u["last_name"], ("@" + u["username"]) if u["username"] else "",
                   u["id"], u.get("phone"))
            self.c.execute(_U_UPS, dict(u, q=q, updated=hozir))

    def guruh_yoz(self, rows):
        """Tarix faylidan kelgan guruhning o'z vaqti («updated») saqlanadi: keyingi fayldagi yangiroq nomi shunga qarab olinadi."""
        hozir = int(time.time())
        for g in rows:
            self.c.execute(_G_UPS, dict(g, q=_q(g["title"], g["id"]), updated=g.get("updated") or hozir))

    def telefon_yoz(self, uid, telefon):
        self.c.execute(
            "UPDATE users SET phone=?, q=COALESCE(q,'') || ' ' || ? WHERE id=? AND (phone IS NULL OR phone='')",
            (telefon, telefon, uid))

    def xabar_yoz(self, rows):
        """Qaytaradi: (o'zgargan peerlar, yangi xabarlar soni)."""
        peers, yangi, hozir = set(), 0, int(time.time())
        for x in rows:
            d = dict(x, info=_dumps(x.get("info")), buttons=_dumps(x.get("buttons")), ent=_dumps(x.get("ent")),
                     fwd=_dumps(x.get("fwd")), kirgan=0 if x["out"] else 1, hozir=hozir)
            if self.c.execute(_X_INS, d).rowcount:
                yangi += 1
                self.c.execute(_D_UPS, d)
                if d["kirgan"]:             # yana yozgan bo'lsa — botni qayta yoqqan
                    self.c.execute("UPDATE users SET toxtatgan=NULL WHERE id=? AND toxtatgan<=?", (x["peer"], x["date"] or 0))
                peers.add(x["peer"])
                self._kuzat_tek(x, hozir)
                if self.belgi_kut and x["peer"] in self.belgi_kut:
                    self._kutgan_qoy(x["peer"], hozir)
                if self.fts and x.get("text"):
                    self.c.execute("INSERT OR REPLACE INTO xq(rowid,t) VALUES(?,?)",
                                   (x["id"], _fts_matn(x["text"])))
            elif self.c.execute(_X_UPD, d).rowcount:
                peers.add(x["peer"])
                self._kuzat_tek(x, hozir)
                if self.fts == 2:           # tahrirlangan xabar: qidiruv yozuvini ham yangilaymiz
                    if x.get("text"):
                        self.c.execute("INSERT OR REPLACE INTO xq(rowid,t) VALUES(?,?)",
                                       (x["id"], _fts_matn(x["text"])))
                    else:
                        self.c.execute("DELETE FROM xq WHERE rowid=?", (x["id"],))
        return peers, yangi

    def _kuzat_tek(self, x, hozir):
        """Kiruvchi xabarda kuzatuv so'zi uchrasa suhbatni belgilaydi (eski xabar bo'lsa — «ko'rilgan» qilib)."""
        if self.kuzat is None or x["out"] or x.get("kind") == "service" or not kuzat_mos(self.kuzat, x.get("text")):
            return
        self.c.execute("UPDATE dialogs SET kuzat=MAX(COALESCE(kuzat,0),:id), "
                       "kuzat_k=CASE WHEN :eski=1 THEN MAX(COALESCE(kuzat_k,0),:id) ELSE kuzat_k END WHERE peer=:peer",
                       {"id": x["id"], "peer": x["peer"], "eski": int((x.get("date") or 0) < hozir - KUZAT_ESKI)})

    def kuzat_soz(self, matn):
        """Matnda uchragan kuzatuv so'zi — foydalanuvchi yozgan ko'rinishda (yo'q bo'lsa None)."""
        k = kuzat_mos(self.kuzat, matn)
        return self.kuzat_asl.get(k, k) if k else None

    def azolar_yoz(self, rows):
        """Botning o'z bazasidan olingan foydalanuvchilar ro'yxatini qo'shadi — yozishmasi hali
        o'qilmagan odamlar ham ro'yxatda ko'rinadi. rows: {"id", "ism", "username", "qoshilgan", "faol"}
        (vaqtlar unix soniyada). Telegram'dan kelgan ma'lumot ustun turadi: to'liq ma'lumoti bor
        odamning ismi o'zgarmaydi, bor yozishma hisobi buzilmaydi.
        Qaytaradi: (ro'yxatga yangi qo'shilganlar, qabul qilingan qatorlar, tashlab ketilganlar)."""
        hozir = int(time.time())

        def vaqt(v):
            try:
                v = int(float(v))
            except (TypeError, ValueError):
                return None
            return v if 1000000000 < v < hozir + 86400 else None

        yangi = qabul = tashlandi = 0
        for r in rows:
            try:
                uid = int(r["id"])
            except (KeyError, TypeError, ValueError):
                tashlandi += 1
                continue
            if not 0 < uid < (1 << 52):
                tashlandi += 1
                continue
            ism = " ".join(str(r.get("ism") or "").split())[:128] or None
            un = str(r.get("username") or "").strip().lstrip("@")
            if not (3 <= len(un) <= 32 and un.isascii() and un.replace("_", "").isalnum()):
                un = None
            q1, f1 = vaqt(r.get("qoshilgan")), vaqt(r.get("faol"))
            bor = self.c.execute("SELECT 1 FROM dialogs WHERE peer=?", (uid,)).fetchone()
            self.c.execute(_A_USER, {"id": uid, "ism": ism, "username": un, "updated": hozir,
                                     "q": _q(ism, ("@" + un) if un else "", uid)})
            self.c.execute(_A_DLG, {"id": uid, "qoshilgan": q1 or f1, "faol": f1 or q1})
            if self.belgi_kut and uid in self.belgi_kut:
                self._kutgan_qoy(uid, hozir)
            qabul += 1
            if not bor:
                yangi += 1
        return yangi, qabul, tashlandi

    def ochirilgan(self, ids):
        """Xabarlarni «o'chirilgan» deb belgilaydi (matni saqlanib qoladi)."""
        peers, ids = set(), list(ids)
        for i in range(0, len(ids), 500):
            b = ids[i:i + 500]
            qm = ",".join("?" * len(b))
            for r in self.c.execute(
                    "SELECT DISTINCT peer FROM messages WHERE deleted=0 AND id IN (%s)" % qm, b):
                peers.add(r[0])
            self.c.execute("UPDATE messages SET deleted=1 WHERE id IN (%s)" % qm, b)
        return peers

    def qol_yoz(self, ids):
        """Shu xabarlar ilovadan qo'lda yozilgan."""
        self.c.executemany("UPDATE messages SET qol=1 WHERE id=?", [(i,) for i in ids])

    # --- suhbatning ilovadagi belgilari (Telegram'ga yuborilmaydi). Hammasi o'zgargan peerlarni qaytaradi.
    def oqil_asos_qoy(self, mid):
        """Yangi bot: birinchi ulanishdagi eng yangi xabar — undan oldingi tarix «o'qilgan» hisoblanadi."""
        if _asos(self.c) is None:
            self.meta_yoz(oqil_asos=int(mid))

    def oqildi(self, peers=None, gacha=None, tur=None):
        """Kiruvchi xabarlar ko'rildi: peers — shu suhbatlarda (None — «tur» bo'limining hammasida),
        gacha — shu id gacha (None — oxirigacha)."""
        bormi, _ = _oq_sql(self.c)
        if peers is None:
            shart, par = _bolim(self.c, tur, bormi)
            rows = self.c.execute("SELECT d.peer, d.last_id, d.korilgan FROM dialogs d WHERE %s AND %s" % (bormi, shart),
                                  par).fetchall()
        else:
            rows = [r for r in (self.c.execute(
                "SELECT d.peer, d.last_id, d.korilgan FROM dialogs d WHERE d.peer=? AND " + bormi, (int(p),)).fetchone()
                for p in peers) if r]
        asos = _asos(self.c) or 0
        for r in rows:
            chek = (r["last_id"] or 0) if gacha is None else min(int(gacha), r["last_id"] or 0)
            self.c.execute("UPDATE dialogs SET korilgan=?, belgi=0 WHERE peer=?",
                           (max(chek, asos if r["korilgan"] is None else r["korilgan"]), r["peer"]))
        return {r["peer"] for r in rows}

    def belgila(self, peers, amal, qiymat=None):
        """amal: oqilmadi | qada | yech | arxiv | arxivdan | ovozsiz (qiymat: 0 — ovozli, 1 — doim, yoki shu vaqtgacha)."""
        if amal == "ovozsiz":
            qoy, par = "ovozsiz=?", [max(0, int(qiymat or 0))]
        else:
            qoy, par = {"oqilmadi": "belgi=1", "qada": "qadalgan=?", "yech": "qadalgan=NULL",
                        "arxiv": "arxiv=1, qadalgan=NULL", "arxivdan": "arxiv=0"}[amal], []
        ozg, vaqt = set(), int(time.time() * 1000)
        for i, p in enumerate(peers):
            q = [vaqt - i] if amal == "qada" else par
            if self.c.execute("UPDATE dialogs SET %s WHERE peer=?" % qoy, q + [int(p)]).rowcount:
                ozg.add(int(p))
        return ozg

    def izoh_yoz(self, peer, matn):
        matn = (matn or "").strip()[:IZOH_UZUN] or None
        return {peer} if self.c.execute("UPDATE dialogs SET izoh=? WHERE peer=? AND izoh IS NOT ?",
                                        (matn, peer, matn)).rowcount else set()

    # --- «Javobsiz» bo'limi va kuzatuv so'zlari
    def javob_kerakmas(self, peers=None):
        """«Javob kerak emas»: suhbat «Javobsiz» bo'limidan olinadi (odam yana yozguncha). peers=None — bo'limdagi hammasi."""
        if peers is None:
            peers = [r[0] for r in self.c.execute("SELECT d.peer FROM dialogs d WHERE d.arxiv=0 AND " + _jv_sql(self.c)).fetchall()]
        ozg = set()
        for p in peers:
            if self.c.execute("UPDATE dialogs SET javob_k=last_in WHERE peer=? AND last_in IS NOT NULL "
                              "AND last_in>COALESCE(javob_k,0)", (int(p),)).rowcount:
                ozg.add(int(p))
        return ozg

    def javobsizlar(self, chegara=3000):
        """Hozir «Javobsiz» bo'limida turgan suhbatlar."""
        return {r[0] for r in self.c.execute("SELECT d.peer FROM dialogs d WHERE d.arxiv=0 AND %s LIMIT ?" % _jv_sql(self.c),
                                             (int(chegara),))}

    def javob_kutgan(self, soniya):
        """Shuncha soniyadan beri javobsiz turgan (ovozsiz qilinmagan) suhbatlar: (soni, eng uzoq kutgani yoki None)."""
        hozir = int(time.time())
        shart = "d.arxiv=0 AND NOT (d.ovozsiz=1 OR d.ovozsiz>%d) AND %s" % (hozir, _jv_sql(self.c, max(int(soniya), JAVOB_KUT), hozir))
        n = self.c.execute("SELECT COUNT(*) FROM dialogs d WHERE " + shart).fetchone()[0]
        if not n:
            return 0, None
        r = self.c.execute(
            "SELECT d.peer, d.last_date, u.first_name, u.last_name, u.username, m.text, m.kind FROM dialogs d "
            "LEFT JOIN users u ON u.id=d.peer LEFT JOIN messages m ON m.id=d.last_in WHERE %s "
            "ORDER BY d.last_date, d.peer LIMIT 1" % shart).fetchone()
        return n, dict(r)

    def kuzat_korildi(self, peers=None):
        """Kuzatuv so'zi uchragan xabar ko'rildi. peers=None — hammasi."""
        if peers is None:
            peers = [r[0] for r in self.c.execute("SELECT peer FROM dialogs WHERE kuzat>COALESCE(kuzat_k,0)").fetchall()]
        ozg = set()
        for p in peers:
            if self.c.execute("UPDATE dialogs SET kuzat_k=kuzat WHERE peer=? AND kuzat>COALESCE(kuzat_k,0)", (int(p),)).rowcount:
                ozg.add(int(p))
        return ozg

    def kuzat_yoz(self, sozlar):
        """Kuzatuv so'zlarini saqlaydi va hamma suhbatlarni qaytadan belgilaydi. Qaytaradi: saqlangan ro'yxat."""
        toza, bor = [], set()
        for s in sozlar:
            s = re.sub(r"\s+", " ", str(s)).strip()
            k = _kuzat_toza(s)
            if not k or k in bor:
                continue
            if len(k) < 2:
                raise Xato("«%s»: so'z kamida 2 ta harfdan iborat bo'lsin." % s)
            if len(s) > KUZAT_UZUN:
                raise Xato("«%s…»: so'z yoki ibora %d belgidan uzun bo'lmasin." % (s[:20], KUZAT_UZUN))
            bor.add(k)
            toza.append(s)
        if len(toza) > KUZAT_MAKS:
            raise Xato("Kuzatuv so'zlari %d tadan oshmasin." % KUZAT_MAKS)
        self.meta_yoz(s_kuzat=json.dumps(toza, ensure_ascii=False))
        self.kuzat, self.kuzat_asl = kuzat_re(toza)
        self.kuzat_qayta()
        return toza

    def kuzat_qayta(self):
        """Hamma kiruvchi xabarlarni so'zlarga qayta solishtiradi. Avval ham «yangi» turgan xabar yangi bo'lib qoladi,
        endi topilgan eski xabarlar esa ro'yxatga «ko'rilgan» bo'lib tushadi (sanoq birdan o'sib ketmaydi)."""
        eski = {r[0]: (r[1], r[2] or 0) for r in self.c.execute("SELECT peer, kuzat, kuzat_k FROM dialogs WHERE kuzat IS NOT NULL")}
        eng = {}
        if self.kuzat is not None:
            for mid, peer, matn in self.c.execute("SELECT id, peer, text FROM messages WHERE out=0 AND text IS NOT NULL "
                                                  "AND kind IS NOT 'service' ORDER BY id DESC"):
                if peer not in eng and kuzat_mos(self.kuzat, matn):
                    eng[peer] = mid
        self.c.execute("UPDATE dialogs SET kuzat=NULL, kuzat_k=NULL WHERE kuzat IS NOT NULL OR kuzat_k IS NOT NULL")
        for peer, mid in eng.items():
            e = eski.get(peer)
            self.c.execute("UPDATE dialogs SET kuzat=?, kuzat_k=? WHERE peer=?", (mid, e[1] if e and e[0] == mid else mid, peer))
        return set(eski) | set(eng)

    def sorovnoma_yoz(self, pid, fn):
        """So'rovnomada ovozlar o'zgardi yoki u yopildi: shu so'rovnoma (pid) turgan xabarlarning tafsiloti fn(eskisi) bilan
        yangilanadi. Qaytaradi: o'zgargan suhbatlar."""
        peers = set()
        for r in self.c.execute("SELECT id, peer, info FROM messages WHERE kind='poll' AND info LIKE ?", ('%"pid":"' + pid + '"%',)).fetchall():
            eski = _j(r["info"])
            if not isinstance(eski, dict) or eski.get("pid") != pid:
                continue
            yangi = fn(eski)
            if yangi != eski:
                self.c.execute("UPDATE messages SET info=? WHERE id=?", (_dumps(yangi), r["id"]))
                peers.add(r["peer"])
        return peers

    def soz_yoz(self, kalit, qiymat):
        """Botning shu ilovadagi sozlamasi (SOZ dagi kalitlar va «kuzat» — so'zlar ro'yxati)."""
        if kalit == "kuzat":
            if not isinstance(qiymat, (list, tuple)):
                raise Xato("Noma'lum sozlama.")
            return self.kuzat_yoz(qiymat)
        try:
            q = int(qiymat)
        except (TypeError, ValueError):
            q = None
        if kalit not in SOZ or q not in SOZ[kalit]:
            raise Xato("Noma'lum sozlama.")
        self.meta_yoz(**{"s_" + kalit: q})

    def toxtatgan_yoz(self, uid, vaqt):
        """Odam botni to'xtatdi (bloklagan) — vaqt; qayta yoqdi — None."""
        return {uid} if self.c.execute("UPDATE users SET toxtatgan=? WHERE id=? AND toxtatgan IS NOT ?",
                                       (vaqt, uid, vaqt)).rowcount else set()

    def jild_yoz(self, nom, jid=None):
        """Jild yaratadi (jid=None) yoki nomini o'zgartiradi. Qaytaradi: jild id si."""
        nom = " ".join(str(nom or "").split())[:JILD_NOM]
        if not nom:
            raise Xato("Jild nomini yozing.")
        bor = self.c.execute("SELECT id, nom FROM jild").fetchall()
        if any(r["nom"].casefold() == nom.casefold() and r["id"] != jid for r in bor):
            raise Xato("Bunday nomli jild bor.")
        if jid is not None:
            if not self.c.execute("UPDATE jild SET nom=? WHERE id=?", (nom, jid)).rowcount:
                raise Xato("Jild topilmadi.")
            return jid
        if len(bor) >= JILD_MAKS:
            raise Xato("Ko'pi bilan %d ta jild ochish mumkin." % JILD_MAKS)
        return self.c.execute("INSERT INTO jild(nom,tartib) VALUES(?,(SELECT COALESCE(MAX(tartib),0)+1 FROM jild))",
                              (nom,)).lastrowid

    def jild_ochir(self, jid):
        """Jildning o'zini o'chiradi; ichidagi suhbatlar joyida qoladi."""
        self.c.execute("DELETE FROM jild_azo WHERE jild=?", (jid,))
        self.c.execute("DELETE FROM jild WHERE id=?", (jid,))

    def jild_azo(self, jid, peers, ichida):
        if not self.c.execute("SELECT 1 FROM jild WHERE id=?", (jid,)).fetchone():
            raise Xato("Jild topilmadi.")
        self.c.executemany("INSERT OR IGNORE INTO jild_azo(jild,peer) SELECT ?, peer FROM dialogs WHERE peer=?" if ichida
                           else "DELETE FROM jild_azo WHERE jild=? AND peer=?", [(jid, int(p)) for p in peers])
        return {int(p) for p in peers}

    # --- tayyor javoblar (faqat shu ilovada turadi)
    def tayyor_yoz(self, nom, matn, ent=None, tid=None):
        """Tayyor javob qo'shadi (tid=None) yoki borini o'zgartiradi. Qaytaradi: tayyor javob id si."""
        nom = " ".join(str(nom or "").split())[:TAYYOR_NOM]
        if not nom:
            raise Xato("Tayyor javobga nom bering.")
        if not matn:
            raise Xato("Tayyor javob matnini yozing.")
        bor = self.c.execute("SELECT id, nom FROM tayyor").fetchall()
        if any(r["nom"].casefold() == nom.casefold() and r["id"] != tid for r in bor):
            raise Xato("Bunday nomli tayyor javob bor.")
        if tid is not None:
            if not self.c.execute("UPDATE tayyor SET nom=?, matn=?, ent=? WHERE id=?", (nom, matn, _dumps(ent), tid)).rowcount:
                raise Xato("Tayyor javob topilmadi.")
            return tid
        if len(bor) >= TAYYOR_MAKS:
            raise Xato("Ko'pi bilan %d ta tayyor javob saqlash mumkin." % TAYYOR_MAKS)
        return self.c.execute("INSERT INTO tayyor(nom,matn,ent,tartib) VALUES(?,?,?,(SELECT COALESCE(MAX(tartib),0)+1 FROM tayyor))",
                              (nom, matn, _dumps(ent))).lastrowid

    def tayyor_ochir(self, tid):
        if not self.c.execute("DELETE FROM tayyor WHERE id=?", (tid,)).rowcount:
            raise Xato("Tayyor javob topilmadi.")

    # --- belgilar zaxirasidan tiklash
    def zaxira_tikla(self, d, hozir=None):
        """Zaxiradagi belgilarni QO'SHADI — ilovadagi hozirgi belgilar o'chirilmaydi va almashtirilmaydi (d — zaxira_tekshir natijasi).
        Suhbati hali ilovada yo'q belgi kutib turadi va suhbat paydo bo'lganda o'zi qo'yiladi; qayta tiklash zararsiz.
        Qaytaradi: (hisobot, o'zgargan suhbatlar)."""
        hozir = hozir or time.time()
        c, h, ozg = self.c, {"suhbat": 0, "kutadi": 0, "jild": 0, "tayyor": 0, "kuzat": 0, "sigmadi": []}, set()
        jild = {r["nom"].casefold(): r["id"] for r in c.execute("SELECT id, nom FROM jild")}
        for nom in d["jildlar"] + [n for s in d["suhbatlar"] for n in s.get("jildlar", ())]:
            if nom.casefold() in jild:
                continue
            if len(jild) >= JILD_MAKS:
                if "jild" not in h["sigmadi"]:
                    h["sigmadi"].append("jild")
                continue
            jild[nom.casefold()] = self.jild_yoz(nom)
            h["jild"] += 1
        bor = {r[0] for r in c.execute("SELECT peer FROM dialogs")}
        for s in d["suhbatlar"]:
            if s["peer"] in bor:
                if self._belgi_qoy(s, jild, hozir):
                    ozg.add(s["peer"])
            else:
                c.execute("INSERT INTO belgi_kut(peer,v) VALUES(?,?) ON CONFLICT(peer) DO UPDATE SET v=excluded.v",
                          (s["peer"], _dumps({k: v for k, v in s.items() if k != "peer"})))
                self.belgi_kut.add(s["peer"])
                h["kutadi"] += 1
        h["suhbat"] = len(ozg)
        nomlar = {r["nom"].casefold() for r in c.execute("SELECT nom FROM tayyor")}
        for t in d["tayyor"]:
            if t["nom"].casefold() in nomlar:
                continue
            if len(nomlar) >= TAYYOR_MAKS:
                if "tayyor" not in h["sigmadi"]:
                    h["sigmadi"].append("tayyor")
                continue
            self.tayyor_yoz(t["nom"], t["matn"], t["ent"])
            nomlar.add(t["nom"].casefold())
            h["tayyor"] += 1
        sozlar = kuzat_sozlar(c)                # kuzatuv so'zlari: borlariga qo'shiladi
        bor_k = {_kuzat_toza(s) for s in sozlar}
        for s in d["kuzat"]:
            k = _kuzat_toza(s)
            if len(k) < 2 or len(s) > KUZAT_UZUN or k in bor_k:
                continue
            if len(sozlar) >= KUZAT_MAKS:
                if "kuzat" not in h["sigmadi"]:
                    h["sigmadi"].append("kuzat")
                continue
            sozlar.append(s)
            bor_k.add(k)
            h["kuzat"] += 1
        if h["kuzat"]:
            self.kuzat_yoz(sozlar)
        hozirgi = sozlama(c)                    # sozlama: faqat bu yerda hali o'zgartirilmagani (boshlang'ich holatda turgani) olinadi
        yangi = {"s_" + k: q for k, q in d["sozlama"].items() if hozirgi.get(k) == SOZ[k][0] and q != SOZ[k][0]}
        if yangi:
            self.meta_yoz(**yangi)
        return h, ozg

    def _belgi_qoy(self, s, jild, hozir):
        """Zaxiradagi bitta suhbatning belgilarini qo'shadi: bor belgi joyida qoladi (izoh boshqacha bo'lsa — ostiga qo'shiladi).
        jild — {kichik harfli nom: id}. Qaytaradi: nimadir o'zgardimi."""
        p = s["peer"]
        r = self.c.execute("SELECT qadalgan, arxiv, ovozsiz, izoh FROM dialogs WHERE peer=?", (p,)).fetchone()
        if r is None:
            return False
        qoy = {}
        if s.get("arxiv"):
            if not r["arxiv"] and r["qadalgan"] is None:
                qoy["arxiv"] = 1
        elif s.get("qadalgan") and r["qadalgan"] is None and not r["arxiv"]:
            qoy["qadalgan"] = s["qadalgan"]
        if s.get("ovozsiz") and jimmi(s["ovozsiz"], hozir) and not jimmi(r["ovozsiz"], hozir):
            qoy["ovozsiz"] = s["ovozsiz"]
        z = s.get("izoh")
        if z and z not in (r["izoh"] or ""):
            qoy["izoh"] = ((r["izoh"] + "\n" if r["izoh"] else "") + z)[:IZOH_UZUN]
        if qoy:
            self.c.execute("UPDATE dialogs SET %s WHERE peer=?" % ", ".join(k + "=?" for k in qoy), list(qoy.values()) + [p])
        n = 0
        for nom in s.get("jildlar", ()):
            if nom.casefold() in jild:
                n += self.c.execute("INSERT OR IGNORE INTO jild_azo(jild,peer) VALUES(?,?)", (jild[nom.casefold()], p)).rowcount
        return bool(qoy or n)

    def _kutgan_qoy(self, peer, hozir):
        """Zaxiradan tiklangan, lekin o'shanda suhbati yo'q bo'lgan belgilar — suhbat paydo bo'lgan lahzada qo'yiladi."""
        self.belgi_kut.discard(peer)
        r = self.c.execute("SELECT v FROM belgi_kut WHERE peer=?", (peer,)).fetchone()
        self.c.execute("DELETE FROM belgi_kut WHERE peer=?", (peer,))
        try:
            s = zaxira_tekshir({"suhbatlar": [dict(_j(r[0]) or {}, peer=peer)]})["suhbatlar"] if r else []
            if s:
                self._belgi_qoy(s[0], {x["nom"].casefold(): x["id"] for x in self.c.execute("SELECT id, nom FROM jild")}, hozir)
        except (Xato, TypeError, ValueError):       # buzilgan yozuv xabar yozishni to'xtatmasin
            pass


# ---------------------------------------------------------------- o'qish

_TARTIB = {
    "oxirgi": "d.last_date DESC, d.last_id DESC, d.peer",     # bir soniyada yozgan ikki kishidan keyin yozgani tepada
    "yangi": "d.first_date DESC, d.peer",
    "eski": "d.first_date, d.peer",
    "kop": "d.n_in DESC, d.last_date DESC, d.peer",
}
_QOSHMA = "FROM dialogs d LEFT JOIN users u ON u.id=d.peer LEFT JOIN groups g ON g.id=-d.peer"


def _shart(q):
    q = (q or "").strip().casefold().lstrip("@") if (q or "").strip() != "@" else ""
    if not q:
        return "", []
    like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    return "WHERE (u.q LIKE ? ESCAPE '\\' OR g.q LIKE ? ESCAPE '\\' OR d.izoh LIKE ? ESCAPE '\\')", [like] * 3


def statistika(c):
    r = c.execute(
        "SELECT COUNT(CASE WHEN peer>0 THEN 1 END), COUNT(CASE WHEN peer<0 THEN 1 END),"
        " COALESCE(SUM(n),0), COALESCE(SUM(n_in),0), COUNT(CASE WHEN peer>0 AND n>0 THEN 1 END)"
        " FROM dialogs").fetchone()
    # yozishmali — yozishmasi o'qilgan odamlar (qolganlari ro'yxatga botning o'z bazasidan qo'shilgan)
    return {"kishi": r[0], "guruh": r[1], "xabar": r[2], "kirgan": r[3], "yozishmali": r[4]}


def sanoq(c):
    """Bo'limlar uchun: nechta suhbatda o'qilmagan xabar bor, nechtasi javobsiz, kuzatuv so'zi uchraganlari,
    arxivda nechta, jildlar va ulardagi sonlar."""
    bormi, _ = _oq_sql(c)
    r = c.execute("SELECT COUNT(CASE WHEN d.arxiv=0 AND %s THEN 1 END), COUNT(CASE WHEN d.arxiv=1 THEN 1 END), "
                  "COUNT(CASE WHEN d.arxiv=1 AND %s THEN 1 END), COUNT(CASE WHEN d.arxiv=0 AND %s THEN 1 END), "
                  "COUNT(CASE WHEN d.arxiv=0 AND %s THEN 1 END), COUNT(CASE WHEN d.arxiv=0 AND d.kuzat IS NOT NULL THEN 1 END) "
                  "FROM dialogs d" % (bormi, bormi, _jv_sql(c), _KZ_YANGI)).fetchone()
    return {"oqilmagan": r[0], "arxiv": r[1], "arxiv_oq": r[2], "javobsiz": r[3], "kuzatuv": r[4], "kuzatuv_jami": r[5],
            "kuzat_bor": bool(kuzat_sozlar(c)), "jildlar": [dict(x) for x in c.execute(
        "SELECT j.id, j.nom, COUNT(d.peer) AS n, COUNT(CASE WHEN d.peer IS NOT NULL AND %s THEN 1 END) AS oq "
        "FROM jild j LEFT JOIN jild_azo a ON a.jild=j.id LEFT JOIN dialogs d ON d.peer=a.peer "
        "GROUP BY j.id ORDER BY j.tartib, j.id" % bormi)]}


def suhbatlar(c, q="", tartib="oxirgi", offset=0, limit=80, tur="hammasi"):
    """tur: hammasi (arxivdan tashqari) | oqilmagan | javobsiz | kuzatuv | arxiv | jild:<id>. Qidiruvda hamma suhbat ichidan izlanadi.
    «Kuzatuv» bo'limida qator so'z uchragan xabarni ko'rsatadi va eng yangi uchragani tepada turadi."""
    shart, par = _shart(q)
    bormi, nechta = _oq_sql(c)
    ustun, hozir = _TARTIB.get(tartib, _TARTIB["oxirgi"]), int(time.time())
    kuz = not shart and tur == "kuzatuv"
    if not shart:
        ustun = "d.kuzat DESC, d.peer" if kuz else "d.qadalgan IS NULL, d.qadalgan DESC, " + ustun       # qadalganlar doim tepada
        shart, par = _bolim(c, tur, bormi, hozir)
        shart = "WHERE " + shart
    # avval faqat kerakli sahifadagi suhbatlar tanlanadi, qolgan ma'lumot (oxirgi xabar, sanoq) shular uchungina olinadi
    sql = """WITH s AS (SELECT d.peer %s %s ORDER BY %s LIMIT ? OFFSET ?)
             SELECT d.peer, d.last_id, d.last_date, d.first_date, d.n, d.n_in,
                    d.belgi, d.qadalgan, d.arxiv, d.ovozsiz, d.izoh, %s AS oq, %s AS jv, %s AS kz, d.kuzat,
                    (SELECT GROUP_CONCAT(jild) FROM jild_azo WHERE peer=d.peer) AS jildlar,
                    u.first_name, u.last_name, u.username, u.phone, u.is_bot, u.deleted AS udel,
                    u.premium, u.photo_id, u.toxtatgan, g.title,
                    m.text, m.kind, m.out, m.info, m.deleted AS mdel, m.date AS mdate
             FROM s JOIN dialogs d ON d.peer=s.peer LEFT JOIN users u ON u.id=d.peer LEFT JOIN groups g ON g.id=-d.peer
             LEFT JOIN messages m ON m.id=%s ORDER BY %s""" % (_QOSHMA, shart, ustun, nechta, _jv_sql(c, hozir=hozir), _KZ_YANGI,
                                                             "d.kuzat" if kuz else "d.last_id", ustun)
    qator, hozir_f = [], time.time()
    for r in c.execute(sql, par + [int(limit), int(offset)]):
        d = dict(r)
        d["jim"] = int(jimmi(d["ovozsiz"], hozir_f))
        d["info"] = _j(d["info"])
        d["jildlar"] = [int(x) for x in d["jildlar"].split(",")] if d["jildlar"] else []
        if d["text"] and len(d["text"]) > 160:
            d["text"] = d["text"][:160]
        if kuz:
            d["kuzatuv"] = 1                # qatorda oxirgi xabar emas, so'z uchragan xabar ko'rsatilgan
        qator.append(d)
    jami = c.execute("SELECT COUNT(*) %s %s" % (_QOSHMA, shart), par).fetchone()[0]
    return {"qatorlar": qator, "jami": jami, "sanoq": sanoq(c)}


def suhbat(c, peer):
    r = c.execute(
        """SELECT d.peer, d.last_id, d.last_date, d.first_date, d.n, d.n_in, u.first_name, u.last_name,
                  u.username, u.phone, u.lang, u.is_bot, u.deleted AS udel, u.premium, u.photo_id, u.toxtatgan,
                  g.title, g.members, d.belgi, d.qadalgan, d.arxiv, d.ovozsiz, d.izoh, d.korilgan, %s AS oq,
                  %s AS jv, %s AS kz, d.kuzat
           %s WHERE d.peer=?""" % (_oq_sql(c)[1], _jv_sql(c), _KZ_YANGI, _QOSHMA), (peer,)).fetchone()
    if r is None:
        return None
    d = dict(r)
    if d["korilgan"] is None:
        d["korilgan"] = _asos(c)
    if _soz_int(c, "oq_javob"):             # bot javob bergan joygacha o'qilgan hisoblanadi
        d["korilgan"] = max(d["korilgan"] or 0, c.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE peer=? AND out=1",
                                                          (peer,)).fetchone()[0])
    d["jim"] = int(jimmi(d["ovozsiz"]))
    d["jildlar"] = [x[0] for x in c.execute("SELECT jild FROM jild_azo WHERE peer=? ORDER BY jild", (peer,))]
    return d


def sana_xabari(c, peer, vaqt):
    """Shu vaqtdan boshlab birinchi xabar id si (sanaga o'tish); undan keyin xabar bo'lmasa — eng oxirgisi."""
    r = c.execute("SELECT id FROM messages WHERE peer=? AND date>=? ORDER BY id LIMIT 1", (peer, int(vaqt))).fetchone()
    return r[0] if r else c.execute("SELECT MAX(id) FROM messages WHERE peer=?", (peer,)).fetchone()[0]


def _ism(r):
    n = " ".join(x for x in (r["first_name"], r["last_name"]) if x).strip()
    return n or (("@" + r["username"]) if r["username"] else "ID %d" % r["id"])


def xabarlar(c, peer, oldin=None, dan=None, limit=60, atrof=None, keyin=None):
    """oldin: shu id dan eski `limit` ta xabar; dan: shu id dan boshlab hammasi (yangilash uchun);
    atrof: shu xabar va uning atrofi (qidiruvdan o'tish); keyin: shu id dan keyingi `limit` ta.
    «uzilgan» — qaytarilganidan yangiroq xabarlar ham bor (oxirigacha yuklanmagan)."""
    uzilgan = False
    if atrof is not None:
        eski = c.execute("SELECT id FROM messages WHERE peer=? AND id<? ORDER BY id DESC LIMIT 20",
                         (peer, atrof)).fetchall()
        bosh = eski[-1][0] if eski else atrof
        rows = c.execute("SELECT * FROM messages WHERE peer=? AND id>=? ORDER BY id LIMIT 401",
                         (peer, bosh)).fetchall()
        if len(rows) > 400:
            rows, uzilgan = rows[:len(eski) + 60], True
    elif keyin is not None:
        rows = c.execute("SELECT * FROM messages WHERE peer=? AND id>? ORDER BY id LIMIT ?",
                         (peer, keyin, int(limit) + 1)).fetchall()
        if len(rows) > limit:
            rows, uzilgan = rows[:int(limit)], True
    elif dan is not None:
        rows = c.execute("SELECT * FROM messages WHERE peer=? AND id>=? ORDER BY id LIMIT 5000",
                         (peer, dan)).fetchall()
    else:
        rows = c.execute("SELECT * FROM messages WHERE peer=? AND id<? ORDER BY id DESC LIMIT ?",
                         (peer, oldin if oldin else 1 << 62, int(limit))).fetchall()
        rows.reverse()
    xs = _tola(c, peer, rows)
    yana = bool(xs) and c.execute("SELECT 1 FROM messages WHERE peer=? AND id<? LIMIT 1",
                                  (peer, xs[0]["id"])).fetchone() is not None
    return {"xabarlar": xs, "yana": yana, "uzilgan": uzilgan}


def xabar_ol(c, peer, mid):
    """Bitta xabar — xabarlar() dagi ko'rinishda (yo'q bo'lsa None)."""
    xs = _tola(c, peer, c.execute("SELECT * FROM messages WHERE peer=? AND id=?", (peer, mid)).fetchall())
    return xs[0] if xs else None


# suhbatdagi rasm va fayllar ro'yxatining bo'limlari
MEDIA_TUR = {"rasm": "kind IN ('photo','video','gif','round')", "fayl": "kind='file'", "ovoz": "kind IN ('voice','audio')",
             "havola": "(kind IS NULL OR kind<>'service') AND (ent LIKE '%[\"h\",%' OR ent LIKE '%[\"l\",%' OR text LIKE '%http://%' OR text LIKE '%https://%')"}


def media(c, peer, tur, oldin=None, limit=45):
    """Suhbatdagi rasm, fayl, ovoz yoki havolali xabarlar — yangisidan eskisiga; «sanoq» — har bo'limda nechtaligi."""
    rows = c.execute("SELECT * FROM messages WHERE peer=? AND id<? AND deleted=0 AND %s ORDER BY id DESC LIMIT ?" % MEDIA_TUR[tur],
                     (peer, oldin if oldin else 1 << 62, int(limit) + 1)).fetchall()
    s = c.execute("SELECT %s FROM messages WHERE peer=? AND deleted=0" % ",".join("total(%s)" % x for x in MEDIA_TUR.values()), (peer,)).fetchone()
    return {"xabarlar": _tola(c, peer, rows[:int(limit)]), "yana": len(rows) > limit, "sanoq": {k: int(n) for k, n in zip(MEDIA_TUR, s)}}


# ---------------------------------------------------------------- belgilar zaxirasi
def zaxira_ol(c):
    """Botning qo'lda qo'yilgan belgilari — zaxira fayli uchun: belgisi bor suhbatlar (qadalgan, arxiv, ovozsiz, izoh, jildlari),
    jildlar, tayyor javoblar, kuzatuv so'zlari va sozlamalar. Xabarlar va o'qilgan-o'qilmaganlik kirmaydi."""
    jild = {r["id"]: r["nom"] for r in c.execute("SELECT id, nom FROM jild ORDER BY tartib, id")}
    azo, suhbat = {}, {}
    for r in c.execute("SELECT jild, peer FROM jild_azo ORDER BY jild, peer"):
        if r["jild"] in jild:
            azo.setdefault(r["peer"], []).append(jild[r["jild"]])
    for r in c.execute("SELECT peer, v FROM belgi_kut"):        # oldingi tiklashdan kutib turganlari ham zaxiraga tushadi
        v = _j(r["v"])
        if isinstance(v, dict):
            suhbat[r["peer"]] = dict(v, peer=r["peer"])
    for r in c.execute("SELECT peer, qadalgan, arxiv, ovozsiz, izoh FROM dialogs WHERE qadalgan IS NOT NULL OR arxiv<>0 "
                       "OR ovozsiz<>0 OR izoh IS NOT NULL OR peer IN (SELECT peer FROM jild_azo)"):
        d = {"peer": r["peer"]}
        if r["qadalgan"] is not None:
            d["qadalgan"] = r["qadalgan"]
        if r["arxiv"]:
            d["arxiv"] = 1
        if r["ovozsiz"]:
            d["ovozsiz"] = r["ovozsiz"]
        if r["izoh"]:
            d["izoh"] = r["izoh"]
        if r["peer"] in azo:
            d["jildlar"] = azo[r["peer"]]
        if len(d) > 1:
            suhbat[r["peer"]] = d
    return {"suhbatlar": [suhbat[p] for p in sorted(suhbat)], "jildlar": list(jild.values()),
            "tayyor": [{"nom": t["nom"], "matn": t["matn"], "ent": t["ent"]} for t in tayyorlar(c)],
            "kuzat": kuzat_sozlar(c), "sozlama": {k: _soz_int(c, k) for k in SOZ}}


def zaxira_tekshir(v):
    """Zaxira faylidagi bitta botning bo'limini tekshiradi va tartibga keltiradi. Fayl tashqaridan keladi: ichida har narsa
    bo'lishi mumkin — tushunarsiz joyi bo'lsa butun fayl rad etiladi (yarmi tiklanib qolmaydi)."""
    def buz():
        raise Xato("Zaxira fayli buzilgan.")

    def butun(q, past=1):
        if isinstance(q, bool) or not isinstance(q, int) or not past <= q < 1 << 62:
            buz()
        return q

    def royxat(q, maks):
        if q is None:
            return []
        if not isinstance(q, list) or len(q) > maks:
            buz()
        return q

    def nom(q, uzun):
        if not isinstance(q, str):
            buz()
        return " ".join(q.split())[:uzun]

    if not isinstance(v, dict):
        buz()
    d = {"suhbatlar": [], "jildlar": [], "tayyor": [], "kuzat": [], "sozlama": {}}
    korilgan = set()
    for s in royxat(v.get("suhbatlar"), ZAXIRA_SUHBAT):
        if not isinstance(s, dict) or isinstance(s.get("peer"), bool) or not isinstance(s.get("peer"), int) or not 0 < abs(s["peer"]) < 1 << 62:
            buz()
        if s["peer"] in korilgan:
            continue
        korilgan.add(s["peer"])
        q = {"peer": s["peer"]}
        if s.get("qadalgan") is not None:
            q["qadalgan"] = butun(s["qadalgan"])
        if s.get("arxiv"):
            q["arxiv"] = 1
        if s.get("ovozsiz"):
            q["ovozsiz"] = butun(s["ovozsiz"])
        if s.get("izoh") is not None:
            if not isinstance(s["izoh"], str):
                buz()
            if s["izoh"].strip():
                q["izoh"] = s["izoh"].strip()[:IZOH_UZUN]
        j = list(dict.fromkeys(n for n in (nom(x, JILD_NOM) for x in royxat(s.get("jildlar"), 200)) if n))
        if j:
            q["jildlar"] = j
        if len(q) > 1:
            d["suhbatlar"].append(q)
    bor = set()
    for x in royxat(v.get("jildlar"), 200):
        n = nom(x, JILD_NOM)
        if n and n.casefold() not in bor:
            bor.add(n.casefold())
            d["jildlar"].append(n)
    bor = set()
    for t in royxat(v.get("tayyor"), 2000):
        if not isinstance(t, dict) or not isinstance(t.get("matn"), str):
            buz()
        n, ent = nom(t.get("nom"), TAYYOR_NOM), t.get("ent")
        if ent is not None and not (isinstance(ent, list) and len(ent) <= 500 and all(
                isinstance(e, list) and 3 <= len(e) <= 4 and isinstance(e[0], str) and len(e[0]) <= 2
                and all(isinstance(q, int) and not isinstance(q, bool) and 0 <= q < 1 << 20 for q in e[1:3])
                and (len(e) == 3 or e[3] is None or (isinstance(e[3], str) and len(e[3]) <= 2048)) for e in ent)):
            buz()
        if n and t["matn"].strip() and len(t["matn"]) <= 4096 and n.casefold() not in bor:
            bor.add(n.casefold())
            d["tayyor"].append({"nom": n, "matn": t["matn"], "ent": ent or None})
    for s in royxat(v.get("kuzat"), 500):
        if not isinstance(s, str):
            buz()
        s = re.sub(r"\s+", " ", s).strip()
        if s:
            d["kuzat"].append(s)
    soz = v.get("sozlama")
    if soz is not None and not isinstance(soz, dict):
        buz()
    for k, q in (soz or {}).items():
        if k in SOZ and not isinstance(q, bool) and isinstance(q, int) and q in SOZ[k]:
            d["sozlama"][k] = q
    return d


def tayyorlar(c):
    return [dict(r, ent=_j(r["ent"])) for r in c.execute("SELECT id, nom, matn, ent FROM tayyor ORDER BY tartib, id")]


def _tola(c, peer, rows):
    """Xabar qatorlarini oynaga beriladigan ko'rinishga keltiradi: javob berilgan xabar parchasi, ismlar."""
    xs = []
    for r in rows:
        x = dict(r)
        x["info"], x["buttons"], x["fwd"], x["ent"] = _j(x["info"]), _j(x["buttons"]), _j(x["fwd"]), _j(x["ent"])
        xs.append(x)

    def tanla(sql, ids):
        ids, natija = sorted(ids), []
        for i in range(0, len(ids), 500):
            b = ids[i:i + 500]
            natija += c.execute(sql % ",".join("?" * len(b)), b).fetchall()
        return natija

    # javob berilgan xabarlarning parchasi
    jid = {x["reply_to"] for x in xs if x["reply_to"]}
    if jid:
        m = {r["id"]: {"id": r["id"], "text": (r["text"] or "")[:140], "kind": r["kind"],
                       "out": r["out"], "info": _j(r["info"])}
             for r in tanla("SELECT id,text,kind,out,info FROM messages WHERE id IN (%s)", jid)}
        for x in xs:
            if x["reply_to"] in m:
                x["javob"] = m[x["reply_to"]]
    # ismlar: guruhda kim yozgani va uzatilgan xabar egasi
    uid = {x["from_id"] for x in xs if peer < 0 and x["from_id"]}
    uid |= {x["fwd"]["u"] for x in xs if x["fwd"] and x["fwd"].get("u")}
    if uid:
        ism = {r["id"]: _ism(r) for r in tanla(
            "SELECT id,first_name,last_name,username FROM users WHERE id IN (%s)", uid)}
        for x in xs:
            if peer < 0 and x["from_id"] in ism:
                x["kim"] = ism[x["from_id"]]
            if x["fwd"] and x["fwd"].get("u") in ism:
                x["fwd"]["n"] = ism[x["fwd"]["u"]]
    return xs


def fayl_nomi(c, mid):
    r = c.execute("SELECT info FROM messages WHERE id=?", (mid,)).fetchone()
    return ((_j(r[0]) or {}).get("name") if r else None) or None


def _katak(v):
    """Excel formulasi bo'lib ochilmasligi uchun (ismlar begona odamlardan keladi)."""
    s = "" if v is None else str(v)
    return "'" + s if s and s[0] in "=+-@\t\r" else s


def royxat_csv(c):
    def sana(t):
        return time.strftime("%d.%m.%Y %H:%M", time.localtime(t)) if t else ""

    f = io.StringIO()
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["ID", "Ism", "Familiya", "Username", "Telefon", "Til", "Birinchi marta",
                "Oxirgi faollik", "O'qilgan xabar", "O'zi yozgani", "Botni to'xtatgan", "Jildlar", "Izoh"])
    for r in c.execute(
            """SELECT d.peer, u.first_name, u.last_name, u.username, u.phone, u.lang,
                      d.first_date, d.last_date, d.n, d.n_in, u.toxtatgan,
                      (SELECT GROUP_CONCAT(j.nom, ', ') FROM jild_azo a JOIN jild j ON j.id=a.jild WHERE a.peer=d.peer), d.izoh
               FROM dialogs d LEFT JOIN users u ON u.id=d.peer WHERE d.peer>0 ORDER BY d.first_date"""):
        w.writerow([r[0], _katak(r[1]), _katak(r[2]), _katak(r[3]), _katak(r[4]), _katak(r[5]),
                    sana(r[6]), sana(r[7]), r[8], r[9], sana(r[10]), _katak(r[11]), _katak(r[12])])
    return "\ufeff" + f.getvalue()


# ---------------------------------------------------------------- xabar matni bo'yicha qidiruv

_AP = "'ʻʼ’‘`´"         # apostrof turlari: o'zbekcha «o'», «g'» har xil yoziladi
_AP_JADVAL = dict.fromkeys(map(ord, _AP), None)
_AP_RE = "[" + _AP + "]?"


def _fts_matn(t):
    """Qidiruv jadvaliga yoziladigan ko'rinish: apostroflarsiz (o'zbek = ozbek = oʻzbek)."""
    return (t or "").translate(_AP_JADVAL)


def _fts_sorov(q):
    """Foydalanuvchi yozgan so'rov -> (FTS5 ifodasi, so'zlar). Har so'z boshidan mos kelishi kerak."""
    soz = re.findall(r"\w+", _fts_matn(q), re.UNICODE)[:8]
    return " ".join('"%s"*' % s for s in soz), soz


def _fts_tayyorla(c):
    """Qidiruv jadvalini (FTS5) yaratadi va bor xabarlarni kiritadi. Qaytaradi: 2, 1 yoki 0."""
    c.create_function("fts_matn", 1, _fts_matn, deterministic=True)
    r = c.execute("SELECT v FROM meta WHERE k='xq'").fetchone()
    bor = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='xq'").fetchone()
    if r and r[0] in ("1", "2") and bor:
        return int(r[0])
    daraja = 0
    try:
        if bor:
            c.execute("DROP TABLE xq")
        for qoshimcha, d in ((", contentless_delete=1", 2), ("", 1)):
            try:
                c.execute("CREATE VIRTUAL TABLE xq USING fts5(t, content=''%s, "
                          "tokenize=\"unicode61 remove_diacritics 2\")" % qoshimcha)
                daraja = d
                break
            except sqlite3.OperationalError:
                continue
        if daraja:
            c.execute("INSERT INTO xq(rowid, t) SELECT id, fts_matn(text) FROM messages "
                      "WHERE text IS NOT NULL AND text<>''")
    except sqlite3.Error:
        daraja = 0
    c.execute("INSERT INTO meta(k,v) VALUES('xq',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (str(daraja),))
    c.commit()
    return daraja


def _belgila(text, sozlar, atrofi=44):
    """Topilgan joy atrofidagi parcha: [oldi, mos kelgan qism, keyini]."""
    t = text or ""
    for s in sozlar:
        m = re.search(r"(?<!\w)" + _AP_RE.join(re.escape(ch) for ch in s), t, re.IGNORECASE)
        if m:
            a, b = max(0, m.start() - atrofi), min(len(t), m.end() + atrofi * 2)
            qism = [("…" if a else "") + t[a:m.start()], t[m.start():m.end()],
                    t[m.end():b] + ("…" if b < len(t) else "")]
            return [re.sub(r"\s+", " ", x) for x in qism]
    return [re.sub(r"\s+", " ", t[:atrofi * 3]) + ("…" if len(t) > atrofi * 3 else ""), "", ""]


def qidir(c, q, offset=0, limit=40, peer=None):
    """Xabar matni bo'yicha qidiruv: eng yangisi birinchi. Har qator: xabar, suhbatdosh va parcha.
    peer — faqat shu suhbat ichida."""
    sorov, sozlar = _fts_sorov(q)
    if not sorov:
        return {"qatorlar": [], "jami": 0}
    ich, ich_p = ("", []) if peer is None else (" AND peer=?", [int(peer)])
    try:
        if peer is None:
            jami = c.execute("SELECT COUNT(*) FROM xq WHERE xq MATCH ?", (sorov,)).fetchone()[0]
            ids = [r[0] for r in c.execute(
                "SELECT rowid FROM xq WHERE xq MATCH ? ORDER BY rowid DESC LIMIT ? OFFSET ?",
                (sorov, int(limit), int(offset)))]
        else:
            hammasi = [r[0] for r in c.execute(
                "SELECT m.id FROM xq JOIN messages m ON m.id=xq.rowid WHERE xq MATCH ? AND m.peer=? ORDER BY m.id DESC",
                (sorov, int(peer)))]
            jami, ids = len(hammasi), hammasi[int(offset):int(offset) + int(limit)]
    except sqlite3.OperationalError:
        # qidiruv jadvali yo'q (juda eski SQLite): oddiy, sekinroq qidiruv
        like = "%" + (q or "").strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        jami = c.execute("SELECT COUNT(*) FROM messages WHERE text LIKE ? ESCAPE '\\'" + ich, [like] + ich_p).fetchone()[0]
        ids = [r[0] for r in c.execute(
            "SELECT id FROM messages WHERE text LIKE ? ESCAPE '\\'" + ich + " ORDER BY id DESC LIMIT ? OFFSET ?",
            [like] + ich_p + [int(limit), int(offset)])]
    qator = []
    if ids:
        rows = c.execute(
            """SELECT m.id, m.peer, m.out, m.date, m.text, m.kind, m.deleted AS mdel,
                      u.first_name, u.last_name, u.username, u.photo_id, u.deleted AS udel, g.title
               FROM messages m LEFT JOIN users u ON u.id=m.peer LEFT JOIN groups g ON g.id=-m.peer
               WHERE m.id IN (%s)""" % ",".join("?" * len(ids)), ids).fetchall()
        tartib = {i: n for n, i in enumerate(ids)}
        for r in sorted(rows, key=lambda r: tartib[r["id"]]):
            d = dict(r)
            d["parcha"] = _belgila(d.pop("text"), sozlar)
            qator.append(d)
    return {"qatorlar": qator, "jami": jami}


# ---------------------------------------------------------------- statistika sahifasi

def stat_toliq(c, kun=30):
    """Statistika sahifasi uchun: umumiy sonlar, kunma-kun qatorlar (butun davr), tanlangan davr uchun esa
    yozgan odamlar soni, soat bo'yicha faollik, eng faollar va tillar. kun — davr uzunligi (bugun ham kiradi), 0 — hammasi."""
    hozir = int(time.time())
    lt = time.localtime(hozir)
    bugun = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
    kun = max(0, int(kun or 0))
    dan = bugun - (kun - 1) * 86400 if kun else 0          # davr boshi
    oldin = dan - kun * 86400 if kun else 0                 # undan oldingi shunday davr boshi
    kes = hozir - kun * 86400 if kun else 0                 # oldingi davrning «xuddi shu paytgacha» chegarasi:
    #   bugungi kun hali tugamagan, shuning uchun oldingi davr ham oxirgi kunining shu soatigacha olinadi

    def bitta(sql, *p):
        return c.execute(sql, p).fetchone()[0] or 0

    d = statistika(c)
    d["hozir"] = hozir
    d["chiqqan"] = d["xabar"] - d["kirgan"]
    d["bugun_yangi"] = bitta("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND first_date>=?", bugun)
    d["hafta_yangi"] = bitta("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND first_date>=?", bugun - 6 * 86400)
    d["oy_yangi"] = bitta("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND first_date>=?", bugun - 29 * 86400)
    d["faol_bugun"] = bitta("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND last_date>=?", bugun)
    d["faol_hafta"] = bitta("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND last_date>=?", bugun - 6 * 86400)
    d["faol_oy"] = bitta("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND last_date>=?", bugun - 29 * 86400)
    d["usernameli"] = bitta("SELECT COUNT(*) FROM dialogs d JOIN users u ON u.id=d.peer "
                            "WHERE d.peer>0 AND u.username IS NOT NULL")
    d["xabar_dan"] = c.execute("SELECT MIN(date) FROM messages WHERE date IS NOT NULL").fetchone()[0]
    # NOT INDEXED: bu so'rovlar davrdagi hamma xabarni ko'radi. SQLite «peer>0» uchun suhbat indeksini tanlab, jadvalni
    # tartibsiz kezib chiqardi (300 ming xabarda har biri ~1 s); to'g'ridan-to'g'ri o'qish 25 marta tez
    yozgan = ("SELECT COUNT(DISTINCT peer) FROM messages NOT INDEXED WHERE out=0 AND peer>0 AND kind IS NOT 'service' "
              "AND date>=? AND date<?")
    davr = {"kun": kun, "dan": dan,
            "kun_dan": date.fromtimestamp(dan).isoformat() if kun else None,
            "oldin_kun": date.fromtimestamp(oldin).isoformat() if kun else None,
            "yozgan": bitta(yozgan, dan, hozir + 86400), "oldin": None}
    if kun:
        r = c.execute("SELECT SUM(out=0), SUM(out=1) FROM messages "
                      "WHERE date>=? AND date<=? AND kind IS NOT 'service'", (oldin, kes)).fetchone()
        davr["oldin"] = {
            "yangi": bitta("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND first_date>=? AND first_date<=?", oldin, kes),
            "yozgan": bitta(yozgan, oldin, kes + 1), "kirgan": r[0] or 0, "chiqqan": r[1] or 0}
    d["davr"] = davr

    kun_sql = "strftime('%%Y-%%m-%%d', %s, 'unixepoch', 'localtime')"
    yangi = dict(c.execute("SELECT " + kun_sql % "first_date" + " k, COUNT(*) FROM dialogs "
                           "WHERE peer>0 AND first_date IS NOT NULL GROUP BY k").fetchall())
    xab = {r[0]: (r[1] or 0, r[2] or 0, r[3] or 0) for r in c.execute(
        "SELECT " + kun_sql % "date" + " k, SUM(out=0), SUM(out=1), COUNT(DISTINCT CASE WHEN out=0 THEN peer END) "
        "FROM messages WHERE date IS NOT NULL AND kind IS NOT 'service' GROUP BY k")}
    kunlar = []
    bor = sorted(k for k in set(yangi) | set(xab) if k)
    if bor:
        try:
            k1 = date.fromisoformat(bor[0])
        except ValueError:
            k1 = date.today()
        k2 = date.today()
        k1 = max(k1, k2 - timedelta(days=4400))
        while k1 <= k2:
            k = k1.isoformat()
            x = xab.get(k, (0, 0, 0))
            kunlar.append([k, yangi.get(k, 0), x[0], x[1], x[2]])
            k1 += timedelta(days=1)
    d["kunlar"] = kunlar        # [kun, yangi odamlar, kiruvchi xabar, bot javobi, yozgan odamlar]

    soat = [0] * 24
    for r in c.execute("SELECT CAST(strftime('%H', date, 'unixepoch', 'localtime') AS INTEGER), COUNT(*) "
                       "FROM messages WHERE out=0 AND date>=? AND kind IS NOT 'service' GROUP BY 1", (dan,)):
        if r[0] is not None and 0 <= r[0] < 24:
            soat[r[0]] = r[1]
    d["soat"] = soat
    d["top"] = [dict(r) for r in c.execute(
        """SELECT m.peer, COUNT(*) AS n_in, MAX(m.date) AS last_date, u.first_name, u.last_name, u.username,
                  u.photo_id, u.deleted AS udel
           FROM messages m NOT INDEXED LEFT JOIN users u ON u.id=m.peer
           WHERE m.out=0 AND m.peer>0 AND m.kind IS NOT 'service' AND m.date>=?
           GROUP BY m.peer ORDER BY n_in DESC, last_date DESC LIMIT 10""", (dan,))]
    d["til"] = [[r[0], r[1]] for r in c.execute(
        "SELECT u.lang, COUNT(*) FROM users u JOIN dialogs d ON d.peer=u.id "
        "WHERE u.lang IS NOT NULL AND u.lang<>'' AND d.first_date>=? GROUP BY u.lang ORDER BY 2 DESC LIMIT 6",
        (dan,))]
    return d
