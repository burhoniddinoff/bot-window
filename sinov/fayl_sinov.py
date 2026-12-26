# -*- coding: utf-8 -*-
"""Rasm, video va fayl yuborish: ichki qism (yuklash, albom, navbat, uzilish), API va sahifa (ko'rinmas Edge).
SOXTA Telegram bilan ishlaydi: tarmoqqa chiqmaydi, hech kimga xabar bormaydi, almashish buferiga tegmaydi.
Ishlatish: python fayl_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|sahifa]"""
import asyncio
import base64
import datetime
import hashlib
import json
import os
import socket
import sys
import zlib

import aiohttp
from aiohttp import web
from telethon import errors, types

import belgi_sinov as S
from belgi_sinov import P, belgi, kelgan

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "sahifa")
S.PORT, S.CDP = 8977 + (S.QISM == "sahifa"), 9353
ASOS = "http://127.0.0.1:%d" % S.PORT
tg.YUB_TIN, tg.YUB_QAYTA = 0.05, 0.05                       # sinovda tanaffuslar qisqa
VIDEO = zlib.decompress(base64.b85decode("""
c-nmw4LsB9`oGPzGWRU4^0C}iONg@N`_y4pS~npl`8+W;EL+%S3L{daQaL3}A?kGUk*MRNbIgtwLWl|-
`ASE*^g9j}W_I5{x~Y5ad4K=s|9n5s`@GNdz7PZv0|bXd+58YL1R)_91E4U3{$y^bDH(!L=eQvuLI{F5TwxFs`fQ<ILy%fIgn;1h(?Wc1^(Ai${p~`6uUEih1OwVz5Ima`
^}o?TUg+=h{AJ#30G_ifiNzG~0Vc3Ge8DFVI4*JC7wOJrvKfFNa+zP&4o8zhuCiIiIEcyNebflqOx8lneSi<4GY&F2EZ7E#;<67000J-
M&IVn$O%iiXM_}?;0Sn5&hVwYYIT~@FFYx048el$ifz2JbY5(Ua;KDs2I>7Xg7FY*hPvo%u4pGca|Edw1N+tMP0V^7U31O9ekWL`L1w0kI(~~Ak;jSRyALc8(L4q#=S`_q
}7RM|xQcO(1?zm6}KXiU8FyQ?Jy!mrhfAuj1UohK)|CR~dU>XlfTPTOY-T#yA;yD>{UT-@;H@JD;7y4WeeWCx%o&a+Be~}A2kGBC`<bopsawG-dU!l3+aDaRO9srgBSOq{
AKnffez{<H={6jv)N5Q^Z!<hnjuFSZsSq!h$3ug$-9gh(j%30VC40~=+F#$Xl7%=oVTqXnX$c?O|I0%`gSlo;}?|(PrEV33F(V#reEUSrI9})as+C0-z(a57M-
=niFtIfK7)7S3zD$|NEjrkiy>*`k{_q%Dg2OYk_j<EE|v7_aCUdyan_ua4-
i&JvN*x&hU7moKaqZ&&$jdC@&S8w$u<8M3Mzm^f7QHD>rH%8mLdA#gu1h!`8*{<WYgEHls<yXIV6}4cy@=+N$L~p~Zmbw-4wYe2;?rn!QCg59l-
t^Y=D>D(Zhi*0{jOQudB$u=#*+g6Da7S6_qY-
5J`>sO<d##5ht!Y~bYB^j=UScJ?sT|vL*N|IN8Eup}Q*F_l^~~;gm2l{?ZGK$5cJVK?k@^`@VClR1D75OO0@=?2*mr@sx^kymQO3fCftv%Q2Z)z@3e3Z<67v+7?s}pnDKB
t?7trf|9{M4;&Mav=!|uS#=!fHeiJDahaQuE!E@qv2RFPyl2FiI&XN(X`Esh7+AS#`EQnxs<>r=Yh(31k+AIU*}QCb(?ZPd5k{j4o!uvEl!8u-
4&%*D%o)f3l}w`U)lJjh;B;*Z{k%sc25R)6u_9pj~9-@+Kx)vfPs@DtU$Pm6fZn^x!#6mLuW=Jk@kFpt8fE<=^-+QjwF0VhJoUPNAIufMY+rcn2~h-
T2VX*~GJPE`$A%1UkdirR`a9C<U@#VjLz+$0AY=bnnc-c3sjEGo)&jlGsEEv-
0tzAG{w<vg5AY*%^3`xD0*Rf*K7oknUkz~fg*6=S$b2FjYc!VBjZ@7<pc9Vh5Ye7DN0)#7R0bq_CYPid^;Kf_4_?)jqD@baxlQc5AgEnT#?s(zdGIYV^2M6${()N@0bNAH
0|kEvrm^i99$mHv5_dTr(s=ez!>8x+}0=i7;>IA!4$nV!zr^3zYfexQfZCcJEX!W~XT6p_UzEgyN5zQB)82K(=_7pT3N=BHQ$?s2Z7^0OQp;!l)Z+AP5#@?=fwxt@!PFYb
);8|@72kNE9FKYY0f)J)uZ+z#c0*TvxE%t<L(YjUxs_^G|9=Gcdw@I6IjYVM}5R+@WF)xcNg234%J*bIq$Oi9P>Qu_P)7|6urjS$gMO*LS=(SiJX)rLX*)MeYB_$dcTBb~
f6+W(Y?RZO2hBP0Ezb?Z~Uz@__-vcZl=ia}9%^IDqtwz_ikTRdUph~f-
)z*tx3EyKZyVP$2x$9f{>yn|1J+o65JN3vU%ynb4Gp4!UdSjm86)D%y>RXJp}zZ7d>VcpaH$CRd$A*hiMHyl9SBqdFv(KiagR$Zx?#6p>dlK!h&Zcj9|zKxSrJ~-
B_e`kbsI2}4-`Vy-~$m*z(YDtC_QH-Ngr@B-rCd+R>;*T!T)*)lUzpWoQT(l+WEdJq|)c7<1HXU0QmW_bln6D6-
`loX+u{N#t23fjL9}sB)QDZ75);4|E+*nS3+~*1%F*IsQ*k1vZ+CVwHP<evcFGXTS1vXNkO{R(s*gqkW&%u!*RBTjI_uBb9rw2RqHbQMn?SF$Lis_;{3pY-
4h}RWWb$P0IYb2@1clv?)BDV7fxp%F;`t_ul9Vtim<2!8~r79spL%n79ZMGL-
(yHIx>Krl9k1k+cF@HnpO#WARxsUY+SAIwFpmV!RzccEd+o{wJP3p0=PkOtK>M7vIT$7qfHY!$$b#zF~Uu)?tj0`?`S%30{9sC|ILu6Vxv|?f{MX?hdX+=$^`m&Gw2eR<<
S^""".replace("\n", "")))                               # 160×90, 3 soniya, H.264
AUDIO = base64.b64decode("/+MYxMQAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV") * 72   # 5 soniya
JPEG = b"\xff\xd8\xff\xe0" + b"soxta rasm " * 400            # ichki qism rasmni ochmaydi, faqat boshini tekshiradi


def hozir():
    return datetime.datetime.now(datetime.timezone.utc)


class Telegram(S.Soxta):
    """Soxta Telegram: bo'laklarni yig'adi, media va albom so'rovlariga javob beradi, buyurilgan joyda xato qaytaradi."""

    def __init__(self):
        super().__init__()
        self.bolak, self.media, self.ketgan, self.rid, self.sorov = {}, {}, [], {}, []
        self.xatolar = []               # [(so'rov turi, nechta o'tkazib yuborilsin, xato)]
        self.javobsiz = 0               # shuncha yuborish yetib boradi-yu, javobi yo'lda yo'qoladi
        self.sekin, self.yolda, self.kop, self.n = 0.0, 0, 0, 7000

    def yig(self, f):
        b = self.bolak[f.id]
        assert sorted(b) == list(range(f.parts)), "bo'laklar to'liq emas"
        data = b"".join(b[i] for i in range(f.parts))
        if isinstance(f, types.InputFile):
            assert f.md5_checksum == hashlib.md5(data).hexdigest(), "md5 mos emas"
        return data

    def media_qil(self, m):
        """InputMediaUploaded… -> Telegram'da turgan media."""
        if isinstance(m, (types.InputMediaPhoto, types.InputMediaDocument)):
            return self.media[m.id.id]
        self.n += 1
        data, i = self.yig(m.file), self.n
        if isinstance(m, types.InputMediaUploadedPhoto):
            t = types.MessageMediaPhoto(photo=types.Photo(id=i, access_hash=1, file_reference=b"r", date=hozir(), dc_id=2,
                                                          sizes=[types.PhotoSize("m", 320, 240, 900), types.PhotoSize("y", 1280, 960, len(data))]))
        else:
            gif = any(isinstance(a, types.DocumentAttributeAnimated) for a in m.attributes)        # Telegram GIF ni videoga aylantiradi
            t = types.MessageMediaDocument(document=types.Document(
                id=i, access_hash=1, file_reference=b"r", date=hozir(), dc_id=2, mime_type="video/mp4" if gif else m.mime_type,
                size=len(data) // 2 if gif else len(data), attributes=m.attributes, thumbs=[types.PhotoSize("m", 320, 180, 900)] if m.thumb else None))
        t.asl, t.yuk = data, m
        self.media[i] = t
        return t

    def yubor(self, req, q, matnlar, ridlar):
        if ridlar[0] in self.rid:
            raise errors.RandomIdDuplicateError(request=req)
        uid = req.peer.user_id
        if uid in self.blok:
            raise errors.UserIsBlockedError(request=req)
        media, up = [self.media_qil(m) for m in q], []
        for m, t, r in zip(media, matnlar, ridlar):
            self.keyingi += 1
            self.rid[r] = self.keyingi
            up += [types.UpdateMessageID(id=self.keyingi, random_id=r), types.UpdateNewMessage(pts=1, pts_count=1, message=types.Message(
                id=self.keyingi, peer_id=types.PeerUser(uid), out=True, message=t, media=m, date=hozir(),
                reply_to=types.MessageReplyHeader(reply_to_msg_id=req.reply_to.reply_to_msg_id) if req.reply_to else None))]
        self.ketgan.append({"peer": uid, "media": media, "matn": list(matnlar), "rid": list(ridlar), "idlar": [self.rid[r] for r in ridlar],
                            "javob": req.reply_to.reply_to_msg_id if req.reply_to else None})
        if self.javobsiz:
            self.javobsiz -= 1
            raise ConnectionError("javob yo'lda yo'qoldi")
        return types.Updates(updates=up, users=[types.User(id=uid, access_hash=77 + P.index(uid), first_name=S.ISMLAR[P.index(uid)])],
                             chats=[], date=hozir(), seq=0)

    async def __call__(self, req):
        nom = type(req).__name__.replace("Request", "")
        self.sorov.append(nom)
        for n, (tur, qoldi, xato) in enumerate(self.xatolar):
            if tur == nom:
                if qoldi:
                    self.xatolar[n] = (tur, qoldi - 1, xato)
                    break
                del self.xatolar[n]
                raise xato
        if nom in ("SaveFilePart", "SaveBigFilePart"):
            self.yolda += 1
            self.kop = max(self.kop, self.yolda)
            try:
                await asyncio.sleep(self.sekin or 0.001)
                self.bolak.setdefault(req.file_id, {})[req.file_part] = req.bytes
            finally:
                self.yolda -= 1
            return True
        await asyncio.sleep(0.001)
        if nom == "UploadMedia":
            return self.media_qil(req.media)
        if nom == "SendMedia":
            await asyncio.sleep(self.sekin)
            return self.yubor(req, [req.media], [req.message], [req.random_id])
        if nom == "SendMultiMedia":
            assert 2 <= len(req.multi_media) <= 10
            return self.yubor(req, [x.media for x in req.multi_media], [x.message for x in req.multi_media], [x.random_id for x in req.multi_media])
        return await super().__call__(req)


async def kutil(shart, s=8.0):
    for _ in range(int(s / 0.01)):
        if shart():
            return True
        await asyncio.sleep(0.01)
    return False


# ================================================================ 1. ichki qism
def fayl(b, data, tur="file", nom="hujjat.pdf", mime="application/pdf", muqova=None, **k):
    kalit, yol = b.biriktir_joy(len(data))
    with open(yol, "wb") as f:
        f.write(data)
    d = dict({"kalit": kalit, "tur": tur, "nom": nom, "mime": mime}, **k)
    if muqova:
        d["muqova"] = fayl(b, muqova)["kalit"]
    return d


def vaqtincha(b):
    try:
        return os.listdir(b._yub_papka())
    except OSError:
        return []


async def tugat(b, s=8.0):
    """Navbat bo'shaguncha (yoki hammasi xato bo'lguncha) kutadi."""
    return await kutil(lambda: all(i["holat"] == "xato" for i in b._yub), s)


async def ichki_sinov(b, s):
    oxiri = b.baza.max_id()
    await b._h_yangi(kelgan(oxiri + 1, 1, "rasm tashlang"))
    b.yubor_fayl(P[1], "  Mana rasm  ", oxiri + 1, [fayl(b, JPEG, "photo", "IMG_1.png", "image/jpeg", w=1280, h=960)])
    ok = await tugat(b)
    x = B.xabarlar(b.oq, P[1])["xabarlar"][-1]
    g = s.ketgan[-1]
    belgi("rasm: «rasm» bo'lib, izohi va javobi bilan boradi; suhbat o'qilgan bo'ladi", ok and not b._yub and g["media"][0].asl == JPEG
          and isinstance(g["media"][0].yuk, types.InputMediaUploadedPhoto) and g["media"][0].yuk.file.name == "rasm.jpg" and g["javob"] == oxiri + 1
          and (x["id"], x["kind"], x["text"], x["reply_to"], x["out"]) == (g["idlar"][0], "photo", "Mana rasm", oxiri + 1, 1) and B.suhbat(b.oq, P[1])["oq"] == 0)
    n = len(s.sorov)
    f1, f2 = await b.fayl(x["id"]), await b.fayl(x["id"], True)
    belgi("yuborilgan rasm suhbatda darrov ko'rinadi (Telegram'dan qayta so'ralmaydi), vaqtinchalik fayl qolmaydi",
          open(f1[0], "rb").read() == JPEG == open(f2[0], "rb").read() and f1[1] == "image/jpeg" and len(s.sorov) == n and vaqtincha(b) == [])

    data = os.urandom(12 * 1024 * 1024 + 777)
    b.yubor_fayl(P[2], "", None, [fayl(b, data, nom="C:\\a\\Hisobot\u202e  yakuni.zip", mime="application/zip")])
    s.sekin, foiz, r0 = 0.03, set(), b.rev
    while b._yub:
        foiz.update(i["ketdi"] for i in b.yub_royxat())
        await asyncio.sleep(0.01)
    s.sekin = 0.0
    g = s.ketgan[-1]
    d = g["media"][0].document
    belgi("katta fayl (12 MB) bo'laklab, butun boradi; bir vaqtda %d tadan ortiq bo'lak ketmaydi" % tg.YUB_PARALLEL,
          g["media"][0].asl == data and isinstance(g["media"][0].yuk.file, types.InputFileBig) and s.kop == tg.YUB_PARALLEL
          and g["media"][0].yuk.force_file and d.mime_type == "application/zip" and d.attributes[0].file_name == "Hisobot yakuni.zip", "eng ko'pi %d" % s.kop)
    belgi("yuklanish foizi oynaga bildirib boriladi, lekin tez-tez emas", len(foiz) > 5 and 2 <= b.rev - r0 <= 8, "%d xil qiymat, %d bildirish" % (len(foiz), b.rev - r0))

    n = len(s.ketgan)
    ol = [fayl(b, JPEG + b"%d" % i, "photo", "%d.jpg" % i, "image/jpeg") for i in range(11)]
    ol.insert(2, fayl(b, b"GIF89a....", "gif", "kulgi.gif", "image/gif"))
    ol.insert(5, fayl(b, VIDEO, "video", "v.mp4", "video/mp4", muqova=JPEG, w=160, h=90, dur=3))
    ol += [fayl(b, AUDIO, "audio", "qo'shiq.mp3", "audio/mpeg", dur=5), fayl(b, b"bir", nom="1.txt", mime="text/plain"), fayl(b, b"ikki", nom="2.txt", mime="text/plain")]
    b.yubor_fayl(P[3], "Hammasi shu", None, ol)
    ok = await tugat(b)
    g = s.ketgan[n:]
    belgi("aralash fayllar Telegram qoidasicha bo'linadi: 10 + 2 ta rasm/video, audio, 2 ta fayl, GIF", ok and [len(x["media"]) for x in g] == [10, 2, 1, 2, 1]
          and [t for x in g for t in x["matn"] if t] == ["Hammasi shu"] and g[0]["matn"][0] == "Hammasi shu" and g[0]["media"][4].asl == VIDEO)
    v, a, gf = g[0]["media"][4].yuk, g[2]["media"][0].yuk, g[4]["media"][0].yuk
    va = next(x for x in v.attributes if isinstance(x, types.DocumentAttributeVideo))
    belgi("video: o'lchami, uzunligi, muqovasi bilan; audio va GIF o'z turida", (va.w, va.h, va.duration, va.supports_streaming) == (160, 90, 3, True)
          and s.yig(v.thumb) == JPEG and v.nosound_video and not v.force_file and any(isinstance(x, types.DocumentAttributeAudio) and x.duration == 5 for x in a.attributes)
          and any(isinstance(x, types.DocumentAttributeAnimated) for x in gf.attributes))
    x = {q["id"]: q for q in B.xabarlar(b.oq, P[3])["xabarlar"]}
    turlar = [x[i]["kind"] for q in g for i in q["idlar"]]
    belgi("hammasi bazaga o'z turi bilan yoziladi", turlar == ["photo"] * 4 + ["video"] + ["photo"] * 7 + ["audio", "file", "file", "gif"]
          and x[g[3]["idlar"][1]]["info"]["name"] == "2.txt", "%s" % turlar)
    kesh = {i: os.path.basename((await b.fayl(i))[0]) for i in (g[0]["idlar"][4], g[3]["idlar"][0])}
    belgi("video va fayl ham keshga o'tadi, GIF esa yo'q (u Telegram'da boshqa faylga aylanadi)", sorted(os.path.splitext(k)[1] for k in kesh.values()) == [".mp4", ".txt"]
          and not [y for y in os.listdir(os.path.dirname(b._yub_papka())) if y.startswith("%d." % g[4]["idlar"][0])] and vaqtincha(b) == [])
    n = len(s.ketgan)
    b.yubor_fayl(P[3], "Fayllar", None, [fayl(b, b"a", nom="a.txt"), fayl(b, b"b", nom="b.txt")])
    await tugat(b)
    belgi("fayllar albomida izoh oxirgisining ostida turadi (Telegram'dagidek)", s.ketgan[n]["matn"] == ["", "Fayllar"])

    # --- uzilish va cheklovlar
    data = os.urandom(3 * 1024 * 1024)
    s.xatolar = [("SaveFilePart", 2, ConnectionError("uzildi")), ("SaveFilePart", 3, errors.FloodWaitError(request=None, capture=0))]
    b.yubor_fayl(P[4], "", None, [fayl(b, data)])
    ok = await tugat(b)
    belgi("yuklash paytida aloqa uzilsa yoki qisqa kutish so'ralsa, o'sha bo'lakdan davom etadi", ok and not b._yub and not s.xatolar and s.ketgan[-1]["media"][0].asl == data)
    n, s.javobsiz = len(s.ketgan), 1
    b.yubor_fayl(P[4], "bir marta", None, [fayl(b, b"muhim")])
    ok = await tugat(b)
    belgi("yetib borib, javobi yo'qolsa ham ikki marta yuborilmaydi", ok and not b._yub and len(s.ketgan) == n + 1 and b._dum_tekshir and vaqtincha(b) == [])
    n = len(s.ketgan)
    s.xatolar = [("SendMedia", 0, errors.FloodWaitError(request=None, capture=300))]
    ish = b.yubor_fayl(P[4], "", None, [fayl(b, b"keyinroq")])
    await tugat(b)
    x1 = b.yub_royxat()
    b.yub_amal(ish, "qayta")
    await tugat(b)
    belgi("Telegram uzoq kutishni so'rasa — sababi ko'rsatiladi, «Qayta urinish» bilan ketadi", [(i["holat"], i["xato"]) for i in x1] == [("xato", "Telegram 5 daqiqa kutishni so'radi.")]
          and not b._yub and len(s.ketgan) == n + 1, "%s" % x1)
    s.blok.add(P[5])
    ish = b.yubor_fayl(P[5], "", None, [fayl(b, b"salom")])
    await tugat(b)
    x1 = b.yub_royxat()[0]["xato"]
    b.yub_amal(ish, "bekor")
    s.blok.clear()
    belgi("botni bloklagan odam: tushunarli xato va belgi, olib tashlansa fayl ham o'chadi", "bloklagan" in x1 and B.suhbat(b.oq, P[5])["toxtatgan"] and not b._yub and vaqtincha(b) == [])
    n = len(s.ketgan)
    s.xatolar = [("SendMultiMedia", 1, errors.PhotoInvalidDimensionsError(request=None))]
    ish = b.yubor_fayl(P[6], "ikki qism", None, [fayl(b, JPEG + b"%d" % i, "photo", mime="image/jpeg") for i in range(13)])
    await tugat(b)
    x1 = b.yub_royxat()[0]
    b.yub_amal(ish, "qayta")
    await tugat(b)
    belgi("yarmi ketib yarmi qolsa, qayta urinishda faqat qolgani yuboriladi", x1["n"] == 3 and "Fayl qilib yuborish" in x1["xato"] and x1["ketdi"] < x1["jami"]
          and [len(x["media"]) for x in s.ketgan[n:]] == [10, 3] and not b._yub and vaqtincha(b) == [], "%s" % x1)

    # --- bekor qilish, ulanish yangilanishi
    n, s.sekin = len(s.ketgan), 0.25
    i1, i2 = b.yubor_fayl(P[7], "", None, [fayl(b, data)]), b.yubor_fayl(P[7], "", None, [fayl(b, b"ikkinchi")])
    await kutil(lambda: b.yub_royxat()[0]["ketdi"] > 0)
    h, faol = [x["holat"] for x in b.yub_royxat()], b.yub_faol()
    b.yub_amal(i2, "bekor")
    b.yub_amal(i1, "bekor")
    ok = await kutil(lambda: not b._yub and not vaqtincha(b))
    belgi("bekor qilish: ketayotgani ham, navbatdagisi ham to'xtaydi, hech narsa yuborilmaydi", h == ["yuk", "navbat"] and faol == 2 and b.yub_faol() == 0 and ok and len(s.ketgan) == n, "%s" % h)
    ish = b.yubor_fayl(P[7], "", None, [fayl(b, b"kech")])
    await kutil(lambda: b._yub[0]["holat"] == "yub")
    x1 = S.xato_matni(b.yub_amal, ish, "bekor")
    await tugat(b)
    x2 = S.xato_matni(b.yub_amal, ish, "bekor")
    belgi("yuborib bo'lingan faylni bekor qilib bo'lmasligi aytiladi", bool(x1 and x2) and len(s.ketgan) == n + 1 and not b._yub, "%s / %s" % (x1, x2))
    b.yubor_fayl(P[7], "uzilgan edi", None, [fayl(b, data)])
    await kutil(lambda: b._yub[0]["ketdi"] > 0)
    await b._uz()
    h = [x["holat"] for x in b._yub]
    b.client, s.sekin = s, 0.0
    b._yub_yurit()
    ok = await tugat(b)
    belgi("ulanish yangilansa yuborish o'zi davom etadi", h == ["navbat"] and ok and not b._yub and s.ketgan[-1]["matn"] == ["uzilgan edi"] and s.ketgan[-1]["media"][0].asl == data)

    # --- noto'g'ri so'rovlar
    def rad(*a, **k):
        try:
            b.yubor_fayl(*a, **k)
        except (B.Xato, ValueError, TypeError) as e:
            return str(e) or type(e).__name__
        return None
    yaxshi = fayl(b, b"x")
    r = [rad(P[1], "", None, []), rad(P[1], "x" * 1025, None, [yaxshi]), rad(P[1], "", None, [yaxshi] * 31), rad(P[1], "", None, [{"kalit": "..\\..\\qulf", "tur": "file"}]),
         rad(P[1], "", None, [{"kalit": "a" * 32, "tur": "file"}]), rad(P[1], "", None, [dict(yaxshi, tur="photo")]), rad(P[1], "", None, [dict(yaxshi, tur="exe")]),
         rad(P[1], "", None, "abc"), rad(P[1], "", None, [None]), S.xato_matni(b.biriktir_joy, 0), S.xato_matni(b.biriktir_joy, tg.YUB_CHEGARA + 1)]
    b.biriktir_ochir([yaxshi["kalit"], "..\\x", "b" * 32])
    b.holat = "xato"
    r += [rad(P[1], "", None, [yaxshi]), S.xato_matni(b.biriktir_joy, 5)]
    b.holat = "tayyor"
    belgi("noto'g'ri yoki ortiqcha narsa navbatga tushmaydi", all(r) and not b._yub and vaqtincha(b) == [], "%s" % [x[:34] if x else x for x in r])
    s.xatolar = [("SendMedia", 0, errors.FloodWaitError(request=None, capture=900))]
    b.yubor_fayl(P[1], "", None, [fayl(b, b"qolib ketdi")])
    await tugat(b)
    q1 = len(vaqtincha(b))
    os.makedirs(os.path.join(S.PAPKA, "fayl", "77", "yubor"))
    open(os.path.join(S.PAPKA, "fayl", "77", "yubor", "eski"), "w").close()
    tg.Bot(S.PAPKA, 77, (1, "x"))
    b._yub_tashla()
    belgi("ilova yopilganda va keyingi ochilishda yarim qolgan fayllar tozalanadi", q1 == 1 and not os.path.exists(b._yub_papka()) and not os.path.exists(os.path.join(S.PAPKA, "fayl", "77", "yubor")))


# ================================================================ 2. API
async def api_sinovi(b, s):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None, data=None):
            async with (h.post(ASOS + yol, data=data) if data is not None else h.get(ASOS + yol) if body is None else h.post(ASOS + yol, json=body)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)

        data = os.urandom(5 * 1024 * 1024 + 3)
        s1, d1 = await J("/api/biriktir?bot=%d&hajm=%d" % (BOT, len(data)), data=data)
        s2, d2 = await J("/api/yubor_fayl", {"bot": BOT, "peer": P[1], "matn": "API", "fayllar": [{"kalit": d1["kalit"], "tur": "file", "nom": "a.bin", "mime": ""}]})
        ok = await tugat(b)
        s3, d3 = await J("/api/kut?bot=%d&rev=0" % BOT)
        belgi("API: fayl beriladi, yuboriladi va holati oynaga boradi", (s1, s2, s3) == (200, 200, 200) and ok and s.ketgan[-1]["media"][0].asl == data
              and d2["yub"][0]["id"] == d2["ish"] and d2["yub"][0]["nom"] == "a.bin" and d3["yub"] == [])
        u = "/api/biriktir?bot=%d&hajm=" % BOT
        kod = [(await J(u + "10", data=b"kam"))[0], (await J(u + "2", data=b"ko'p narsa"))[0], (await J(u + "0", data=b"x"))[0], (await J(u + str(3 << 30), data=b"x"))[0],
               (await J("/api/yubor_fayl", {"bot": BOT, "peer": P[1], "fayllar": [{"tur": "file"}]}))[0], (await J("/api/yub_amal", {"bot": BOT, "ish": 999, "amal": "qayta"}))[0],
               (await J("/api/biriktir_ochir", {"bot": BOT}))[0]]
        belgi("API: hajmi mos kelmagan va noto'g'ri so'rovlar rad etiladi, qoldiq fayl qolmaydi", kod == [400] * len(kod) and vaqtincha(b) == [], "%s" % kod)
        _, d1 = await J(u + "3", data=b"abc")
        n1 = len(vaqtincha(b))
        await J("/api/biriktir_ochir", {"bot": BOT, "kalitlar": [d1["kalit"]]})
        k = socket.create_connection(("127.0.0.1", S.PORT))
        k.sendall(("POST %s1000 HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nX-Bot-Oyna: 1\r\nContent-Length: 1000\r\n\r\nyarmi" % (u, S.PORT)).encode())
        yarim = await kutil(lambda: len(vaqtincha(b)) == 1)
        k.close()
        belgi("API: yuborish bekor qilinsa yoki yarmida uzilsa, fayl o'chadi", n1 == 1 and yarim and await kutil(lambda: vaqtincha(b) == []))
    async with aiohttp.ClientSession() as h:
        async with h.post(ASOS + u + "3", data=b"abc") as r:
            belgi("API: belgisiz (boshqa saytdan bo'lishi mumkin) fayl qabul qilinmaydi", r.status == 403 and vaqtincha(b) == [])


# ================================================================ 3. sahifa
YORDAM = """
  window.fayl = (data, nom, tur) => new File([data], nom, {type: tur || ''});
  window.rasm = (w, b, rang, nom, tur) => new Promise(r => { const c = document.createElement('canvas'); c.width = w; c.height = b; const x = c.getContext('2d');
    x.fillStyle = rang; x.fillRect(0, 0, w, b); x.fillStyle = 'rgba(255,255,255,.85)'; x.beginPath(); x.arc(w / 2, b / 2, Math.min(w, b) / 4, 0, 7); x.fill();
    c.toBlob(q => r(fayl(q, nom, tur || 'image/png')), tur || 'image/png'); });
  window.b64 = (t, nom, tur) => fayl(Uint8Array.from(atob(t), c => c.charCodeAt(0)), nom, tur);
  window.quy = (fl, matn) => { const d = new DataTransfer(); fl.forEach(f => d.items.add(f)); if (matn) d.setData('text/plain', matn);
    const e = new ClipboardEvent('paste', {clipboardData: d, bubbles: true, cancelable: true}); ($q('.bk .matnq') || $q('#matn') || document.body).dispatchEvent(e); return e.defaultPrevented; };
  window.tan = fl => { const d = new DataTransfer(); fl.forEach(f => d.items.add(f)); const q = $q('#faylq'); q.files = d.files; q.dispatchEvent(new Event('change', {bubbles: true})); };
  window.yubt = () => $h('.bk .tugma').find(b => b.textContent === 'Yuborish');
  window.oynacha = () => $q('.bk') && {sar: $q('.bk h3').textContent, kim: $q('.bk p').textContent, rasm: $h('.bkt').length, chizildi: $h('.bkt canvas, .bkb canvas').length,
    fayl: $h('.bkn').map(e => e.querySelector('b').textContent + ' | ' + e.querySelector('span').textContent), asl: !$q('.bk .katak').hidden, izoh: $q('.bk .matnq').value};
"""


def exif(jpeg, burilish):
    """JPEG ga «telefon shunday burib olgan» belgisini qo'shadi."""
    t = b"Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01" + bytes((0, burilish)) + b"\0\0\0\0\0\0"
    return jpeg[:2] + b"\xff\xe1" + (len(t) + 2).to_bytes(2, "big") + t + jpeg[2:]


async def sahifa_sinovi(b, s, w):
    belgi("sahifa ochildi", await w.bor())
    v = await w.js("const p = quy([await rasm(40, 40, 'red', 'image.png')]); await kut(60); return [p, !!$q('.bk'), !!$q('.xabarcha')]")
    belgi("suhbat tanlanmagan bo'lsa nusxadagi rasm hech qayerga tushmaydi", v == [False, False, False], "%s" % v)
    await w.js("qat('Dilnoza').click(); await kutil(() => $q('#matn')); await kutil(() => $h('.xq').length); yoz($q('#matn'), 'Mana so\\'raganingiz')")

    # --- tugma tizim oynasini ochadi, diskdagi haqiqiy fayllar tanlanadi
    asl = base64.b64decode(await w.js("""const c = document.createElement('canvas'); c.width = 4000; c.height = 3000; const x = c.getContext('2d');
      x.fillStyle = '#d02020'; x.fillRect(0, 0, 2000, 3000); x.fillStyle = '#2040d0'; x.fillRect(2000, 0, 2000, 3000);
      return c.toDataURL('image/jpeg', .9).split(',')[1]"""))
    yol = [os.path.join(S.PAPKA, n) for n in ("Telefon rasmi.jpg", "Narxlar ro'yxati.pdf")]
    for y, d in zip(yol, (exif(asl, 6), b"%PDF-1.4 soxta hujjat")):
        with open(y, "wb") as f:
            f.write(d)
    await w.cdp("Page.setInterceptFileChooserDialog", enabled=True)
    tan = asyncio.ensure_future(w.hodisa("Page.fileChooserOpened"))
    q = await w.js("const r = $q('.yoz .biriktir').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]")
    for t in ("mousePressed", "mouseReleased"):
        await w.cdp("Input.dispatchMouseEvent", type=t, x=q[0], y=q[1], button="left", clickCount=1)
    e = await tan
    if e:
        await w.cdp("DOM.setFileInputFiles", files=yol, backendNodeId=e["backendNodeId"])
    v = await w.js("await kutil(() => $h('.bkt canvas').length === 1); return oynacha()")
    belgi("«Biriktirish» tugmasi fayl tanlash oynasini ochadi, tanlanganlari ko'rib chiqishga chiqadi", bool(e) and e.get("mode") == "selectMultiple" and v == {
        "sar": "2 ta fayl yuborish", "kim": "Kimga: Dilnoza Saidova", "rasm": 1, "chizildi": 1, "fayl": ["Narxlar ro'yxati.pdf | 21 B"], "asl": True, "izoh": "Mana so'raganingiz"}, "%s" % v)
    await w.cdp("Page.setInterceptFileChooserDialog", enabled=False)
    await w.rasm("1_ikkita")
    v = await w.js("""yubt().click(); const ochiq = await kutil(() => !$q('.bk')); await kutil(() => $h('.xq').length && $q('.xq:last-child .fayl'));
      await kutil(() => $h('.rasmq img').length && $h('.rasmq img').every(i => i.complete && i.naturalWidth)); const im = $q('.rasmq img');
      await kutil(() => !localStorage.getItem('qoralama:1000000001')); const box = $q('#xabarlar'); return {ochiq, matn: $q('#matn').value, qor: localStorage.getItem('qoralama:1000000001'), o: [im.naturalWidth, im.naturalHeight], past: box.scrollHeight - box.scrollTop - box.clientHeight < 5,
        izoh: $h('.pufak.chiq .matn').pop().textContent, fokus: document.activeElement.id}""")
    g = s.ketgan[-2:]
    belgi("yuborilgach oynacha yopiladi, yozish maydoni bo'shaydi, xabarlar suhbatda ko'rinadi", v == {"ochiq": True, "matn": "", "qor": None, "o": [1920, 2560], "past": True,
          "izoh": "Mana so'raganingiz", "fokus": "matn"} and [x["peer"] for x in g] == [P[1]] * 2 and g[1]["media"][0].asl == b"%PDF-1.4 soxta hujjat", "%s" % v)
    r = g[0]["media"][0].asl
    v = await w.js("""const im = await createImageBitmap(b64('%s', 'a.jpg', 'image/jpeg')); const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
      const x = c.getContext('2d'); x.drawImage(im, 0, 0); const n = (a, b) => [...x.getImageData(a, b, 1, 1).data].slice(0, 3).map(q => Math.round(q / 40)); return [im.width, im.height, n(960, 300), n(960, 2200)]""" % base64.b64encode(r).decode())
    belgi("katta rasm 2560 gacha kichrayadi, to'g'ri turadi, ichidagi yashirin ma'lumot (EXIF) ketmaydi", v == [1920, 2560, [5, 1, 1], [1, 2, 5]] and b"Exif" not in r and len(r) < len(asl), "%s, %d KB" % (v, len(r) // 1024))

    # --- nusxadan qo'yish
    v = await w.js("""const a = [quy([await rasm(300, 200, '#0a7', 'image.png')], 'A1\\tB1'), !!$q('.bk')];
      a.push(quy([await rasm(300, 200, '#0a7', 'image.png')])); await kutil(() => $h('.bkt canvas').length === 1); a.push(oynacha().sar, /^rasm_\\d{4}-\\d\\d-\\d\\d_\\d\\d-\\d\\d-\\d\\d\\.png$/.test($q('.bkt').title));
      a.push(quy([await rasm(200, 300, '#07a', 'image.png')])); await kutil(() => $h('.bkt canvas').length === 2); a.push(oynacha().sar); return a""")
    belgi("Ctrl+V: rasm oynachaga tushadi, yana qo'yilsa qo'shiladi; Excel nusxasi esa matn bo'lib qoladi", v == [False, False, True, "Rasm yuborish", True, True, "2 ta rasm yuborish"], "%s" % v)
    v = await w.js("""$h('.bko')[0].click(); await kut(40); const a = [oynacha().sar, document.activeElement === $q('.bk .matnq')]; yoz($q('.bk .matnq'), 'yarim izoh'); tug($q('.bk .matnq'), 'Escape'); await kut(40);
      a.push(!$q('.bk'), $q('#matn').value); await kut(500); a.push(JSON.parse(localStorage.getItem('qoralama:1000000001'))[%d].t); yoz($q('#matn'), ''); return a""" % P[1])
    belgi("bittasi olib tashlanadi; Esc bosilsa yuborilmaydi va yozilgan izoh yozish maydoniga qaytadi", v == ["Rasm yuborish", True, True, "yarim izoh", "yarim izoh"] and len(s.ketgan) == 2, "%s" % v)

    # --- video, audio, GIF, ochilmaydigan rasm, zararli nom
    v64, a64 = base64.b64encode(VIDEO).decode(), base64.b64encode(AUDIO).decode()
    v = await w.js("""tan([b64('%s', 'Lavha.mp4', 'video/mp4'), b64('%s', 'Ovoz.mp3', 'audio/mpeg'), fayl('buzuq', 'buzuq.png', 'image/png'), fayl('x', '<img src=x onerror=window.XSS=1>.txt', 'text/plain'),
      await rasm(3000, 100, '#333', "cho'ziq.png")]); await kutil(() => $h('.bkn').length === 4 && $q('.bkd') && $q('.bkd').textContent === '0:03' && $h('.bkn').some(e => e.textContent.includes('0:05')), 15000);
      return Object.assign(oynacha(), {d: $h('.bkd').map(e => e.textContent)})""" % (v64, a64))
    belgi("video va audio uzunligi bilan ko'rinadi; ochilmaydigan yoki juda cho'ziq rasm oddiy fayl bo'lib boradi", isinstance(v, dict) and v.get("d") == ["0:03"] and v["rasm"] == 1
          and v["fayl"][:3] == ["Ovoz.mp3 | 5 KB · 0:05", "buzuq.png | 5 B · oddiy fayl bo'lib boradi", "<img src=x onerror=window.XSS=1>.txt | 1 B"] and "cho'ziq.png" in v["fayl"][3], "%s" % v)
    await w.rasm("2_aralash")
    n = len(s.ketgan)
    await w.js("tug($q('.bk .matnq'), 'Enter'); await kutil(() => !$q('.bk'), 15000); await kutil(() => $h('.fayl b').some(e => e.textContent.startsWith('img src')), 15000)")
    await tugat(b)
    g = s.ketgan[n:]
    vy = g[0]["media"][0].yuk
    va = next(x for x in vy.attributes if isinstance(x, types.DocumentAttributeVideo))
    belgi("Enter bilan yuboriladi: video o'lchami va muqovasi bilan, qolganlari o'z guruhida", [len(x["media"]) for x in g] == [1, 1, 3] and (va.w, va.h, va.duration) == (160, 90, 3)
          and s.yig(vy.thumb)[:3] == b"\xff\xd8\xff" and g[0]["media"][0].asl == VIDEO and g[1]["media"][0].asl == AUDIO
          and g[2]["media"][1].yuk.attributes[0].file_name == "img src=x onerror=window.XSS=1.txt", "%s" % [len(x["media"]) for x in g])
    n = len(s.ketgan)
    v = await w.js("""const f = await rasm(900, 700, '#a40', 'chek.png'); window.asl = await f.arrayBuffer(); tan([f]); await kutil(() => $q('.bkt canvas')); $q('.bk .katak input').click(); await kut(50);
      const a = oynacha(); yubt().click(); await kutil(() => !$q('.bk')); await kutil(() => $h('.fayl b').some(e => e.textContent === 'chek.png')); return [a.sar, a.rasm, a.fayl.length, a.chizildi, asl.byteLength]""")
    m = s.ketgan[n]["media"][0]
    belgi("«Fayl qilib yuborish»: rasm siqilmay, asl holicha boradi", v[:4] == ["Fayl yuborish", 0, 1, 1] and len(m.asl) == v[4] and m.asl[:4] == b"\x89PNG" and m.yuk.force_file, "%s" % v)

    # --- sudrab tashlash (haqiqiy hodisalar bilan)
    m = await w.js("const r = $q('#xabarlar').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]")
    sur = {"items": [], "files": [yol[1]], "dragOperationsMask": 1}
    for t in ("dragEnter", "dragOver"):
        await w.cdp("Input.dispatchDragEvent", type=t, x=m[0], y=m[1], data=sur)
    v1 = await w.js("await kut(60); return $q('.tashla') && $q('.tashla').textContent")
    await w.rasm("3_sudrash")
    await w.cdp("Input.dispatchDragEvent", type="drop", x=m[0], y=m[1], data=sur)
    v2 = await w.js("await kutil(() => $q('.bk')); const a = [oynacha() && oynacha().fayl[0], !!$q('.tashla'), location.pathname]; if ($q('.bk')) tug($q('.bk .matnq'), 'Escape'); return a")
    belgi("sudrab tashlash: joyi ko'rsatiladi, fayl oynachaga tushadi, sahifa almashib ketmaydi", v1 and "Fayllarni shu yerga tashlang" in v1 and "Dilnoza Saidova" in v1
          and v2 == ["Narxlar ro'yxati.pdf | 21 B", False, "/"], "%s %s" % (v1, v2))
    sur["files"] = [S.PAPKA]
    for t in ("dragEnter", "dragOver", "drop"):
        await w.cdp("Input.dispatchDragEvent", type=t, x=m[0], y=m[1], data=sur)
    v = await w.js("await kutil(() => $q('.xabarcha')); return [($q('.xabarcha') || {}).textContent, !!$q('.bk'), !!$q('.tashla')]")
    belgi("papka tashlansa — nega bo'lmasligi aytiladi", v == ["Papkani yuborib bo'lmaydi — avval uni arxivlang (zip).", False, False], "%s" % v)

    # --- chegaralar
    v = await w.js("""tan([fayl('', "bo'sh.txt")]); await kut(40); const a = [$q('.xabarcha').textContent, !!$q('.bk')];
      tan([...Array(33)].map((_, i) => fayl('x' + i, i + '.txt'))); await kut(60); a.push($q('.xabarcha').textContent, $h('.bkn').length);
      yoz($q('.bk .matnq'), 'x'.repeat(1025)); a.push($q('.bksoni').textContent, yubt().disabled); tug($q('.bk .matnq'), 'Enter'); await kut(60); a.push(!!$q('.bk')); yoz($q('.bk .matnq'), 'x'.repeat(1024)); a.push(yubt().disabled);
      yoz($q('.bk .matnq'), ''); tug($q('.bk .matnq'), 'Escape'); return a""")
    belgi("chegaralar: bo'sh fayl, 30 tadan ortiq fayl, 1024 belgidan uzun izoh", v == ["Qo'shilmadi: «bo'sh.txt» bo'sh.", False, "Qo'shilmadi: bir yo'la 30 tadan ortiq fayl yuborib bo'lmaydi.", 30, "1\u00a0025 / 1\u00a0024", True, True, False], "%s" % v)

    # --- yuborilish chizig'i, bekor qilish, xato va qayta urinish, javob berish
    n, s.sekin = len(s.ketgan), 0.3
    v = await w.js("""$q('#matn').value = ''; tan([fayl(new Uint8Array(6 * 1048576), 'Katta arxiv.zip', 'application/zip')]); await kut(40); yubt().click();
      await kutil(() => $q('.yukh') && /%/.test($q('.yukh').textContent) && !$q('.yukh').textContent.startsWith('0%')); return [$q('.yuk b').textContent, $q('.yukh').textContent, parseFloat($q('.yukc i').style.width) > 0]""")
    await w.rasm("4_ketmoqda")
    v2 = await w.js("""qat('Jasur').click(); await kutil(() => $h('.xq').length); await kut(80); const a = [$h('.yuk').length]; qat('Dilnoza').click(); await kutil(() => $h('.yuk').length === 1); a.push($h('.yuk').length);
      $q('.yuk .ikon').click(); await kutil(() => !$q('.yuk')); a.push($h('.yuk').length); return a""")
    ok = await kutil(lambda: not b._yub and not vaqtincha(b))
    belgi("yuborilish foizi shu suhbatda ko'rinadi, «Bekor qilish» to'xtatadi", isinstance(v, list) and v[0] == "Katta arxiv.zip" and v[2] and v2 == [0, 1, 0] and ok and len(s.ketgan) == n, "%s %s" % (v, v2))
    v = await w.js("""const asl = window.fetch; window.fetch = async (u, o) => { const r = await asl(u, o); if (String(u).includes('yubor_fayl')) { window.__qabul = true; await kut(250); } return r; };
      tan([fayl(new Uint8Array(3 * 1048576), 'fikridan qaytdi.zip')]); await kut(40); yubt().click(); await kutil(() => window.__qabul); await kut(30); tug($q('.bk .matnq'), 'Escape');
      const a = [!!$q('.bk')]; await kut(600); window.fetch = asl; await kutil(() => !$q('.yuk')); a.push(!!$q('.yuk')); return a""")
    ok = await kutil(lambda: not b._yub and not vaqtincha(b))
    belgi("oxirgi lahzada (ichki qism qabul qilib bo'lganda) bekor qilinsa ham yuborilmaydi", v == [False, False] and ok and len(s.ketgan) == n, "%s" % v)
    s.sekin = 0.0
    s.xatolar = [("SendMedia", 0, errors.FloodWaitError(request=None, capture=200))]
    oxiri = b.baza.max_id()
    s.keyingi = oxiri + 1
    await b._h_yangi(kelgan(oxiri + 1, 1, "chekni yuboring"))
    v = await w.js("""await kutil(() => $h('.pufak.kir').some(e => e.textContent.includes('chekni yuboring'))); ong($h('.pufak.kir').pop()); await kut(40); band('Javob berish').click(); await kut(40);
      tan([await rasm(320, 240, '#555', 'chek.png')]); await kutil(() => $q('.bkt canvas')); const a = [$q('.bk p').textContent]; yubt().click(); await kutil(() => $q('.yuk.xato')); a.push($q('.yuk b').textContent, $q('.yukh').textContent, $q('#javobq').hidden); return a""")
    await w.rasm("5_xato")
    v2 = await w.js("$h('.yuk .tugma')[0].click(); await kutil(() => !$q('.yuk')); await kutil(() => $h('.pufak.chiq').pop().querySelector('.javob')); await kut(450); const q = JSON.parse(localStorage.getItem('qoralama:1000000001') || '{}')[%d]; return [$h('.yuk').length, $h('.pufak.chiq').pop().querySelector('.javob span').textContent, !!(q && q.j)]" % P[1])
    belgi("yuborilmasa sababi va «Qayta urinish» chiqadi; javob qaysi xabarga ekani saqlanadi, qoralamada esa qolib ketmaydi", v == ["Kimga: Dilnoza Saidova · xabariga javob qilib", "Rasm", "Telegram 3 daqiqa kutishni so'radi.", True]
          and v2 == [0, "chekni yuboring", False] and s.ketgan[-1]["javob"] == oxiri + 1, "%s %s" % (v, v2))
    s.xatolar, s.sekin = [("SendMedia", 0, errors.FloodWaitError(request=None, capture=200))], 0.15
    v = await w.js("""tan([fayl(new Uint8Array(900000), 'kech.zip')]); await kut(40); yubt().click(); await kutil(() => !$q('.bk')); qat('Jasur').click();
      await kutil(() => $q('.xabarcha') && $q('.xabarcha').textContent.includes('yuborilmadi')); return [$q('.xabarcha').textContent, $h('.yuk').length]""")
    belgi("boshqa suhbatda turganda yuborilmay qolsa ham xabar beriladi", v == ["Dilnoza Saidova: fayl yuborilmadi. Telegram 3 daqiqa kutishni so'radi.", 0], "%s" % v)
    s.sekin = 0.0
    b.yub_amal(b._yub[0]["id"], "bekor")

    n = len(s.ketgan)
    v = await w.js("""qat('Dilnoza').click(); await kutil(() => $h('.pufak.kir').some(e => e.textContent.includes('chekni yuboring'))); yoz($q('#matn'), 'izohim');
      ong($h('.pufak.kir').pop()); await kut(40); band('Javob berish').click(); await kut(40); tan([fayl('a', 'a.txt')]); await kut(40);
      qat('Jasur').click(); await kutil(() => $q('#sbosh').textContent.includes('Jasur')); await kutil(() => $h('.xq').length); const a = [oynacha().kim];
      tug($q('.bk .matnq'), 'Escape'); await kut(500); const q = JSON.parse(localStorage.getItem('qoralama:1000000001')); a.push($q('#matn').value, q[%d].t, !!q[%d].j);
      tan([fayl('b', 'b.txt')]); await kut(40); qat('Dilnoza').click(); await kutil(() => $q('#sbosh').textContent.includes('Dilnoza')); await kutil(() => !$q('#javobq').hidden);
      yubt().click(); await kutil(() => !$q('.bk')); await kut(80); a.push($q('#matn').value, $q('#javobq').hidden); yoz($q('#matn'), ''); $q('#javobq .ikon').click(); return a""" % (P[1], P[1]))
    ok = await tugat(b)
    belgi("oynacha ochiq turganda boshqa suhbat ochilsa ham fayl, izoh va javob o'z suhbatida qoladi", v == ["Kimga: Dilnoza Saidova · xabariga javob qilib", "", "izohim", True, "izohim", False]
          and ok and [(x["peer"], x["matn"], x["javob"]) for x in s.ketgan[n:]] == [(P[2], [""], None)], "%s" % v)

    # --- ulanmagan bot, tor oyna
    b.holat = "ulanmoqda"
    b._bildir(None)
    v = await w.js("await kutil(() => $q('.yozyoq')); const p = quy([await rasm(40, 40, 'red', 'image.png')]); await kut(60); return [p, !!$q('.bk'), $q('.xabarcha').textContent, !!$q('.biriktir')]")
    b.holat = "tayyor"
    b._bildir(None)
    belgi("bot ulanmagan bo'lsa fayl biriktirilmaydi, sababi aytiladi", v == [True, False, "Bu suhbatga hozir yozib bo'lmaydi.", False], "%s" % v)
    await w.cdp("Emulation.setDeviceMetricsOverride", width=620, height=560, deviceScaleFactor=1, mobile=False)
    v = await w.js("""await kutil(() => $q('#matn')); tan([await rasm(900, 700, '#a40', '1.png'), await rasm(700, 900, '#04a', '2.png'), ...[...Array(9)].map((_, i) => fayl('x' + i, 'juda uzun nomli hujjat, sig\\'maydigan ' + i + '.docx'))]);
      await kutil(() => $h('.bkt canvas').length === 2); await kut(80); const r = $q('.bk').getBoundingClientRect(), y = yubt().getBoundingClientRect(); return [r.top >= 0 && r.bottom <= innerHeight, y.bottom <= r.bottom, $q('.bkich').scrollHeight > $q('.bkich').clientHeight, document.documentElement.scrollWidth <= innerWidth]""")
    await w.rasm("6_tor")
    await w.js("tug($q('.bk .matnq'), 'Escape')")
    belgi("past va tor oynada ham sig'adi, tugmalar ko'rinib turadi", v == [True] * 4, "%s" % v)


class Sahifa(S.Sahifa):
    def __init__(self):
        super().__init__()
        self.kutilgan = {}

    async def _tingla(self):
        async for m in self.ws:
            d = json.loads(m.data)
            if d.get("id") in self.kut:
                self.kut.pop(d["id"]).set_result(d)
            elif d.get("method") in self.kutilgan and not self.kutilgan[d["method"]].done():
                self.kutilgan[d["method"]].set_result(d["params"])

    async def hodisa(self, nom, s=8):
        f = self.kutilgan[nom] = asyncio.get_running_loop().create_future()
        try:
            return await asyncio.wait_for(f, s)
        except asyncio.TimeoutError:
            return None


async def main():
    os.makedirs(S.PAPKA)
    b = tg.Bot(S.PAPKA, BOT, (1, "x"))
    b._baza_och()
    S.tarix(b.baza)
    b.men = {"id": BOT, "ism": "Sinov boti", "username": "sinov_bot"}
    b.baza.oqil_asos_qoy(b.baza.max_id())
    b.baza.meta_yoz(yuqori=b.baza.max_id(), boshlangan=1)
    b.baza.c.commit()
    b.yuqori = b.baza.max_id()
    s = Telegram()
    b.client, b.holat = s, "tayyor"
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
        await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=YORDAM)
        try:
            await sahifa_sinovi(b, s, w)
            v = await w.js("return {xato: window.__xato, xss: window.XSS === undefined, obyekt: document.body.innerText.includes('[object ')}")
            belgi("skript va CSP xatosi yo'q, zararli fayl nomi kod bo'lib ishlamagan", v == {"xato": [], "xss": True, "obyekt": False} and not w.buyruq_xato, "%s %s" % (v, w.buyruq_xato))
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
