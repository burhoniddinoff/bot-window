# -*- coding: utf-8 -*-
"""Ilova oynasini (exe) sun'iy ma'lumotda, ekrandan tashqarida ochib, sahifalarni rasmga oladi (CDP orqali).
Ishlatish: python qobiq_rasm.py <papka> <rasmlar papkasi> [--yangi]"""
import asyncio
import base64
import json
import os
import subprocess
import sys
import time

import aiohttp

BU = os.path.dirname(os.path.abspath(__file__))
papka, chiq = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
manba = open(os.path.join(BU, "qobiq_sinov.py"), encoding="utf-8").read().split(
    "# ---------------------------------------------------------------- tayyorlash")[0]
yangi = "--yangi" in sys.argv
sys.argv = ["x", papka]
g = {"__name__": "yordamchi", "__file__": os.path.join(BU, "qobiq_sinov.py")}
exec(compile(manba, "qobiq_sinov_bosh", "exec"), g)
CDP = g["CDP"]
os.makedirs(chiq, exist_ok=True)

if yangi or not os.path.exists(os.path.join(papka, "1000000001.db")):
    import shutil
    shutil.rmtree(papka, ignore_errors=True)
    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(BU, "sinov_baza2.py"), papka], capture_output=True)
    print(r.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
    with open(os.path.join(papka, "sozlama.json"), "w", encoding="utf-8") as f:
        json.dump({"fon_aytildi": True}, f)


async def _rasm(nom):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as s:
        async with s.get("http://127.0.0.1:%d/json" % CDP) as r:
            tl = await r.json()
        t = [x for x in tl if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
        async with s.ws_connect(t[0]["webSocketDebuggerUrl"], max_msg_size=0) as ws:
            await ws.send_json({"id": 1, "method": "Page.captureScreenshot", "params": {"format": "png"}})
            async for m in ws:
                d = json.loads(m.data)
                if d.get("id") == 1:
                    with open(os.path.join(chiq, nom), "wb") as f:
                        f.write(base64.b64decode(d["result"]["data"]))
                    return os.path.getsize(os.path.join(chiq, nom))


def rasm(nom):
    try:
        return asyncio.run(_rasm(nom))
    except Exception as e:
        return "olinmadi: %r" % (e,)


KUT = "const kut = ms => new Promise(r => setTimeout(r, ms));"
QADAMLAR = [
    # (rasm nomi, undan oldin bajariladigan skript)
    ("1_suhbat.png", """(async () => { %s
        window.__xato = [];
        window.addEventListener('error', e => window.__xato.push(String(e.message)));
        window.addEventListener('unhandledrejection', e => window.__xato.push(String(e.reason)));
        const q = document.querySelector('#q');
        q.value = 'Uzun Suhbat'; q.dispatchEvent(new Event('input', {bubbles: true}));
        for (let i = 0; i < 60 && document.querySelectorAll('#royxat .qator').length !== 1; i++) await kut(100);
        const r = document.querySelector('#royxat .qator'); if (r) r.click();
        await kut(900);
        q.value = ''; q.dispatchEvent(new Event('input', {bubbles: true}));
        await kut(900);
        return {qator: document.querySelectorAll('#royxat .qator').length, xabar: document.querySelectorAll('.xq').length,
          holat: (document.querySelector('.holat') || {}).textContent || null, mavzu: document.documentElement.dataset.mavzu || 'tizim'};
      })()""" % KUT),
    ("2_statistika.png", """(async () => { %s
        document.querySelector('#botbosh button[title="Statistika"]').click();
        for (let i = 0; i < 100 && !document.querySelector('#statb .hero'); i++) await kut(50);
        await kut(700);
        const b = document.querySelector('#statb');
        return {hero: b.querySelector('.hero').innerText, kafel: [...b.querySelectorAll('.kafel')].map(k => k.innerText.replace(/\\n/g, ' | ')),
          kenglik: [document.documentElement.scrollWidth, innerWidth, innerHeight]};
      })()""" % KUT),
    ("3_statistika_past.png", """(async () => { %s
        const b = document.querySelector('#statb'); b.scrollTop = b.scrollHeight; await kut(500);
        return {balandlik: b.scrollHeight};
      })()""" % KUT),
    ("4_sozlamalar.png", """(async () => { %s
        document.querySelector('#botbosh button[title="Botlar va sozlamalar"]').click(); await kut(150);
        [...document.querySelectorAll('#menyu button')].find(b => b.textContent === 'Sozlamalar').click(); await kut(600);
        return {matn: document.querySelector('#sozq').innerText};
      })()""" % KUT),
    ("5_qorongi.png", """(async () => { %s
        [...document.querySelectorAll('#sozq .seg')].find(b => b.textContent === "Qorong'i").click(); await kut(300);
        document.querySelector('#sozq .tugma.asosiy').click(); await kut(300);
        const b = document.querySelector('#statb'); if (b) b.scrollTop = 0; await kut(600);
        return {mavzu: document.documentElement.dataset.mavzu, xato: window.__xato};
      })()""" % KUT),
    ("6_qorongi_suhbat.png", """(async () => { %s
        document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); await kut(700);
        return {stat: !!document.querySelector('#statb'), xabar: document.querySelectorAll('.xq').length, xato: window.__xato};
      })()""" % KUT),
]

q = g["och"]()
try:
    print("sahifa:", g["kut"](g["sahifa_tayyor"], 40))
    time.sleep(2.0)
    for nom, skript in QADAMLAR:
        v = g["js"](skript)
        print(nom, json.dumps(v, ensure_ascii=False)[:900], "→", rasm(nom))
    # keyingi sinovlar uchun mavzuni «tizimdagidek» ga qaytaramiz
    g["js"]("localStorage.removeItem('mavzu')")
finally:
    g["js"]("chrome.webview.postMessage({tur: 'chiqish'})")
    try:
        q.wait(20)
    except Exception:
        q.kill()
    print("chiqish kodi:", q.poll())
