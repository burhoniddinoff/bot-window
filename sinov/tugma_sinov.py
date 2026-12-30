# -*- coding: utf-8 -*-
"""Klaviatura: Esc, Ctrl va Alt tugmalari, yozilayotgan matnni bezash (qalin, qiya, havola…) — ichki qism, API va sahifa (ko'rinmas Edge).
Sahifaga haqiqiy klaviatura bosishlari yuboriladi (skript hodisasi emas). SOXTA Telegram bilan ishlaydi: tarmoqqa chiqmaydi,
hech kimga xabar bormaydi, almashish buferiga tegmaydi.
Ishlatish: python tugma_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|maydon|yuborish|suhbatlar|tugma]"""
import asyncio
import json
import sys

import aiohttp
from telethon import errors, types

import fayl_sinov as F                                         # soxta Telegram (fayllari bilan) va sahifa yordamchilari
from belgi_sinov import P, belgi, xato_matni, yangilar
import belgi_sinov as S

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "maydon", "yuborish", "suhbatlar", "tugma")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 8981 + _N, 9357 + _N


class Telegram(F.Telegram):
    """Matn bezagini ham yodda saqlaydi va haqiqiysidek javobida qaytaradi."""

    def __init__(self):
        super().__init__()
        self.bezaklar, self.kechik = [], 0.0

    async def send_message(self, ip, matn, **k):
        await asyncio.sleep(self.kechik)
        self.bezaklar.append(k.get("formatting_entities"))
        return await super().send_message(ip, matn, **k)

    async def __call__(self, req):
        r = await super().__call__(req)
        q = {"SendMediaRequest": lambda: [req.entities], "SendMultiMediaRequest": lambda: [x.entities for x in req.multi_media]}.get(type(req).__name__)
        if q:
            self.bezaklar.append(q())
            for u, e in zip([u for u in r.updates if isinstance(u, types.UpdateNewMessage)], q()):
                u.message.entities = e
        return r


def qisqa(bz):
    return [(type(e).__name__[13:], e.offset, e.length) + ((e.url,) if hasattr(e, "url") else ()) for e in bz or []]


# ================================================================ 1. ichki qism va API
async def ichki_sinov(b, s):
    t, bz = tg._bezakli("  Salom 😀 qalin  \n", [["b", 2, 5], ["i", 11, 20], ["h", 0, 4, "https://a.uz/"], ["u", 0, 2], ["s", 90, 5]])
    belgi("chetidagi bo'sh joylar olinadi, bezak o'z so'zida qoladi (emoji ham to'g'ri hisoblanadi)", t == "Salom 😀 qalin"
          and qisqa(bz) == [("Bold", 0, 5), ("Italic", 9, 5), ("TextUrl", 0, 2, "https://a.uz/")], "%r %s" % (t, qisqa(bz)))
    yomon = ([["zz", 0, 1]], [["h", 0, 3, "javascript:alert(1)"]], [["h", 0, 3]], [["h", 0, 3, "https://a.uz/ b"]], ["x"], [["b"]], [["b", None, 1]], [5], [["b", 0, 1]] * 101)
    x = [xato_matni(tg._bezakli, "abc", y) for y in yomon]
    belgi("noto'g'ri bezak va xavfli havola qabul qilinmaydi", all(x), "%s" % x)
    hamma = [["b", 0, 1], ["i", 1, 1], ["u", 2, 1], ["s", 3, 1], ["c", 4, 1], ["y", 5, 1], ["q", 6, 1], ["h", 7, 1, "tg://resolve?domain=a"]]
    await b.yubor(P[1], "  Narxi 5 000 so'm", None, [["b", 8, 5]])
    r1, e1 = s.yuborildi[-1], qisqa(s.bezaklar[-1])
    await b.yubor(P[1], "abcdefgh", None, hamma)
    e2, x2 = qisqa(s.bezaklar[-1]), B.xabarlar(b.oq, P[1])["xabarlar"][-2:]
    await b.yubor(P[1], "oddiy")
    ent = [json.loads(x["ent"]) if isinstance(x["ent"], str) else x["ent"] for x in x2]
    belgi("matn bezagi bilan ketadi va yozishmada ham shunday saqlanadi", r1[1] == "Narxi 5 000 so'm" and e1 == [("Bold", 6, 5)] and s.bezaklar[-1] is None
          and [e[0] for e in e2] == ["Bold", "Italic", "Underline", "Strike", "Code", "Spoiler", "Blockquote", "TextUrl"] and ent == [[["b", 6, 5]], hamma], "%s %s" % (e1, ent))

    rasm = lambda n: F.fayl(b, F.JPEG, "photo", "%d.png" % n, "image/jpeg", w=1280, h=960)  # noqa: E731
    b.yubor_fayl(P[2], " Mana rasm", None, [rasm(1)], [["b", 1, 4]])
    a = await F.tugat(b)
    e1 = [qisqa(x) for x in s.bezaklar[-1]]
    s.xatolar = [("SendMultiMedia", 0, ConnectionError("uzildi"))]                        # birinchi urinish yiqiladi, ikkinchisi o'tadi
    b.yubor_fayl(P[2], "albom", None, [rasm(2), rasm(3), rasm(4)], [["i", 0, 5]])
    a = a and await F.tugat(b)
    e2 = [qisqa(x) for x in s.bezaklar[-1]]
    b.yubor_fayl(P[2], "hujjat", None, [F.fayl(b, b"bir"), F.fayl(b, b"ikki")], [["u", 0, 6]])
    a = a and await F.tugat(b)
    e3 = [qisqa(x) for x in s.bezaklar[-1]]
    belgi("rasm va fayl izohi ham bezagi bilan ketadi: albomda faqat izohli xabarda, qayta urinishda ham", a and not s.xatolar and e1 == [[("Bold", 0, 4)]]
          and e2 == [[("Italic", 0, 5)], [], []] and e3 == [[], [("Underline", 0, 6)]], "%s %s %s" % (e1, e2, e3))


async def api_sinovi(b, s):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body):
            async with h.post("http://127.0.0.1:%d%s" % (S.PORT, yol), json=body) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)

        k1, _ = await J("/api/yubor", {"bot": BOT, "peer": P[3], "matn": "havola bor", "bezak": [["h", 0, 6, "https://example.com/"]]})
        e = qisqa(s.bezaklar[-1])
        n = len(s.yuborildi)
        k2, d2 = await J("/api/yubor", {"bot": BOT, "peer": P[3], "matn": "yomon", "bezak": [["h", 0, 5, "file:///c:/"]]})
        k3, d3 = await J("/api/yubor_fayl", {"bot": BOT, "peer": P[3], "matn": "yomon", "bezak": [["?", 0, 5]], "fayllar": []})
        belgi("API: bezakli xabar; noto'g'risi 400 bilan qaytadi, hech narsa ketmaydi", k1 == 200 and e == [("TextUrl", 0, 6, "https://example.com/")]
              and k2 == k3 == 400 and len(s.yuborildi) == n, "%s %s %s %s" % (k1, e, d2, d3))


# ================================================================ 2. haqiqiy klaviatura
VK = {"Enter": 13, "Escape": 27, "Tab": 9, "Backspace": 8, "Delete": 46, "ArrowLeft": 37, "ArrowUp": 38, "ArrowRight": 39, "ArrowDown": 40, "Home": 36, "End": 35,
      "PageUp": 33, "PageDown": 34, "F1": 112}
BELGI = {"Space": (" ", " ", 32), "Period": (".", ">", 190), "Comma": (",", "<", 188), "Slash": ("/", "?", 191), "Backslash": ("\\", "|", 220), "Equal": ("=", "+", 187),
         "Minus": ("-", "_", 189), "NumpadAdd": ("+", "+", 107), "NumpadSubtract": ("-", "-", 109), "Numpad0": ("0", "0", 96), "Quote": ("'", '"', 222)}
RU = dict(zip("qwertyuiopasdfghjklzxcvbnm", "йцукенгшщзфывапролдячсмить"))


class Sahifa(F.Sahifa):
    manzil = "--app=data:text/html,"                                           # yorliqsiz oyna: brauzer Ctrl+Tab, Ctrl+W kabilarni o'ziga olmaydi (ilovadagidek)

    async def tugma(self, kod, key, vk, mod=0, matn=""):
        k = {"modifiers": mod, "key": key, "code": kod, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk}
        await self.cdp("Input.dispatchKeyEvent", type="keyDown" if matn else "rawKeyDown", **dict(k, **({"text": matn, "unmodifiedText": matn} if matn else {})))
        await self.cdp("Input.dispatchKeyEvent", type="keyUp", **k)

    async def bos(self, *q, ru=False):
        """'Ctrl+Shift+KeyX', 'ArrowDown*3' — tugmalarni ketma-ket bosadi. ru — klaviatura kirillda turibdi."""
        for t in q:
            t, _, n = t.partition("*")
            *m, kod = t.split("+")
            mod = sum({"Alt": 1, "Ctrl": 2, "Shift": 8}[x] for x in m)
            if kod in VK:
                key, vk, matn = kod, VK[kod], "\r" if kod == "Enter" and not mod & 3 else ""
            elif kod in BELGI:
                a, k2, vk = BELGI[kod]
                key = matn = k2 if mod & 8 else a
            else:
                h = kod[-1].lower()                                          # KeyX, Digit5
                key = RU.get(h, h) if ru else h
                key = matn = key.upper() if mod & 8 else key
                vk = ord(kod[-1])
            for _ in range(int(n or 1)):
                await self.tugma(kod, key, vk, mod, "" if mod & 3 else matn)

    async def ter(self, matn):
        """Matnni harfma-harf teradi."""
        bel = {v[0]: k for k, v in reversed(list(BELGI.items()))}
        for x in matn:
            if x in bel or x == "?":
                await self.bos("Shift+Slash" if x == "?" else bel[x])
            elif x.isascii() and x.isalnum():
                await self.bos(("Shift+" if x.isupper() else "") + ("Digit" if x.isdigit() else "Key") + x.upper())
            elif x.lower() in RU.values():
                await self.bos(("Shift+" if x.isupper() else "") + "Key" + next(k for k, v in RU.items() if v == x.lower()).upper(), ru=True)
            else:
                await self.tugma("", x, 0, 0, x)

    async def yur(self, *q):
        """'=matn' — teriladi, qolgani — tugma."""
        for t in q:
            await (self.ter(t[1:]) if t[0] == "=" else self.bos(t))


YORDAM = """
  window.mat = el => { const m = el || $q('#matn'); return m ? m.value + ' ⟦' + m.bezak.map(x => x.join(' ')).join(', ') + '⟧' : null; };
  window.och = async nom => { qat(nom).click(); await kutil(() => $q('#sbosh') && $q('#sbosh').textContent.includes(nom) && $h('.xq').length); };
  window.kim = () => { const q = $q('#sbosh'); return q ? $q('#royxat .qator.tanlangan .qism').textContent.split(' ')[0] : null; };
  window.fok = () => { const e = document.activeElement; return e === document.body ? 'body' : e.id || (e.classList.contains('qator') ? 'qator:' + e.querySelector('.qism').textContent.split(' ')[0] : e.closest('#izla') ? 'izla' : e.className || e.tagName); };
  window.qoyish = (tur, matn, html) => { const d = new DataTransfer(); d.setData('text/plain', matn); if (html) d.setData('text/html', html);
    return !$q('#matn').dispatchEvent(new InputEvent('beforeinput', {inputType: tur, dataTransfer: d, bubbles: true, cancelable: true})); };
  window.xabarcha = () => ($q('.xabarcha') || {textContent: ''}).textContent;
"""


# ---------------------------------------------------------------- yozish maydoni
SENARIY = [
    ("oddiy matn va yangi qator (Shift+Enter)", ["=salom dunyo", "Shift+Enter", "=ikkinchi"], "salom dunyo\nikkinchi ⟦⟧"),
    ("Ctrl+B belgilangan so'zni qalin qiladi", ["=salom dunyo", "Ctrl+Shift+ArrowLeft", "Ctrl+KeyB"], "salom dunyo ⟦b 6 5⟧"),
    ("yana Ctrl+B — oddiyga qaytadi", ["=salom", "Ctrl+KeyA", "Ctrl+KeyB", "Ctrl+KeyB"], "salom ⟦⟧"),
    ("qisman qalin bo'lsa — hammasi qalin bo'ladi", ["=abcd", "Home", "Shift+ArrowRight*2", "Ctrl+KeyB", "Ctrl+KeyA", "Ctrl+KeyB"], "abcd ⟦b 0 4⟧"),
    ("belgilamasdan Ctrl+B: keyin yozilgani qalin, yana bosilsa oddiy", ["=a ", "Ctrl+KeyB", "=bc", "Ctrl+KeyB", "= d"], "a bc d ⟦b 2 2⟧"),
    ("belgilamasdan yoqib, boshqa joyga o'tilsa bekor bo'ladi", ["=ab", "Ctrl+KeyB", "ArrowLeft", "=c"], "acb ⟦⟧"),
    ("qalin so'z davomi ham qalin, bo'sh joydan keyingisi oddiy", ["=ab", "Ctrl+KeyA", "Ctrl+KeyB", "ArrowRight", "=c de"], "abc de ⟦b 0 3⟧"),
    ("qalin so'zdan keyingi nuqta va vergul oddiy", ["=ab", "Ctrl+KeyA", "Ctrl+KeyB", "End", "=, cd"], "ab, cd ⟦b 0 2⟧"),
    ("qalin so'z oldiga yozilgani oddiy", ["=ab", "Ctrl+KeyA", "Ctrl+KeyB", "Home", "=x"], "xab ⟦b 1 2⟧"),
    ("qalin so'z ichiga yozilgani qalin, bo'sh joy ham", ["=ab", "Ctrl+KeyA", "Ctrl+KeyB", "Home", "ArrowRight", "=x y"], "ax yb ⟦b 0 5⟧"),
    ("ikki bezak ustma-ust", ["=abcdef", "Home", "Shift+ArrowRight*4", "Ctrl+KeyB", "Home", "ArrowRight*2", "Shift+ArrowRight*4", "Ctrl+KeyI"], "abcdef ⟦b 0 4, i 2 4⟧"),
    ("Ctrl+U, Ctrl+Shift+X, Ctrl+Shift+P birga", ["=abc", "Ctrl+KeyA", "Ctrl+KeyU", "Ctrl+Shift+KeyX", "Ctrl+Shift+KeyP"], "abc ⟦y 0 3, u 0 3, s 0 3⟧"),
    ("Ctrl+Shift+M — kod: boshqa bezaklar o'rnini oladi", ["=abc", "Ctrl+KeyA", "Ctrl+KeyB", "Ctrl+KeyI", "Ctrl+Shift+KeyM"], "abc ⟦c 0 3⟧"),
    ("kod ustidan Ctrl+B — kod bekor bo'ladi", ["=abc", "Ctrl+KeyA", "Ctrl+Shift+KeyM", "Ctrl+KeyB"], "abc ⟦b 0 3⟧"),
    ("Ctrl+Shift+. — iqtibos butun qatorga, belgilamasdan ham", ["=bir", "Shift+Enter", "=ikki", "Ctrl+Shift+Period"], "bir\nikki ⟦q 4 4⟧"),
    ("iqtibosdan keyingi qator oddiy", ["=bir", "Ctrl+Shift+Period", "= va", "Shift+Enter", "=ikki"], "bir va\nikki ⟦q 0 6⟧"),
    ("iqtibos ichida qalin so'z", ["=bir ikki", "Ctrl+Shift+Period", "Ctrl+Shift+ArrowLeft", "Ctrl+KeyB"], "bir ikki ⟦q 0 8, b 4 4⟧"),
    ("Ctrl+Shift+N hamma bezagini oladi", ["=abc", "Ctrl+KeyA", "Ctrl+KeyB", "Ctrl+KeyI", "Ctrl+Shift+KeyP", "Ctrl+Shift+KeyN"], "abc ⟦⟧"),
    ("chetidagi bo'sh joylar bezalmaydi", ["= ab ", "Ctrl+KeyA", "Ctrl+KeyB"], " ab  ⟦b 1 2⟧"),
    ("faqat bo'sh joy belgilansa hech narsa o'zgarmaydi", ["=a  b", "ArrowLeft", "Shift+ArrowLeft*2", "Ctrl+KeyB"], "a  b ⟦⟧"),
    ("qalin so'z o'rtasidan yangi qator", ["=abcd", "Ctrl+KeyA", "Ctrl+KeyB", "Home", "ArrowRight*2", "Shift+Enter", "=x"], "ab\nxcd ⟦b 0 6⟧"),
    ("belgilangan bo'lak ustiga yozilsa bezagi qoladi", ["=abcd", "Ctrl+KeyA", "Ctrl+KeyB", "Home", "Shift+ArrowRight*2", "=x"], "xcd ⟦b 0 3⟧"),
    ("Backspace qalin so'zgacha o'chiradi", ["=ab", "Ctrl+KeyA", "Ctrl+KeyB", "End", "= cd", "Backspace*3", "=e"], "abe ⟦b 0 3⟧"),
    ("hammasi o'chirilgach yangi matn oddiy", ["=ab", "Ctrl+KeyA", "Ctrl+KeyB", "End", "Backspace*2", "=cd"], "cd ⟦⟧"),
    ("Ctrl+A, Delete — maydon bo'shaydi", ["=ab", "Shift+Enter", "=cd", "Ctrl+KeyA", "Ctrl+KeyI", "Delete"], " ⟦⟧"),
    ("ikki xil bezak ustidan o'chirish", ["=abcdef", "Home", "Shift+ArrowRight*3", "Ctrl+KeyB", "End", "Shift+ArrowLeft*3", "Ctrl+KeyI", "Home", "ArrowRight", "Shift+ArrowRight*4", "Backspace"], "af ⟦b 0 1, i 1 1⟧"),
    ("Ctrl+Backspace so'zni o'chiradi", ["=salom dunyo", "Ctrl+Backspace", "=x"], "salom x ⟦⟧"),
    ("bo'sh qatorlar: ustiga, ostiga, o'rtasiga", ["=a", "Shift+Enter*3", "=b", "ArrowUp", "=c", "ArrowUp", "=d", "Backspace*2", "=e"], "ae\nc\nb ⟦⟧"),
    ("oxiridagi bo'sh qator saqlanadi", ["=a", "Shift+Enter*2"], "a\n\n ⟦⟧"),
    ("Ctrl+Z so'zma-so'z qaytaradi", ["=salom dunyo", "Ctrl+KeyZ"], "salom  ⟦⟧"),
    ("Ctrl+Z ikki marta — bo'sh, Ctrl+Y — tiklanadi", ["=salom dunyo", "Ctrl+KeyZ*2", "Ctrl+KeyY*2", "=!"], "salom dunyo! ⟦⟧"),
    ("Ctrl+Z bezakni ham bekor qiladi, Ctrl+Shift+Z qaytaradi", ["=abc", "Ctrl+KeyA", "Ctrl+KeyB", "Ctrl+KeyZ", "Ctrl+KeyI", "Ctrl+KeyZ", "Ctrl+Shift+KeyZ"], "abc ⟦i 0 3⟧"),
    ("Ctrl+Z dan keyin yozilsa eski davomi yo'qoladi", ["=bir ikki", "Ctrl+KeyZ", "=uch", "Ctrl+KeyY"], "bir uch ⟦⟧"),
    ("kirill harflari", ["=Нархи қанча?", "Home", "Ctrl+Shift+ArrowRight", "Ctrl+KeyB"], "Нархи қанча? ⟦b 0 5⟧"),
    ("teg yozilsa matn bo'lib qoladi", ["=<b>a</b> <img src=x onerror=window.XSS=1>"], "<b>a</b> <img src=x onerror=window.XSS=1> ⟦⟧"),
]


async def q_maydon(w, b, s):
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza'); $q('#matn').focus()")
    v = await w.js("""const m = $q('#matn'), r = m.getBoundingClientRect(), b = getComputedStyle(m, '::before');
      const a = [Math.round(r.height), b.content.includes('Bot nomidan javob yozing'), b.display, m.scrollWidth <= m.clientWidth + 1, m.getAttribute('role')];
      m.value = 'bir'; a.push(getComputedStyle(m, '::before').content); m.value = [...Array(40)].map((_, i) => 'qator ' + i).join('\\n'); await kut(30);
      const q = m.getBoundingClientRect(); a.push(Math.round(q.height), m.scrollHeight > 600, q.bottom <= innerHeight); m.value = ''; return a""")
    belgi("yozish maydoni: bo'shida namuna matni, uzun matnda o'sadi va aylanadi", v == [38, True, "block", True, "textbox", "none", 160, True, True], "%s" % v)
    xato = 0
    for nom, q, kerak in SENARIY:
        await w.js("const m = $q('#matn'); m.qoy(''); m.focus()")
        await w.yur(*q)
        v = await w.js("return mat()")
        xato += v != kerak
        belgi(nom, v == kerak, "" if v == kerak else "%r, kerak: %r" % (v, kerak))
    await w.js("const m = $q('#matn'); m.qoy(''); m.focus()")
    await w.yur("=Assalomu alaykum! Narxi ", "Ctrl+KeyB", "=5 000 so'm", "Ctrl+KeyB", "=, ", "Ctrl+KeyI", "=bugun", "Ctrl+KeyI", "= yetkazamiz. Kod: ")
    await w.yur("Ctrl+Shift+KeyM", "=SALE10", "Ctrl+Shift+KeyM", "= ", "Ctrl+Shift+KeyP", "=sir", "Ctrl+Shift+KeyP", "Shift+Enter", "=Bu iqtibos", "Ctrl+Shift+Period")
    v = await w.js("""const m = $q('#matn'), s = q => getComputedStyle(m.querySelector(q)); return [m.innerHTML.replace(/ title="[^"]*"/g, ''), s('b').fontWeight, s('i').fontStyle, s('code').fontFamily.includes('Consol'), s('.iqtibos').borderLeftWidth, s('.spoyler').backgroundColor !== 'rgba(0, 0, 0, 0)']""")
    belgi("bezak yozilayotgandayoq ko'rinadi", isinstance(v, list) and v[0] == "Assalomu alaykum! Narxi <b>5 000 so'm</b>, <i>bugun</i> yetkazamiz. Kod: <code>SALE10</code> "
          '<span class="spoyler ochiq">sir</span>\n<span class="iqtibos">Bu iqtibos</span>' and v[1:] == ["700", "italic", True, "3px", True], "%s" % v)
    await w.rasm("1_maydon")

    # --- nusxadan qo'yish va sudrab tashlash: faqat matnning o'zi olinadi
    v = await w.js("""const m = $q('#matn'); m.qoy(''); m.focus(); const a = [qoyish('insertFromPaste', 'bir\\r\\nikki', '<h1 style="color:red">bir</h1><script>window.XSS=1<\\/script><b>ikki</b>')];
      a.push(mat(), m.innerHTML); return a""")
    await w.bos("Home", "Shift+End", "Ctrl+KeyB")
    v2 = await w.js("qoyish('insertFromPaste', 'uch'); return mat()")
    j = await w.js("const m = $q('#matn'); m.qoy('chap o\\'ng'); m.focus(); const r = m.getBoundingClientRect(); return [r.left + 13, r.top + 18]")
    d = {"items": [{"mimeType": "text/plain", "data": "[tashlangan] "}], "dragOperationsMask": 1}
    for t in ("dragEnter", "dragOver", "drop"):
        await w.cdp("Input.dispatchDragEvent", type=t, x=j[0], y=j[1], data=d)
    v3 = await w.js("await kutil(() => mat().includes('tashlangan')); return mat()")
    belgi("nusxadan qo'yilgani begona bezaksiz tushadi, sudrab tashlangan matn ham", v == [True, "bir\nikki ⟦⟧", "bir\nikki"] and v2 == "bir\nuch ⟦b 4 3⟧"
          and v3 == "[tashlangan] chap o'ng ⟦⟧", "%s %s %s" % (v, v2, v3))

    # --- havola
    await w.js("const m = $q('#matn'); m.qoy(''); m.focus()")
    await w.yur("=saytimiz shu", "Home", "Ctrl+Shift+ArrowRight", "Ctrl+KeyK")
    a = await w.js("await kutil(() => $q('.maydon input')); return [$q('.parda h3').textContent, document.activeElement === $q('.maydon input')]")
    await w.yur("=example.com/narx", "Enter")
    a += await w.js("await kutil(() => !$q('.parda')); return [mat(), document.activeElement.id, $q('#matn .havola').textContent]")
    await w.yur("ArrowLeft", "ArrowRight*2", "Ctrl+KeyK")
    a += await w.js("await kutil(() => $q('.maydon input')); return [$q('.parda h3').textContent, $q('.maydon input').value]")
    await w.yur("Ctrl+KeyA", "=@namunabot", "Enter")
    a += await w.js("await kutil(() => !$q('.parda')); return [mat()]")
    await w.yur("Ctrl+KeyK")
    await w.js("await kutil(() => $q('.maydon input'))")
    await w.yur("Ctrl+KeyA", "=javascript:alert(1)", "Enter")
    a += await w.js("await kut(60); return [xabarcha().startsWith(\"Havola noto'g'ri\"), $q('.maydon input').value]")
    await w.yur("Escape")
    a += await w.js("await kutil(() => !$q('.parda')); return [mat(), document.activeElement.id]")
    await w.yur("Ctrl+KeyK")
    await w.js("await kutil(() => $q('.maydon input'))")
    await w.yur("Ctrl+KeyA", "Delete", "Enter")
    a += await w.js("await kutil(() => !$q('.parda')); return [mat()]")
    await w.yur("End", "Ctrl+KeyK")
    a += await w.js("return [!$q('.parda'), document.activeElement.id]")
    belgi("Ctrl+K: havola qo'shish, o'zgartirish, olib tashlash; noto'g'risi o'tmaydi; hech narsa belgilanmasa — qidiruv", a == [
        "Havola qo'shish", True, "saytimiz shu ⟦h 0 8 https://example.com/narx⟧", "matn", "saytimiz", "Havolani o'zgartirish", "https://example.com/narx",
        "saytimiz shu ⟦h 0 8 https://t.me/namunabot⟧", True, "javascript:alert(1)", "saytimiz shu ⟦h 0 8 https://t.me/namunabot⟧", "matn", "saytimiz shu ⟦⟧", True, "q"], "%s" % a)

    # --- harfi birlashtirib teriladigan klaviatura (IME), kirillda tugma nomi boshqacha
    await w.js("const m = $q('#matn'); m.qoy(''); m.focus()")
    await w.ter("ab ")
    await w.cdp("Input.imeSetComposition", text="ni", selectionStart=2, selectionEnd=2)
    v1 = await w.js("return mat()")
    await w.cdp("Input.insertText", text="你好😀")
    await w.ter(" c")
    v2 = await w.js("return mat()")
    await w.bos("Ctrl+KeyA", "Ctrl+KeyB", ru=True)
    v3 = await w.js("return mat()")
    belgi("birlashtirib teriladigan harflar va emoji buzilmaydi; klaviatura kirillda bo'lsa ham Ctrl+B ishlaydi",
          (v1, v2, v3) == ("ab ni ⟦⟧", "ab 你好😀 c ⟦⟧", "ab 你好😀 c ⟦b 0 9⟧"), "%s" % ((v1, v2, v3),))

    # --- uzun matnda tezlik
    await w.js("""const t = 'Narxlar haqida uzun matn bilan sinaymiz. '.repeat(100).slice(0, 4000), e = []; for (let i = 0; i < 90; i++) e.push(['bius'[i % 4], i * 44, 9]);
      const m = $q('#matn'); m.qoy(t, e); m.focus(); let t0; window.__tz = [];
      addEventListener('keydown', () => { t0 = performance.now(); }, true); addEventListener('input', () => __tz.push(performance.now() - t0));""")
    await w.ter("davomi ham shu yerda")
    await w.bos("ArrowUp*3")
    await w.ter("o'rtasiga ham")
    v = await w.js("const r = __tz.sort((a, b) => a - b); return [r.length, r[r.length >> 1], r[r.length - 1], $q('#matn').value.length, $q('#matn').scrollTop > 0]")
    belgi("4 000 belgili bezakli matnda ham har harf tez chiqadi", isinstance(v, list) and v[0] == 33 and v[1] < 16 and v[2] < 80 and v[3] == 4033 and v[4],
          "odatda %.1f ms, eng ko'pi %.1f ms" % (v[1], v[2]) if isinstance(v, list) else "%s" % v)


# ---------------------------------------------------------------- yuborish, qoralama, fayl izohi
async def q_yuborish(w, b, s):
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza')")
    await w.js("$q('#matn').focus()")
    await w.yur("=Narxi ", "Ctrl+KeyB", "=5 000", "Ctrl+KeyB", "= so'm", "Enter")
    ok = await F.kutil(lambda: s.yuborildi)
    v = await w.js("await kutil(() => $h('.xq .matn b').length); await kutil(() => mat() === ' ⟦⟧'); return [$h('.xq .matn b').map(e => e.textContent).join(), $h('.xq .matn').pop().textContent, mat(), document.activeElement.id]")
    belgi("Enter: bezagi bilan ketadi, yozishmada ham bezakli, maydon bo'shaydi", ok and s.yuborildi[-1] == (P[1], "Narxi 5 000 so'm", None)
          and qisqa(s.bezaklar[-1]) == [("Bold", 6, 5)] and v == ["5 000", "Narxi 5 000 so'm", " ⟦⟧", "matn"], "%s %s %s" % (s.yuborildi, qisqa(s.bezaklar[-1]), v))
    s.kechik, n = 0.7, len(s.yuborildi)
    await w.yur("=bir", "Enter*2", "Ctrl+KeyB", "=ikki", "ArrowLeft")            # Enter ikki marta bosilib ketdi
    ok = await F.kutil(lambda: len(s.yuborildi) > n)
    v = await w.js("await kutil(() => !mat().startsWith('bir')); return [mat(), document.activeElement.id]")
    await w.yur("=x", "Backspace")
    await asyncio.sleep(0.9)
    v += [await w.js("return mat()")]
    belgi("xabar ketguncha davomini yozsa yo'qolmaydi (kursor ham joyida), chala gap o'zi ketib qolmaydi", ok and v == ["ikki ⟦b 0 4⟧", "matn", "ikki ⟦b 0 4⟧"]
          and [x[1] for x in s.yuborildi[n:]] == ["bir"], "%s %s" % (v, s.yuborildi[n:]))
    await w.bos("Enter")
    await F.kutil(lambda: len(s.yuborildi) == n + 2)
    e = qisqa(s.bezaklar[-1])
    await w.js("await kutil(() => mat() === ' ⟦⟧')")
    await w.yur("Ctrl+ArrowUp", "=uch", "Enter", "= besh", "Enter*2", "=olti")      # ketma-ket: har biri alohida, tartib bilan, takrorsiz
    ok = await F.kutil(lambda: len(s.yuborildi) == n + 4, 4)
    v = await w.js("await kutil(() => mat() === 'olti ⟦⟧'); await kut(150); return [mat(), $q('#javobq').hidden]")
    belgi("xabar ketayotganda bosilgan Enter ham yo'qolmaydi: tartib bilan ketadi, javob faqat birinchisida", ok and e == [("Bold", 0, 4)] and v == ["olti ⟦⟧", True]
          and [(x[1], bool(x[2])) for x in s.yuborildi[n:]] == [("bir", False), ("ikki", False), ("uch", True), ("besh", False)], "%s %s %s" % (v, e, s.yuborildi[n:]))
    await w.yur("Enter", "Alt+ArrowDown")                                        # yuborib, darrov boshqa suhbatga o'tish
    ok = await F.kutil(lambda: len(s.yuborildi) == n + 5, 4)
    v = await w.js("await kut(200); const a = [kim() !== 'Dilnoza', mat(), qat('Dilnoza').textContent.includes('Qoralama')]; await och('Dilnoza'); a.push(mat()); $q('#matn').focus(); return a")
    s.kechik = 0.0
    belgi("yuborib darrov boshqa suhbatga o'tilsa ham o'z egasiga boradi, qoralama qolib ketmaydi", ok and s.yuborildi[-1] == (P[1], "olti", None) and v == [True, " ⟦⟧", False, " ⟦⟧"], "%s %s" % (v, s.yuborildi[-1]))
    s.blok.add(P[1])
    await w.yur("=qaytib ", "Ctrl+KeyI", "=kelsin", "Enter")
    v = await w.js("await kutil(() => xabarcha()); return [xabarcha().length > 5, mat()]")
    await w.bos("Ctrl+ArrowUp", "Enter")
    v += await w.js("await kut(200); const r = [$q('#javobq').hidden, mat()]; $q('#matn').focus(); return r")
    await w.bos("Escape")
    s.blok.clear()
    belgi("yuborilmasa matn, bezagi va javobi joyida qoladi, sababi aytiladi", v == [True, "qaytib kelsin ⟦i 7 6⟧", False, "qaytib kelsin ⟦i 7 6⟧"], "%s" % v)

    # --- qoralama
    await w.bos("Alt+ArrowDown")
    v = await w.js("await kutil(() => mat() === ' ⟦⟧'); const a = [kim() !== 'Dilnoza', qat('Dilnoza').textContent.includes('Qoralama')]; await och('Dilnoza'); a.push(mat()); await kut(500); return a")
    await w.bor()
    v += [await w.js("if (!$q('#sbosh') || kim() !== 'Dilnoza') await och('Dilnoza'); await kutil(() => $q('#matn').value); return mat()")]
    belgi("qoralama bezagi bilan saqlanadi: boshqa suhbatga o'tib qaytganda va qayta ochilganda", v == [True, True, "qaytib kelsin ⟦i 7 6⟧", "qaytib kelsin ⟦i 7 6⟧"], "%s" % v)
    v = await w.js("return $h('.xq .matn b').map(e => e.textContent).join()")
    belgi("yuborilgan bezakli xabarlar bazadan ham shunday o'qiladi", v == "5 000,ikki", "%s" % v)

    # --- fayl oynachasidagi izoh
    await w.js("$q('#matn').focus(); tan([await rasm(300, 200, '#a40', '1.png')]); await kutil(() => $q('.bk .matnq'))")
    a = await w.js("await kutil(() => document.activeElement === $q('.bk .matnq')); return [mat($q('.bk .matnq'))]")
    await w.yur("Ctrl+KeyA", "Ctrl+KeyB", "End", "= deb")
    a += await w.js("return [mat($q('.bk .matnq'))]")
    await w.rasm("2_izoh")
    await w.bos("Escape")
    a += await w.js("await kutil(() => !$q('.bk')); return [mat(), document.activeElement.id]")
    n = len(s.bezaklar)
    await w.js("tan([await rasm(300, 200, '#a40', '1.png')]); await kutil(() => document.activeElement === $q('.bk .matnq'))")
    await w.cdp("Page.setInterceptFileChooserDialog", enabled=True)
    tan = asyncio.ensure_future(w.hodisa("Page.fileChooserOpened"))
    await asyncio.sleep(0.05)
    await w.bos("Ctrl+KeyO")
    yana = await tan
    await w.cdp("Page.setInterceptFileChooserDialog", enabled=False)
    await w.js("$q('.bk .matnq').focus()")
    await w.bos("Enter")
    ok = await F.kutil(lambda: len(s.bezaklar) > n)
    a += await w.js("await kutil(() => !$q('.bk')); await kutil(() => $h('.xq .matn').pop().textContent === 'qaytib kelsin deb'); const x = $h('.xq .matn').pop(); return [mat(), x.querySelector('b').textContent, x.querySelector('i').textContent]")
    belgi("fayl izohi: bezak oynachaga o'tadi, yopilsa qaytadi, yuborilsa u bilan ketadi", ok and a == ["qaytib kelsin ⟦i 7 6⟧", "qaytib kelsin deb ⟦b 0 13, i 7 6⟧",
          "qaytib kelsin deb ⟦b 0 13, i 7 6⟧", "matn", " ⟦⟧", "qaytib kelsin", "kelsin"] and [qisqa(x) for x in s.bezaklar[-1]] == [[("Bold", 0, 13), ("Italic", 7, 6)]], "%s %s" % (a, s.bezaklar[-1]))

    await w.js("await kutil(() => $q('.xq img') && $q('.xq img').naturalWidth); $h('.xq img').pop().click(); await kutil(() => $q('.korgich img') && $q('.korgich img').naturalWidth)")
    await w.bos("Ctrl+KeyC")
    v = await w.js("await kutil(() => window.__nusxaTur); return [window.__nusxaTur, !!$q('.korgich')]")
    await w.bos("Escape")
    belgi("oynachada Ctrl+O yana fayl qo'shadi, ochiq rasmda Ctrl+C undan nusxa oladi", bool(yana) and v == ["image/png", True], "%s %s" % (yana, v))

    # --- iqtibos, kod bloki
    n = len(s.yuborildi)
    await w.js("$q('#matn').focus()")
    await w.yur("=savolingiz", "Ctrl+Shift+Period", "Shift+Enter", "=javobimiz", "Enter")
    await F.kutil(lambda: len(s.yuborildi) > n)
    v = await w.js("await kutil(() => $q('.xq .iqtibos')); const m = $q('.xq .iqtibos').closest('.matn'); return [m.querySelector('.iqtibos').textContent, m.textContent, m.getBoundingClientRect().height < 75]")
    belgi("iqtibos alohida blok bo'lib ko'rinadi, ostida ortiqcha bo'sh qator yo'q", v == ["savolingiz", "savolingizjavobimiz", True] and s.yuborildi[-1][1] == "savolingiz\njavobimiz", "%s" % v)
    await w.rasm("3_yuborildi")


# ---------------------------------------------------------------- suhbatlar orasida, qidiruv, bo'limlar, Esc
async def q_suhbatlar(w, b, s):
    j = b.jild_yoz("Mijozlar") if hasattr(b, "jild_yoz") else b.baza.jild_yoz("Mijozlar")
    b.baza.jild_azo(j, [P[2], P[3]], True)
    b.baza.c.commit()
    belgi("sahifa ochildi", await w.bor())
    a = []
    for t in ("Alt+ArrowDown", "Alt+ArrowDown", "Alt+ArrowUp", "Alt+ArrowUp", "Ctrl+Tab", "Ctrl+Tab", "Ctrl+Shift+Tab", "Ctrl+PageDown", "Ctrl+PageUp", "Ctrl+Alt+End", "Ctrl+Alt+Home"):
        await w.bos(t)
        a.append(await w.js("await kutil(() => $q('#sbosh') && $q('#sbosh').textContent.includes(kim())); return kim()"))
    v = await w.js("return [fok(), $h('#royxat .qator.tanlangan').length]")
    belgi("Alt+↓ ↑, Ctrl+Tab, Ctrl+PgDn / PgUp, Ctrl+Alt+Home / End — suhbatlar orasida yurish", a == ["Aziz", "Ulug'bek", "Aziz", "Aziz", "Ulug'bek", "Kamola", "Ulug'bek", "Kamola", "Ulug'bek", "Dilnoza", "Aziz"]
          and v == ["matn", 1], "%s %s" % (a, v))
    await w.bos("Ctrl+Alt+End")
    v = await w.js("const q = $q('#royxat .qator.tanlangan').getBoundingClientRect(), r = $q('#royxat').getBoundingClientRect(); return [q.top >= r.top - 1, q.bottom <= r.bottom + 1]")
    for _ in range(15):
        await w.bos("Alt+ArrowUp")
    v += [await w.js("await kutil(() => $q('#sbosh').textContent.includes('Aziz') && $h('.xq').length > 6); const q = $q('#royxat .qator.tanlangan').getBoundingClientRect(), r = $q('#royxat').getBoundingClientRect(); return [kim(), q.top >= r.top - 1, $h('.xq').length > 6]")]
    belgi("tez-tez bosilsa ham oxirgi tanlangani ochiladi, qatori ro'yxatda ko'rinib turadi", v == [True, True, ["Aziz", True, True]], "%s" % v)

    # --- Esc: suhbatdan chiqish, qoralama qoladi, ro'yxatdan davom etish
    await w.yur("=chala gap", "Escape")
    a = [await w.js("return [!$q('#sbosh'), $q('#suhbat h2').textContent, fok(), $h('#royxat .tanlangan').length]")]
    await w.bos("ArrowDown", "Enter")
    a += [await w.js("await kutil(() => $q('#sbosh')); return [kim(), fok()]")]
    await w.bos("Escape", "Escape")
    await w.bor()
    a += [await w.js("await kut(300); const r = [!$q('#sbosh')]; await och('Aziz'); r.push(mat()); return r")]
    belgi("Esc suhbatni yopadi: qoralama qoladi, ro'yxatda o'sha qatorda turiladi, qayta ochilganda ham yopiq", a[0] == [True, "Suhbatni tanlang", "qator:Aziz", 0]
          and a[1][0] == "Ulug'bek" and a[2] == [True, "chala gap ⟦⟧"], "%s" % a)
    await w.js("$q('#matn').value = ''; $q('#matn').dispatchEvent(new Event('input')); $q('#matn').focus()")

    # --- Esc har safar eng ustkisini yopadi
    await w.bos("Ctrl+ArrowUp", "Ctrl+KeyF")
    await w.js("await kutil(() => $q('#izla'))")
    H = "[$h('.km').length, !!$q('.parda'), !!$q('#tanlovq') && !$q('#tanlovq').hidden, !!$q('#izla'), !!$q('#javobq') && !$q('#javobq').hidden, !!$q('#sbosh')].map(Number).join('')"
    await w.js("await kutil(() => qat('Kamola')); qat('Kamola').dispatchEvent(new MouseEvent('click', {bubbles: true, ctrlKey: true}))")
    await w.bos("F1")
    a = [await w.js("return " + H)]
    await w.bos("Escape", "Ctrl+Backslash")
    a += [await w.js("return " + H)]
    for _ in range(5):
        await w.bos("Escape")
        a += [await w.js("return " + H)]
    belgi("Esc har bosishda bittasini yopadi: oynacha, menyu, qidiruv, tanlash, javob, suhbat", a == ["011111", "101111", "001111", "001011", "000011", "000001", "000000"], "%s" % a)

    # --- bo'limlar
    await yangilar(b)
    await w.js("await kutil(() => $h('#bolim button').some(b => b.textContent.startsWith(\"O'qilmagan3\")))")
    BL = "$h('#bolim .joriy').map(e => e.textContent.replace(/\\d+$/, '')).join()"
    a, KUT = [], ["O'qilmagan3", "Mijozlar2", "Hammasi16", "Mijozlar2", "Arxiv0", "Hammasi16", "Hammasi16", "O'qilmagan3", "Mijozlar2", "Mijozlar2", "O'qilmagan3", "Hammasi16"]
    for t, k in zip(("Ctrl+Digit2", "Ctrl+Digit3", "Ctrl+Digit1", "Ctrl+Digit8", "Ctrl+Digit9", "Ctrl+Digit1", "Ctrl+Digit7", "Ctrl+Shift+ArrowDown", "Ctrl+Shift+ArrowDown", "Ctrl+Shift+ArrowDown", "Ctrl+Shift+ArrowUp", "Escape"), KUT):
        await w.bos(t)          # bo'lim nomi darrov, qatorlari javob kelgach almashadi: kutilgan holat kelmasa 4 s dan keyin borini yozadi
        a.append(await w.js("const q = () => %s + $h('#royxat .qator').length; await kut(80); await kutil(() => q() === %s); return q()" % (BL, json.dumps(k))))
    belgi("Ctrl+1…9 va Ctrl+Shift+↓ ↑ — bo'limlar; Esc «Hammasi» ga qaytaradi", a == KUT, "%s" % a)

    # --- umumiy qidiruv
    await w.js("await och('Aziz'); $q('#matn').focus()")
    await w.yur("Ctrl+KeyK", "=zarina", "Enter")
    a = [await w.js("await kutil(() => $q('#sbosh').textContent.includes('Zarina')); return [kim(), fok(), $h('#royxat .qator').length]")]
    await w.bos("Ctrl+KeyK")
    a += [await w.js("const q = $q('#q'); return [fok(), q.selectionStart, q.selectionEnd]")]
    await w.yur("=zarafshon", "Enter")
    a += [await w.js("await kutil(() => $q('#sbosh').textContent.includes('Aziz') && $q('.xq.topilgan')); return [$q('.xq.topilgan').textContent.includes('zarafshon'), $h('#royxat .tanlangan').length]")]
    i0 = await w.js("return $h('#royxat .qator').findIndex(q => q.classList.contains('tanlangan'))")
    await w.bos("Alt+ArrowDown")
    a += [await w.js("await kutil(() => $h('#royxat .qator').findIndex(q => q.classList.contains('tanlangan')) === 1); return $h('#royxat .qator').findIndex(q => q.classList.contains('tanlangan'))")]
    await w.bos("Ctrl+KeyK", "Escape")
    a += [await w.js("await kutil(() => $h('#royxat .qator').length === 16); return [$q('#q').value, fok()]")]
    await w.bos("Escape")
    a += [await w.js("return [fok(), !!$q('#sbosh')]")]
    belgi("Ctrl+K: Enter birinchisini ochadi (xabarlar ichidan ham), Alt+↓ keyingisiga o'tadi, Esc tozalaydi va suhbatga qaytaradi", i0 == 0 and a == [["Zarina", "matn", 1], ["q", 0, 6], [True, 1], 1, ["", "q"], ["matn", True]], "%s %s" % (i0, a))
    await w.yur("Ctrl+KeyK", "=ol", "ArrowDown")
    await w.js("await kut(400)")
    a = [await w.js("return fok()")]
    await w.bos("Ctrl+KeyK", "ArrowDown")
    a += [await w.js("return fok()")]
    await w.bos("ArrowUp")
    a += [await w.js("return fok()")]
    await w.bos("Escape", "Escape")
    belgi("qidiruvdan ↓ bilan ro'yxatga, ↑ bilan qaytish", isinstance(a[1], str) and a[1].startswith("qator:") and a[2] == "q", "%s" % a)
    await w.bos("Ctrl+KeyF", ru=True)
    a = [await w.js("return [!!$q('#izla'), fok()]")]
    await w.bos("Escape", "Escape")
    await w.bos("Ctrl+KeyF", ru=True)
    a += [await w.js("return [!!$q('#izla'), fok()]")]
    await w.bos("Escape")
    belgi("Ctrl+F: suhbat ochiq bo'lsa ichida, bo'lmasa hamma joyda qidiradi (klaviatura kirillda ham)", a == [[True, "izla"], [False, "q"]], "%s" % a)

    # --- o'qilgan qilish, suhbat menyusi
    await w.js("window.__belgi = 1; await kutil(() => qat('Nigora')); document.activeElement.blur(); qat('Nigora').focus()")        # Esc dan keyin to'liq ro'yxat qaytguncha
    await w.bos("Ctrl+KeyR")
    a = [await w.js("await kutil(() => !qat('Nigora').querySelector('.soni')); return [!qat('Nigora').querySelector('.soni'), !!qat('Dilnoza').querySelector('.soni'), window.__belgi]")]
    await w.js("qat('Dilnoza').focus()")
    await w.bos("Ctrl+Backslash")
    a += [await w.js("return [bandlar()[0][0], $h('.km').length]")]
    await w.bos("Ctrl+Backslash")
    a += [await w.js("return [$h('.km').length, fok()]")]
    belgi("Ctrl+R o'qilgan qiladi (sahifa qayta yuklanmaydi), Ctrl+\\ menyusini ochadi va yopadi", a == [[True, True, 1], ["O'qilgan deb belgilash", 1], [0, "qator:Dilnoza"]], "%s" % a)


    # --- boshqa sahifalardan Esc bilan qaytish, tor oyna
    await w.js("await och('Aziz'); $q('#botbosh button[title=\"Statistika\"]').click(); await kutil(() => $q('#statb'))")
    a = [await w.js("return [!!$q('#statb'), !!$q('#matn')]")]
    await w.bos("Escape")
    a += [await w.js("await kutil(() => !$q('#statb') && $q('#sbosh')); return [!$q('#statb'), kim()]")]
    await w.js("$q('#botbosh button[title=\"Botlar va sozlamalar\"]').click(); await kut(40); $h('#menyu button').find(b => /bot qo'shish/i.test(b.textContent)).click(); await kutil(() => $q('#token'))")
    a += [await w.js("return document.activeElement.id")]
    await w.bos("Escape")
    a += [await w.js("return !!(await kutil(() => !$q('#token') && $h('#royxat .qator').length === 16))")]
    belgi("Esc statistika va «bot qo'shish» sahifasidan ham qaytaradi", a == [[True, False], [True, "Aziz"], "token", True], "%s" % a)
    await w.cdp("Emulation.setDeviceMetricsOverride", width=620, height=760, deviceScaleFactor=1, mobile=False)
    K = "const r = s => { const q = $q(s); return !!q && q.getBoundingClientRect().width > 0; }, q = () => [r('#royxat'), r('#matn')]; await kut(80); await kutil(() => String(q()) === '%s'); return q()"
    a, KUT = [], [[False, True], [True, False], [False, True], [True, False]]
    for t, k in zip(("Ctrl+Alt+Home", "Escape", "Alt+ArrowDown", "Ctrl+KeyK"), KUT):
        await w.bos(t)
        a.append(await w.js(K % ",".join(str(x).lower() for x in k)))
    belgi("tor oynada: suhbat ochilsa ro'yxat yashirinadi, Esc va Ctrl+K ro'yxatni qaytaradi", a == KUT, "%s" % a)


# ---------------------------------------------------------------- yozish, ko'rgich, oynachalar, ilova oynasi
async def q_tugma(w, b, s):
    v = F.fayl
    b.yubor_fayl(P[0], "", None, [v(b, F.JPEG, "photo", "1.png", "image/jpeg", w=1280, h=960)])
    b.yubor_fayl(P[0], "", None, [v(b, F.VIDEO, "video", "v.mp4", "video/mp4", w=160, h=90, dur=3)])
    tayyor = await F.tugat(b)
    belgi("sahifa ochildi", tayyor and await w.bor())
    await w.js("await och('Aziz'); $q('#matn').focus()")

    # --- javob berish: Ctrl+↑ ↓
    J = "($q('#javobq').hidden ? '-' : $h('.xq.topilgan').length + ':' + $q('#javobq span').textContent)"
    a = []
    for t in ("Ctrl+ArrowUp", "Ctrl+ArrowUp", "Ctrl+ArrowUp", "Ctrl+ArrowDown", "Ctrl+ArrowDown", "Ctrl+ArrowDown", "Ctrl+ArrowDown"):
        await w.bos(t)
        a.append(await w.js("return " + J))
    belgi("Ctrl+↑ ↓ — javob beriladigan xabarni tanlash, oxirgisidan keyin bekor bo'ladi", len(set(a[:3])) == 3 and all(x.startswith("1:") for x in a[:5]) and a[3] == a[1] and a[4] == a[0] and a[5:] == ["-", "-"], "%s" % a)
    n0 = await w.js("return $h('.xq').length")
    await w.bos("Ctrl+ArrowUp*75")
    await w.js("await kut(500)")
    await w.bos("Ctrl+ArrowUp")
    v = await w.js("""await kut(60); const e = $q('.xq.topilgan').getBoundingClientRect(), b = $q('#xabarlar').getBoundingClientRect(); return [$h('.xq').length, $h('.xq.topilgan').length, e.top >= b.top - 1 && e.bottom <= b.bottom + 1, $q('#javobq span').textContent]""")
    await w.yur("=javob", "Enter")
    ok = await F.kutil(lambda: s.yuborildi)
    v2 = await w.js("await kutil(() => mat() === ' ⟦⟧'); return [mat(), $q('#javobq').hidden]")
    belgi("ushlab turilsa eski xabarlarni o'zi yuklab boradi; javob aynan tanlangan xabarga ketadi", ok and v[0] > n0 and v[1:3] == [1, True] and v2 == [" ⟦⟧", True]
          and s.yuborildi[-1][2] and B.och(b.db_yol).execute("SELECT text FROM messages WHERE id=?", (s.yuborildi[-1][2],)).fetchone()[0] == v[3], "%s -> %s %s %s" % (n0, v, v2, s.yuborildi[-1:]))

    # --- yozishmani surish
    T = "Math.round($q('#xabarlar').scrollTop)"
    await w.bos("Alt+Enter")
    a = [await w.js("await kutil(() => { const x = $q('#xabarlar'); return x.scrollHeight - x.clientHeight - x.scrollTop < 4; }); return " + T)]
    await w.bos("PageUp")
    a += [await w.js("await kut(600); return " + T)]
    # bo'sh maydonda ↑ — oxirgi xabarni tahrirlash (tahrir_sinov.py), maydon tanlanmagan bo'lsa — surish
    await w.js("$q('#matn').blur()")
    await w.bos("ArrowUp*2", "ArrowDown")
    a += [await w.js("await kut(60); const t = %s; $q('#matn').focus(); return t" % T)]
    await w.bos("PageDown")
    a += [await w.js("await kut(600); return " + T)]
    await w.yur("=ab", "ArrowUp", "=c")
    a += [await w.js("return [%s, mat()]" % T)]
    await w.bos("Ctrl+KeyA", "Backspace", "PageUp*3")
    await w.js("await kut(700)")
    await w.bos("Alt+Enter")
    a += [await w.js("return !!(await kutil(() => { const x = $q('#xabarlar'); return x.scrollHeight - x.clientHeight - x.scrollTop < 4; })) && $q('#pastga').hidden")]
    belgi("PgUp / PgDn va ↑ yozishmani suradi, matn yozilganda ↑ kursorga qoladi, Alt+Enter oxiriga olib boradi",
          a[0] - a[1] > 300 and a[1] - a[2] == 60 and a[3] > a[2] + 300 and a[4][0] == a[3] and a[4][1] == "cab ⟦⟧" and a[5] is True, "%s" % a)

    # --- hech qaysi maydon tanlanmagan bo'lsa ham yozilaveradi
    await w.js("$q('#matn').blur()")
    await w.yur("=salom")
    a = [await w.js("const r = [mat(), fok()]; $q('#matn').value = ''; $q('#matn').dispatchEvent(new Event('input')); return r")]
    await w.yur("Escape", "=za")
    a += [await w.js("const r = [$q('#q').value, fok()]; return r")]
    await w.bos("Escape")
    belgi("maydon tanlanmagan bo'lsa ham yozilgani joyiga tushadi: suhbatda — javobga, suhbatsiz — qidiruvga", a == [["salom ⟦⟧", "matn"], ["za", "q"]], "%s" % a)

    # --- Ctrl+S: olib qo'yish, Ctrl+O: fayl tanlash
    await w.js("await och('Jasur'); $q('#matn').focus()")
    await w.yur("=keyin ", "Ctrl+KeyB", "=yozaman", "Ctrl+KeyS")
    a = [await w.js("return [mat(), xabarcha().includes('Ctrl+S')]")]
    await w.bos("Alt+ArrowUp")
    await w.js("await kutil(() => kim() !== 'Jasur' && $q('#matn')); $q('#matn').focus()")
    await w.yur("=boshqa", "Ctrl+KeyS")
    a += [await w.js("return mat()")]
    await w.bos("Ctrl+KeyA", "Delete", "Ctrl+KeyS", "Ctrl+KeyS")
    a += [await w.js("return mat()")]
    await w.bos("Ctrl+KeyS")
    a += [await w.js("const r = [mat(), localStorage.getItem('tokcha')]; $q('#matn').value = ''; $q('#matn').dispatchEvent(new Event('input')); $q('#matn').focus(); return r")]
    belgi("Ctrl+S: yozilgani bezagi bilan olib qo'yiladi, boshqa suhbatda qaytadi, almashadi", a == [[" ⟦⟧", True], "keyin yozaman ⟦b 6 7⟧", " ⟦⟧", ["boshqa ⟦⟧", None]], "%s" % a)
    await w.cdp("Page.setInterceptFileChooserDialog", enabled=True)
    tan = asyncio.ensure_future(w.hodisa("Page.fileChooserOpened"))
    await asyncio.sleep(0.05)
    await w.bos("Ctrl+KeyO")
    x = await tan
    await w.cdp("Page.setInterceptFileChooserDialog", enabled=False)
    belgi("Ctrl+O fayl tanlash oynasini ochadi", bool(x) and x.get("mode") == "selectMultiple", "%s" % x)

    # --- ko'rgich
    await w.js("await och('Aziz'); await kutil(() => $q('.xq video, .xq img')); const r = $h('.xq button').filter(b => b.querySelector('img, video, canvas') || /ko.rish/i.test(b.title)); window.__kn = r.length; (r.pop() || $q('.xq img')).click(); await kutil(() => $q('.korgich'))")
    K = "[$q('.ksanoq').textContent, $q('.korgich video') ? 'video' : 'rasm'].join()"
    a = [await w.js("return " + K)]
    await w.js("const v = $q('.korgich video'); if (v) { v.muted = true; await kutil(() => v.readyState > 1, 5000); }")
    await w.bos("Space")
    a += [await w.js("const v = $q('.korgich video'); await kut(80); const p = v.paused; return p")]
    await w.bos("KeyK")
    a += [await w.js("const v = $q('.korgich video'); await kut(80); return v.paused")]
    await w.bos("Space", "KeyL")
    a += [await w.js("const v = $q('.korgich video'); await kutil(() => v.currentTime > 2.5); return v.currentTime > 2.5")]
    await w.bos("KeyJ")
    a += [await w.js("const v = $q('.korgich video'); await kutil(() => v.currentTime < .5); return v.currentTime < .5")]
    await w.bos("ArrowLeft")
    a += [await w.js("return " + K)]
    await w.js("window.__yuk = []; const f = window.fetch; window.fetch = (u, o) => { if (u !== '/api/yukla') return f(u, o); __yuk.push('rasm_' + JSON.parse(o.body).id); return Promise.resolve(new Response('{\"yuk\":[],\"yuk_n\":0}', {headers: {'Content-Type': 'application/json'}})); }")
    await w.bos("Ctrl+KeyS", "Alt+ArrowDown", "Ctrl+KeyK")
    a += [await w.js("return [__yuk.map(x => x.replace(/\\d+/, 'N')).join(), kim(), !!$q('.korgich')]")]
    await w.bos("ArrowRight", "Escape")
    a += [await w.js("return [!!$q('.korgich'), !!$q('#sbosh')]")]
    belgi("ko'rgich: Space / K to'xtatadi, J / L 10 soniya, ← → keyingisi, Ctrl+S saqlaydi, Esc faqat uni yopadi", a == ["2 / 2,video", a[1], not a[1], True, True, "1 / 2,rasm", ["rasm_N", "Aziz", True], [False, True]], "%s" % a)

    # --- tugmalar ro'yxati va oynachalar
    await w.js("$q('#matn').focus()")
    await w.bos("F1")
    a = [await w.js("const o = $q('#tugmalar .oyna'), r = o.getBoundingClientRect(); return [$h('#tugmalar h4').map(e => e.textContent).join('|'), r.top >= 0 && r.bottom <= innerHeight, o.scrollWidth <= o.clientWidth, $h('#tugmalar kbd').length > 60, document.activeElement.textContent]")]
    await w.rasm("4_tugmalar")
    await w.bos("Alt+ArrowDown", "Ctrl+KeyK", "Ctrl+Digit2")
    a += [await w.js("return [kim(), $h('.parda').length, $q('#bolim .joriy').textContent]")]
    await w.bos("Enter")
    a += [await w.js("return [!$q('#tugmalar'), fok()]")]
    await w.bos("Shift+Slash")
    a += [await w.js("const r = [mat(), !$q('#tugmalar')]; $q('#matn').value = ''; $q('#matn').blur(); return r")]
    await w.bos("Shift+Slash")
    a += [await w.js("return !!$q('#tugmalar')")]
    await w.bos("Escape")
    await w.js("$q('#botbosh button[title=\"Botlar va sozlamalar\"]').click(); await kut(40); $h('#menyu button').find(b => b.textContent.startsWith('Klaviatura tugmalari')).click()")
    a += [await w.js("return [!!$q('#tugmalar'), !$q('#menyu')]")]
    await w.bos("F1")
    a += [await w.js("return !$q('#tugmalar')")]
    belgi("F1: tugmalar ro'yxati; ochiq turganda orqadagi suhbat o'zgarmaydi; «?» yozilayotganda harf bo'lib qoladi", a == [
        ["Suhbatlar|Qidirish|Xabar yozish|Bir nechta xabar|Matnni bezash (avval belgilab olinadi)|Rasm yoki video ochiq turganda", True, True, True, "Yopish"], ["Aziz", 1, "Hammasi"], [True, "matn"], ["? ⟦⟧", True], True, [True, True], True], "%s" % a)
    await w.js("await kutil(() => qat('Jasur')); ong(qat('Jasur')); await kut(40); band(\"Jildga qo'shish\").click(); await kut(40); band('Yangi jild…').click(); await kutil(() => $q('.maydon input'))")
    await w.yur("=Sinov", "Enter")
    await w.js("await kutil(() => $h('#bolim button').some(b => b.textContent.startsWith('Sinov'))); ong($h('#bolim button').find(b => b.textContent.startsWith('Sinov'))); await kut(40); band(\"Jildni o'chirish\").click(); await kutil(() => $q('.parda'))")
    a = [await w.js("return document.activeElement.textContent")]
    await w.bos("Enter")
    a += [await w.js("await kut(200); return [!$q('.parda'), $h('#bolim button').some(b => b.textContent.startsWith('Sinov'))]")]
    belgi("xavfli savolda Enter — «Bekor qilish»: hech narsa o'chmaydi", a == ["Bekor qilish", [True, True]], "%s" % a)
    v = await w.js("""$q('#matn').focus(); const r = []; for (const [k, o] of [['c', {ctrlKey: true}], ['a', {ctrlKey: true}], ['x', {ctrlKey: true}], ['F5', {}], ['w', {ctrlKey: true}], ['Tab', {}], ['q', {ctrlKey: true, altKey: true}]])
      { const e = new KeyboardEvent('keydown', Object.assign({key: k, code: k.length === 1 ? 'Key' + k.toUpperCase() : k, bubbles: true, cancelable: true}, o)); $q('#matn').dispatchEvent(e); r.push(e.defaultPrevented); } return r""")
    belgi("begona tugmalarga tegilmaydi (Ctrl+C, Ctrl+A, Tab…)", v == [False] * 7, "%s" % v)

    # --- ilova oynasi (exe) ichida: Ctrl+W, M, Q, + − 0
    await w.cdp("Page.addScriptToEvaluateOnNewDocument", source="window.chrome = window.chrome || {}; window.__xab = []; window.chrome.webview = {postMessage: m => window.__xab.push(m), addEventListener: () => {}};")
    await w.bor()
    await w.js("await och('Aziz'); $q('#matn').focus(); window.__xab.length = 0")
    await w.bos("Ctrl+KeyW", "Ctrl+KeyM", "Ctrl+Equal", "Ctrl+NumpadAdd", "Ctrl+Minus", "Ctrl+NumpadSubtract", "Ctrl+Digit0", "Ctrl+Numpad0")
    await w.bos("Ctrl+KeyW", ru=True)
    a = [await w.js("return window.__xab.map(x => x.tur + (x.q == null ? '' : x.q)).join()")]
    await w.bos("Ctrl+KeyQ")
    a += [await w.js("return [$q('.parda h3').textContent, document.activeElement.textContent]")]
    await w.bos("Ctrl+KeyQ", "Escape")
    a += [await w.js("return [!$q('.parda'), window.__xab.length, fok()]")]
    await w.bos("F1")
    a += [await w.js("return $h('#tugmalar h4').pop().textContent")]
    await w.rasm("5_tugmalar_ilova")
    belgi("ilova oynasida: Ctrl+W yopadi, Ctrl+M kichraytiradi, Ctrl + − 0 kattalashtiradi, Ctrl+Q so'rab chiqadi", a[0] == "yop,kichrayt,zoom1,zoom1,zoom-1,zoom-1,zoom0,zoom0,yop" and a[2] == [True, 9, "matn"] and a[3] == "Oyna", "%s" % a)


async def main():
    import os
    from aiohttp import web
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
        for y in (F.YORDAM, YORDAM):
            await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=y)
        try:
            await {"maydon": q_maydon, "yuborish": q_yuborish, "suhbatlar": q_suhbatlar, "tugma": q_tugma}[S.QISM](w, b, s)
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
