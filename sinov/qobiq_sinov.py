# -*- coding: utf-8 -*-
"""«Bot oynasi.exe» (ilova oynasi) sinovi: sun'iy ma'lumot papkasida, oyna ekrandan tashqarida.
Ishlatish: python qobiq_sinov.py <bo'sh sinov papkasi> [--toast] [--qism asosiy|nusxada|fayl]   (qismlar bir vaqtda yursa ham bo'ladi)"""
import asyncio
import ctypes
import json
import os
import re
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from ctypes import wintypes

import aiohttp

PAPKA = os.path.abspath(sys.argv[1])
QISM = sys.argv[sys.argv.index("--qism") + 1] if "--qism" in sys.argv else None
BU = os.path.dirname(os.path.abspath(__file__))
EXE = os.path.join(_LOYIHA, "Bot oynasi", "Bot oynasi.exe")
PY = sys.executable
ILOVA = os.path.join(_LOYIHA, "ilova.py")
VERSIYA = re.search(r'^VERSIYA = "(.+?)"', open(ILOVA, encoding="utf-8").read(), re.M)[1]      # manba kodidagi versiya
BOT = 1000000001
PORT, CDP = {"nusxada": (8965, 9337), "fayl": (8967, 9339)}.get(QISM, (8961, 9333))
JOY = "-3000,100,1280,840"
OK = []
u32 = ctypes.windll.user32


def belgi(nom, shart, izoh=""):
    OK.append(bool(shart))
    print("%s  %s %s" % ("OK  " if shart else "XATO", nom, izoh), flush=True)


def holat(port, kalit=None, vaqt=3):
    h = {"X-Bot-Oyna": "1"}
    r = urllib.request.Request("http://127.0.0.1:%d/api/holat" % port, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=vaqt) as f:
            return f.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None


def port_oqi():
    try:
        with open(os.path.join(PAPKA, "port.txt")) as f:
            return int(f.read().strip())
    except Exception:
        return 0


def kut(shart, s=25, qadam=0.25):
    t = time.time()
    while time.time() - t < s:
        try:
            v = shart()
            if v:
                return v
        except Exception:
            pass
        time.sleep(qadam)
    return None


def bolalar(pid):
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process -Filter 'ParentProcessId=%d' | ForEach-Object { '{0}|{1}' -f $_.ProcessId, $_.Name }" % pid],
                       capture_output=True, text=True)
    return [(int(q.split("|")[0]), q.split("|")[1].lower()) for q in r.stdout.split() if "|" in q]


def dvigatel(pid):
    for p, n in bolalar(pid):
        if n == "pythonw.exe":
            return p
    return None


def tirik(pid):
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    kod = wintypes.DWORD()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(kod))
    ctypes.windll.kernel32.CloseHandle(h)
    return kod.value == 259


def oynalar(pid):
    """Jarayonning ko'rinib turgan yuqori darajali oynalari [(hwnd, sarlavha)]."""
    topildi = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def f(hwnd, _):
        p = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(hwnd):
            b = ctypes.create_unicode_buffer(256)
            u32.GetWindowTextW(hwnd, b, 256)
            if b.value:
                topildi.append((hwnd, b.value))
        return True

    u32.EnumWindows(f, 0)
    return topildi


def veb_oynalar(hwnd):
    """Ilova oynasining ichidagi brauzer oynachalari."""
    r = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def f(x, _):
        n = ctypes.create_unicode_buffer(64)
        u32.GetClassNameW(x, n, 64)
        if n.value.startswith("Chrome_WidgetWin"):
            r.append(x)
        return True

    u32.EnumChildWindows(hwnd, f, 0)
    return r


async def _cdp(ifoda, metodlar=None):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as s:
        async with s.get("http://127.0.0.1:%d/json" % CDP) as r:
            tl = await r.json()
        t = [x for x in tl if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
        if not t:
            return None
        async with s.ws_connect(t[0]["webSocketDebuggerUrl"], max_msg_size=0) as ws:
            for i, (metod, par) in enumerate(metodlar or []):          # haqiqiy sichqoncha / klaviatura hodisalari
                await ws.send_json({"id": 100 + i, "method": metod, "params": par})
            await ws.send_json({"id": 1, "method": "Runtime.evaluate",
                                "params": {"expression": ifoda, "awaitPromise": True, "returnByValue": True}})
            async for m in ws:
                d = json.loads(m.data)
                if d.get("id") == 1:
                    r = d.get("result", {})
                    if "exceptionDetails" in r:
                        return {"__xato": r["exceptionDetails"].get("exception", {}).get("description", "xato")}
                    return r.get("result", {}).get("value")
    return None


def js(ifoda, metodlar=None):
    try:
        return asyncio.run(_cdp(ifoda, metodlar))
    except Exception as e:
        return {"__ulanmadi": type(e).__name__}


def sahifa_tayyor():
    v = js("document.readyState === 'complete' && !!window.chrome && !!window.chrome.webview && location.href")
    return v if isinstance(v, str) and v.startswith("http") else None      # avval bir lahza about:blank turadi


def jurnal():
    try:
        with open(os.path.join(PAPKA, "qobiq.log"), encoding="utf-8-sig") as f:
            return f.read()
    except OSError:
        return ""


def sozlama():
    try:
        with open(os.path.join(PAPKA, "sozlama.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def och(*qosh):
    return subprocess.Popen([EXE, "--sinov", "--cdp", str(CDP), "--data", PAPKA, "--port", str(PORT), "--joy", JOY] + list(qosh))


XABAR = """(async () => {
  window.__kelgan = [];
  if (!window.__tinglovchi) { window.__tinglovchi = true; chrome.webview.addEventListener('message', e => window.__kelgan.push(e.data)); }
  chrome.webview.postMessage(%s);
  for (let i = 0; i < 40 && !window.__kelgan.length; i++) await new Promise(r => setTimeout(r, 50));
  return window.__kelgan;
})()"""


def yubor(x):
    return js(XABAR % json.dumps(x))


# ---------------------------------------------------------------- tayyorlash
shutil.rmtree(PAPKA, ignore_errors=True)
r = subprocess.run([PY, "-X", "utf8", os.path.join(BU, "sinov_baza.py"), PAPKA, "40", "400"], capture_output=True)
print(r.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
with open(os.path.join(PAPKA, "sozlama.json"), "w", encoding="utf-8") as f:
    json.dump({"fon_aytildi": True}, f)
c = sqlite3.connect(os.path.join(PAPKA, "%d.db" % BOT))          # oxirgi xabarlarning bir qismi «hali o'qilmagan» bo'lib tursin
c.execute("INSERT OR REPLACE INTO meta(k, v) SELECT 'oqil_asos', MAX(id) - 60 FROM messages")
c.commit()
c.close()


def asosiy():
    # 1) eski usuldagi nusxa ishlab turibdi — ilova uni to'xtatib, o'zinikini ochishi kerak
    eski = subprocess.Popen([PY, "-X", "utf8", "-B", ILOVA, "--oynasiz", "--qol", "--port", str(PORT), "--data", PAPKA],
                            env={k: v for k, v in os.environ.items() if k not in ("BOTOYNA_KALIT", "BOTOYNA_SINOV")})
    belgi("eski usuldagi nusxa ishga tushdi (kalitsiz)", kut(lambda: holat(PORT) == 200, 20) is True)
    t0 = time.time()
    q = och()
    dv = kut(lambda: dvigatel(q.pid) if holat(port_oqi()) == 403 else None, 40)
    belgi("ilova eski nusxani to'xtatib, o'z ichki qismini ochdi", dv is not None and eski.poll() is not None,
          "%.1f s; eski nusxa chiqish kodi %s; port %s" % (time.time() - t0, eski.poll(), port_oqi()))
    belgi("jurnalda eski nusxa haqida yozuv", kut(lambda: "boshqa nusxa ishlab turibdi" in jurnal() and "ichki qism tayyor" in jurnal(), 5) is True, jurnal()[-300:].replace("\n", " | "))
    port = port_oqi()

    # 2) oyna va sahifa
    manzil = kut(sahifa_tayyor, 30)
    belgi("oyna ochildi, sahifa yuklandi", manzil == "http://127.0.0.1:%d/" % port, "%s" % manzil)
    w = oynalar(q.pid)
    belgi("oyna sarlavhasi", any(t.startswith("Bot oynasi") for _, t in w), "%s" % [t for _, t in w])
    belgi("kalit sahifa skriptiga ko'rinmaydi (HttpOnly)", js("document.cookie.indexOf('bo=') < 0") is True)
    h = js("fetch('/api/holat', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.json())")
    belgi("sahifa ichidan API ishlaydi (cookie bilan)", isinstance(h, dict) and h.get("qobiq") is True and h.get("versiya") == VERSIYA
          and h["botlar"][0]["id"] == BOT, "%s" % ({k: h.get(k) for k in ("versiya", "qobiq")} if isinstance(h, dict) else h))
    matn = js("document.body.innerText.slice(0, 400)")
    belgi("sahifada ro'yxat chizilgan", isinstance(matn, str) and len(matn) > 80, "%r" % (matn[:90] if isinstance(matn, str) else matn))

    # 2b) o'qilmagan suhbatlar soni oyna sarlavhasida; haqiqiy o'ng tugma — ilovaning o'z menyusi; nusxa olishga ruxsat
    n = js("fetch('/api/suhbatlar?bot=%d', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.json()).then(d => d.sanoq.oqilmagan)" % BOT)
    belgi("o'qilmagan suhbatlar soni oyna sarlavhasida (vazifalar panelida) ko'rinadi", isinstance(n, int) and n > 0
          and kut(lambda: any(t.startswith("Bot oynasi (%d)" % n) for _, t in oynalar(q.pid)), 6) is True, "%s; %s" % (n, [t for _, t in oynalar(q.pid)]))
    j = js("(() => { const r = document.querySelectorAll('#royxat .qator')[2].getBoundingClientRect(); return [r.left + 60, r.top + 20]; })()")
    if isinstance(j, list):
        ong = [("Input.dispatchMouseEvent", {"type": t, "x": j[0], "y": j[1], "button": "right", "clickCount": 1}) for t in ("mousePressed", "mouseReleased")]
        esc = [("Input.dispatchKeyEvent", {"type": t, "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27}) for t in ("keyDown", "keyUp")]
        KM = "new Promise(r => setTimeout(() => r([...document.querySelectorAll('.km button')].map(b => b.textContent)), 400))"
        v1, v2 = js(KM, ong), js(KM, esc)
    else:
        v1 = v2 = None
    belgi("suhbat ustida o'ng tugma: ilovaning menyusi chiqadi, Esc yopadi", isinstance(v1, list) and "Qadash" in v1 and "Arxivlash" in v1 and v2 == [], "%s / %s" % (v1, v2))
    # matn maydonida ham brauzerniki emas, o'zimizning menyu; «Qo'yish» oynada haqiqiy Ctrl+V ni bosadi. Hodisa to'xtatib qolinadi: nusxada nima turgani o'qilmaydi
    v = js("""(async () => { const q = document.querySelector('#q'), r = q.getBoundingClientRect(), kut = n => new Promise(r => setTimeout(r, n)); let turi = null, soni = 0;
      const ush = e => { e.preventDefault(); e.stopImmediatePropagation(); turi = [e.type, document.activeElement === q, ++soni]; }; window.addEventListener('paste', ush, true);
      const o = new MouseEvent('contextmenu', {bubbles: true, cancelable: true, button: 2, clientX: r.left + 20, clientY: r.top + 10}); q.dispatchEvent(o); await kut(120);
      const b = [...document.querySelectorAll('.km button')], m = b.map(x => x.querySelector('.kmt').textContent), t = b.find(x => x.textContent.startsWith("Qo'yish")); if (t) t.click();
      for (let i = 0; i < 60 && !turi; i++) await kut(50); await kut(300); window.removeEventListener('paste', ush, true); return [o.defaultPrevented, m, turi, q.value]; })()""")
    belgi("maydonda o'ng tugma: o'zbekcha menyu, «Qo'yish» oynada haqiqiy Ctrl+V ni bosadi", v == [True, ["Qo'yish"], ["paste", True, 1], ""], "%s" % v)
    v = js("navigator.permissions.query({name: 'clipboard-write'}).then(p => p.state)")
    belgi("nusxa olishga ruxsat bor (almashish buferiga tegilmadi)", v == "granted", "%s" % v)
    OQIM = "(async () => { try { const s = await navigator.mediaDevices.getUserMedia(%s); s.getTracks().forEach(t => t.stop()); return s.getTracks().length; } catch (e) { return e.name; } })()"
    v = [js(OQIM % "{audio: true}"), js(OQIM % "{video: true}"), js("new Promise(r => navigator.geolocation.getCurrentPosition(() => r('ochildi'), e => r(e.code)))")]
    belgi("mikrofon va kameraga ruxsat bor (sinovda soxtasi ishlatiladi), joylashuvga — yo'q", v == [1, 1, 1], "%s" % v)
    v = js("['video/mp4;codecs=avc1.42E01E,mp4a.40.2', 'audio/webm;codecs=opus'].map(t => MediaRecorder.isTypeSupported(t))")
    belgi("ilova oynasi MP4 video (dumaloq video uchun) va Opus ovoz (ovozli xabar uchun) yoza oladi", v == [True, True], "%s" % v)

    # 3) oyna <-> sahifa ko'prigi, sozlamalar
    k = yubor({"tur": "salom"})
    s0 = (k or [{}])[0] if isinstance(k, list) else {}
    belgi("«salom» → sozlamalar keladi", s0.get("tur") == "sozlama" and s0.get("versiya") == VERSIYA and s0.get("fonda") is True
          and s0.get("avto") is False, "%s" % (k,))
    js("chrome.webview.postMessage({tur: 'mavzu', qorongi: false, fon: '#f4f6f8'})")
    k = yubor({"tur": "sozla", "kalit": "bildir", "bot": str(BOT), "qiymat": "hamma"})
    s1 = (k or [{}])[0] if isinstance(k, list) else {}
    belgi("bildirishnoma rejimi saqlanadi", s1.get("bildir", {}).get(str(BOT)) == "hamma" and sozlama().get("bildir", {}).get(str(BOT)) == "hamma"
          and sozlama().get("mavzu_qorongi") is False and sozlama().get("mavzu_fon") == "#f4f6f8", "%s" % sozlama())
    k = yubor({"tur": "sozla", "kalit": "bildir", "bot": "abc", "qiymat": "<script>"})
    belgi("noto'g'ri qiymat qabul qilinmaydi", list(sozlama().get("bildir", {}).items()) == [(str(BOT), "hamma")])
    k = yubor({"tur": "sozla", "kalit": "avto", "qiymat": True})
    a1 = (k or [{}])[0].get("avto") if isinstance(k, list) and k else None
    k = yubor({"tur": "sozla", "kalit": "avto", "qiymat": False})
    a2 = (k or [{}])[0].get("avto") if isinstance(k, list) and k else None
    belgi("Windows bilan birga ochilish: yoqiladi va o'chadi", a1 is True and a2 is False, "%s / %s" % (a1, a2))

    # 3b) yangi ko'rinish ilova ichida: sozlamalar oynasi, mavzu, statistika, xabar bo'yicha qidiruv
    SOZ = """(async () => {
      const kut = ms => new Promise(r => setTimeout(r, ms));
      window.__xato = [];
      window.addEventListener('error', e => window.__xato.push(String(e.message)));
      window.addEventListener('unhandledrejection', e => window.__xato.push(String(e.reason)));
      document.querySelector('#botbosh button[title="Botlar va sozlamalar"]').click(); await kut(150);
      const m = [...document.querySelectorAll('#menyu button')];
      const chiqish = m.some(b => b.textContent === 'Ilovadan chiqish');
      m.find(b => b.textContent === 'Sozlamalar').click(); await kut(500);
      const s = document.querySelector('#sozq');
      const bolim = [...s.querySelectorAll('.sbolim h4')].map(h => h.textContent);
      const radio = () => [...document.querySelectorAll('#sozq input[type=radio]')];
      const tanlangan = radio().findIndex(r => r.checked);
      radio()[1].click(); await kut(600);                       // «Faqat yangi odam yozganda»
      const radio2 = radio().findIndex(r => r.checked);
      const kat = () => [...document.querySelectorAll('#sozq input[type=checkbox]')];
      const fonda0 = kat()[0].checked;
      kat()[0].click(); await kut(600);
      const fonda1 = kat()[0].checked;
      kat()[0].click(); await kut(600);
      const fonda2 = kat()[0].checked;
      [...document.querySelectorAll('#sozq .seg')].find(b => b.textContent === "Qorong'i").click(); await kut(400);
      const v = {chiqish, bolim, tanlangan, radio2, fonda0, fonda1, fonda2, mavzu: document.documentElement.dataset.mavzu,
        versiya: document.querySelector('#sozq .versiya').textContent, tugma: document.querySelectorAll('#sozq .sqator .tugma').length,
        radiolar: radio().length, obyekt: document.body.innerText.includes('[object ')};
      document.querySelector('#sozq .tugma.asosiy').click(); await kut(150);
      v.yopildi = !document.querySelector('#sozq');
      return v;
    })()"""
    v = js(SOZ)
    v = v if isinstance(v, dict) else {"__": v}
    belgi("sozlamalar oynasi: ilova bo'limlari, versiya, «Ilovadan chiqish»", v.get("chiqish") is True and [x.split(" — ")[0] for x in v.get("bolim") or []] == [
          "Ko'rinish", "Ilova", "Bildirishnomalar", "Javobsiz suhbatlar", "Kuzatuv so'zlari", "Yozishmalar tarixi", "Belgilar zaxirasi", "Ma'lumot", "Yuklangan rasm va fayllar"]
          and VERSIYA in v.get("versiya", "") and v.get("tugma") == 9 and v.get("yopildi") is True and v.get("radiolar") == 3
          and v.get("obyekt") is False, "%s" % (v.get("bolim") or v,))
    belgi("sozlamalar oynasidan: bildirishnoma rejimi va fonda ishlash saqlanadi", v.get("tanlangan") == 2 and v.get("radio2") == 1
          and (v.get("fonda0"), v.get("fonda1"), v.get("fonda2")) == (True, False, True)
          and sozlama().get("bildir", {}).get(str(BOT)) == "yangi" and sozlama().get("fonda") is True,
          "%s; fayl: %s" % ({k: v.get(k) for k in ("tanlangan", "radio2", "fonda0", "fonda1", "fonda2")}, sozlama().get("bildir")))
    yubor({"tur": "sozla", "kalit": "bildir", "bot": str(BOT), "qiymat": "hamma"})
    belgi("mavzu tanlansa oyna sarlavhasi rangi ham saqlanadi", v.get("mavzu") == "qorongi" and sozlama().get("mavzu_qorongi") is True
          and sozlama().get("mavzu_fon") == "#151a1f", "%s / %s" % (sozlama().get("mavzu_qorongi"), sozlama().get("mavzu_fon")))
    ST = """(async () => {
      const kut = ms => new Promise(r => setTimeout(r, ms));
      document.querySelector('#botbosh button[title="Statistika"]').click();
      for (let i = 0; i < 100 && !document.querySelector('#statb .hero'); i++) await kut(50);
      await kut(300);
      const b = document.querySelector('#statb');
      const st = {hero: b.querySelector('.heron') ? b.querySelector('.heron').textContent : null, kafel: b.querySelectorAll('.kafel').length,
        svg: b.querySelectorAll('svg.dgs').length, bitta: b.querySelectorAll('.kbitta').length, tq: b.querySelectorAll('.tq').length,
        obyekt: document.body.innerText.includes('[object ')};
      const q = document.querySelector('#q');
      q.value = 'rahmat'; q.dispatchEvent(new Event('input', {bubbles: true}));
      const tabT = () => { const t = document.querySelector('#qtab'); return t && !t.hidden ? t.textContent : ''; };
      for (let i = 0; i < 100 && (!tabT() || tabT().includes('\u2026')); i++) await kut(50);
      await kut(250);
      const tab = [...document.querySelectorAll('#qtab button')].map(t => t.textContent + (t.classList.contains('joriy') ? '*' : ''));
      const mark = document.querySelectorAll('#royxat mark').length;
      const r1 = document.querySelector('#royxat .qator');
      if (r1) r1.click();
      for (let i = 0; i < 80 && !document.querySelector('.xq.topilgan'); i++) await kut(50);
      const topilgan = !!document.querySelector('.xq.topilgan');
      q.value = ''; q.dispatchEvent(new Event('input', {bubbles: true}));
      await kut(400);
      return {st, tab, mark, topilgan, xato: window.__xato, xss: window.XSS === undefined, obyekt: st.obyekt || document.body.innerText.includes('[object ')};
    })()"""
    v = js(ST)
    v = v if isinstance(v, dict) else {"__": v, "st": {}}
    st = v.get("st") or {}
    belgi("ilova ichida statistika sahifasi chiziladi", st.get("hero") not in (None, "", "0") and st.get("kafel") == 4
          and (st.get("svg", 0) + st.get("bitta", 0)) >= 2 and st.get("tq", 0) > 0, "%s" % (st or v,))
    belgi("ilova ichida xabar matni bo'yicha qidiruv va topilgan xabarga o'tish", v.get("mark", 0) > 0 and v.get("topilgan") is True
          and any(t.startswith("Xabarlar") and t.endswith("*") for t in v.get("tab") or []), "%s, belgilangan %s" % (v.get("tab"), v.get("mark")))
    belgi("sahifada skript xatosi yo'q, begona matn kod sifatida ishlamagan, buzuq yozuv yo'q", v.get("xato") == [] and v.get("xss") is True
          and v.get("obyekt") is False, "%s" % (v.get("xato"),))

    # 3c) klaviatura: oynaning o'ziga tegishli tugmalar
    def tugma(kod, key, vk, mod=2):
        return [("Input.dispatchKeyEvent", {"type": t, "modifiers": mod, "key": key, "code": kod, "windowsVirtualKeyCode": vk}) for t in ("rawKeyDown", "keyUp")]


    ZUM = "new Promise(r => setTimeout(() => r(devicePixelRatio), 350))"
    z0 = js(ZUM)
    z = [js(ZUM, tugma("Equal", "=", 187)), js(ZUM, tugma("NumpadAdd", "+", 107)), js(ZUM, tugma("Digit0", "0", 48)), js(ZUM, tugma("Minus", "-", 189)), js(ZUM, tugma("Digit0", "0", 48))]
    belgi("Ctrl + − 0: yozuv kattalashadi, kichrayadi, asliga qaytadi", isinstance(z0, (int, float)) and all(isinstance(x, (int, float)) for x in z)
          and [round(x / z0, 2) for x in z] == [1.1, 1.25, 1.0, 0.9, 1.0], "%s %s" % (z0, z))
    v = js("new Promise(r => setTimeout(() => { const p = document.querySelector('#tugmalar'); r(p && [...p.querySelectorAll('h4')].map(h => h.textContent).pop()); }, 200))", tugma("F1", "F1", 112, 0))
    v2 = js("new Promise(r => setTimeout(() => r(!document.querySelector('#tugmalar')), 200))", tugma("Escape", "Escape", 27, 0))
    belgi("F1: tugmalar ro'yxati (oynaniki ham bor), Esc yopadi", v == "Oyna" and v2 is True, "%s %s" % (v, v2))
    asosiy = [hwnd for hwnd, t in oynalar(q.pid) if t.startswith("Bot oynasi")]
    js("1", tugma("KeyM", "m", 77))
    kich = bool(asosiy) and kut(lambda: u32.IsIconic(asosiy[0]), 5)
    if asosiy:
        u32.ShowWindow(asosiy[0], 4)                    # SW_SHOWNOACTIVATE: joyiga qaytadi, fokusni olmaydi
    belgi("Ctrl+M oynani kichraytiradi", bool(kich) and kut(lambda: not u32.IsIconic(asosiy[0]), 5) is True)

    # 4) bildirishnoma (oyna oldinda emas)
    hp = js("fetch('/api/suhbatlar?bot=%d&limit=5&tartib=eski', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.json()).then(d => d.qatorlar[3].peer)" % BOT)
    n0 = jurnal().count("bildirishnoma ko'rsatildi")
    js("fetch('/api/sinov_hodisa', {method: 'POST', headers: {'X-Bot-Oyna': '1', 'Content-Type': 'application/json'}, body: JSON.stringify("
       "{bot: %d, peer: %s, ism: 'Bot oynasi sinovi', matn: 'Bu sinov bildirishnomasi — e\\'tibor bermang', birinchi: true})}).then(r => r.status)" % (BOT, hp))
    belgi("yangi xabar → bildirishnoma chiqadi", kut(lambda: jurnal().count("bildirishnoma ko'rsatildi") == n0 + 1, 8) is True)
    k = yubor({"tur": "sinov_bos"})
    o1 = (k or [{}])[0] if isinstance(k, list) else {}
    ochildi = kut(lambda: js("localStorage.getItem('peer:%d')" % BOT) == str(hp)
                  and js("!!document.querySelector('#sbosh') && !document.querySelector('#statb')") is True, 6)
    belgi("bildirishnoma bosilsa o'sha suhbat ochiladi", isinstance(hp, int) and o1.get("tur") == "och" and o1.get("peer") == hp
          and ochildi is True, "peer %s; xabar %s" % (hp, o1))
    js("fetch('/api/sinov_hodisa', {method: 'POST', headers: {'X-Bot-Oyna': '1', 'Content-Type': 'application/json'}, body: JSON.stringify("
       "{bot: 555, peer: 78, ism: 'Boshqa bot', matn: 'x', birinchi: true})}).then(r => r.status)")
    time.sleep(2.5)
    belgi("bildirishnomasi o'chiq botdan — chiqmaydi", jurnal().count("bildirishnoma ko'rsatildi") == n0 + 1)
    # 4b) ichki qism o'zi so'ragan bildirishnoma (kuzatuv so'zi, «bot javob bermayapti»): rejim o'chiq bo'lsa ham chiqadi, bosilsa bo'limi ochiladi
    yubor({"tur": "sozla", "kalit": "bildir", "bot": str(BOT), "qiymat": "yoq"})
    hodisa = ("fetch('/api/sinov_hodisa', {method: 'POST', headers: {'X-Bot-Oyna': '1', 'Content-Type': 'application/json'}, body: JSON.stringify("
              "Object.assign({bot: %d, peer: %s, ism: 'Bot oynasi sinovi', matn: 'Bu sinov bildirishnomasi'}, %%s))}).then(r => r.status)" % (BOT, hp))
    js(hodisa % "{birinchi: true}")
    time.sleep(2.5)
    oddiy = jurnal().count("bildirishnoma ko'rsatildi") == n0 + 1
    js(hodisa % "{majbur: true, sarlavha: '@sinov javob bermayapti', bolim: 'javobsiz'}")
    chiqdi = kut(lambda: jurnal().count("bildirishnoma ko'rsatildi") == n0 + 2, 8)
    k = yubor({"tur": "sinov_bos"})
    o2 = (k or [{}])[0] if isinstance(k, list) else {}
    bolimda = kut(lambda: js("(document.querySelector('#bolim button.joriy') || {textContent: ''}).textContent.startsWith('Javobsiz')") is True, 6)
    belgi("ichki qism so'ragan bildirishnoma rejim o'chiq bo'lsa ham chiqadi; bosilsa «Javobsiz» bo'limi ochiladi",
          oddiy and chiqdi is True and o2.get("tur") == "och" and o2.get("bolim") == "javobsiz" and bolimda is True, "%s %s %s %s" % (oddiy, chiqdi, o2, bolimda))
    js("[...document.querySelectorAll('#bolim button')].find(b => b.textContent.startsWith('Hammasi')).click()")
    yubor({"tur": "sozla", "kalit": "bildir", "bot": str(BOT), "qiymat": "hamma"})

    # 5) yopish → fonda; birozdan keyin veb-oyna bo'shatiladi
    for hwnd, t in oynalar(q.pid):
        if t.startswith("Bot oynasi"):
            u32.PostMessageW(hwnd, 0x0112, 0xF060, 0)   # WM_SYSCOMMAND / SC_CLOSE — foydalanuvchi «X» ni bosgandek
    belgi("oyna yopilganda ilova fonda qoladi", kut(lambda: not oynalar(q.pid), 8) is True and q.poll() is None and tirik(dv)
          and "fonda ishlayapti" in jurnal())
    belgi("fonda: ichki qism ishlab turibdi", holat(port) == 403)
    belgi("fonda: veb-oyna bo'shatiladi", kut(lambda: not [n for _, n in bolalar(q.pid) if n == "msedgewebview2.exe"], 30) is True,
          "bolalar: %s" % [n for _, n in bolalar(q.pid)])

    # 6) ikkinchi marta ochish → yangi nusxa emas, o'sha oyna qaytadi
    t0 = time.time()
    q2 = och()
    kod2 = None
    try:
        kod2 = q2.wait(10)
    except subprocess.TimeoutExpired:
        q2.kill()
    belgi("ikkinchi nusxa ochilmaydi (darrov chiqadi)", kod2 == 0, "kod %s, %.1f s" % (kod2, time.time() - t0))
    belgi("birinchi oyna qayta ko'rinadi, sahifa yuklanadi", kut(lambda: oynalar(q.pid), 10) is not None and kut(sahifa_tayyor, 30) is not None
          and dvigatel(q.pid) == dv, "%.1f s" % (time.time() - t0))
    h = js("fetch('/api/holat', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.status)")
    belgi("qayta ochilgan oynada API ishlaydi", h == 200, "%s" % (h,))

    # 6b) Ctrl+W — «X» bosilgandek
    n0 = jurnal().count("fonda ishlayapti")
    js("1", tugma("KeyW", "w", 87))
    yopildi = kut(lambda: not oynalar(q.pid), 8) is True and q.poll() is None and jurnal().count("fonda ishlayapti") == n0 + 1
    q2 = och()
    try:
        q2.wait(10)
    except subprocess.TimeoutExpired:
        q2.kill()
    belgi("Ctrl+W oynani yopadi, ilova fonda qoladi va qayta ochiladi", yopildi and kut(lambda: oynalar(q.pid), 10) is not None and kut(sahifa_tayyor, 30) is not None)

    # 7) ichki qism qulasa — o'zi qayta ko'tariladi
    subprocess.run(["taskkill", "/PID", str(dv), "/F"], capture_output=True)
    dv2 = kut(lambda: (lambda p: p if p and p != dv and holat(port_oqi()) == 403 else None)(dvigatel(q.pid)), 30)
    belgi("ichki qism to'xtab qolsa, ilova uni qayta ishga tushiradi", dv2 is not None and "kutilmaganda to'xtadi" in jurnal(), "yangi PID %s" % dv2)
    h = kut(lambda: (lambda v: v if v == 200 else None)(js("fetch('/api/holat', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.status)")), 30)
    belgi("qayta ko'tarilgandan keyin oyna yana ishlaydi (yangi kalit)", h == 200, "%s" % (h,))

    # 8) chiqish
    t0 = time.time()
    js("chrome.webview.postMessage({tur: 'chiqish'})")
    kod = None
    try:
        kod = q.wait(20)
    except subprocess.TimeoutExpired:
        q.kill()
    belgi("«Chiqish»: ilova va ichki qism birga to'xtaydi", kod == 0 and kut(lambda: not tirik(dv2), 5) is True and holat(port_oqi()) is None,
          "kod %s, %.1f s" % (kod, time.time() - t0))
    belgi("oyna joyi sinov rejimida saqlanmaydi, jurnal bor", "oyna_x" not in sozlama() and "chiqish" in jurnal())

    # 8b) tashqaridan «yop» so'rovi (WM_CLOSE: vazifa dispetcheri, taskkill, yangilash) — «X» bilan fonga tushirilganidan keyin ham toza yopiladi
    q = och()
    dv = kut(lambda: dvigatel(q.pid) if holat(port_oqi()) == 403 else None, 30)
    kut(sahifa_tayyor, 30)
    asosiy = [hwnd for hwnd, t in oynalar(q.pid) if t.startswith("Bot oynasi")]
    for hwnd in asosiy:
        u32.PostMessageW(hwnd, 0x0112, 0xF060, 0)
    fon = kut(lambda: not oynalar(q.pid), 8) is True and q.poll() is None
    for hwnd in asosiy:
        u32.PostMessageW(hwnd, 0x0010, 0, 0)
    try:
        kod = q.wait(20)
    except subprocess.TimeoutExpired:
        kod = None
        q.kill()
    belgi("tashqi «yop» so'rovi: fondagi ilova ham toza yopiladi", fon and kod == 0 and dv is not None and kut(lambda: not tirik(dv), 5) is True, "kod %s" % kod)

    # 9) fonda boshlash (--fon): oyna yo'q, ichki qism ishlaydi; ikkinchi marta ochilganda oyna chiqadi
    q = och("--fon")
    dv = kut(lambda: dvigatel(q.pid) if holat(port_oqi()) == 403 else None, 30)
    time.sleep(1.5)
    belgi("--fon: oynasiz ishga tushadi", dv is not None and not oynalar(q.pid) and not [n for _, n in bolalar(q.pid) if n == "msedgewebview2.exe"],
          "bolalar: %s" % [n for _, n in bolalar(q.pid)])
    q2 = och()
    try:
        q2.wait(10)
    except subprocess.TimeoutExpired:
        q2.kill()
    belgi("--fon: yorliq bosilganda oyna ochiladi", kut(lambda: oynalar(q.pid), 10) is not None and kut(sahifa_tayyor, 30) is not None)
    js("chrome.webview.postMessage({tur: 'chiqish'})")
    try:
        kod = q.wait(20)
    except subprocess.TimeoutExpired:
        kod = None
        q.kill()
    belgi("--fon: chiqish", kod == 0 and kut(lambda: not tirik(dv), 5) is True, "kod %s" % kod)


def nusxada():
    global EXE
    # 10) Telegram'siz sinash uchun ilovaning nusxasi: unda bot ulangan deb ko'rsatiladi, «yuk» fayli bo'lsa — 2 ta fayl yuborilyapti deyiladi
    NUSXA = PAPKA + "_ilova"
    shutil.rmtree(NUSXA, ignore_errors=True)
    shutil.copytree(os.path.dirname(EXE), NUSXA, ignore=shutil.ignore_patterns("__pycache__", "api.txt"))
    for nom, asl_q, yangi_q in (("ilova.py", "sum(b.yub_faol() for b in il.botlar.values())", 'int(os.path.exists(os.path.join(il.data, "yuk")) and 2)'),
                                ("ilova.py", "sum(len(b._yk_vaz) for b in il.botlar.values())", 'int(os.path.exists(os.path.join(il.data, "olish")) and 3)'),
                                ("tg.py", '"holat": self.holat, "xato": self.xato,', '"holat": "tayyor", "xato": None,')):
        yol = os.path.join(NUSXA, "kod", nom)
        with open(yol, encoding="utf-8") as f:
            kodi = f.read()
        assert kodi.count(asl_q) == 1, nom
        with open(yol, "w", encoding="utf-8", newline="\n") as f:
            f.write(kodi.replace(asl_q, yangi_q))
    with open(os.path.join(NUSXA, "kod", "api.txt"), "w") as f:       # to'qilgan kalit: sessiya yo'q, Telegram'ga ulanilmaydi
        f.write("12345\n" + "0" * 32)
    EXE = os.path.join(NUSXA, "Bot oynasi.exe")

    # 10a) ovozli xabar: haqiqiy oynada yozish, tinglash, o'chirish; fonga tushganda yozish to'xtaydi, yozilgani yo'qolmaydi
    q = och()
    kut(sahifa_tayyor, 40)
    UI = """(async () => { const ms = n => new Promise(r => setTimeout(r, n)), q = s => document.querySelector(s), kut = async f => { for (let i = 0; i < 120; i++) { const r = f(); if (r) return r; await ms(50); } return null; };
      const yozib = async n => { q('#ovozt').click(); await kut(() => q('.ovozn')); await ms(n); };
      const suhbat = async () => { await kut(() => q('#royxat .qator')); for (const e of [...document.querySelectorAll('#royxat .qator')].slice(0, 9)) { e.click(); await kut(() => q('#xabarlar .xq')); await ms(250); if (q('#ovozt')) return; } };      // yozsa bo'ladigan suhbat
      %s })()"""
    v = js(UI % """await suhbat(); await yozib(1500); [...document.querySelectorAll('.ovozq button')].find(b => b.textContent === "To'xtatish").click();
      const a = await kut(() => q('.ovozq audio')); if (!a) return document.body.innerText.slice(-200); await kut(() => a.duration > 0); const d = a.duration; q('.ovozq .ikon').click(); await kut(() => !q('.ovozq')); return [d, !q('.ovozq'), !!q('#matn')];""")
    belgi("ilova oynasida ovoz yoziladi, tinglab ko'riladi va o'chadi", isinstance(v, list) and 1 < v[0] < 4 and v[1:] == [True, True], "%s" % v)
    HOL = "[document.hidden, !!document.querySelector('.ovozn'), !!document.querySelector('.ovozq audio')]"
    v0 = js(UI % "await yozib(1200); return %s;" % HOL)
    for hwnd, t in oynalar(q.pid):
        u32.PostMessageW(hwnd, 0x0112, 0xF060, 0)
    kut(lambda: not oynalar(q.pid), 8)
    time.sleep(5)
    v1 = js(HOL)
    belgi("fonda: ovoz yozish to'xtaydi, yozilgani yo'qolmaydi — u turganda sahifa yopilmaydi", v0 == [False, True, False] and v1 == [True, False, True], "%s %s" % (v0, v1))
    q2 = och()
    q2.wait(10)
    kut(lambda: oynalar(q.pid), 10)
    time.sleep(0.5)
    v1 = js(HOL)
    v2 = [bool(u32.IsWindowVisible(x)) for x in veb_oynalar(oynalar(q.pid)[0][0])]
    belgi("qayta ochilganda sahifa va yozilgan ovoz joyida", v1 == [False, False, True] and v2 and all(v2), "%s %s" % (v1, v2))
    js(UI % "q('.ovozq .ikon').click(); await kut(() => !q('.ovozq')); return 1;")
    for hwnd, t in oynalar(q.pid):
        u32.PostMessageW(hwnd, 0x0112, 0xF060, 0)
    kut(lambda: not oynalar(q.pid), 8)
    belgi("ovoz o'chirilgach veb-oyna odatdagidek bo'shatiladi", kut(lambda: not [n for _, n in bolalar(q.pid) if n == "msedgewebview2.exe"], 30) is True)
    q2 = och()
    q2.wait(10)
    kut(sahifa_tayyor, 30)
    js("chrome.webview.postMessage({tur: 'chiqish'})")
    try:
        q.wait(20)
    except subprocess.TimeoutExpired:
        q.kill()

    # 10b) fayl yuborilayotganda yoki yuborilmagan ovoz turganda chiqish: avval so'raladi
    with open(os.path.join(PAPKA, "yuk"), "w") as f:
        f.write("x")
    with open(os.path.join(PAPKA, "sozlama.json"), "w", encoding="utf-8") as f:
        json.dump({"fon_aytildi": True, "fonda": False}, f)
    q = och()
    tayyor = kut(sahifa_tayyor, 40)
    hw = [w for w, _ in oynalar(q.pid)]
    for w in hw:
        u32.PostMessageW(w, 0x0112, 0xF060, 0)                  # «X» (fonda qolish o'chirilgan — chiqish degani)
    soraldi = kut(lambda: "chiqishdan oldin so'raldi: 2" in jurnal(), 8)
    time.sleep(0.5)
    turibdi = q.poll() is None and bool(oynalar(q.pid))
    os.replace(os.path.join(PAPKA, "yuk"), os.path.join(PAPKA, "olish"))       # endi fayl yuklab olinyapti
    for w in hw:
        u32.PostMessageW(w, 0x0112, 0xF060, 0)
    soraldi4 = kut(lambda: "chiqishdan oldin so'raldi: olish 3" in jurnal(), 8)
    os.remove(os.path.join(PAPKA, "olish"))
    js(UI % "await suhbat(); await yozib(1200); return 1;")
    for w in hw:
        u32.PostMessageW(w, 0x0112, 0xF060, 0)
    soraldi2 = kut(lambda: "chiqishdan oldin so'raldi: band" in jurnal(), 8)
    js(UI % "[...document.querySelectorAll('.ovozq button')].find(b => b.textContent === \"To'xtatish\").click(); await kut(() => q('.ovozq audio')); q('.ovozq .ikon').click(); await kut(() => !q('.ovozq')); return 1;")
    time.sleep(0.3)
    # dumaloq video: ilova oynasining o'zida (WebView2) soxta kameradan yoziladi; tayyor turgani ham chiqishdan oldin so'raladi
    n_band = jurnal().count("chiqishdan oldin so'raldi: band")
    dv = js(UI % """const asl = URL.createObjectURL.bind(URL); URL.createObjectURL = b => { window.__b = b; return asl(b); };
      q('#qosht').click(); const b = await kut(() => [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Dumaloq video\u2026')); if (!b) return 'menyuda topilmadi'; b.click();
      await kut(() => q('#dvq')); q('#dvkam').click(); if (!await kut(() => !q('#dvyoz').hidden)) return 'kamera: ' + q('#dvx').textContent + ' | ' + q('#dvholat').textContent;
      q('#dvyoz').click(); await ms(1800); q('#dvtox').click(); if (!await kut(() => !q('#dvyub').disabled)) return 'yozish: ' + q('#dvx').textContent + ' | ' + q('#dvholat').textContent;
      URL.createObjectURL = asl; const el = q('#dvdoira video'), a = new Uint8Array(await window.__b.arrayBuffer()), d = new DataView(a.buffer), nom = p => String.fromCharCode(a[p + 4], a[p + 5], a[p + 6], a[p + 7]);
      await kut(() => el.readyState >= 1 && isFinite(el.duration)); return [nom(0), nom(d.getUint32(0)), el.videoWidth, el.videoHeight, el.duration > 1 && el.duration < 4, q('#dvholat').textContent.slice(0, 7)];""")
    for w in hw:
        u32.PostMessageW(w, 0x0112, 0xF060, 0)
    soraldi3 = kut(lambda: jurnal().count("chiqishdan oldin so'raldi: band") > n_band, 8)
    js(UI % "[...document.querySelectorAll('#dvq .oynat button')].find(b => b.textContent === 'Bekor qilish').click(); await kut(() => !q('#dvq')); return 1;")
    time.sleep(0.3)
    for w in hw:
        u32.PostMessageW(w, 0x0112, 0xF060, 0)
    try:
        kod = q.wait(20)
    except subprocess.TimeoutExpired:
        kod = None
        q.kill()
    shutil.rmtree(NUSXA, ignore_errors=True)
    belgi("fayl yuborilayotganda chiqilsa avval so'raladi, tugagach oddiy chiqadi", bool(tayyor and soraldi) and turibdi and kod == 0, "%s %s kod %s" % (soraldi, turibdi, kod))
    belgi("fayl yuklab olinayotganda ham chiqishdan oldin so'raladi", soraldi4 is True, "%s" % soraldi4)
    belgi("yuborilmagan ovoz yoki saqlanmagan tahrir bo'lsa ham chiqishdan oldin so'raladi", soraldi2 is True, "%s" % soraldi2)
    belgi("ilova oynasida dumaloq video kameradan yoziladi va oddiy MP4 bo'lib tayyor bo'ladi (sinovda soxta kamera)", dv == ["ftyp", "moov", 384, 384, True, "Tayyor:"], "%s" % dv)
    belgi("tayyor dumaloq video turganda ham chiqishdan oldin so'raladi", soraldi3 is True, "%s" % soraldi3)


def fayl():
    """Tarix fayli bosilganda ilova ochiladi: yopiq, ochiq, fonda turganda; fayl turi Windows'da ilovaga bog'lanadi."""
    import winreg
    sys.path.insert(0, _LOYIHA)
    import tarix
    # «boshqa kompyuter»: ikkinchi bot va undan olingan tarix fayli
    chet, uy = PAPKA + "_chet", PAPKA + " «uy» fayllari"
    for p in (chet, uy):
        shutil.rmtree(p, ignore_errors=True)
        os.makedirs(p)
    subprocess.run([PY, "-X", "utf8", os.path.join(BU, "sinov_baza.py"), chet, "25", "300"], capture_output=True)
    os.replace(os.path.join(chet, "%d.db" % BOT), os.path.join(chet, "%d.db" % (BOT + 1)))
    toza = os.path.join(uy, "Uydagi bot tarixi (1) — нусха.bottarix")
    tarix.saqla(toza, [(BOT + 1, os.path.join(chet, "%d.db" % (BOT + 1)), {"id": BOT + 1, "ism": "Uydagi bot", "username": "uydagi_bot"}, chet)], VERSIYA)
    boshqa = os.path.join(uy, "rasm.jpg")
    with open(boshqa, "wb") as f:
        f.write(b"x")

    def oynacha(ichida, s=25):
        """Ochilgan oynachaning sarlavhasi, ichidagi botlar va matni (matnida `ichida` bo'lsa)."""
        def f():
            v = js("(() => { const p = document.querySelector('.txp'); return p && [p.querySelector('h3').textContent, [...p.querySelectorAll('.txq1 .txi b')].map(e => e.textContent), p.querySelector('.oynai').innerText]; })()")
            return v if isinstance(v, list) and ichida in v[2] else None
        return kut(f, s)

    def yana(*a, **k):
        """Ikkinchi nusxa: fayl bosilgandagidek ochiladi. Qaytaradi: chiqish kodi, necha soniyada."""
        t0 = time.time()
        p = subprocess.Popen([EXE, "--sinov", "--data", PAPKA] + list(a), **k)
        try:
            return p.wait(12), round(time.time() - t0, 1)
        except subprocess.TimeoutExpired:
            p.kill()
            return None, 12

    def yop_x(q):
        for hwnd, t in oynalar(q.pid):
            u32.PostMessageW(hwnd, 0x0112, 0xF060, 0)
        return kut(lambda: not oynalar(q.pid), 8) is True

    BEKOR = "document.querySelectorAll('.txp').forEach(p => p._yop()); 1"
    NOM, BOR = os.path.basename(toza), "ta xabari bor: faqat yo'qlari qo'shiladi"      # BOR — fayl ko'rib bo'lingan, ichidagi bot chiqqan

    # 1) ilova yopiq: fayl bosilganda ochiladi va ichidagi bot darrov ko'rinadi
    q = och(toza)
    v = oynacha("yangi bot bo'lib qo'shiladi", 45)
    belgi("ilova yopiq turganda fayl bosilsa: ochiladi va fayl ichidagi bot ko'rinadi", v is not None and v[:2] == ["Tarix faylini ochish", ["Uydagi bot"]] and NOM in v[2], "%s" % (v,))
    js("[...document.querySelectorAll('.txp button')].find(b => b.textContent === \"Yozishmalarni qo'shish\").click()")
    v = oynacha("ta xabar qo'shildi")
    h = js("fetch('/api/holat', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.json()).then(d => d.botlar.map(b => b.id))")
    belgi("yozishmalar qo'shiladi, faylning asli joyida qoladi", v is not None and h == [BOT, BOT + 1] and os.path.getsize(toza) > 1000 and os.listdir(os.path.join(PAPKA, "vaqtincha")) == [], "%s %s" % (h, (v or [""])[0]))
    js(BEKOR)

    # 2) ilova ochiq: yangi nusxa ochilmaydi, fayl shu oynada ko'rinadi (nisbiy yo'l ham)
    k, s = yana(NOM, cwd=uy)
    v = oynacha(BOR)
    belgi("ilova ochiq turganda: yangi nusxa ochilmaydi, fayl shu oynada ko'rinadi", k == 0 and s < 5 and v is not None and NOM in v[2], "kod %s, %.1f s; %s" % (k, s, v))
    k, s = yana(boshqa)
    v = oynacha("«rasm.jpg» tarix fayli emas")
    belgi("boshqa turdagi fayl berilsa sababi aytiladi", k == 0 and v is not None, "%s" % (v,))
    js(BEKOR)

    # 3) fonda: oyna qaytadi; veb-oyna bo'shatilgan bo'lsa ham
    f1 = yop_x(q)
    k, _ = yana(toza)
    v = oynacha(BOR)
    belgi("fonda turganda fayl bosilsa oyna qaytadi va fayl ko'rinadi", f1 and k == 0 and v is not None and bool(oynalar(q.pid)))
    js(BEKOR)
    f1 = yop_x(q)
    bosh = kut(lambda: not [n for _, n in bolalar(q.pid) if n == "msedgewebview2.exe"], 30)
    k, _ = yana(toza)
    v = oynacha(BOR, 40)
    belgi("veb-oyna xotiradan bo'shatilgan bo'lsa ham", f1 and bosh is True and k == 0 and v is not None and bool(oynalar(q.pid)))
    js("chrome.webview.postMessage({tur: 'chiqish'})")
    try:
        k = q.wait(20)
    except subprocess.TimeoutExpired:
        k = None
        q.kill()

    # 4) ilova hozirgina ochilayotgan payt; shu ishga tushishda fayl turi ham bog'lanadi (sinovda boshqa nom bilan)
    ILDIZ = r"Software\Classes" + "\\"

    def oqi(yol, nom=""):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ILDIZ + yol) as x:
                return winreg.QueryValueEx(x, nom)[0]
        except OSError:
            return None

    def tozala():
        for y in (r".bottarixsinov\OpenWithProgids", ".bottarixsinov", r"BotOynasi.TarixSinov\shell\open\command", r"BotOynasi.TarixSinov\shell\open", r"BotOynasi.TarixSinov\shell",
                  r"BotOynasi.TarixSinov\DefaultIcon", "BotOynasi.TarixSinov"):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, ILDIZ + y)
            except OSError:
                pass

    tozala()
    haqiqiy = (oqi(".bottarix"), oqi(r"BotOynasi.Tarix\shell\open\command"))
    belgi("oddiy sinovda fayl turi bog'lanmaydi", oqi(".bottarixsinov") is None and "bog'landi" not in jurnal())
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ILDIZ + r"BotOynasi.TarixSinov\shell\open\command") as x:      # ilova avval boshqa papkada turgan
        winreg.SetValueEx(x, "", 0, winreg.REG_SZ, '"C:\\eski joy\\Bot oynasi.exe" "%1"')
    q = och("--tur")
    k, _ = yana(toza)
    v = oynacha(BOR, 45)
    belgi("ilova ochilayotgan payt bosilgan fayl ham yo'qolmaydi", k == 0 and v is not None and q.poll() is None)
    js(BEKOR)
    kut(lambda: "bog'landi" in jurnal(), 5)
    v = [oqi(".bottarixsinov"), oqi(r".bottarixsinov\OpenWithProgids", "BotOynasi.TarixSinov"), oqi("BotOynasi.TarixSinov"), oqi(r"BotOynasi.TarixSinov\DefaultIcon"), oqi(r"BotOynasi.TarixSinov\shell\open\command")]
    belgi("fayl turi Windows'da ilovaga bog'lanadi, eski joyi to'g'rilanadi; haqiqiysiga sinov tegmaydi", v == ["BotOynasi.TarixSinov", "", "Bot oynasi tarix fayli", EXE + ",0", '"%s" --sinov --data "%s" "%%1"' % (EXE, PAPKA)]
          and (oqi(".bottarix"), oqi(r"BotOynasi.Tarix\shell\open\command")) == haqiqiy, "%s" % v)
    sinovli = os.path.join(uy, "Windows orqali.bottarixsinov")
    shutil.copyfile(toza, sinovli)
    os.startfile(sinovli)                               # Windows'ning o'zi ochadi: papkada ikki marta bosilgandagidek
    v = oynacha("«Windows orqali.bottarixsinov»")
    belgi("fayl Windows orqali ochilganda ilovaga yetib keladi", v is not None, "%s" % (v,))
    js("chrome.webview.postMessage({tur: 'chiqish'})")
    try:
        k = q.wait(20)
    except subprocess.TimeoutExpired:
        k = None
        q.kill()
    q = och("--tur")
    kut(sahifa_tayyor, 40)
    time.sleep(1)
    belgi("keyingi ochilishda qayta yozilmaydi; sahifada xato yo'q", k == 0 and jurnal().count("bog'landi") == 1 and "xato" not in jurnal() and "berilmadi" not in jurnal(), jurnal()[-300:].replace("\n", " | "))
    js("chrome.webview.postMessage({tur: 'chiqish'})")
    try:
        q.wait(20)
    except subprocess.TimeoutExpired:
        q.kill()
    tozala()
    for p in (chet, uy):
        shutil.rmtree(p, ignore_errors=True)


for nom, ish in (("asosiy", asosiy), ("nusxada", nusxada), ("fayl", fayl)):
    if QISM in (None, nom):
        ish()
print("NATIJA: %d/%d" % (sum(OK), len(OK)))
