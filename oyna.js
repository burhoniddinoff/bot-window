'use strict';
/* Bot oynasi — interfeys. Begona odamlar yozgan matnlar ko'rsatiladi, shuning uchun
   hamma narsa DOM orqali (textContent) quriladi, innerHTML ishlatilmaydi. */
(() => {
const OYLAR = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];
const TUR = { photo: 'Rasm', video: 'Video', round: 'Video xabar', voice: 'Ovozli xabar', audio: 'Audio',
  file: 'Fayl', sticker: 'Stiker', gif: 'GIF', contact: 'Kontakt', geo: 'Joylashuv', poll: "So'rovnoma",
  dice: 'Zar', invoice: "To'lov hisobi", game: "O'yin", other: 'Xabar' };
const TARTIB = [['oxirgi', 'Oxirgi yozganlar'], ['yangi', 'Yangi kelganlar'], ['eski', 'Eng eski kelganlar'], ['kop', "Ko'p yozganlar"]];
const OYQ = ['yan', 'fev', 'mar', 'apr', 'may', 'iyn', 'iyl', 'avg', 'sen', 'okt', 'noy', 'dek'];
const DAVRLAR = [[7, '7 kun'], [30, '30 kun'], [90, '90 kun'], [0, 'Hammasi']];
const BILDIR = [['yoq', "O'chiq"], ['yangi', 'Faqat yangi odam yozganda'], ['hamma', 'Har bir xabarda']];
const MAVZULAR = [['tizim', 'Tizimdagidek'], ['yorug', "Yorug'"], ['qorongi', "Qorong'i"]];
const JV_OGOH = [[0, "O'chiq"], [2, '2 daqiqa'], [5, '5 daqiqa'], [15, '15 daqiqa'], [60, '1 soat']];      // bot shuncha javob bermasa ogohlantirish
const JIMLIK = [[3600, '1 soatga'], [28800, '8 soatga'], [86400, '1 kunga'], [604800, '1 haftaga'], [0, 'Doimiy']];
const TILLAR = { uz: "O'zbekcha", ru: 'Ruscha', en: 'Inglizcha', tr: 'Turkcha', kk: 'Qozoqcha', ky: "Qirg'izcha", tg: 'Tojikcha',
  tk: 'Turkmancha', az: 'Ozarbayjoncha', uk: 'Ukraincha', be: 'Belaruscha', de: 'Nemischa', fr: 'Fransuzcha', es: 'Ispancha',
  it: 'Italyancha', pt: 'Portugalcha', ar: 'Arabcha', fa: 'Forscha', hi: 'Hindcha', ko: 'Koreyscha', ja: 'Yaponcha', zh: 'Xitoycha' };
const tilNom = k => { const t = TILLAR[String(k).slice(0, 2).toLowerCase()]; return t ? t + ' (' + k + ')' : String(k); };
const qobiq = window.chrome && window.chrome.webview ? window.chrome.webview : null;   // ilova oynasi (exe) ichida ochilganmi

// ---------------------------------------------------------------- kutilmagan xatolar ilova jurnaliga yoziladi
// (aks holda oynadagi nosozlik hech qayerda iz qoldirmaydi; sahifa ochilgandan beri ko'pi bilan 20 ta)
let xatoN = 0;
function xatoYoz(matn, joy) {
  if (++xatoN > 20) return;
  try {
    fetch('/api/jurnal', { method: 'POST', headers: { 'X-Bot-Oyna': '1', 'Content-Type': 'application/json' }, keepalive: true,
      body: JSON.stringify({ matn: String(matn).slice(0, 500), joy: String(joy || '').slice(0, 200) }) }).catch(() => {});
  } catch (e) { /* jurnalga yozib bo'lmadi: muhim emas */ }
}
window.addEventListener('error', e => {
  // rasm yuklanmagani kabi hodisalarda matn bo'lmaydi; «ResizeObserver loop» — brauzerning zararsiz ogohlantirishi
  if (e.message && !/ResizeObserver loop/.test(e.message)) xatoYoz(e.message, (e.filename || '').split('/').pop() + ':' + e.lineno + ':' + e.colno);
});
window.addEventListener('unhandledrejection', e => {
  const r = e.reason;
  if (r && (r.aloqa || r.name === 'AbortError')) return;          // ilova bilan aloqa uzilgani yoki bekor qilingan so'rov — xato emas
  xatoYoz((r && r.message) || r, r && r.stack ? String(r.stack).split('\n').slice(1, 3).join(' | ').replace(/https?:\/\/[^/]+\//g, '') : '');
});

// ---------------------------------------------------------------- mavzu (yorug' / qorong'i)
const mq = window.matchMedia('(prefers-color-scheme: dark)');
function mavzuOl() { const v = localStorage.getItem('mavzu'); return v === 'yorug' || v === 'qorongi' ? v : 'tizim'; }
function mavzuAyt() {
  // ilova oynasi sarlavhasi ham shu rangga kiradi
  if (!qobiq) return;
  const v = mavzuOl(), qorongi = v === 'qorongi' || (v === 'tizim' && mq.matches);
  const fon = getComputedStyle(document.documentElement).getPropertyValue('--sirt').trim();
  qobiq.postMessage({ tur: 'mavzu', qorongi, fon: /^#[0-9a-f]{6}$/i.test(fon) ? fon : (qorongi ? '#151a1f' : '#ffffff') });
}
function mavzuQoy(v) {
  if (v === 'tizim') { localStorage.removeItem('mavzu'); delete document.documentElement.dataset.mavzu; }
  else { localStorage.setItem('mavzu', v); document.documentElement.dataset.mavzu = v; }
  mavzuAyt();
}
if (mavzuOl() !== 'tizim') document.documentElement.dataset.mavzu = mavzuOl();
mq.addEventListener('change', mavzuAyt);

const davr0 = localStorage.getItem('davr');
const S = { botlar: [], api: true, versiya: '', bot: null, rev: 0, holat: null, xato: null, qayta: 0, men: null, skan: null, stat: null,
  q: '', qtur: 'odam', xq: [], xjami: 0, tartib: 'oxirgi', qator: [], jami: 0,
  peer: null, suhbat: null, xabar: [], yana: false, uzilgan: false, nishon: null,
  tur: 'hammasi', sanoq: null,       // ro'yxat bo'limi (hammasi | oqilmagan | arxiv | jild:N) va bo'limlardagi sonlar
  tanlov: null,                      // bir nechta suhbat tanlash rejimi: Map(peer -> qator) yoki null
  javobga: null, chek: null,         // javob berilayotgan xabar; «O'qilmagan xabarlar» chizig'i (shu id dan keyin)
  uzat: null,                        // shu suhbatga uzatilayotgan xabar: { bot, peer, kimdan, kim, x, yashir, ketyapti }
  topil: null,                       // qidiruvda topilgan so'z: { re, id } — xabar ichida sariq bilan belgilanadi
  tahrir: null,                      // tahrirlanayotgan xabar: { bot, peer, x, t: hozirgi matni, e: bezagi, t0, e0, ketyapti }
  tayyor: null,                      // tayyor javoblar: [{ id, nom, matn, ent }]
  yub: [],                           // ketayotgan va yuborilmay qolgan rasm/fayllar
  yuk: [], papka: '',                // kompyuterga yuklanayotgan va yuklangan fayllar (hamma botlarniki); ular tushadigan papka
  sahifa: null, davr: davr0 != null && DAVRLAR.some(([k]) => k === Number(davr0)) ? Number(davr0) : 30, statd: null, statXato: null, soz: null };
let avlod = 0, royxatTok = 0, eskiYuk = false, royxatYuk = false, qidirT = null, holatSig = '';
let statOldin = null, kutBekor = null;
let xqTok = 0, xqYuk = false, xqYoq = false, jamiKeldi = false, qturQol = false, yangiYuk = false, salomAytildi = false, statVaqt = 0, kutilganOch = null;
let qatorEl = new Map(), xabarEl = new Map();
let km = null, korYuk = false, ochT = 0, ochJ = false, ochV = 0;      // ochiq menyu; «ko'rildi» so'rovi ketyaptimi; suhbat ochilish tartib raqami, ochilyaptimi, qachon ochilib bo'lgani
let qor = {}, qorT = null;                                  // qoralamalar (peer -> {t: matn, e: bezagi, j: javob, v: vaqti})
const $ = s => document.querySelector(s);

// ---------------------------------------------------------------- yordamchilar
function h(tag, a, ...ch) {
  const e = document.createElement(tag);
  if (a) for (const k in a) {
    const v = a[k];
    if (v == null || v === false) continue;
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k in e) e[k] = v;
    else e.setAttribute(k, v);
  }
  for (const c of ch.flat(Infinity)) if (c != null && c !== false) e.append(c.nodeType ? c : document.createTextNode(String(c)));
  return e;
}
const NS = 'http://www.w3.org/2000/svg';
function sv(tag, a, ...ch) {
  const e = document.createElementNS(NS, tag);
  if (a) for (const k in a) {
    const v = a[k];
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const c of ch.flat(Infinity)) if (c != null && c !== false) e.append(c.nodeType ? c : document.createTextNode(String(c)));
  return e;
}
const IKON = {
  qidir: ['M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z', 'M20 20l-3.6-3.6'],
  stat: ['M5 20v-9', 'M12 20V4', 'M19 20v-6'],
  yana: ['M4.9 12a1.1 1.1 0 1 0 2.2 0 1.1 1.1 0 0 0-2.2 0z', 'M10.9 12a1.1 1.1 0 1 0 2.2 0 1.1 1.1 0 0 0-2.2 0z', 'M16.9 12a1.1 1.1 0 1 0 2.2 0 1.1 1.1 0 0 0-2.2 0z'],
  yop: ['M6 6l12 12', 'M18 6L6 18'],
  chap: ['M15 5l-7 7 7 7'],
  ong: ['M9 5l7 7-7 7'],
  orqaga: ['M19 12H5', 'M11 6l-6 6 6 6'],
  pastga: ['M12 5v14', 'M6 13l6 6 6-6'],
  yukla: ['M12 4v11', 'M7 11l5 5 5-5', 'M5 20h14'],
  jadval: ['M4 6h16v12H4z', 'M4 10h16', 'M4 14h16', 'M10 6v12'],
  ijro: ['M8 5.5v13l11-6.5z'],
  doira: ['M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17z', 'M10.2 8.7v6.6l5.4-3.3z'],
  tepaga: ['M12 19V5', 'M6 11l6-6 6 6'],
  qosh: ['M12 5v14', 'M5 12h14'],
  belgi: ['M5 12.5l4.5 4.5L19 7.5'],
  nuqta: ['M7 12a5 5 0 1 0 10 0 5 5 0 0 0-10 0z'],
  tanla: ['M4 12a8 8 0 1 0 16 0 8 8 0 0 0-16 0z', 'M8.5 12.3l2.5 2.5 4.6-5'],
  qada: ['M9 4h6l-1 6 3 3H7l3-3z', 'M12 13v7'],
  arxiv: ['M4 5h16v4H4z', 'M6 9v10h12V9', 'M10 13h4'],
  jim: ['M5 10v4h3l4 3.5v-11L8 10z', 'M16 9.5l5 5', 'M21 9.5l-5 5'],
  ovoz: ['M5 10v4h3l4 3.5v-11L8 10z', 'M16 9.2a4 4 0 0 1 0 5.6'],
  jild: ['M4 6h6l2 2.5h8V19H4z'],
  izoh: ['M5 5h14v10l-4 4H5z', 'M9 10h6', 'M9 13.5h3.5'],
  javob: ['M10 8l-5 4.5 5 4.5', 'M5 12.5h9a5 5 0 0 1 5 5v1'],
  uzat: ['M14 8l5 4.5-5 4.5', 'M19 12.5h-9a5 5 0 0 0-5 5v1'],
  nusxa: ['M9 9h10v11H9z', 'M15 9V5H5v11h4'],
  taqvim: ['M5 6h14v14H5z', 'M5 10.5h14', 'M9 4v4', 'M15 4v4'],
  taqiq: ['M4.5 12a7.5 7.5 0 1 0 15 0 7.5 7.5 0 0 0-15 0z', 'M6.7 6.7l10.6 10.6'],
  soat: ['M4.5 12a7.5 7.5 0 1 0 15 0 7.5 7.5 0 0 0-15 0z', 'M12 7.8V12l2.8 2'],
  koz: ['M2.8 12s3.4-6 9.2-6 9.2 6 9.2 6-3.4 6-9.2 6-9.2-6-9.2-6z', 'M9.6 12a2.4 2.4 0 1 0 4.8 0 2.4 2.4 0 0 0-4.8 0z'],
  biriktir: ['M19.5 11.2l-7.9 7.9a4.9 4.9 0 0 1-6.9-6.9l8.4-8.4a3.2 3.2 0 0 1 4.6 4.6l-8.4 8.4a1.6 1.6 0 0 1-2.3-2.3l7.4-7.4'],
  fayl: ['M7 3.5h7l4 4v13H7z', 'M14 3.5v4h4'],
  qalam: ['M5 19l1-4L16.5 4.5l3 3L9 18z', 'M14 7l3 3'],
  chelak: ['M5 7h14', 'M9 7V4.5h6V7', 'M7 7l1 13h8l1-13', 'M10.5 11v5.5', 'M13.5 11v5.5'],
  chaqmoq: ['M13 3L5 13.5h6L10 21l8-10.5h-6z'],
  rasm: ['M4 5h16v14H4z', 'M4 16.2l4.6-4.6 4.2 4.2 2.6-2.6 4.6 4.6', 'M14.6 9.2a1.2 1.2 0 1 0 2.4 0 1.2 1.2 0 0 0-2.4 0z'],
  sorov: ['M4.5 7h9', 'M4.5 12h15', 'M4.5 17h6'],
  stiker: ['M13.5 3.8H6.8a3 3 0 0 0-3 3v10.4a3 3 0 0 0 3 3h10.4a3 3 0 0 0 3-3v-6.7z', 'M13.5 3.8v3.7a3 3 0 0 0 3 3h3.7', 'M8.6 14.2a4 4 0 0 0 5.6 1.2'],
  pauza: ['M9 6.2v11.6', 'M15 6.2v11.6'],
  tartib: ['M4.5 7h9', 'M4.5 12h7', 'M4.5 17h5', 'M17.2 6v12', 'M14.2 15l3 3 3-3'],
  tg: ['M20.4 4.3L3.6 10.9l5.6 2 2.1 6.1 3-4.1 4.4 3.1z', 'M9.2 12.9l6.8-5.1'],
  yubor: ['M4.4 5l16 7-16 7 2.2-7z', 'M6.6 12h6.2'],
  bot: ['M5.5 9.5h13v9h-13z', 'M12 9.5V6', 'M12 6a1.2 1.2 0 1 0 0-2.4A1.2 1.2 0 0 0 12 6z', 'M9.3 13.2v1.4', 'M14.7 13.2v1.4', 'M3 12.5v3', 'M21 12.5v3'],
  sozlama: ['M4 8h8.6', 'M16.6 8H20', 'M12.6 8a2 2 0 1 0 4 0 2 2 0 0 0-4 0z', 'M4 16h3.4', 'M11.4 16H20', 'M7.4 16a2 2 0 1 0 4 0 2 2 0 0 0-4 0z'],
  klav: ['M3.5 6.5h17v11h-17z', 'M7 10.2h.01', 'M10.3 10.2h.01', 'M13.7 10.2h.01', 'M17 10.2h.01', 'M8.5 14h7'],
  chiqish: ['M13 4.5H5.5v15H13', 'M10 12h10', 'M16.5 8.5L20 12l-3.5 3.5'],
  qaychi: ['M8.4 8.2L19 17.5', 'M8.4 15.8L19 6.5', 'M4 6.6a2.5 2.5 0 1 0 5 0 2.5 2.5 0 0 0-5 0z', 'M4 17.4a2.5 2.5 0 1 0 5 0 2.5 2.5 0 0 0-5 0z'],
  joyla: ['M8.5 5.5H6V20h12V5.5h-2.5', 'M8.5 4h7v3.4h-7z'],
  bezak: ['M8 5h5a3.4 3.4 0 0 1 0 6.8H8z', 'M8 11.8h5.8a3.6 3.6 0 0 1 0 7.2H8z', 'M8 5v14'],
  ortga: ['M9 6.5L4.5 11 9 15.5', 'M4.5 11H14a4.5 4.5 0 0 1 0 9h-3'],
  yangila: ['M18.9 12.6A7 7 0 1 1 17 7.1', 'M19.2 4.4v3.8h-3.8'],
  qayta: ['M15 6.5l4.5 4.5-4.5 4.5', 'M19.5 11H10a4.5 4.5 0 0 0 0 9h3'],
  havola: ['M10.4 13.6a3.8 3.8 0 0 0 5.4 0l3-3a3.8 3.8 0 0 0-5.4-5.4l-1 1', 'M13.6 10.4a3.8 3.8 0 0 0-5.4 0l-3 3a3.8 3.8 0 0 0 5.4 5.4l1-1'],
  hammasi: ['M4.5 8V4.5H8', 'M16 4.5h3.5V8', 'M19.5 16v3.5H16', 'M8 19.5H4.5V16', 'M8.5 12h7'],
  jadval: ['M4.5 5h15v14h-15z', 'M4.5 9.7h15', 'M4.5 14.3h15', 'M10 5v14'],
  odam: ['M8.3 8a3.7 3.7 0 1 0 7.4 0 3.7 3.7 0 0 0-7.4 0z', 'M4.8 19.8a7.2 7.2 0 0 1 14.4 0'],
  odamlar: ['M5.6 8.4a3.2 3.2 0 1 0 6.4 0 3.2 3.2 0 0 0-6.4 0z', 'M2.8 19a6 6 0 0 1 12 0', 'M15 5.5a3.2 3.2 0 0 1 0 5.8', 'M17.2 14a6 6 0 0 1 4 5'],
  tarix: ['M4.8 12a7.4 7.4 0 1 0 2.3-5.4', 'M4.4 4.4v3.8h3.8', 'M12 8v4.2l3 1.8'],
  telefon: ['M6.2 4h3l1.5 4.2-2 1.4a11.4 11.4 0 0 0 5.7 5.7l1.4-2 4.2 1.5v3a1.9 1.9 0 0 1-2 1.9A15.3 15.3 0 0 1 4.3 6 1.9 1.9 0 0 1 6.2 4z'],
  til: ['M4 12a8 8 0 1 0 16 0 8 8 0 0 0-16 0z', 'M4.3 12h15.4', 'M12 4c2.3 2.2 3.4 4.9 3.4 8s-1.1 5.8-3.4 8c-2.3-2.2-3.4-4.9-3.4-8s1.1-5.8 3.4-8z'],
  kanal: ['M4.5 10v4h3.2l8.3 4V6l-8.3 4z', 'M19 9.8a3.2 3.2 0 0 1 0 4.4'],
  suhbat: ['M4.5 5.5h15v10.6h-8L7.3 19.6v-3.5H4.5z', 'M8.5 9.4h7', 'M8.5 12.4h4.5'],
  malumot: ['M4 12a8 8 0 1 0 16 0 8 8 0 0 0-16 0z', 'M12 11.2v5', 'M12 7.9h.01'],
  yulduz: ['M12 3.8l2.5 5.2 5.7.8-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.8z'],
  kukla: ['M4.5 12a7.5 7.5 0 1 0 15 0 7.5 7.5 0 0 0-15 0z', 'M9 14.2a3.7 3.7 0 0 0 6 0', 'M9.4 9.7h.01', 'M14.6 9.7h.01'],
  raqam: ['M9.5 5L7.8 19', 'M16.2 5l-1.7 14', 'M5 9.5h14.5', 'M4.5 14.5H19'],
  ism: ['M15.6 12a3.6 3.6 0 1 0-7.2 0 3.6 3.6 0 0 0 7.2 0z', 'M15.6 8.4v4.8a2.2 2.2 0 0 0 4.4 0V12a8 8 0 1 0-3.2 6.4'],
  tort: ['M5 20v-6.5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2V20z', 'M5 16c1.2 0 1.2 1 2.4 1s1.1-1 2.3-1 1.1 1 2.3 1 1.1-1 2.3-1 1.1 1 2.3 1 1.2-1 2.4-1', 'M12 11.5V8.4', 'M12 6.2c.8-.7.8-1.5 0-2.4-.8.9-.8 1.7 0 2.4z'],
  kompyuter: ['M4 5h16v11H4z', 'M9 20h6', 'M12 16v4'],
  qalqon: ['M12 3.8l6.8 2.4v5.3c0 4.2-2.8 7.2-6.8 8.7-4-1.5-6.8-4.5-6.8-8.7V6.2z', 'M9 12l2.2 2.2L15.2 10'],
  mikrofon: ['M12 3.8a2.7 2.7 0 0 0-2.7 2.7v5a2.7 2.7 0 0 0 5.4 0v-5A2.7 2.7 0 0 0 12 3.8z', 'M6.2 11.3a5.8 5.8 0 0 0 11.6 0', 'M12 17.1v3.4'],
};
function ikon(nom, o) {
  return sv('svg', { class: 'ik' + (nom === 'ijro' ? ' tol' : ''), viewBox: '0 0 24 24', width: o || 18, height: o || 18, 'aria-hidden': 'true' },
    IKON[nom].map(d => sv('path', { d })));
}
function uygunla(box, els) {
  // bolalarni kerakli tartibga keltiradi; o'zgarmagan tugunlarga tegmaydi (audio/video uzilmasin)
  let cur = box.firstChild;
  for (const e of els) {
    if (e === cur) cur = cur.nextSibling;
    else box.insertBefore(e, cur);
  }
  while (cur) { const n = cur.nextSibling; cur.remove(); cur = n; }
}
async function api(yol, body, signal) {
  const o = { headers: { 'X-Bot-Oyna': '1' } };
  if (signal) o.signal = signal;
  if (body !== undefined) { o.method = 'POST'; o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(body); }
  let r;
  try { r = await fetch(yol, o); } catch (e) { const er = new Error("Ilova bilan aloqa yo'q."); er.aloqa = true; throw er; }
  let d = null;
  try { d = await r.json(); } catch (e) { /* matnsiz javob */ }
  if (!r.ok) { const er = new Error((d && d.xato) || ('Xato ' + r.status)); er.status = r.status; throw er; }
  return d;
}
const kut = ms => new Promise(r => setTimeout(r, ms));
const pad = n => String(n).padStart(2, '0');
const vaqt = t => { const d = new Date(t * 1000); return pad(d.getHours()) + ':' + pad(d.getMinutes()); };
const kun = t => { const d = new Date(t * 1000); return d.getDate() + '-' + OYLAR[d.getMonth()] + ' ' + d.getFullYear(); };
const birKun = (a, b) => new Date(a * 1000).toDateString() === new Date(b * 1000).toDateString();
function qisqaVaqt(t) {
  const d = new Date(t * 1000), n = new Date();
  if (d.toDateString() === n.toDateString()) return vaqt(t);
  const k = Math.round((new Date(n).setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5);
  if (k === 1) return 'kecha';
  if (k > 1 && k < 7) return ['yak', 'dush', 'sesh', 'chor', 'pay', 'juma', 'shan'][d.getDay()];
  return pad(d.getDate()) + '.' + pad(d.getMonth() + 1) + '.' + String(d.getFullYear()).slice(2);
}
const son = n => String(n == null ? 0 : n).replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0');
const kunKalit = t => { const d = new Date(t * 1000); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); };
function ixcham(n) {
  if (n >= 1e6) return (n / 1e6).toFixed(n % 1e6 ? 1 : 0).replace('.', ',') + 'M';
  if (n >= 1e4) return (n / 1e3).toFixed(n % 1e3 ? 1 : 0).replace('.', ',') + 'K';
  return son(n);
}
function hajm(b) {
  if (!b) return '';
  if (b < 1024) return b + ' B';
  if (b < 1048576) return Math.round(b / 1024) + ' KB';
  if (b < 1073741824) return (b / 1048576).toFixed(1).replace('.', ',') + ' MB';
  return (b / 1073741824).toFixed(2).replace('.', ',') + ' GB';
}
function hajmJuft(a, b) {
  // «12,4 / 50,2 MB»: ikkalasi bitta birlikda
  const [k, q, nom] = b >= 1073741824 ? [1073741824, 2, ' GB'] : b >= 1048576 ? [1048576, 1, ' MB'] : [1024, 0, ' KB'];
  const f = n => (n / k).toFixed(q).replace('.', ',');
  return f(Math.min(a, b)) + ' / ' + f(b) + nom;
}
const davom = s => { s = Math.round(s || 0); return Math.floor(s / 60) + ':' + pad(s % 60); };
function qolgan(s) {
  if (s < 90) return s + ' soniya';
  if (s < 5400) return Math.round(s / 60) + ' daqiqa';
  if (s < 129600) return (s / 3600).toFixed(1).replace('.', ',') + ' soat';
  return Math.round(s / 86400) + ' kun';
}
function toliqSana(t) {
  const d = new Date(t * 1000);
  return pad(d.getDate()) + '.' + pad(d.getMonth() + 1) + '.' + d.getFullYear() + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
}
function ism(r) {
  if (r.peer < 0) return r.title || ('Guruh ' + (-r.peer));
  const n = [r.first_name, r.last_name].filter(Boolean).join(' ').trim();
  if (n) return n;
  if (r.udel) return "O'chirilgan akkaunt";
  return r.username ? '@' + r.username : 'ID ' + r.peer;
}
function boshHarf(n) {
  const p = n.replace(/[^\p{L}\p{N} ]/gu, ' ').trim().split(/\s+/).filter(Boolean);
  const a = p[0] ? Array.from(p[0])[0] : '?', b = p[1] ? Array.from(p[1])[0] : '';
  return (a + b).toUpperCase();
}
function avatar(r) {
  const a = h('div', { class: 'ava r' + (Math.abs(r.peer) % 7) }, boshHarf(ism(r)));
  if (r.peer > 0 && r.photo_id) {                 // bot ulanmagan bo'lsa — shu kompyuterda bori (tarix fayli bilan kelgani)
    const img = h('img', { alt: '', loading: 'lazy', src: `/api/avatar?bot=${S.bot}&peer=${r.peer}&v=${r.photo_id}` });
    img.addEventListener('error', () => img.remove());
    a.append(img);
  }
  return a;
}
function turMatn(x) {
  if (!x.kind || x.kind === 'service') return '';
  const i = x.info || {};
  let t = TUR[x.kind] || 'Xabar';
  if (x.kind === 'file' && i.name) t += ': ' + i.name;
  else if (x.kind === 'sticker' && i.emoji) t += ' ' + i.emoji;
  else if (x.kind === 'contact' && i.phone) t += ' ' + i.phone;
  return t;
}
function parcha(x) {
  if (x.kind === 'service') return x.text || 'xizmat xabari';
  const t = turMatn(x);
  if (x.text) return t ? t + ' · ' + x.text : x.text;
  return t || 'xabar';
}
const kirgan = x => !x.out && x.kind !== 'service';           // suhbatdosh yozgan xabar
const faolmi = () => document.visibilityState === 'visible' && document.hasFocus();
let xabarchaT = null;
function xabarBer(matn, ms, amallar) {
  // amallar: [[yozuvi, ish], …] — xabarnomaning o'zidagi tugmalar (masalan, yuklangan faylni ochish)
  document.querySelectorAll('.xabarcha').forEach(e => e.remove());
  const r = (amallar || []).filter(Boolean);
  const e = h('div', { class: 'xabarcha' + (r.length ? ' amalli' : ''), role: 'alert' }, r.length ? h('div', null, matn) : matn,
    r.length ? h('div', { class: 'xbt' }, r.map(([t, fn]) => h('button', { type: 'button', onclick: () => { e.remove(); fn(); } }, t))) : null);
  document.body.append(e);
  xabarchaJoy();
  clearTimeout(xabarchaT);
  xabarchaT = setTimeout(() => e.remove(), ms || 6000);
}
function xabarchaJoy() {
  // xabarnoma yozilayotgan matnni ham, tugmalarni ham to'smaydi: suhbat ochiq bo'lsa — yozish maydonining tepasida;
  // ustki oyna ochiq bo'lsa — uning ostidagi bo'sh joyda, joy bo'lmasa — oynaning eng tepasida
  const e = $('.xabarcha');
  if (!e) return;
  const p = pardalar().pop(), H = window.innerHeight, korinadi = q => (q && q.getClientRects().length ? q.getBoundingClientRect() : null);
  let x = window.innerWidth / 2, eni = window.innerWidth * 0.92, past = 22, tepa = false;
  if (!p) {
    const q = korinadi($('#yozq')), s = q && korinadi($('#suhbat')), t = korinadi($('#tanlovq'));
    if (q) { x = s.left + s.width / 2; eni = s.width - 140; past = H - q.top + 12; } else if (t && t.right > x - 260) past = H - t.top + 12;
  }
  e.style.maxWidth = Math.round(Math.min(520, eni)) + 'px';
  if (p) { const o = korinadi(p.querySelector('.oyna')); tepa = !o || H - o.bottom < e.offsetHeight + 30; }
  Object.assign(e.style, { left: Math.round(x) + 'px', top: tepa ? '14px' : 'auto', bottom: tepa ? 'auto' : Math.round(past) + 'px' });
}
// Ustki oynalar (parda). Ochiq turganda ortidagi sahifa va pastdagi oynalar «inert» bo'ladi: bosish, yozish va Tab faqat eng ustkisida ishlaydi
const pardalar = () => [...document.querySelectorAll('body > .parda')];
function pardaQara() {
  const r = pardalar(), i = $('#ilova');
  r.forEach((p, n) => { p.inert = n < r.length - 1; });
  if (i) i.inert = r.length > 0;
  xabarchaJoy();
}
function pardaOch(p, fokus) {
  // fokus — ochilganda tanlanib turadigan maydon yoki tugma (ro'yxat uning joyiga surilib ketmaydi)
  p.addEventListener('keydown', pardaTugma);
  document.body.append(p);
  pardaQara();
  if (fokus) fokus.focus({ preventScroll: true });
}
function pardaYop(p) { p.remove(); pardaQara(); }
function pardaTugma(e) {
  // Tab oyna ichida aylanadi; pastdagi tugmada turganda ham ↑ ↓ PgUp PgDn oynaning mazmunini suradi
  const p = e.currentTarget, f = document.activeElement, q = p.querySelector('.oynai');
  if (e.defaultPrevented || e.ctrlKey || e.altKey || e.metaKey) return;
  if (e.key === 'Tab') {
    const r = [...p.querySelectorAll('a[href], button, input, select, textarea, video, [contenteditable="true"]')].filter(x => !x.disabled && x.tabIndex >= 0 && x.getClientRects().length);
    if (!r.length || f === (e.shiftKey ? r[0] : r[r.length - 1])) { e.preventDefault(); if (r.length) (e.shiftKey ? r[r.length - 1] : r[0]).focus(); }
    return;
  }
  if (!q || e.shiftKey || q.contains(f) || yozmoqda(f) || q.scrollHeight <= q.clientHeight + 1) return;
  const bet = q.clientHeight - 60, d = { ArrowDown: 60, ArrowUp: -60, PageDown: bet, PageUp: -bet, Home: -q.scrollHeight, End: q.scrollHeight }[e.key];
  if (d) { e.preventDefault(); q.scrollBy({ top: d }); }
}
function sora(sarlavha, matn, tugmalar) {
  return new Promise(res => {
    const oldin = document.activeElement;
    const yop = v => { pardaYop(parda); qaytaFokus(oldin); res(v); };
    // tugmalarining yozuvi uzun savol kengroq ochiladi: qizil tugma yolg'iz o'zi pastki qatorga tushib qolmaydi
    const enli = tugmalar.reduce((n, [t]) => n + t.length, 0) > 44;
    const parda = h('div', { class: 'parda', onclick: e => { if (e.target === parda) yop(null); } },
      h('div', { class: 'oyna' + (enli ? ' enli' : ''), role: 'dialog', 'aria-label': sarlavha }, h('h3', null, sarlavha), matn ? h('div', { class: 'oynai' }, [].concat(matn).map(t => h('p', null, t))) : null,
        h('div', { class: 'oynat' }, tugmalar.map(([t, v, c]) =>
          h('button', { type: 'button', class: 'tugma ' + (c || ''), onclick: () => yop(v) }, t)))));
    parda._yop = () => yop(null);
    pardaOch(parda, parda.querySelector('.tugma.asosiy') || parda.querySelector('.tugma'));       // xavfli savolda — «Bekor qilish»
  });
}
function soraTanlov(sarlavha, izoh, bandlar) {
  // bir nechta yo'ldan bittasi tanlanadi: [[nomi, yonidagi izoh, qiymat], …] — bosilsa darrov boshlanadi. Bekor qilinsa null
  return new Promise(res => {
    const oldin = document.activeElement, yop = v => { pardaYop(parda); qaytaFokus(oldin); res(v); };
    const parda = h('div', { class: 'parda', onclick: e => { if (e.target === parda) yop(null); } },
      h('div', { class: 'oyna', role: 'dialog', 'aria-label': sarlavha }, h('h3', null, sarlavha), h('div', { class: 'oynai' }, h('p', null, izoh),
        h('div', { class: 'tnv' }, bandlar.map(([nom, yon, q]) => h('button', { type: 'button', onclick: () => yop(q) }, h('b', null, nom), h('span', null, yon), ikon('ong', 16))))),
      h('div', { class: 'oynat' }, h('button', { type: 'button', class: 'tugma', onclick: () => yop(null) }, 'Bekor qilish'))));
    parda._yop = () => yop(null);
    pardaOch(parda, parda.querySelector('.tnv button'));
  });
}
const qaytaFokus = e => { if (e && e !== document.body && e.isConnected) e.focus({ preventScroll: true }); };
function soraMatn(sarlavha, o) {
  // matn so'raydigan oynacha. Qaytaradi: yozilgan matn yoki null (bekor qilindi)
  return new Promise(res => {
    const oldin = document.activeElement;
    const yop = v => { pardaYop(parda); qaytaFokus(oldin); res(v); };
    const m = o.uzun ? h('textarea', { rows: 4, maxLength: o.maks || 2000, value: o.qiymat || '', placeholder: o.namuna || '' })
      : h('input', { type: 'text', maxLength: o.maks || 40, value: o.qiymat || '', placeholder: o.namuna || '', autocomplete: 'off', spellcheck: false });
    const ok = () => { const t = m.value.trim(); if (t || o.boshMumkin) yop(t); else m.focus(); };
    m.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing && (!o.uzun || e.ctrlKey)) { e.preventDefault(); ok(); } });
    const parda = h('div', { class: 'parda', onclick: e => { if (e.target === parda) yop(null); } },
      h('div', { class: 'oyna', role: 'dialog', 'aria-label': sarlavha }, h('h3', null, sarlavha),
        h('div', { class: 'oynai' }, o.izoh ? h('p', null, o.izoh) : null, h('div', { class: 'maydon' }, m)),
        h('div', { class: 'oynat' }, h('button', { type: 'button', class: 'tugma', onclick: () => yop(null) }, 'Bekor qilish'),
          h('button', { type: 'button', class: 'tugma asosiy', onclick: ok }, o.tugma || 'Saqlash'))));
    parda._yop = () => yop(null);
    pardaOch(parda, m);
    m.select();
  });
}
async function nusxa(t) {
  let ok = true;
  try { await navigator.clipboard.writeText(t); } catch (e) {
    const ta = h('textarea', { class: 'yashirin', value: t });
    document.body.append(ta); ta.select();
    try { ok = document.execCommand('copy'); } catch (x) { ok = false; }
    ta.remove();
  }
  xabarBer(ok ? 'Nusxa olindi' : "Nusxa olib bo'lmadi.", ok ? 1600 : 0);
}
function uzildi(ha) {
  const e = $('.uzildi');
  // sahifaning eng tepasida o'z joyi bor: bot va suhbat nomini yopmaydi, qolgani pastga suriladi
  if (ha && !e) document.body.prepend(h('div', { class: 'uzildi', role: 'alert' }, "Ilova javob bermayapti. Yopilgan bo'lsa «Bot oynasi» ni qayta ishga tushiring."));
  if (!ha && e) e.remove();
}

// ---------------------------------------------------------------- boshlash, kirish
async function boshla() {
  toxtat();
  let r;
  try { r = await api('/api/holat'); } catch (e) { uzildi(true); setTimeout(boshla, 2500); return; }
  uzildi(false);
  S.botlar = r.botlar; S.api = r.api; S.versiya = r.versiya || ''; S.papka = r.papka || '';
  if (!S.botlar.length) { kirishChiz(); salom(); return; }
  let id = Number(localStorage.getItem('bot'));
  if (!S.botlar.some(b => b.id === id)) id = S.botlar[0].id;
  botTanla(id, true);
  salom();
  if (kutilganOch) { const k = kutilganOch; kutilganOch = null; tashqiOch(k.bot, k.peer, k.bolim); }
}
function salom() {
  // ilova oynasiga «tayyorman» deymiz: javobiga sozlamalar (va bildirishnomadan ochilgan suhbat) keladi
  if (qobiq && !salomAytildi) { salomAytildi = true; qobiq.postMessage({ tur: 'salom' }); }
}
function botTanla(id, tikla) {
  const b = S.botlar.find(x => x.id === id) || {};
  mediaYop(); bkYop(); qorSaqla(); kmYop(); profilYop();
  localStorage.setItem('bot', id);
  Object.assign(S, { bot: id, rev: 0, holat: b.holat || null, xato: b.xato || null, qayta: b.qayta || 0, men: b.men || null, skan: null, stat: null,
    q: '', qtur: 'odam', xq: [], xjami: 0, tartib: 'oxirgi', qator: [], jami: 0,
    peer: null, suhbat: null, xabar: [], yana: false, uzilgan: false, nishon: null, sahifa: null, statd: null, statXato: null, xtanlov: null,
    tur: 'hammasi', sanoq: null, tanlov: null, javobga: null, chek: null, uzat: null, tahrir: null, tayyor: null, yub: [], bsoz: null, xtanlov: null });
  qorYukla();
  qatorEl = new Map(); xabarEl = new Map(); holatSig = '';
  dgTozala();
  qur();
  holatChiz(); royxatChiz(); suhbatBosh();
  aylan(); tayyorOl();
  const p = tikla ? Number(localStorage.getItem('peer:' + id)) : 0;
  if (p) suhbatOch(p);          // oxirgi ochilgan suhbat qayta ochiladi
}
function kirishChiz(bot) {
  // bot — tarixi fayldan ochilgan yoki sessiyasi tugagan bot: aynan uning tokeni so'raladi
  toxtat();
  const bt = bot && (bot.id || bot.bot) ? { id: bot.id || bot.bot, nom: bot.username ? '@' + bot.username : bot.ism || 'Bot ' + (bot.id || bot.bot) } : null;
  const inp = h('input', { type: 'password', id: 'token', placeholder: '123456789:AAE…', autocomplete: 'off' });
  const xq = h('div', { class: 'xatoq' }, S.api ? '' : "api_id / api_hash topilmadi: ilova papkasiga api.txt qo'ying.");
  const btn = h('button', { type: 'button', class: 'tugma asosiy' }, 'Kirish');
  const kir = async () => {
    const t = inp.value.trim();
    if (!t || btn.disabled) { inp.focus(); return; }
    if (bt && /^\d+:/.test(t) && !t.startsWith(bt.id + ':')) { xq.textContent = 'Bu boshqa botning tokeni. ' + bt.nom + ' tokeni ' + bt.id + ': bilan boshlanadi.'; inp.focus(); return; }
    btn.disabled = true; btn.textContent = 'Ulanmoqda…'; xq.textContent = '';
    try {
      const r = await api('/api/kirish', { token: t });
      inp.value = '';
      localStorage.setItem('bot', r.bot);
      await boshla();
    } catch (e) { xq.textContent = e.message; btn.disabled = false; btn.textContent = 'Kirish'; }
  };
  btn.addEventListener('click', kir);
  inp.addEventListener('keydown', e => { if (e.key === 'Enter') kir(); });
  const ild = $('#ilova');
  ild.className = 'kirish';
  document.title = 'Bot oynasi';
  ild.replaceChildren(h('div', { class: 'kartochka' }, h('img', { class: 'kbel', src: '/favicon.ico', alt: '' }),
    h('h1', null, bt ? bt.nom : 'Bot oynasi'),
    h('p', { class: 'izoh' }, bt ? "Shu botning tokenini kiriting. Yozishmalari joyida: ilova faqat yangi xabarlarni o'qiydi."
      : "Bot tokenini kiriting — botga yozgan odamlar ro'yxati va yozishmalar shu yerda ko'rinadi."),
    h('label', { for: 'token' }, 'Bot tokeni'), inp, xq, btn,
    S.botlar.length ? h('button', { type: 'button', class: 'tugma', onclick: boshla }, 'Bekor qilish') : null,
    h('ul', { class: 'eslatma' },
      h('li', null, 'Tokenni @BotFather beradi: /mybots → botni tanlang → API Token.'),
      h('li', null, "Token saqlanmaydi; sessiya va yig'ilgan ma'lumot faqat shu kompyuterda turadi."),
      h('li', null, "Ishlab turgan botga xalaqit bermaydi: ilova alohida sessiya bo'lib ulanadi.")),
    bt ? null : h('div', { class: 'kirt' }, h('span', null, 'Yozishmalar boshqa kompyuterda yig\'ilganmi?'), h('button', { type: 'button', class: 'tugma', onclick: tarixOch }, ikon('tarix', 18), 'Tarix faylini ochish…'))));
  inp.focus();
}

// ---------------------------------------------------------------- asosiy oyna
function qur() {
  const ild = $('#ilova');
  yukYop();
  ild.className = '';
  ild.replaceChildren(
    h('aside', { class: 'yon' },
      h('header', { class: 'botbosh', id: 'botbosh' }),
      h('div', { class: 'qidir' }, ikon('qidir', 16),
        h('input', { id: 'q', type: 'search', placeholder: 'Qidirish: ism, ID yoki matn', autocomplete: 'off', spellcheck: false,
          title: "Ism, @username, ID raqami yoki xabar matni bo'yicha qidirish (Ctrl+K)", oninput: qidirOzgardi,
          onkeydown: e => {
            if (e.key === 'Escape' && e.target.value) { e.stopPropagation(); qidirTozala(); } else if (e.altKey || e.ctrlKey) return;
            else if (e.key === 'Enter' && e.target.value.trim()) { e.preventDefault(); qidirKirit(); }
            else if (e.key === 'ArrowDown') { const r = $('#royxat .qator'); e.preventDefault(); if (r) r.focus(); }
          } }),
        h('button', { type: 'button', class: 'ikon', id: 'tartib', 'aria-haspopup': 'menu', onclick: e => kmenyu(e.currentTarget, TARTIB.map(([v, t]) => (
          { t, belgi: S.tartib === v, fn: () => { S.tartib = v; S.qator = []; tartibChiz(); royxatYukla(false); $('#royxat').scrollTop = 0; } })), true) }, ikon('tartib', 19))),
      h('div', { class: 'qtab', id: 'qtab', hidden: true }),
      h('div', { class: 'bolimlar', id: 'bolim', role: 'group', 'aria-label': "Ro'yxat bo'limlari" }),
      h('div', { class: 'skan', id: 'skan' }),
      h('div', { class: 'royxat', id: 'royxat', onscroll: royxatScroll, onkeydown: royxatTugma }),
      h('div', { class: 'tanlovq', id: 'tanlovq', hidden: true })),
    h('main', { class: 'suhbat bosh', id: 'suhbat' }));
  bolimChiz(); tartibChiz();
}
function tartibChiz() {
  // ro'yxat odatdagidek (oxirgi yozganlar tepada) turmasa, tugma yoniq ko'rinadi
  const e = $('#tartib'), t = TARTIB.find(([v]) => v === S.tartib) || TARTIB[0];
  if (!e) return;
  e.title = "Ro'yxat tartibi: " + t[1].toLowerCase();
  e.classList.toggle('yoniq', t !== TARTIB[0]);
}
function sarlavhaChiz() {
  // vazifalar panelida ham ko'rinadi: qavs ichida — o'qilmagan xabari bor suhbatlar soni, «●» — mikrofon yozyapti
  const m = S.men || {}, n = S.bot && S.sanoq ? S.sanoq.oqilmagan : 0;
  document.title = (ovozT ? '● ' : '') + 'Bot oynasi' + (n ? ' (' + son(n) + ')' : '') + (m.username ? ' — @' + m.username : '');
}
function boshChiz() {
  const e = $('#botbosh');
  if (!e) return;
  const m = S.men || {}, nom = m.ism || ('Bot ' + S.bot), sig = JSON.stringify([S.bot, m, S.holat === 'tayyor']);
  sarlavhaChiz();
  if (e._sig === sig) return;                     // eski xabarlar o'qilayotganda holat har soniyada yangilanadi: bosilayotgan tugma almashib qolmasin
  e._sig = sig;
  const hl = halqa(), a = avatar({ peer: S.bot, first_name: nom, photo_id: m.rasm });        // botning o'z rasmi, bo'lmasa — ismining bosh harfi
  a.className = 'ava r3';
  e.replaceChildren(a,
    h('div', { class: 'botnom' }, h('b', { title: nom }, nom), h('span', null, m.username ? '@' + m.username : 'ID ' + S.bot)),
    Object.assign(h('button', { class: 'ikon yukt', id: 'yukt', type: 'button', hidden: true, onclick: yukOch }, hl, ikon('yukla', 19)), { _hl: hl }),
    h('button', { class: 'ikon', type: 'button', title: 'Statistika', onclick: statOch }, ikon('stat', 20)),
    h('button', { class: 'ikon', type: 'button', title: 'Botlar va sozlamalar', 'aria-haspopup': 'menu', onclick: menyuOch }, ikon('yana', 20)));
  yukTugma();
}
function menyuOch(ev) {
  kmenyu(ev.currentTarget, [
    ...S.botlar.map(b => { const m = b.men || {}; return { ik: 'bot', t: m.ism || 'Bot ' + b.id, kl: m.username ? '@' + m.username : null, belgi: b.id === S.bot, fn: () => { if (b.id !== S.bot) botTanla(b.id); } }; }),
    { ik: 'qosh', t: "Bot qo'shish", fn: () => kirishChiz() }, '-',
    { ik: 'stat', t: 'Statistika', fn: statOch },
    { ik: 'jadval', t: "Ro'yxatni yuklash (Excel)", fn: royxatFayl },
    { ik: 'tarix', t: 'Tarixni faylga saqlash…', fn: tarixSaqla },
    { ik: 'jild', t: 'Tarix faylini ochish…', fn: tarixOch },
    { ik: 'sozlama', t: 'Sozlamalar', fn: sozlamaOch },
    { ik: 'klav', t: 'Klaviatura tugmalari', kl: 'F1', fn: tugmalarOch }, '-',
    { ik: 'chelak', t: 'Bu botni olib tashlash', xavfli: true, fn: botOlibTashla },
    { ik: 'chiqish', t: qobiq ? 'Ilovadan chiqish' : 'Ilovani yopish', fn: ilovaYop }], true);
  if (km) km.q.id = 'menyu';
}
function royxatFayl() {
  // botga yozganlar ro'yxati — Excel ochadigan fayl (CSV)
  const a = h('a', { id: 'csv', href: '/api/csv?bot=' + S.bot, download: '' });
  document.body.append(a); a.click(); a.remove();
}
async function botOlibTashla() {
  const m = S.men || {};
  const v = await sora('Botni olib tashlash',
    (m.username ? '@' + m.username : 'Bot') + " ilovadan chiqariladi va ilovaning shu botdagi sessiyasi yopiladi. Botning o'zi ishlashda davom etadi.",
    [['Bekor qilish', null], ["Yig'ilgan ma'lumot qolsin", 'saqla'], ["Ma'lumot bilan birga o'chirish", 'ochir', 'xavfli']]);
  if (!v) return;
  toxtat();
  const bot = S.bot;
  try {
    await api('/api/chiqish', { bot, malumot: v === 'ochir' });
    for (const o of [...ovozlar.values()]) if (o.bot === bot) ovozOl(o);
    for (const [k, o] of [...tahrirlar]) if (o.bot === bot) tahrirlar.delete(k);
    bandAyt();
  } catch (e) { xabarBer(e.message); }
  boshla();
}
async function ilovaYop() {
  const yub = S.yub.some(x => x.holat !== 'xato') ? 'Hozir fayl yuborilyapti: chiqsangiz, yuborilmay qoladi. '
    : S.yuk.some(yukKetadi) ? "Hozir fayl yuklanyapti: chiqsangiz, to'xtab qoladi. "
    : bandEdi ? "Yuborilmagan ovozli xabar yoki saqlanmagan tahrir bor: chiqsangiz, yo'qoladi. " : '';
  if (qobiq) {
    const v = await sora('Ilovadan chiqish', yub + "Ilova butunlay yopiladi va yangi xabarlarni yozib bormaydi. Fonda ishlab tursin desangiz, oynani shunchaki «X» bilan yoping.",
      [['Bekor qilish', null], ['Chiqish', 'ha', 'asosiy']]);
    if (v) qobiq.postMessage({ tur: 'chiqish' });
    return;
  }
  const v = await sora('Ilovani yopish', yub + "Ilova to'xtaydi. Yig'ilgan ma'lumot saqlanadi, keyingi safar davom etadi.", [['Bekor qilish', null], ['Yopish', 'ha', 'asosiy']]);
  if (!v) return;
  toxtat();
  try { await api('/api/toxta', {}); } catch (e) { /* allaqachon to'xtagan */ }
  $('#ilova').className = 'kirish';
  $('#ilova').replaceChildren(h('div', { class: 'kartochka' }, h('h1', null, 'Ilova yopildi'), h('p', { class: 'izoh' }, 'Bu oynani yopishingiz mumkin.')));
  window.close();
}
async function qaytaUlan() {
  try { await api('/api/ulan', { bot: S.bot }); } catch (e) { xabarBer(e.message); }
}
function holatChiz() {
  const q = $('#skan');
  if (!q) return;
  const sk = S.skan, st = S.stat;
  const sig = JSON.stringify([S.holat, S.xato, !!S.qayta, sk, st, S.men]);
  if (sig === holatSig) return;
  holatSig = sig;
  boshChiz();
  const ch = [];
  let karta = null;
  if (S.holat === 'token') {
    ch.push(h('div', { class: 'ogoh' }, h('span', null, S.xato || 'Sessiya tugagan.'),
      h('button', { type: 'button', class: 'tugma kichik', onclick: () => kirishChiz(Object.assign({}, S.men, { id: S.bot })) }, 'Token kiritish')));
  } else if (S.holat === 'xato') {
    // internet yo'qligi kabi vaqtinchalik xatoda ilova o'zi qayta urinib turadi (tugma — kutmasdan hoziroq urinish)
    ch.push(h('div', { class: 'ogoh' }, h('span', null, (S.xato || "Ulanib bo'lmadi.") + (S.qayta ? " Ilova o'zi qayta urinib turadi." : '')),
      h('button', { type: 'button', class: 'tugma kichik', onclick: qaytaUlan }, S.qayta ? 'Hozir urinish' : 'Qayta ulanish')));
  } else if (S.holat !== 'tayyor') {
    ch.push(h('div', { class: 'jarayon' }, halqa(), "Telegram'ga ulanmoqda…"));
  } else if (sk && sk.hol !== 'tugadi' && (sk.hol !== 'oqilmoqda' || sk.qolgan_s > 5 || sk.tin || sk.kutish || sk.disk || skK && skK.isConnected)) {
    karta = skK && skK.isConnected ? skK : (skK = skanKarta());
    karta._qoy(sk);
    ch.push(karta);
  } else if (sk && !sk.aloqa) {
    ch.push(h('div', { class: 'jarayon' }, halqa(), 'Aloqa uzildi — qayta ulanmoqda…'));
  } else if (sk && sk.hol === 'oqilmoqda') {
    ch.push(h('div', { class: 'jarayon' }, halqa(), 'Yangi xabarlar olinmoqda…'));        // bir necha soniyalik ish: karta lip etib o'chmasin
  }
  // uzoq o'qish tugadi: boshqa kompyuterda qaytadan o'qib o'tirmaslik uchun faylga saqlash taklif qilinadi
  if (skOqildi === S.bot && sk && (sk.hol === 'tugadi' || sk.hol === 'chegara')) {
    skOqildi = null;
    xabarBer("Eski xabarlar o'qib bo'lindi. Boshqa kompyuterda qayta o'qimaslik uchun faylga saqlab qo'ying.", 9000, [['Faylga saqlash…', tarixSaqla]]);
  } else if (karta && sk.hol === 'oqilmoqda' && sk.bosqich === 'eski') skOqildi = S.bot;
  if (st) {
    const qisman = st.yozishmali != null && st.yozishmali < st.kishi;
    ch.push(h('div', { class: 'stat' }, son(st.kishi) + ' kishi' + (st.guruh ? ' · ' + son(st.guruh) + ' guruh' : '') + ' · ' + son(st.xabar) + ' xabar'
      + (qisman ? ' (' + son(st.yozishmali) + " kishining yozishmasi o'qilgan)" : '')));
  }
  uygunla(q, ch);
  yozChiz();
}
// Eski xabarlar o'qilayotganini ko'rsatadigan karta. Bir marta quriladi, yangi ma'lumot kelganda joyida yangilanadi (halqa aylanishi uzilmaydi);
// server javoblari orasida ham soni har soniyada kamayib turadi — ishlayotgani ko'rinadi.
let skK = null, skOqildi = null;
function skanKarta() {
  const hl = halqa(), fz = h('span'), nom = h('b'), q1 = h('span'), q2 = h('span'), ik = h('div', { class: 'skh' }, hl, fz);
  const am = h('button', { type: 'button', class: 'ikon', onclick: () => (e._sk.hol === 'chegara' ? eskiOqi() : skanAmal(e._sk.hol === 'pauza' ? 'davom' : 'pauza')) });
  const e = h('div', { class: 'sk', role: 'group', 'aria-label': "Eski xabarlarni o'qish" }, ik, h('button', { type: 'button', class: 'skm', title: 'Bu nima? Batafsil', onclick: skanIzoh }, nom, q1, q2), am);
  const tik = () => {
    const sk = e._sk, o = (performance.now() - e._t) / 1000, yur = e._yur, tz = sk.qoldi / Math.max(sk.qolgan_s, 1);
    // taxmin serverdan ko'pi bilan bir bo'lak oldinga o'tadi
    const q = yur ? Math.max(1, Math.round(sk.qoldi - Math.min(o * tz, Math.max(120, sk.jami * .004)))) : sk.qoldi, bor = Math.max(0, sk.jami - q), k = bor / Math.max(sk.jami, 1);
    const yoz = (el, t) => { if (el.textContent !== t) el.textContent = t; };
    hl._qoy(k);
    yoz(fz, sk.hol === 'chegara' ? '' : String(Math.floor(k * (sk.jami > 1e5 ? 1000 : 100)) / (sk.jami > 1e5 ? 10 : 1)).replace('.', ',') + '%');
    yoz(q1, sk.hol === 'chegara' ? '' : son(bor) + ' / ' + son(sk.jami) + ' ta');
    const kut = Math.max(sk.tin, sk.kutish) - o, qs = Math.max(1, Math.round(sk.qolgan_s - Math.min(o, sk.qolgan_s * .1 + 5)));
    yoz(q2, !sk.aloqa ? "tiklansa o'zi davom etadi" : sk.disk ? "bo'shashi bilan o'zi davom etadi" : sk.hol === 'oqilmoqda' && (sk.tin || sk.kutish) ? qolgan(Math.max(1, Math.round(kut))) + "dan keyin o'zi davom etadi"
      : yur ? qolgan(qs) + ' qoldi' + (sk.sana ? ' · hozir ' + kun(sk.sana) : '') : sk.gacha ? kun(sk.gacha) + (sk.hol === 'pauza' ? ' gacha yetdi' : " dan berisi o'qilgan") : '');
  };
  e._qoy = sk => {
    const eski = e._sk;
    e._sk = sk; e._t = performance.now();
    e._yur = sk.hol === 'oqilmoqda' && sk.aloqa && !sk.tin && !sk.kutish && !sk.disk;
    e.classList.toggle('yuradi', e._yur);
    if (!eski || eski.hol !== sk.hol) {
      const [ikn, yozuv, t] = { oqilmoqda: ['pauza', '', "To'xtatib turish"], pauza: ['ijro', '', "O'qishni davom ettirish"], chegara: ['', "O'qish…", "Eskirog'ini ham o'qish"] }[sk.hol];
      const f = document.activeElement === am;
      am.replaceChildren(...[ikn && ikon(ikn, 18), yozuv].filter(Boolean));
      am.className = yozuv ? 'tugma kichik' : 'ikon' + (sk.hol === 'pauza' ? ' skd' : '');
      am.title = t;
      if (f) am.focus();
      ik.querySelectorAll('.ik').forEach(x => x.remove());
      if (sk.hol === 'chegara') ik.append(ikon('tarix', 20));
      e.classList.toggle('past', sk.hol === 'chegara');         // bu holat uzoq turadi: joyni kam egallasin
    }
    am.hidden = sk.hol === 'oqilmoqda' && sk.bosqich === 'yangi';        // yopiq turgan davr doim o'qiladi: to'xtatib bo'lmaydi
    nom.textContent = !sk.aloqa ? 'Aloqa uzildi' : sk.hol === 'pauza' ? "O'qish to'xtatib turilibdi" : sk.hol === 'chegara' ? son(sk.eski) + " ta eskirog'i o'qilmagan"
      : sk.tin || sk.kutish ? "Telegram tanaffus so'radi" : sk.disk ? 'Disk band, kutilyapti' : sk.bosqich === 'yangi' ? 'Yangi xabarlar olinmoqda' : "Eski xabarlar o'qilmoqda";
    tik();
  };
  const soat = setInterval(() => { if (!e.isConnected) clearInterval(soat); else if (e._yur || e._sk.tin || e._sk.kutish) tik(); }, 1000);
  return e;
}
async function skanIzoh() {
  const sk = S.skan;
  if (!sk) return;
  const tz = sk.hol === 'oqilmoqda' && sk.qolgan_s ? Math.round(sk.qoldi / sk.qolgan_s) : 0;
  const v = await sora("Eski xabarlar nega o'qiladi?", [
    "Telegram botlarga yozishmalarni tayyor ro'yxat qilib bermaydi. Shuning uchun ilova ularni yangisidan boshlab bir marta o'qib chiqadi va shu kompyuterga saqlaydi. Keyingi safar faqat yangilari olinadi.",
    "O'qish fonda ketadi: shu paytda ham yozishmalarni ochib, javob yozavering. Ilova yopilsa, keyin to'xtagan joyidan davom etadi.",
    sk.tez ? (tz ? 'Hozirgi tezligi: sekundiga taxminan ' + son(tz) + ' ta. ' : '') + "Botning o'zi ishlatadigan limitga tegilmaydi, shuning uchun u sekinlashmaydi."
      : "Bu qismini Telegram sekin beradi va limiti botning o'zi bilan umumiy. Bot javob berishda kechikmasin deb sekundiga " + String(sk.tezlik).replace('.', ',') + " tadan ko'p o'qilmaydi.",
    "Shu bot boshqa kompyuterda o'qilgan bo'lsa, kutish shart emas: u yerda «⋯» → «Tarixni faylga saqlash…» ni bosing, bu yerda esa o'sha faylni oching."],
  [['Tarix faylini ochish…', 'och'], ['Tushunarli', null, 'asosiy']]);
  if (v) tarixOch();
}
async function skanAmal(amal, soni) {
  try {
    const r = await api('/api/skan', { bot: S.bot, amal, soni });
    S.skan = r.skan;
    holatChiz();
  } catch (e) { xabarBer(e.message); }
}
async function eskiOqi() {
  const sk = S.skan;
  if (!sk) return;
  const ta = n => qolgan(Math.max(1, Math.round(sk.eski_s * n / Math.max(sk.eski, 1))));
  const v = await soraTanlov("Eski xabarlarni o'qish", (sk.gacha ? 'Hozir ' + kun(sk.gacha) + " dan beri yozilganlari o'qilgan. " : '')
    + (sk.tez ? "O'qish fonda ketadi, botning ishiga xalaqit bermaydi va istalgan payt to'xtatiladi. Vaqti taxminiy: juda eski xabarlarni Telegram sekinroq beradi."
      : "Bu qismini Telegram sekin beradi va limiti botning o'zi bilan umumiy: bot kechikmasin deb sekundiga " + String(sk.tezlik).replace('.', ',') + " tadan ko'p o'qilmaydi. Istalgan payt to'xtatsa bo'ladi."),
  [...[20000, 100000, 500000].filter(n => n < sk.eski * .8).map(n => ['Yana ' + son(n) + ' ta', ta(n), n]), ['Hammasi: ' + son(sk.eski) + ' ta', ta(sk.eski), 'hammasi']]);
  if (v) skanAmal(v === 'hammasi' ? v : 'yana', v === 'hammasi' ? undefined : v);
}

// ---------------------------------------------------------------- yangilanib turish
let oynaV = 0;
function toxtat() {
  // yangilanish aylanishini to'xtatadi; kutib turgan so'rov ham bekor qilinadi — aks holda har bot almashtirishda bitta ulanish
  // 25 soniyagacha band bo'lib qoladi va brauzerning bir manzilga 6 ta ulanish chegarasi tugab, hammasi qotadi
  avlod++;
  if (kutBekor) { kutBekor.abort(); kutBekor = null; }
}
async function aylan() {
  toxtat();
  const g = avlod, bekor = kutBekor = new AbortController();
  let xatoSoni = 0, royxatKerak = false, royxatV = 0;
  while (g === avlod) {
    try {
      // uzilishdan keyin avval qisqa so'rov: «kut» ning javobi 25 soniyagacha kechikadi, ogohlantirish esa aloqa qaytishi bilan yo'qolishi kerak
      if (xatoSoni) { await api('/api/holat', undefined, bekor.signal); if (g !== avlod) return; uzildi(false); }
      // boshqa botning fayli yuklanayotgan bo'lsa uning foizi ham yangilanib tursin
      const r = await api(`/api/kut?bot=${S.bot}&rev=${S.rev}` + (S.yuk.some(i => i.bot !== S.bot && yukKetadi(i)) ? '&vaqt=1' : ''), undefined, bekor.signal);
      if (g !== avlod) return;
      xatoSoni = 0; uzildi(false);
      if (r.v) {
        // ilova yangilangan bo'lsa oyna o'zini qayta yuklaydi (yozilayotgan javob yoki ochiq oynacha bo'lmasa)
        if (!oynaV) oynaV = r.v;
        else if (r.v !== oynaV && !document.querySelector('.parda') && !tahrirlar.size && !ovozlar.size && !S.uzat && !(($('#matn') || {}).value || '').trim()) { location.reload(); return; }
      }
      const yangi = r.rev !== S.rev;
      const bsozEski = JSON.stringify(S.bsoz);
      Object.assign(S, { rev: r.rev, holat: r.holat, xato: r.xato, qayta: r.qayta || 0, men: r.men || S.men, skan: r.skan, stat: r.stat, bsoz: r.soz || S.bsoz });
      holatChiz();
      if (JSON.stringify(S.bsoz) !== bsozEski) sozChiz();
      if (md && (md.jonli !== (S.holat === 'tayyor') || (yangi && (r.ozgargan == null || r.ozgargan.includes(md.peer))))) mediaYukla();
      const ketdi = yubOl(r.yub || []);            // ochiq suhbatga yuborilgan fayl yetib bordi
      yukOl(r);
      const tez = S.yub.some(x => x.holat !== 'xato') || S.yuk.some(yukKetadi);
      // fayl ketayotganda faqat foizi o'zgargan bo'lsa ro'yxat qayta so'ralmaydi; o'zgarish bo'lsa ham soniyada bir martadan ko'p emas
      if (yangi && (!(S.yub.length || tez) || r.ozgargan == null || r.ozgargan.length)) royxatKerak = true;
      if (royxatKerak && (!tez || Date.now() - royxatV > 1000)) {
        royxatKerak = false; royxatV = Date.now();
        await royxatYukla(false);
        if (g !== avlod) return;
      }
      if (yangi && pr && (r.ozgargan == null || r.ozgargan.includes(pr.d.peer))) profilYangila();
      if (yangi) {
        if (ketdi && S.uzilgan) suhbatOch(S.peer, null, true);
        else if (S.peer != null && !S.uzilgan && (ketdi || r.ozgargan == null || r.ozgargan.includes(S.peer))) await xabarYangila(ketdi ? 'past' : undefined);
        if (S.sahifa === 'stat' && Date.now() - statVaqt > 30000) statYukla();
      }
      await kut(tez ? 350 : yangi ? 1100 : 150);
    } catch (e) {
      if (g !== avlod) return;
      if (e.status === 404) { boshla(); return; }
      if (++xatoSoni >= 3) uzildi(true);
      await kut(2000);
    }
  }
}

// ---------------------------------------------------------------- ro'yxat
function qidirQoy(v) {
  S.q = v; S.qator = []; S.xq = []; S.xjami = v.trim() ? null : 0;
  jamiKeldi = false;
  if (!v.trim()) qturQol = false;
  if (!v.trim() || xqYoq) S.qtur = 'odam';
  xqTok++;
  qtabChiz(); bolimChiz();
  royxatYukla(false);
  if (v.trim() && !xqYoq) xqYukla(false);
}
function qidirOzgardi(e) {
  clearTimeout(qidirT);
  const v = e.target.value;
  qidirT = setTimeout(() => qidirQoy(v), 220);
}
function qtabChiz() {
  // qidiruv bor paytda: «Odamlar | Xabarlar» — ism bo'yicha va xabar matni bo'yicha natijalar
  const e = $('#qtab');
  if (!e) return;
  e.hidden = !S.q.trim() || xqYoq;
  if (e.hidden) return;
  const t = (tur, nom, soni) => h('button', { type: 'button', class: S.qtur === tur ? 'joriy' : '', 'aria-pressed': String(S.qtur === tur),
    onclick: () => { qturQol = true; if (S.qtur === tur) return; S.qtur = tur; qtabChiz(); royxatChiz(); $('#royxat').scrollTop = 0; } },
    nom, h('span', null, soni == null ? '…' : son(soni)));
  e.replaceChildren(t('odam', 'Odamlar', jamiKeldi ? S.jami : null), t('xabar', 'Xabarlar', S.xjami));
}
function qturAvto() {
  // ism bo'yicha hech kim topilmay, xabarlar ichida topilsa — o'sha bo'lim o'zi ochiladi (foydalanuvchi o'zi tanlamagan bo'lsa)
  if (qturQol || xqYoq || !S.q.trim() || !jamiKeldi || S.xjami == null) return;
  const t = S.jami === 0 && S.xjami > 0 ? 'xabar' : 'odam';
  if (t === S.qtur) return;
  S.qtur = t;
  qtabChiz(); royxatChiz();
  $('#royxat').scrollTop = 0;
}
async function xqYukla(qosh) {
  if (qosh && xqYuk) return;
  const tok = ++xqTok, bot = S.bot, q = S.q;
  xqYuk = true;
  try {
    const r = await api(`/api/qidir?bot=${bot}&q=${encodeURIComponent(q)}&offset=${qosh ? S.xq.length : 0}&limit=40`);
    if (tok !== xqTok || bot !== S.bot) return;
    S.xq = qosh ? S.xq.concat(r.qatorlar) : r.qatorlar;
    S.xjami = r.jami;
    qtabChiz();
    royxatChiz();
    qturAvto();
  } catch (e) {
    if (tok !== xqTok) return;
    if (e.status === 404) {       // ichki qism eski (hali qayta ishga tushirilmagan): xabar bo'yicha qidiruv ko'rsatilmaydi
      xqYoq = true; S.qtur = 'odam'; S.xjami = 0;
      qtabChiz(); royxatChiz();
      return;
    }
    if (!qosh) { S.xjami = 0; qtabChiz(); royxatChiz(); qturAvto(); }
    if (!e.aloqa) xabarBer(e.message);
  } finally { if (tok === xqTok) xqYuk = false; }
}
function xqatorQur(r) {
  const p = r.parcha || ['', '', ''];
  const oldi = p[0].length > 26 ? '…' + p[0].slice(-24) : p[0];
  return h('button', { type: 'button', class: 'qator' + (r.peer === S.peer && r.id === S.nishon ? ' tanlangan' : ''), title: 'Shu xabarni yozishmada ochish', onclick: e => { if (e.target.closest('.avaq')) profilOch(r); else suhbatOch(r.peer, r.id, false, S.q); } },
    h('div', { class: 'avaq', title: 'Profili' }, avatar(r)),
    h('div', { class: 'qm' },
      h('div', { class: 'q1' }, h('span', { class: 'qism' }, ism(r)), h('span', { class: 'qvaqt', title: r.date ? toliqSana(r.date) : '' }, r.date ? qisqaVaqt(r.date) : '')),
      h('div', { class: 'q2' }, r.out ? h('span', { class: 'kim' }, 'Bot:') : null,
        h('span', { class: 'parcha ikki' + (r.mdel ? ' och' : '') }, oldi, p[1] ? h('mark', null, p[1]) : null, p[2]))));
}
function xqChiz(box) {
  const els = S.xq.map(xqatorQur);
  if (S.xjami == null) els.push(h('div', { class: 'royxatbosh' }, 'Qidirilmoqda…'));
  else if (!S.xq.length) els.push(h('div', { class: 'royxatbosh' }, "Xabarlar ichida topilmadi. Qidiruv ilova o'qigan xabarlar ichida ishlaydi; so'zning boshidan yozing."));
  else if (S.xq.length < S.xjami) els.push(h('div', { class: 'yana' }, son(S.xjami) + ' tadan ' + son(S.xq.length) + " tasi ko'rsatilgan — pastga suring"));
  else els.push(h('div', { class: 'yana' }, 'Topildi: ' + son(S.xjami)));
  const st = box.scrollTop;
  box.replaceChildren(...els);
  box.scrollTop = st;
  qatorEl = new Map();
}
async function royxatYukla(qosh) {
  if (qosh && royxatYuk) return;
  const kerak = qosh ? 80 : Math.max(80, S.qator.length);
  const bosh = qosh ? S.qator.filter(x => !x.qoldi).length : 0;
  const tok = ++royxatTok, bot = S.bot;
  const manzil = `/api/suhbatlar?bot=${bot}&q=${encodeURIComponent(S.q)}&tartib=${S.tartib}&tur=${encodeURIComponent(S.tur)}`;
  royxatYuk = true;
  try {
    // server bir so'rovda ko'pi bilan 600 qator beradi. Ro'yxat undan uzun yuklangan bo'lsa (pastga uzoq surilgan), bo'laklab olinadi:
    // aks holda har yangilanishda ro'yxat 600 qatorga qisqarib, turgan joy tepaga sakrab ketardi
    let r = null, olindi = 0;
    for (let i = 0; i < 50; i++) {
      const n = Math.min(600, kerak - olindi);
      const d = await api(`${manzil}&offset=${bosh + olindi}&limit=${n}`);
      if (tok !== royxatTok || bot !== S.bot) return;
      olindi += d.qatorlar.length;
      if (!r) r = d;
      else { const bor = new Set(r.qatorlar.map(x => x.peer)); r.qatorlar = r.qatorlar.concat(d.qatorlar.filter(x => !bor.has(x.peer))); }
      if (d.qatorlar.length < n || olindi >= kerak) break;
    }
    S.sanoq = r.sanoq || null;
    if (S.tur.startsWith('jild:') && S.sanoq && !S.sanoq.jildlar.some(j => 'jild:' + j.id === S.tur)) { bolimTanla('hammasi'); return; }
    if (S.tur === 'oqilmagan' && !qosh && !S.q.trim() && S.peer != null && !r.qatorlar.some(x => x.peer === S.peer)) {
      // ochiq suhbat o'qilgach ro'yxatdan darrov yo'qolib qolmaydi: boshqasiga o'tguncha joyida turadi
      const i = S.qator.findIndex(x => x.peer === S.peer);
      if (i >= 0) r.qatorlar.splice(Math.min(i, r.qatorlar.length), 0, Object.assign({}, S.qator[i], { oq: 0, belgi: 0, qoldi: true }));
    }
    if (qosh) { const bor = new Set(S.qator.map(x => x.peer)); S.qator = S.qator.concat(r.qatorlar.filter(x => !bor.has(x.peer))); }      // orada ro'yxat surilgan bo'lsa qator ikki marta chiqmaydi
    else S.qator = r.qatorlar;
    S.jami = r.jami;
    jamiKeldi = true;
    qtabChiz(); bolimChiz(); sarlavhaChiz(); tanlovChiz();
    royxatChiz();
    qturAvto();
  } catch (e) {
    if (!e.aloqa) xabarBer(e.message);
  } finally { if (tok === royxatTok) royxatYuk = false; }
}
function royxatScroll(e) {
  const b = e.currentTarget, pastda = b.scrollHeight - b.scrollTop - b.clientHeight < 500;
  if (S.q.trim() && S.qtur === 'xabar') { if (pastda && S.xq.length < (S.xjami || 0)) xqYukla(true); return; }
  if (S.qator.length < S.jami && pastda) royxatYukla(true);
}
function qatorQur(r) {
  const tn = !!S.tanlov && S.tanlov.has(r.peer), ov = r.peer !== S.peer && ovozlar.has(kal(S.bot, r.peer));
  // «Kuzatuv» bo'limida qator oxirgi xabarni emas, so'z uchragan xabarni ko'rsatadi: bosilsa yozishma o'sha joydan ochiladi
  const kz = !!r.kuzatuv;
  const qr = kz || r.peer === S.peer ? null : ov ? { t: 'ovozli xabar' } : qor[r.peer];
  // o'ngdagi belgi: o'qilmaganlar soni (0 bo'lsa hech narsa), qo'lda «o'qilmagan» qilingan — nuqta, qadalgan — to'g'nag'ich
  const belgi = kz ? (r.kz ? h('span', { class: 'soni nuqta', title: "Hali ko'rilmagan" }) : null) : r.oq ? h('span', { class: 'soni' + (r.jim ? ' jim' : ''), title: son(r.oq) + " ta o'qilmagan xabar" }, ixcham(r.oq))
    : r.belgi ? h('span', { class: 'soni nuqta' + (r.jim ? ' jim' : ''), title: "O'qilmagan deb belgilangan" })
    : r.qadalgan && !S.q.trim() ? h('span', { class: 'qikon', title: 'Qadalgan' }, ikon('qada', 15)) : null;
  return h('button', { type: 'button', class: 'qator' + (r.peer === S.peer ? ' tanlangan' : '') + (tn ? ' belgilangan' : ''),
    'aria-pressed': S.tanlov ? String(tn) : null,
    onclick: e => { if (S.tanlov || e.ctrlKey) tanlovAlmash(r); else if (e.target.closest('.avaq')) profilOch(r); else suhbatOch(r.peer, kz ? r.kuzat : undefined, false, kz ? (S.bsoz || {}).kuzat : null); },
    oncontextmenu: e => { e.preventDefault(); kmenyu(e, suhbatBandlar(tn ? tanlanganlar() : [r])); } },
    h('div', { class: 'avaq', title: S.tanlov ? null : 'Profili' }, avatar(r), tn ? h('span', { class: 'avab' }, ikon('belgi', 13)) : null),
    h('div', { class: 'qm' },
      h('div', { class: 'q1' }, h('span', { class: 'qism' }, ism(r)), r.is_bot ? h('span', { class: 'nishon' }, 'bot') : null,
        r.jim ? h('span', { class: 'qikon', title: 'Ovozsiz' }, ikon('jim', 14)) : null,
        r.toxtatgan ? h('span', { class: 'qikon', title: "Botni to'xtatgan (bloklagan)" }, ikon('taqiq', 13)) : null,
        r.jv ? h('span', { class: 'qikon jv', title: 'Bot javob bermagan' }, ikon('soat', 14)) : null,
        r.kz && !kz ? h('span', { class: 'qikon kz', title: "Kuzatuv so'zi uchragan xabar bor" }, ikon('koz', 14)) : null,
        h('span', { class: 'qvaqt', title: (kz && r.mdate) || r.last_date ? toliqSana((kz && r.mdate) || r.last_date) : '' }, kz && r.mdate ? qisqaVaqt(r.mdate) : r.last_date ? qisqaVaqt(r.last_date) : '')),
      h('div', { class: 'q2' }, qr ? h('span', { class: 'kim qorl' }, 'Qoralama:') : r.out ? h('span', { class: 'kim' }, 'Bot:') : null,
        h('span', { class: 'parcha' + (qr ? '' : !r.n ? ' yoq' : r.mdel ? ' och' : '') },
          qr ? qr.t.trim().replace(/\s+/g, ' ').slice(0, 160) || 'javob' : r.n ? parcha(r) : "yozishmasi hali o'qilmagan"),
        S.tartib === 'kop' && r.n_in ? h('span', { class: 'nechta', title: "O'zi yozgan xabarlar soni" }, son(r.n_in) + ' ta') : null,
        belgi)));
}
function royxatTugma(e) {
  // ro'yxatda ↑ ↓ bilan yurish (Enter — ochish)
  if ((e.key !== 'ArrowDown' && e.key !== 'ArrowUp') || e.altKey || e.ctrlKey || !e.target.classList.contains('qator')) return;
  let q = e.target;
  e.preventDefault();
  do q = e.key === 'ArrowDown' ? q.nextElementSibling : q.previousElementSibling; while (q && !q.classList.contains('qator'));
  if (q) q.focus(); else if (e.key === 'ArrowUp') $('#q').focus();
}
function royxatChiz() {
  const box = $('#royxat');
  if (!box) return;
  if (S.q.trim() && S.qtur === 'xabar') { xqChiz(box); return; }
  const yangi = new Map(), els = [], fk = [...qatorEl].find(([, e]) => e === document.activeElement);
  const sn = S.sanoq || {}, ust = (k, qur) => (box._ust || (box._ust = {}))[k] || (box._ust[k] = h('div', { class: 'royxatust' }, qur()));
  const ustT = (ik, nom, fn) => h('button', { type: 'button', class: 'tugma kichik', onclick: fn }, ikon(ik, 14), nom);
  if (S.q.trim()) { /* qidiruvda bo'lim tugmalari ko'rsatilmaydi */ }
  else if (S.tur === 'oqilmagan' && S.jami) els.push(ust('oq', () => ustT('belgi', "Hammasini o'qilgan qilish", () => hammasiOqildi('hammasi'))));
  else if (S.tur === 'javobsiz' && S.jami) els.push(ust('jv', () => ustT('belgi', 'Hammasiga javob kerak emas', javobKerakmasHamma)));
  else if (S.tur === 'kuzatuv') els.push(ust(sn.kuzatuv ? 'kz1' : 'kz0', () => [ustT('qalam', "So'zlar…", kuzatOch),
    sn.kuzatuv ? ustT('belgi', "Hammasini ko'rilgan qilish", () => belgiYoz('kuzat_korildi', null)) : null]));
  for (const r of S.qator) {
    const qr = qor[r.peer];
    const sig = JSON.stringify(r) + (r.peer === S.peer ? '*' : ovozlar.has(kal(S.bot, r.peer)) ? '~o' : qr ? qr.t + '~' : '') + (S.tanlov ? (S.tanlov.has(r.peer) ? '+' : '-') : '')
      + (S.tartib === 'kop' ? 'k' : '') + S.holat;
    let e = qatorEl.get(r.peer);
    if (!e || e._sig !== sig) { e = qatorQur(r); e._sig = sig; }
    yangi.set(r.peer, e); els.push(e);
  }
  qatorEl = yangi;
  if (!S.qator.length) {
    let t = 'Bu botga hali hech kim yozmagan.';
    if (S.q) t = S.q.trim() && S.xjami == null && !xqYoq ? 'Qidirilmoqda…' : 'Hech kim topilmadi.';
    else if (S.tur === 'oqilmagan') t = "O'qilmagan xabar yo'q.";
    else if (S.tur === 'arxiv') t = "Arxiv bo'sh.";
    else if (S.tur === 'javobsiz') t = "Javobsiz suhbat yo'q: bot hammaga javob bergan.";
    else if (S.tur === 'kuzatuv') t = sn.kuzat_bor ? "Kuzatuv so'zlari uchragan xabar hali yo'q." : "Kuzatuv so'zlari kiritilmagan. Yuqoridagi «So'zlar» tugmasini bosing.";
    else if (S.tur !== 'hammasi') t = "Bu jild bo'sh. Suhbat ustida o'ng tugmani bosib, «Jildga qo'shish» ni tanlang.";
    else if (S.holat !== 'tayyor' && S.holat !== 'token' && S.holat !== 'xato') t = 'Ulanmoqda…';
    else if (S.skan && S.skan.hol === 'oqilmoqda') t = "Xabarlar o'qilmoqda…";
    els.push(h('div', { class: 'royxatbosh' }, t));
  } else if (S.qator.length < S.jami) {
    els.push(h('div', { class: 'yana' }, son(S.jami) + ' tadan ' + son(S.qator.length) + " tasi ko'rsatilgan — pastga suring"));
  } else if (S.q) {
    els.push(h('div', { class: 'yana' }, 'Topildi: ' + son(S.jami)));
  }
  const st = box.scrollTop;
  uygunla(box, els);
  box.scrollTop = st;
  if (fk && document.activeElement !== fk[1] && yangi.has(fk[0])) yangi.get(fk[0]).focus({ preventScroll: true });      // qator qayta chizildi: kursor joyida qoladi
}

// ---------------------------------------------------------------- suhbat
function suhbatBosh() {
  const s = $('#suhbat');
  if (!s) return;
  dgTozala();
  s.className = 'suhbat bosh';
  s.replaceChildren(h('div', { class: 'boshq' }, h('span', { class: 'bbel' }, ikon('suhbat', 30)), h('h2', null, 'Suhbatni tanlang'),
    h('p', null, "Chapdagi ro'yxat — botga yozgan odamlar. Birini bossangiz, yozishma shu yerda ochiladi."),
    h('p', { class: 'btug' }, h('kbd', null, 'Ctrl'), h('kbd', null, 'K'), h('span', null, 'qidirish'), h('kbd', null, 'F1'), h('span', null, 'hamma tugmalar'))));
}
async function suhbatOch(peer, atrof, oxiriga, soz) {
  // atrof — xabar ID si: qidiruvdan kelganda yozishma shu xabar atrofidan ochiladi; soz — o'sha xabarda belgilanadigan topilgan so'z;
  // oxiriga — o'qilmagan joyidan emas, eng oxiridan ochilsin
  kmYop();
  Object.assign(S, { peer, xabar: [], yana: false, suhbat: null, uzilgan: false, nishon: atrof || null, topil: atrof && soz ? { re: topilSoz(soz), id: atrof } : null, sahifa: null, chek: null, javobga: null, xtanlov: null,
    uzat: S.uzat && S.uzat.bot === S.bot && S.uzat.peer === peer ? S.uzat : null,
    tahrir: tahrirlar.get(kal(S.bot, peer)) || null });
  xabarEl = new Map();
  dgTozala();
  const bot = S.bot, t = ++ochT;
  ochJ = true;          // joyi aniq bo'lguncha hech narsa «o'qildi» deb belgilanmaydi
  try { localStorage.setItem('peer:' + bot, peer); } catch (e) { /* muhim emas */ }
  $('#ilova').classList.add('ochiq');
  royxatChiz();
  const m = $('#suhbat');
  m.className = 'suhbat';
  m.replaceChildren(h('div', { class: 'sboshq' }, h('header', { class: 'sbosh', id: 'sbosh' }), h('div', { class: 'xtq', id: 'xtq', hidden: true, role: 'toolbar', 'aria-label': 'Tanlangan xabarlar' })),
    h('div', { class: 'xo' },
      h('div', { class: 'xabarlar', id: 'xabarlar', onscroll: xabarScroll }),
      h('button', { type: 'button', class: 'suzuvchi', id: 'suzuvchi', title: "Boshqa sanaga o'tish", onclick: e => sanaTanla(e.currentTarget, e.currentTarget._t) }),
      h('button', { type: 'button', class: 'pastga', id: 'pastga', hidden: true, title: 'Oxirgi xabarlarga (Alt+Enter)', onclick: pastgaBos }, ikon('pastga', 18))),
    h('div', { class: 'yozq', id: 'yozq' }));
  const box = $('#xabarlar');
  box.addEventListener('click', xabarBos, true);   // tanlash rejimida bosish xabar ichidagi havola va tugmalarga yetib bormaydi
  new ResizeObserver(() => {                       // yozish maydoni kattalashsa oxirgi xabar uning ostida qolib ketmaydi
    box._boy = box.clientHeight;
    if (box._past) box.scrollTop = box.scrollHeight;
    pastgaChiz(); xabarchaJoy();
  }).observe(box);
  sboshChiz(); yozChiz();
  mediaYukla();
  try {
    const r = await api(`/api/xabarlar?bot=${bot}&peer=${peer}` + (atrof ? '&atrof=' + atrof : ''));
    if (S.peer !== peer || S.bot !== bot) return;
    if (!r.suhbat && !r.xabarlar.length) {          // bunday suhbat yo'q (masalan, ma'lumot o'chirilgan)
      localStorage.removeItem('peer:' + bot);
      S.peer = null; S.xtanlov = null; mediaYop(); royxatChiz(); suhbatBosh();
      return;
    }
    const oq = r.suhbat ? r.suhbat.oq || 0 : 0;
    Object.assign(S, { xabar: r.xabarlar, yana: r.yana, suhbat: r.suhbat, uzilgan: !!r.uzilgan, chek: oq ? r.suhbat.korilgan || 0 : null });
    sboshChiz(); yozChiz(); xabarChiz(atrof ? 'nishon' : 'past');
    mediaChiz();
    if (!atrof) {
      if (oq && !oxiriga) {
        // Telegram'dagidek birinchi o'qilmagan xabardan ochiladi: u hali yuklanmagan bo'lsa eskirog'i ham olinadi
        for (let i = 0; i < 8 && S.peer === peer && S.yana && S.xabar.length && S.xabar[0].id > S.chek
          && S.xabar.filter(x => kirgan(x) && x.id > S.chek).length < oq; i++) await eskiYukla();
        if (S.peer !== peer || S.bot !== bot) return;
        xabarChiz('oqilmagan');
      }
      await toldir();
    }
    if (S.peer !== peer || S.bot !== bot) return;
    if (r.suhbat && r.suhbat.belgi && !oq && faolmi()) belgiYoz('oqildi', [peer]);       // qo'lda «o'qilmagan» qilingan suhbat ochildi
    if (r.suhbat && r.suhbat.kz && faolmi()) belgiYoz('kuzat_korildi', [peer]);           // kuzatuv so'zi uchragan suhbat ochildi: ko'rildi
  } catch (e) { xabarBer(e.message); } finally {
    if (t === ochT) { ochJ = false; ochV = performance.now(); korildi(); }
  }
}
async function korildi() {
  // ekranda ko'ringan joygacha «o'qilgan» deb belgilanadi — faqat oyna oldinda turganda (Telegram'dagidek)
  const r = S.suhbat, box = $('#xabarlar'), peer = S.peer, bot = S.bot;
  if (korYuk || ochJ || !r || !r.oq || !box || !faolmi() || $('.parda')) return;
  const past = box.getBoundingClientRect().bottom - 8, chek = r.korilgan || 0;
  let gacha = 0;
  for (let i = S.xabar.length - 1; i >= 0; i--) {
    const e = xabarEl.get(S.xabar[i].id);
    if (e && e.lastElementChild.getBoundingClientRect().top < past) { gacha = S.xabar[i].id; break; }
  }
  const korindi = S.xabar.filter(x => kirgan(x) && x.id > chek && x.id <= gacha).length;
  if (!korindi) return;
  korYuk = true;
  let ok = false;
  try {
    await api('/api/belgi', { bot, amal: 'oqildi', peers: [peer], qiymat: gacha });
    ok = S.peer === peer && S.bot === bot && !!S.suhbat;
    if (ok) {
      const s = S.suhbat, q = S.qator.find(x => x.peer === peer);
      s.korilgan = Math.max(s.korilgan || 0, gacha); s.belgi = 0;
      s.oq = S.uzilgan ? Math.max(0, r.oq - korindi) : S.xabar.filter(x => kirgan(x) && x.id > s.korilgan).length;
      pastgaChiz();
      if (q) { q.oq = s.oq; q.belgi = 0; royxatChiz(); }
      if (!s.oq) royxatYukla(false);           // bo'limlar va sarlavhadagi sonlar ham darrov kamaysin
    }
  } catch (e) { /* keyingi safar qayta uriniladi */ }
  korYuk = false;
  if (ok) korildi();           // so'rov ketguncha pastga surilgan bo'lishi mumkin
}
async function suhbatYangila() {
  // faqat ochiq suhbatning ma'lumoti (belgilar, izoh, jildlar) yangilanadi, xabarlarga tegilmaydi
  const peer = S.peer, bot = S.bot;
  if (peer == null) return;
  try {
    const r = await api(`/api/xabarlar?bot=${bot}&peer=${peer}&keyin=1000000000000000`);
    if (S.peer === peer && S.bot === bot && r.suhbat) { S.suhbat = r.suhbat; sboshChiz(); pastgaChiz(); }
  } catch (e) { /* keyingi aylanishda yangilanadi */ }
}
async function xabargaOt(id) {
  // shu xabarga o'tadi va yoritib qo'yadi; yuklanmagan bo'lsa — uning atrofini yuklaydi
  const peer = S.peer, bot = S.bot;
  if (!id || peer == null) return;
  if (!S.xabar.some(x => x.id === id)) {
    try {
      const r = await api(`/api/xabarlar?bot=${bot}&peer=${peer}&atrof=${id}`);
      if (S.peer !== peer || S.bot !== bot) return;
      Object.assign(S, { xabar: r.xabarlar, yana: r.yana, suhbat: r.suhbat, uzilgan: !!r.uzilgan });
    } catch (e) { xabarBer(e.message); return; }
  }
  S.nishon = id;
  xabarChiz('nishon');
}
async function xabarYangila(rejim) {
  const peer = S.peer, bot = S.bot;
  if (peer == null || S.uzilgan) return;        // eski joyi ochiq turganda oxirgi xabarlar yuklanmaydi
  const dan = S.xabar.length ? '&dan=' + S.xabar[0].id : '';
  try {
    const r = await api(`/api/xabarlar?bot=${bot}&peer=${peer}${dan}`);
    if (S.peer !== peer || S.bot !== bot) return;
    // foydalanuvchi boshqa oynada bo'lganda kelgan xabarlar «O'qilmagan xabarlar» chizig'i bilan ajratiladi
    if (r.suhbat && r.suhbat.oq && !(S.suhbat && S.suhbat.oq) && !faolmi()) S.chek = r.suhbat.korilgan || 0;
    Object.assign(S, { xabar: r.xabarlar, yana: r.yana, suhbat: r.suhbat });
    sboshChiz(); xabarChiz(rejim); tahrirQara(); korildi();
  } catch (e) { /* keyingi aylanishda qayta uriniladi */ }
}
async function eskiYukla() {
  if (!S.yana || eskiYuk || !S.xabar.length) return;
  eskiYuk = true;
  const peer = S.peer;
  try {
    const r = await api(`/api/xabarlar?bot=${S.bot}&peer=${peer}&oldin=${S.xabar[0].id}`);
    if (S.peer === peer) { S.xabar = r.xabarlar.concat(S.xabar); S.yana = r.yana; xabarChiz('yuqori'); }
  } catch (e) { /* keyin qayta uriniladi */ }
  eskiYuk = false;
}
async function toldir() {
  // ekran to'lmagan bo'lsa eskiroq xabarlarni ham yuklaydi
  const peer = S.peer;
  for (let i = 0; i < 6; i++) {
    const box = $('#xabarlar');
    if (!box || S.peer !== peer || !S.yana || box.scrollHeight > box.clientHeight + 200) return;
    await eskiYukla();
  }
}
async function yangiYukla() {
  // yozishmaning eski joyi ochilgan (qidiruvdan): pastga surilganda keyingi xabarlar yuklanadi
  if (!S.uzilgan || yangiYuk || !S.xabar.length) return;
  yangiYuk = true;
  const peer = S.peer, bot = S.bot;
  try {
    const r = await api(`/api/xabarlar?bot=${bot}&peer=${peer}&keyin=${S.xabar[S.xabar.length - 1].id}`);
    if (S.peer === peer && S.bot === bot) { S.xabar = S.xabar.concat(r.xabarlar); S.uzilgan = !!r.uzilgan; xabarChiz(); }
  } catch (e) { /* keyin qayta uriniladi */ }
  yangiYuk = false;
}
function xabarScroll(e) {
  const b = e.currentTarget;
  if (b.scrollTop < 300) eskiYukla();
  if (S.uzilgan && b.scrollHeight - b.scrollTop - b.clientHeight < 300) yangiYukla();
  pastgaChiz();
  suzuvchiChiz();
  korildi();
}
let suzT = null;
function suzuvchiChiz() {
  // surilayotganda tepada turgan xabarning sanasi ko'rinib turadi (bosilsa — taqvim), to'xtagach o'zi yo'qoladi. Kunning o'z sarlavhasi ko'rinib tursa chiqmaydi
  const box = $('#xabarlar'), e = $('#suzuvchi'), r = S.xabar;
  if (!box || !e) return;
  const tepa = box.getBoundingClientRect().top, joy = n => xabarEl.get(r[n].id).getBoundingClientRect();
  // suhbat endigina ochilganda (o'zi kerakli joyga suriladi) chiqmaydi
  let a = 0, z = r.length - 1, kor = z >= 0 && !ochJ && performance.now() - ochV > 400 && box.scrollHeight - box.scrollTop - box.clientHeight > 120;
  if (kor) {
    while (a < z) { const o = (a + z) >> 1; if (joy(o).bottom > tepa + 6) z = o; else a = o + 1; }          // tepadagi birinchi ko'rinayotgan xabar
    const kn = xabarEl.get(r[a].id).querySelector('.kunaj button');
    if (kn && kn.getBoundingClientRect().bottom > tepa) kor = false;
    else {
      // keyingi kunning sarlavhasi yaqinlashsa, suzuvchisi tepaga surilib joy beradi
      let sur = 0;
      for (let n = a + 1; n < r.length && joy(n).top < tepa + 44; n++) { const k = xabarEl.get(r[n].id).querySelector('.kunaj button'); if (k) { sur = Math.min(0, k.getBoundingClientRect().top - tepa - 40); break; } }
      e._t = r[a].date;
      e.textContent = kun(e._t);
      e.style.transform = 'translate(-50%, ' + Math.round(sur) + 'px)';
    }
  }
  e.classList.toggle('kor', kor);
  clearTimeout(suzT);
  if (kor) suzT = setTimeout(function yoq() { if (e.matches(':hover, :focus-visible')) suzT = setTimeout(yoq, 900); else e.classList.remove('kor'); }, 1800);
}
function pastgaChiz() {
  const b = $('#pastga'), box = $('#xabarlar');
  if (!b || !box) return;
  const oq = S.suhbat ? S.suhbat.oq || 0 : 0, qoldi = box.scrollHeight - box.scrollTop - box.clientHeight;
  if (box._boy === box.clientHeight) box._past = qoldi < 4;       // bo'yi hozirgina o'zgargan bo'lsa oldingi holati turadi (ResizeObserver surib qo'yadi)
  b.hidden = !(S.uzilgan || qoldi > (oq ? 120 : 700));
  if (b._oq !== oq) { b._oq = oq; b.replaceChildren(ikon('pastga', 18), ...(oq ? [h('span', { class: 'soni' }, ixcham(oq))] : [])); }
}
function pastgaBos() {
  if (S.uzilgan) { suhbatOch(S.peer, null, true); return; }
  const box = $('#xabarlar');
  if (box) box.scrollTo({ top: box.scrollHeight, behavior: 'smooth' });
}
function sboshChiz() {
  const e = $('#sbosh');
  const r = S.suhbat || S.qator.find(x => x.peer === S.peer);
  if (!e || !r) return;
  const jl = ((S.sanoq && S.sanoq.jildlar) || []).filter(j => (r.jildlar || []).includes(j.id)).map(j => j.nom);
  const sig = JSON.stringify(Object.assign({}, r, { oq: 0, korilgan: 0, belgi: 0, last_id: 0 })) + S.holat + jl.join('|');
  if (e._sig === sig) return;
  e._sig = sig;
  const q1 = [], q2 = [];                 // q1 ko'rinib turadi, hammasi sichqoncha ustiga kelganda va profilda
  if (r.peer > 0) {
    if (r.username) q1.push('@' + r.username);
    q1.push('ID ' + r.peer);
    if (r.phone) q2.push(r.phone);
    if (r.lang) q2.push('tili: ' + tilNom(r.lang));
  } else {
    q1.push('guruh');
    if (r.members) q1.push(son(r.members) + " a'zo");
  }
  if (r.n) { q1.push(son(r.n) + ' ta xabar'); q2.push("o'zi yozgani " + son(r.n_in) + ' ta'); }
  else if (r.n === 0 && r.last_date) q1.push('oxirgi faollik: ' + kun(r.last_date));
  if (r.first_date) q2.push('birinchi marta: ' + kun(r.first_date));
  let havola = null;
  if (r.peer > 0 && !r.udel) {
    havola = r.username
      ? h('a', { class: 'tugma kichik ikonli', href: 'https://t.me/' + encodeURIComponent(r.username), target: '_blank', rel: 'noopener noreferrer' })
      : h('a', { class: 'tugma kichik ikonli', href: 'tg://user?id=' + r.peer });
    havola.title = "Suhbatdoshni Telegram'da ochish";
    havola.append(ikon('tg', 18), h('span', null, "Telegram'da ochish"));        // tor joyda faqat ikonkasi ko'rinadi
  }
  uygunla(e, [
    h('button', { type: 'button', class: 'ikon orqaga', title: "Ro'yxatga qaytish", onclick: () => $('#ilova').classList.remove('ochiq') }, ikon('orqaga', 20)),
    h('button', { type: 'button', class: 'sbava', title: 'Profili (Ctrl+P)', onclick: () => profilOch(S.suhbat || r) }, avatar(r)),
    h('div', { class: 'sb1' },
      h('div', { class: 'sbnom' }, h('button', { type: 'button', class: 'sbism', title: ism(r) + ' — profilini ochish', onclick: () => profilOch(S.suhbat || r) }, h('b', null, ism(r))), r.jim ? h('span', { class: 'qikon', title: 'Ovozsiz' }, ikon('jim', 15)) : null,
        r.is_bot ? h('span', { class: 'nishon' }, 'bot') : null, r.premium ? h('span', { class: 'nishon' }, 'premium') : null,
        r.toxtatgan ? h('span', { class: 'nishon xavf', title: "Botni to'xtatgan (bloklagan): " + toliqSana(r.toxtatgan) }, "botni to'xtatgan") : null,
        jl.map(n => h('span', { class: 'nishon jl', title: 'Jild' }, n))),
      h('div', { class: 'sbq', title: q1.concat(q2).join('\n') }, q1.join(' · ')),
      r.izoh ? h('button', { type: 'button', class: 'sbizoh', title: r.izoh + "\n\n(o'zgartirish uchun bosing)", onclick: () => izohYoz(r) }, ikon('izoh', 14), h('span', null, r.izoh.replace(/\s+/g, ' '))) : null),
    havola,
    h('button', { type: 'button', class: 'ikon', title: 'Shu suhbatda qidirish (Ctrl+F)', onclick: izlaOch }, ikon('qidir', 19)),
    h('button', { type: 'button', class: 'ikon' + (md ? ' yoniq' : ''), id: 'mediat', title: 'Rasm va fayllar (Ctrl+G)', 'aria-pressed': String(!!md), onclick: mediaAlm }, ikon('rasm', 20)),
    h('button', { type: 'button', class: 'ikon', title: 'Suhbat menyusi (Ctrl+\\)', 'aria-haspopup': 'menu', onclick: ev => {
      const s = S.suhbat || r;
      kmenyu(ev.currentTarget, [{ ik: 'qidir', t: 'Shu suhbatda qidirish', fn: izlaOch },
        s.n ? { ik: 'taqvim', t: "Sanaga o'tish…", fn: () => sanaTanla($('#sbosh .ikon:last-child')) } : null, md ? null : { ik: 'rasm', t: 'Rasm va fayllar', fn: mediaAlm },
        s.n ? { ik: 'yukla', t: 'Faylga saqlash…', fn: eksportOch } : null, '-', ...suhbatBandlar([s], true)]);
    } }, ikon('yana', 20))].filter(Boolean));
}
// ---------------------------------------------------------------- xabar ichida topilgan so'z
// Qidiruvdan ochilgan xabarda topilgan so'z sariq bilan belgilanadi (ro'yxatdagidek). Xabarning o'ziga tegilmaydi (CSS Highlight):
// nusxa olish, qayta chizish va o'ynab turgan ovozga ta'siri yo'q.
const topilgan = window.Highlight && window.CSS && CSS.highlights ? new Highlight() : null;
if (topilgan) CSS.highlights.set('topilgan', topilgan);
const TOPIL_AP = "['ʻʼ’‘`´]", qochir = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
function topilSoz(r) {
  // r — so'rov yoki kuzatuv so'zlari. Qidiruvning o'zidagi qoida: so'z boshidan mos kelsa bas, apostroflar farq qilmaydi
  const ap = new RegExp(TOPIL_AP, 'g'), soz = q => (String(q).replace(ap, '').match(/[\p{L}\p{N}_]+/gu) || []).map(s => [...s].map(qochir).join(TOPIL_AP + '?'));
  const s = Array.isArray(r) ? r.map(q => soz(q).join('[^\\p{L}\\p{N}_]+')) : soz(r);
  const t = s.filter(Boolean).sort((a, b) => b.length - a.length);
  return t.length ? new RegExp('(?<![\\p{L}\\p{N}_])(?:' + t.join('|') + ')', 'giu') : null;
}
function topilBelgi() {
  // S.topil = { re, id }: id bo'lsa faqat o'sha xabarda, bo'lmasa (suhbat ichida qidirish) yuklangan hamma xabarda belgilanadi
  if (!topilgan) return;
  topilgan.clear();
  const o = S.topil;
  if (!o || !o.re) return;
  for (const e of o.id ? [xabarEl.get(o.id)] : xabarEl.values()) {
    for (const q of e ? e.querySelectorAll('.matn') : []) {
      const tg = [], w = document.createTreeWalker(q, NodeFilter.SHOW_TEXT);
      let t = '';
      for (let n = w.nextNode(); n; n = w.nextNode()) { tg.push([n, t.length]); t += n.data; }
      const joy = i => { let k = tg.length - 1; while (k && tg[k][1] > i) k--; return [tg[k][0], i - tg[k][1]]; };
      for (const m of t.matchAll(o.re)) {
        const g = document.createRange();
        g.setStart(...joy(m.index)); g.setEnd(...joy(m.index + m[0].length - 1)); g.setEnd(g.endContainer, g.endOffset + 1);
        topilgan.add(g);
      }
    }
  }
}
const havolaEl = (u, ich, izoh) => h('a', { href: u, target: '_blank', rel: 'noopener noreferrer', title: izoh || null }, ich);
function havolali(t) {
  // oddiy matn: ichidagi http(s) manzillar havolaga aylanadi
  const re = /https?:\/\/[^\s<>"']+/g, ch = [];
  let i = 0, m;
  while ((m = re.exec(t))) {
    const u = m[0].replace(/[.,;:!?)\]}]+$/, '');
    if (u.length < 9) continue;
    if (m.index > i) ch.push(t.slice(i, m.index));
    ch.push(havolaEl(u, u));
    i = m.index + u.length;
    re.lastIndex = i;
  }
  if (i < t.length) ch.push(t.slice(i));
  return ch;
}
function bezakEl(e, matn, ich) {
  // Telegram bezagi: [tur, boshi, uzunligi(, havola)]. Havolaning asl manzili maslahatda ko'rinadi; faqat http(s) va tg
  switch (e[0]) {
    case 'b': return h('b', null, ich);
    case 'i': return h('i', null, ich);
    case 'u': return h('u', null, ich);
    case 's': return h('s', null, ich);
    case 'c': return h('code', null, ich);
    case 'p': return h('code', { class: 'blok' }, ich);
    case 'q': return h('span', { class: 'iqtibos' }, ich);
    case 'y': { const s = h('span', { class: 'spoyler', title: "Ko'rsatish", onclick: () => { s.classList.add('ochiq'); s.title = ''; } }, ich); return s; }
    case 'm': return /^@\w{3,}$/.test(matn) ? havolaEl('https://t.me/' + matn.slice(1), ich) : ich;
    case 'l': case 'h': {
      const u = e[0] === 'h' ? String(e[3] || '') : /^[a-z][a-z0-9+.-]*:\/\//i.test(matn) ? matn : 'https://' + matn;
      return /^(https?|tg):\/\//i.test(u) ? havolaEl(u, ich, u === matn ? null : u) : ich;
    }
    default: return ich;
  }
}
function bezakla(t, a, z, ent, havolada) {
  // ent — boshi bo'yicha saralangan, ichma-ich bezaklar; begona matn faqat matn tuguni bo'lib qo'yiladi
  const ch = [], oddiy = (x, y) => (havolada ? [t.slice(x, y)] : havolali(t.slice(x, y)));
  let i = a, k = 0;
  while (k < ent.length) {
    const e = ent[k++], s = Math.max(e[1], i), f = Math.min(e[1] + e[2], z), ich = [];
    while (k < ent.length && ent[k][1] < f) ich.push(ent[k++]);
    if (f <= s) continue;
    if (s > i) ch.push(oddiy(i, s));
    ch.push(bezakEl(e, t.slice(s, f), bezakla(t, s, f, ich, havolada || 'lhm'.includes(e[0]))));
    i = 'qp'.includes(e[0]) && f < z && t[f] === '\n' ? f + 1 : f;       // blokning o'zi yangi qatordan boshlanadi: bo'sh qator ortiqcha
  }
  if (i < z) ch.push(oddiy(i, z));
  return ch;
}
function matnQur(t, ent) {
  const e = (Array.isArray(ent) ? ent : []).filter(x => Array.isArray(x) && x[1] >= 0 && x[2] > 0).sort((a, b) => a[1] - b[1] || b[2] - a[2]);
  return h('div', { class: 'matn' }, bezakla(t, 0, t.length, e, false));
}
const faylUrl = (x, kichik) => `/api/fayl?bot=${S.bot}&id=${x.id}` + (kichik ? '&kichik=1' : '');
// bot ulanmagan bo'lsa faqat shu kompyuterda bori ochiladi (kesh: 1 — kichik ko'rinishi, 2 — o'zi; rasmga ikkalasi ham bo'laveradi)
const ochiladi = x => S.holat === 'tayyor' || !!(x.kesh & (x.kind === 'photo' ? 3 : 2));
const VIDEO_TOZA = { controlsList: 'nodownload noplaybackrate', disablePictureInPicture: true };        // pleyerning ruscha «⋮» menyusi chiqmaydi: saqlash o'zimizning tugmada
function korOch(id, o) {
  // ko'rgich: shu yozishmadagi rasm va videolar orasida ← → bilan yuriladi. o — «Rasm va fayllar» ustunidan ochilgan: eskirog'i yurganda yuklanadi
  const royxat = (o ? [...o.r].reverse() : S.xabar.filter(x => x.kind === 'photo' || x.kind === 'video' || x.kind === 'gif')).filter(ochiladi);
  let i = royxat.findIndex(x => x.id === id);
  if (i < 0) return;
  const ochgan = document.activeElement;
  const sahna = h('div', { class: 'ksahna' }), sana = h('div', { class: 'ksana' }), sanoq = h('div', { class: 'ksanoq' }), izoh = h('div', { class: 'kizoh' });
  const yhl = halqa(), yuk = h('button', { type: 'button', class: 'ikon yukt', 'data-yuk': '', onclick: () => saqlaFayl(royxat[i]) });
  let keladi = null;                              // hozirgi rasm yoki video yuklanayotgan bo'lsa — foizi
  yuk._yuk = () => {
    const y = yukTop(royxat[i].id), ketadi = yukKetadi(y), s = royxat[i].id + (ketadi ? 'k' : yukBor(y) ? 'b' : '');
    if (yuk._sig !== s) { yuk._sig = s; yuk.classList.toggle('ketadi', ketadi); yuk.replaceChildren(yhl, ikon(yukBor(y) ? 'belgi' : 'yukla', 20)); }
    yuk.title = ketadi ? 'Yuklanmoqda: ' + yukMatn(y) : yukBor(y) ? 'Kompyuterga yuklangan' : 'Kompyuterga yuklab olish (Ctrl+S)';
    if (ketadi) yhl._qoy(yukKasr(y));
  };
  const oldin = h('button', { type: 'button', class: 'ikon kyon', title: 'Oldingi (←)', onclick: () => ot(-1) }, ikon('chap', 26));
  const keyin = h('button', { type: 'button', class: 'ikon kyon', title: 'Keyingi (→)', onclick: () => ot(1) }, ikon('ong', 26));
  const orta = h('div', { class: 'korta', oncontextmenu: e => {
    const x = royxat[i], rasm = x.kind === 'photo';
    e.preventDefault();
    kmenyu(e, [{ ik: 'uzat', t: 'Uzatish…', fn: () => { p._yop(); uzatOch(x); } }, rasm ? { ik: 'nusxa', t: 'Rasmdan nusxa olish', kl: 'Ctrl+C', fn: () => rasmNusxa(x) } : null,
      { ik: 'yukla', t: rasm ? 'Rasmni saqlash' : 'Faylni saqlash', kl: 'Ctrl+S', fn: () => saqlaFayl(x) }]);
  } }, oldin, sahna, keyin);
  const p = h('div', { class: 'parda korgich', role: 'dialog', 'aria-label': "Rasm va videolarni ko'rish" },
    h('div', { class: 'kust' }, sana, sanoq, h('span', { class: 'kbosh' }),
      h('button', { type: 'button', class: 'ikon', title: 'Uzatish', onclick: () => { const x = royxat[i]; p._yop(); uzatOch(x); } }, ikon('uzat', 20)), yuk,
      h('button', { type: 'button', class: 'ikon', title: 'Yopish (Esc)', onclick: () => p._yop() }, ikon('yop', 20))),
    orta, izoh);
  function chiz() {
    const x = royxat[i], inf = x.info || {};
    let el;
    sahna.classList.remove('katta');
    if (keladi) keladi._tugadi();
    const k = keladi = olinish(x.id);
    if (x.kind === 'photo') {
      // ekranga sig'magan rasm bosilsa asl o'lchamida ochiladi (suriladi), yana bosilsa — qaytadi
      el = h('img', { src: faylUrl(x), alt: 'Rasm', onclick: () => {
        if (sahna.classList.contains('katta')) sahna.classList.remove('katta');
        else if (el.naturalWidth > el.clientWidth + 1) sahna.classList.add('katta');
      } });
      el.addEventListener('load', () => {
        const t = el.naturalWidth > el.clientWidth + 1;
        k._tugadi(); joy(true);
        el.style.backgroundImage = 'none';
        el.classList.toggle('kattalashadi', t);
        if (t) el.title = "Asl o'lchami / ekranga sig'dirish";
      });
      // asl rasm kelguncha o'rnida uning kichik nusxasi turadi (yozishmada ko'rinib turgani): ekran bo'sh qolmaydi
      if (inf.w && inf.h) el.style.backgroundImage = 'url("' + faylUrl(x, true) + '")';
    } else {
      el = h('video', { src: faylUrl(x), poster: inf.thumb ? faylUrl(x, true) : null, controls: true, autoplay: true, loop: x.kind === 'gif', muted: x.kind === 'gif', ...VIDEO_TOZA });
    }
    const joy = keldi => {
      // fayl kelguncha uning o'lchamidagi joy ochib qo'yiladi: kelgach ekran sakramaydi
      const q = keldi || !inf.w || !inf.h ? 0 : Math.min(1, sahna.clientWidth / inf.w, sahna.clientHeight / inf.h);
      el.style.width = q ? Math.round(inf.w * q) + 'px' : ''; el.style.height = q ? Math.round(inf.h * q) + 'px' : '';
    };
    joy();
    el.addEventListener('error', () => { k._tugadi(); if (sahna.contains(el)) sahna.replaceChildren(h('div', { class: 'kxato' }, "Faylni ochib bo'lmadi.")); });
    el.addEventListener('loadeddata', () => { k._tugadi(); joy(true); });
    sahna.replaceChildren(el, k);
    sana.textContent = (x.out ? 'Bot' : (S.suhbat ? ism(S.suhbat) : 'Suhbatdosh')) + ' · ' + toliqSana(x.date);
    yonlar();
    izoh.textContent = x.text || '';
    izoh.hidden = !x.text;
    yuk._yuk();
  }
  function yonlar() {
    const n = o && o.yana ? Math.max(o.sanoq.rasm || 0, royxat.length) : royxat.length;
    sanoq.textContent = n > 1 ? son(n - royxat.length + i + 1) + ' / ' + son(n) : '';
    oldin.disabled = i === 0;
    keyin.disabled = i === royxat.length - 1;
    oldin.hidden = keyin.hidden = royxat.length < 2;
  }
  async function eskisi() {
    // ustundan ochilgan: hali yuklanmagan eski rasmlar ham ← bilan ochilaversin
    if (!o || md !== o || o.tur !== 'rasm' || !o.yana || i > 5) return;
    await mediaYukla(true);
    if (md !== o || o.tur !== 'rasm' || !p.isConnected) return;
    const y = o.r.filter(x => x.id < royxat[0].id && ochiladi(x)).reverse();
    royxat.unshift(...y); i += y.length;
    yonlar();
  }
  function ot(d) {
    const j = i + d;
    if (j < 0 || j >= royxat.length) return;
    i = j; chiz(); eskisi();
  }
  p._ot = ot;
  p._x = () => royxat[i];
  p._yop = () => { if (keladi) keladi._tugadi(); sahna.replaceChildren(); pardaYop(p); qaytaFokus(ochgan); };
  p._saqla = () => saqlaFayl(royxat[i]);
  p.addEventListener('click', e => { if (e.target === p || e.target === sahna || e.target === orta) p._yop(); });
  pardaOch(p, p.querySelector('.kust .ikon:last-child'));
  chiz(); eskisi();
}
// ---------------------------------------------------------------- ovoz pleyeri
// Brauzerning tayyor pleyeri o'rniga (suhbat, «Rasm va fayllar» ustuni, yuborishdan oldin tinglash): uzunligi fayl ochilmasdan ko'rinadi,
// ko'rinishi hamma joyda bir xil. Faylning o'zi «tinglash» bosilgandagina olinadi.
const OVOZ_TEZ = [1, 1.5, 2];
let ovozTez = OVOZ_TEZ.find(t => t === Number(localStorage.getItem('ovoztez'))) || 1;
function pleyer(src, o) {
  // o: { id — xabar raqami (kelguncha foizini ko'rsatish uchun), dur — uzunligi (s), nom — sarlavhasi, izoh — hajmi yoki kim yuborgani, tur — ekran o'qigichga aytiladigan nomi, tayyor — fayl shu yerda turibdi }
  const a = h('audio', { preload: o.tayyor ? 'metadata' : 'none', src });
  const tg = h('button', { type: 'button', class: 'plt', onclick: () => { if (a.paused) ijro(); else a.pause(); } });
  const yol = h('input', { type: 'range', class: 'ply', min: 0, max: 1000, step: 1, value: 0, 'aria-label': 'Tinglanayotgan joyi' });
  const vq = h('span', { class: 'plv' });
  const tz = h('button', { type: 'button', class: 'plx', title: 'Tinglash tezligi', onclick: () => {
    ovozTez = OVOZ_TEZ[(OVOZ_TEZ.indexOf(ovozTez) + 1) % OVOZ_TEZ.length];
    try { localStorage.setItem('ovoztez', ovozTez); } catch (e) { /* muhim emas */ }
    document.querySelectorAll('.pl').forEach(q => q._tez());
  } });
  let kadr = 0, xato = false, kelishi = null;
  const kelKut = async () => {
    // katta audio Telegram'dan kelguncha qanchasi kelgani vaqtning o'rnida ko'rinib turadi
    const bot = S.bot, men = kelishi = {};
    await kut(500);
    while (o.id && kelishi === men && a.isConnected) {
      try { const r = await api(`/api/fayl_hol?bot=${bot}&id=${o.id}`); if (kelishi === men && r.olindi && r.hajm) vq.textContent = 'Yuklanmoqda: ' + Math.floor(r.olindi / r.hajm * 100) + '%'; } catch (e) { /* keyingisida */ }
      await kut(400);
    }
  };
  const uzun = () => (Number.isFinite(a.duration) && a.duration > 0 ? a.duration : o.dur || 0);
  const chiz = () => {
    const d = uzun(), t = a.currentTime, k = d ? Math.min(1, t / d) : 0;
    yol.value = Math.round(k * 1000);
    yol.style.setProperty('--k', k * 100 + '%');
    const m = xato ? "ochib bo'lmadi" : t > 0.05 || !a.paused ? davom(Math.floor(t)) + ' / ' + davom(d) : d ? davom(d) : '';
    if (vq.textContent !== m) vq.textContent = m;
    yol.setAttribute('aria-valuetext', m);
  };
  const tik = () => { kadr = 0; chiz(); if (!a.paused && !a.ended) kadr = requestAnimationFrame(tik); };
  const holat = () => {
    const jim = a.paused || a.ended;
    tg.replaceChildren(ikon(jim ? 'ijro' : 'pauza', 18));
    tg.title = jim ? 'Tinglash' : "To'xtatib turish";
    if (!jim && !kadr) kadr = requestAnimationFrame(tik);
    chiz();
  };
  const ijro = () => {
    if (xato) { xato = false; a.load(); }
    p.classList.add('yuk');
    if (!a.readyState) kelKut();
    a.playbackRate = a.defaultPlaybackRate = ovozTez;
    a.play().catch(() => p.classList.remove('yuk'));
  };
  yol.addEventListener('input', () => { const d = uzun(); if (d) a.currentTime = yol.value / 1000 * d; chiz(); });
  yol.addEventListener('keydown', e => {
    // ← → — 5 soniyaga suradi
    const q = { ArrowLeft: -5, ArrowRight: 5 }[e.key], d = uzun();
    if (!q || !d || e.ctrlKey || e.altKey || e.shiftKey) return;
    e.preventDefault(); e.stopPropagation();
    a.currentTime = Math.max(0, Math.min(d, a.currentTime + q)); chiz();
  });
  for (const n of ['play', 'pause', 'ended']) a.addEventListener(n, holat);
  for (const n of ['loadedmetadata', 'durationchange', 'timeupdate', 'seeked']) a.addEventListener(n, chiz);
  a.addEventListener('ended', () => { a.currentTime = 0; });
  a.addEventListener('waiting', () => p.classList.add('yuk'));
  for (const n of ['playing', 'pause', 'error']) a.addEventListener(n, () => { kelishi = null; p.classList.remove('yuk'); });
  a.addEventListener('error', () => { xato = true; holat(); });
  const ost = h('div', { class: 'plo' }, vq, o.izoh ? h('span', { class: 'plz' }, o.izoh) : null, tz);
  const p = h('div', { class: 'pl', role: 'group', 'aria-label': [o.tur, o.nom].filter(Boolean).join(': ') }, tg, h('div', { class: 'plm' }, o.nom ? h('b', { class: 'pln' }, o.nom) : null, yol, ost), a);
  p._tez = () => { tz.textContent = String(ovozTez).replace('.', ',') + '×'; tz.classList.toggle('joriy', ovozTez !== 1); a.playbackRate = ovozTez; };
  p._ost = ost; p._a = a;
  p._tez(); holat();
  return p;
}
function mediaQur(x) {
  const i = x.info || {}, jonli = ochiladi(x), kichigi = S.holat === 'tayyor' || !!(x.kesh & 1);
  const yorliq = () => h('div', { class: 'medyorliq' }, [TUR[x.kind] || 'Xabar', i.name, i.dur ? davom(i.dur) : '', hajm(i.size)].filter(Boolean).join(' · '));
  switch (x.kind) {
    case 'photo': {
      if (!jonli) return yorliq();
      const img = h('img', { class: 'rasm', alt: 'Rasm', loading: 'lazy', src: faylUrl(x, true) });
      if (i.w && i.h) img.style.aspectRatio = i.w + ' / ' + i.h;
      const b = h('button', { type: 'button', class: 'rasmq', title: 'Kattalashtirish', onclick: () => korOch(x.id) }, img);
      img.addEventListener('error', () => {
        const p = b.closest('.pufak');
        if (p) p.classList.remove('rasmli', 'yakka');
        b.replaceWith(h('div', { class: 'medyorliq' }, "Rasm (ochib bo'lmadi)"));
      });
      return b;
    }
    case 'video': case 'gif': case 'round': {
      if (!jonli) return yorliq();
      const q = h('div', { class: 'video' + (x.kind === 'round' ? ' dumaloq' : '') }), bot = S.bot;
      const yoz = x.kind === 'round' ? (i.dur ? davom(i.dur) : TUR[x.kind]) : [TUR[x.kind], i.dur ? davom(i.dur) : '', hajm(i.size)].filter(Boolean).join(' · ');
      const inf = h('span', { class: 'videoinf', 'data-yuk': '' });
      inf._yuk = () => { const y = yukTop(x.id, bot), t = yukKetadi(y) ? 'Yuklanmoqda: ' + yukMatn(y) : yoz; if (inf.textContent !== t) inf.textContent = t; };
      inf._yuk();
      if (i.thumb && kichigi) {
        const img = h('img', { alt: '', loading: 'lazy', src: faylUrl(x, true) });
        img.addEventListener('error', () => img.remove());
        q.append(img);
      }
      q.append(h('button', { type: 'button', class: 'ijro', title: "Ko'rish", onclick: () => {
        // dumaloq video xabar joyida o'ynaydi, qolgani ko'rgichda ochiladi
        if (x.kind !== 'round') { korOch(x.id); return; }
        const k = olinish(x.id), v = h('video', { src: faylUrl(x), controls: true, autoplay: true, ...VIDEO_TOZA });
        for (const n of ['loadeddata', 'error']) v.addEventListener(n, k._tugadi);
        q.replaceChildren(v, k);
      } }, ikon('ijro', 22)), inf);
      return q;
    }
    case 'voice': case 'audio': {
      const nom = [i.performer, i.title].filter(Boolean).join(' — ') || i.name;
      if (!jonli) return h('div', { class: 'medyorliq' }, [TUR[x.kind], nom, i.dur ? davom(i.dur) : '', hajm(i.size)].filter(Boolean).join(' · '));
      const p = pleyer(faylUrl(x), { id: x.id, dur: i.dur, nom: x.kind === 'audio' ? nom || TUR.audio : '', izoh: hajm(i.size), tur: TUR[x.kind] });
      return Object.assign(h('div', { class: 'audio' }, p), { _ost: p._ost });
    }
    case 'file': return faylKarta(x);
    case 'sticker': {
      // stikerning rasmi (kichik ko'rinishi); bo'lmasa yoki yuklanmasa — emojisi
      const em = () => h('div', { class: 'stiker', title: 'Stiker' }, i.emoji || '🙂');
      if (!kichigi || !i.thumb) return em();
      const img = h('img', { class: 'stikerr', alt: i.emoji || 'Stiker', title: 'Stiker' + (i.emoji ? ' ' + i.emoji : ''), loading: 'lazy', src: faylUrl(x, true) });
      if (i.w && i.h) img.style.aspectRatio = i.w + ' / ' + i.h;
      img.addEventListener('error', () => img.replaceWith(em()));
      return img;
    }
    case 'contact': return h('div', { class: 'qutilar' }, h('b', null, i.name || 'Kontakt'), h('small', null, i.phone || ''));
    case 'geo': {
      const d = h('div', { class: 'qutilar' }, h('b', null, i.title || 'Joylashuv'), i.address ? h('small', null, i.address) : null);
      if (i.lat != null) d.append(h('small', null, h('a', { href: `https://www.google.com/maps?q=${i.lat},${i.lon}`, target: '_blank', rel: 'noopener noreferrer' }, i.lat + ', ' + i.lon)));
      return d;
    }
    case 'poll': return sorovEl(i);
    case 'dice': return h('div', { class: 'qutilar' }, (i.emoji || 'Zar') + ' ' + (i.value != null ? i.value : ''));
    case 'invoice': return h('div', { class: 'qutilar' }, h('b', null, i.title || "To'lov hisobi"), h('small', null, i.sum != null ? (i.sum / 100) + ' ' + (i.cur || '') : ''));
    case 'game': return h('div', { class: 'qutilar' }, h('b', null, "O'yin"), h('small', null, i.title || ''));
    case 'other': return h('div', { class: 'medyorliq' }, 'Xabar turi: ' + (i.t || "noma'lum"));
    default: return null;
  }
}
function xabarQur(x, ajrat, chek) {
  const w = h('div', { class: 'xq' });
  if (ajrat) w.append(h('div', { class: 'kunaj' }, h('button', { type: 'button', title: "Boshqa sanaga o'tish", onclick: e => sanaTanla(e.currentTarget, x.date) }, kun(x.date))));
  if (chek) w.append(h('div', { class: 'oqaj' }, h('span', null, "O'qilmagan xabarlar")));
  if (x.kind === 'service') {
    w.append(h('div', { class: 'xizmat' }, h('span', null, (x.kim ? x.kim + ': ' : '') + (x.text || 'xizmat xabari'))));
    return w;
  }
  const b = h('div', { class: 'pufak ' + (x.out ? 'chiq' : 'kir') + (x.deleted ? ' ochgan' : ''), oncontextmenu: e => xabarMenyu(e, x) });
  if (x.kim && !x.out) b.append(h('div', { class: 'kimdan' }, h('button', { type: 'button', class: 'ismt nm' + Math.abs(x.from_id || 3) % 7, title: 'Profili', onclick: () => profilOch({ peer: x.from_id, first_name: x.kim }) }, x.kim)));
  if (x.fwd) b.append(h('div', { class: 'uzat' }, 'Uzatilgan' + (x.fwd.n ? ': ' : ''), x.fwd.n && x.fwd.u ? h('button', { type: 'button', class: 'ismt', title: 'Profili', onclick: () => profilOch({ peer: x.fwd.u, first_name: x.fwd.n }) }, x.fwd.n) : x.fwd.n));
  if (x.javob) b.append(h('button', { type: 'button', class: 'javob', title: "Shu xabarga o'tish", onclick: () => xabargaOt(x.javob.id) },
    h('b', null, x.javob.out ? 'Bot' : 'Suhbatdosh'), h('span', null, parcha(x.javob))));
  const md = mediaQur(x), ost = h('div', { class: 'ost' }, x.deleted ? h('span', { class: 'belgi' }, "o'chirilgan") : null, x.edited ? h('span', null, 'tahrirlangan') : null,
    h('span', { title: kun(x.date) + ' · xabar ID ' + x.id }, vaqt(x.date)));
  if (md) b.append(md);
  // rasm va video pufakning chetigacha chiqadi; stiker va dumaloq video pufaksiz turadi
  const m = md && md.matches ? md : null;
  if (m && m.matches('.rasmq, .video:not(.dumaloq)')) b.classList.add('rasmli', ...(m.matches('.video') ? ['vd'] : []), ...(x.text || x.buttons && x.buttons.length ? [] : ['yakka']));
  else if (m && !x.text && m.matches('.stiker, .stikerr, .dumaloq')) b.classList.add('yalang');
  if (x.text) {
    // vaqt matnning oxirgi qatorida turadi: matn oxirida unga ko'rinmas joy qoldiriladi (oyna.css: .matn::after), sig'masa o'zi yangi qatorga tushadi
    const mt = matnQur(x.text, x.ent);
    mt.dataset.vaqt = [...ost.children].map(e => e.textContent).join('\u00a0\u00a0\u00a0');
    b.append(h('div', { class: 'matnv' }, mt, ost));
  }
  if (x.buttons && x.buttons.length) b.append(h('div', { class: 'tugmalar', title: 'Xabar ostidagi tugmalar' }, x.buttons.map(q => h('div', null, q.map(t => h('span', null, t))))));
  if (!x.text) (md && md._ost || b).append(ost);
  w.append(h('div', { class: 'xr' + (x.out ? ' chiq' : '') }, b));
  return w;
}
// bitta odam ketma-ket (oradan 15 daqiqa o'tmay) yozganlari bir-biriga yaqin turadi, Telegram'dagidek
const GURUH_ORA = 900;
const birga = (a, b) => !!a && !!b && a.kind !== 'service' && b.kind !== 'service' && !a.out === !b.out && (a.kim || '') === (b.kim || '') && b.date - a.date <= GURUH_ORA && birKun(a.date, b.date);
function xabarChiz(rejim) {
  const box = $('#xabarlar');
  if (!box) return;
  const pastda = !S.uzilgan && ((box._past && box._boy !== box.clientHeight) || box.scrollHeight - box.scrollTop - box.clientHeight < 90);
  const boy = box.scrollHeight, eskiTop = box.scrollTop, pastdan = boy - eskiTop, eskiBirinchi = box._birinchi;
  const yangi = new Map(), els = [];
  const chekda = S.chek == null ? null : S.xabar.find(x => kirgan(x) && x.id > S.chek);       // «O'qilmagan xabarlar» chizig'i shuning tepasida
  let oldingi = null;
  for (const x of S.xabar) {
    const ajrat = !oldingi || !birKun(oldingi.date, x.date), chek = x === chekda;
    const sig = JSON.stringify(x) + (ajrat ? '|' : '') + (chek ? '#' : '') + S.holat;
    let e = xabarEl.get(x.id);
    if (!e || e._sig !== sig) { e = xabarQur(x, ajrat, chek); e._sig = sig; }
    yangi.set(x.id, e); els.push(e); oldingi = x;
  }
  // guruhlash belgisi elementning o'zini qayta chizmasdan qo'yiladi: ketma-ket xabar kelganda o'ynab turgan ovoz uzilmaydi
  S.xabar.forEach((x, n) => {
    const e = yangi.get(x.id), kl = S.xabar[n + 1];
    e.classList.toggle('davomi', x !== chekda && birga(S.xabar[n - 1], x));
    e.classList.toggle('oxiri', kl === chekda || !birga(x, kl));
  });
  xabarEl = yangi;
  if (!S.xabar.length) {
    els.push(h('div', { class: 'boshq' }, h('p', null, S.suhbat && S.suhbat.n === 0
      ? "Bu odamning yozishmasi hali o'qilmagan: u ro'yxatga botning o'z bazasidan qo'shilgan. Yozishma u botga yozganda yoki eski xabarlar o'qilganda paydo bo'ladi."
      : "Bu suhbatda xabar yo'q.")));
  }
  uygunla(box, els);
  box._birinchi = S.xabar.length ? S.xabar[0].id : 0;
  if (rejim === 'nishon') {
    const e = xabarEl.get(S.nishon);
    if (e) {
      e.scrollIntoView({ block: 'center' });
      e.classList.add('topilgan');
      setTimeout(() => e.classList.remove('topilgan'), 2600);
    } else box.scrollTop = box.scrollHeight;
  } else if (rejim === 'oqilmagan') {
    const e = chekda && xabarEl.get(chekda.id);
    if (e) box.scrollTop += e.getBoundingClientRect().top - box.getBoundingClientRect().top - 24;
    else box.scrollTop = box.scrollHeight;
  } else if (rejim === 'past' || (pastda && rejim !== 'yuqori' && box.scrollHeight !== boy)) box.scrollTop = box.scrollHeight;
  else if (rejim === 'yuqori' || box._birinchi !== eskiBirinchi) box.scrollTop = box.scrollHeight - pastdan;
  else if (box.scrollTop !== eskiTop) box.scrollTop = eskiTop;           // o'zgarmagan bo'lsa tegilmaydi: PgUp bilan surish yarim yo'lda to'xtamasin
  if (S.xtanlov) xtanChiz();
  topilBelgi();
  pastgaChiz();
}
function yozChiz() {
  const q = $('#yozq');
  if (!q) return;
  const r = S.suhbat;
  let sabab = null;
  if (S.holat !== 'tayyor') sabab = "Bot ulanmagan — hozircha faqat ko'rish mumkin.";
  else if (r && r.peer > 0 && r.udel) sabab = "Akkaunt o'chirilgan — yozib bo'lmaydi.";
  else if (r && r.peer > 0 && r.is_bot) sabab = 'Bu ham bot — botlar bir-biriga yoza olmaydi.';
  const sig = S.peer + '|' + sabab;
  if (q._sig === sig) return;
  q._sig = sig;
  const yukq = h('div', { class: 'yukq', id: 'yukq' });
  if (sabab) { q.replaceChildren(yukq, h('div', { class: 'yozyoq' }, sabab)); yubChiz(); ovozChiz(); return; }
  const ta = maydonQur({ id: 'matn', namuna: '' });
  const btn = h('button', { type: 'button', class: 'tugma asosiy ikonli', id: 'yubt' });
  const bot0 = S.bot, peer0 = S.peer, qr = S.tahrir || qor[peer0];  // tugallanmagan javob (qoralama) va tahrir har suhbatda alohida saqlanadi
  if (qr) ta.qoy(qr.t, qr.e);
  if (qr && !S.tahrir && !S.uzat) S.javobga = qr.j || null;
  tjTin = false;
  let navbat = [], uzN = null;                       // Enter bosilgan joylar: [matnning qayerigacha, nimaga javob]; matndan keyin uzatiladigan xabar
  const shuYerda = () => S.peer === peer0 && S.bot === bot0;
  const yub = async () => {
    if (S.tahrir) { tahrirSaqla(); return; }
    // Matn xabar ketgandan keyingina maydondan olinadi (ketmasa yo'qolmaydi). Shu orada yozilgani maydonda qoladi,
    // yana Enter bosilgan bo'lsa — o'z navbatida alohida xabar bo'lib ketadi
    const o = navbat.length ? navbat[navbat.length - 1][0] : 0, m = ta.value, uz = S.uzat;
    ta.focus();
    if (uz && uz.ketyapti) return;
    if (!m.slice(o).trim()) { if (uz && !navbat.length) uzatKet(uz); return; }
    if (uz) { uzN = uz; uz.ketyapti = true; tahrirHolat(); }
    navbat.push([m.length, S.javobga]);
    if (S.javobga) { S.javobga = null; javobChiz(); }
    if (navbat.length > 1) return;
    btn.disabled = true; yozKet.add(kal(bot0, peer0));
    let ketdi = false, xato = false;
    while (navbat.length) {
      const [n, j] = navbat[0], t = ta.value.slice(0, n);
      try {
        if (t.trim()) { await api('/api/yubor', { bot: bot0, peer: peer0, matn: t, bezak: bzKes(ta.bezak, 0, n), javob: j ? j.id : undefined }); ketdi = true; }
      } catch (e) {
        navbat = []; xato = true;
        if (j && shuYerda() && !S.javobga) { S.javobga = j; javobChiz(); }
        xabarBer(e.message);
        break;
      }
      const h1 = shuYerda() ? $('#matn') : null;       // suhbatdan chiqib qaytilgan bo'lsa, maydon yangi
      navbat = ta.value.startsWith(t) ? navbat.slice(1).map(([a, b]) => [a - n, b]) : [];
      for (const q of new Set([ta, h1])) if (q && q.value.startsWith(t)) q.kes(n);
      tjTin = false;
      if (S.bot === bot0) qorQoy(peer0, (h1 || ta).value, shuYerda() ? S.javobga : null, (h1 || ta).bezak);
      if (S.bot === bot0 && !shuYerda()) royxatChiz();                  // boshqa suhbatga o'tilgan: ro'yxatdagi «Qoralama» yozuvi ham ketadi
    }
    btn.disabled = false; yozKet.delete(kal(bot0, peer0));
    if (uzN) {
      const u = uzN;
      uzN = null; u.ketyapti = false;
      if (!xato) { uzatKet(u); return; }
      tahrirHolat();                                 // gap ketmadi: xabar ham uzatilmaydi, ikkalasi joyida qoladi
    }
    if (!ketdi || !shuYerda()) return;
    S.chek = null;
    try { await (S.uzilgan ? suhbatOch(peer0, null, true) : xabarYangila('past')); } catch (e) { xabarBer(e.message); }
  };
  ta.addEventListener('input', () => {
    if (S.tahrir && shuYerda()) { Object.assign(S.tahrir, { t: ta.value, e: ta.bezak }); bandAyt(); } else qorQoy(peer0, ta.value, S.peer === peer0 ? S.javobga : null, ta.bezak);
    tjSlash(ta);
  });
  ta.addEventListener('keydown', e => { if (!tjTugma(e) && e.key === 'Enter' && !e.shiftKey && !e.altKey && !e.isComposing) { e.preventDefault(); yub(); } });
  btn.addEventListener('click', yub);
  const fq = h('input', { type: 'file', id: 'faylq', multiple: true, hidden: true, onchange: () => { const r = [...fq.files]; fq.value = ''; faylQosh(r); } });
  q.replaceChildren(yukq, h('div', { class: 'javobq', id: 'javobq', hidden: true }), h('div', { class: 'yoz' }, fq,
    h('button', { type: 'button', class: 'ikon biriktir', title: 'Rasm, video yoki fayl yuborish (Ctrl+O)', onclick: () => fq.click() }, ikon('biriktir', 21)),
    h('button', { type: 'button', class: 'ikon qosht', id: 'qosht', title: "Yana: so'rovnoma, stiker, dumaloq video", 'aria-haspopup': 'menu', onclick: e => qoshMenyu(e.currentTarget) }, ikon('qosh', 20)),
    h('button', { type: 'button', class: 'ikon tjt', id: 'tjt', title: 'Tayyor javoblar (xabar boshida «/»)', 'aria-expanded': 'false', onclick: () => (tjOchiq() ? tjYop(true) : tjOch(true)) }, ikon('chaqmoq', 20)), ta,
    h('button', { type: 'button', class: 'ikon ovozt', id: 'ovozt', title: 'Ovozli xabar yozish (Ctrl+D)', onclick: ovozBosh }, ikon('mikrofon', 21)), btn));
  tahrirHolat(); yubChiz(); ovozChiz();
}
function javobQoy(x) {
  // x — javob beriladigan xabar; null — bekor qilish
  const ta = $('#matn');
  if (!ta) return;
  S.javobga = x ? { id: x.id, out: x.out, text: (x.text || '').slice(0, 140), kind: x.kind, info: x.info } : null;
  if (x && S.uzat && !S.uzat.ketyapti) S.uzat = null;
  tahrirHolat();
  qorQoy(S.peer, ta.value, S.javobga, ta.bezak);
  ta.focus();
}
function javobChiz() {
  // yozish maydoni tepasidagi qator: tahrirlanayotgan, uzatilayotgan yoki javob berilayotgan xabar
  const e = $('#javobq'), o = S.tahrir, u = S.uzat, x = o ? o.x : S.javobga;
  if (!e) return;
  e.hidden = !x && !u;
  if (u && !o) {
    const b = h('b'), yoz = () => { b.textContent = 'Uzatiladi · ' + (u.yashir ? "kimdan ekani ko'rinmaydi" : u.kim); };
    yoz();
    e.replaceChildren(ikon('uzat', 18), h('div', { class: 'javob' }, b, h('span', null, parcha(u.x) + (u.xs.length > 1 ? ' …' : ''))),
      h('label', { class: 'uzy' }, h('input', { type: 'checkbox', checked: u.yashir, disabled: u.ketyapti, onchange: ev => { u.yashir = ev.target.checked; yoz(); $('#matn').focus(); } }), 'Ismini yashirish'),
      h('button', { type: 'button', class: 'ikon', title: 'Uzatishni bekor qilish (Esc)', disabled: u.ketyapti, onclick: uzatBekor }, ikon('yop', 16)));
    return;
  }
  e.replaceChildren(...(x ? [ikon(o ? 'qalam' : 'javob', 18),
    h('button', { type: 'button', class: 'javob', title: "Shu xabarga o'tish", onclick: () => xabargaOt(x.id) },
      h('b', null, o ? 'Tahrirlash' : x.out ? 'Botning xabariga javob' : 'Javob'), h('span', null, parcha(x))),
    h('button', { type: 'button', class: 'ikon', title: (o ? 'Tahrirni' : 'Javobni') + ' bekor qilish (Esc)', onclick: () => (o ? tahrirBekor() : javobQoy(null)) }, ikon('yop', 16))] : []));
}

// ---------------------------------------------------------------- yuborilgan xabarni tahrirlash va o'chirish
// Telegram'dagidek: xabarning matni yozish maydoniga tushadi. Shu paytgacha yozib turilgan javob qoralamada saqlanadi va keyin qaytadi.
const TAHRIR_TUR = [null, 'photo', 'video', 'gif', 'audio', 'voice', 'file'], OCHIR_MUDDAT = 48 * 3600;
const tahrirlar = new Map();                      // tugallanmagan tahrirlar: boshqa suhbatga o'tib qaytilganda davom etadi
const yozKet = new Set();                         // matni ketayotgan suhbatlar: maydon shu payt boshqa ishga berilmaydi
const kal = (bot, peer) => bot + ':' + peer;
const tahrirlasa = x => !!x.out && !x.deleted && !x.fwd && TAHRIR_TUR.includes(x.kind || null);
const OVOZ_AVVAL = "Avval ovozli xabarni yuboring yoki o'chiring.";
const tahrirFarq = o => o.t !== o.t0 || JSON.stringify(o.e) !== o.e0;
function tahrirHolat() {
  // yozish maydoni hozir nimaga xizmat qilyapti: yangi javobga, xabarni uzatishga yoki yuborilganini tahrirlashga
  const ta = $('#matn'), b = $('#yubt'), o = S.tahrir, u = o ? null : S.uzat;
  if (!ta) return;
  const n = u ? "Qo'shimcha gap (yozilsa, uzatilgan xabardan oldin boradi)" : !o ? 'Bot nomidan javob yozing… (Enter — yuborish, Shift+Enter — yangi qator)' : o.x.kind ? "Izoh (bo'sh qolsa — olib tashlanadi)" : 'Yangi matn';
  ta.dataset.namuna = n;
  ta.setAttribute('aria-label', n);
  ta.readOnly = !!(o && o.ketyapti);
  b.disabled = !!((o || u || {}).ketyapti);
  b.title = o ? (o.ketyapti ? 'Saqlanmoqda…' : 'Saqlash') : u ? (u.ketyapti ? 'Uzatilmoqda…' : 'Uzatish') : 'Yuborish';
  b.replaceChildren(ikon(o ? 'belgi' : u ? 'uzat' : 'yubor', 20), h('span', null, b.title));       // tor joyda faqat ikonkasi ko'rinadi
  $('.biriktir').disabled = !!o;
  $('#ovozt').disabled = !!(o || u);
  javobChiz(); bandAyt();
}
function tahrirOl(o, x) {
  // xabar matnini maydonga qo'yadi; t0, e0 — boshlang'ich holati: biror narsa o'zgarganmi, shunga qarab bilinadi
  const ta = $('#matn');
  ta.qoy(x.text || '', x.ent);
  Object.assign(o, { x, t: ta.value, e: ta.bezak, t0: ta.value, e0: JSON.stringify(ta.bezak) });
  tahrirHolat();
}
function tahrirOch(x) {
  // tahrirlashni boshlaydi. Qaytaradi: boshlandimi
  const ta = $('#matn'), k = kal(S.bot, S.peer);
  if (!ta || !tahrirlasa(x)) return false;
  if (yozKet.has(k)) { xabarBer("Oldingi xabar hali ketyapti — bir soniyadan keyin qayta urinib ko'ring."); return false; }
  if (ovozda()) { xabarBer(OVOZ_AVVAL); return false; }
  const o = S.tahrir = { bot: S.bot, peer: S.peer, ketyapti: false };
  S.javobga = S.uzat = null;
  tahrirlar.set(k, o);
  tahrirOl(o, x);
  ta.focus();
  tahrirSora(o);
  return true;
}
async function tahrirBosh(x) {
  if (S.tahrir && S.tahrir.x.id === x.id) $('#matn').focus(); else if (await tahrirBekor()) tahrirOch(x);
}
async function tahrirSora(o) {
  // Telegram tahrirlatmaydigan xabar (masalan, pastki klaviatura bilan yuborilgani) matn yozib bo'linmasdan oldin ma'lum bo'ladi
  let r;
  try { r = await api('/api/tahrir', { bot: o.bot, peer: o.peer, id: o.x.id }); } catch (e) { return; }        // sababi saqlashda aytiladi
  if (tahrirlar.get(kal(o.bot, o.peer)) !== o || o.ketyapti) return;
  const shu = S.tahrir === o, x = r.xabar;
  if (S.bot === o.bot) xabarAlmash(x);
  if (r.yoq) { tahrirYop(o); if (shu) xabarBer(r.yoq); return; }
  // bot xabarini shu orada o'zi o'zgartirgan bo'lsa, tahrir yangi matndan boshlanadi
  if (x && shu && $('#matn') && !tahrirFarq(o) && JSON.stringify([x.text, x.ent]) !== JSON.stringify([o.x.text, o.x.ent])) tahrirOl(o, x);
}
function tahrirYop(o) {
  // tahrir tugadi yoki bekor bo'ldi: maydonga oldin yozib turilgan javob qaytadi
  tahrirlar.delete(kal(o.bot, o.peer));
  bandAyt();
  if (S.tahrir !== o) return;
  const ta = $('#matn'), q = qor[o.peer] || { t: '' };
  S.tahrir = null; S.javobga = q.j || null;
  if (!ta) return;
  ta.qoy(q.t, q.e);
  tahrirHolat();
  const f = document.activeElement;
  if (!f || f === document.body || f.closest('#yozq')) ta.focus();       // saqlanguncha boshqa joyga o'tilgan bo'lsa, kursor tortib olinmaydi
}
async function tahrirBekor() {
  // o'zgartirilgan matn so'ralmasdan yo'qolmaydi. Qaytaradi: maydon bo'shadimi
  const o = S.tahrir;
  if (!o) return true;
  if (o.ketyapti) return false;
  if (tahrirFarq(o) && !(await sora('Tahrirni bekor qilasizmi?', "Kiritilgan o'zgarishlar saqlanmaydi.", [["Yo'q", null], ['Ha, bekor qilish', 'ha', 'asosiy']]))) return false;
  if (S.tahrir === o && !o.ketyapti) tahrirYop(o);
  return !S.tahrir;
}
async function tahrirSaqla() {
  const o = S.tahrir;
  if (!o || o.ketyapti) return;
  if (!tahrirFarq(o)) { tahrirYop(o); return; }
  if (!o.t.trim() && !o.x.kind) { xabarOchir(o.x); return; }             // Telegram'dagidek: matni butunlay o'chirilsa, xabarning o'zi o'chirilsinmi deb so'raladi
  o.ketyapti = true;
  tahrirHolat();
  try {
    const r = await api('/api/tahrir', { bot: o.bot, peer: o.peer, id: o.x.id, matn: o.t, bezak: o.e });
    if (S.bot === o.bot) xabarAlmash(r.xabar);
    tahrirYop(o);
  } catch (e) {
    o.ketyapti = false;                                                 // yozilgani joyida qoladi
    if (S.tahrir === o) { tahrirHolat(); const ta = $('#matn'); if (ta && document.activeElement === document.body) ta.focus(); }
    xabarBer((S.tahrir === o ? '' : "Xabar o'zgartirilmadi. ") + e.message);
  }
}
function tahrirQara() {
  // tahrirlash uchun ochilgan xabarni shu orada bot o'chirib yuborgan bo'lishi mumkin
  const o = S.tahrir, x = o && S.xabar.find(y => y.id === o.x.id);
  if (x && x.deleted && !o.ketyapti && !tahrirFarq(o)) { tahrirYop(o); xabarBer("Bu xabar o'chirilgan."); }
}
function tahrirOxirgi() {
  // bo'sh maydonda ↑: shu ilovadan qo'lda yozilgan eng oxirgi xabar (botning o'zi yuborganlari emas). Qaytaradi: topildimi
  const x = S.uzilgan ? null : S.xabar.filter(y => y.qol && tahrirlasa(y)).pop();
  if (!x) return false;
  if (tahrirOch(x)) xabarKorsat(x.id);
  return true;
}
function xabarAlmash(x) {
  // bitta xabarning yangi holati yozishma qayta o'qilishini kutmasdan ko'rinadi
  const i = x && x.peer === S.peer ? S.xabar.findIndex(y => y.id === x.id) : -1;
  if (i >= 0) { S.xabar[i] = x; xabarChiz(); }
}
async function xabarOchir(x) {
  const bot = S.bot, peer = S.peer;
  if (Date.now() / 1000 - x.date > OCHIR_MUDDAT) {
    const v = await sora("Bu xabarni o'chirib bo'lmaydi", 'Telegram botlarga faqat oxirgi 48 soat ichida yuborilgan xabarni o\'chirishga ruxsat beradi.'
      + (tahrirlasa(x) ? " Matnini esa istalgan vaqtda o'zgartirsa bo'ladi." : ''), [['Yopish', null], ...(tahrirlasa(x) && $('#matn') ? [['Tahrirlash', 'tahrir', 'asosiy']] : [])]);
    if (v && S.peer === peer && S.bot === bot) tahrirBosh(x);
    return;
  }
  const v = await sora("Xabarni o'chirish", (peer < 0 ? "Xabar guruhda hamma uchun o'chadi" : "Xabar suhbatdoshning chatidan ham o'chadi")
    + ", uni qaytarib bo'lmaydi. Shu ilovada esa «o'chirilgan» belgisi bilan ko'rinib turadi.", [['Bekor qilish', null], ["O'chirish", 'ha', 'xavfli']]);
  if (!v) return;
  try {
    const r = await api('/api/ochir', { bot, peer, id: x.id }), o = tahrirlar.get(kal(bot, peer));
    if (S.bot === bot) xabarAlmash(r.xabar);
    if (o && o.x.id === x.id) tahrirYop(o);
  } catch (e) { xabarBer(e.message); }
}

// ---------------------------------------------------------------- xabarni boshqa suhbatga uzatish
// Telegram'dagidek: kimga ekani tanlanadi, o'sha suhbat ochiladi va xabar yozish maydoni tepasida kutib turadi — «Uzatish» bosilgandagina ketadi.
const uzatsa = x => !x.deleted && x.kind !== 'service' && S.holat === 'tayyor';
function uzatOch(nima) {
  // nima — bitta xabar yoki bir nechtasining ro'yxati (yozilgan tartibida, bitta so'rov bilan ketadi)
  const xs = Array.isArray(nima) ? nima : [nima], x = xs[0];
  const bot = S.bot, kimdan = S.peer, oldin = document.activeElement;
  const kim = xs.length > 1 ? son(xs.length) + ' ta xabar'
    : x.fwd ? x.fwd.n || "boshqa odamning xabari" : x.out ? 'botning xabari' : (x.kim || ism(S.suhbat || { peer: kimdan })) + ' yozgani';
  let r = [], i = 0, tok = 0, t = null, olingan = 0, jami = 0, yuk = false, kirit = false;       // kirit — Enter bosildi, lekin ro'yxat hali eski so'zniki
  const inp = h('input', { type: 'search', placeholder: 'Ism, @username yoki ID', autocomplete: 'off', spellcheck: false, 'aria-label': 'Kimga: qidirish' });
  const rq = h('div', { class: 'uzr', role: 'listbox', 'aria-label': 'Suhbatlar', onscroll: () => { if (rq.scrollHeight - rq.scrollTop - rq.clientHeight < 300) yukla(true); } });
  const belgi = surma => [...rq.children].forEach((e, n) => {
    const bu = r.length > 0 && n === i;
    e.classList.toggle('tanlangan', bu);
    if (r.length) e.setAttribute('aria-selected', String(bu));
    if (bu && surma) e.scrollIntoView({ block: 'nearest' });
  });
  const chiz = () => {
    rq.replaceChildren(...(r.length ? r.map(s => h('div', { class: 'tjq', role: 'option', onclick: () => tanla(s) }, avatar(s),
      h('div', { class: 'tjm' }, h('b', null, ism(s)), h('span', null, s.toxtatgan ? "botni to'xtatgan" : s.peer < 0 ? 'guruh' : s.username ? '@' + s.username : 'ID ' + s.peer))))
      : [h('div', { class: 'tjy' }, yuk ? 'Yuklanmoqda…' : 'Topilmadi.')]));
    belgi();
  };
  const yukla = async qosh => {
    if (qosh && (yuk || olingan >= jami)) return;
    const n = ++tok, q = inp.value.trim();
    yuk = true;
    try {
      const d = await api(`/api/suhbatlar?bot=${bot}&q=${encodeURIComponent(q)}&tartib=oxirgi&offset=${qosh ? olingan : 0}&limit=60`);
      if (n !== tok) return;
      olingan = (qosh ? olingan : 0) + d.qatorlar.length; jami = d.jami;
      const y = d.qatorlar.filter(s => !s.is_bot && !s.udel && !(qosh && r.some(z => z.peer === s.peer)));       // botlarga va o'chirilgan akkauntlarga yozib bo'lmaydi
      if (qosh) r = r.concat(y); else { r = y; i = 0; rq.scrollTop = 0; }
      yuk = false;
      chiz();
      if (kirit) { kirit = false; if (r[0]) { tanla(r[0]); return; } }
      if (r.length < 12 && olingan < jami) yukla(true);
    } catch (e) { if (n === tok) { yuk = kirit = false; if (!e.aloqa) xabarBer(e.message); } }
  };
  const yop = () => { tok++; clearTimeout(t); pardaYop(p); };
  const tanla = async s => {
    yop();
    if (S.bot !== bot) return;
    if (S.peer !== s.peer) suhbatOch(s.peer);
    if (S.tahrir && !(await tahrirBekor())) return;
    if (S.peer !== s.peer || S.bot !== bot || !$('#matn')) return;
    if (ovozda()) { xabarBer(OVOZ_AVVAL); return; }
    S.javobga = null;
    xtanYop();
    S.uzat = { bot, peer: s.peer, kimdan, kim, x, xs, yashir: false, ketyapti: false };
    tahrirHolat();
    $('#matn').focus();
  };
  const hozir = () => { clearTimeout(t); t = null; yukla(); };
  inp.addEventListener('input', () => { kirit = false; clearTimeout(t); t = setTimeout(hozir, 180); });
  inp.addEventListener('keydown', e => {
    const d = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
    if (d && !e.altKey && !e.ctrlKey) { e.preventDefault(); i = Math.max(0, Math.min(r.length - 1, i + d)); belgi(true); }
    else if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); if (t) { kirit = true; hozir(); } else if (yuk) kirit = true; else if (r[i]) tanla(r[i]); }
  });
  const p = h('div', { class: 'parda', onclick: e => { if (e.target === p) p._yop(); } },
    h('div', { class: 'oyna uzo', role: 'dialog', 'aria-label': 'Xabarni uzatish' }, h('h3', null, 'Kimga uzatiladi?'),
      h('div', { class: 'uzx' }, ikon('uzat', 17), h('span', null, (xs.length > 1 ? son(xs.length) + ' ta xabar: ' : '') + parcha(x) + (xs.length > 1 ? ' …' : ''))),
      h('div', { class: 'tjb' }, ikon('qidir', 16), inp), rq,
      h('div', { class: 'oynat' }, h('button', { type: 'button', class: 'tugma', onclick: () => p._yop() }, 'Bekor qilish'))));
  p._yop = () => { yop(); qaytaFokus(oldin); };
  pardaOch(p, inp);
  yukla(); chiz();
}
function uzatTugat(o) {
  // uzatildi yoki bekor bo'ldi: shu suhbatda oldin javob yozib turilgan bo'lsa, u qaytadi
  if (S.uzat !== o) return;
  S.uzat = null; S.javobga = (qor[o.peer] || {}).j || null;
  tahrirHolat();
}
function uzatBekor() {
  const o = S.uzat, ta = $('#matn');
  if (!o || o.ketyapti) return;
  uzatTugat(o);
  if (ta) ta.focus();
}
async function uzatKet(o) {
  if (o.ketyapti) return;
  const shu = () => S.bot === o.bot && S.peer === o.peer;
  o.ketyapti = true;
  if (S.uzat === o) tahrirHolat();
  try {
    await api('/api/uzat', Object.assign({ bot: o.bot, peer: o.peer, kimdan: o.kimdan, yashir: o.yashir }, o.xs.length > 1 ? { idlar: o.xs.map(x => x.id) } : { id: o.x.id }));
    uzatTugat(o);
    if (!shu()) return;
    S.chek = null;
    await (S.uzilgan ? suhbatOch(o.peer, null, true) : xabarYangila('past'));
  } catch (e) {
    o.ketyapti = false;                                                  // qator joyida qoladi: qayta urinsa bo'ladi
    if (S.uzat === o) tahrirHolat();
    xabarBer((shu() ? '' : 'Xabar uzatilmadi. ') + e.message);
  }
}

// ---------------------------------------------------------------- tayyor javoblar
// Tez-tez yoziladigan gaplar: xabar boshida «/» yozilsa yoki chaqmoq tugmasi bosilsa ro'yxati chiqadi. Tanlangani maydonga qo'yiladi,
// o'zi yuborilmaydi. {ism} o'rniga suhbatdoshning ismi tushadi. Faqat shu kompyuterda saqlanadi.
let tj = null, tjTin = false;                     // ochiq ro'yxat; tjTin — «/» uchun o'zi ochilmasin (Esc bosildi yoki tanlab bo'lindi)
const tjOchiq = () => (tj && tj.q.isConnected ? tj : null);
const tjToza = s => s.toLowerCase().replace(/['’‘ʻʼ`´]/g, '').replace(/\s+/g, ' ').trim();        // «to'lov», «to‘lov» va «tolov» — bitta so'z
function tjTopil(f, nomda) {
  // nomida so'z boshi mos kelganlari; nomda=false bo'lsa matnida uchraganlari ham (oxirida)
  const q = tjToza(f), r = [[], [], []];
  for (const x of S.tayyor || []) {
    const n = tjToza(x.nom), hammasi = n + ' ' + (nomda ? '' : tjToza(x.matn));
    const i = n.startsWith(q) ? 0 : (' ' + n).includes(' ' + q) ? 1 : !nomda && q.split(' ').every(s => hammasi.includes(s)) ? 2 : 3;
    if (i < 3) r[i].push(x);
  }
  return r.flat();
}
async function tayyorOl() {
  const bot = S.bot;
  try {
    const r = await api('/api/tayyor?bot=' + bot);
    if (S.bot === bot) { S.tayyor = r.tayyor; tjYangila(); }
  } catch (e) { /* keyingi ochilishda qayta o'qiladi */ }
}
function tjOch(izlab) {
  // izlab=true — chaqmoq tugmasidan ochildi: o'zining qidiruv maydoni bor; false — filtr yozish maydonining o'zida, «/» dan keyin
  tjYop();
  const inp = izlab ? h('input', { type: 'search', placeholder: 'Tayyor javoblardan qidirish', autocomplete: 'off', spellcheck: false, oninput: () => tjChiz(true), onkeydown: tjTugma }) : null;
  const p = tj = { inp, rq: h('div', { class: 'tjr', role: 'listbox', 'aria-label': 'Tayyor javoblar' }), r: [], i: 0, sig: null, v: $('#matn').value };
  p.q = h('div', { class: 'tj', id: 'tj', onmousedown: e => { if (e.target !== inp) e.preventDefault(); } },     // kursor yozilayotgan maydonda qoladi
    inp ? h('div', { class: 'tjb' }, ikon('qidir', 16), inp) : null, p.rq,
    h('div', { class: 'tjp' }, h('button', { type: 'button', class: 'tugma kichik', onclick: () => { const ta = $('#matn'); tayyorOyna(null, izlab && ta ? { matn: ta.value, ent: ta.bezak } : null); } },
      ikon('qosh', 15), 'Yangi tayyor javob'), h('span', { class: 'tgk' }, ['↑', '↓', 'Enter'].map(x => h('kbd', null, x)))));
  $('#yozq').append(p.q);
  $('#tjt').setAttribute('aria-expanded', 'true');
  tjChiz(true);
  if (inp) { $('#matn')._kursor(); inp.focus(); }         // kursor joyi esda qoladi: tanlangani o'sha yerga qo'yiladi
  tayyorOl();
}
function tjYop(esc) {
  const p = tj, ta = $('#matn'), b = $('#tjt');
  if (!p) return;
  tj = null;
  p.q.remove();
  if (b) b.setAttribute('aria-expanded', 'false');
  if (!esc) return;
  if (!p.inp) tjTin = true;
  if (ta) ta.focus();
}
function tjChiz(boshidan) {
  const p = tjOchiq(), ta = $('#matn');
  if (!p || !ta) return;
  p.r = p.inp ? tjTopil(p.inp.value, false) : tjTopil(ta.value.slice(1), true);
  p.i = boshidan ? 0 : Math.min(p.i, Math.max(0, p.r.length - 1));
  const sig = JSON.stringify([p.r, !S.tayyor]);
  if (p.sig !== sig) {
    p.sig = sig;
    p.rq.replaceChildren(...(p.r.length ? p.r.map(x => h('div', { class: 'tjq', role: 'option', onclick: () => tjQoy(x) },
      h('div', { class: 'tjm' }, h('b', null, x.nom), h('span', null, x.matn.replace(/\s+/g, ' ').slice(0, 200))),
      h('button', { type: 'button', class: 'ikon', tabIndex: -1, title: "O'zgartirish yoki o'chirish", onclick: e => { e.stopPropagation(); tayyorOyna(x); } }, ikon('qalam', 16))))
      : [h('div', { class: 'tjy' }, !S.tayyor ? 'Yuklanmoqda…' : S.tayyor.length ? 'Topilmadi.'
        : "Hali tayyor javob yo'q. Tez-tez yozadigan gapingizni bir marta saqlab qo'ying — keyin uni shu yerdan tanlaysiz.")]));
  }
  tjBelgi();
}
function tjBelgi() {
  const p = tj;
  [...p.rq.children].forEach((e, i) => {
    const bu = p.r.length > 0 && i === p.i;
    e.classList.toggle('tanlangan', bu);
    if (p.r.length) e.setAttribute('aria-selected', String(bu));
    if (bu) e.scrollIntoView({ block: 'nearest' });
  });
}
function tjYangila() {
  // ro'yxat o'zgardi: ochiq turgani qayta chiziladi, «/» yozib turilgan bo'lsa mos kelgani chiqadi
  const p = tjOchiq(), ta = $('#matn');
  if (p && p.inp) tjChiz(); else if (ta && (p || document.activeElement === ta)) tjSlash(ta);
}
function tjSlash(ta) {
  // xabar boshidagi «/»: nomi mos keladigani bo'lmasa ro'yxat yopiladi va matn odatdagidek yuboriladi
  const v = ta.value, p = tjOchiq();
  const ha = !S.tahrir && /^\/[^\n]*$/.test(v);
  if (!ha) tjTin = false;
  if (!ha || tjTin || (v !== '/' && !tjTopil(v.slice(1), true).length)) { if (p && !p.inp) tjYop(); return; }
  if (!p) tjOch(false); else if (!p.inp) { const boshqa = p.v !== v; p.v = v; tjChiz(boshqa); }
}
function tjTugma(e) {
  // ro'yxat ochiq turganda ↑ ↓ — tanlash, Enter yoki Tab — qo'yish. Qaytaradi: tugma shu yerda ishlatildimi
  const p = tjOchiq(), n = p ? p.r.length : 0, d = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
  if (!n || (p.inp && e.target !== p.inp) || e.isComposing || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return false;
  if (d) { p.i = (p.i + d + n) % n; tjBelgi(); } else if (e.key === 'Enter' || e.key === 'Tab') tjQoy(p.r[p.i]); else return false;
  e.preventDefault();
  return true;
}
function tayyorMatn(x) {
  // {ism} o'rniga suhbatdoshning ismi; ismi yo'q bo'lsa oldidagi vergul bilan birga tushib qoladi. Bezaklar joyi ham suriladi
  const s = S.suhbat || {}, ism1 = s.peer > 0 ? (s.first_name || '').trim() : '';
  let t = x.matn;
  const f = bzYoy(t.length, x.ent);
  for (const m of [...t.matchAll(ism1 ? /\{ism\}/gi : /(?<=^|\n)\{ism\}[, ]*|[, ]*\{ism\}/gi)].reverse()) {
    const i = m.index, n = m[0].length;
    f.splice(i, n, ...Array(ism1.length).fill(f[i + n - 1]));
    t = t.slice(0, i) + ism1 + t.slice(i + n);
  }
  return [t, bzRoyxat(f)];
}
function tjQoy(x) {
  // tanlangani maydonga qo'yiladi, yuborishni foydalanuvchining o'zi bosadi
  const p = tjOchiq(), ta = $('#matn');
  if (!p || !ta || ta.readOnly) return;
  tjYop();
  tjTin = true;
  ta.focus();
  ta.qoshMatn(...tayyorMatn(x), !p.inp);
}
function tayyorOyna(x, bosh) {
  // x — o'zgartiriladigan tayyor javob; yangisida null, bosh = { matn, ent } — boshlang'ich matni (xabardan yoki yozish maydonidan)
  const bot = S.bot, p = tjOchiq(), oldin = p ? p.inp || $('#matn') : document.activeElement, sar = x ? "Tayyor javobni o'zgartirish" : 'Yangi tayyor javob';
  const b = x || Object.assign({ nom: '', matn: '' }, bosh);
  const nom = h('input', { type: 'text', maxLength: 60, value: b.nom, placeholder: 'Nomi, masalan: Narxlar', 'aria-label': 'Nomi', autocomplete: 'off', spellcheck: false,
    onkeydown: e => { if (e.key === 'Enter' && !e.ctrlKey && !e.isComposing) { e.preventDefault(); matn.focus(); } } });
  const matn = maydonQur({ namuna: 'Javob matni' }), btn = h('button', { type: 'button', class: 'tugma asosiy', onclick: () => amal('yoz') }, 'Saqlash');
  const holat = () => JSON.stringify([nom.value, matn.value, matn.bezak]), tugat = () => { pardaYop(parda); qaytaFokus(oldin); };
  const yop = async () => {
    if (holat() === h0 || await sora('Saqlamasdan yopilsinmi?', "Yozganlaringiz yo'qoladi.", [["Yo'q", null], ['Ha, yopilsin', 'ha', 'asosiy']])) tugat();
  };
  const amal = async a => {
    if (btn.disabled) return;
    btn.disabled = true;
    try {
      const r = await api('/api/tayyor', Object.assign({ bot, amal: a, id: x ? x.id : undefined }, a === 'yoz' ? { nom: nom.value, matn: matn.value, bezak: matn.bezak } : {}));
      if (S.bot === bot) { S.tayyor = r.tayyor; tjYangila(); }
      tugat();
      if (!x && !tjOchiq()) xabarBer('Saqlandi. Yozish maydonida «/» yozsangiz chiqadi.', 4000);
    } catch (e) {
      btn.disabled = false;
      xabarBer(e.message);
      if (!nom.value.trim()) nom.focus(); else if (!matn.value.trim()) matn.focus();
    }
  };
  const ochir = async () => {
    if (await sora('«' + x.nom + "» o'chirilsinmi?", "Faqat tayyor javobning o'zi o'chadi, yuborilgan xabarlarga tegilmaydi.", [['Bekor qilish', null], ["O'chirish", 'ha', 'xavfli']])) amal('ochir');
  };
  const parda = h('div', { class: 'parda', onkeydown: e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.isComposing) { e.preventDefault(); amal('yoz'); } } },
    h('div', { class: 'oyna tjd', role: 'dialog', 'aria-label': sar }, h('h3', null, sar), h('div', { class: 'oynai' }, h('div', { class: 'maydon' }, nom), h('div', { class: 'maydon' }, matn),
      h('p', null, 'Matnda ', h('code', null, '{ism}'), " deb yozsangiz, o'rniga suhbatdoshning ismi qo'yiladi.")),
      h('div', { class: 'oynat' }, x ? h('button', { type: 'button', class: 'tugma xavfli', onclick: ochir }, "O'chirish") : null, h('span', { class: 'kbosh' }),
        h('button', { type: 'button', class: 'tugma', onclick: yop }, 'Bekor qilish'), btn)));
  parda._yop = yop;
  matn.qoy(b.matn, b.ent);
  const h0 = holat();
  pardaOch(parda, x ? matn : nom);
}
document.addEventListener('pointerdown', e => {
  // ro'yxatdan tashqariga bosilsa yopiladi («/» rejimida yozish maydonining o'zi ham ro'yxatning bir qismi)
  const p = tjOchiq();
  if (p && !e.target.closest('#tj, #tjt, .parda' + (p.inp ? '' : ', #matn'))) tjYop();
});

// ---------------------------------------------------------------- bezakli yozish maydoni
// Yozilayotgan matn Telegram'dagidek bezagi bilan ko'rinadi. Tashqaridan oddiy maydondek ishlaydi (value, focus, readOnly), faqat bezagi
// ham olinadi: bezak = [[tur, boshi, uzunligi(, havola)], …] — xabarlardagi bilan bir xil. Ichkarida esa har bir belgining bezagi bitta satr:
// 'bi' — qalin va qiya, 'b>https://…' — qalin havola, '' — oddiy. Matn va shu satrlar o'zgartirilib, maydon qaytadan chiziladi.
const BZ_TARTIB = 'qhybiusc';                     // tashqaridan ichkariga: iqtibos, havola, yashirin, qalin, qiya, tagi va usti chizilgan, kod
const BZ_TEG = { B: 'b', STRONG: 'b', I: 'i', EM: 'i', U: 'u', S: 's', STRIKE: 's', DEL: 's', CODE: 'c' };
const BZ_BEGONA = ':not(b, i, u, s, code, br, .spoyler, .iqtibos, .havola), [style]';       // brauzer o'zidan qo'shib yuborishi mumkin bo'lgan teglar
const BZ_TUGMA = { KeyB: 'b', KeyI: 'i', KeyU: 'u', '+KeyX': 's', '+KeyM': 'c', '+KeyP': 'y', '+Period': 'q', '+KeyN': '' };      // «+» — Shift bilan
const bzTur = k => k.split('>', 1)[0], bzHavola = k => k.slice(bzTur(k).length + 1);
const bzOl = (k, x) => (x === 'h' ? bzHavola(k) : bzTur(k).includes(x));
function bzYoz(k, x, ha, havola) {
  // bitta belgining bezagiga x turini qo'shadi yoki undan olib tashlaydi
  let t = bzTur(k).replace(x, ''), u = x === 'h' ? '' : bzHavola(k);
  if (ha) {
    if (x === 'c') { t = t.includes('q') ? 'q' : ''; u = ''; }        // kod boshqa bezak bilan birga bo'lmaydi (Telegram qoidasi)
    else if (x !== 'q') t = t.replace('c', '');
    if (x === 'h') u = havola; else t += x;
  }
  return [...t].sort().join('') + (u ? '>' + u : '');
}
function bzBolak(f) {
  // bir xil bezakli bo'laklar: [[boshi, oxiri, bezagi], …]
  const r = [];
  for (let i = 0, j; i < f.length; i = j) { for (j = i + 1; j < f.length && f[j] === f[i];) j++; r.push([i, j, f[i]]); }
  return r;
}
function bzGuruh(b, x) {
  // ketma-ket bo'laklar x turi bo'yicha birlashtiriladi: [[qiymati, [bo'laklar]], …]
  const r = [];
  for (const q of b) { const v = bzOl(q[2], x), o = r[r.length - 1]; if (o && o[0] === v) o[1].push(q); else r.push([v, [q]]); }
  return r;
}
function bzRoyxat(f) {
  const b = bzBolak(f), r = [];
  for (const x of BZ_TARTIB) for (const [v, g] of bzGuruh(b, x)) if (v) r.push([x, g[0][0], g[g.length - 1][1] - g[0][0], ...(x === 'h' ? [v] : [])]);
  return r.sort((p, q) => p[1] - q[1] || q[2] - p[2]);
}
function bzYoy(n, ent) {
  // teskarisi: ro'yxatdan har bir belgining bezagi
  const f = Array(n).fill('');
  for (const e of Array.isArray(ent) ? ent : []) if (BZ_TARTIB.includes(e[0])) for (let i = Math.max(0, e[1]); i < Math.min(n, e[1] + e[2]); i++) f[i] = bzYoz(f[i], e[0], true, e[3]);
  return f;
}
const bzKes = (ent, a, z) => ent.map(([x, b, u, ...v]) => { const p = Math.max(a, b); return [x, p - a, Math.min(z, b + u) - p, ...v]; }).filter(e => e[2] > 0);      // [a, z) bo'lagining bezagi
const bzEl = (x, v, ich) => (x === 'h' ? h('span', { class: 'havola', title: v, 'data-u': v }, ich)
  : x === 'y' || x === 'q' ? h('span', { class: x === 'y' ? 'spoyler ochiq' : 'iqtibos' }, ich) : h(x === 'c' ? 'code' : x, null, ich));
function bzChiz(el, t, f) {
  const qur = (b, n) => (n === BZ_TARTIB.length ? b.map(([a, z]) => t.slice(a, z))
    : bzGuruh(b, BZ_TARTIB[n]).map(([v, g]) => (v ? bzEl(BZ_TARTIB[n], v, qur(g, n + 1)) : qur(g, n + 1))));
  el.replaceChildren(...qur(bzBolak(f), 0).flat(Infinity), ...(t.endsWith('\n') ? [h('br')] : []));      // oxirgi bo'sh qatorda kursorga joy
}
function bzOqi(el) {
  // maydon -> { t: matn, f: har bir belgining bezagi, j: [[tugun, matndagi boshi], …] }
  const r = { t: '', f: [], j: [] };
  const qosh = (n, m, k) => { r.j.push([n, r.t.length]); r.t += m; for (let i = 0; i < m.length; i++) r.f.push(k); };
  const yur = (n, k) => {
    for (const c of n.childNodes) {
      if (c.nodeType === 3) { if (c.data) qosh(c, c.data, k); } else if (c.tagName === 'BR') qosh(c, '\n', k);
      else if (c.nodeType === 1) {
        if (/^(DIV|P)$/.test(c.tagName) && r.t && !r.t.endsWith('\n')) qosh(c, '\n', k);
        const x = BZ_TEG[c.tagName] || (c.classList.contains('spoyler') ? 'y' : c.classList.contains('iqtibos') ? 'q' : c.dataset.u ? 'h' : '');
        yur(c, x ? bzYoz(k, x, true, c.dataset.u) : k);
      }
    }
  };
  yur(el, '');
  const o = r.j[r.j.length - 1];
  if (o && o[0].tagName === 'BR') { r.t = r.t.slice(0, -1); r.f.pop(); }       // oxiridagi <br> — faqat kursor uchun joy, matn emas
  return r;
}
function bzJoy(r, n, o) {
  // maydondagi joy (tugun, o'rni) -> matndagi joy
  const q = n.nodeType === 3 && r.j.find(x => x[0] === n);
  if (q) return q[1] + Math.min(o, n.data.length);
  const g = document.createRange();
  g.setStart(n, o);
  for (const [m, a] of r.j) if (g.comparePoint(m, 0) >= 0) return Math.min(a, r.t.length);
  return r.t.length;
}
function bzNuqta(el, r, i, keyingi) {
  // teskarisi: matndagi joy -> (tugun, o'rni). Bo'laklar chegarasida — oldingisining oxiri, keyingi=true bo'lsa keyingisining boshi
  let q = null;
  for (const [n, a] of r.j) {
    if (a > i) break;
    if (n.nodeType !== 3 || i > a + n.data.length) continue;
    q = [n, i - a];
    if (!keyingi || i < a + n.data.length) break;
  }
  return q || [el, i && el.lastChild ? el.childNodes.length : 0];
}
function maydonQur(a) {
  const { namuna, ...qolgan } = a;
  const el = h('div', { class: 'matnq', contentEditable: 'true', role: 'textbox', 'aria-multiline': 'true', 'aria-label': namuna, 'data-namuna': namuna, ...qolgan });
  // joy — kursor (tanlangan bo'lak); yon — hech narsa belgilamasdan yoqilgan bezak: keyin yoziladigani shunday bo'ladi; tar — Ctrl+Z tarixi
  let joy = [0, 0], yon = null, tar = [{ t: '', e: [], a: 0, z: 0 }], tn = 0, tarTur = '', tarVaqt = 0;
  const tanlov = r => {
    const s = window.getSelection();
    if (!s.rangeCount || !el.contains(s.anchorNode) || !el.contains(s.focusNode)) return null;
    const g = s.getRangeAt(0);
    return [bzJoy(r, g.startContainer, g.startOffset), bzJoy(r, g.endContainer, g.endOffset)];
  };
  const hozir = () => {
    const r = bzOqi(el), j = (document.activeElement === el && tanlov(r)) || joy, a = Math.min(j[0], r.t.length), z = Math.min(j[1], r.t.length);
    if (yon && (a !== yon.i || z !== yon.i)) yon = null;               // kursor boshqa joyga o'tdi
    return { r, a, z };
  };
  const tanla = (p, q = p) => {
    joy = [p, q];
    if (document.activeElement !== el) return;                          // kursor maydonga qaytilganda qo'yiladi
    const r = bzOqi(el);
    window.getSelection().setBaseAndExtent(...bzNuqta(el, r, p, q > p), ...bzNuqta(el, r, q, false));
  };
  const korsat = () => {
    // uzun matnda kursor ko'rinib turadi
    const s = window.getSelection(), { r, z } = hozir();
    if (el.scrollHeight <= el.clientHeight + 1 || !s.rangeCount || !el.contains(s.focusNode)) return;
    if (z === r.t.length) { el.scrollTop = el.scrollHeight; return; }
    const g = s.getRangeAt(0).cloneRange(), q = el.getBoundingClientRect();
    g.collapse(false);
    const b = g.getClientRects()[0];
    if (b && b.bottom > q.bottom - 6) el.scrollTop += b.bottom - q.bottom + 8;
    else if (b && b.top < q.top + 6) el.scrollTop -= q.top - b.top + 8;
  };
  const xabar = (turi, matn) => el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: turi, data: matn }));
  const ozgar = (t, f, p, q, turi, matn) => { bzChiz(el, t, f); tanla(p, q); xabar(turi, matn); };
  const qosh = (matn, k, p, q, turi) => {                               // p–q o'rniga matn qo'yiladi
    const { r } = hozir();
    ozgar(r.t.slice(0, p) + matn + r.t.slice(q), r.f.slice(0, p).concat(Array(matn.length).fill(k), r.f.slice(q)), p + matn.length, p + matn.length, turi, matn);
  };
  const meros = (r, p, q, matn) => {
    // yozilgan narsa qaysi bezakda bo'ladi: bezakli joyning ichida — o'shanday, oxirida — faqat so'z davom etsa (Telegram'dagidek)
    if (yon) return yon.k;
    if (q > p) return r.f[p];
    const chap = p ? r.f[p - 1] : '', ong = p < r.f.length ? r.f[p] : '';
    if (chap === ong) return chap;
    const harf = /^[\p{L}\p{N}_'’ʻʼ-]/u.test(matn);
    let k = '';
    for (const x of BZ_TARTIB) {
      const v = bzOl(chap, x);
      if (v && (v === bzOl(ong, x) || (x === 'q' ? matn !== '\n' : x !== 'h' && harf))) k = bzYoz(k, x, true, v);
    }
    return k;
  };
  const oldin = (p, q) => { tar[tn].a = p; tar[tn].z = q; };           // Ctrl+Z o'zgarishdan oldingi tanlovni ham qaytaradi
  const saqla = (r, turi) => {
    // Ctrl+Z uchun holat: ketma-ket yozilgan (yoki o'chirilgan) harflar bitta qadam bo'ladi
    const y = { t: r.t, e: bzRoyxat(r.f), a: joy[0], z: joy[1] }, o = tar[tn], t0 = Date.now();
    if (o.t === y.t && JSON.stringify(o.e) === JSON.stringify(y.e)) return;
    tar.length = tn + 1;
    if (tn && turi && turi === tarTur && t0 - tarVaqt < 1200) tar[tn] = y; else { tar.push(y); if (tar.length > 200) tar.shift(); tn = tar.length - 1; }
    tarTur = turi; tarVaqt = t0;
  };
  const qadam = d => {
    const y = tar[tn + d];
    if (!y) return;
    tn += d; yon = null; tarTur = '';
    ozgar(y.t, bzYoy(y.t.length, y.e), y.a, y.z, d < 0 ? 'historyUndo' : 'historyRedo');
    korsat();
  };
  const bezakla = (x, havola) => {
    // belgilangan matnga bezak qo'yadi, hammasi allaqachon shunday bo'lsa — olib tashlaydi; x = '' — hamma bezagini oladi
    const { r, a: p, z: q } = hozir();
    let a1 = p, z1 = q;
    if (x === 'q') {                                                    // iqtibos butun qatorlarga qo'yiladi
      a1 = p ? r.t.lastIndexOf('\n', p - 1) + 1 : 0;
      z1 = r.t.indexOf('\n', q > a1 && r.t[q - 1] === '\n' && q > p ? q - 1 : q);
      if (z1 < 0) z1 = r.t.length;
    } else {
      while (z1 > a1 && !r.t[z1 - 1].trim()) z1--;
      while (a1 < z1 && !r.t[a1].trim()) a1++;
    }
    if (a1 >= z1) {
      if (p !== q || x === 'h') return;
      const k = meros(r, p, p, 'a');
      yon = { k: x ? bzYoz(k, x, !bzOl(k, x)) : '', i: p };
      return;
    }
    const ha = x === 'h' ? !!havola : !!x && r.f.slice(a1, z1).some((k, i) => !bzOl(k, x) && r.t[a1 + i].trim());
    yon = null; tarTur = '';
    oldin(p, q);
    for (let i = a1; i < z1; i++) r.f[i] = x ? bzYoz(r.f[i], x, ha, havola) : '';
    ozgar(r.t, r.f, p, q, 'format');
  };
  const havolaSora = () => {
    // Ctrl+K: belgilangan matnga havola. Kursor havola ichida tursa — o'sha havola o'zgartiriladi. false — bu yerda ishi yo'q
    let { r, a: p, z: q } = hozir();
    if (p === q) {
      const u = bzHavola(r.f[p] || '') || bzHavola(r.f[p - 1] || '');
      if (!u) return false;
      while (p && bzHavola(r.f[p - 1]) === u) p--;
      while (q < r.f.length && bzHavola(r.f[q]) === u) q++;
    }
    const bor = r.f.slice(p, q).map(bzHavola).find(Boolean) || '';
    havolaYoz(r.t.slice(p, q), bor).then(u => {
      if (!el.isConnected) return;
      el.focus(); tanla(p, q);
      if (u != null) bezakla('h', u);
    });
    return true;
  };
  el.addEventListener('beforeinput', e => {
    const t = e.inputType, { r, a: p, z: q } = hozir();
    if (!e.isComposing) oldin(p, q);
    if (t === 'insertText' && !e.isComposing) {
      // brauzer oldingi harfning bezagini davom ettiradi: kerakli bezak boshqacha bo'lsa, harfni o'zimiz qo'yamiz
      const k = meros(r, p, q, e.data || '');
      if (q > p || k !== ((p ? r.f[p - 1] : r.f[0]) || '')) { e.preventDefault(); qosh(e.data || '', k, p, q, t); korsat(); }
    } else if (t === 'insertParagraph' || t === 'insertLineBreak') {
      e.preventDefault(); qosh('\n', meros(r, p, q, '\n'), p, q, ''); korsat();
    } else if (t.startsWith('insertFrom')) {                            // nusxadan qo'yish, sudrab tashlash: faqat matnning o'zi olinadi
      e.preventDefault();
      const m = (e.dataTransfer ? e.dataTransfer.getData('text/plain') : e.data || '').replace(/\r\n?/g, '\n'), g = t === 'insertFromDrop' && e.getTargetRanges()[0];
      const i = g ? bzJoy(r, g.startContainer, g.startOffset) : p;
      if (m) { qosh(m, meros(r, i, g ? i : q, ' '), i, g ? i : q, ''); korsat(); }
    } else if (t === 'historyUndo' || t === 'historyRedo') { e.preventDefault(); qadam(t === 'historyUndo' ? -1 : 1); }
    else if (t.startsWith('format')) { e.preventDefault(); const x = { formatBold: 'b', formatItalic: 'i', formatUnderline: 'u', formatStrikeThrough: 's' }[t]; if (x) bezakla(x); }
    else if (q > p && t.startsWith('delete')) { e.preventDefault(); qosh('', '', p, q, t); }
  });
  el.addEventListener('input', e => {
    const r = bzOqi(el), j = (document.activeElement === el && tanlov(r)) || joy;
    joy = j;
    if (e.isComposing) return;                                          // harf hali terib bo'linmagan: maydonga tegilmaydi
    if (!r.t) { if (el.firstChild) { el.replaceChildren(); tanla(0); } } else if (el.querySelector(BZ_BEGONA)) { bzChiz(el, r.t, r.f); tanla(...j); }
    if (yon) yon.i = joy[1];
    const t = e.inputType || '';
    saqla(r, t === 'insertText' ? 'yoz' : t.startsWith('delete') ? 'och' : '');
    if (/\s$/.test(e.data || '')) tarTur = '';                          // Ctrl+Z so'zma-so'z qaytaradi
  });
  el.addEventListener('compositionend', () => xabar('insertText', ''));
  el.addEventListener('keydown', e => {
    if (e.isComposing || e.altKey || !(e.ctrlKey || e.metaKey)) return;
    const k = (e.shiftKey ? '+' : '') + e.code, x = BZ_TUGMA[k];
    if (x != null) bezakla(x);
    else if (k === 'KeyK') { if (!havolaSora()) return; } else if (k === 'KeyZ') qadam(-1);
    else if (k === 'KeyY' || k === '+KeyZ') qadam(1); else return;
    e.preventDefault(); e.stopPropagation();
  });
  el.addEventListener('focus', () => tanla(Math.min(joy[0], bzOqi(el).t.length), Math.min(joy[1], bzOqi(el).t.length)));       // kursor turgan joyiga qaytadi
  el.addEventListener('blur', () => el._kursor());           // tanlab, shu zahoti menyuga o'tilsa ham (selectionchange kechroq keladi) tanlangan joy yodda qoladi
  el.addEventListener('dragstart', e => { e.preventDefault(); e.stopPropagation(); });
  el._kursor = () => {
    const j = tanlov(bzOqi(el));
    if (!j) return;
    joy = j;
    if (yon && (j[0] !== yon.i || j[1] !== yon.i)) yon = null;         // kursor boshqa joyga o'tdi
  };
  el.qoy = (t, ent) => {
    t = String(t == null ? '' : t); yon = null; tarTur = '';
    bzChiz(el, t, bzYoy(t.length, ent));
    tar = [{ t, e: bzRoyxat(bzYoy(t.length, ent)), a: t.length, z: t.length }]; tn = 0;
    tanla(t.length);
  };
  el.qoshMatn = (t, ent, hammasi) => {
    // tayyor matn bezagi bilan kursor turgan joyga (hammasi=true — butun maydon o'rniga) qo'yiladi; Ctrl+Z bilan qaytariladi
    const { r, a, z } = hozir(), p = hammasi ? 0 : a, q = hammasi ? r.t.length : z, b = p && !/\s/.test(r.t[p - 1]) ? ' ' : '', i = p + b.length + t.length;
    yon = null; tarTur = '';
    oldin(a, z);
    ozgar(r.t.slice(0, p) + b + t + r.t.slice(q), r.f.slice(0, p).concat(Array(b.length).fill(''), bzYoy(t.length, ent), r.f.slice(q)), i, i, '');
    korsat();
  };
  el.kes = n => {
    // boshidagi n ta belgi yuborildi: olib tashlanadi; davomini yozayotgan bo'lsa kursor va yoqilgan bezak joyida qoladi
    const { r, a, z } = hozir(), y = yon;
    r.t = r.t.slice(n); r.f.splice(0, n);
    bzChiz(el, r.t, r.f);
    tar = [{ t: r.t, e: bzRoyxat(r.f), a: Math.max(0, a - n), z: Math.max(0, z - n) }]; tn = 0; tarTur = '';
    tanla(tar[0].a, tar[0].z);
    if (y) yon = { k: y.k, i: joy[1] };
  };
  // o'ng tugma menyusi uchun
  el._amal = { bezakla, qadam, havola: havolaSora, tanlangan: () => { const { a, z } = hozir(); return z > a; }, hammasi: () => tanla(0, bzOqi(el).t.length), orqaga: () => tn > 0, oldinga: () => tn < tar.length - 1 };
  Object.defineProperties(el, {
    value: { get: () => bzOqi(el).t, set: v => el.qoy(v) },
    bezak: { get: () => bzRoyxat(bzOqi(el).f) },
    readOnly: { get: () => el.contentEditable === 'false', set: v => { el.contentEditable = v ? 'false' : 'true'; } } });
  return el;
}
document.addEventListener('selectionchange', () => { const e = document.activeElement; if (e && e._kursor) e._kursor(); });
async function havolaYoz(matn, bor) {
  // havola manzilini so'raydi. Qaytaradi: to'liq manzil, '' — havola olib tashlansin, null — bekor qilindi
  let t = bor;
  for (;;) {
    t = await soraMatn(bor ? "Havolani o'zgartirish" : "Havola qo'shish", { qiymat: t, maks: 2000, boshMumkin: true, namuna: 'https://', tugma: bor ? 'Saqlash' : "Qo'shish",
      izoh: '«' + (matn.length > 60 ? matn.slice(0, 60) + '…' : matn) + '» bosilganda ochiladigan manzil.' + (bor ? " Bo'sh qoldirilsa, havola olib tashlanadi." : '') });
    if (!t) return t == null || !bor ? null : '';
    const u = /^@\w{4,}$/.test(t) ? 'https://t.me/' + t.slice(1) : /^(https?|tg):\/\//i.test(t) ? t : 'https://' + t;
    try { const q = new URL(u); if (/^tg:/i.test(u) || (/^https?:$/.test(q.protocol) && q.hostname.includes('.') && !/\s/.test(t))) return q.href; } catch (e) { /* noto'g'ri manzil */ }
    xabarBer("Havola noto'g'ri yozilgan. Masalan: https://example.com");
  }
}

// ---------------------------------------------------------------- rasm, video va fayl yuborish
// Yo'li: tanlangan fayl oynachada ko'rib chiqiladi -> ichki qismga beriladi -> u Telegram'ga yuklab yuboradi.
// Rasm shu yerda JPEG ga o'giriladi (eng uzun tomoni 2560 gacha): hajmi mos keladi, ichidagi joylashuv ma'lumoti ham ketmaydi.
const YUB_SONI = 30, YUB_CHEGARA = 2000 * 1048576, IZOH_MAKS = 1024, RASM_TOMON = 2560, RASM_CHEGARA = 10 * 1048576;
const YUB_NOM = { photo: 'rasm', video: 'video', gif: 'GIF', audio: 'audio', voice: 'ovozli xabar', round: 'video xabar', file: 'fayl', aralash: 'fayl' };
const yubBekor = new Set();                       // foydalanuvchi o'zi bekor qilgan yuborishlar
let bk = null, tayyorNavbat = Promise.resolve(), ichkiSurish = false;       // bk — ochiq «yuborish» oynachasi

function faylTuri(f) {
  const t = (f.type || '').toLowerCase();
  if (t === 'image/gif') return 'gif';
  if (/^image\/(jpeg|png|webp|bmp|avif)$/.test(t)) return 'photo';
  if (t === 'video/mp4' || t === 'video/quicktime') return 'video';          // qolgan turlari Telegram'da baribir fayl bo'lib turadi
  if (/^audio\/(mpeg|mp3|mp4|x-m4a|aac)$/.test(t)) return 'audio';
  return 'file';
}
function tuvalga(manba, w, b, maks) {
  // rasmni (yoki video kadrini) eng uzun tomoni maks dan oshmaydigan qilib chizadi; shaffof joylari oq bo'ladi
  const k = Math.min(1, maks / Math.max(w, b));
  const c = h('canvas', { width: Math.max(1, Math.round(w * k)), height: Math.max(1, Math.round(b * k)) }), x = c.getContext('2d');
  x.fillStyle = '#fff';
  x.fillRect(0, 0, c.width, c.height);
  x.imageSmoothingQuality = 'high';
  x.drawImage(manba, 0, 0, c.width, c.height);
  return c;
}
const jpegQil = (c, sifat) => new Promise(r => c.toBlob(r, 'image/jpeg', sifat));
async function rasmTayyorla(x) {
  const im = await createImageBitmap(x.f);        // telefonda olingan rasmning burilishi hisobga olinadi
  try {
    if (Math.max(im.width, im.height) > 20 * Math.min(im.width, im.height)) throw new Error("juda cho'ziq");   // Telegram qabul qilmaydi
    const c = tuvalga(im, im.width, im.height, RASM_TOMON);
    let t = await jpegQil(c, 0.92);
    if (t && t.size > RASM_CHEGARA) t = await jpegQil(c, 0.75);
    if (!t || t.size > RASM_CHEGARA) throw new Error('juda katta');
    Object.assign(x, { rasm: t, w: c.width, h: c.height, kanvas: tuvalga(c, c.width, c.height, 480) });
  } finally { im.close(); }
}
function mediaOch(teg, x, tayyor) {
  // video/audio faylni oynaning o'zida ochib, uzunligi va o'lchamini oladi
  return new Promise((res, rej) => {
    const url = URL.createObjectURL(x.f), m = document.createElement(teg);
    let t = 0;
    const tugat = e => {
      clearTimeout(t);
      m.onerror = m.onloadeddata = m.onloadedmetadata = m.onseeked = null;
      m.removeAttribute('src'); m.load(); URL.revokeObjectURL(url);
      if (e) rej(e); else res();
    };
    t = setTimeout(() => tugat(new Error('ochilmadi')), 10000);
    m.muted = true; m.preload = 'auto';
    m.onerror = () => tugat(new Error('ochilmadi'));
    tayyor(m, tugat);
    m.src = url;
  });
}
const videoTayyorla = x => mediaOch('video', x, (v, tugat) => {
  v.onloadeddata = () => {
    if (!v.videoWidth || !isFinite(v.duration)) { tugat(new Error('ochilmadi')); return; }
    v.onseeked = async () => {
      try {
        const muqova = await jpegQil(tuvalga(v, v.videoWidth, v.videoHeight, 320), 0.8);
        Object.assign(x, { w: v.videoWidth, h: v.videoHeight, dur: Math.max(1, Math.round(v.duration)), muqova, kanvas: tuvalga(v, v.videoWidth, v.videoHeight, 480) });
        tugat();
      } catch (e) { tugat(e); }
    };
    v.currentTime = Math.min(1, v.duration / 3);
  };
});
const audioTayyorla = x => mediaOch('audio', x, (a, tugat) => {
  a.onloadedmetadata = () => { if (isFinite(a.duration)) x.dur = Math.round(a.duration); tugat(); };
});
async function gifTayyorla(x) {
  const im = await createImageBitmap(x.f);
  x.kanvas = tuvalga(im, im.width, im.height, 480);
  im.close();
}
function bkTayyorla(o, x) {
  // og'ir ish (rasm siqish, video ochish) bittalab bajariladi — kompyuter qotmasin
  const ish = { photo: rasmTayyorla, video: videoTayyorla, gif: gifTayyorla, audio: audioTayyorla }[x.tur];
  if (!ish) { x.tayyor = Promise.resolve(); return; }
  x.tayyor = tayyorNavbat = tayyorNavbat.then(async () => {
    if (!o.r.includes(x)) return;                 // ungacha olib tashlandi yoki oynacha yopildi
    try { await ish(x); } catch (e) { if (x.tur === 'photo' || x.tur === 'video') { x.tur = 'file'; x.eslatma = true; } }
    if (bk === o) bkChiz();
  });
}
function faylQosh(fayllar) {
  // tanlangan, nusxadan qo'yilgan yoki sudrab tashlangan fayllar: avval ko'rib chiqish oynachasi ochiladi, o'zi hech narsa yubormaydi
  if (!$('#matn')) { xabarBer(S.peer == null ? 'Avval kimga yuborishni tanlang: suhbatni oching.' : "Bu suhbatga hozir yozib bo'lmaydi."); return; }
  if (bk ? bk.ketyapti : $('.parda')) return;
  if (S.tahrir) { xabarBer("Tahrirlash paytida fayl qo'shib bo'lmaydi — avval tahrirni saqlang yoki bekor qiling (Esc)."); return; }
  const rad = [], ol = [], bor = bk ? bk.r.length : 0;
  for (const f of fayllar) {
    // almashish buferidagi rasmning nomi doim bir xil («image.png») — vaqti bilan almashtiriladi
    const kg = /^image(\.(?:png|jpe?g|bmp|webp))$/i.exec(f.name), d = new Date();
    const nom = kg ? 'rasm_' + kunKalit(d / 1000) + '_' + [d.getHours(), d.getMinutes(), d.getSeconds()].map(pad).join('-') + kg[1] : f.name;
    if (bor + ol.length >= YUB_SONI) { rad.push("bir yo'la " + YUB_SONI + " tadan ortiq fayl yuborib bo'lmaydi"); break; }
    if (!f.size) rad.push('«' + nom + "» bo'sh");
    else if (f.size > YUB_CHEGARA) rad.push('«' + nom + '» juda katta (' + hajm(f.size) + '), Telegram 2 GB gacha qabul qiladi');
    else ol.push({ f, nom, tur: faylTuri(f), w: 0, h: 0, dur: 0 });
  }
  if (rad.length) xabarBer("Qo'shilmadi: " + rad.slice(0, 3).join('; ') + '.');
  if (!ol.length) return;
  if (!bk) bkOch();
  const o = bk;
  o.r.push(...ol);
  ol.forEach(x => bkTayyorla(o, x));
  bkChiz();
}
function bkOch() {
  const o = bk = { r: [], peer: S.peer, bot: S.bot, javob: S.javobga, ketyapti: false, bekor: null };
  o.sar = h('h3');
  o.ich = h('div', { class: 'bkich' });
  o.asl = h('input', { type: 'checkbox', onchange: bkChiz });
  o.aslq = h('label', { class: 'katak' }, o.asl, h('span', null, h('b', null, 'Fayl qilib yuborish'), h('small', null, 'Siqilmaydi, asl holicha boradi')));
  o.matn = maydonQur({ namuna: 'Izoh (shart emas)', oninput: bkSana,
    onkeydown: e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); bkYubor(); } } });
  o.matn.qoy($('#matn').value, $('#matn').bezak);
  o.soni = h('div', { class: 'bksoni', hidden: true });
  o.jar = h('div', { class: 'yukc', hidden: true }, h('i'));
  o.yana = h('button', { type: 'button', class: 'tugma', onclick: () => { const f = $('#faylq'); if (f) f.click(); } }, ikon('qosh', 16), "Yana qo'shish");
  o.yubor = h('button', { type: 'button', class: 'tugma asosiy', onclick: bkYubor }, 'Yuborish');
  o.parda = h('div', { class: 'parda' }, h('div', { class: 'oyna bk', role: 'dialog', 'aria-label': 'Fayl yuborish' }, o.sar,
    h('div', { class: 'oynai' }, h('p', null, 'Kimga: ', h('b', null, ism(S.suhbat || { peer: S.peer })), o.javob ? ' · xabariga javob qilib' : ''),
      o.ich, o.aslq, h('div', { class: 'maydon' }, o.matn, o.soni), o.jar),
    h('div', { class: 'oynat' }, o.yana, h('span', { class: 'kbosh' }),
      h('button', { type: 'button', class: 'tugma', onclick: bkYop }, 'Bekor qilish'), o.yubor)));
  o.parda._yop = bkYop;
  pardaOch(o.parda, o.matn);
}
function bkYop() {
  const o = bk;
  if (!o) return;
  bk = null;
  if (o.bekor) o.bekor.abort();
  o.r = [];
  pardaYop(o.parda);
  const ta = $('#matn');
  // izohga yozilgani yo'qolmaydi: yozish maydoniga (va qoralamaga) qaytadi
  if (ta && S.peer === o.peer) {
    if (ta.value !== o.matn.value || JSON.stringify(ta.bezak) !== JSON.stringify(o.matn.bezak)) ta.qoy(o.matn.value, o.matn.bezak);
    ta.dispatchEvent(new Event('input'));         // izohsiz ketgan bo'lsa ham qoralamadagi «javob» belgisi yangilansin
  } else if (S.bot === o.bot) qorQoy(o.peer, o.matn.value, o.javob, o.matn.bezak);         // bu orada boshqa suhbat ochilgan (masalan, bildirishnomadan)
  if (ta) ta.focus();
}
function bkSana() {
  const o = bk, n = o.matn.value.trim().length;
  o.soni.hidden = n < IZOH_MAKS - 124;
  o.soni.textContent = son(n) + ' / ' + son(IZOH_MAKS);
  o.soni.classList.toggle('kop', n > IZOH_MAKS);
  o.yubor.disabled = o.ketyapti || n > IZOH_MAKS;
}
function bkChiz() {
  const o = bk;
  if (!o) return;
  if (!o.r.length) { bkYop(); return; }
  const tur = x => (o.asl.checked ? 'file' : x.tur), turlar = new Set(o.r.map(tur));
  const nom = YUB_NOM[turlar.size === 1 ? [...turlar][0] : 'aralash'];
  o.sar.textContent = (o.r.length > 1 ? o.r.length + ' ta ' + nom : nom[0].toUpperCase() + nom.slice(1)) + ' yuborish';
  o.aslq.hidden = !o.r.some(x => x.tur === 'photo' || x.tur === 'video' || x.tur === 'gif');
  const olib = x => h('button', { type: 'button', class: 'ikon bko', title: 'Olib tashlash', disabled: o.ketyapti,
    onclick: () => { o.r.splice(o.r.indexOf(x), 1); bkChiz(); if (bk) o.matn.focus(); } }, ikon('yop', 14));
  const rasm = o.r.filter(x => ['photo', 'video', 'gif'].includes(tur(x))), fayl = o.r.filter(x => !rasm.includes(x));
  o.ich.replaceChildren(...(rasm.length ? [h('div', { class: 'bkr' + (rasm.length === 1 ? ' yakka' : '') }, rasm.map(x => h('div', { class: 'bkt', title: x.nom },
    x.kanvas, x.tur === 'photo' ? null : h('span', { class: 'bkd' }, x.tur === 'gif' ? 'GIF' : davom(x.dur)), olib(x))))] : []),
  ...fayl.map(x => h('div', { class: 'bkf' }, h('div', { class: 'bkb' }, x.kanvas || ikon('fayl', 20)),
    h('div', { class: 'bkn' }, h('b', { title: x.nom }, x.nom), h('span', null, [hajm(x.f.size), x.tur === 'audio' && x.dur ? davom(x.dur) : '',
      x.eslatma ? "oddiy fayl bo'lib boradi" : ''].filter(Boolean).join(' · '))), olib(x))));
  o.yana.disabled = o.asl.disabled = o.matn.readOnly = o.ketyapti;
  o.jar.hidden = !o.ketyapti;
  o.yubor.textContent = o.ketyapti ? 'Tayyorlanmoqda…' : 'Yuborish';
  bkSana();
}
function biriktir(bot, blob, jarayon, signal) {
  // faylni ichki qismga beradi. Qaytaradi: kalit
  return new Promise((res, rej) => {
    if (signal.aborted) { rej(new Error('bekor')); return; }
    const x = new XMLHttpRequest(), bekor = () => x.abort();
    x.open('POST', '/api/biriktir?bot=' + bot + '&hajm=' + blob.size);
    x.setRequestHeader('X-Bot-Oyna', '1');
    x.setRequestHeader('Content-Type', 'application/octet-stream');
    x.responseType = 'json';
    x.upload.onprogress = e => jarayon(e.loaded);
    x.onloadend = () => {
      signal.removeEventListener('abort', bekor);
      if (x.status === 200 && x.response) res(x.response.kalit);
      else rej(new Error((x.response && x.response.xato) || "Faylni o'qib bo'lmadi — o'chirilgan yoki o'zgargan bo'lishi mumkin."));
    };
    signal.addEventListener('abort', bekor);
    x.send(blob);
  });
}
async function bkYubor() {
  const o = bk;
  if (!o || o.ketyapti || o.matn.value.trim().length > IZOH_MAKS) return;
  o.ketyapti = true;
  o.bekor = new AbortController();
  bkChiz();
  const signal = o.bekor.signal, asl = o.asl.checked, kalitlar = [], fayllar = [];
  const ol = async (blob, jarayon) => { const k = await biriktir(o.bot, blob, jarayon, signal); kalitlar.push(k); return k; };
  try {
    if (!asl) await Promise.all(o.r.map(x => x.tayyor));
    const q = o.r.map(x => { const tur = asl ? 'file' : x.tur; return { x, tur, blob: tur === 'photo' ? x.rasm : x.f }; });
    const jami = q.reduce((a, { blob }) => a + blob.size, 0);
    let oldin = 0;
    for (const { x, tur, blob } of q) {
      const kalit = await ol(blob, n => { o.jar.firstChild.style.width = 100 * (oldin + Math.min(n, blob.size)) / jami + '%'; });
      oldin += blob.size;
      const muqova = tur === 'video' && x.muqova ? await ol(x.muqova, () => {}) : undefined;
      fayllar.push({ kalit, muqova, tur, nom: x.nom, mime: tur === 'photo' ? 'image/jpeg' : x.f.type, w: x.w, h: x.h, dur: x.dur });
    }
    if (signal.aborted) throw new Error('bekor');
    const r = await api('/api/yubor_fayl', { bot: o.bot, peer: o.peer, matn: o.matn.value, bezak: o.matn.bezak, javob: o.javob ? o.javob.id : undefined, fayllar });
    if (signal.aborted) {                         // aynan shu lahzada bekor qilindi: navbatga tushgani ham to'xtatiladi
      yubBekor.add(r.ish);
      api('/api/yub_amal', { bot: o.bot, ish: r.ish, amal: 'bekor' }).catch(e => xabarBer(e.message));
      return;
    }
    if (S.bot === o.bot) S.yub = r.yub;
    if (S.peer === o.peer) { S.javobga = null; S.chek = null; javobChiz(); }
    o.matn.value = ''; o.javob = null;
    bkYop();
    yubChiz();
  } catch (e) {
    if (kalitlar.length) api('/api/biriktir_ochir', { bot: o.bot, kalitlar }).catch(() => {});
    if (bk !== o) return;                         // foydalanuvchi bekor qildi
    o.ketyapti = false;
    bkChiz();
    xabarBer(e.message);
  }
}
async function yubAmal(ish, amal) {
  if (amal === 'bekor') yubBekor.add(ish);
  try {
    const r = await api('/api/yub_amal', { bot: S.bot, ish, amal });
    S.yub = r.yub;
    yubChiz();
  } catch (e) { yubBekor.delete(ish); xabarBer(e.message); }
}
function yubOl(yangi) {
  // yuborishlarning yangi holati; ochiq suhbatdagisi yetib borgan bo'lsa true qaytaradi
  const eski = S.yub;
  S.yub = yangi;
  for (const x of yangi) {
    if (x.holat !== 'xato' || x.peer === S.peer || eski.some(y => y.id === x.id && y.holat === 'xato')) continue;
    const q = S.qator.find(y => y.peer === x.peer), n = { voice: 'ovozli xabar', round: 'video xabar' }[x.tur] || 'fayl';
    xabarBer((q ? ism(q) + ': ' + n : n[0].toUpperCase() + n.slice(1)) + ' yuborilmadi. ' + x.xato);
  }
  yubChiz();
  return eski.some(x => x.peer === S.peer && !yubBekor.has(x.id) && !yangi.some(y => y.id === x.id));
}
function yubChiz() {
  // yozish maydoni tepasidagi qatorlar: shu suhbatga ketayotgan yoki yuborilmay qolgan fayllar
  const e = $('#yukq');
  if (!e) return;
  const r = S.yub.filter(x => x.peer === S.peer), sig = JSON.stringify(r.map(x => [x.id, x.holat, x.xato, x.n]));
  if (e._sig !== sig) {
    e._sig = sig;
    e.replaceChildren(...r.map(x => {
      const xato = x.holat === 'xato';
      return h('div', { class: 'yuk' + (xato ? ' xato' : '') }, ikon(xato ? 'taqiq' : 'tepaga', 18),
        h('div', { class: 'yukm' }, h('b', { title: x.nom }, x.n > 1 ? x.n + ' ta ' + YUB_NOM[x.tur] : x.tur === 'photo' || x.tur === 'voice' || x.tur === 'round' ? TUR[x.tur] : x.nom),
          h('span', { class: 'yukh' }), xato ? null : h('div', { class: 'yukc' }, h('i'))),
        xato ? h('button', { type: 'button', class: 'tugma kichik', onclick: () => yubAmal(x.id, 'qayta') }, 'Qayta urinish') : null,
        x.holat === 'yub' ? null : h('button', { type: 'button', class: 'ikon', title: xato ? 'Olib tashlash' : 'Bekor qilish', onclick: () => yubAmal(x.id, 'bekor') }, ikon('yop', 16)));
    }));
  }
  r.forEach((x, i) => {
    const k = x.jami ? x.ketdi / x.jami : 0, c = e.children[i].querySelector('.yukc i');
    e.children[i].querySelector('.yukh').textContent = x.holat === 'xato' ? x.xato : x.kutish ? 'Telegram ' + x.kutish + " s kutishni so'radi"
      : x.holat === 'navbat' ? 'Navbatda' : x.holat === 'yub' || k >= 1 ? 'Yuborilmoqda…' : Math.floor(k * 100) + '% · ' + (hajm(x.ketdi) || '0') + ' / ' + hajm(x.jami);
    if (c) c.style.width = (x.holat === 'yub' ? 100 : k * 100) + '%';
  });
}
function tashlaChiz(ha) {
  const bor = $('.tashla'), tj = tx && tx.querySelector('.txj');
  if (tj) { tj.classList.toggle('ustida', ha); return; }
  if (!ha) { if (bor) bor.remove(); return; }
  if (bor || !$('#matn') || S.tahrir || (bk ? bk.ketyapti : $('.parda'))) return;
  (bk ? bk.parda : $('#suhbat')).append(h('div', { class: 'tashla' }, h('div', null, ikon('biriktir', 28), h('b', null, 'Fayllarni shu yerga tashlang'),
    h('span', null, bk ? "Ro'yxatga qo'shiladi" : ism(S.suhbat || { peer: S.peer }) + " bilan suhbat · yuborishdan oldin ko'rsatiladi"))));
}
const faylliSurish = e => !ichkiSurish && !!e.dataTransfer && [...e.dataTransfer.types].includes('Files');
document.addEventListener('dragstart', () => { ichkiSurish = true; });        // oynaning o'zidagi rasm surilsa — fayl tashlash emas
document.addEventListener('dragend', () => { ichkiSurish = false; });
document.addEventListener('pointerdown', () => { ichkiSurish = false; });
document.addEventListener('dragenter', e => { if (faylliSurish(e)) { e.preventDefault(); tashlaChiz(true); } });
document.addEventListener('dragover', e => { if (faylliSurish(e)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; } });
document.addEventListener('dragleave', e => { if (!e.relatedTarget) tashlaChiz(false); });
document.addEventListener('drop', e => {
  tashlaChiz(false);
  if (!faylliSurish(e)) return;
  e.preventDefault();                             // aks holda oyna faylni o'zi ochishga urinadi
  let papka = false;
  const r = [];
  for (const it of e.dataTransfer.items) {
    if (it.kind !== 'file') continue;
    const en = it.webkitGetAsEntry && it.webkitGetAsEntry(), f = it.getAsFile();
    if (en && en.isDirectory) papka = true; else if (f) r.push(f);
  }
  if (tx || $('.kartochka')) {                    // tarix fayli shu yerga tashlanadi; yozishma ochiq bo'lsa u ham oddiy fayldek yuboriladi
    if (r.length && !(tx && !tx._tashla)) { if (!tx) tarixOch(); tx._tashla(r[0]); }
    return;
  }
  if (r.length) faylQosh(r);
  if (papka) xabarBer("Papkani yuborib bo'lmaydi — avval uni arxivlang (zip).");
});
document.addEventListener('paste', e => {
  const d = e.clipboardData;
  if (!d || !d.files.length || d.types.includes('text/plain')) return;        // Excel yoki Word nusxasi matn bo'lib tushaveradi
  const t = e.target.closest ? e.target.closest('input, textarea') : null;
  if (S.peer == null || (t && t.id !== 'matn' && !(bk && bk.parda.contains(t)))) return;
  e.preventDefault();
  faylQosh([...d.files]);
});

// ---------------------------------------------------------------- ovozli xabar
// Yo'li: mikrofon -> yozish maydoni o'rnidagi qator (vaqti, balandligi) -> to'xtatib tinglab ko'riladi -> yuboriladi.
// Brauzer yozuvni WebM qutisida beradi, Telegram esa ovozli xabar deb faqat OGG ni ko'rsatadi. Ikkalasining ichidagi ovoz (Opus) bir xil,
// shuning uchun u qayta siqilmaydi — faqat qutisi almashtiriladi. Tinglab ko'riladigani ham, yuboriladigani ham bitta fayl.
const OVOZ_MAKS = 1800, OVOZ_KAM = 0.7, OVOZ_SORA = 5, OVOZ_BIT = 32000;       // eng uzuni, eng qisqasi, o'chirishdan oldin so'raladigani (s); sifati (bit/s)
const ovozlar = new Map();                        // yozilayotgan va hali yuborilmagan ovozlar: kal(bot, peer) -> o
let ovozT = 0, bandEdi = false, dvBand = false, oggJadval = null;
const ovozda = () => (S.peer == null ? null : ovozlar.get(kal(S.bot, S.peer))) || null;            // ochiq suhbatdagisi
const ovozShu = o => S.bot === o.bot && S.peer === o.peer;

function webmOqi(b) {
  // WebM ichidan Opus sarlavhasi va ovoz paketlarini oladi
  const ICHIGA = [0x18538067, 0x1654AE6B, 0xAE, 0x1F43B675, 0xA0];         // Segment, Tracks, TrackEntry, Cluster, BlockGroup: ichiga kiriladi, qolgani o'tkazib yuboriladi
  const paket = [];
  let bosh = null, i = 0;
  const son = (j, belgisi) => {                   // boshidagi nol bitlar soni nechta bayt ekanini bildiradi
    let n = 1;
    while (n <= 8 && !(b[j] & (0x100 >> n))) n++;
    if (n > 8 || j + n > b.length) return null;
    let v = belgisi ? b[j] : b[j] & ((0x100 >> n) - 1);
    for (let k = 1; k < n; k++) v = v * 256 + b[j + k];
    return [v, j + n];
  };
  while (i < b.length) {
    const id = son(i, true), u = id && son(id[1]);
    if (!u) break;
    if (ICHIGA.includes(id[0])) { i = u[1]; continue; }
    const a = u[1], z = a + u[0];
    if (z > b.length) break;                      // chala qolgan oxirgi bo'lak
    if (id[0] === 0x63A2) bosh = b.slice(a, z);
    else if (id[0] === 0xA3 || id[0] === 0xA1) {
      const p = son(a)[1] + 2;                    // yo'lak raqami va vaqti, keyin belgilar bayti, so'ng paketning o'zi
      if (b[p] & 6) throw new Error('webm');
      if (z > p + 1) paket.push(b.subarray(p + 1, z));
    }
    i = z;
  }
  if (!bosh || !String.fromCharCode(...bosh.subarray(0, 8)).startsWith('OpusHead') || !paket.length) throw new Error('webm');
  return { bosh, paket };
}
function opusUzun(p) {
  // paketdagi ovoz uzunligi (48 000 Hz dagi namunalar soni) birinchi baytida yozilgan
  const t = p[0] >> 3, k = p[0] & 3, n = t < 12 ? [480, 960, 1920, 2880][t & 3] : t < 16 ? [480, 960][t & 1] : 120 << (t & 3);
  return n * (k === 0 ? 1 : k < 3 ? 2 : p[1] & 63);
}
function oggQur({ bosh, paket }) {
  // paketlarni OGG sahifalariga joylaydi (har sahifada bir soniyacha ovoz). Qaytaradi: fayl bo'laklari va aniq uzunligi
  if (!oggJadval) {
    oggJadval = Uint32Array.from({ length: 256 }, (_, i) => { let r = i << 24; for (let k = 0; k < 8; k++) r = r < 0 ? (r << 1) ^ 0x04c11db7 : r << 1; return r >>> 0; });
  }
  const seriya = crypto.getRandomValues(new Uint32Array(1))[0], bolak = [], tashla = bosh[10] + bosh[11] * 256;       // tashla — boshidagi eshittirilmaydigan namunalar
  const sahifa = (q, granula, belgi) => {
    const seg = q.flatMap(p => [...Array(Math.floor(p.length / 255)).fill(255), p.length % 255]);
    const o = new Uint8Array(27 + seg.length + q.reduce((a, p) => a + p.length, 0)), d = new DataView(o.buffer);
    o.set([79, 103, 103, 83, 0, belgi]);          // «OggS», versiyasi, 2 — birinchi va 4 — oxirgi sahifa
    d.setUint32(6, granula >>> 0, true); d.setUint32(10, Math.floor(granula / 4294967296), true);
    d.setUint32(14, seriya, true); d.setUint32(18, bolak.length, true);
    o[26] = seg.length; o.set(seg, 27);
    let j = 27 + seg.length, c = 0;
    for (const p of q) { o.set(p, j); j += p.length; }
    for (const x of o) c = (c << 8) ^ oggJadval[(c >>> 24) ^ x];
    d.setUint32(22, c >>> 0, true);
    bolak.push(o);
  };
  sahifa([bosh], 0, 2);
  sahifa([Uint8Array.from([...'OpusTags', 4, 0, 0, 0, ...'opus', 0, 0, 0, 0], x => (typeof x === 'string' ? x.charCodeAt(0) : x))], 0, 0);
  let q = [], seg = 0, n = 0, jami = 0;
  for (const p of paket) {
    const s = Math.floor(p.length / 255) + 1, u = opusUzun(p);
    if (q.length && (seg + s > 255 || n >= 48000)) { sahifa(q, jami, 0); q = []; seg = n = 0; }
    q.push(p); seg += s; n += u; jami += u;
  }
  sahifa(q, jami, 4);
  return { bolak, dur: Math.max(0, jami - tashla) / 48000 };
}
function ovozTolqin(r, dur) {
  // suhbatda ovoz ostida chiziladigan 100 ta balandlik (0–31). r — yozish payti o'lchangani: [vaqti, balandligi]
  const q = [];
  let j = 0, v0 = r.length ? r[0][1] : 0;
  for (let i = 1; i <= 100; i++) {
    let v = -1;
    while (j < r.length && r[j][0] <= dur * i / 100) v = Math.max(v, r[j++][1]);
    q.push(v0 = v < 0 ? v0 : v);
  }
  const choqqi = Math.max(0.03, q.reduce((a, b) => a + b, 0) / 100 * 1.8);
  return q.map(v => Math.round(Math.min(v, choqqi) / choqqi * 31));
}
function ovozXato(e) {
  const n = e && e.name;
  if (n === 'NotFoundError' || n === 'OverconstrainedError') return 'Mikrofon topilmadi — uni kompyuterga ulab, qaytadan bosing.';
  if (n === 'NotAllowedError' || n === 'SecurityError') return qobiq ? "Windows mikrofonga ruxsat bermayapti. Uni Windows sozlamalaridan yoqing: Maxfiylik va xavfsizlik → Mikrofon." : 'Brauzer mikrofonga ruxsat bermadi.';
  if (n === 'NotReadableError' || n === 'AbortError') return "Mikrofon ochilmadi — uni boshqa dastur band qilib turgan bo'lishi mumkin.";
  return "Ovoz yozib bo'lmadi — mikrofonni tekshirib, qaytadan bosing.";
}
function ovozChiz() {
  // ochiq suhbatda yozilayotgan yoki yuborilmagan ovoz bo'lsa, yozish maydoni o'rnida uning qatori turadi
  const q = $('#yozq'), o = ovozda();
  if (q) {
    for (const e of q.querySelectorAll('.ovozq')) if (!o || e !== o.q) e.remove();
    if (o && o.q.parentNode !== q) q.append(o.q);
    const yoz = q.querySelector('.yoz');
    if (yoz) yoz.hidden = !!o;
  }
  bandAyt();
}
function ovozHolat(o) {
  // qatorning ko'rinishi: yozilyapti — vaqti va balandligi, tayyor — tinglab ko'rish
  const t = o.holat, f = document.activeElement, fokus = !f || f === document.body || !!f.closest('#yozq');
  const tg = (matn, ish, yoq, asosiy) => h('button', { type: 'button', class: 'tugma' + (asosiy ? ' asosiy' : ''), disabled: yoq, onclick: ish }, matn);
  const ochir = h('button', { type: 'button', class: 'ikon', title: (t === 'ochilmoqda' ? 'Bekor qilish' : "O'chirish") + ' (Esc)', disabled: t === 'ketyapti' || t === 'tugamoqda', onclick: () => ovozBekor(o) }, ikon('chelak', 20));
  const yub = tg(t === 'ketyapti' ? 'Yuborilmoqda…' : 'Yuborish', () => ovozYubor(o), t !== 'yozilmoqda' && t !== 'tayyor', true);
  if (t === 'yozilmoqda') {
    const tx = tg("To'xtatish", () => ovozToxta(o));
    tx.title = "To'xtatib, tinglab ko'rish (Ctrl+D)";
    o.vaqt = h('span', { class: 'ovozv' }, '0:00');
    o.tuval = h('canvas', { 'aria-hidden': 'true' });
    o.q.replaceChildren(ochir, h('span', { class: 'ovozn', title: 'Yozilyapti' }), o.vaqt, o.tuval, tx, yub);
    if (fokus) tx.focus();
  } else if (o.url) {
    if (!o.eshit) o.eshit = pleyer(o.url, { dur: o.dur, tur: "Tinglab ko'rish", tayyor: true });
    o.q.replaceChildren(ochir, o.eshit, yub);
    if (fokus && t === 'tayyor') yub.focus();
  } else o.q.replaceChildren(ochir, h('span', { class: 'ovozm' }, t === 'ochilmoqda' ? 'Mikrofon ochilmoqda…' : 'Tayyorlanmoqda…'), yub);
}
function ovozTuval(o) {
  // oxirgi soniyalar balandligi: o'ngdan chapga surilib boradigan ustunchalar
  const c = o.tuval, k = window.devicePixelRatio || 1, w = c.clientWidth, b = c.clientHeight, r = o.daraja, x = c.getContext('2d');
  if (c.width !== Math.round(w * k) || c.height !== Math.round(b * k)) { c.width = Math.round(w * k); c.height = Math.round(b * k); }
  x.setTransform(k, 0, 0, k, 0, 0);
  x.clearRect(0, 0, w, b);
  x.fillStyle = getComputedStyle(c).color;
  x.beginPath();
  for (let i = r.length - 1, j = w - 3; i >= 0 && j >= 0; i--, j -= 5) { const u = Math.max(3, Math.min(1, Math.sqrt(r[i][1])) * b); x.roundRect(j, (b - u) / 2, 3, u, 1.5); }
  x.fill();
}
function ovozTik() {
  // yozilayotgan ovozning balandligi va vaqti; qatori ko'rinmay qolsa (boshqa suhbat, boshqa sahifa, yopilgan oyna) yozish to'xtaydi, yozilgani saqlanadi
  let bor = false;
  for (const o of ovozlar.values()) {
    if (o.holat !== 'yozilmoqda') continue;
    bor = true;
    const t = (performance.now() - o.t0) / 1000, v = davom(Math.floor(t));
    let y = 0;
    o.an.getFloatTimeDomainData(o.namuna);
    for (const a of o.namuna) y = Math.max(y, Math.abs(a));
    o.daraja.push([t, y]);
    if (o.vaqt.textContent !== v) o.vaqt.textContent = v;
    o.yoq = o.q.isConnected ? 0 : (o.yoq || 0) + 1;
    if (!ovozShu(o) || o.yoq > 10 || (qobiq && document.hidden)) {
      ovozToxta(o);
      const r = S.bot === o.bot && S.qator.find(z => z.peer === o.peer);
      xabarBer("Ovoz yozish to'xtatildi. Yozilgani " + (r ? ism(r) + ' bilan suhbatda' : "o'sha suhbatda") + ' turibdi.');
    } else if (t >= OVOZ_MAKS) { ovozToxta(o); xabarBer("Yozish to'xtatildi: ovozli xabar " + OVOZ_MAKS / 60 + ' daqiqadan oshmaydi.'); } else if (o.q.isConnected) ovozTuval(o);
  }
  if (!bor) { clearInterval(ovozT); ovozT = 0; sarlavhaChiz(); }
}
function ovozUzil(o) {
  // mikrofon darrov bo'shatiladi
  if (o.oqim) o.oqim.getTracks().forEach(t => t.stop());
  if (o.ac) o.ac.close().catch(() => {});
  o.oqim = o.ac = null;
}
function ovozOl(o) {
  // yozuv olib tashlanadi: yuborildi, o'chirildi yoki yozilmay qoldi. Yozish maydoni qaytadi
  const f = document.activeElement, fokus = !f || f === document.body || o.q.contains(f), ta = $('#matn');
  if (ovozlar.get(kal(o.bot, o.peer)) === o) ovozlar.delete(kal(o.bot, o.peer));
  if (o.yoz && o.yoz.state !== 'inactive') { o.yoz.onstop = null; o.yoz.stop(); }
  ovozUzil(o);
  if (o.eshit) o.eshit._a.pause();
  if (o.url) URL.revokeObjectURL(o.url);
  ovozChiz();
  if (S.bot === o.bot && !ovozShu(o)) royxatChiz();       // ro'yxatdagi «Qoralama» yozuvi ham ketadi
  if (ta && ovozShu(o) && fokus) ta.focus();
}
async function ovozBosh() {
  // yozishni boshlaydi (mikrofon tugmasi yoki Ctrl+D)
  if (!$('#matn') || S.tahrir || S.uzat || ovozda()) return;
  const o = { bot: S.bot, peer: S.peer, holat: 'ochilmoqda', bolak: [], daraja: [], dur: 0, q: h('div', { class: 'ovozq', role: 'group', 'aria-label': 'Ovozli xabar' }) };
  const k = kal(o.bot, o.peer), kerak = () => ovozlar.get(k) === o && ovozShu(o) && o.q.isConnected;
  ovozlar.set(k, o);
  ovozHolat(o); ovozChiz();
  try {
    o.oqim = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: false, noiseSuppression: true, autoGainControl: true } });
    if (!kerak()) { ovozOl(o); return; }           // mikrofon ochilguncha bekor qilindi yoki boshqa suhbatga o'tildi
    document.querySelectorAll('audio, video').forEach(m => m.pause());                          // o'ynab turgani yozuvga tushmasin
    o.ac = new AudioContext();
    o.an = o.ac.createAnalyser();
    o.an.fftSize = 2048;
    o.namuna = new Float32Array(2048);
    o.ac.createMediaStreamSource(o.oqim).connect(o.an);
    o.yoz = new MediaRecorder(o.oqim, { mimeType: 'audio/webm;codecs=opus', audioBitsPerSecond: OVOZ_BIT });
    o.yoz.ondataavailable = e => { if (e.data.size) o.bolak.push(e.data); };
    o.yoz.onstop = () => ovozTugadi(o);            // mikrofon sug'urib olinsa ham shu ishlaydi: yozilgani saqlanadi
    o.yoz.start(1000);
    o.t0 = performance.now();
    o.holat = 'yozilmoqda';
    ovozHolat(o);
    if (!ovozT) { ovozT = setInterval(ovozTik, 50); sarlavhaChiz(); }
  } catch (e) {
    const shu = ovozlar.get(k) === o;
    ovozOl(o);
    if (shu) xabarBer(ovozXato(e));
  }
}
function ovozToxta(o) {
  if (o.holat !== 'yozilmoqda') return;
  o.holat = 'tugamoqda';
  ovozHolat(o);
  if (o.yoz.state === 'inactive') ovozTugadi(o); else o.yoz.stop();
}
async function ovozTugadi(o) {
  // yozuv tugadi: tinglash va yuborish uchun OGG fayl tayyorlanadi
  const bor = () => ovozlar.get(kal(o.bot, o.peer)) === o, vaqt = (performance.now() - o.t0) / 1000;
  ovozUzil(o);
  if (!bor()) return;
  o.holat = 'tugamoqda';
  let xato = null;
  try {
    const r = oggQur(webmOqi(new Uint8Array(await new Blob(o.bolak).arrayBuffer())));
    if (!bor()) return;
    o.dur = r.dur;
    o.blob = new Blob(r.bolak, { type: 'audio/ogg' });
  } catch (e) { xato = "Ovoz yozuvini tayyorlab bo'lmadi — qaytadan yozib ko'ring."; }
  if (xato ? vaqt < 1 : o.dur < OVOZ_KAM) xato = 'Juda qisqa — ovozli xabar saqlanmadi.';
  if (xato) { ovozOl(o); xabarBer(xato); return; }
  o.tolqin = ovozTolqin(o.daraja, o.dur);
  o.jim = o.daraja.every(([, v]) => v < 0.004);
  o.bolak = o.daraja = null;
  o.url = URL.createObjectURL(o.blob);
  o.holat = 'tayyor';
  ovozHolat(o);
  if (o.jim) xabarBer("Ovoz eshitilmadi — mikrofon o'chiq yoki juda past bo'lishi mumkin. Yuborishdan oldin tinglab ko'ring.");
  else if (o.keyin) ovozYubor(o);
  o.keyin = false;
}
async function ovozBekor(o) {
  // o'chirish tugmasi yoki Esc. Uzunrog'i so'ralmasdan o'chmaydi; javob berilguncha yozish davom etadi
  if (o.holat === 'ketyapti' || o.holat === 'tugamoqda') return;
  const s = o.holat === 'yozilmoqda' ? (performance.now() - o.t0) / 1000 : o.dur;
  if (s > OVOZ_SORA && !(await sora("Ovozli xabar o'chirilsinmi?", davom(s) + (o.holat === 'yozilmoqda' ? " yozildi. Javob berguningizcha yozish davom etadi." : " lik yozuv o'chadi, qaytarib bo'lmaydi."),
    [["Yo'q", null], ["O'chirish", 'ha', 'xavfli']]))) return;
  if (o.holat !== 'ketyapti') ovozOl(o);
}
async function ovozYubor(o) {
  if (o.holat === 'yozilmoqda') { o.keyin = true; ovozToxta(o); return; }
  if (o.holat !== 'tayyor') return;
  const j = ovozShu(o) ? S.javobga : (qor[o.peer] || {}).j;
  let kalit = null;
  o.holat = 'ketyapti';
  o.eshit._a.pause();
  ovozHolat(o);
  try {
    kalit = await biriktir(o.bot, o.blob, () => {}, new AbortController().signal);
    const r = await api('/api/yubor_fayl', { bot: o.bot, peer: o.peer, matn: '', javob: j ? j.id : undefined,
      fayllar: [{ kalit, tur: 'voice', nom: 'ovoz.ogg', mime: 'audio/ogg', dur: Math.max(1, Math.round(o.dur)), tolqin: o.tolqin }] });
    if (S.bot === o.bot) S.yub = r.yub;
    if (ovozShu(o)) { S.javobga = null; S.chek = null; javobChiz(); }
    const q = S.bot === o.bot && qor[o.peer];
    if (q && q.j) qorQoy(o.peer, q.t, null, q.e);
    ovozOl(o);
    yubChiz();
  } catch (e) {
    if (kalit) api('/api/biriktir_ochir', { bot: o.bot, kalitlar: [kalit] }).catch(() => {});
    o.holat = 'tayyor';
    ovozHolat(o);
    xabarBer(e.message);
  }
}
function bandAyt() {
  // yuborilmagan ovoz, tayyorlangan dumaloq video yoki saqlanmagan tahrir borligini ilova oynasi biladi: yopilganda va chiqilganda ular jimgina yo'qolmaydi
  const v = ovozlar.size > 0 || dvBand || [...tahrirlar.values()].some(tahrirFarq);
  if (v !== bandEdi && qobiq) qobiq.postMessage({ tur: 'band', qiymat: v });
  bandEdi = v;
}

// ---------------------------------------------------------------- fayllarni kompyuterga yuklab olish
// Fayl brauzer orqali emas, ilovaning o'zi orqali «Bot oynasi» papkasiga, o'z nomi bilan tushadi (yuklash.py). Qancha tushgani faylning o'zida,
// ro'yxat tepasidagi tugmada va u ochadigan «Yuklanmalar» oynachasida ko'rinib turadi; yuklangach — qayerda turgani ham.
const YUK_KORSAT = 60;                            // oynachada ko'rinadigan qatorlar
const YUK_IKON = { photo: 'rasm', video: 'ijro', gif: 'ijro', round: 'doira', voice: 'mikrofon', audio: 'ovoz', sticker: 'stiker' };
const yukYangi = new Set();                       // tugagan-u, hali oynachada ko'rilmagan fayllar (tugmadagi nuqta)
let yukP = null, yukBosh = true, yukN = 0;        // ochiq oynacha; sahifa ochilgach birinchi javob (avval yuklanganlari xabar qilinmaydi); javobning tartib raqami
const yukTop = (id, bot) => S.yuk.find(i => i.id === id && i.bot === (bot || S.bot));
const yukKetadi = i => !!i && (i.hol === 'navbat' || i.hol === 'yuklanmoqda');
const yukBor = i => !!i && i.hol === 'tayyor' && i.bor !== false;
const yukKasr = i => (i.hajm ? Math.min(1, i.olindi / i.hajm) : 0);
const yukPapka = y => String(y || '').split(/[\\/]/).slice(-3, -1).join(' › ');
function yukMatn(i) {
  // yuklanayotgan yoki yuklangan faylning holati — bitta qatorda
  if (i.hol === 'navbat') return 'Navbatda turibdi';
  if (i.hol === 'yuklanmoqda') return !i.olindi ? 'Boshlanmoqda…' : (i.hajm ? Math.floor(yukKasr(i) * 100) + '% · ' + hajmJuft(i.olindi, i.hajm) : hajm(i.olindi)) + (i.tez ? ' · ' + hajm(i.tez) + '/s' : '');
  if (i.hol === 'xato') return i.xato || 'Yuklanmadi.';
  return yukBor(i) ? hajm(i.hajm) + ' · ' + yukPapka(i.yol) : "Joyida yo'q: ko'chirilgan yoki o'chirilgan";
}
async function yukSorov(d) {
  try { yukOl(await api('/api/yukla', d)); return true; } catch (e) { xabarBer(e.message); return false; }
}
const yukAmal = (i, amal) => yukSorov({ bot: i.bot, id: i.id, amal });
const yukQayta = i => yukSorov({ bot: i.bot, id: i.id });
function yukAyt(i, matn) {
  // yuklangan fayl: qayerda turgani aytiladi, shu yerning o'zidan ochsa bo'ladi
  xabarBer([h('b', null, i.nom), h('small', null, matn + yukPapka(i.yol))], 8000, [i.xavfli ? null : ['Ochish', () => yukAmal(i, 'och')], ["Papkada ko'rsatish", () => yukAmal(i, 'papka')]]);
}
function yukOl(j) {
  // hamma botlarning yuklanayotgan va yuklangan fayllari — yangi holati
  if (!j.yuk || j.yuk_n <= yukN) return;          // yo'lda kechikkan eski javob yangisining o'rniga chiqmasin
  const eski = S.yuk, tugadi = [], xatoli = [];
  S.yuk = j.yuk; yukN = j.yuk_n;
  if (!yukBosh) for (const i of j.yuk) {
    const e = eski.find(y => y.bot === i.bot && y.id === i.id);
    if (!yukKetadi(i) && (!e || e.hol !== i.hol || e.vaqt !== i.vaqt)) (i.hol === 'xato' ? xatoli : tugadi).push(i);
  }
  yukBosh = false;
  if (!yukP) {
    [...tugadi, ...xatoli].forEach(i => yukYangi.add(i.bot + ':' + i.id));
    if (xatoli.length) xabarBer('«' + xatoli[0].nom + '» yuklanmadi. ' + (xatoli[0].xato || ''), 9000, [['Qayta urinish', () => yukQayta(xatoli[0])]]);
    else if (tugadi.length === 1) yukAyt(tugadi[0], 'Yuklandi: ');
    else if (tugadi.length) xabarBer(son(tugadi.length) + ' ta fayl yuklandi', 8000, [["Ro'yxatni ochish", yukOch]]);
  }
  yukChiz();
}
function yukChiz() {
  for (const e of document.querySelectorAll('[data-yuk]')) if (e._yuk) e._yuk();
  yukTugma(); yukRoyxat();
}
async function saqlaFayl(x) {
  // xabardagi rasm, video yoki faylni kompyuterga saqlash (menyu, ko'rgich, Ctrl+S)
  const y = yukTop(x.id);
  if (yukBor(y)) { yukAyt(y, 'Allaqachon yuklangan: '); return; }
  if (yukKetadi(y)) { if (!$('.parda')) yukOch(); return; }
  if (!await yukSorov({ bot: S.bot, id: x.id })) return;
  await kut(700);                                 // kichik fayl shu orada tushib bo'ladi: «yuklandi» deyilgan
  const i = yukTop(x.id);
  if (yukKetadi(i) && !yukP) xabarBer([h('b', null, i.nom), h('small', null, 'Yuklanmoqda…')], 4000, $('.parda') ? null : [["Foizini ko'rish", yukOch]]);
}
function halqa() {
  // foiz halqasi: yoyi foizga qarab uzayadi va aylanib turadi — ishlayotgani bir qarashda bilinadi
  const r = 17, c = +(2 * Math.PI * r).toFixed(2);
  const yoy = sv('circle', { class: 'hly', cx: 20, cy: 20, r, 'stroke-dasharray': c, 'stroke-dashoffset': c });
  const e = sv('svg', { class: 'hl', viewBox: '0 0 40 40', 'aria-hidden': 'true' }, sv('circle', { class: 'hlf', cx: 20, cy: 20, r }), yoy);
  e._qoy = k => yoy.setAttribute('stroke-dashoffset', +(c * (1 - Math.max(.08, Math.min(1, k || 0)))).toFixed(2));
  return e;
}
function faylKarta(x, o) {
  // yozishmadagi va «Rasm va fayllar» ustunidagi fayl. Chapdagi belgisi bosilsa yuklanadi, yuklanayotganda — bekor bo'ladi, yuklangach — ochiladi.
  // o: { sinf — ustundagi ko'rinishi, ost — nomi ostidagi qo'shimcha yozuvlar, menyu }
  const i = x.info || {}, bot = S.bot, nom = i.name || 'Fayl', q = o || {}, mumkin = S.holat === 'tayyor' || !!(x.kesh & 2);
  const hl = halqa(), tg = h('button', { type: 'button', class: 'fayli', onclick: () => bos(true) }), mt = h('span', { class: 'faylh' }), am = h('span', { class: 'fayla' });
  const e = h('div', { class: q.sinf || 'fayl', 'data-yuk': '', oncontextmenu: q.menyu, onclick: ev => { if (!ev.target.closest('button') && window.getSelection().isCollapsed) bos(false); } },
    tg, h('div', { class: 'faylm' }, h('b', { title: nom }, nom), mt, am));
  const bos = belgida => {
    const y = yukTop(x.id, bot);
    if (yukKetadi(y)) { if (belgida) yukAmal(y, 'bekor'); }
    else if (yukBor(y)) yukAmal(y, y.xavfli ? 'papka' : 'och');
    else if (mumkin) yukSorov({ bot, id: x.id });
  };
  let sig = null;
  e._yuk = () => {
    const y = yukTop(x.id, bot), ketadi = yukKetadi(y), bor = yukBor(y), xato = !!y && y.hol === 'xato', s = [ketadi, bor, xato, y && y.xavfli].join();
    if (sig !== s) {
      const [ik, t] = ketadi ? ['yop', 'Yuklashni bekor qilish'] : bor ? (y.xavfli ? ['jild', "Papkada ko'rsatish"] : ['fayl', 'Ochish']) : xato ? ['yangila', 'Qayta urinish'] : ['yukla', mumkin ? 'Yuklab olish' : 'Bot ulanmagan'];
      sig = s;
      e.classList.toggle('ketadi', ketadi); e.classList.toggle('bor', bor); e.classList.toggle('xato', xato);
      tg.replaceChildren(...(ketadi ? [hl] : []), ikon(ik, ketadi ? 16 : 20));
      tg.title = t; tg.setAttribute('aria-label', t + ': ' + nom); tg.disabled = !(ketadi || bor || mumkin);
      am.replaceChildren(...(bor ? [y.xavfli ? null : h('button', { type: 'button', onclick: () => yukAmal(yukTop(x.id, bot), 'och') }, 'Ochish'), h('button', { type: 'button', onclick: () => yukAmal(yukTop(x.id, bot), 'papka') }, "Papkada ko'rsatish")].filter(Boolean) : []));
    }
    if (ketadi) hl._qoy(yukKasr(y));
    const t = ketadi || xato ? yukMatn(y) : [hajm(bor ? y.hajm : i.size), ...(q.ost || [bor ? 'yuklangan' : mumkin ? 'yuklab olish' : null])].filter(Boolean).join(' · ');
    if (mt.textContent !== t) mt.textContent = t;
  };
  e._yuk();
  return e;
}
function yukTugma() {
  // ro'yxat tepasidagi tugma: birinchi fayl yuklangandan keyin paydo bo'ladi, ketayotganda atrofida umumiy foizi aylanib turadi
  const e = $('#yukt');
  if (!e) return;
  const k = S.yuk.filter(yukKetadi), jami = k.reduce((n, i) => n + i.hajm, 0), kasr = jami ? k.reduce((n, i) => n + Math.min(i.olindi, i.hajm), 0) / jami : 0;
  e.hidden = !S.yuk.length && !yukP;
  e.classList.toggle('ketadi', !!k.length);
  e.classList.toggle('yangi', !k.length && !!yukYangi.size);
  e.classList.toggle('yoniq', !!yukP);
  e.setAttribute('aria-expanded', String(!!yukP));
  e.title = (k.length ? 'Yuklanmoqda: ' + son(k.length) + ' ta fayl, ' + Math.floor(kasr * 100) + '%' : 'Yuklanmalar') + ' (Ctrl+J)';
  if (k.length) e._hl._qoy(kasr);
}
function yukYop(qaytar) {
  if (!yukP) return;
  const f = yukP.contains(document.activeElement);
  yukP.remove(); yukP = null;
  yukTugma();
  if (f && qaytar && $('#yukt') && !$('#yukt').hidden) $('#yukt').focus({ preventScroll: true });
}
function yukOch() {
  // «Yuklanmalar» oynachasi: qaysi fayl qancha tushdi, qaysi papkada, ochish va bekor qilish
  if (yukP) { yukYop(true); return; }
  const ild = $('#ilova');
  if (!ild || !$('#botbosh')) return;
  kmYop();
  const r = h('div', { class: 'yukr' }), tz = h('button', { type: 'button', class: 'tugma kichik', onclick: () => yukSorov({ bot: S.bot, amal: 'tozala' }) }, "Ro'yxatni tozalash");
  yukP = h('section', { class: 'yukp', id: 'yukp', role: 'dialog', 'aria-label': 'Yuklanmalar', tabIndex: -1 },
    h('header', null, h('b', null, 'Yuklanmalar'), tz, h('button', { type: 'button', class: 'ikon', title: 'Yopish (Esc)', onclick: () => yukYop(true) }, ikon('yop', 18))), r,
    h('footer', null, h('span', null, 'Fayllar shu papkaga tushadi:', h('b', { title: S.papka || '' }, S.papka || '…')),
      h('button', { type: 'button', class: 'tugma kichik', onclick: () => yukSorov({ bot: S.bot, amal: 'joy' }) }, 'Papkani ochish')));
  Object.assign(yukP, { _r: r, _tz: tz, _el: new Map() });
  ild.append(yukP);
  yukYangi.clear();
  document.querySelectorAll('.xabarcha.amalli').forEach(e => e.remove());        // «yuklandi» xabarnomasidagi gap shu yerning o'zida yozilgan
  yukTugma(); yukRoyxat();
  yukP.focus({ preventScroll: true });
}
function yukRoyxat() {
  if (!yukP) return;
  const p = yukP, el = new Map(), els = [], fk = p._r.contains(document.activeElement) ? document.activeElement.closest('.yukel') : null;
  for (const i of S.yuk.slice(0, YUK_KORSAT)) {
    const k = i.bot + ':' + i.id, sig = [yukKetadi(i), i.hol, i.nom, i.bor, i.xato, i.yol, S.botlar.length].join('|');
    let e = p._el.get(k);
    if (!e || e._sig !== sig) { const yangi = yukQator(i); yangi._sig = sig; if (e && e === fk) yangi._fokus = true; e = yangi; }
    e._qoy(i);
    el.set(k, e); els.push(e);
  }
  p._el = el;
  if (!els.length) els.push(p._yoq || (p._yoq = h('p', { class: 'yukyoq' }, "Hozircha yo'q. Yozishmadagi fayl bosilsa, qancha tushgani shu yerda ko'rinadi.")));
  uygunla(p._r, els);
  p._tz.hidden = !S.yuk.some(i => !yukKetadi(i));
  const f = els.find(e => e._fokus);
  if (f) { f._fokus = false; const b = f.querySelector('button'); if (b) b.focus({ preventScroll: true }); }
}
function yukQator(i) {
  const ketadi = yukKetadi(i), bor = yukBor(i), xato = i.hol === 'xato', b = S.botlar.find(x => x.id === i.bot), mn = (b && b.men) || {};
  const mt = h('span', { class: 'yukh' }), c = ketadi ? h('i') : null, tg = (ik, t, fn) => h('button', { type: 'button', class: 'ikon', title: t, onclick: fn }, ikon(ik, 17));
  const och = () => { if (bor) yukAmal(i, i.xavfli ? 'papka' : 'och'); };
  const e = h('div', { class: 'yukel' + (xato ? ' xato' : bor ? ' bor' : ''), title: bor ? i.yol : null,
    onclick: ev => { if (!ev.target.closest('button')) och(); },
    oncontextmenu: ev => { ev.preventDefault(); kmenyu(ev, [bor && !i.xavfli ? { ik: 'fayl', t: 'Ochish', fn: och } : null, bor ? { ik: 'jild', t: "Papkada ko'rsatish", fn: () => yukAmal(i, 'papka') } : null,
      b && i.peer ? { ik: 'izoh', t: "Suhbatda ko'rsatish", fn: () => { yukYop(); if (S.bot !== i.bot) botTanla(i.bot); suhbatOch(i.peer, i.id); } } : null,
      { ik: 'yop', t: ketadi ? 'Yuklashni bekor qilish' : "Ro'yxatdan olib tashlash", fn: () => yukAmal(i, ketadi ? 'bekor' : 'olib') }]); } },
    h('span', { class: 'mfi' }, ikon(YUK_IKON[i.tur] || 'fayl', 20)),
    h('div', { class: 'yukm' }, h('b', { title: i.nom }, i.nom), mt, c ? h('div', { class: 'yukc' }, c) : null),
    ketadi ? null : bor ? tg('jild', "Papkada ko'rsatish", () => yukAmal(i, 'papka')) : tg('yangila', 'Qayta yuklash', () => yukQayta(i)),
    tg('yop', ketadi ? 'Bekor qilish' : "Ro'yxatdan olib tashlash (faylning o'zi qoladi)", () => yukAmal(i, ketadi ? 'bekor' : 'olib')));
  e._qoy = y => {
    const t = yukMatn(y) + (S.botlar.length > 1 && mn.username ? ' · @' + mn.username : '');
    if (mt.textContent !== t) mt.textContent = t;
    if (c) c.style.width = yukKasr(y) * 100 + '%';
  };
  return e;
}
document.addEventListener('pointerdown', e => { if (yukP && !e.target.closest('#yukp, #yukt, .kmq, .xabarcha')) yukYop(); });
function olinish(id) {
  // katta rasm yoki video ochilayotganda: qanchasi kelgani. Keshdagi fayl darrov ochiladi — shuning uchun ozroq kutib chiqadi
  const bot = S.bot, hl = halqa(), mt = h('span'), e = h('div', { class: 'olinish', role: 'status', hidden: true }, hl, mt);
  let tirik = true;
  hl._qoy(0);
  (async () => {
    await kut(300);
    while (tirik && e.isConnected) {
      e.hidden = false;
      try {
        const r = await api(`/api/fayl_hol?bot=${bot}&id=${id}`), k = r.hajm ? r.olindi / r.hajm : 0;
        if (r.olindi) { hl._qoy(k); mt.textContent = Math.floor(k * 100) + '% · ' + hajmJuft(r.olindi, r.hajm) + (r.tez ? ' · ' + hajm(r.tez) + '/s' : ''); }
      } catch (er) { /* keyingisida */ }
      await kut(350);
    }
  })();
  e._tugadi = () => { tirik = false; e.remove(); };
  return e;
}

// ---------------------------------------------------------------- suhbatdagi rasm va fayllar
// O'ngdagi ustun (tor oynada — suhbat ustida): rasm va video, fayl, ovoz, havolalar. Ro'yxat shu kompyuterdagi bazadan olinadi, Telegram'dan esa
// faqat ko'rinib turgan rasmlarning kichik nusxasi so'raladi: eski xabarni o'qish chegarasi botning o'zi bilan umumiy.
const MEDIA = [['rasm', 'Rasm', "Bu suhbatda rasm va video yo'q."], ['fayl', 'Fayl', "Bu suhbatda fayl yo'q."], ['ovoz', 'Ovoz', "Bu suhbatda ovozli xabar va audio yo'q."], ['havola', 'Havola', "Bu suhbatda havola yo'q."]];
const MEDIA_SONI = 45;
let md = null;                                    // ochiq ro'yxat
const mdUstida = () => !!md && getComputedStyle(md.q).position === 'absolute';       // tor oyna: suhbatni yopib turibdi

function mediaAlm() {
  if (md) { mediaYop(); return; }
  if (S.peer == null) return;
  const ich = h('div', { class: 'mich', onscroll: () => { if (ich.scrollHeight - ich.scrollTop - ich.clientHeight < 500) mediaYukla(true); } });
  const o = md = { bot: null, peer: null, tur: 'rasm', r: [], yana: false, sanoq: null, tok: 0, yuk: false, tayyor: false, xato: null, el: new Map(), ich, tab: h('div', { class: 'bolimlar mtab', role: 'group', 'aria-label': "Bo'limlar" }) };
  o.q = h('aside', { class: 'media', id: 'media', 'aria-label': 'Rasm va fayllar' },
    h('div', { class: 'mbosh' }, h('b', null, 'Rasm va fayllar'), h('button', { type: 'button', class: 'ikon', title: 'Yopish (Esc)', onclick: () => mediaYop() }, ikon('yop', 18))), o.tab, ich);
  // rasmi so'raladigan kataklar: ro'yxatda biroz (0,15 s) ko'rinib turgani navbatga qo'yiladi, surib o'tib ketilgani navbatdan olinadi
  o.navbat = new Set(); o.olinmoqda = 0;
  o.kuzat = new IntersectionObserver(yoz => yoz.forEach(({ target: e, isIntersecting: ha }) => {
    mediaTashla(o, e);
    if (ha) e._t = setTimeout(() => { o.navbat.add(e); mediaNavbat(o); }, 150);
  }), { root: ich, rootMargin: '120px' });
  $('#ilova').append(o.q);
  $('#ilova').classList.add('uch');
  mediaTugma();
  mediaYukla();
}
function mediaTashla(o, e) { clearTimeout(e._t); o.navbat.delete(e); }
function mediaNavbat(o) {
  // rasmlar uchtadan olinadi: Telegram'ga ortiqcha so'rov ketmasin, brauzerning qolgan ulanishlari xabar yozish va yuborishga bo'sh tursin
  while (md === o && o.olinmoqda < 3 && o.navbat.size) {
    const e = o.navbat.values().next().value, tugadi = () => { o.olinmoqda--; mediaNavbat(o); };
    o.navbat.delete(e); o.kuzat.unobserve(e); o.olinmoqda++;
    e.prepend(h('img', { alt: '', src: e._src, onload: tugadi, onerror: ev => { ev.target.remove(); tugadi(); } }));
  }
}
function mediaYop() {
  const o = md;
  if (!o) return;
  const fokus = o.q.contains(document.activeElement);
  md = null;
  o.kuzat.disconnect();
  for (const e of o.el.values()) mediaTashla(o, e);
  o.q.remove();
  $('#ilova').classList.remove('uch');
  mediaTugma();
  if (fokus && $('#matn')) $('#matn').focus();
}
function mediaTugma() { const e = $('#mediat'); if (e) { e.classList.toggle('yoniq', !!md); e.setAttribute('aria-pressed', String(!!md)); } }
async function mediaYukla(qosh) {
  // qosh — pastga surilganda eskirog'i; aks holda boshidan: suhbat almashdi, bo'lim tanlandi yoki yangi xabar keldi
  const o = md;
  if (!o) return;
  if (S.peer == null) { mediaYop(); return; }
  if (qosh && (o.yuk || !o.yana)) return;
  const { bot, peer } = S, yangi = o.bot !== bot || o.peer !== peer, tok = ++o.tok;
  if (yangi) { Object.assign(o, { bot, peer, r: [], yana: false, sanoq: null, tayyor: false }); o.ich.scrollTop = 0; }
  o.yuk = true; o.xato = null;
  if (qosh) o.tayyor = false;
  mediaChiz();
  try {
    const n = qosh ? MEDIA_SONI : Math.min(300, Math.max(MEDIA_SONI, o.r.length));
    const d = await api(`/api/media?bot=${bot}&peer=${peer}&tur=${o.tur}&limit=${n}` + (qosh ? '&oldin=' + o.r[o.r.length - 1].id : ''));
    if (md !== o || tok !== o.tok) return;
    Object.assign(o, { r: qosh ? o.r.concat(d.xabarlar) : d.xabarlar, yana: d.yana, sanoq: d.sanoq, yuk: false, tayyor: true });
    const bor = MEDIA.find(([k]) => d.sanoq[k]);
    if (yangi && bor && !d.sanoq[o.tur]) { mediaBolim(bor[0]); return; }          // ochilganda bo'sh bo'lim emas, narsasi bori ko'rinadi
  } catch (e) {
    if (md !== o || tok !== o.tok) return;
    o.yuk = false; o.tayyor = true; o.xato = e.message;
  }
  mediaChiz();
}
function mediaBolim(tur) {
  Object.assign(md, { tur, r: [], yana: false, tayyor: false });
  md.ich.scrollTop = 0;
  mediaYukla();
}
function mediaChiz() {
  const o = md, jonli = S.holat === 'tayyor', els = [], el = new Map();
  if (!o || S.peer == null) return;
  const s = o.sanoq || {}, egasi = ism(S.suhbat || S.qator.find(q => q.peer === S.peer) || { peer: S.peer });
  o.jonli = jonli;
  const sig = JSON.stringify([s, o.tur]);
  if (o.tab._sig !== sig) {
    const f = o.tab.contains(document.activeElement);
    o.tab._sig = sig;
    o.tab.replaceChildren(...MEDIA.map(([k, nom]) => h('button', { type: 'button', class: o.tur === k ? 'joriy' : null, 'aria-pressed': String(o.tur === k), onclick: () => { if (md === o && o.tur !== k) mediaBolim(k); } },
      h('span', { class: 'bln' }, nom), s[k] ? h('span', { class: 'bls och' }, ixcham(s[k])) : null)));
    if (f) o.tab.querySelector('.joriy').focus();
  }
  o.ich.classList.toggle('kataklar', o.tur === 'rasm');
  const qoy = (k, sg, qur) => { let e = o.el.get(k); if (!e || e._sig !== sg) { if (e) { mediaTashla(o, e); o.kuzat.unobserve(e); } e = qur(); e._sig = sg; } el.set(k, e); els.push(e); };
  let oy = null;
  for (const x of o.r) {
    const d = new Date(x.date * 1000), nom = OYLAR[d.getMonth()] + ' ' + d.getFullYear();
    if (nom !== oy) { oy = nom; qoy(nom, '', () => h('div', { class: 'moy' }, nom[0].toUpperCase() + nom.slice(1))); }
    qoy(x.id, o.tur + jonli + egasi + JSON.stringify(x), () => mediaQator(x, o.tur, ochiladi(x), x.out ? 'Bot' : x.kim || egasi));
  }
  for (const [k, e] of o.el) if (!el.has(k)) { mediaTashla(o, e); o.kuzat.unobserve(e); }
  o.el = el;
  if (o.xato || !o.r.length || !o.tayyor) els.push(o.bosh || (o.bosh = h('div', { class: 'royxatbosh' })));
  if (o.bosh) o.bosh.textContent = o.xato || (!o.tayyor ? 'Yuklanmoqda…' : MEDIA.find(([k]) => k === o.tur)[2]);
  uygunla(o.ich, els);
}
function mediaQator(x, tur, jonli, kim) {
  const i = x.info || {}, menyu = e => { e.preventDefault(); mediaMenyu(e, x); };
  const osti = (...q) => h('span', null, [...q, kim, toliqSana(x.date)].filter(Boolean).join(' · '));
  if (tur === 'rasm') {
    const v = x.kind !== 'photo';
    const b = h('button', { type: 'button', class: 'mk', title: kim + ' · ' + toliqSana(x.date) + (x.text ? '\n' + x.text.slice(0, 200) : ''), disabled: !jonli, onclick: () => korOch(x.id, md), oncontextmenu: menyu },
      ikon(v ? 'ijro' : 'rasm', 24), v ? h('span', { class: 'mkd' }, x.kind === 'gif' ? 'GIF' : i.dur ? davom(i.dur) : TUR[x.kind]) : null);
    if (v ? i.thumb && (S.holat === 'tayyor' || x.kesh & 1) : jonli) { b._src = faylUrl(x, true); md.kuzat.observe(b); }
    return b;
  }
  if (tur === 'fayl') return faylKarta(x, { sinf: 'mq mf', ost: [kim, toliqSana(x.date)], menyu });
  if (tur === 'ovoz') {
    const nom = [i.performer, i.title].filter(Boolean).join(' — ') || i.name || TUR[x.kind];
    if (!jonli) return h('div', { class: 'mq ma', oncontextmenu: menyu }, h('div', { class: 'mm' }, h('b', { title: nom }, nom), osti(i.dur ? davom(i.dur) : '')));
    return h('div', { class: 'mq ma', oncontextmenu: menyu }, pleyer(faylUrl(x), { id: x.id, dur: i.dur, nom, izoh: [kim, toliqSana(x.date).replace(/\.\d{4}/, '')].filter(Boolean).join(' · '), tur: TUR[x.kind] }));       // yili — oy sarlavhasida
  }
  const r = mediaHavola(x), t = (x.text || '').replace(/\s+/g, ' ').trim();
  return h('div', { class: 'mq mh', oncontextmenu: menyu }, h('div', { class: 'mm' }, r.map(u => havolaEl(u, qisqaHavola(u), u)),
    r.length === 1 && t.replace(/\/$/, '') === r[0].replace(/\/$/, '') ? null : h('span', { class: 'mht' }, t.slice(0, 200)), osti()));
}
function qisqaHavola(u) {
  const t = u.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '');
  try { return decodeURI(t); } catch (e) { return t; }
}
function mediaHavola(x) {
  // xabardagi havolalar (suhbatda ko'rinadigani bilan bir xil), takrorsiz; @nomlar kirmaydi
  return [...new Set([...matnQur(x.text || '', (x.ent || []).filter(e => e[0] !== 'm')).querySelectorAll('a')].map(a => a.href))].slice(0, 5);
}
function mediaMenyu(e, x) {
  const jonli = S.holat === 'tayyor', hv = md && md.tur === 'havola' ? mediaHavola(x) : [];
  kmenyu(e, [{ ik: 'izoh', t: "Suhbatda ko'rsatish", fn: () => { if (mdUstida()) mediaYop(); xabargaOt(x.id); } },
    uzatsa(x) ? { ik: 'uzat', t: 'Uzatish…', fn: () => uzatOch(x) } : null,
    ...hv.map((u, n) => ({ ik: 'nusxa', t: hv.length > 1 ? n + 1 + '-havoladan nusxa olish' : 'Havoladan nusxa olish', fn: () => nusxa(u) })),
    x.kind === 'photo' && ochiladi(x) ? { ik: 'nusxa', t: 'Rasmdan nusxa olish', fn: () => rasmNusxa(x) } : null,
    x.kind && !hv.length && ochiladi(x) ? { ik: 'yukla', t: x.kind === 'photo' ? 'Rasmni saqlash' : 'Faylni saqlash', fn: () => saqlaFayl(x) } : null,
    '-', x.out && jonli ? { ik: 'chelak', t: "O'chirish", xavfli: true, fn: () => xabarOchir(x) } : null]);
}

// ---------------------------------------------------------------- qoralamalar (tugallanmagan javoblar shu kompyuterda saqlanadi)
function qorYukla() {
  qor = {};
  try { const q = JSON.parse(localStorage.getItem('qoralama:' + S.bot) || '{}'); if (q && typeof q === 'object') qor = q; } catch (e) { /* buzilgan yozuv */ }
}
function qorSaqla() {
  if (qorT == null) return;
  clearTimeout(qorT); qorT = null;
  try {
    const r = Object.entries(qor).sort((a, b) => b[1].v - a[1].v).slice(0, 200);
    if (r.length) localStorage.setItem('qoralama:' + S.bot, JSON.stringify(Object.fromEntries(r)));
    else localStorage.removeItem('qoralama:' + S.bot);
  } catch (e) { /* joy qolmagan — qoralama faqat xotirada turadi */ }
}
function qorQoy(peer, matn, javob, bezak) {
  if (matn.trim() || javob) qor[peer] = { t: matn, e: bezak && bezak.length ? bezak : undefined, j: javob || null, v: Date.now() }; else delete qor[peer];
  clearTimeout(qorT);
  qorT = setTimeout(qorSaqla, 400);
}

// ---------------------------------------------------------------- o'ng tugma menyusi
function kmYop(qaytar) {
  if (!km) return;
  const k = km;
  km = null;
  k.q.remove();
  if (qaytar && k.qayt && k.qayt.isConnected) k.qayt.focus({ preventScroll: true });
}
function kmJoy(m, x, y, chapga, tepa) {
  // menyu ekrandan chiqib ketmaydi: o'ngda joy bo'lmasa chapga ochiladi; tugma ostida joy bo'lmasa — uning ustiga
  // (tepa — tugmaning tepa cheti): yozish maydonidagi «+» menyusi yozilayotgan matnni to'smaydi
  const w = m.offsetWidth, b = m.offsetHeight, H = window.innerHeight;
  if (x + w > window.innerWidth - 6) x = Math.max(6, chapga - w);
  if (y + b > H - 6) y = tepa != null && tepa - b >= 6 ? tepa - b : Math.max(6, H - 6 - b);
  m.style.left = Math.round(x) + 'px';
  m.style.top = Math.round(y) + 'px';
}
function kmQur(bandlar, ota) {
  // band: { ik, t, fn | ich: [bandlar], belgi: ha/yo'q, xavfli, kl: o'ngdagi xira yozuv (klaviatura tugmasi) } yoki '-' (ajratgich); bo'sh qiymatlar tashlab ketiladi
  const m = h('div', { class: 'km', role: 'menu', tabIndex: -1 });
  let ichki = null, ichT = null;
  const ikonli = bandlar.some(x => x && x.ik);
  m._ichYop = () => {
    clearTimeout(ichT);
    if (!ichki) return;
    ichki._ota.classList.remove('ochiq'); ichki._ota.setAttribute('aria-expanded', 'false');
    ichki.remove(); ichki = null;
  };
  const ichOch = (b, x, fokus) => {
    clearTimeout(ichT);
    if (!km) return;
    if (!ichki || ichki._ota !== b) {
      m._ichYop();
      ichki = kmQur(x.ich, b); ichki._ota = b; ichki._yop = m._ichYop;
      b.classList.add('ochiq'); b.setAttribute('aria-expanded', 'true');
      km.q.append(ichki);
      const r = b.getBoundingClientRect();
      kmJoy(ichki, r.right - 2, r.top - 7, r.left + 2);
    }
    if (fokus) { const b1 = ichki.querySelector('button'); if (b1) b1.focus(); }
  };
  for (const x of bandlar) {
    if (!x) continue;
    if (x === '-') { if (m.lastChild && m.lastChild.tagName !== 'HR') m.append(h('hr')); continue; }
    const b = h('button', { type: 'button', role: x.belgi == null ? 'menuitem' : 'menuitemcheckbox', class: x.xavfli ? 'xavfli' : null, tabIndex: -1,
      'aria-checked': x.belgi == null ? null : String(!!x.belgi), 'aria-haspopup': x.ich ? 'menu' : null, 'aria-expanded': x.ich ? 'false' : null,
      onclick: () => { if (x.ich) { ichOch(b, x, true); return; } kmYop(true); x.fn(); },
      onpointerenter: () => { clearTimeout(ichT); ichT = setTimeout(() => (x.ich ? ichOch(b, x, false) : m._ichYop()), 130); } },
      ikonli ? h('span', { class: 'kmi' }, x.ik ? ikon(x.ik, 17) : null) : null, h('span', { class: 'kmt' }, x.t),
      x.kl ? h('small', null, x.kl) : null, x.belgi ? ikon('belgi', 15) : null, x.ich ? ikon('ong', 13) : null);
    b._band = x;
    m.append(b);
  }
  if (m.lastChild && m.lastChild.tagName === 'HR') m.lastChild.remove();
  m.addEventListener('keydown', e => {
    const t = [...m.children].filter(b => b.tagName === 'BUTTON'), i = t.indexOf(document.activeElement), n = t.length;
    if (e.key === 'ArrowDown') t[(i + 1) % n].focus();
    else if (e.key === 'ArrowUp') t[i <= 0 ? n - 1 : i - 1].focus();
    else if (e.key === 'Home') t[0].focus();
    else if (e.key === 'End') t[n - 1].focus();
    else if (e.key === 'ArrowRight' && i >= 0 && t[i]._band.ich) ichOch(t[i], t[i]._band, true);
    else if ((e.key === 'ArrowLeft' || e.key === 'Escape') && ota) { ota.focus(); m._yop(); }
    else if (e.key === 'Escape' || e.key === 'Tab') kmYop(true);
    else if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;        // Enter va bo'sh joy — tugmaning o'zida ishlaydi
    e.preventDefault(); e.stopPropagation();
  });
  return m;
}
function kmParda(m) {
  // menyu yoki taqvim shaffof parda ustida turadi: boshqa joy bosilsa u yopiladi, xolos
  kmYop();
  const q = h('div', { class: 'kmq', onclick: e => { if (e.target === q) kmYop(true); }, onwheel: e => { if (e.target === q) kmYop(true); },
    oncontextmenu: e => {
      // menyu ochiq turganda boshqa joyda o'ng tugma bosilsa — o'sha joyning menyusi ochiladi
      e.preventDefault();
      if (e.target !== q) return;
      kmYop();
      const el = document.elementFromPoint(e.clientX, e.clientY);
      if (el) el.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: e.clientX, clientY: e.clientY, button: 2 }));
    } });
  km = { q, qayt: document.activeElement };
  document.body.append(q);
  q.append(m);
}
function kmenyu(joy, bandlar, ongda) {
  // joy — hodisa (sichqoncha turgan joyda ochiladi) yoki tugma (uning yonida; ongda — o'ng chetlari bir chiziqda)
  const m = kmQur(bandlar);
  if (!m.firstChild) { kmYop(); return; }
  kmParda(m);
  if (joy.nodeType) { const r = joy.getBoundingClientRect(); kmJoy(m, ongda ? Math.max(6, r.right - m.offsetWidth) : r.left, r.bottom + 4, r.right, r.top - 4); }
  else kmJoy(m, joy.clientX, joy.clientY, joy.clientX);
  if (!joy.nodeType && joy.button !== 2) m.querySelector('button').focus();      // klaviaturadan (Shift+F10) ochilgan
  else m.focus({ preventScroll: true });
}

// ---------------------------------------------------------------- suhbatlar ustidagi amallar
async function belgiYoz(amal, peers, qiymat, tur) {
  // belgilar faqat shu ilovada saqlanadi: Telegram'ga hech narsa yuborilmaydi
  try {
    await api('/api/belgi', { bot: S.bot, amal, peers, qiymat, tur });
    await royxatYukla(false);
    if (S.peer != null && (!peers || peers.includes(S.peer))) await suhbatYangila();
    if (pr) profilYangila();
    return true;
  } catch (e) { xabarBer(e.message); return false; }
}
async function jildAmal(d) {
  try {
    await api('/api/jild', Object.assign({ bot: S.bot }, d));
    await royxatYukla(false);
    await suhbatYangila();
    if (pr) profilYangila();
    return true;
  } catch (e) { xabarBer(e.message); return false; }
}
async function jildYarat(peers) {
  const nom = await soraMatn('Yangi jild', { izoh: peers.length ? null : "Jild ochilgach, unga suhbatlarni o'ng tugma menyusidagi «Jildga qo'shish» orqali solasiz.",
    namuna: 'Masalan: Mijozlar', tugma: 'Yaratish' });
  if (nom) await jildAmal({ amal: 'yoz', nom, peers });
}
async function izohYoz(r) {
  const s = S.suhbat && S.suhbat.peer === r.peer ? S.suhbat : r;
  const t = await soraMatn('Izoh: ' + ism(s), { uzun: true, qiymat: s.izoh, boshMumkin: true, namuna: "O'zingiz uchun eslatma",
    izoh: "Izoh faqat shu ilovada ko'rinadi, suhbatdoshga yuborilmaydi. Qidiruvda ham topiladi." });
  if (t != null) belgiYoz('izoh', [r.peer], t);
}
function suhbatBandlar(rr, sarlavhada) {
  // bitta yoki bir nechta suhbat uchun menyu bandlari
  const peers = rr.map(r => r.peer), bir = rr.length === 1 ? rr[0] : null, hamma = f => rr.every(f);
  const yoz = (amal, q) => () => { tanlovYop(); belgiYoz(amal, peers, q); };
  const qad = hamma(r => r.qadalgan), arx = hamma(r => r.arxiv), jim = hamma(r => r.jim);
  return [
    rr.some(r => r.oq || r.belgi) ? { ik: 'belgi', t: "O'qilgan deb belgilash", fn: yoz('oqildi') }
      : { ik: 'nuqta', t: "O'qilmagan deb belgilash", fn: yoz('oqilmadi') },
    rr.some(r => r.jv) ? { ik: 'soat', t: 'Javob kerak emas', fn: yoz('javob_kerakmas') } : null,
    rr.some(r => r.kz) ? { ik: 'koz', t: "Kuzatuvda ko'rilgan qilish", fn: yoz('kuzat_korildi') } : null,
    { ik: 'qada', t: qad ? 'Qadashni bekor qilish' : 'Qadash', fn: yoz(qad ? 'yech' : 'qada') },
    { ik: 'arxiv', t: arx ? 'Arxivdan chiqarish' : 'Arxivlash', fn: yoz(arx ? 'arxivdan' : 'arxiv') },
    jim ? { ik: 'ovoz', t: 'Ovozini yoqish', fn: yoz('ovozsiz', 0) }
      : { ik: 'jim', t: 'Ovozsiz qilish', ich: JIMLIK.map(([s, nom]) => ({ t: nom, fn: () => yoz('ovozsiz', s ? Math.floor(Date.now() / 1000) + s : 1)() })) },
    { ik: 'jild', t: "Jildga qo'shish", ich: [
      ...((S.sanoq && S.sanoq.jildlar) || []).map(j => {
        const ichida = hamma(r => (r.jildlar || []).includes(j.id));
        return { t: j.nom, belgi: ichida, fn: () => { tanlovYop(); jildAmal({ amal: 'azo', id: j.id, peers, ichida: !ichida }); } };
      }), '-', { ik: 'qosh', t: 'Yangi jild…', fn: () => { tanlovYop(); jildYarat(peers); } }] },
    sarlavhada ? null : { ik: 'tanla', t: S.tanlov ? 'Tanlovni bekor qilish' : 'Tanlash', fn: () => (S.tanlov ? tanlovYop() : tanlovAlmash(rr[0])) },
    bir && '-',
    bir && !pr && { ik: 'odam', t: 'Profili', fn: () => profilOch(bir) },
    bir && { ik: 'izoh', t: bir.izoh ? "Izohni o'zgartirish…" : 'Izoh yozish…', fn: () => izohYoz(bir) },
    bir && bir.username && { ik: 'nusxa', t: '@' + bir.username + ' dan nusxa olish', fn: () => nusxa('@' + bir.username) },
    bir && { ik: 'nusxa', t: 'ID raqamidan nusxa olish', fn: () => nusxa(String(bir.peer)) }];
}
async function hammasiOqildi(tur) {
  const s = S.sanoq || {}, j = (s.jildlar || []).find(x => 'jild:' + x.id === tur);
  const n = tur === 'arxiv' ? s.arxiv_oq : j ? j.oq : s.oqilmagan;
  if (!n) return;
  const v = await sora("Hammasini o'qilgan qilish", (j ? '«' + j.nom + '» jildidagi ' : tur === 'arxiv' ? 'Arxivdagi ' : '') + son(n) + " ta suhbatdagi o'qilmagan belgisi olib tashlanadi. "
    + "Xabarlarning o'zi joyida qoladi.", [['Bekor qilish', null], ["O'qilgan qilish", 'ha', 'asosiy']]);
  if (v) belgiYoz('oqildi', null, undefined, tur);
}
async function javobKerakmasHamma() {
  const n = (S.sanoq || {}).javobsiz;
  if (!n) return;
  const v = await sora('Hammasiga javob kerak emas', son(n) + " ta suhbat «Javobsiz» bo'limidan olinadi. Odam yana yozsa-yu, bot javob bermasa, suhbat bo'limga qaytadi. "
    + "Yozishmalarning o'zi joyida qoladi.", [['Bekor qilish', null], ['Javob kerak emas', 'ha', 'asosiy']]);
  if (v) belgiYoz('javob_kerakmas', null);
}
async function bsozYoz(kalit, qiymat) {
  // botning shu ilovadagi sozlamasi (Telegram'ga yuborilmaydi)
  try {
    const d = await api('/api/sozlama', { bot: S.bot, kalit, qiymat });
    S.bsoz = d.soz;
    sozChiz();
    await royxatYukla(false);
    if (S.peer != null) await suhbatYangila();
    return true;
  } catch (e) { xabarBer(e.message); sozChiz(); return false; }
}
async function kuzatOch() {
  // kuzatuv so'zlari: xabarda shulardan biri uchrasa suhbat «Kuzatuv» bo'limiga tushadi
  let matn = ((S.bsoz || {}).kuzat || []).join('\n');
  for (;;) {
    const t = await soraMatn("Kuzatuv so'zlari", { uzun: true, qiymat: matn, boshMumkin: true, maks: 1500, namuna: "to'lov\nadmin\npul qaytar",
      izoh: "Har qatorga bitta so'z yoki ibora. Odam yozgan xabarda shulardan biri uchrasa, suhbat «Kuzatuv» bo'limiga tushadi. "
        + "Katta-kichik harf va o', g' dagi belgi farq qilmaydi; so'zning boshi mos kelsa bas: «to'lov» — «to'lovni» ham." });
    if (t == null) return;
    matn = t;
    const soz = t.split(/[\n,;]+/).map(x => x.trim()).filter(Boolean);
    if (await bsozYoz('kuzat', soz)) {
      xabarBer(soz.length ? "Saqlandi: " + son(S.bsoz.kuzat.length) + " ta so'z" : "Kuzatuv so'zlari olib tashlandi", 2200);
      if (!soz.length && S.tur === 'kuzatuv') bolimTanla('hammasi');
      return;
    }
  }
}
function bolimTanla(tur) {
  S.tur = tur; S.qator = [];
  tanlovYop(); bolimChiz();
  royxatYukla(false);
  $('#royxat').scrollTop = 0;
}
function bolimBandlar(tur, j) {
  const s = S.sanoq || {}, oq = tur === 'javobsiz' || tur === 'kuzatuv' ? 0 : tur === 'arxiv' ? s.arxiv_oq : j ? j.oq : s.oqilmagan;
  return [oq ? { ik: 'belgi', t: "Hammasini o'qilgan qilish", fn: () => hammasiOqildi(tur) } : null,
    tur === 'javobsiz' && s.javobsiz ? { ik: 'belgi', t: 'Hammasiga javob kerak emas', fn: javobKerakmasHamma } : null,
    tur === 'kuzatuv' && s.kuzatuv ? { ik: 'belgi', t: "Hammasini ko'rilgan qilish", fn: () => belgiYoz('kuzat_korildi', null) } : null,
    j && { ik: 'izoh', t: "Jild nomini o'zgartirish…", fn: async () => {
      const nom = await soraMatn('Jild nomi', { qiymat: j.nom });
      if (nom && nom !== j.nom) jildAmal({ amal: 'yoz', id: j.id, nom });
    } },
    j && { ik: 'yop', t: "Jildni o'chirish", xavfli: true, fn: async () => {
      const v = await sora("«" + j.nom + "» jildini o'chirish", "Faqat jildning o'zi o'chadi, ichidagi suhbatlar va yozishmalar joyida qoladi.",
        [['Bekor qilish', null], ["Jildni o'chirish", 'ha', 'xavfli']]);
      if (v) jildAmal({ amal: 'ochir', id: j.id });
    } }, j && '-', { ik: 'qosh', t: 'Yangi jild…', fn: () => jildYarat([]) }, { ik: 'koz', t: "Kuzatuv so'zlari…", fn: kuzatOch }];
}
function bolimChiz() {
  const e = $('#bolim');
  if (!e) return;
  const s = S.sanoq || { oqilmagan: 0, arxiv: 0, arxiv_oq: 0, jildlar: [] };
  e.hidden = !!S.q.trim();
  const sig = JSON.stringify([s, S.tur]);
  if (e._sig === sig) return;
  e._sig = sig;
  const t = (tur, nom, soni, och, j, izoh) => h('button', { type: 'button', class: S.tur === tur ? 'joriy' : null, 'aria-pressed': String(S.tur === tur), title: izoh || null,
    onclick: () => { if (S.tur !== tur) bolimTanla(tur); },
    oncontextmenu: ev => { ev.preventDefault(); kmenyu(ev, bolimBandlar(tur, j)); } },
    h('span', { class: 'bln' }, nom), soni ? h('span', { class: 'bls' + (och ? ' ' + och : '') }, ixcham(soni)) : null);
  e.replaceChildren(...[t('hammasi', 'Hammasi'), t('oqilmagan', "O'qilmagan", s.oqilmagan),
    // «Javobsiz» — odam yozgan, bot javob bermagan suhbatlar: bo'lsagina ko'rinadi; «Kuzatuv» — so'zlar kiritilgan bo'lsa
    s.javobsiz || S.tur === 'javobsiz' ? t('javobsiz', 'Javobsiz', s.javobsiz, 'ogoh', null, 'Odam yozgan, bot hali javob bermagan suhbatlar') : null,
    s.kuzat_bor || S.tur === 'kuzatuv' ? t('kuzatuv', 'Kuzatuv', s.kuzatuv, '', null, "Kuzatuv so'zlari uchragan suhbatlar") : null,
    ...s.jildlar.map(j => t('jild:' + j.id, j.nom, j.oq, '', j)),
    s.arxiv || S.tur === 'arxiv' ? t('arxiv', 'Arxiv', s.arxiv, 'och') : null,
    // jild bor bo'lsa yangisi menyudan ochiladi (bo'lim yoki suhbat ustida o'ng tugma) — «+» ortiqcha qator olmasin
    s.jildlar.length ? null : h('button', { type: 'button', class: 'qoshb', title: 'Yangi jild', onclick: () => jildYarat([]) }, ikon('qosh', 14))].filter(Boolean));
}
function tanlanganlar() { return [...S.tanlov].map(([p, r]) => S.qator.find(x => x.peer === p) || r); }
function tanlovAlmash(r) {
  if (!S.tanlov) S.tanlov = new Map();
  if (S.tanlov.has(r.peer)) S.tanlov.delete(r.peer); else S.tanlov.set(r.peer, r);
  if (!S.tanlov.size) S.tanlov = null;
  tanlovChiz(); royxatChiz();
}
function tanlovYop() {
  if (!S.tanlov) return;
  S.tanlov = null;
  tanlovChiz(); royxatChiz();
}
function tanlovChiz() {
  const e = $('#tanlovq');
  if (!e) return;
  e.hidden = !S.tanlov;
  if (!S.tanlov) { e.replaceChildren(); return; }
  e.replaceChildren(h('button', { type: 'button', class: 'ikon', title: 'Bekor qilish (Esc)', onclick: tanlovYop }, ikon('yop', 18)),
    h('b', null, son(S.tanlov.size) + ' ta tanlandi'),
    h('button', { type: 'button', class: 'tugma asosiy', 'aria-haspopup': 'menu', onclick: ev => kmenyu(ev.currentTarget, suhbatBandlar(tanlanganlar())) }, 'Amallar'));
}

// ---------------------------------------------------------------- profil oynasi
// Odamning rasmi yoki ismi bosilsa ochiladi: ro'yxatda rasmi, suhbat tepasida rasmi va ismi, guruhda yozganning ismi. Bazadagi ma'lumot
// darrov chiqadi, Telegram'dagisi (o'zi haqida yozgani, tug'ilgan kuni, hamma profil rasmlari) ortidan yetib keladi.
let pr = null;                                    // ochiq oyna: { p, ich, orq, nom, d, tg, keldi, n (nechanchi rasm), katta, orqa: [oldingi profillar], el }
const PR_IKON = { rasm: 'rasm', fayl: 'fayl', ovoz: 'ovoz', havola: 'havola' };
function prVaqt(t) {
  // «bugun 14:20», «kecha 09:05», «12-dekabr 18:30», «12-dekabr 2025»
  const d = new Date(t * 1000), n = new Date(), k = new Date(n);
  k.setDate(n.getDate() - 1);
  if (d.toDateString() === n.toDateString()) return 'bugun ' + vaqt(t);
  if (d.toDateString() === k.toDateString()) return 'kecha ' + vaqt(t);
  return d.getFullYear() === n.getFullYear() ? d.getDate() + '-' + OYLAR[d.getMonth()] + ' ' + vaqt(t) : kun(t);
}
function prHolat(d) {
  if (d.peer < 0) return d.members ? 'guruh · ' + son(d.members) + " a'zo" : 'guruh';
  if (d.udel) return "akkaunti o'chirilgan";
  if (d.toxtatgan) return "botni to'xtatgan · " + prVaqt(d.toxtatgan);
  if (d.oxirgi_kirgan) return 'oxirgi marta ' + prVaqt(d.oxirgi_kirgan) + ' da yozgan';
  return d.suhbat === false ? 'botga yozmagan' : d.first_date ? 'birinchi marta ' + kun(d.first_date) : '';
}
function prOl() {
  // bazadagisi asosiy; rasmlar soni va guruh haqidagi matn faqat Telegram'dan keladi
  const t = pr.tg || {}, d = Object.assign({}, pr.d);
  d.rasmlar = t.rasmlar || 0;
  if (d.peer < 0) d.bio = t.bio || null;
  return d;
}
function profilOch(r) {
  if (!r || r.peer == null || !S.bot || (pr && pr.d.peer === r.peer)) return;
  kmYop(); yukYop();
  const bor = S.suhbat && S.suhbat.peer === r.peer ? S.suhbat : S.qator.find(x => x.peer === r.peer);
  if (pr) pr.orqa.push([pr.d, pr.tg]);
  else {
    const oldin = document.activeElement, nom = h('b'), ich = h('div', { class: 'oynai pri' }), sur = h('i', { class: 'prsur' });
    const orq = h('button', { type: 'button', class: 'ikon', title: 'Orqaga (Esc)', onclick: () => p._yop() }, ikon('orqaga', 20));
    const yop = h('button', { type: 'button', class: 'ikon', title: 'Yopish', onclick: profilYop }, ikon('yop', 20));
    const p = h('div', { class: 'parda prp', onclick: e => { if (e.target === p) profilYop(); } },
      h('div', { class: 'oyna prof', role: 'dialog', tabIndex: -1 }, h('div', { class: 'prt' }, orq, nom,
        h('button', { type: 'button', class: 'ikon', title: 'Yana', 'aria-haspopup': 'menu', onclick: e => prMenyu(e.currentTarget) }, ikon('yana', 20)), yop), ich, sur));
    pr = { p, ich, orq, nom, oldin, orqa: [], el: new Map() };
    // Esc: avval kattalashgan rasm yig'iladi, keyin oldingi profilga qaytiladi, bo'lmasa oyna yopiladi
    p._yop = () => {
      if (pr.katta) { pr.katta = false; prChiz(); return; }
      if (!pr.orqa.length) { profilYop(); return; }
      const [d, tg] = pr.orqa.pop();
      prQoy(d, tg);
    };
    p.addEventListener('keydown', e => { if (pr && pr.katta && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) { e.preventDefault(); prRasm(e.key === 'ArrowLeft' ? -1 : 1); } });
    // rasm va ism surilib ketgach tepada ismi qoladi. Surish chizig'i rasm ustida joy olmasin deb o'zimizniki: ingichka, qancha qolganini ko'rsatadi
    pr.sur = () => {
      const b = ich.querySelector('.prnom'), H = ich.clientHeight, J = ich.scrollHeight;
      if (b) p.firstChild.classList.toggle('surilgan', b.getBoundingClientRect().bottom < ich.getBoundingClientRect().top + 46);
      sur.hidden = J <= H + 1;
      sur.style.height = Math.max(36, H * H / J - 8) + 'px';
      sur.style.top = 4 + (H - 8 - Math.max(36, H * H / J - 8)) * (J > H ? ich.scrollTop / (J - H) : 0) + 'px';
    };
    ich.addEventListener('scroll', pr.sur);
    pr.olcham = new ResizeObserver(pr.sur);
    pr.olcham.observe(ich);
    pardaOch(p, p.firstChild);
  }
  prQoy(Object.assign({}, r, bor || {}), null);
}
function profilYop() {
  if (!pr) return;
  const o = pr;
  pr = null;
  o.olcham.disconnect();
  pardaYop(o.p); qaytaFokus(o.oldin);
}
function prQoy(d, tg) {
  // shu odamga o'tadi: ma'lum bo'lgani darrov chiziladi, qolgani so'raladi
  Object.assign(pr, { d, tg, keldi: false, n: 0, katta: false, el: new Map() });
  pr.orq.hidden = !pr.orqa.length;
  pr.ich.replaceChildren();
  pr.ich.scrollTop = 0;
  pr.p.firstChild.classList.remove('surilgan');
  prChiz();
  profilYangila(true);
}
async function profilYangila(tgdan) {
  // tgdan — Telegram'dan ham so'ralsin (oyna ochilganda bir marta)
  const o = pr, bot = S.bot, peer = o && o.d.peer;
  if (!o) return;
  const mos = () => pr === o && S.bot === bot && o.d.peer === peer;
  const sor = async tg => { try { return await api(`/api/profil?bot=${bot}&peer=${peer}` + (tg ? '&tg=1' : '')); } catch (e) { return { xato: e.message, status: e.status }; } };
  const d = await sor(false);
  if (!mos()) return;
  if (!d.xato) o.d = d; else if (d.status === 404) o.d = Object.assign({ suhbat: false }, o.d);
  o.keldi = true;
  prChiz();
  if (!tgdan || S.holat !== 'tayyor') return;
  const t = await sor(true);
  if (!mos()) return;
  o.tg = t;
  if (!t.xato) Object.assign(o.d, t);
  prChiz();
}
function prMenyu(tugma) {
  const d = prOl();
  kmenyu(tugma, d.suhbat === false ? [d.username && { ik: 'nusxa', t: '@' + d.username + ' dan nusxa olish', fn: () => nusxa('@' + d.username) },
    { ik: 'nusxa', t: 'ID raqamidan nusxa olish', fn: () => nusxa(String(d.peer)) }] : suhbatBandlar([d], true), true);
}
function prRasm(k) {
  const j = pr.n + k;
  if (j < 0 || j >= Math.max(1, prOl().rasmlar)) return;
  pr.n = j; prChiz();
}
function prChiz() {
  // har bo'lak o'z imzosi bilan: ma'lumot kelganda faqat o'zgargani qayta chiziladi, rasm miltillamaydi
  const d = prOl(), m = d.media || {}, els = [], el = new Map(), nom = ism(d);
  const qoy = (k, sig, qur) => { const s = JSON.stringify(sig); let e = pr.el.get(k); if (!e || e._sig !== s) { e = qur(); e._sig = s; } el.set(k, e); els.push(e); return e; };
  qoy('bosh', [d.peer, d.photo_id], () => prBosh(d))._qoy(d);
  qoy('info', [d.bio, d.username, d.phone, d.lang, d.toliq, d.izoh, d.jildlar, d.suhbat, pr.tg && pr.tg.xato, (S.sanoq || {}).jildlar], () => prInfo(d));
  const qator = (x, ost) => h('button', { type: 'button', class: 'prq', onclick: () => profilOch(x) }, avatar(x), h('span', null, h('b', null, ism(x)), h('small', null, ost)));
  const bolim = (sar, ...ich) => h('section', { class: 'prs' }, h('h4', null, sar), ich);
  if (pr.keldi) {
    qoy('yoz', [d.n, d.n_in, d.birinchi, d.oxirgi, d.faollik, d.odatda, d.suhbat], () => bolim('Yozishma', prYozishma(d)));
    const bor = MEDIA.filter(([k]) => m[k]);
    if (bor.length) qoy('media', m, () => bolim('Rasm va fayllar', h('div', { class: 'prm' }, bor.map(([k, nomi]) =>
      h('button', { type: 'button', onclick: () => prMediaOch(d, k) }, ikon(PR_IKON[k], 20), h('b', null, son(m[k])), h('span', null, nomi))))));
    if ((d.guruhlar || []).length) qoy('guruh', d.guruhlar, () => bolim('Bot bilan umumiy guruhlar', d.guruhlar.map(x => qator(x, son(x.n) + ' ta xabar yozgan'))));
    if ((d.azolar || []).length) qoy('azo', d.azolar, () => bolim("Ko'p yozganlar", d.azolar.map(x => qator(x, [x.username ? '@' + x.username : '', son(x.n) + ' ta xabar'].filter(Boolean).join(' · ')))));
  }
  pr.el = el;
  uygunla(pr.ich, els);
  pr.nom.textContent = nom;
  pr.p.firstChild.setAttribute('aria-label', 'Profil: ' + nom);
  pr.sur();
}
function prBosh(d) {
  // tepasi: orqasida — o'sha rasmning xiralashgani (rasmi yo'qda — o'z rangi). Rasm bosilsa butun eniga ochiladi, boshqa rasmlari ← → bilan ko'riladi
  const bor = d.peer > 0 && !!d.photo_id, a = avatar(d), fon = h('div', { class: 'prfon' });
  const av = h('button', { type: 'button', class: 'prav', disabled: !bor, onclick: () => { pr.katta = !pr.katta; prChiz(); } }, a);
  const seg = h('div', { class: 'prseg' }), nm = h('div', { class: 'prnom' }), am = h('div', { class: 'pram' });
  const yon = [-1, 1].map(k => h('button', { type: 'button', class: 'ikon prnav' + (k > 0 ? ' ong' : ''), title: k < 0 ? 'Oldingi rasm (←)' : 'Keyingi rasm (→)', onclick: () => prRasm(k) }, ikon(k < 0 ? 'chap' : 'ong', 22)));
  const e = h('header', { class: 'prb r' + Math.abs(d.peer) % 7 + (bor ? '' : ' rasmsiz') }, fon, h('div', { class: 'prr0' }, av, seg, yon), nm, am);
  if (bor) { const f = a.querySelector('img').cloneNode(); f.addEventListener('error', () => { f.remove(); e.classList.add('rasmsiz'); }); fon.append(f); }
  let hozir = -1;
  e._qoy = d => {
    const ko = d.rasmlar || 0, tl = (ik, yozuv, izoh, fn, yoniq) => h('button', { type: 'button', class: yoniq ? 'yoniq' : null, title: izoh, 'aria-pressed': yoniq == null ? null : String(!!yoniq), onclick: fn }, ikon(ik, 20), h('span', null, yozuv));
    e.classList.toggle('katta', !!pr.katta);
    av.title = !bor ? '' : pr.katta ? 'Rasmni yig\'ish' : 'Rasmni kattalashtirish';
    if (seg.children.length !== ko) seg.replaceChildren(...Array.from({ length: ko }, () => h('i')));
    seg.hidden = yon[0].hidden = yon[1].hidden = ko < 2 || !pr.katta;
    [...seg.children].forEach((x, i) => x.classList.toggle('joriy', i === pr.n));
    yon[0].disabled = pr.n === 0; yon[1].disabled = pr.n >= ko - 1;
    const s1 = JSON.stringify([ism(d), d.premium, d.is_bot, prHolat(d)]), s2 = JSON.stringify([d.suhbat, !!d.jim, !!d.qadalgan, d.username, d.udel]);
    if (nm._sig !== s1) {
      nm._sig = s1;
      nm.replaceChildren(h('h3', null, h('span', null, ism(d)), d.premium ? h('i', { title: 'Telegram Premium' }, ikon('yulduz', 17)) : null, d.is_bot ? h('span', { class: 'nishon' }, 'bot') : null), h('p', null, prHolat(d)));
    }
    if (am._sig !== s2) {
      const f = [...am.children].indexOf(document.activeElement);
      am._sig = s2;
      am.replaceChildren(...[d.suhbat === false ? null : tl('suhbat', 'Yozish', 'Suhbatini ochish', () => prSuhbat(d)),
        d.suhbat === false ? null : tl('jim', 'Ovozsiz', d.jim ? 'Ovozini yoqish' : 'Ovozsiz qilish', ev => {
          if (d.jim) belgiYoz('ovozsiz', [d.peer], 0);
          else kmenyu(ev.currentTarget, JIMLIK.map(([s, t]) => ({ t, fn: () => belgiYoz('ovozsiz', [d.peer], s ? Math.floor(Date.now() / 1000) + s : 1) })));
        }, !!d.jim),
        d.suhbat === false ? null : tl('qada', d.qadalgan ? 'Qadalgan' : 'Qadash', d.qadalgan ? 'Qadashni bekor qilish' : "Ro'yxat boshiga qadash", () => belgiYoz(d.qadalgan ? 'yech' : 'qada', [d.peer]), !!d.qadalgan),
        d.peer < 0 || d.udel ? null : h('a', Object.assign({ title: "Suhbatdoshni Telegram'da ochish" }, d.username ? { href: 'https://t.me/' + encodeURIComponent(d.username), target: '_blank', rel: 'noopener noreferrer' } : { href: 'tg://user?id=' + d.peer }),
          ikon('tg', 20), h('span', null, 'Telegram'))].filter(Boolean));
      am.hidden = !am.children.length;
      if (f >= 0 && am.children[f]) am.children[f].focus();
    }
    if (!bor || hozir === pr.n) return;
    // tiniq nusxasi kelguncha kichigi (yoki oldingi rasm) turadi
    const n = hozir = pr.n, img = h('img', { alt: '', class: 'prkat', src: `/api/profil_rasm?bot=${S.bot}&peer=${d.peer}&n=${n}&v=${d.photo_id}` });
    img.addEventListener('load', () => { if (hozir !== n) return; a.querySelectorAll('.prkat').forEach(x => x.remove()); a.append(img); });
  };
  return e;
}
function prMatn(t) {
  // odam o'zi haqida yozgani: havola va @nomlar bosiladi
  const q = [], re = /(https?:\/\/[^\s<>"]+|(?:t\.me|telegram\.me)\/[^\s<>"]+)|(?<![\w@/.])@([A-Za-z]\w{3,31})/g;
  let i = 0;
  for (const m of t.matchAll(re)) {
    const s = m[1] ? m[1].replace(/[.,;:!?)\]]+$/, '') : m[0];
    let u;
    try { u = new URL(m[2] ? 'https://t.me/' + m[2] : /^https?:/.test(s) ? s : 'https://' + s).href; } catch (e) { continue; }
    q.push(t.slice(i, m.index), h('a', { href: u, target: '_blank', rel: 'noopener noreferrer' }, s));
    i = m.index + s.length;
  }
  return [...q, t.slice(i)];
}
function prInfo(d) {
  const t = d.toliq || {}, tel = d.phone ? '+' + String(d.phone).replace(/^\+/, '') : '', jl = ((S.sanoq || {}).jildlar || []).filter(j => (d.jildlar || []).includes(j.id)).map(j => j.nom);
  const ich = (ik, matn, izoh, sinf) => [ikon(ik, 20), h('span', { class: 'prrm' }, h('b', { class: sinf || null }, matn), izoh ? h('small', null, izoh) : null)];
  const oddiy = (...a) => h('div', { class: 'prr' }, ich(...a));
  const nus = (matn, ...a) => h('button', { type: 'button', class: 'prr', title: 'Nusxa olish', onclick: () => nusxa(matn) }, ich(...a), h('span', { class: 'prrn' }, ikon('nusxa', 16)));
  let tug = null;
  if (t.tugilgan) {
    const [k, o, y] = t.tugilgan, n = new Date(), bugun = n.getDate() === k && n.getMonth() + 1 === o;
    const yosh = y ? n.getFullYear() - y - (n.getMonth() + 1 < o || (n.getMonth() + 1 === o && n.getDate() < k) ? 1 : 0) : 0;
    tug = oddiy('tort', k + '-' + OYLAR[o - 1] + (y ? ' ' + y + ' · ' + yosh + ' yosh' : ''), bugun ? "Tug'ilgan kuni bugun" : "Tug'ilgan kuni");
  }
  return h('section', { class: 'prs' },
    d.username ? nus('@' + d.username, 'ism', '@' + d.username, 'Foydalanuvchi nomi') : null,
    tel ? nus(tel, 'telefon', tel, 'Telefon') : null,
    d.bio ? oddiy('malumot', prMatn(d.bio), d.peer > 0 ? "O'zi haqida" : 'Guruh haqida', 'uzun') : null,
    tug,
    t.kanal ? (t.kanal.username ? h('a', { class: 'prr', href: 'https://t.me/' + encodeURIComponent(t.kanal.username), target: '_blank', rel: 'noopener noreferrer', title: "Telegram'da ochish" }, ich('kanal', t.kanal.nom, 'Shaxsiy kanali · @' + t.kanal.username))
      : oddiy('kanal', t.kanal.nom, 'Shaxsiy kanali')) : null,
    d.lang ? oddiy('til', tilNom(d.lang), "Telegram'ining tili") : null,
    nus(String(d.peer), 'raqam', String(d.peer), d.peer > 0 ? 'Telegram ID' : 'Guruh ID'),
    jl.length ? oddiy('jild', jl.join(', '), jl.length > 1 ? 'Jildlari' : 'Jildi') : null,
    d.suhbat === false ? null : h('button', { type: 'button', class: 'prr' + (d.izoh ? '' : ' yangi'), title: "Izoh faqat shu ilovada ko'rinadi", onclick: () => izohYoz(d) }, ich('qalam', d.izoh || 'Izoh yozish', d.izoh ? 'Sizning izohingiz' : null, 'uzun')),
    pr.tg && pr.tg.xato ? h('p', { class: 'prx' }, pr.tg.xato) : null);
}
function prYozishma(d) {
  if (!d.n) return h('p', { class: 'prx' }, d.suhbat === false ? "Bu odam botga shaxsiy yozmagan. U guruhda yozgani yoki xabari uzatilgani uchun ma'lum." : "Yozishmasi hali o'qilmagan.");
  const sn = (qiymat, nom, fn) => h(fn ? 'button' : 'div', fn ? { type: 'button', class: 'prn', title: "Suhbatda shu joyni ko'rsatish", onclick: fn } : { class: 'prn' }, h('b', null, qiymat), h('span', null, nom));
  const o = d.odatda, soat = n => pad(n) + ':00';
  return [h('div', { class: 'prnq' }, sn(son(d.n_in), d.peer > 0 ? "o'zi yozgan" : "a'zolar yozgan"), sn(son(d.n - d.n_in), 'bot yozgan'),
    d.birinchi ? sn(kun(d.birinchi), 'birinchi xabar', () => prSuhbat(d, 'bosh')) : null, d.oxirgi ? sn(katta1(prVaqt(d.oxirgi)), 'oxirgi xabar', () => prSuhbat(d, 'oxir')) : null),
    d.faollik && d.n > 3 ? prGrafik(d.faollik, d.peer > 0) : null,
    o ? h('p', { class: 'prod' }, ikon('soat', 16), "Ko'proq " + soat(o[0]) + '–' + soat(o[1]) + ' orasida yozadi') : null];
}
function prGrafik(f, odam) {
  // faollik: har ustunda pastda odam, tepasida bot yozgani; sichqoncha borilsa aniq soni chiqadi
  const u = f.ustun, eng = Math.max(1, ...u.map(x => x[1] + x[2])), kim = odam ? "O'zi" : "A'zolar", oy = t => OYLAR[new Date(t * 1000).getMonth()];
  const nom = t => {
    const a = new Date(t * 1000), b = new Date(a);
    if (f.birlik === 'kun') return a.getDate() + '-' + oy(t);
    if (f.birlik === 'oy') return katta1(oy(t)) + ' ' + a.getFullYear();
    b.setDate(a.getDate() + 6);
    return a.getDate() + (a.getMonth() === b.getMonth() ? '–' : '-' + oy(t) + ' – ') + b.getDate() + '-' + OYLAR[b.getMonth()];
  };
  const tip = h('div', { class: 'dgt', hidden: true }), qism = (sinf, v) => { const e = h('i', { class: sinf }); e.style.height = Math.max(3, Math.round(v / eng * 72)) + 'px'; return e; };
  const belgi = (sinf, matn) => h('span', null, h('i', { class: sinf }), matn);
  const korsat = (e, [t, a, b]) => {
    tip.replaceChildren(h('b', null, nom(t)), belgi('d1', kim + ': ' + son(a)), belgi('d2', 'Bot: ' + son(b)));
    tip.hidden = false;
    const q = e.parentNode.getBoundingClientRect(), r = e.getBoundingClientRect(), w = tip.offsetWidth;
    tip.style.left = Math.round(Math.max(0, Math.min(q.width - w, r.left - q.left + r.width / 2 - w / 2))) + 'px';
  };
  return h('div', { class: 'prg' }, h('div', { class: 'prgb' }, h('span', null, { kun: 'Kunlar', hafta: 'Haftalar', oy: 'Oylar' }[f.birlik] + " bo'yicha faolligi"), belgi('d1', kim), belgi('d2', 'Bot')),
    h('div', { class: 'prgu', role: 'list', 'aria-label': 'Yozishma faolligi', onpointerleave: () => { tip.hidden = true; } },
      u.map(x => h('div', { role: 'listitem', 'aria-label': nom(x[0]) + ': ' + kim.toLowerCase() + ' ' + x[1] + ', bot ' + x[2], onpointerenter: e => korsat(e.currentTarget, x) }, x[2] ? qism('d2', x[2]) : null, x[1] ? qism('d1', x[1]) : null)), tip),
    h('div', { class: 'prgx' }, h('span', null, nom(u[0][0])), h('span', null, nom(u[u.length - 1][0]))));
}
async function prSuhbat(d, joy) {
  // profildan suhbatning o'ziga: javob yozishga yoki uning birinchi / oxirgi xabariga
  profilYop();
  if (S.peer !== d.peer || joy === 'oxir') await suhbatOch(d.peer, undefined, joy === 'oxir');
  if (S.peer !== d.peer) return;
  if (joy === 'bosh') try { const j = await api(`/api/sana?bot=${S.bot}&peer=${d.peer}&vaqt=${d.birinchi}`); if (S.peer === d.peer && j.id) xabargaOt(j.id); } catch (e) { xabarBer(e.message); }
  else if (!joy && $('#matn')) $('#matn').focus();
}
async function prMediaOch(d, tur) {
  profilYop();
  if (S.peer !== d.peer) await suhbatOch(d.peer);
  if (S.peer !== d.peer) return;
  if (!md) mediaAlm();
  if (md && md.tur !== tur) mediaBolim(tur);
}

// ---------------------------------------------------------------- xabar ustidagi amallar, suhbat ichida qidirish, sanaga o'tish
// ---------------------------------------------------------------- bir nechta xabarni tanlash
// Ctrl bosib turib xabar bosilsa (yoki menyudan «Tanlash») tanlash boshlanadi: keyin oddiy bosish ham tanlaydi, Shift bilan — oradagilari ham.
// Tanlanganlar birga uzatiladi, o'chiriladi yoki matnidan nusxa olinadi.
let xtanOxirgi = null;                            // oxirgi bosilgan xabar: Shift bilan oraliq shundan boshlanadi
const tanlasa = x => x.kind !== 'service';
const ochirsa = x => !!x.out && !x.deleted && Date.now() / 1000 - x.date <= OCHIR_MUDDAT;
function xtanYop() {
  if (!S.xtanlov) return;
  S.xtanlov = null; xtanOxirgi = null;
  xtanChiz();
}
function xtanAlmash(x, oraliq) {
  if (!tanlasa(x)) return;
  const t = S.xtanlov || (S.xtanlov = new Map());
  if (oraliq && xtanOxirgi != null && xtanOxirgi !== x.id) {
    const a = Math.min(xtanOxirgi, x.id), b = Math.max(xtanOxirgi, x.id);
    for (const y of S.xabar) if (y.id >= a && y.id <= b && tanlasa(y)) t.set(y.id, y);
  } else if (t.has(x.id)) t.delete(x.id); else t.set(x.id, x);
  xtanOxirgi = x.id;
  if (!t.size) { S.xtanlov = null; xtanOxirgi = null; }
  xtanChiz();
}
// tanlangan xabarlar — yozilgan tartibida, eng yangi holatida
const xtanlar = () => (S.xtanlov ? [...S.xtanlov.values()].map(x => S.xabar.find(y => y.id === x.id) || x).sort((a, b) => a.id - b.id) : []);
function xtanChiz() {
  const box = $('#xabarlar'), q = $('#xtq'), t = S.xtanlov;
  if (box) {
    box.classList.toggle('tanlash', !!t);
    for (const [id, e] of xabarEl) e.classList.toggle('tanl', !!t && t.has(id));
  }
  if (!q) return;
  q.hidden = !t;
  if (!t) { q.replaceChildren(); return; }
  const xs = xtanlar(), uz = xs.filter(uzatsa).length, oc = xs.filter(ochirsa).length, fk = q.contains(document.activeElement) ? document.activeElement.dataset.amal : null;
  const tg = (amal, ik, nom, fn, o) => h('button', Object.assign({ type: 'button', class: 'tugma', 'data-amal': amal, onclick: fn }, o), ikon(ik, 16), nom);
  q.replaceChildren(
    h('button', { type: 'button', class: 'ikon', 'data-amal': 'yop', title: 'Tanlovni bekor qilish (Esc)', onclick: xtanYop }, ikon('yop', 18)),
    h('b', null, son(xs.length) + ' ta xabar tanlandi'),
    tg('uzat', 'uzat', 'Uzatish' + (uz && uz !== xs.length ? ' (' + son(uz) + ')' : ''), xtanUzat, { disabled: !uz, title: uz ? null : "O'chirilgan xabarni uzatib bo'lmaydi" }),
    tg('nusxa', 'nusxa', 'Nusxa', xtanNusxa, { title: 'Matnidan nusxa olish (Ctrl+C)' }),
    tg('ochir', 'chelak', "O'chirish" + (oc && oc !== xs.length ? ' (' + son(oc) + ')' : ''), xtanOchir,
      { class: 'tugma xavfli', disabled: !oc, title: oc ? "Suhbatdoshning chatidan ham o'chadi (Delete)" : "Bot faqat o'zi oxirgi 48 soat ichida yuborgan xabarni o'chira oladi" }));
  const f = fk && q.querySelector('[data-amal="' + fk + '"]');
  if (f && !f.disabled) f.focus({ preventScroll: true });
}
function xabarBos(e) {
  // tanlash rejimida (yoki Ctrl bosib turilganda) bosilgan xabar tanlanadi — ichidagi havola, rasm va tugma bu payt ishlamaydi
  if ((!S.xtanlov && !(e.ctrlKey || e.metaKey)) || e.target.closest('.kunaj, .oqaj')) return;
  const q = e.target.closest('.xq'), x = q && S.xabar.find(y => xabarEl.get(y.id) === q);
  if (!x || !tanlasa(x) || (!S.xtanlov && !e.target.closest('.pufak'))) return;       // boshlash — faqat xabarning o'zi ustida
  e.preventDefault(); e.stopPropagation();
  xtanAlmash(x, e.shiftKey);
  const tn = window.getSelection();
  if (tn && !tn.isCollapsed) tn.removeAllRanges();        // Shift bilan bosganda brauzer matnni belgilab yubormasin
}
function xtanMatn(xs) {
  // Telegram'dagidek: bitta xabar — faqat matni; bir nechtasi — kim, qachon yozgani bilan
  if (xs.length === 1) return xs[0].text || parcha(xs[0]);
  const men = (S.men || {}).ism || 'Bot', u = ism(S.suhbat || { peer: S.peer });
  const sv2 = t => { const d = new Date(t * 1000); return pad(d.getDate()) + '.' + pad(d.getMonth() + 1) + '.' + d.getFullYear() + ' ' + vaqt(t); };
  return xs.map(x => (x.out ? men : x.kim || u) + ', [' + sv2(x.date) + ']\n' + (x.text || '[' + parcha(x) + ']')).join('\n\n');
}
async function xtanNusxa() {
  const xs = xtanlar();
  if (!xs.length) return;
  xtanYop();
  await nusxa(xtanMatn(xs));
}
function xtanUzat() {
  const xs = xtanlar().filter(uzatsa);
  if (!xs.length) return;
  if (xs.length > 100) { xabarBer('Bir martada 100 tagacha xabar uzatiladi. Hozir ' + son(xs.length) + ' ta tanlangan.'); return; }
  uzatOch(xs);
}
async function xtanOchir() {
  const bot = S.bot, peer = S.peer, xs = xtanlar(), oc = xs.filter(ochirsa);
  if (!xs.length) return;
  if (S.holat !== 'tayyor') { xabarBer("Telegram'ga ulanmagan — hozir o'chirib bo'lmaydi."); return; }
  if (!oc.length) { xabarBer("Tanlanganlar orasida o'chirsa bo'ladigani yo'q: bot faqat o'zi oxirgi 48 soat ichida yuborgan xabarni o'chira oladi."); return; }
  if (oc.length > 100) { xabarBer("Bir martada 100 tagacha xabar o'chiriladi. Hozir " + son(oc.length) + ' ta tanlangan.'); return; }
  const v = await sora(son(oc.length) + " ta xabarni o'chirish", (oc.length < xs.length ? 'Tanlangan ' + son(xs.length) + ' ta xabardan ' + son(oc.length) + " tasi o'chiriladi: "
    + "bot faqat o'zi oxirgi 48 soat ichida yuborgan xabarni o'chira oladi. " : '') + (peer < 0 ? "Xabarlar guruhda hamma uchun o'chadi" : "Xabarlar suhbatdoshning chatidan ham o'chadi")
    + ", ularni qaytarib bo'lmaydi. Shu ilovada esa «o'chirilgan» belgisi bilan ko'rinib turadi.", [['Bekor qilish', null], ["O'chirish", 'ha', 'xavfli']]);
  if (!v) return;
  try {
    const r = await api('/api/ochir', { bot, peer, idlar: oc.map(x => x.id) }), o = tahrirlar.get(kal(bot, peer));
    if (S.bot === bot && S.peer === peer) {
      for (const x of r.xabarlar) { const i = S.xabar.findIndex(y => y.id === x.id); if (i >= 0) S.xabar[i] = x; }
      xtanYop(); xabarChiz();
    }
    if (o && r.ochgan.includes(o.x.id)) tahrirYop(o);
    xabarBer(r.ochgan.length === oc.length ? son(oc.length) + " ta xabar o'chirildi" : son(oc.length) + ' tadan ' + son(r.ochgan.length) + " tasi o'chirildi — qolganini Telegram o'chirmadi", 2600);
  } catch (e) { xabarBer(e.message); }
}
function xabarMenyu(e, x) {
  e.preventDefault();
  if (S.xtanlov && S.xtanlov.has(x.id)) {
    // tanlangan xabar ustida — tanlanganlarning hammasiga tegishli amallar
    const xs = xtanlar(), uz = xs.filter(uzatsa).length, oc = xs.filter(ochirsa).length, n = ' (' + son(xs.length) + ')';
    kmenyu(e, [uz ? { ik: 'uzat', t: 'Uzatish…' + (uz === xs.length ? n : ' (' + son(uz) + ')'), fn: xtanUzat } : null,
      { ik: 'nusxa', t: 'Nusxa olish' + n, fn: xtanNusxa },
      { ik: 'tanla', t: 'Tanlovdan chiqarish', fn: () => xtanAlmash(x) },
      { ik: 'yop', t: 'Tanlovni bekor qilish', fn: xtanYop },
      '-', oc && S.holat === 'tayyor' ? { ik: 'chelak', t: "O'chirish (" + son(oc) + ')', xavfli: true, fn: xtanOchir } : null]);
    return;
  }
  const tn = window.getSelection(), qism = tn && !tn.isCollapsed && e.currentTarget.contains(tn.anchorNode) ? tn.toString().trim() : '';
  const jonli = S.holat === 'tayyor', fayl = ['photo', 'video', 'gif', 'round', 'voice', 'audio', 'file'].includes(x.kind), i = x.info || {};
  const hv = havolaBandlar(e.target);
  kmenyu(e, [...hv, hv.length ? '-' : null,
    $('#matn') && !x.deleted ? { ik: 'javob', t: 'Javob berish', fn: async () => { if (await tahrirBekor()) javobQoy(x); } } : null,
    $('#matn') && tahrirlasa(x) ? { ik: 'qalam', t: 'Tahrirlash', fn: () => tahrirBosh(x) } : null,
    uzatsa(x) ? { ik: 'uzat', t: 'Uzatish…', fn: () => uzatOch(x) } : null,
    qism ? { ik: 'nusxa', t: 'Tanlangan qismidan nusxa olish', fn: () => nusxa(qism) } : null,
    x.text ? { ik: 'nusxa', t: x.kind ? 'Matnidan nusxa olish' : 'Nusxa olish', fn: () => nusxa(x.text) } : null,
    x.kind === 'contact' && i.phone ? { ik: 'nusxa', t: 'Telefon raqamidan nusxa olish', fn: () => nusxa(i.phone) } : null,
    x.kind === 'photo' && ochiladi(x) ? { ik: 'nusxa', t: 'Rasmdan nusxa olish', fn: () => rasmNusxa(x) } : null,
    fayl && ochiladi(x) ? { ik: 'yukla', t: x.kind === 'photo' ? 'Rasmni saqlash' : 'Faylni saqlash', fn: () => saqlaFayl(x) } : null,
    x.text ? { ik: 'chaqmoq', t: 'Tayyor javob qilib saqlash', fn: () => tayyorOyna(null, { matn: x.text, ent: x.ent }) } : null,
    tanlasa(x) ? { ik: 'tanla', t: 'Tanlash', fn: () => xtanAlmash(x) } : null,
    x.kind === 'sticker' && Array.isArray(i.tp) && jonli ? { ik: 'stiker', t: "Stiker to'plamini qo'shish", fn: () => stikerToplamQosh(x) } : null,
    x.kind === 'poll' && !x.deleted && jonli ? { ik: 'stat', t: 'Natijani yangilash', fn: () => sorovAmal(x, 'yangila') } : null,
    x.kind === 'poll' && x.out && !x.deleted && !i.yopiq && jonli ? { ik: 'taqiq', t: "So'rovnomani yopish", fn: () => sorovAmal(x, 'yop') } : null,
    '-', x.out && !x.deleted && jonli ? { ik: 'chelak', t: "O'chirish", xavfli: true, fn: () => xabarOchir(x) } : null]);
}
async function rasmNusxa(x) {
  try {
    // almashish buferiga faqat PNG qo'yish mumkin — rasm avval shunga o'giriladi
    const im = await createImageBitmap(await (await fetch(faylUrl(x))).blob());
    const c = h('canvas', { width: im.width, height: im.height });
    c.getContext('2d').drawImage(im, 0, 0);
    const png = await new Promise(r => c.toBlob(r, 'image/png'));
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': png })]);
    xabarBer('Rasmdan nusxa olindi', 1600);
  } catch (e) { xabarBer("Rasmdan nusxa olib bo'lmadi."); }
}
function izlaOch() {
  // suhbat ichida qidirish: Enter / ↑ — eskiroq topilma, Shift+Enter / ↓ — yangirog'i
  const bor = $('#izla input'), peer = S.peer, bosh = $('#sbosh');
  if (bor) { bor.focus(); bor.select(); return; }
  if (peer == null || !bosh) return;
  let ids = [], jami = 0, i = -1, tok = 0, t = null;
  const inp = h('input', { type: 'search', placeholder: 'Shu suhbatda qidirish', autocomplete: 'off', spellcheck: false });
  const sn = h('span', { class: 'izlas', role: 'status' });
  const eski = h('button', { type: 'button', class: 'ikon', title: 'Eskirog\'i (Enter)', onclick: () => ot(1) }, ikon('tepaga', 18));
  const yangi = h('button', { type: 'button', class: 'ikon', title: 'Yangirog\'i (Shift+Enter)', onclick: () => ot(-1) }, ikon('pastga', 18));
  const chiz = () => {
    sn.textContent = !inp.value.trim() ? '' : i < 0 ? 'topilmadi' : (i + 1) + ' / ' + son(jami);
    eski.disabled = i < 0 || i >= ids.length - 1; yangi.disabled = i <= 0;
  };
  const ot = d => { if (i < 0 || i + d < 0 || i + d >= ids.length) return; i += d; chiz(); xabargaOt(ids[i]); };
  const belgila = s => { S.topil = s ? { re: topilSoz(s), id: null } : null; topilBelgi(); };
  const qidir = async () => {
    const s = inp.value.trim(), n = ++tok;
    if (!s) { ids = []; jami = 0; i = -1; belgila(null); chiz(); return; }
    try {
      const r = await api(`/api/qidir?bot=${S.bot}&peer=${peer}&q=${encodeURIComponent(s)}&limit=200`);
      if (n !== tok || S.peer !== peer) return;
      ids = r.qatorlar.map(x => x.id); jami = r.jami; i = ids.length ? 0 : -1;
      belgila(ids.length ? s : null);
      chiz();
      if (ids.length) xabargaOt(ids[0]);
    } catch (e) { if (!e.aloqa) xabarBer(e.message); }
  };
  const yop = () => { tok++; clearTimeout(t); q.remove(); belgila(null); const m = $('#matn'); if (m) m.focus(); };
  inp.addEventListener('input', () => { clearTimeout(t); t = setTimeout(qidir, 220); });
  inp.addEventListener('keydown', e => {
    if (e.key === 'Enter') { e.preventDefault(); ot(e.shiftKey ? -1 : 1); }
    else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); ot(e.key === 'ArrowUp' ? 1 : -1); }
    else if (e.key === 'Escape') { e.stopPropagation(); yop(); }
  });
  const q = h('div', { class: 'izla', id: 'izla' }, ikon('qidir', 16), inp, sn, eski, yangi,
    h('button', { type: 'button', class: 'ikon', title: 'Yopish (Esc)', onclick: yop }, ikon('yop', 18)));
  q._yop = yop;
  bosh.after(q);
  chiz(); inp.focus();
}
function sanaTanla(el, t) {
  // taqvim ochiladi; tanlangan kunning birinchi xabariga o'tiladi
  const { bot, peer } = S;
  if (!el || peer == null) return;
  taqvim(el, t, async v => {
    try {
      const j = await api(`/api/sana?bot=${bot}&peer=${peer}&vaqt=${v}`);
      if (S.bot === bot && S.peer === peer && j.id) xabargaOt(j.id);
    } catch (e) { xabarBer(e.message); }
  });
}
// Brauzerning tayyor taqvimi Windows tilida ochiladi va o'zbekchasi yo'q, shuning uchun taqvim o'zimizniki.
const HAFTA = ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'], TQ_YIL = 2013;       // Telegram ochilgan yil
const katta1 = s => s[0].toUpperCase() + s.slice(1);
function taqvim(joy, vaqt, tanla) {
  // joy — yonida ochiladigan tugma; vaqt — boshida belgilanadigan kun (soniya); tanla(kunning boshi, soniya) — kun bosilganda
  const kunBoshi = d => new Date(d.getFullYear(), d.getMonth(), d.getDate()), bugun = kunBoshi(new Date()), belgi = vaqt ? +kunBoshi(new Date(vaqt * 1000)) : 0;
  const sigdir = d => (d > bugun ? bugun : d.getFullYear() < TQ_YIL ? new Date(TQ_YIL, 0, 1) : d);
  let k = sigdir(belgi ? new Date(belgi) : bugun), oylar = false;                    // k — kursor turgan kun; oylar — oy tanlanyapti
  const ot = d => { kmYop(true); tanla(Math.floor(d / 1000)); };
  const oyga = (y, o) => sigdir(new Date(y, o, Math.min(k.getDate(), new Date(y, o + 1, 0).getDate())));       // 31-dan keyin 30 kunlik oyga o'tilsa — oxirgi kuni
  const sur = d => { k = oylar ? oyga(k.getFullYear(), k.getMonth() + d) : sigdir(new Date(k.getFullYear(), k.getMonth(), k.getDate() + d)); chiz(true); };
  const varaq = (d, fokus) => { k = oyga(k.getFullYear() + (oylar ? d : 0), k.getMonth() + (oylar ? 0 : d)); chiz(fokus); };
  const oldin = h('button', { type: 'button', class: 'ikon', onclick: () => varaq(-1) }, ikon('chap', 18));
  const keyin = h('button', { type: 'button', class: 'ikon', onclick: () => varaq(1) }, ikon('ong', 18));
  const sar = h('button', { type: 'button', class: 'tvs', onclick: () => { oylar = !oylar; chiz(true); } });
  const tor = h('div', { class: 'tvt' });
  const m = h('div', { class: 'tv', role: 'dialog', 'aria-label': "Sanaga o'tish" }, h('div', { class: 'tvh' }, oldin, sar, keyin), tor,
    h('div', { class: 'tvp' }, h('button', { type: 'button', class: 'tugma kichik', onclick: () => ot(0) }, 'Eng boshiga'), h('button', { type: 'button', class: 'tugma kichik', onclick: () => ot(bugun) }, 'Bugun')));
  function chiz(fokus) {
    const y = k.getFullYear(), o = k.getMonth(), yil = bugun.getFullYear();
    const katak = (d, matn, izoh, kl) => h('button', { type: 'button', class: kl || null, tabIndex: (oylar ? d.getMonth() === o : +d === +k) ? 0 : -1, disabled: d > bugun, 'data-k': kunKalit(d / 1000), 'aria-label': izoh,
      onclick: () => { if (oylar) { oylar = false; k = oyga(y, d.getMonth()); chiz(true); } else ot(d); } }, matn);
    sar.textContent = oylar ? String(y) : katta1(OYLAR[o]) + ' ' + y;
    sar.title = oylar ? 'Kunlarga qaytish' : 'Oy va yilni tanlash';
    oldin.title = oylar ? 'Oldingi yil' : 'Oldingi oy'; keyin.title = oylar ? 'Keyingi yil' : 'Keyingi oy';
    oldin.disabled = y === TQ_YIL && (oylar || !o); keyin.disabled = y === yil && (oylar || o === bugun.getMonth());
    tor.classList.toggle('oylar', oylar);
    if (oylar) tor.replaceChildren(...OYLAR.map((nom, i) => katak(new Date(y, i, 1), katta1(nom), nom + ' ' + y, i === o ? 'joriy' : '')));
    else {
      const bosh = (new Date(y, o, 1).getDay() + 6) % 7, n = new Date(y, o + 1, 0).getDate();
      tor.replaceChildren(...HAFTA.map(x => h('span', { class: 'tvk', title: x }, katta1(x.slice(0, 2)))), ...Array.from({ length: bosh }, () => h('span')),
        ...Array.from({ length: n }, (_, i) => { const d = new Date(y, o, i + 1); return katak(d, i + 1, i + 1 + '-' + OYLAR[o] + ' ' + y + ', ' + HAFTA[(bosh + i) % 7], [+d === +bugun ? 'bugun' : '', +d === belgi ? 'joriy' : ''].join(' ').trim()); }));
    }
    if (fokus) tor.querySelector('[tabindex="0"]').focus();
  }
  m.addEventListener('keydown', e => {
    const s = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: oylar ? -3 : -7, ArrowDown: oylar ? 3 : 7 }[e.key];
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    if (s) sur(s);
    else if (e.key === 'PageUp' || e.key === 'PageDown') varaq(e.key === 'PageUp' ? -1 : 1, true);
    else if (e.key === 'Home' || e.key === 'End') { const y = k.getFullYear(), o = k.getMonth(); k = oylar ? oyga(y, e.key === 'Home' ? 0 : 11) : sigdir(new Date(y, e.key === 'Home' ? o : o + 1, e.key === 'Home' ? 1 : 0)); chiz(true); }
    else if (e.key === 'Escape') { if (oylar) { oylar = false; chiz(true); } else kmYop(true); }
    else if (e.key === 'Tab') { const r = [...m.querySelectorAll('button')].filter(b => !b.disabled && b.tabIndex >= 0), i = r.indexOf(document.activeElement); r[(i + (e.shiftKey ? -1 : 1) + r.length) % r.length].focus(); }
    else return;
    e.preventDefault(); e.stopPropagation();
  });
  chiz();
  kmParda(m);
  const r = joy.getBoundingClientRect();
  kmJoy(m, Math.max(6, r.left + r.width / 2 - m.offsetWidth / 2), r.bottom + 6, r.right, r.top - 6);
  tor.querySelector('[tabindex="0"]').focus({ preventScroll: true });
}

// ---------------------------------------------------------------- o'ng tugma: matn maydoni, havola va belgilangan matn
// Brauzerning tayyor menyusi Windows tilida ochiladi. Suhbat, xabar va bo'limlarning o'z menyusi bor, qolgan joylarda shu ishlaydi.
const MAYDON_TUR = /^(text|search|password|url|tel|email)$/;
const BEZAK_BAND = [['b', 'Qalin', 'Ctrl+B'], ['i', 'Qiya', 'Ctrl+I'], ['u', 'Tagi chizilgan', 'Ctrl+U'], ['s', 'Usti chizilgan', 'Ctrl+Shift+X'], ['c', 'Kod', 'Ctrl+Shift+M'], ['y', 'Yashirin', 'Ctrl+Shift+P'], ['q', 'Iqtibos', 'Ctrl+Shift+.']];
function havolaBandlar(e) {
  // havola ustida: ochish va nusxa olish (yuklab olinadigan fayl havola hisoblanmaydi)
  const a = e.closest && e.closest('a[href]:not([download])');
  return a ? [{ ik: 'havola', t: 'Havolani ochish', fn: () => a.click() }, { ik: 'nusxa', t: 'Havoladan nusxa olish', fn: () => nusxa(a.href) }] : [];
}
function maydonBandlar(m) {
  const b = m._amal, yop = m.readOnly || m.disabled, parol = m.type === 'password', belgi = b ? b.tanlangan() : m.selectionStart !== m.selectionEnd;
  const bajar = x => () => { m.focus({ preventScroll: true }); document.execCommand(x); };
  return [
    belgi && !yop && !parol ? { ik: 'qaychi', t: 'Kesib olish', kl: 'Ctrl+X', fn: bajar('cut') } : null,
    belgi && !parol ? { ik: 'nusxa', t: 'Nusxa olish', kl: 'Ctrl+C', fn: bajar('copy') } : null,
    yop ? null : { ik: 'joyla', t: "Qo'yish", kl: 'Ctrl+V', fn: () => joyla(m) },
    b && belgi && !yop ? { ik: 'bezak', t: 'Bezak', ich: [...BEZAK_BAND.map(([x, t, kl]) => ({ t, kl, fn: () => b.bezakla(x) })), { t: 'Havola…', kl: 'Ctrl+K', fn: b.havola }, '-', { t: 'Bezaksiz', kl: 'Ctrl+Shift+N', fn: () => b.bezakla('') }] } : null,
    m.value ? { ik: 'hammasi', t: 'Hammasini belgilash', kl: 'Ctrl+A', fn: () => { m.focus({ preventScroll: true }); if (b) b.hammasi(); else m.select(); } } : null, '-',
    !yop && (b ? b.orqaga() : document.queryCommandEnabled('undo')) ? { ik: 'ortga', t: 'Yozganini bekor qilish', kl: 'Ctrl+Z', fn: b ? () => b.qadam(-1) : bajar('undo') } : null,
    !yop && (b ? b.oldinga() : document.queryCommandEnabled('redo')) ? { ik: 'qayta', t: 'Qaytarish', kl: 'Ctrl+Y', fn: b ? () => b.qadam(1) : bajar('redo') } : null];
}
async function joyla(m) {
  // nusxa olinganini qo'yish. Ilova oynasida Ctrl+V ning o'zi bosiladi (Explorer'dan nusxa olingan fayl ham qo'yiladi), brauzerda — faqat matn
  m.focus({ preventScroll: true });
  if (qobiq) { qobiq.postMessage({ tur: 'qoy' }); return; }
  try {
    const t = await navigator.clipboard.readText();
    if (m._amal) m.dispatchEvent(new InputEvent('beforeinput', { inputType: 'insertFromPaste', data: t, bubbles: true, cancelable: true })); else document.execCommand('insertText', false, t);
  } catch (e) { xabarBer("Brauzer nusxa olinganini o'qishga ruxsat bermadi. Ctrl+V ni bosing."); }
}
function ongMenyu(e) {
  if (e.defaultPrevented) return;                          // bosilgan joyning o'z menyusi ochildi
  e.preventDefault();
  const m = e.target.closest('input, textarea, .matnq'), tn = window.getSelection();
  if (m && (m.tagName !== 'INPUT' || MAYDON_TUR.test(m.type))) { kmenyu(e, maydonBandlar(m)); return; }
  const matn = tn && !tn.isCollapsed && tn.containsNode(e.target, true) ? tn.toString().trim() : '';
  kmenyu(e, [matn ? { ik: 'nusxa', t: 'Nusxa olish', kl: 'Ctrl+C', fn: () => nusxa(matn) } : null, ...havolaBandlar(e.target)]);
}

// ---------------------------------------------------------------- diagrammalar (SVG; ranglar va qoidalar oyna.css da)
let dgRoyxat = [];
const dgHol = new Set();        // «Jadval» ko'rinishi yoqilgan kartalar
const dgKuzat = new ResizeObserver(yoz => requestAnimationFrame(() => {
  for (const y of yoz) {
    const d = dgRoyxat.find(x => x.q === y.target);
    if (d && d.q.isConnected && Math.abs(d.w - d.q.clientWidth) > 1) dgChiz(d);
  }
}));
function dgTozala() { dgKuzat.disconnect(); dgRoyxat = []; }
function shkala(maks) {
  // o'q uchun «yumaloq» qadam: 0 … maks orasida 4 tacha chiziq
  if (maks <= 4) return { maks: Math.max(1, maks), qadam: 1 };
  const xom = maks / 4, daraja = Math.pow(10, Math.floor(Math.log10(xom))), k = xom / daraja;
  const q = Math.max(1, Math.ceil((k <= 1 ? 1 : k <= 2 ? 2 : k <= 5 ? 5 : 10) * daraja));
  return { maks: Math.ceil(maks / q) * q, qadam: q };
}
function ustunYol(x, y, w, yo) {
  // ustun: uchi 4px yumaloq, asosi to'g'ri
  const r = Math.min(4, w / 2, yo - y);
  return `M${x},${yo}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${yo}Z`;
}
function dgQosh(q, o) {
  const d = { q, o, w: 0, faol: -1, faolQoy: null };
  dgRoyxat.push(d);
  q.setAttribute('role', 'group');
  q.setAttribute('aria-label', o.nom + ". O'q tugmalari bilan qiymatlarni ko'rish mumkin.");
  q.addEventListener('keydown', e => {
    const n = o.x.length;
    if (!d.faolQoy || !n) return;
    let i = d.faol;
    if (e.key === 'Escape') {           // avval maslahat oynachasi yopiladi, sahifa emas
      if (i >= 0) { e.stopPropagation(); d.faolQoy(-1); }
      return;
    }
    if (e.key === 'ArrowLeft') i = i < 0 ? n - 1 : Math.max(0, i - 1);
    else if (e.key === 'ArrowRight') i = i < 0 ? n - 1 : Math.min(n - 1, i + 1);
    else if (e.key === 'Home') i = 0;
    else if (e.key === 'End') i = n - 1;
    else return;
    e.preventDefault();
    d.faolQoy(i);
  });
  q.addEventListener('focus', () => { if (d.faolQoy && d.faol < 0 && q.matches(':focus-visible')) d.faolQoy(o.x.length - 1); });
  q.addEventListener('blur', () => { if (d.faolQoy) d.faolQoy(-1); });
  dgKuzat.observe(q);
}
function dgChiz(d) {
  const o = d.o, n = o.x.length, chiziqli = o.tur === 'chiziq';
  const W = Math.max(240, Math.floor(d.q.clientWidth)), H = o.h || 196;
  d.w = d.q.clientWidth;
  const sh = shkala(Math.max(1, ...o.seriyalar.map(sr => Math.max(0, ...sr.v))));
  const bel = [];
  for (let t = 0; t <= sh.maks + 1e-9; t += sh.qadam) bel.push(t);
  const yFmt = sh.maks >= 10000 ? ixcham : son;
  const eni = t => String(t).length * 6.4;
  const mL = 12 + Math.max(...bel.map(t => eni(yFmt(t)))), mT = 18, mB = 24;
  // chiziq uchidagi qiymatlar uchun o'ngda joy (ikki uch bir-biriga yaqin bo'lsa yozilmaydi)
  const uchlar = chiziqli ? o.seriyalar.map(sr => sr.v[n - 1]) : [];
  const ph = H - mT - mB, Y = v => mT + ph - (v / sh.maks) * ph;
  const uchYoz = chiziqli && (uchlar.length < 2 || Math.abs(Y(uchlar[0]) - Y(uchlar[1])) >= 15);
  const mR = uchYoz ? 14 + Math.max(...uchlar.map(v => eni(son(v)))) : 12;
  const pw = Math.max(40, W - mL - mR), band = pw / n, X = i => mL + band * (i + 0.5);
  const svg = sv('svg', { class: 'dgs', width: W, height: H, viewBox: `0 0 ${W} ${H}`, 'aria-hidden': 'true' });
  for (const t of bel) {
    if (t) svg.append(sv('line', { class: 'tor', x1: mL, x2: mL + pw, y1: Math.round(Y(t)) + 0.5, y2: Math.round(Y(t)) + 0.5 }));
    svg.append(sv('text', { class: 'ybel', x: mL - 7, y: Y(t), dy: '0.32em', 'text-anchor': 'end' }, yFmt(t)));
  }
  // X o'qi yozuvlari: bir-biriga tegmaydigan qadam bilan, oxirgisidan boshlab
  const xeni = Math.max(...o.x.map(eni)) + 14;
  const qadam = o.xqadam || Math.max(1, Math.ceil(xeni / band));
  for (let i = o.xqadam ? 0 : n - 1; i >= 0 && i < n; i += o.xqadam ? qadam : -qadam) {
    const x = Math.max(mL + xeni / 2 - 8, Math.min(mL + pw - xeni / 2 + 8, X(i)));
    svg.append(sv('text', { class: 'xbel', x, y: H - 7, 'text-anchor': 'middle' }, o.x[i]));
  }
  const slot = sv('rect', { class: 'slot', y: mT, height: ph, width: Math.max(1, band), visibility: 'hidden' });
  const kesim = sv('line', { class: 'kesim', y1: mT, y2: mT + ph, visibility: 'hidden' });
  const ustunlar = [], nuqtalar = [];
  if (chiziqli) {
    svg.append(sv('line', { class: 'asos', x1: mL, x2: mL + pw, y1: mT + ph + 0.5, y2: mT + ph + 0.5 }), kesim);
    o.seriyalar.forEach(sr => {
      const nq = sr.v.map((v, i) => X(i).toFixed(1) + ',' + Y(v).toFixed(1));
      const m = o.chala ? n - 1 : n;          // hali tugamagan oxirgi bo'lakka boradigan qism uzuq chiziq bilan chiziladi
      if (m > 1) svg.append(sv('path', { class: 'chz ' + sr.cls, d: 'M' + nq.slice(0, m).join('L') }));
      if (o.chala && n > 1) svg.append(sv('path', { class: 'chz uzuq ' + sr.cls, d: 'M' + nq[n - 2] + 'L' + nq[n - 1] }));
      svg.append(sv('circle', { class: 'nuqta ' + sr.cls, cx: X(n - 1), cy: Y(sr.v[n - 1]), r: 4 }));
      if (uchYoz) svg.append(sv('text', { class: 'dbel', x: X(n - 1) + 9, y: Y(sr.v[n - 1]), dy: '0.32em' }, son(sr.v[n - 1])));
    });
    o.seriyalar.forEach(sr => { const c = sv('circle', { class: 'nuqta ' + sr.cls, r: 4, visibility: 'hidden' }); nuqtalar.push(c); svg.append(c); });
  } else {
    svg.append(slot);
    const sr = o.seriyalar[0];
    const bw = band >= 5 ? Math.min(24, band - 2) : Math.max(1, band * 0.8);     // ≤ 24px, orasida 2px bo'shliq
    sr.v.forEach((v, i) => {
      if (!(v > 0)) { ustunlar.push(null); return; }
      const y = Math.min(Y(v), mT + ph - 1.5);
      const u = sv('path', { class: 'ust ' + sr.cls + (o.chala && i === n - 1 ? ' chala' : ''),
        d: ustunYol(+(X(i) - bw / 2).toFixed(1), +y.toFixed(1), +bw.toFixed(1), mT + ph) });
      ustunlar.push(u);
      svg.append(u);
    });
    svg.append(sv('line', { class: 'asos', x1: mL, x2: mL + pw, y1: mT + ph + 0.5, y2: mT + ph + 0.5 }));
    if (o.belgila) {            // faqat eng balandi ustiga qiymati yoziladi
      const m = Math.max(...sr.v), im = sr.v.lastIndexOf(m);
      if (m > 0) svg.append(sv('text', { class: 'dbel', x: Math.max(mL + 14, Math.min(mL + pw - 14, X(im))), y: Y(m) - 6, 'text-anchor': 'middle' }, son(m)));
    }
  }
  const tip = h('div', { class: 'dgt', hidden: true });
  d.faol = -1;
  d.faolQoy = i => {
    d.faol = i;
    if (i < 0) {
      tip.hidden = true;
      slot.setAttribute('visibility', 'hidden'); kesim.setAttribute('visibility', 'hidden');
      nuqtalar.forEach(c => c.setAttribute('visibility', 'hidden'));
      svg.classList.remove('hov');
      ustunlar.forEach(u => u && u.classList.remove('faol'));
      return;
    }
    if (chiziqli) {
      kesim.setAttribute('x1', X(i)); kesim.setAttribute('x2', X(i)); kesim.setAttribute('visibility', 'visible');
      nuqtalar.forEach((c, j) => { c.setAttribute('cx', X(i)); c.setAttribute('cy', Y(o.seriyalar[j].v[i])); c.setAttribute('visibility', 'visible'); });
    } else {
      slot.setAttribute('x', mL + band * i); slot.setAttribute('visibility', 'visible');
      svg.classList.add('hov');
      ustunlar.forEach((u, j) => u && u.classList.toggle('faol', j === i));
    }
    // maslahat oynachasi: avval qiymat, keyin nomi; nomlar begona ma'lumot bo'lishi mumkin — faqat matn sifatida
    tip.replaceChildren(h('div', { class: 'dgts' }, o.toliq[i]),
      ...o.seriyalar.map(sr => h('div', { class: 'dgtq' }, h('i', { class: 'kalit ' + sr.cls + (chiziqli ? ' chz' : '') }), h('b', null, son(sr.v[i])), h('span', null, sr.nom))));
    tip.hidden = false;
    const tw = tip.offsetWidth, x = X(i);
    tip.style.left = Math.round(x + 14 + tw > W ? Math.max(0, x - 14 - tw) : x + 14) + 'px';
  };
  svg.append(sv('rect', { class: 'tut', x: mL, y: 0, width: pw, height: H - mB + 6,
    onpointermove: e => {
      const r = svg.getBoundingClientRect();
      const i = Math.max(0, Math.min(n - 1, Math.floor((e.clientX - r.left - mL) / band)));
      if (i !== d.faol) d.faolQoy(i);
    },
    onpointerleave: () => d.faolQoy(-1) }));
  d.q.replaceChildren(svg, tip);
}
function dgJadval(o) {
  // diagrammaning jadval ko'rinishi (eng yangisi tepada)
  return h('div', { class: 'dgjq', tabIndex: 0 }, h('table', { class: 'dgj' },
    h('thead', null, h('tr', null, h('th', null, o.xnom || 'Davr'), o.seriyalar.map(sr => h('th', null, sr.nom)))),
    h('tbody', null, o.x.map((_, i) => o.x.length - 1 - i).map(i =>
      h('tr', null, h('td', null, o.toliq[i]), o.seriyalar.map(sr => h('td', null, son(sr.v[i]))))))));
}
function karta(id, sarlavha, izoh, o, eslatma) {
  const jadval = dgHol.has(id);
  const tana = h('div', { class: 'ktana' });
  o.nom = sarlavha;
  const bosh = !o.x.length || o.seriyalar.every(sr => sr.v.every(v => !v));
  const bitta = !bosh && o.x.length === 1;       // bitta ustunli diagramma chizilmaydi — sonning o'zi yetarli
  // «hali tugamagan» izohi faqat diagramma chizilganda kerak (jadvalda bu qator nomida yozilgan)
  const izohlar = [eslatma, !bosh && !bitta && !jadval ? o.chalaIzoh : null].filter(Boolean).join(' ');
  const k = h('section', { class: 'karta' },
    h('div', { class: 'kbosh2' }, h('div', null, h('h3', null, sarlavha), izoh ? h('p', null, izoh) : null),
      bosh || bitta ? null : h('button', { type: 'button', class: 'tugma kichik' + (jadval ? ' joriy' : ''), 'aria-pressed': String(jadval), title: "Sonlarni jadval ko'rinishida ko'rsatish",
        onclick: () => { if (jadval) dgHol.delete(id); else dgHol.add(id); statChiz(); } }, ikon('jadval', 15), 'Jadval')),
    o.seriyalar.length > 1 && !bosh && !bitta && !jadval ? h('div', { class: 'afsona' }, o.seriyalar.map(sr => h('span', null, h('i', { class: 'kalit ' + sr.cls + (o.tur === 'chiziq' ? ' chz' : '') }), sr.nom))) : null,
    tana, izohlar ? h('p', { class: 'keslatma' }, izohlar) : null);
  if (bosh) tana.append(h('div', { class: 'kbosh3' }, "Bu davrda ma'lumot yo'q."));
  else if (bitta) tana.append(h('div', { class: 'kbitta' }, h('small', null, o.toliq[0]),
    o.seriyalar.map(sr => h('div', null, h('b', null, son(sr.v[0])), ' ' + sr.nom.toLowerCase()))));
  else if (jadval) tana.append(dgJadval(o));
  else { const q = h('div', { class: 'dg', tabIndex: 0 }); tana.append(q); dgQosh(q, o); }
  return k;
}
function tqator(nom, qiymat, maks, onclick) {
  // tartiblangan gorizontal ustun: nom | ustun | son
  const i = h('i');
  i.style.width = Math.max(1.5, qiymat / maks * 100) + '%';
  return h(onclick ? 'button' : 'div', { type: onclick ? 'button' : null, class: 'tq', title: onclick ? 'Yozishmani ochish' : null, onclick },
    h('span', { class: 'tqn' }, nom), h('span', { class: 'tqy' }, i), h('span', { class: 'tqs' }, son(qiymat)));
}

// ---------------------------------------------------------------- statistika sahifasi
function statOch() {
  if (S.sahifa !== 'stat') statOldin = S.peer;
  mediaYop();
  Object.assign(S, { peer: null, suhbat: null, xabar: [], uzilgan: false, sahifa: 'stat', statXato: null, chek: null, javobga: null, tahrir: null, xtanlov: null });
  xabarEl = new Map();
  $('#ilova').classList.add('ochiq');
  royxatChiz();
  const m = $('#suhbat'), mn = S.men || {};
  m.className = 'suhbat statq';
  m.replaceChildren(
    h('header', { class: 'sbosh' },
      h('button', { type: 'button', class: 'ikon orqaga', title: "Ro'yxatga qaytish", onclick: () => $('#ilova').classList.remove('ochiq') }, ikon('orqaga', 20)),
      h('div', { class: 'sb1' }, h('div', { class: 'sbnom' }, h('b', null, 'Statistika')),
        h('div', { class: 'sbq' }, (mn.ism || 'Bot') + (mn.username ? ' · @' + mn.username : ''))),
      h('button', { type: 'button', class: 'ikon', title: 'Yopish (Esc)', onclick: statYop }, ikon('yop', 20))),
    h('div', { class: 'statb', id: 'statb' }));
  statChiz();
  statYukla();
}
function statYop() {
  S.sahifa = null;
  if (statOldin != null) { suhbatOch(statOldin); return; }     // oldin ochiq turgan suhbatga qaytamiz
  $('#ilova').classList.remove('ochiq');
  suhbatBosh();
}
async function statYukla() {
  const bot = S.bot, kun = S.davr, box = $('#statb');
  if (box) box.classList.add('yuk');
  try {
    const r = await api(`/api/stat?bot=${bot}&kun=${kun}`);
    if (S.bot !== bot || S.davr !== kun || S.sahifa !== 'stat') return;
    S.statd = r; S.statXato = null; statVaqt = Date.now();
    statChiz();
  } catch (e) {
    if (S.sahifa === 'stat' && S.bot === bot) {
      S.statXato = e.status === 404 ? 'Statistika uchun ilovani yangilang (qayta ishga tushiring).' : e.message;
      statChiz();
    }
  } finally {
    const b = $('#statb');
    if (b && S.davr === kun) b.classList.remove('yuk');
  }
}
function guruhla(rows) {
  // kunlik qatorlarni davr uzunligiga qarab kun / hafta / oy bo'yicha yig'adi
  const n = rows.length, tur = n <= 92 ? 'kun' : n <= 730 ? 'hafta' : 'oy', g = [];
  for (const k of rows) {
    const [y, m, dd] = k[0].split('-').map(Number);
    let kalit = k[0];
    if (tur === 'oy') kalit = k[0].slice(0, 7);
    else if (tur === 'hafta') kalit = kunKalit(new Date(y, m - 1, dd - ((new Date(y, m - 1, dd).getDay() + 6) % 7)).getTime() / 1000);
    let q = g.length && g[g.length - 1].kalit === kalit ? g[g.length - 1] : null;
    if (!q) { q = { kalit, bosh: k[0], oxir: k[0], v: [0, 0, 0] }; g.push(q); }
    q.oxir = k[0]; q.v[0] += k[1]; q.v[1] += k[2]; q.v[2] += k[3];
  }
  const qs = t => t.slice(8, 10) + '.' + t.slice(5, 7);
  const ts = t => Number(t.slice(8, 10)) + '-' + OYLAR[Number(t.slice(5, 7)) - 1] + ' ' + t.slice(0, 4);
  const oy = t => Number(t.slice(5, 7)) - 1;
  const toliq = g.map(q => tur === 'kun' ? ts(q.bosh) : tur === 'oy' ? OYLAR[oy(q.kalit)] + ' ' + q.kalit.slice(0, 4) : qs(q.bosh) + ' – ' + qs(q.oxir) + '.' + q.oxir.slice(0, 4));
  // qatorlar har doim bugungacha davom etadi, ya'ni oxirgi bo'lak (bugun, joriy hafta yoki oy) hali tugamagan
  if (toliq.length) toliq[toliq.length - 1] += ' — hali tugamagan';
  return { tur, birlik: { kun: 'kunma-kun', hafta: 'haftama-hafta', oy: 'oyma-oy' }[tur], xnom: { kun: 'Kun', hafta: 'Hafta', oy: 'Oy' }[tur],
    joriy: { kun: 'bugungi kun', hafta: 'joriy hafta', oy: 'joriy oy' }[tur],
    x: g.map(q => tur === 'oy' ? OYQ[oy(q.kalit)] + ' ' + q.kalit.slice(2, 4) : qs(q.bosh)), toliq,
    v: [0, 1, 2].map(i => g.map(q => q.v[i])) };
}
function kafel(nom, qiymat, eski, yaxshi, davrNom) {
  // eski — oldingi shunday davrdagi qiymat (ma'lum bo'lsa): farq foizda, yo'nalishi belgi va rang bilan
  let farq = null;
  if (eski) {
    const f = (qiymat - eski) / eski * 100, a = Math.abs(f);
    const matn = (f > 0 ? '▲ +' : '▼ −') + (a >= 10 ? Math.round(a) : a.toFixed(1).replace('.', ',')) + ' %';
    const cls = yaxshi == null || a < 0.05 ? '' : ((f > 0) === yaxshi ? ' yaxshi' : ' yomon');
    farq = h('div', { class: 'kfarq' + cls, title: 'Oldingi ' + davrNom + 'ning xuddi shu paytigacha: ' + son(eski) },
      a < 0.05 ? h('span', null, 'oldingi ' + davrNom + ' bilan bir xil') : [matn, h('span', null, ' oldingi ' + davrNom + 'ga nisbatan')]);
  }
  return h('div', { class: 'kafel' }, h('div', { class: 'kn' }, nom), h('div', { class: 'kq' }, son(qiymat)), farq);
}
function statChiz() {
  const box = $('#statb');
  if (!box) return;
  dgTozala();
  const d = S.statd;
  const filtr = h('div', { class: 'filtr', role: 'group', 'aria-label': 'Davr' }, DAVRLAR.map(([k, nom]) =>
    h('button', { type: 'button', class: 'seg' + (S.davr === k ? ' joriy' : ''), 'aria-pressed': String(S.davr === k),
      onclick: () => { if (S.davr === k) return; S.davr = k; localStorage.setItem('davr', k); statChiz(); statYukla(); } }, nom)));
  if (!d) {
    box.replaceChildren(h('div', { class: 'statich' }, h('div', { class: 'boshq' }, h('p', null, S.statXato || 'Hisoblanmoqda…'))));
    return;
  }
  const dv = d.davr || { kun: 0 }, qator = d.kunlar || [];
  const davrNom = (DAVRLAR.find(([k]) => k === dv.kun) || [0, ''])[1];
  const ichida = dv.kun_dan ? qator.filter(k => k[0] >= dv.kun_dan) : qator;
  const eski = dv.oldin || {};         // oldingi shunday davr: oxirgi kuni ham xuddi shu soatgacha olingan (teng solishtirish)
  const yig = (rows, i) => rows.reduce((a, k) => a + k[i], 0);
  const xKun = d.xabar_dan ? kunKalit(d.xabar_dan) : null;                       // xabarlar shu kundan beri ma'lum
  const odamBor = !!(dv.oldin_kun && qator.length && qator[0][0] <= dv.oldin_kun);  // oldingi davr to'liq ma'lummi
  const xabarBor = !!(dv.oldin_kun && xKun && xKun <= dv.oldin_kun);
  const xr = xKun ? ichida.filter(k => k[0] >= xKun) : [];
  const g1 = guruhla(ichida), g2 = guruhla(xr);
  const xEslatma = xKun && (!ichida.length || xKun > ichida[0][0])
    ? 'Xabarlar ' + kun(d.xabar_dan) + " dan beri yozib olingan — undan oldingilari bu hisobga kirmagan." : null;
  const top = d.top || [], til = d.til || [];
  const soat = d.soat || [];
  const hero = h('div', { class: 'hero' }, h('div', { class: 'heron' }, son(d.kishi)),
    h('div', { class: 'herot' }, 'kishi botga yozgan',
      h('small', null, [d.yozishmali != null && d.yozishmali < d.kishi ? son(d.yozishmali) + " kishining yozishmasi o'qilgan, qolganlari botning o'z ro'yxatidan" : null,
        d.guruh ? son(d.guruh) + ' guruh' : null, d.usernameli ? son(d.usernameli) + ' kishida @username bor' : null].filter(Boolean).join(' · '))));
  box.replaceChildren(h('div', { class: 'statich' },
    hero, filtr,
    h('div', { class: 'kpi' },
      kafel('Yangi odamlar', yig(ichida, 1), odamBor ? eski.yangi : null, true, davrNom),
      kafel('Yozgan odamlar', dv.yozgan || 0, xabarBor ? eski.yozgan : null, true, davrNom),
      kafel('Kelgan xabarlar', yig(xr, 2), xabarBor ? eski.kirgan : null, true, davrNom),
      kafel('Bot javoblari', yig(xr, 3), xabarBor ? eski.chiqqan : null, null, davrNom)),
    karta('yangi', 'Yangi odamlar', 'botga birinchi marta yozganlar, ' + g1.birlik,
      { tur: 'ustun', x: g1.x, toliq: g1.toliq, xnom: g1.xnom, chala: true,
        chalaIzoh: 'Och rangli oxirgi ustun — ' + g1.joriy + ', u hali tugamagan.',
        seriyalar: [{ nom: 'Yangi odamlar', cls: 'd1', v: g1.v[0] }], belgila: true }),
    karta('xabar', 'Xabarlar', 'odamlardan kelgani va bot javoblari, ' + g2.birlik,
      { tur: 'chiziq', x: g2.x, toliq: g2.toliq, xnom: g2.xnom, chala: true,
        chalaIzoh: 'Uzuq chiziq — ' + g2.joriy + ', u hali tugamagan.',
        seriyalar: [{ nom: 'Kelgan xabarlar', cls: 'd1', v: g2.v[1] }, { nom: 'Bot javoblari', cls: 'd2', v: g2.v[2] }] }, xEslatma),
    h('div', { class: 'ikki' },
      karta('soat', 'Qaysi soatda yozishadi', 'odamlar yozgan xabarlar, kun soati bo\'yicha',
        { tur: 'ustun', h: 264, x: soat.map((_, i) => String(i)), toliq: soat.map((_, i) => pad(i) + ':00 – ' + pad(i) + ':59'), xnom: 'Soat', xqadam: 3,
          seriyalar: [{ nom: 'Kelgan xabarlar', cls: 'd1', v: soat }], belgila: true }, xEslatma),
      h('section', { class: 'karta' },
        h('div', { class: 'kbosh2' }, h('div', null, h('h3', null, "Eng ko'p yozganlar"), h('p', null, "yozgan xabarlari soni bo'yicha"))),
        top.length ? h('div', { class: 'tqlar' }, top.map(t => tqator(ism(t), t.n_in, top[0].n_in, () => suhbatOch(t.peer))))
          : h('div', { class: 'kbosh3' }, "Bu davrda ma'lumot yo'q."))),
    til.length > 1 ? h('section', { class: 'karta' },
      h('div', { class: 'kbosh2' }, h('div', null, h('h3', null, 'Yangi odamlarning Telegram tili'), h('p', null, "ilova tili ma'lum bo'lganlar orasida"))),
      h('div', { class: 'tqlar' }, til.map(t => tqator(tilNom(t[0]), t[1], til[0][1])))) : null));
}

// ---------------------------------------------------------------- so'rovnoma
const SOROV = { savol: 300, variant: 100, izoh: 200, kam: 2, kop: 12 };       // Telegram chegaralari
function qoshMenyu(joy) {
  // yozish maydoni yonidagi «+»: matn va fayldan boshqa turdagi xabarlar
  if ($('#matn')) kmenyu(joy, [{ ik: 'sorov', t: "So'rovnoma…", fn: sorovOch }, { ik: 'stiker', t: 'Stiker…', fn: () => stikerOch() }, { ik: 'doira', t: 'Dumaloq video…', fn: dumaloqOch }]);
}
function sorovEl(i) {
  // yozishmadagi so'rovnoma: savol, variantlar va (Telegram bergan bo'lsa) ovozlar
  const v = Array.isArray(i.v) ? i.v : [], bor = v.some(q => q[1] != null), yig = v.reduce((s, q) => s + (q[1] || 0), 0);
  // eski yozuvlarda (2.7.0 dan oldin yig'ilgan) faqat savol bor: turi noma'lum — taxmin yozilmaydi
  const tur = [i.quiz ? 'Viktorina' : "So'rovnoma", !i.pid ? null : i.ochiq ? 'ochiq ovoz' : 'anonim', i.kop ? 'bir nechta javob' : null, i.yopiq ? 'yopilgan' : null].filter(Boolean).join(' · ');
  const jami = i.jami != null ? i.jami : bor ? yig : null;
  return h('div', { class: 'sorov' + (i.yopiq ? ' yopiq' : '') }, h('small', { class: 'sorovt' }, tur), h('b', { class: 'sorovs' }, i.q || ''),
    v.map((q, n) => {
      const togri = (i.togri || []).includes(n), foiz = bor && yig ? Math.round((q[1] || 0) * 100 / yig) : null, chiziq = h('i');
      chiziq.style.width = (foiz || 0) + '%';
      return h('div', { class: 'sorovv' + (togri ? ' togri' : '') }, chiziq,
        h('span', { class: 'sorovm' }, togri ? ikon('belgi', 14) : null, q[0] || ''),
        bor ? h('span', { class: 'sorovn' }, (foiz != null ? foiz + '% · ' : '') + son(q[1] || 0)) : null);
    }),
    i.izoh ? h('small', { class: 'sorovj' }, 'Izoh: ' + i.izoh) : null,
    jami != null ? h('small', { class: 'sorovj' }, jami ? son(jami) + ' kishi ovoz berdi' : 'Hali hech kim ovoz bermagan') : null);
}
function sorovOch() {
  // so'rovnoma tuzish: savol, 2–12 variant, anonim / bir nechta javob / viktorina. «Yuborish» bosilgandagina ketadi
  const bot = S.bot, peer = S.peer, s = S.suhbat;
  if (peer == null || !s || !$('#matn')) return;
  let ketyapti = false;
  const yop = () => { pardaYop(parda); qaytaFokus($('#matn')); };          // menyudan ochiladi (u yopilgan) — kursor yozish maydoniga qaytadi
  const xato = h('p', { class: 'srx', id: 'srx', role: 'alert', hidden: true });
  const xatoBer = (t, el) => { xato.textContent = t; xato.hidden = !t; if (el) el.focus(); };
  const savol = h('textarea', { id: 'srs', rows: 2, maxLength: SOROV.savol, placeholder: 'Savol' });
  const vq = h('div', { class: 'srvq', id: 'srvq' }), qosh = h('button', { type: 'button', class: 'tugma kichik', id: 'srqosh', onclick: () => variant('', true) }, "Variant qo'shish");
  const qatorlar = () => [...vq.children];
  const tartibla = () => {
    const q = qatorlar();
    q.forEach((e, n) => { e._m.placeholder = 'Variant ' + (n + 1); e._r.hidden = !viktorina.checked; e._o.hidden = q.length <= SOROV.kam; e._r.setAttribute('aria-label', (n + 1) + "-variant to'g'ri javob"); });
    qosh.disabled = q.length >= SOROV.kop;
    qosh.title = qosh.disabled ? "Ko'pi bilan " + SOROV.kop + ' ta variant' : '';
  };
  const variant = (matn, fokus) => {
    if (qatorlar().length >= SOROV.kop) return null;
    const m = h('input', { type: 'text', maxLength: SOROV.variant, value: matn, autocomplete: 'off' });
    const r = h('input', { type: 'radio', name: 'srt', title: "To'g'ri javob" });
    const o = h('button', { type: 'button', class: 'ikon', title: 'Variantni olib tashlash', onclick: () => { const q = qatorlar(), n = q.indexOf(e); e.remove(); tartibla(); (qatorlar()[Math.min(n, q.length - 2)] || e)._m.focus(); } }, ikon('yop', 16));
    const e = h('div', { class: 'srq' }, r, m, o);
    Object.assign(e, { _m: m, _r: r, _o: o });
    m.addEventListener('keydown', ev => {
      if (ev.key !== 'Enter' || ev.isComposing || ev.ctrlKey || ev.metaKey) return;
      ev.preventDefault();                               // Enter — keyingi variantga (oxirgisida — yangisi ochiladi)
      const q = qatorlar(), k = q[q.indexOf(e) + 1];
      if (k) k._m.focus(); else if (m.value.trim()) variant('', true);
    });
    vq.append(e); tartibla();
    if (fokus) m.focus();
    return e;
  };
  const katak = (id, matn, izoh, belgilangan, fn) => { const k = h('input', { type: 'checkbox', id, checked: belgilangan, onchange: fn || null });
    return [h('label', { class: 'katak' }, k, h('span', null, h('b', null, matn), izoh ? h('small', null, izoh) : null)), k]; };
  const [anonimL, anonim] = katak('sranon', 'Anonim ovoz berish', "Kim qaysi variantni tanlagani hech kimga ko'rinmaydi.", true);
  const [kopL, kop] = katak('srkop', 'Bir nechta javob tanlash mumkin', null, false);
  const izoh = h('input', { type: 'text', id: 'srizoh', maxLength: SOROV.izoh, placeholder: "Izoh (shart emas): noto'g'ri javob berganga ko'rinadi", autocomplete: 'off' });
  const izohq = h('div', { class: 'maydon', hidden: true }, izoh);
  const [vikL, viktorina] = katak('srvik', "Viktorina: bitta to'g'ri javob", "To'g'ri variantni yonidagi doiracha bilan belgilang.", false, () => {
    kop.disabled = viktorina.checked; if (viktorina.checked) kop.checked = false;
    izohq.hidden = !viktorina.checked; tartibla(); xatoBer('');
  });
  const yub = h('button', { type: 'button', class: 'tugma asosiy', id: 'sryub' }, 'Yuborish');
  const ket = async () => {
    if (ketyapti) return;
    const q = qatorlar().filter(e => e._m.value.trim()), var_ = q.map(e => e._m.value.trim().replace(/\s+/g, ' ')), t = savol.value.trim();
    if (!t) { xatoBer('Savolni yozing.', savol); return; }
    if (var_.length < SOROV.kam) { xatoBer('Kamida ' + SOROV.kam + ' ta variant yozing.', (qatorlar().find(e => !e._m.value.trim()) || qatorlar()[0])._m); return; }
    const takror = var_.findIndex((x, n) => var_.findIndex(y => y.toLowerCase() === x.toLowerCase()) !== n);
    if (takror >= 0) { xatoBer('«' + var_[takror] + '» varianti ikki marta yozilgan.', q[takror]._m); return; }
    const togri = viktorina.checked ? q.findIndex(e => e._r.checked) : null;
    if (togri === -1) { xatoBer("To'g'ri javobni belgilang: variant yonidagi doirachani bosing.", q[0]._r); return; }
    if (S.bot !== bot || S.peer !== peer) { yop(); return; }
    const j = S.javobga;
    ketyapti = true; yub.disabled = true; yub.textContent = 'Yuborilmoqda…'; xatoBer('');
    try {
      await api('/api/sorovnoma', { bot, peer, savol: t, variantlar: var_, anonim: anonim.checked, kop: kop.checked, togri, izoh: viktorina.checked ? izoh.value.trim() : null, javob: j ? j.id : null });
    } catch (e) { ketyapti = false; yub.disabled = false; yub.textContent = 'Yuborish'; xatoBer(e.message); return; }
    yop();
    if (S.bot !== bot || S.peer !== peer) return;
    if (j && S.javobga === j) javobQoy(null);
    S.chek = null;
    try { await (S.uzilgan ? suhbatOch(peer, null, true) : xabarYangila('past')); } catch (e) { xabarBer(e.message); }
  };
  yub.addEventListener('click', ket);
  const parda = h('div', { class: 'parda', id: 'srq', onkeydown: e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.isComposing) { e.preventDefault(); ket(); } } },
    h('div', { class: 'oyna sroyna', role: 'dialog', 'aria-label': "So'rovnoma" }, h('h3', null, "So'rovnoma"),
      h('div', { class: 'oynai' }, h('p', null, 'Kimga: ', h('b', null, ism(s)), S.javobga ? ' (javob tariqasida)' : ''),
        h('div', { class: 'maydon' }, savol), vq, h('div', { class: 'srqt' }, qosh), anonimL, kopL, vikL, izohq, xato),
      h('div', { class: 'oynat' }, h('button', { type: 'button', class: 'tugma', onclick: yop }, 'Bekor qilish'), yub)));
  parda._yop = yop;
  variant('', false); variant('', false);
  pardaOch(parda, savol);
}
async function sorovAmal(x, amal) {
  // «yop» — endi ovoz berib bo'lmaydi (qaytarilmaydi, shuning uchun so'raladi); «yangila» — natijani Telegram'dan bitta so'rov bilan oladi
  const bot = S.bot, peer = S.peer;
  if (amal === 'yop' && !await sora("So'rovnomani yopish", "Endi hech kim ovoz bera olmaydi, natija shu holatda qoladi. Buni qaytarib bo'lmaydi.",
    [['Bekor qilish', null], ['Yopish', 'ha', 'xavfli']])) return;
  try {
    await api('/api/sorovnoma_amal', { bot, peer, id: x.id, amal });
    if (S.bot === bot && S.peer === peer) await xabarYangila();
    xabarBer(amal === 'yop' ? "So'rovnoma yopildi" : 'Natija yangilandi', 2200);
  } catch (e) { xabarBer(e.message); }
}
// ---------------------------------------------------------------- stiker
// Botning o'z stikerlari bo'lmaydi: to'plam havolasi bilan qo'shiladi (ro'yxat ichki qismda saqlanadi), keyin undan tanlab yuboriladi
const stRasm = (bot, nom, id, katta) => `/api/stiker_rasm?bot=${bot}&toplam=${encodeURIComponent(nom)}&id=${id}` + (katta ? '&katta=1' : '');
async function stikerToplamQosh(x) {
  const bot = S.bot;
  try {
    const r = await api('/api/stiker', { bot, amal: 'qosh', xabar: x.id });
    if (S.bot !== bot) return;
    if ($('#matn')) stikerOch(r.nom); else xabarBer("To'plam qo'shildi", 2200);
  } catch (e) { xabarBer(e.message); }
}
function stikerOch(boshNom) {
  // stiker tanlash: tepada to'plamlar, pastda shu to'plamning stikerlari. Bosilsa — tanlanadi, «Yuborish» (yoki ikki marta bosish) — yuboradi
  const bot = S.bot, peer = S.peer, s = S.suhbat;
  if (peer == null || !s || !$('#matn')) return;
  let toplamlar = [], joriy = null, tanlangan = null, ketyapti = false, navbat = 0;
  const yop = () => { pardaYop(parda); qaytaFokus($('#matn')); };
  const shuYerda = () => parda.isConnected && S.bot === bot;
  const xato = h('p', { class: 'srx', id: 'stx', role: 'alert', hidden: true });
  const xatoBer = t => { xato.textContent = t; xato.hidden = !t; };
  const tabq = h('div', { class: 'bolimlar sttab', id: 'sttab' }), panja = h('div', { class: 'stpanja', id: 'stpanja' });
  const yub = h('button', { type: 'button', class: 'tugma asosiy', id: 'styub', disabled: true }, 'Yuborish');
  const olib = h('button', { type: 'button', class: 'tugma', id: 'stolib', hidden: true, onclick: () => toplamOlib() }, "To'plamni olib tashlash");
  const havola = h('input', { type: 'text', id: 'sthav', maxLength: 200, placeholder: "t.me/addstickers/… havolasi yoki to'plam nomi", autocomplete: 'off', spellcheck: false });
  const qosht = h('button', { type: 'button', class: 'tugma', id: 'stqosh' }, "Qo'shish");
  const qoshq = h('div', { class: 'stqosh', id: 'stqq', hidden: true },
    h('p', { class: 'sizoh' }, "Botlarda tayyor stikerlar bo'lmaydi. Telegram'da kerakli to'plamni oching, «Ulashish» havolasidan nusxa olib shu yerga qo'ying."),
    h('div', { class: 'stqator' }, havola, qosht));
  const tabChiz = () => {
    tabq.replaceChildren(...toplamlar.map(t => h('button', { type: 'button', class: t.nom === joriy ? 'joriy' : '', title: t.sarlavha + ' · ' + son(t.soni) + ' ta stiker', 'aria-pressed': String(t.nom === joriy),
      onclick: () => toplamOch(t.nom) }, h('span', { class: 'bln' }, t.sarlavha))),
      h('button', { type: 'button', id: 'styangi', class: !qoshq.hidden ? 'joriy' : '', title: "Stiker to'plami qo'shish", 'aria-pressed': String(!qoshq.hidden), onclick: () => qoshKor(qoshq.hidden) }, ikon('qosh', 14), h('span', { class: 'bln' }, "To'plam qo'shish")));
    olib.hidden = !joriy;
  };
  const qoshKor = kor => { qoshq.hidden = !kor; tabChiz(); if (kor) havola.focus(); };
  const tanla = (el, st) => {
    tanlangan = st;
    panja.querySelectorAll('.tanlangan').forEach(e => e.classList.remove('tanlangan'));
    if (el) el.classList.add('tanlangan');
    yub.disabled = !st || ketyapti;
  };
  const panjaChiz = (nom, stikerlar) => {
    tanla(null, null);
    panja.replaceChildren(...stikerlar.map(st => {
      const b = h('button', { type: 'button', class: 'stk', title: (st.emoji ? st.emoji + ' ' : '') + ({ anim: 'jonli stiker', video: 'video stiker' }[st.tur] || 'stiker'), 'aria-label': 'Stiker ' + (st.emoji || ''),
        onclick: () => tanla(b, st), ondblclick: () => { tanla(b, st); ket(); } });
      const em = () => h('span', { class: 'stkem' }, st.emoji || '🙂');
      if (st.rasm) {
        const img = h('img', { alt: st.emoji || '', loading: 'lazy', src: stRasm(bot, nom, st.id) });
        img.addEventListener('error', () => img.replaceWith(em()));
        b.append(img);
      } else b.append(em());
      if (st.tur !== 'rasm') b.append(h('span', { class: 'stkt' }, st.tur === 'anim' ? 'jonli' : 'video'));
      return b;
    }));
    panja.scrollTop = 0;
  };
  const toplamOch = async nom => {
    const n = ++navbat;
    joriy = nom; qoshq.hidden = true; xatoBer(''); tabChiz(); tanla(null, null);
    panja.classList.remove('bosh');
    panja.replaceChildren(h('p', { class: 'stbosh' }, 'Yuklanmoqda…'));
    try {
      const r = await api(`/api/stiker?bot=${bot}&toplam=${encodeURIComponent(nom)}`);
      if (n !== navbat || !shuYerda()) return;
      panjaChiz(r.nom, r.stikerlar);
    } catch (e) {
      if (n !== navbat || !shuYerda()) return;
      panja.replaceChildren(h('p', { class: 'stbosh' }, "To'plam ochilmadi."));
      xatoBer(e.message);
    }
  };
  const boshHolat = () => {
    // to'plam yo'q: qo'shish maydoni ochiq turadi
    joriy = null; ++navbat; tanla(null, null);
    panja.classList.add('bosh');
    panja.replaceChildren(h('p', { class: 'stbosh' }, "Hali stiker to'plami qo'shilmagan."));
    qoshq.hidden = false; tabChiz();
  };
  const toplamQosh = async () => {
    const t = havola.value.trim();
    if (!t) { havola.focus(); return; }
    qosht.disabled = true; xatoBer('');
    try {
      const r = await api('/api/stiker', { bot, amal: 'qosh', nom: t });
      if (!shuYerda()) return;
      toplamlar = r.toplamlar; havola.value = '';
      await toplamOch(r.nom);
    } catch (e) { if (shuYerda()) { xatoBer(e.message); havola.focus(); } }
    qosht.disabled = false;
  };
  async function toplamOlib() {
    const t = toplamlar.find(q => q.nom === joriy);
    if (!t || !await sora("To'plamni olib tashlash", '«' + t.sarlavha + "» shu ilovadagi ro'yxatdan olinadi. Telegram'dagi to'plamning o'ziga tegilmaydi, keyin qayta qo'shsa bo'ladi.",
      [['Bekor qilish', null], ['Olib tashlash', 'ha', 'xavfli']]) || !shuYerda()) return;
    try {
      const r = await api('/api/stiker', { bot, amal: 'ochir', nom: t.nom });
      if (!shuYerda()) return;
      toplamlar = r.toplamlar;
      if (toplamlar.length) await toplamOch(toplamlar[0].nom); else boshHolat();
    } catch (e) { if (shuYerda()) xatoBer(e.message); }
  }
  const ket = async () => {
    if (ketyapti || !tanlangan || !joriy) return;
    if (S.bot !== bot || S.peer !== peer) { yop(); return; }
    const j = S.javobga;
    ketyapti = true; yub.disabled = true; yub.textContent = 'Yuborilmoqda…'; xatoBer('');
    try {
      await api('/api/stiker', { bot, amal: 'yubor', peer, toplam: joriy, id: tanlangan.id, javob: j ? j.id : null });
    } catch (e) { ketyapti = false; yub.textContent = 'Yuborish'; yub.disabled = !tanlangan; if (shuYerda()) xatoBer(e.message); return; }
    yop();
    if (S.bot !== bot || S.peer !== peer) return;
    if (j && S.javobga === j) javobQoy(null);
    S.chek = null;
    try { await (S.uzilgan ? suhbatOch(peer, null, true) : xabarYangila('past')); } catch (e) { xabarBer(e.message); }
  };
  yub.addEventListener('click', ket);
  qosht.addEventListener('click', toplamQosh);
  havola.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); e.stopPropagation(); toplamQosh(); } });
  const parda = h('div', { class: 'parda', id: 'stq', onkeydown: e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.isComposing) { e.preventDefault(); ket(); } } },
    h('div', { class: 'oyna keng stoyna', role: 'dialog', 'aria-label': 'Stiker' }, h('h3', null, 'Stiker'),
      h('div', { class: 'oynai' }, h('p', null, 'Kimga: ', h('b', null, ism(s)), S.javobga ? ' (javob tariqasida)' : ''),
        tabq, qoshq, panja, xato),
      h('div', { class: 'oynat' }, olib, h('span', { class: 'bosh' }), h('button', { type: 'button', class: 'tugma', onclick: yop }, 'Bekor qilish'), yub)));
  parda._yop = yop;
  pardaOch(parda);
  panja.replaceChildren(h('p', { class: 'stbosh' }, 'Yuklanmoqda…'));
  yub.focus();
  (async () => {
    try {
      const r = await api('/api/stiker?bot=' + bot);
      if (!shuYerda()) return;
      toplamlar = r.toplamlar;
      const t = toplamlar.find(q => boshNom && q.nom.toLowerCase() === boshNom.toLowerCase()) || toplamlar[0];
      if (t) await toplamOch(t.nom); else { boshHolat(); havola.focus(); }
    } catch (e) { if (shuYerda()) { panja.replaceChildren(h('p', { class: 'stbosh' }, "Ro'yxat ochilmadi.")); xatoBer(e.message); } }
  })();
}
// ---------------------------------------------------------------- dumaloq video (video xabar)
// Telegram dumaloq qilib faqat kvadrat, bir daqiqadan oshmaydigan MP4 ni ko'rsatadi. Uni shu oynaning o'zi tayyorlaydi: video fayl
// yoki kamera tasviri markazidan kvadrat qilib kesilib, qaytadan yozib olinadi (haqiqiy vaqtda: 30 soniyali video 30 soniyada tayyor).
const DV = { tomon: 384, uzun: 60, kam: 1, bit: 1000000, ovoz: 64000, kadr: 30, sora: 5, ochish: 15000, tin: 400 };
const DV_TUR = ['video/mp4;codecs=avc1.42E01E,mp4a.40.2', 'video/mp4;codecs=avc1,mp4a.40.2', 'video/mp4'];
const dvTur = () => (window.MediaRecorder && DV_TUR.find(t => MediaRecorder.isTypeSupported(t))) || null;
function mp4Yaxlit(a) {
  // MediaRecorder «bo'lakli» MP4 beradi: har bir-ikki soniyaning o'z jadvali bor (moof), umumiy jadval esa bo'sh. Uni har qanday
  // ilova bexato o'ynaydigan oddiy MP4 ga aylantiradi: boshida bitta to'liq jadval (moov), keyin kadrlarning o'zi (mdat).
  // Qaytaradi: { qism: [Uint8Array…], dur: soniya, w, h }. Kadrlar qayta siqilmaydi, faqat joyi va jadvali o'zgaradi.
  const dv = new DataView(a.buffer, a.byteOffset, a.byteLength), xato = () => new Error('mp4');
  const u32 = p => dv.getUint32(p), u64 = p => dv.getUint32(p) * 4294967296 + dv.getUint32(p + 4);
  const nom = p => String.fromCharCode(a[p], a[p + 1], a[p + 2], a[p + 3]);
  const qutilar = (bosh, oxir) => {
    const r = [];
    for (let p = bosh; p + 8 <= oxir;) {
      let n = u32(p), m = p + 8;
      if (n === 1) { n = u64(p + 8); m = p + 16; } else if (n === 0) n = oxir - p;
      if (n < m - p || p + n > oxir) throw xato();
      r.push({ t: nom(p + 4), b: p, m, o: p + n });
      p += n;
    }
    return r;
  };
  const ich = q => qutilar(q.m, q.o), top = (r, t) => { const q = r.find(x => x.t === t); if (!q) throw xato(); return q; };
  const ust = qutilar(0, a.length), moov = ich(top(ust, 'moov')), moof = ust.filter(q => q.t === 'moof');
  // vaqt o'lchovi va uzunlik: 0-versiyada 32, 1-versiyada 64 bitli
  const olchov = q => u32(q.m + (a[q.m] === 1 ? 20 : 12));
  const iz = {};
  for (const t of moov.filter(q => q.t === 'trak')) {
    const tq = ich(t), tk = top(tq, 'tkhd'), md = ich(top(tq, 'mdia')), mh = top(md, 'mdhd'), mi = ich(top(md, 'minf')), sb = ich(top(mi, 'stbl'));
    const id = u32(tk.m + (a[tk.m] === 1 ? 20 : 12)), hd = top(md, 'hdlr');
    iz[id] = { id, tur: nom(hd.m + 8), w: u32(tk.o - 8), h: u32(tk.o - 4), olchov: olchov(mh), til: a.subarray(mh.o - 4, mh.o - 2), hdlr: a.subarray(hd.b, hd.o),
      bosh: mi.filter(q => q.t === 'vmhd' || q.t === 'smhd' || q.t === 'dinf').map(q => a.subarray(q.b, q.o)), stsd: (q => a.subarray(q.b, q.o))(top(sb, 'stsd')),
      dur: [], hajm: [], kalit: [], surilish: [], bolak: [], kech: null, sdur: 0, shajm: 0, sbayroq: 0 };
  }
  if (!moof.length) return null;                               // bo'laklanmagan: o'zgartirishga hojat yo'q
  const mvex = moov.find(q => q.t === 'mvex');
  for (const q of mvex ? ich(mvex).filter(x => x.t === 'trex') : []) {
    const z = iz[u32(q.m + 4)];
    if (z) { z.sdur = u32(q.m + 12); z.shajm = u32(q.m + 16); z.sbayroq = u32(q.m + 20); }
  }
  const tartib = [];                                           // kadr to'plamlari — faylda kelgan tartibida
  for (const mf of moof) {
    let keyingi = mf.b;                                        // «oldingi to'plam tugagan joy» (eski qoida bo'yicha yozilgan fayllar uchun)
    for (const tf of ich(mf).filter(q => q.t === 'traf')) {
      const tq = ich(tf), th = top(tq, 'tfhd'), bayroq = u32(th.m) & 0xffffff, z = iz[u32(th.m + 4)];
      if (!z) continue;
      let p = th.m + 8, asos = mf.b, sdur = z.sdur, shajm = z.shajm, sbayroq = z.sbayroq;
      if (bayroq & 1) { asos = u64(p); p += 8; } else if (!(bayroq & 0x20000)) asos = keyingi;
      if (bayroq & 2) p += 4;
      if (bayroq & 8) { sdur = u32(p); p += 4; }
      if (bayroq & 0x10) { shajm = u32(p); p += 4; }
      if (bayroq & 0x20) { sbayroq = u32(p); p += 4; }
      const td = tq.find(q => q.t === 'tfdt');
      if (z.kech === null) z.kech = td ? (a[td.m] === 1 ? u64(td.m + 4) : u32(td.m + 4)) : 0;
      let joy = asos;
      for (const tr of tq.filter(q => q.t === 'trun')) {
        const b = u32(tr.m) & 0xffffff, v = a[tr.m], soni = u32(tr.m + 4);
        let s = tr.m + 8, birinchi = null;
        if (b & 1) { joy = asos + dv.getInt32(s); s += 4; }
        if (b & 4) { birinchi = u32(s); s += 4; }
        const boshi = joy;
        for (let i = 0; i < soni; i++) {
          let d = sdur, hj = shajm, by = i === 0 && birinchi !== null ? birinchi : sbayroq, sur = 0;
          if (b & 0x100) { d = u32(s); s += 4; }
          if (b & 0x200) { hj = u32(s); s += 4; }
          if (b & 0x400) { by = u32(s); s += 4; }
          if (b & 0x800) { sur = v ? dv.getInt32(s) : u32(s); s += 4; }
          if (s > tr.o) throw xato();
          z.dur.push(d); z.hajm.push(hj); z.kalit.push(!(by & 0x10000)); z.surilish.push(sur);
          joy += hj;
        }
        if (joy > a.length) throw xato();
        if (soni) { const t = { z, joy: boshi, hajm: joy - boshi, soni }; z.bolak.push(t); tartib.push(t); }
      }
      keyingi = joy;
    }
  }
  const izlar = Object.values(iz).filter(z => z.dur.length), video = izlar.find(z => z.tur === 'vide');
  if (!video) throw xato();
  // --- yozish
  const be = (n, ...qiymat) => { const r = new Uint8Array(n * qiymat.length), d = new DataView(r.buffer); qiymat.forEach((x, i) => (n === 4 ? d.setUint32(i * 4, x >>> 0) : d.setUint16(i * 2, x))); return r; };
  const quti = (t, ...ichi) => {
    const qm = ichi.flat(Infinity), n = qm.reduce((s, x) => s + x.length, 8), r = new Uint8Array(n);
    new DataView(r.buffer).setUint32(0, n);
    for (let i = 0; i < 4; i++) r[4 + i] = t.charCodeAt(i);
    let p = 8;
    for (const x of qm) { r.set(x, p); p += x.length; }
    return r;
  };
  const nol = n => new Uint8Array(n), matn = t => Uint8Array.from(t, c => c.charCodeAt(0));
  const MATRITSA = be(4, 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000);
  const KINO = 1000;                                           // butun faylning vaqt o'lchovi: millisoniya
  for (const z of izlar) {
    if (!z.olchov) throw xato();
    z.jami = z.dur.reduce((s, x) => s + x, 0);
  }
  // kompyuter band bo'lib oxirgi kadrlar chizilmay qolsa, tasvir ovozdan oldin tugaydi: oxirgi kadr ovoz tugaguncha ko'rinib turadi
  const tugashi = z => ((z.kech || 0) + z.jami) / z.olchov, oxiri = Math.max(...izlar.map(tugashi));
  const yetmagan = Math.floor((oxiri - tugashi(video)) * video.olchov);
  if (yetmagan > 0) { video.dur[video.dur.length - 1] += yetmagan; video.jami += yetmagan; }
  for (const z of izlar) {
    z.uz = Math.round(z.jami * KINO / z.olchov);
    z.kechMs = Math.round((z.kech || 0) * KINO / z.olchov);
    if (z.jami >= 4294967296) throw xato();
  }
  const oldin = Math.min(...izlar.map(z => z.kechMs));         // hamma iz bir xil kechikkan bo'lsa — bu kechikish emas
  const butun = Math.max(...izlar.map(z => z.uz + z.kechMs - oldin));          // butun faylning uzunligi, millisoniya
  const jadval = (z, siljish) => {
    const stts = [], stsc = [], ctts = [], kalit = [];
    z.dur.forEach((d, i) => { const o = stts[stts.length - 1]; if (o && o[1] === d) o[0]++; else stts.push([1, d]); });
    z.surilish.forEach(d => { const o = ctts[ctts.length - 1]; if (o && o[1] === d) o[0]++; else ctts.push([1, d]); });
    z.bolak.forEach((t, i) => { const o = stsc[stsc.length - 1]; if (!o || o[1] !== t.soni) stsc.push([i + 1, t.soni, 1]); });
    z.kalit.forEach((k, i) => { if (k) kalit.push(i + 1); });
    const manfiy = z.surilish.some(d => d < 0), bor = z.surilish.some(d => d !== 0);
    return quti('stbl', z.stsd,
      quti('stts', nol(4), be(4, stts.length, ...stts.flat())),
      bor ? quti('ctts', be(4, manfiy ? 0x01000000 : 0, ctts.length, ...ctts.flat())) : [],
      z.tur === 'vide' && kalit.length < z.kalit.length ? quti('stss', nol(4), be(4, kalit.length, ...kalit)) : [],
      quti('stsc', nol(4), be(4, stsc.length, ...stsc.flat())),
      quti('stsz', nol(4), be(4, 0, z.hajm.length, ...z.hajm)),
      quti('stco', nol(4), be(4, z.bolak.length, ...z.bolak.map(t => siljish + t.yangi))));
  };
  const moovQur = siljish => quti('moov',
    quti('mvhd', nol(12), be(4, KINO, butun, 0x10000), be(2, 0x100), nol(10), MATRITSA, nol(24), be(4, Math.max(...izlar.map(z => z.id)) + 1)),
    izlar.map(z => {
      const kech = z.kechMs - oldin;
      return quti('trak',
        quti('tkhd', be(4, 3, 0, 0, z.id, 0, z.uz + kech), nol(8), be(2, 0, 0, z.tur === 'soun' ? 0x100 : 0, 0), MATRITSA, be(4, z.w, z.h)),
        kech > 0 ? quti('edts', quti('elst', nol(4), be(4, 2, kech, 0xffffffff, 0x10000, z.uz, 0, 0x10000))) : [],
        quti('mdia', quti('mdhd', nol(12), be(4, z.olchov, z.jami), z.til, nol(2)), z.hdlr, quti('minf', z.bosh, jadval(z, siljish))));
    }));
  let p = 0;
  for (const t of tartib) { t.yangi = p; p += t.hajm; }
  const ftyp = quti('ftyp', matn('isom'), be(4, 0x200), matn('isomiso2avc1mp41'));
  if (ftyp.length + p + 8 >= 4294967296) throw xato();
  const moovYangi = moovQur(ftyp.length + moovQur(0).length + 8);
  const mdat = new Uint8Array(8);
  new DataView(mdat.buffer).setUint32(0, p + 8);
  mdat.set(matn('mdat'), 4);
  return { qism: [ftyp, moovYangi, mdat, ...tartib.map(t => a.subarray(t.joy, t.joy + t.hajm))], dur: butun / KINO, w: video.w >>> 16, h: video.h >>> 16 };
}
function kameraXato(e) {
  const n = e && e.name;
  if (n === 'NotFoundError' || n === 'OverconstrainedError') return 'Kamera topilmadi — uni kompyuterga ulab, qaytadan bosing.';
  if (n === 'NotAllowedError' || n === 'SecurityError') return qobiq ? "Windows kameraga ruxsat bermayapti. Uni Windows sozlamalaridan yoqing: Maxfiylik va xavfsizlik → Kamera." : 'Brauzer kameraga ruxsat bermadi.';
  if (n === 'NotReadableError' || n === 'AbortError') return "Kamera ochilmadi — uni boshqa dastur band qilib turgan bo'lishi mumkin.";
  return "Kamerani ochib bo'lmadi — tekshirib, qaytadan bosing.";
}
function dumaloqOch() {
  // holatlar: bosh -> ochilmoqda -> (kamera ->) yoz -> tugamoqda -> tayyor. Yuboriladigan odam oynacha ochilganda belgilanadi
  const bot = S.bot, peer = S.peer, s = S.suhbat;
  if (peer == null || !s || !$('#matn')) return;
  const tur = dvTur(), T = DV.tomon, javob = S.javobga;
  let holat = 'bosh', manba = null, v = null, vurl = null, oqim = null, tasvir = null, ac = null, mr = null, kadr = 0, bolak = [], blob = null, url = null, nat = null;
  let muqova = null, muqK = null, muqVaqt = 0, dur = 0, uzunlik = null, navbat = 0, yozgan = 0, t0 = 0, tinch = false, ketyapti = false, sorayapti = false, oxirgi = -1;
  let fokusda = null, tayyorT = 0;
  const tuval = h('canvas', { width: T, height: T }), cx = tuval.getContext('2d');
  const doira = h('button', { type: 'button', class: 'dvdoira', id: 'dvdoira', disabled: true, 'aria-label': "Tayyor videoni ko'rish" });
  const holatEl = h('p', { class: 'dvholat', id: 'dvholat' }), jar = h('div', { class: 'dvjar', hidden: true }, h('i'));
  const xato = h('p', { class: 'srx', id: 'dvx', role: 'alert', hidden: true });
  const xatoBer = t => { xato.textContent = t; xato.hidden = !t; };
  const faylq = h('input', { type: 'file', id: 'dvfq', accept: 'video/*', hidden: true });
  const bFayl = h('button', { type: 'button', class: 'tugma', id: 'dvfayl', disabled: !tur, onclick: () => faylq.click() }, 'Video fayl tanlash…');
  const bKam = h('button', { type: 'button', class: 'tugma', id: 'dvkam', disabled: !tur, onclick: () => kameraOch() }, 'Kameradan yozish');
  const bYoz = h('button', { type: 'button', class: 'tugma asosiy', id: 'dvyoz', onclick: () => { if (holat === 'kamera' && oqim) yozBoshla(oqim.getAudioTracks()); } }, 'Yozishni boshlash');
  const bTox = h('button', { type: 'button', class: 'tugma', id: 'dvtox', onclick: () => yozTugat() }, "To'xtatish");
  const bQayta = h('button', { type: 'button', class: 'tugma', id: 'dvqayta', onclick: () => boshga() });
  const bBekor = h('button', { type: 'button', class: 'tugma', onclick: () => yop() }, 'Bekor qilish');
  const bYub = h('button', { type: 'button', class: 'tugma asosiy', id: 'dvyub', onclick: () => ket() });
  const yozVaqt = () => (yozgan + (tinch ? 0 : performance.now() - t0)) / 1000;      // yozgich qancha yozgani (to'xtab turgan vaqtsiz)
  const otgan = () => (manba === 'fayl' ? (v ? v.currentTime : 0) : yozVaqt());
  // tayyorlanayotgan yoki tayyor video turganini ilova oynasi biladi: fonda veb-oyna yopilib ketmaydi, chiqishdan oldin so'raladi
  const bandQoy = b => { if (b !== dvBand) { dvBand = b; bandAyt(); } };
  const yozMatn = o => {
    const jami = manba === 'fayl' && uzunlik != null ? Math.min(uzunlik, DV.uzun) : DV.uzun;
    holatEl.textContent = (manba === 'kamera' ? 'Yozilmoqda: ' : 'Tayyorlanmoqda: ') + davom(Math.floor(o)) + (manba === 'fayl' && uzunlik == null ? '' : ' / ' + davom(jami))
      + (manba === 'fayl' && uzunlik > DV.uzun ? ' (video uzun: boshidagi 1 daqiqasi olinadi)' : '');
    jar.firstChild.style.width = Math.min(100, 100 * o / jami) + '%';
  };
  const chiz = () => {
    const yoz = holat === 'yoz';
    bandQoy(yoz || holat === 'tugamoqda' || holat === 'tayyor');
    bFayl.hidden = bKam.hidden = holat !== 'bosh';
    bYoz.hidden = holat !== 'kamera';
    bTox.hidden = !yoz;
    bQayta.hidden = holat !== 'tayyor' && holat !== 'kamera';
    bQayta.textContent = holat === 'kamera' ? 'Orqaga' : 'Qaytadan';
    bQayta.disabled = ketyapti;
    bYub.disabled = holat !== 'tayyor' || ketyapti;
    bYub.textContent = ketyapti ? 'Yuborilmoqda…' : 'Yuborish';
    jar.hidden = !yoz;
    doira.className = 'dvdoira' + (yoz && manba === 'kamera' ? ' yoz' : '') + (nat && !nat.paused ? ' ijroda' : '');
    doira.disabled = holat !== 'tayyor';
    if (holat === 'tayyor') {
      if (!nat) {
        const el = nat = h('video', { class: 'dvnat', src: url, loop: true, preload: 'auto' });
        const almash = () => doira.classList.toggle('ijroda', nat === el && !el.paused);
        el.addEventListener('play', almash);
        el.addEventListener('pause', almash);
        doira.replaceChildren(el, h('span', { class: 'dvijro' }, ikon('ijro', 40)));
      }
    } else if (holat === 'bosh' || holat === 'ochilmoqda') doira.replaceChildren(ikon('doira', 56));
    else if (tuval.parentNode !== doira) doira.replaceChildren(tuval);
    if (yoz) yozMatn(otgan());
    else holatEl.textContent = holat === 'bosh' ? (tur ? 'Video markazidan kvadrat qilib kesiladi. Eng uzuni: 1 daqiqa.' : "Bu kompyuterda MP4 video yozib bo'lmaydi, shuning uchun dumaloq video tayyorlanmaydi.")
      : holat === 'ochilmoqda' ? (manba === 'kamera' ? 'Kamera ochilmoqda…' : 'Video ochilmoqda…')
      : holat === 'kamera' ? "Kamera tayyor. Yozish 1 daqiqaga yetganda o'zi to'xtaydi."
      : holat === 'tayyor' ? 'Tayyor: ' + davom(dur) + ' · ' + hajm(blob.size) + ". Ko'rish uchun doirani bosing." : 'Tayyorlanmoqda…';
    // fokus har holatning asosiy tugmasiga o'tadi: klaviaturada Enter navbatdagi qadamni bajaradi
    if (!parda.isConnected) return;
    const a = document.activeElement, asosiy = { bosh: tur ? bFayl : bBekor, kamera: bYoz, yoz: bTox, tayyor: bYub }[holat] || bBekor;
    if (holat !== fokusda) { fokusda = holat; asosiy.focus(); } else if (!a || a === document.body || !parda.contains(a) || a.hidden || a.disabled) (asosiy.disabled ? bBekor : asosiy).focus();
  };
  const manbaYop = () => {
    // kamera, ochilgan fayl va yozgich bo'shatiladi; tayyor bo'lgan videoga tegilmaydi
    if (kadr) { cancelAnimationFrame(kadr); kadr = 0; }
    if (mr) { const y = mr; mr = null; y.ondataavailable = y.onstop = y.onerror = null; if (y.state !== 'inactive') { try { y.stop(); } catch (e) { /* to'xtab bo'lgan */ } } }
    if (tasvir) { tasvir.getTracks().forEach(t => t.stop()); tasvir = null; }
    if (oqim) { oqim.getTracks().forEach(t => t.stop()); oqim = null; }
    if (v) { v.onended = v.onerror = v.onloadeddata = null; v.pause(); v.srcObject = null; v.removeAttribute('src'); v.load(); v = null; }
    if (vurl) { URL.revokeObjectURL(vurl); vurl = null; }
    if (ac) { ac.close().catch(() => {}); ac = null; }
  };
  const tozala = () => {
    ++navbat;
    manbaYop();
    if (nat) { nat.pause(); nat.removeAttribute('src'); nat.load(); nat = null; }
    if (url) { URL.revokeObjectURL(url); url = null; }
    bolak = []; blob = muqova = muqK = null; dur = 0; uzunlik = null;
  };
  function boshga(xatoMatni) {
    tozala();
    manba = null; holat = 'bosh';
    xatoBer(typeof xatoMatni === 'string' ? xatoMatni : '');
    chiz();
  }
  const aylan = () => {
    kadr = 0;
    if (!parda.isConnected) { tozala(); bandQoy(false); document.removeEventListener('visibilitychange', korinish); return; }
    if ((holat !== 'kamera' && holat !== 'yoz') || !v) return;
    const w = v.videoWidth, b = v.videoHeight, k = Math.min(w, b);
    if (k) cx.drawImage(v, (w - k) / 2, (b - k) / 2, k, k, 0, 0, T, T);
    if (holat === 'yoz') {
      const o = otgan();
      if (!muqK && o >= muqVaqt) muqK = tuvalga(tuval, T, T, 320);
      if (Math.floor(o * 4) !== oxirgi) { oxirgi = Math.floor(o * 4); yozMatn(o); }
      if (Math.max(o, yozVaqt()) >= DV.uzun) { yozTugat(); return; }
    }
    kadr = requestAnimationFrame(aylan);
  };
  function korinish() {
    if (!document.hidden) {
      // oyna qaytdi: to'xtab turgan tayyorlash davom etadi
      if (holat !== 'yoz' || !mr || mr.state !== 'paused') return;
      mr.resume(); t0 = performance.now(); tinch = false;
      if (manba === 'fayl' && v) v.play().catch(() => {});
      if (!kadr) kadr = requestAnimationFrame(aylan);
      return;
    }
    // oyna yashirildi yoki yig'ildi. Kamera ko'rinmas oynada ochiq qolmaydi: yozilayotgan video shu yerda tugaydi (yozilgani saqlanadi),
    // hali yozilmayotgan bo'lsa kamera yopiladi
    if (manba === 'kamera') {
      if (holat === 'yoz') yozTugat();
      else if (holat === 'kamera' || holat === 'ochilmoqda') boshga('Oyna yashirilgani uchun kamera yopildi.');
      return;
    }
    // video fayl: yashirin oynada kadrlar chizilmaydi, shuning uchun tayyorlash to'xtab turadi
    if (holat !== 'yoz' || !mr || mr.state !== 'recording') return;
    mr.pause(); yozgan += performance.now() - t0; tinch = true;
    if (v) v.pause();
  }
  function yozBoshla(tovush) {
    bolak = []; muqK = null; oxirgi = -1; yozgan = 0; tinch = false;
    try {
      tasvir = tuval.captureStream(DV.kadr);
      const y = mr = new MediaRecorder(new MediaStream([...tasvir.getVideoTracks(), ...tovush]), { mimeType: tur, videoBitsPerSecond: DV.bit, audioBitsPerSecond: DV.ovoz });
      y.ondataavailable = e => { if (e.data.size) bolak.push(e.data); };
      y.onstop = () => { if (mr === y) tugadi(); };
      y.onerror = () => { if (mr === y) boshga("Videoni yozib bo'lmadi — qaytadan urinib ko'ring."); };
      y.start();
    } catch (e) { boshga("Videoni yozib bo'lmadi — qaytadan urinib ko'ring."); return; }
    t0 = performance.now();
    holat = 'yoz';
    chiz();
    if (document.hidden) korinish();
    if (!kadr) kadr = requestAnimationFrame(aylan);
  }
  function yozTugat() {
    if (holat !== 'yoz' || !mr) return;
    holat = 'tugamoqda';
    if (manba === 'fayl' && v) v.pause();
    chiz();
    if (mr.state === 'inactive') tugadi(); else mr.stop();
  }
  async function tugadi() {
    // yozish tugadi: bo'laklar oddiy MP4 ga yig'iladi, muqovasi olinadi
    const n = navbat, vaqt = otgan(), qism = bolak;
    if (!muqK) muqK = tuvalga(tuval, T, T, 320);
    const mk = muqK;
    manbaYop();
    bolak = [];
    let r = null, m = null;
    try {
      const xom = new Uint8Array(await new Blob(qism).arrayBuffer());
      r = mp4Yaxlit(xom) || { qism: [xom], dur: vaqt, w: T, h: T };
      m = await jpegQil(mk, 0.8);
    } catch (e) { r = null; }
    if (n !== navbat || !parda.isConnected) return;
    if (!r || r.w !== T || r.h !== T) { boshga("Videoni tayyorlab bo'lmadi — qaytadan urinib ko'ring."); return; }
    if (r.dur < DV.kam) { boshga('Juda qisqa — video xabar saqlanmadi.'); return; }
    dur = Math.min(r.dur, DV.uzun);
    blob = new Blob(r.qism, { type: 'video/mp4' });
    muqova = m;
    url = URL.createObjectURL(blob);
    holat = 'tayyor';
    tayyorT = performance.now();
    chiz();
  }
  async function faylOl(f) {
    if (!f || !tur || ketyapti) return;
    tozala();
    const n = navbat, el = v = document.createElement('video');
    manba = 'fayl'; holat = 'ochilmoqda';
    xatoBer('');
    chiz();
    el.preload = 'auto';
    const ochildi = new Promise(res => {
      const t = setTimeout(() => res(false), DV.ochish);
      el.onloadeddata = () => { clearTimeout(t); res(true); };
      el.onerror = () => { clearTimeout(t); res(false); };
    });
    vurl = el.src = URL.createObjectURL(f);
    const ok = await ochildi;
    if (n !== navbat || !parda.isConnected) return;
    if (!ok || !el.videoWidth) { boshga("Bu videoni o'qib bo'lmadi — MP4 formatidagi boshqa faylni tanlab ko'ring."); return; }
    try {
      // ovozi karnaydan chiqmaydi: to'g'ri yozgichga boradi
      ac = new AudioContext();
      const chiq = ac.createMediaStreamDestination();
      ac.createMediaElementSource(el).connect(chiq);
      if (ac.state === 'suspended') ac.resume().catch(() => {});
      uzunlik = isFinite(el.duration) && el.duration > 0 ? el.duration : null;
      muqVaqt = Math.min(1, (uzunlik || 1.5) / 3);
      el.onended = () => yozTugat();
      el.onerror = () => { if (n === navbat) boshga("Bu videoni oxirigacha o'qib bo'lmadi — boshqa faylni tanlab ko'ring."); };
      // avval yozgich, keyin ijro: kompyuter band bo'lib ijro bilan yozish orasida vaqt o'tsa ham videoning boshi yozuvdan tashqarida qolmaydi
      yozBoshla(chiq.stream.getAudioTracks());
      if (n !== navbat || holat !== 'yoz') return;
      if (!tinch) await el.play();                // oyna yashirin bo'lsa ijro oyna qaytganda boshlanadi (korinish)
    } catch (e) { if (n === navbat && parda.isConnected) boshga("Videoni tayyorlab bo'lmadi — qaytadan urinib ko'ring."); }
  }
  async function kameraOch() {
    if (!tur || ketyapti) return;
    tozala();
    const n = navbat, tasvirQ = { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' };
    manba = 'kamera'; holat = 'ochilmoqda';
    xatoBer('');
    chiz();
    let st = null, ovozsiz = false;
    try {
      try { st = await navigator.mediaDevices.getUserMedia({ video: tasvirQ, audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); } catch (e) {
        if (e.name !== 'NotFoundError' && e.name !== 'OverconstrainedError') throw e;
        st = await navigator.mediaDevices.getUserMedia({ video: tasvirQ });       // mikrofon yo'q: video ovozsiz yoziladi
        ovozsiz = true;
      }
    } catch (e) {
      if (n === navbat && parda.isConnected) boshga(kameraXato(e));
      return;
    }
    if (n !== navbat || !parda.isConnected) { st.getTracks().forEach(t => t.stop()); return; }
    oqim = st;
    const el = v = document.createElement('video');
    el.muted = true;
    el.srcObject = st;
    for (const t of st.getVideoTracks()) t.addEventListener('ended', () => { if (oqim !== st) return; if (holat === 'yoz') yozTugat(); else boshga('Kamera uzildi.'); });
    try { await el.play(); } catch (e) { if (n === navbat && parda.isConnected) boshga(kameraXato(e)); return; }
    if (n !== navbat || !parda.isConnected) return;
    muqVaqt = 0;
    holat = 'kamera';
    chiz();
    if (ovozsiz) xatoBer('Mikrofon topilmadi — video ovozsiz yoziladi.');
    if (!kadr) kadr = requestAnimationFrame(aylan);
    if (document.hidden) korinish();
  }
  async function ket() {
    // video o'zi tugab, fokus «Yuborish» ga endigina o'tgan bo'lsa — «To'xtatish» uchun bosilgan Enter uni yuborib yubormasin
    if (ketyapti || holat !== 'tayyor' || !blob || performance.now() - tayyorT < DV.tin) return;
    const kalitlar = [], signal = new AbortController().signal;
    ketyapti = true;
    xatoBer('');
    chiz();
    try {
      const kalit = await biriktir(bot, blob, () => {}, signal);
      kalitlar.push(kalit);
      const muq = muqova ? await biriktir(bot, muqova, () => {}, signal) : undefined;
      if (muq) kalitlar.push(muq);
      const r = await api('/api/yubor_fayl', { bot, peer, matn: '', javob: javob ? javob.id : undefined,
        fayllar: [{ kalit, muqova: muq, tur: 'round', nom: 'video.mp4', mime: 'video/mp4', w: T, h: T, dur: Math.min(DV.uzun, Math.max(1, Math.round(dur))) }] });
      if (S.bot === bot) S.yub = r.yub;
      yop(true);
      if (S.bot === bot && S.peer === peer) { if (javob && S.javobga === javob) javobQoy(null); S.chek = null; }
      yubChiz();
    } catch (e) {
      if (kalitlar.length) api('/api/biriktir_ochir', { bot, kalitlar }).catch(() => {});
      ketyapti = false;
      if (parda.isConnected) { chiz(); xatoBer(e.message); }
    }
  }
  async function yop(sorovsiz) {
    if (sorovsiz !== true) {
      if (ketyapti || sorayapti) return;
      // kameradan yozilgani qaytib kelmaydi: uzunrog'i so'ralmasdan o'chmaydi (fayldan tayyorlanganini qayta qilsa bo'ladi)
      const uz = manba !== 'kamera' ? 0 : holat === 'yoz' ? otgan() : holat === 'tayyor' ? dur : 0;
      if (uz > DV.sora) {
        sorayapti = true;
        const ha = await sora("Video xabar o'chirilsinmi?", davom(uz) + (holat === 'yoz' ? ' yozildi. Javob berguningizcha yozish davom etadi.' : " lik yozuv o'chadi, qaytarib bo'lmaydi."),
          [["Yo'q", null], ["O'chirish", 'ha', 'xavfli']]);
        sorayapti = false;
        if (!ha || !parda.isConnected) return;
      }
    }
    document.removeEventListener('visibilitychange', korinish);
    tozala();
    pardaYop(parda);
    bandQoy(false);
    qaytaFokus($('#matn'));
  }
  doira.addEventListener('click', () => { if (holat === 'tayyor' && nat) { if (nat.paused) nat.play().catch(() => {}); else nat.pause(); } });
  faylq.addEventListener('change', () => { const f = faylq.files[0]; faylq.value = ''; faylOl(f); });
  const parda = h('div', { class: 'parda', id: 'dvq', onkeydown: e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.isComposing) { e.preventDefault(); ket(); } } },
    h('div', { class: 'oyna dvoyna', role: 'dialog', 'aria-label': 'Dumaloq video' }, h('h3', null, 'Dumaloq video'),
      h('div', { class: 'oynai' }, h('p', null, 'Kimga: ', h('b', null, ism(s)), javob ? ' (javob tariqasida)' : ''),
        doira, holatEl, jar, h('div', { class: 'dvmanba' }, bFayl, bKam, bYoz, bTox, bQayta), faylq, xato),
      h('div', { class: 'oynat' }, bBekor, bYub)));
  parda._yop = () => { yop(); };
  document.addEventListener('visibilitychange', korinish);
  pardaOch(parda);
  chiz();
}
// ---------------------------------------------------------------- suhbatni faylga saqlash
async function eksportOch() {
  // ochiq suhbatning ilovada bor xabarlari bitta faylga yoziladi: sahifa (HTML) yoki oddiy matn
  const bot = S.bot, peer = S.peer, s = S.suhbat;
  if (peer == null || !s) return;
  if (!s.n) { xabarBer("Bu suhbatda saqlanadigan xabar yo'q."); return; }
  const tur = await sora('Suhbatni faylga saqlash', '«' + ism(s) + '» bilan yozishma: ilovada bor ' + son(s.n) + " ta xabar faylga yoziladi. "
    + "Rasm va fayllarning o'zi kirmaydi — o'rnida nomi yoziladi. Sahifa (HTML) brauzerda yozishma ko'rinishida ochiladi, oddiy matn (TXT) — bloknotda."
    + (S.skan && S.skan.qoldi > 0 ? " Eski xabarlar hali o'qilmoqda: faylga hozirgacha o'qilgani tushadi." : ''),
    [['Bekor qilish', null], ['Oddiy matn (TXT)', 'txt'], ['Sahifa (HTML)', 'html', 'asosiy']]);
  if (!tur) return;
  const a = h('a', { href: `/api/eksport?bot=${bot}&peer=${peer}&tur=${tur}`, download: '' });
  document.body.append(a); a.click(); a.remove();
  xabarBer('Fayl «Yuklanmalar» papkasiga tushadi.', 3500);
}
// ---------------------------------------------------------------- belgilar zaxirasi
const ZAXIRA_HAJM = 16 * 1048576;
function zaxiraSanoq(d) {
  // fayl ichida nima borligi — tiklashdan oldin ko'rsatiladi (asosiy tekshiruv ichki qismda)
  if (!d || d.tur !== 'bot-oynasi-belgilar' || !d.botlar || typeof d.botlar !== 'object') return null;
  const n = { bot: 0, suhbat: 0, jild: 0, tayyor: 0, kuzat: 0, vaqt: Number(d.vaqt) || 0 }, uz = v => (Array.isArray(v) ? v.length : 0);
  for (const b of Object.values(d.botlar)) {
    if (!b || typeof b !== 'object') return null;
    n.bot++; n.suhbat += uz(b.suhbatlar); n.jild += uz(b.jildlar); n.tayyor += uz(b.tayyor); n.kuzat += uz(b.kuzat);
  }
  return n;
}
const zaxiraTarkib = n => [[n.suhbat, 'ta suhbat belgisi'], [n.jild, 'ta jild'], [n.tayyor, 'ta tayyor javob'], [n.kuzat, "ta kuzatuv so'zi"]]
  .filter(x => x[0]).map(x => son(x[0]) + ' ' + x[1]).join(', ');
function zaxiraTanla() {
  const q = h('input', { type: 'file', id: 'zxfayl', accept: '.json,application/json', hidden: true, oncancel: () => q.remove(),
    onchange: () => { const f = q.files[0]; q.remove(); if (f) zaxiraTikla(f); } });
  document.querySelectorAll('#zxfayl').forEach(e => e.remove());
  document.body.append(q);
  q.click();
}
async function zaxiraTikla(f) {
  // fayldagi belgilar hozirgilariga QO'SHILADI: hech narsa o'chirilmaydi, shuning uchun qayta tiklash ham zararsiz
  let matn, n = null;
  if (f.size > ZAXIRA_HAJM) { xabarBer('Fayl juda katta — bu belgilar zaxirasi emas.'); return; }
  try { matn = await f.text(); n = zaxiraSanoq(JSON.parse(matn.replace(/^\uFEFF/, ''))); } catch (e) { /* JSON emas */ }
  if (!n) { xabarBer('Bu «Bot oynasi» belgilar zaxirasi emas.'); return; }
  const tarkib = zaxiraTarkib(n);
  if (!tarkib) { xabarBer("Zaxira fayli bo'sh: unda hech qanday belgi yo'q."); return; }
  const v = await sora('Belgilarni tiklash', '«' + f.name + '»' + (n.vaqt ? ' (' + toliqSana(n.vaqt) + ' da olingan)' : '') + ': ' + tarkib
    + (n.bot > 1 ? ' — ' + n.bot + ' ta botniki' : '') + ". Bular ilovadagi hozirgi belgilarga qo'shiladi, hech narsa o'chirilmaydi.",
    [['Bekor qilish', null], ['Tiklash', 'ha', 'asosiy']]);
  if (!v) return;
  let r;
  try {
    const j = await fetch('/api/zaxira', { method: 'POST', headers: { 'X-Bot-Oyna': '1', 'Content-Type': 'application/json' }, body: matn });
    r = await j.json().catch(() => null);
    if (!j.ok) throw new Error((r && r.xato) || ('Xato ' + j.status));
  } catch (e) { xabarBer(e instanceof TypeError ? "Ilova bilan aloqa yo'q." : e.message); return; }
  const qator = r.botlar.map(b => {
    const q = [[b.suhbat, 'ta suhbatga belgi qo\'yildi'], [b.kutadi, 'ta belgi suhbati paydo bo\'lishini kutadi'], [b.jild, "ta jild qo'shildi"],
      [b.tayyor, "ta tayyor javob qo'shildi"], [b.kuzat, "ta kuzatuv so'zi qo'shildi"]].filter(x => x[0]).map(x => son(x[0]) + ' ' + x[1]);
    const sig = b.sigmadi.map(k => ({ jild: 'jildlar', tayyor: 'tayyor javoblar', kuzat: "kuzatuv so'zlari" })[k]).filter(Boolean);
    return (r.botlar.length > 1 || r.yoq.length ? b.nom + ': ' : '') + (q.join(', ') || "hamma belgilar allaqachon bor — hech narsa o'zgarmadi")
      + (sig.length ? ' (chegaraga yetgani uchun hammasi sig\'madi: ' + sig.join(', ') + ')' : '') + '.';
  });
  if (r.yoq.length) qator.push(r.yoq.join(', ') + " bu ilovaga ulanmagan — o'tkazib yuborildi.");
  tayyorOl(); sozChiz();
  await sora(r.botlar.length ? 'Belgilar tiklandi' : 'Hech narsa tiklanmadi', qator.join(' ') || "Faylda bu ilovadagi botlarga tegishli belgi yo'q.", [['Yopish', null, 'asosiy']]);
}
async function zaxiraYubor() {
  // zaxira fayli ochiq suhbatga biriktiriladi: yuborishdan oldin odatdagi ko'rib chiqish oynachasi chiqadi
  const bot = S.bot, peer = S.peer, s = S.suhbat;
  if (peer == null || !s || !$('#matn')) { xabarBer('Avval zaxira yuboriladigan suhbatni oching.'); return; }
  const v = await sora('Zaxirani suhbatga yuborish', 'Zaxira fayli «' + ism(s) + "» bilan suhbatga biriktiriladi. Unda izohlaringiz va tayyor javoblaringiz bor — "
    + "faqat o'zingizga (o'z akkauntingiz bilan yozishmaga) yuboring.", [['Bekor qilish', null], ['Faylni biriktirish', 'ha', 'asosiy']]);
  if (!v || S.bot !== bot || S.peer !== peer) return;
  try {
    const j = await fetch('/api/zaxira', { headers: { 'X-Bot-Oyna': '1' } });
    if (!j.ok) { const d = await j.json().catch(() => null); throw new Error((d && d.xato) || ('Xato ' + j.status)); }
    const m = /filename\*=UTF-8''([^;]+)/.exec(j.headers.get('Content-Disposition') || '');
    const fayl = new File([await j.blob()], m ? decodeURIComponent(m[1]) : 'bot-oynasi-belgilar.json', { type: 'application/json' });
    if (S.bot !== bot || S.peer !== peer) return;
    const p = $('#sozq');
    if (p) p._yop();
    faylQosh([fayl]);
  } catch (e) { xabarBer(e instanceof TypeError ? "Ilova bilan aloqa yo'q." : e.message); }
}
// ---------------------------------------------------------------- tarix fayli: hamma yozishmalarni boshqa kompyuterga o'tkazish
// Bir kompyuterda o'qilgan eski xabarlar bitta faylga saqlanadi, boshqasida shu fayl ochiladi: qaytadan o'qilmaydi, ilova faqat undan keyin
// kelgan xabarlarni so'raydi. Ishning o'zini ichki qism fonda bajaradi (tarix.py) — oynacha yopilsa ham davom etadi.
const TARIX_KENG = '.bottarix';
let tx = null, txKuz = false;                     // ochiq oynacha; fondagi ish kuzatilyaptimi
const txKun = t => { const d = new Date(t * 1000); return pad(d.getDate()) + '.' + pad(d.getMonth() + 1) + '.' + d.getFullYear(); };
const txNom = b => (b.username ? '@' + b.username : b.nom || b.ism || 'Bot ' + b.id);
const txAyt = d => api('/api/tarix', d);
function txOyna(sarlavha) {
  // _qoy(ichi, tugmalari, fokus) — oynachaning mazmuni almashadi; _yopildi — yopilganda bajariladigan ish
  if (tx) tx._yop();
  const oldin = document.activeElement, ich = h('div', { class: 'oynai' }), tg = h('div', { class: 'oynat' }), sar = h('h3', null, sarlavha);
  const p = h('div', { class: 'parda txp', onclick: e => { if (e.target === p) p._yop(); } }, h('div', { class: 'oyna keng', role: 'dialog', 'aria-label': sarlavha }, sar, ich, tg));
  p._qoy = (els, tugmalar, fokus) => {
    ich.replaceChildren(...[].concat(els).filter(Boolean));
    tg.replaceChildren(...tugmalar.filter(Boolean).map(([t, fn, c]) => h('button', { type: 'button', class: 'tugma ' + (c || ''), onclick: fn }, t)));
    p._hol = null;
    const f = fokus || tg.querySelector('.asosiy:not(:disabled)') || tg.lastChild;
    if (f && tx === p && p.contains(document.activeElement) === false) f.focus({ preventScroll: true });
    pardaQara();
  };
  p._sar = t => { sar.textContent = t; };
  p._yop = () => { if (tx === p) tx = null; pardaYop(p); qaytaFokus(oldin); if (p._yopildi) p._yopildi(); };
  tx = p;
  pardaOch(p);
  return p;
}
const txXato = (p, matn, qayta) => p._qoy([h('div', { class: 'txk' }, h('span', { class: 'txb xavf' }, ikon('yop', 30)), h('b', null, "Bo'lmadi"), h('span', null, matn))], [['Yopish', p._yop], qayta ? ['Qaytadan', qayta, 'asosiy'] : null]);
function txJarayon(p, j) {
  // ketayotgan ish: katta foiz, ostida hozir nima qilinayotgani
  if (!p._hol) {
    const hl = halqa(), f = h('b', { class: 'txf' }), m = h('span', { class: 'txm', role: 'status' });
    p._qoy([h('div', { class: 'txk' }, h('div', { class: 'txh' }, hl, f), h('b', null, j.ish === 'saqla' ? 'Faylga saqlanyapti' : j.ish === 'oqi' ? "Fayl ko'rib chiqilyapti" : "Tarix qo'shilyapti"), m),
      j.ish === 'oqi' ? null : h('p', { class: 'sizoh txo' }, "Bu oynachani yopsangiz ham davom etadi, tugagach xabar beriladi.")],
    [j.ish === 'saqla' ? ['Bekor qilish', () => txAyt({ amal: 'bekor' }).catch(() => {})] : null, ['Yopish', p._yop]]);
    p._hol = { hl, f, m };
  }
  p._hol.hl._qoy(j.foiz / 100);
  p._hol.f.textContent = j.foiz + '%';
  if (p._hol.m.textContent !== j.matn) p._hol.m.textContent = j.matn || '';
}
function txTugadi(p, j) {
  if (j.hol === 'bekor') { p._yop(); xabarBer('Saqlash bekor qilindi.', 2500); return; }
  if (j.hol === 'xato') { txXato(p, j.xato, j.ish === 'saqla' ? tarixSaqla : tarixOch); return; }
  const qadam = (...q) => h('ol', { class: 'txq' }, q.map(x => h('li', null, x)));
  if (j.ish === 'saqla') {
    p._sar('Tarix fayli tayyor');
    p._qoy([h('div', { class: 'txk' }, h('span', { class: 'txb' }, ikon('belgi', 30)), h('b', { class: 'txn' }, j.nom), h('span', null, hajm(j.hajm) + ' · ' + yukPapka(j.yol))),
      h('div', { class: 'txs' }, h('b', null, 'Boshqa kompyuterda ochish'),
        qadam("Faylni o'sha kompyuterga o'tkazing: fleshka bilan yoki Telegram'dagi «Saqlangan xabarlar» orqali.",
          "U yerda faylni oching: Bot oynasi o'zi chiqadi. Chiqmasa, uning tepasidagi «⋯» menyusidan «Tarix faylini ochish…» ni tanlang.",
          "Shu botning tokenini bir marta kiriting. Ilova faqat fayl saqlangandan keyin kelgan xabarlarni o'qiydi.")),
      h('p', { class: 'sizoh' }, "U yerdagi Bot oynasi 2.9 yoki undan yangi bo'lishi kerak. Fayldagi yozishmalar parol bilan yopilmagan, boshqalarga bermang.")],
    [['Yopish', p._yop], ["Papkada ko'rsatish", () => txAyt({ amal: 'papka' }).catch(e => xabarBer(e.message)), 'asosiy']]);
    return;
  }
  const r = j.natija || [], tk = r.filter(b => b.token), jami = r.reduce((n, b) => n + b.xabar, 0);
  p._sar('Tarix ochildi');
  p._qoy([h('div', { class: 'txk' }, h('span', { class: 'txb' }, ikon('belgi', 30)), h('b', null, jami ? son(jami) + " ta xabar qo'shildi" : "Yangi xabar yo'q ekan"), h('span', null, jami ? "Endi ularni qaytadan o'qish shart emas." : "Fayldagi hamma xabar bu kompyuterda ham bor.")),
    h('div', { class: 'txr' }, r.map(b => h('div', { class: 'txq1' }, txAva(b), h('div', { class: 'txi' }, h('b', null, b.ism || txNom(b)), h('span', null, [b.username ? '@' + b.username : null, '+' + son(b.xabar) + ' xabar', b.odam ? '+' + son(b.odam) + ' kishi' : null].filter(Boolean).join(' · '))),
      b.token ? h('button', { type: 'button', class: 'tugma kichik', onclick: () => { p._yop(); kirishChiz(b); } }, 'Token kiritish') : null))),
    tk.length ? h('p', { class: 'sizoh' }, "Yozishmalarni hozirning o'zida ko'rish mumkin. Yangi xabarlar kelishi va javob yozish uchun bot tokenini bir marta kiriting.") : null],
  [['Yopish', p._yop, tk.length ? '' : 'asosiy']]);
}
async function txKuzat() {
  // fondagi ish qanchaga keldi: oynacha ochiq bo'lsa — unda, yopilgan bo'lsa tugagani xabarnomada aytiladi
  if (txKuz) return;
  txKuz = true;
  let j = null, xatolar = 0;
  try {
    while (xatolar < 20) {
      try { j = (await api('/api/tarix?hol=1')).ish; xatolar = 0; } catch (e) { xatolar++; await kut(1000); continue; }
      if (!j || j.hol !== 'ketyapti') break;
      if (tx) txJarayon(tx, j);
      await kut(300);
    }
  } finally { txKuz = false; }
  if (!j || j.hol === 'ketyapti') return;
  txAyt({ amal: 'yop' }).catch(() => {});
  if (j.hol === 'tayyor' && j.ish === 'saqla') try { localStorage.setItem('tarixsaqlandi', Math.floor(Date.now() / 1000)); } catch (e) { /* muhim emas */ }
  if (j.hol === 'tayyor' && j.ish === 'och') {
    // yangi paydo bo'lgan bot darrov ochiladi, borining ro'yxati yangilanadi
    const y = (j.natija || []).find(b => b.yangi);
    if (y) localStorage.setItem('bot', y.bot);
    await boshla();
  }
  if (tx) txTugadi(tx, j);
  else if (j.hol === 'tayyor') xabarBer(j.ish === 'saqla' ? [h('b', null, j.nom), h('small', null, 'Tarix fayli tayyor: ' + yukPapka(j.yol))] : "Tarix ochildi: yozishmalar qo'shildi.", 9000,
    j.ish === 'saqla' ? [["Papkada ko'rsatish", () => api('/api/tarix', { amal: 'papka', yol: j.yol }).catch(e => xabarBer(e.message))]] : null);
  else if (j.hol === 'xato') xabarBer((j.ish === 'saqla' ? 'Tarix saqlanmadi. ' : 'Tarix ochilmadi. ') + j.xato, 9000);
}
// botning belgisi hamma joyda tepadagidek bir xil rangda
const txAva = b => { const a = avatar({ peer: b.id || b.bot, first_name: b.nom || b.ism || b.username, photo_id: b.foto }); a.classList.replace([...a.classList].find(x => /^r\d$/.test(x)), 'r3'); if (b.foto) a.querySelector('img').src = `/api/avatar?bot=${b.id}&peer=${b.id}&v=${b.foto}`; return a; };
function txQator(b, belgili, izoh, ozgardi) {
  // bitta bot: belgilash, nomi, nechta xabar va odam, qaysi kundan qaysi kungacha
  const c = h('input', { type: 'checkbox', checked: belgili, value: String(b.id), onchange: ozgardi });
  return h('label', { class: 'txq1' }, c, txAva(b), h('div', { class: 'txi' }, h('b', null, b.nom || b.ism || txNom(b)),
    h('span', null, [b.username ? '@' + b.username : null, son(b.xabar) + ' xabar', son(b.odam) + ' kishi'].filter(Boolean).join(' · ')),
    b.dan ? h('span', null, txKun(b.dan) + ' – ' + txKun(b.gacha)) : null, izoh));
}
async function tarixSaqla() {
  const p = txOyna('Tarixni faylga saqlash');
  let d;
  try { d = await txAyt(); } catch (e) { p._yop(); xabarBer(e.message); return; }
  if (tx !== p) return;
  if (d.ish && d.ish.hol === 'ketyapti') { txJarayon(p, d.ish); txKuzat(); return; }
  const bor = d.botlar.filter(b => b.xabar), katak = (matn, izoh, belgili) => { const c = h('input', { type: 'checkbox', checked: belgili, onchange: hisob });
    return [h('label', { class: 'katak' }, c, h('span', null, h('b', null, matn), h('small', null, izoh))), c]; };
  if (!bor.length) { txXato(p, "Hali saqlaydigan yozishma yo'q."); return; }
  const jami = k => bor.reduce((n, b) => n + b[k], 0), xl = h('p', { class: 'sizoh' });
  const [rq, rasm] = katak('Odamlarning profil rasmlari', hajm(jami('rasm')) || "Hozircha yo'q", true);
  const [fq, fayl] = katak("Ochib ko'rilgan rasm va fayllar", (hajm(jami('fayl')) || "Hozircha yo'q") + ". Belgilanmasa, kerak bo'lganda Telegram'dan qayta yuklanadi.", false);
  const els = bor.map(b => txQator(b, true, b.qoldi ? h('span', { class: 'txo1' }, 'Yana ' + son(b.qoldi) + " ta eskirog'i hali o'qilmagan. Faylga o'qilganlari tushadi, qolganini keyin ikkala kompyuterda ham o'qisa bo'ladi.") : null, hisob));
  const tanlangan = () => bor.filter((b, i) => els[i].querySelector('input').checked);
  const saqla = async () => {
    const r = tanlangan();
    if (!r.length) return;
    txJarayon(p, { ish: 'saqla', foiz: 0, matn: '' });
    try { await txAyt({ amal: 'saqla', botlar: r.map(b => b.id), rasm: rasm.checked, fayl: fayl.checked }); } catch (e) { txXato(p, e.message, tarixSaqla); return; }
    txKuzat();
  };
  function hisob() {
    const r = tanlangan(), n = r.reduce((s, b) => s + b.xabar * 70 + b.odam * 60 + (rasm.checked ? b.rasm : 0) + (fayl.checked ? b.fayl : 0), 0), t = p.querySelector('.oynat .asosiy');
    xl.replaceChildren(r.length ? 'Fayl taxminan ' + hajm(Math.max(n, 20480)) + " bo'ladi va shu papkaga tushadi: " : 'Kamida bitta botni belgilang.', r.length ? h('b', null, yukPapka(d.papka + '\\x')) : '');
    if (t) t.disabled = !r.length;
  }
  p._qoy([h('p', null, "Hamma yozishmalar bitta faylga yoziladi. Uni boshqa kompyuterdagi Bot oynasida ochsangiz, eski xabarlar qaytadan o'qilmaydi va botga ortiqcha yuk tushmaydi."),
    h('div', { class: 'txr' }, els), rq, fq, xl], [['Bekor qilish', p._yop], ['Saqlash', saqla, 'asosiy']]);
  hisob();
}
function tarixOch() {
  // 1) fayl tanlanadi yoki oynachaga tashlanadi  2) ichida nima borligi ko'rsatiladi  3) rozilik bo'lsa qo'shiladi
  const p = txOyna('Tarix faylini ochish');
  p._tashla = f => txOqi(p, f);
  p._qoy([h('p', null, "Boshqa kompyuterdagi Bot oynasida «Tarixni faylga saqlash» orqali olingan faylni tanlang."),
    h('button', { type: 'button', class: 'txj', onclick: () => txTanla(p) }, ikon('tarix', 30), h('b', null, 'Faylni shu yerga tashlang'), h('span', null, 'yoki bosib tanlang (' + TARIX_KENG + ')')),
    h('p', { class: 'sizoh' }, "Hech narsa o'chmaydi: fayldagi yozishmalar shu kompyuterdagilarga qo'shiladi, takrorlari o'tkazib yuboriladi.")], [['Bekor qilish', p._yop]], null);
  p.querySelector('.txj').focus({ preventScroll: true });
}
function txTanla(p) {
  const q = h('input', { type: 'file', accept: TARIX_KENG, class: 'yashirin', 'aria-hidden': 'true', tabIndex: -1, onchange: () => { const f = q.files[0]; q.remove(); if (f) txOqi(p, f); } });
  q.addEventListener('cancel', () => q.remove());
  document.body.append(q); q.click();
}
async function txOqi(p, f) {
  // fayl ichki qismga beriladi va ichida nima borligi so'raladi
  if (tx !== p || p._oqi) return;
  if (!f.name.toLowerCase().endsWith(TARIX_KENG)) { txXato(p, '«' + f.name + '» tarix fayli emas. Nomi «' + TARIX_KENG + '» bilan tugaydigan faylni tanlang.', tarixOch); return; }
  const x = p._oqi = new XMLHttpRequest();
  p._yopildi = () => x.abort();
  txJarayon(p, { ish: 'oqi', foiz: 0, matn: f.name + ' · ' + hajm(f.size) });
  x.open('POST', '/api/tarix_yukla?hajm=' + f.size);
  x.setRequestHeader('X-Bot-Oyna', '1');
  x.setRequestHeader('Content-Type', 'application/octet-stream');
  x.responseType = 'json';
  x.upload.onprogress = e => { if (p._hol) txJarayon(p, { ish: 'oqi', foiz: Math.floor(e.loaded / Math.max(1, f.size) * 99), matn: f.name + ' · ' + hajm(f.size) }); };
  x.onloadend = () => {
    p._oqi = null; p._yopildi = null;
    if (tx !== p) { if (x.status === 200 && x.response) txAyt({ amal: 'tashla', kalit: x.response.kalit }).catch(() => {}); return; }
    if (x.status === 200 && x.response) txKorsat(p, x.response, f);
    else txXato(p, (x.response && x.response.xato) || "Faylni o'qib bo'lmadi.", tarixOch);
  };
  x.send(f);
}
async function tarixYoldan(yol) {
  // faylning o'zi bosilgan (Telegram'da, papkada) va Windows uni ilovaga bergan: tanlash shart emas, ichidagi botlar darrov ko'rsatiladi
  const nom = yol.split(/[\\/]/).pop();
  kmYop();
  if (txKuz) { xabarBer('Hozir boshqa tarix fayli bilan ishlanyapti. U tugagach, «' + nom + '» ni yana oching.', 7000); return; }
  const p = txOyna('Tarix faylini ochish'), chiz = foiz => { if (tx === p && p._hol) txJarayon(p, { ish: 'oqi', foiz, matn: nom }); };
  txJarayon(p, { ish: 'oqi', foiz: 0, matn: nom });
  const soat = setInterval(() => api('/api/tarix?hol=1').then(r => { if (r.nusxa) chiz(r.nusxa); }).catch(() => {}), 400);      // katta faylda foizi yurib turadi
  let d;
  try { d = await txAyt({ amal: 'yol', yol }); } catch (e) { if (tx === p) txXato(p, e.message, () => tarixYoldan(yol)); return; } finally { clearInterval(soat); }
  if (tx === p) txKorsat(p, d, { name: nom }); else txAyt({ amal: 'tashla', kalit: d.kalit }).catch(() => {});
}
function txKorsat(p, d, f) {
  let olindi = false;
  p._tashla = null;
  p._yopildi = () => { if (!olindi) txAyt({ amal: 'tashla', kalit: d.kalit }).catch(() => {}); };
  const els = d.botlar.map(b => txQator(b, true, h('span', { class: 'txo1' }, b.bor == null ? "Bu kompyuterda yo'q: yangi bot bo'lib qo'shiladi" : 'Bu kompyuterda ' + son(b.bor) + " ta xabari bor: faqat yo'qlari qo'shiladi"), hisob));
  const tanlangan = () => d.botlar.filter((b, i) => els[i].querySelector('input').checked);
  function hisob() { const t = p.querySelector('.oynat .asosiy'); if (t) t.disabled = !tanlangan().length; }
  const och = async () => {
    const r = tanlangan();
    if (!r.length) return;
    olindi = true;
    txJarayon(p, { ish: 'och', foiz: 0, matn: 'Fayl tekshirilyapti' });
    try { await txAyt({ amal: 'och', kalit: d.kalit, botlar: r.map(b => b.id) }); } catch (e) { txXato(p, e.message, tarixOch); return; }
    txKuzat();
  };
  p._qoy([h('p', null, h('b', null, f.name), ' · ' + hajm(d.hajm) + (d.yaratildi ? ' · ' + toliqSana(d.yaratildi) + ' da saqlangan' : '')), h('div', { class: 'txr' }, els)], [['Bekor qilish', p._yop], ["Yozishmalarni qo'shish", och, 'asosiy']]);
}
// ---------------------------------------------------------------- sozlamalar
function sozlamaOch() {
  if ($('#sozq')) return;
  const oldin = document.activeElement, ich = h('div', { class: 'oynai sozich' }), tayyor = h('button', { type: 'button', class: 'tugma asosiy', onclick: () => parda._yop() }, 'Tayyor');
  const parda = h('div', { class: 'parda', id: 'sozq', onclick: e => { if (e.target === parda) parda._yop(); } },
    h('div', { class: 'oyna keng', role: 'dialog', 'aria-label': 'Sozlamalar' }, h('h3', null, 'Sozlamalar'), ich,
      h('div', { class: 'oynat' }, h('span', { class: 'versiya' }, 'Bot oynasi ' + S.versiya),
        tayyor)));
  parda._yop = () => { pardaYop(parda); qaytaFokus(oldin); };
  parda._chiz = () => sozChiz(ich);
  pardaOch(parda, tayyor);
  S.kesh = null;                // har ochilganda qayta sanaladi: eskirgan hajm ko'rsatilmaydi
  sozChiz(ich);
  keshYukla();
  if (qobiq) qobiq.postMessage({ tur: 'salom' });       // eng yangi sozlamalarni so'raymiz
}
function sozChiz(ich) {
  if (!ich) { const p = $('#sozq'); if (p) p._chiz(); return; }
  const mv = mavzuOl(), z = S.soz;
  const bolim = (nom, ...ch) => h('div', { class: 'sbolim' }, h('h4', null, nom), ch);
  const katak = (matn, izoh, belgilangan, fn) => h('label', { class: 'katak' },
    h('input', { type: 'checkbox', checked: belgilangan, onchange: e => fn(e.target.checked) }),
    h('span', null, h('b', null, matn), izoh ? h('small', null, izoh) : null));
  const els = [bolim("Ko'rinish", h('div', { class: 'filtr', role: 'group', 'aria-label': 'Mavzu' }, MAVZULAR.map(([k, nom]) =>
    h('button', { type: 'button', class: 'seg' + (mv === k ? ' joriy' : ''), 'aria-pressed': String(mv === k),
      onclick: () => { mavzuQoy(k); sozChiz(ich); } }, nom))))];
  // botning o'z sozlamalari (ichki qismda saqlanadi): «Javobsiz» bo'limi va kuzatuv so'zlari
  const bs = S.bot ? S.bsoz : null, mn = S.men || {}, botNom = mn.username ? ' — @' + mn.username : '';
  const botB = !bs ? [] : [
    bolim('Javobsiz suhbatlar' + botNom,
      h('p', { class: 'sizoh ust' }, "Odam yozgan-u, bot bir daqiqa ichida javob bermagan suhbatlar «Javobsiz» bo'limida yig'iladi."),
      qobiq ? h('label', { class: 'tanlq' },
        h('span', null, h('b', null, 'Bot javob bermasa ogohlantirish'), h('small', null, "Suhbat shuncha vaqt javobsiz qolsa, bildirishnoma chiqadi (bildirishnomalar o'chiq bo'lsa ham).")),
        h('select', { id: 'jvogoh', onchange: e => bsozYoz('jv_ogoh', Number(e.target.value)) },
          JV_OGOH.map(([v, nom]) => h('option', { value: String(v), selected: bs.jv_ogoh === v }, nom)))) : null,
      katak("Bot javob bergan suhbatlar o'qilgan hisoblansin", "«O'qilmagan» da faqat bot javobsiz qoldirgan xabarlar qoladi. Bot hammaga o'zi javob beradigan bo'lsa qulay.",
        !!bs.oq_javob, v => bsozYoz('oq_javob', v ? 1 : 0))),
    bolim("Kuzatuv so'zlari" + botNom,
      h('p', { class: 'sizoh ust' }, bs.kuzat.length ? ['Hozir: ', h('b', { id: 'kzsoz' }, bs.kuzat.join(', ')), '.']
        : "Odam yozgan xabarda siz kiritgan so'zlardan biri uchrasa, suhbat «Kuzatuv» bo'limiga tushadi. Hozircha so'z kiritilmagan."),
      h('div', { class: 'sqator' }, h('button', { type: 'button', class: 'tugma', id: 'kzt', onclick: kuzatOch }, bs.kuzat.length ? "So'zlarni o'zgartirish…" : "So'z qo'shish…")),
      qobiq && bs.kuzat.length ? katak("So'z uchrasa bildirishnoma chiqsin", "Bildirishnomalar o'chiq bo'lsa ham chiqadi.", !!bs.kuzat_bildir, v => bsozYoz('kuzat_bildir', v ? 1 : 0)) : null)];
  const txv = Number(localStorage.getItem('tarixsaqlandi'));
  if (S.bot) botB.push(bolim('Yozishmalar tarixi',
    h('p', { class: 'sizoh ust' }, "Hamma botlarning o'qilgan yozishmalari bitta faylga saqlanadi. Boshqa kompyuterda shu fayl ochilsa, eski xabarlar qaytadan o'qilmaydi."),
    h('div', { class: 'sqator' },
      h('button', { type: 'button', class: 'tugma', id: 'txs', onclick: tarixSaqla }, 'Faylga saqlash…'),
      h('button', { type: 'button', class: 'tugma', id: 'txo', onclick: tarixOch }, 'Tarix faylini ochish…')),
    txv ? h('p', { class: 'sizoh' }, 'Oxirgi marta saqlangan: ' + toliqSana(txv) + '.') : null));
  if (S.bot) botB.push(bolim('Belgilar zaxirasi',
    h('p', { class: 'sizoh ust' }, "Qadalgan, arxivlangan va ovozsiz suhbatlar, izohlar, jildlar, tayyor javoblar va kuzatuv so'zlari bitta faylga yoziladi"
      + (S.botlar.length > 1 ? ' (hamma botlarniki)' : '') + '. Xabarlarning o\'zi bu faylga kirmaydi.'),
    h('div', { class: 'sqator' },
      h('a', { class: 'tugma', id: 'zxs', href: '/api/zaxira', download: '', onclick: () => xabarBer('Zaxira fayli «Yuklanmalar» papkasiga tushadi.', 3500) }, 'Faylga saqlash'),
      h('button', { type: 'button', class: 'tugma', id: 'zxt', onclick: zaxiraTanla }, 'Fayldan tiklash…'),
      h('button', { type: 'button', class: 'tugma', id: 'zxy', disabled: !$('#matn'), title: $('#matn') ? null : 'Avval zaxira yuboriladigan suhbatni oching', onclick: zaxiraYubor }, 'Ochiq suhbatga yuborish…')),
    h('p', { class: 'sizoh' }, "Tiklash hech narsani o'chirmaydi: fayldagi belgilar hozirgilariga qo'shiladi. Zaxirani Telegram'da saqlash uchun o'zingiz bilan yozishmani ochib, «Ochiq suhbatga yuborish» ni bosing.")));
  if (qobiq && z) {
    const rejim = (z.bildir || {})[String(S.bot)] || 'yoq';
    els.push(
      bolim('Ilova',
        katak('Oyna yopilganda fonda ishlayversin', "Yangi xabarlar yozib boriladi. Ochish yoki butunlay yopish — soat yonidagi belgi orqali.",
          !!z.fonda, v => qobiq.postMessage({ tur: 'sozla', kalit: 'fonda', qiymat: v })),
        katak("Kompyuter yoqilganda o'zi ishga tushsin", 'Oynasiz, fonda ochiladi.',
          !!z.avto, v => qobiq.postMessage({ tur: 'sozla', kalit: 'avto', qiymat: v }))),
      S.bot ? bolim('Bildirishnomalar' + botNom,
        BILDIR.map(([k, nom]) => h('label', { class: 'katak' },
          h('input', { type: 'radio', name: 'bildir', checked: rejim === k, onchange: () => qobiq.postMessage({ tur: 'sozla', kalit: 'bildir', bot: String(S.bot), qiymat: k }) }),
          h('span', null, h('b', null, nom)))),
        h('p', { class: 'sizoh' }, "Har bot uchun alohida. Oyna oldinda ochiq turganda bildirishnoma chiqmaydi.")) : null,
      ...botB,
      bolim("Ma'lumot",
        h('div', { class: 'sqator' },
          h('button', { type: 'button', class: 'tugma', onclick: () => qobiq.postMessage({ tur: 'papka', nima: 'malumot' }) }, "Ma'lumot papkasini ochish"),
          h('button', { type: 'button', class: 'tugma', onclick: () => qobiq.postMessage({ tur: 'papka', nima: 'jurnal' }) }, "Jurnalni ko'rsatish")),
        h('p', { class: 'sizoh' }, "Yig'ilgan yozishmalar va bot sessiyasi faqat shu kompyuterda saqlanadi.")));
  } else els.push(...botB);
  const k = S.kesh && S.kesh.bot === S.bot ? S.kesh : null;
  if (S.bot && !(k && k.yoq)) {
    els.push(bolim('Yuklangan rasm va fayllar',
      h('p', { class: 'sizoh ust' }, "Ochib ko'rilgan rasm, video va fayllar shu kompyuterda saqlanadi: hozir ",
        h('b', { id: 'keshh' }, !k ? 'sanalmoqda…' : k.n ? hajm(k.hajm) + ' (' + son(k.n) + ' ta)' : "bo'sh"), '.'),
      h('div', { class: 'sqator' }, h('button', { type: 'button', class: 'tugma', id: 'kesht', disabled: !k || !k.n, onclick: keshTozala }, 'Tozalash')),
      h('p', { class: 'sizoh' }, (k ? hajm(k.chegara) + ' dan oshsa' : "Juda ko'payib ketsa") + ", eng avval ochilganlari o'zi o'chiriladi. Fayllar Telegram'da turadi: ochganingizda qayta yuklanadi.")));
  }
  // klaviaturada belgi qo'yilgach bo'limlar qayta chiziladi: kursor o'sha joyda qoladi
  const joylar = () => [...ich.querySelectorAll('button, input, select, a')], f = joylar().indexOf(document.activeElement);
  ich.replaceChildren(...els.filter(Boolean));
  if (f >= 0 && joylar()[f]) joylar()[f].focus({ preventScroll: true });
}

async function keshYukla() {
  // ochib ko'rilgan rasm va fayllarning shu kompyuterdagi nusxalari qancha joy egallayapti
  const bot = S.bot;
  if (!bot) return;
  try {
    const d = await api('/api/kesh?bot=' + bot);
    S.kesh = Object.assign(d, { bot });
  } catch (e) { S.kesh = { bot, yoq: true }; }       // ichki qism eski: bo'lim ko'rsatilmaydi
  sozChiz();
}
async function keshTozala() {
  const bot = S.bot, k = S.kesh;
  if (!k || k.bot !== bot || !k.n) return;
  const v = await sora('Yuklangan fayllarni tozalash', 'Shu kompyuterga yuklangan ' + son(k.n) + ' ta rasm va fayl (' + hajm(k.hajm) + ") o'chiriladi. Yozishmalar joyida qoladi. "
    + "Fayllar Telegram'da turadi va ochganingizda qayta yuklanadi (Telegram'dan o'chirilgan xabarlarniki qayta yuklanmaydi).",
    [['Bekor qilish', null], ['Tozalash', 'ha', 'xavfli']]);
  if (!v) return;
  try {
    const d = await api('/api/kesh', { bot, amal: 'tozala' });
    S.kesh = Object.assign(d, { bot });
    sozChiz();
    xabarBer(d.ochirildi ? 'Tozalandi: ' + hajm(d.boshadi) + " bo'shadi" : "O'chiriladigan fayl yo'q", 2600);
  } catch (e) { xabarBer(e.message); }
}

// ---------------------------------------------------------------- ilova oynasidan keladigan xabarlar
function tashqiOch(bot, peer, bolim) {
  // bildirishnoma bosilganda: o'sha bot va suhbat ochiladi («bot javob bermayapti» va kuzatuv so'zi xabarida — o'sha bo'lim ham)
  if (!peer) return;
  if (S.bot == null) { kutilganOch = { bot, peer, bolim }; return; }
  pardalar().reverse().forEach(p => (p._yop ? p._yop() : pardaYop(p)));
  if (bot !== S.bot) {
    if (!S.botlar.some(b => b.id === bot)) return;
    botTanla(bot, false);
  }
  if (bolim === 'javobsiz' || bolim === 'kuzatuv') bolimOt(bolim);
  suhbatOch(peer);
}
if (qobiq) qobiq.addEventListener('message', e => {
  const d = e.data || {};
  if (d.tur === 'sozlama') { S.soz = d; sozChiz(); }
  else if (d.tur === 'och') tashqiOch(Number(d.bot), Number(d.peer), d.bolim || '');
  else if (d.tur === 'tarix' && d.yol) tarixYoldan(String(d.yol));
});

// ---------------------------------------------------------------- klaviatura: Telegram Desktop'dagi tugmalar
// Ro'yxati ilovaning o'zida ham bor (F1). Harflar tugmaning joyi bo'yicha olinadi (e.code) — kirillda terilayotganda ham ishlaydi.
const TUGMALAR = [
  ['Suhbatlar', [
    [['Esc'], 'Bekor qilish, orqaga qaytish, suhbatni yopish'],
    [['Alt ↓', 'Alt ↑'], 'Keyingi va oldingi suhbat'],
    [['Ctrl Tab'], 'Keyingi suhbat (Shift bilan — oldingisi)'],
    [['Ctrl 1…8'], "Bo'lim yoki jildga o'tish"],
    [['Ctrl 9'], 'Arxiv'],
    [['Ctrl Shift ↓', 'Ctrl Shift ↑'], "Keyingi va oldingi bo'lim"],
    [['Ctrl P'], 'Ochiq suhbatdagi odamning profili'],
    [['Ctrl R'], "O'qilgan deb belgilash"],
    [['Ctrl \\'], 'Suhbat menyusi']]],
  ['Qidirish', [
    [['Ctrl G'], 'Ochiq suhbatdagi rasm, fayl, ovoz va havolalar'],
    [['Ctrl J'], 'Kompyuterga yuklangan fayllar'],
    [['Ctrl F'], 'Ochiq suhbat ichida'],
    [['Ctrl K'], 'Hamma suhbatlarda (Enter — birinchisini ochish)']]],
  ['Xabar yozish', [
    [['Enter'], 'Yuborish'],
    [['Shift Enter'], 'Yangi qator'],
    [['↑'], "Oxirgi yozganingizni tahrirlash (maydon bo'sh bo'lsa)"],
    [['/'], 'Tayyor javoblar (xabar boshida)'],
    [['Ctrl ↑', 'Ctrl ↓'], 'Oldingi va keyingi xabarga javob berish'],
    [['Ctrl O'], 'Rasm, video yoki fayl tanlash'],
    [['Ctrl D'], "Ovozli xabar yozishni boshlash, yana bosilsa to'xtatish"],
    [['Ctrl V'], "Nusxa olingan rasm yoki faylni qo'yish"],
    [['Ctrl S'], "Yozilganini olib qo'yish, yana bosilsa qaytarish"],
    [['Ctrl Z', 'Ctrl Y'], 'Yozganini bekor qilish va qaytarish'],
    [['PgUp', 'PgDn'], 'Yozishmani surish'],
    [['Alt Enter'], "Eng oxirgi xabarga o'tish"]]],
  ['Bir nechta xabar', [
    [['Ctrl bosish'], 'Xabarni tanlash (yana bosilsa — tanlovdan chiqadi)'],
    [['Shift bosish'], 'Oradagi xabarlarning hammasini tanlash'],
    [['Ctrl C'], 'Tanlanganlar matnidan nusxa'],
    [['Delete'], "Tanlanganlarni o'chirish"]]],
  ['Matnni bezash (avval belgilab olinadi)', [
    [['Ctrl B'], 'Qalin'],
    [['Ctrl I'], 'Qiya'],
    [['Ctrl U'], 'Tagi chizilgan'],
    [['Ctrl Shift X'], 'Usti chizilgan'],
    [['Ctrl Shift M'], 'Kod'],
    [['Ctrl Shift P'], "Yashirin (bosilganda ko'rinadi)"],
    [['Ctrl Shift .'], 'Iqtibos'],
    [['Ctrl K'], 'Havola'],
    [['Ctrl Shift N'], 'Bezaksiz']]],
  ['Rasm yoki video ochiq turganda', [
    [['←', '→'], 'Oldingisi va keyingisi'],
    [['Probel'], "Videoni to'xtatish va davom ettirish"],
    [['J', 'L'], '10 soniya orqaga va oldinga'],
    [['Ctrl S'], 'Saqlash'],
    [['Ctrl C'], 'Rasmdan nusxa olish']]],
  ['Oyna', [
    [['Ctrl W'], 'Yopish'],
    [['Ctrl M'], 'Kichraytirish'],
    [['Ctrl Q'], 'Ilovadan chiqish'],
    [['Ctrl +', 'Ctrl −', 'Ctrl 0'], 'Yozuvni kattalashtirish, kichraytirish, asl holiga qaytarish'],
    [['F1'], "Shu ro'yxat"]]]];
function tugmalarOch() {
  const oldin = document.activeElement, yop = () => { pardaYop(p); qaytaFokus(oldin); };
  const tg = t => h('span', { class: 'tgk' }, t.split(' ').map(x => h('kbd', null, x)));
  const b = h('button', { type: 'button', class: 'tugma asosiy', onclick: yop }, 'Yopish');
  const p = h('div', { class: 'parda', id: 'tugmalar', onclick: e => { if (e.target === p) yop(); } },
    h('div', { class: 'oyna tgo', role: 'dialog', 'aria-label': 'Klaviatura tugmalari' }, h('h3', null, 'Klaviatura tugmalari'),
      h('div', { class: 'oynai' }, h('div', { class: 'tgr' }, TUGMALAR.filter(([nom]) => qobiq || nom !== 'Oyna').map(([nom, r]) => h('section', null, h('h4', null, nom),
        r.map(([t, izoh]) => h('div', { class: 'tgq' }, h('span', null, izoh), h('span', { class: 'tgt' }, t.map(tg)))))))),
      h('div', { class: 'oynat' }, b)));
  p._yop = yop;
  pardaOch(p, b);
}
const yozmoqda = e => !!e && (e.isContentEditable || (/^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName) && e.type !== 'range'));
function suhbatYop() {
  // Esc: suhbat yopiladi. Yozilgani qoralama bo'lib qoladi, ro'yxatda o'sha qatorda turiladi — ↑ ↓ va Enter bilan davom etsa bo'ladi
  const peer = S.peer;
  ochT++; ochJ = false;
  mediaYop();
  Object.assign(S, { peer: null, suhbat: null, xabar: [], yana: false, uzilgan: false, nishon: null, javobga: null, chek: null, uzat: null, tahrir: null, xtanlov: null });
  xabarEl = new Map();
  localStorage.removeItem('peer:' + S.bot);
  $('#ilova').classList.remove('ochiq');
  royxatChiz(); suhbatBosh();
  const q = qatorEl.get(peer);
  if (q) q.focus({ preventScroll: true });
}
function suhbatQadam(d) {
  // ro'yxatda ko'rinib turgan tartibda keyingi (1) yoki oldingi (-1) suhbat; 'bosh' va 'oxir' — birinchisi va oxirgisi
  if (S.tanlov) return;
  const r = [...document.querySelectorAll('#royxat .qator')], i = r.findIndex(e => e.classList.contains('tanlangan'));
  const j = d === 'bosh' ? 0 : d === 'oxir' ? r.length - 1 : i < 0 ? 0 : i + d;
  if (!r[j] || j === i) return;
  r[j].click();
  const q = $('#royxat .qator.tanlangan'), m = $('#matn');
  if (q) q.scrollIntoView({ block: 'nearest' });
  if (m) m.focus();
}
function qidirTozala() {
  const q = $('#q');
  clearTimeout(qidirT);
  if (q) q.value = '';
  if (S.q) qidirQoy('');
}
function qidirOch() {
  const q = $('#q');
  $('#ilova').classList.remove('ochiq');
  q.focus(); q.select();
}
async function qidirKirit() {
  // qidiruvda Enter: birinchi topilgani ochiladi — albatta hozir yozilgan so'z bo'yicha
  const v = $('#q').value;
  if (v !== S.q) { clearTimeout(qidirT); qidirQoy(v); }
  for (let i = 0; i < 80 && S.q === v && !(jamiKeldi && (S.jami || S.xjami != null)); i++) await kut(40);
  const r = $('#royxat .qator');
  if (S.q !== v || !r || S.tanlov) return;
  r.click();
  const m = $('#matn');
  if (m) m.focus();
}
const bolimRoyxat = () => {
  const s = S.sanoq || {};
  return ['hammasi', 'oqilmagan', ...(s.javobsiz || S.tur === 'javobsiz' ? ['javobsiz'] : []), ...(s.kuzat_bor || S.tur === 'kuzatuv' ? ['kuzatuv'] : []),
    ...(s.jildlar || []).map(j => 'jild:' + j.id), ...(s.arxiv || S.tur === 'arxiv' ? ['arxiv'] : [])];
};
function bolimOt(tur) {
  if (!tur) return;
  qidirTozala();
  if (S.tur !== tur) bolimTanla(tur);
}
const fokusdagi = () => { for (const [p, e] of qatorEl) if (e === document.activeElement) return S.qator.find(x => x.peer === p); return null; };
function oqildiQil() {
  // Ctrl+R: tanlanganlar, bo'lmasa ro'yxatda kursor turgani, u ham bo'lmasa ochiq suhbat
  const r = S.tanlov ? tanlanganlar() : [fokusdagi() || S.suhbat].filter(Boolean), p = r.filter(x => x.oq || x.belgi).map(x => x.peer);
  tanlovYop();
  if (p.length) belgiYoz('oqildi', p);
}
function menyuKlav() {
  const r = fokusdagi(), b = $('#sbosh .ikon:last-child');
  if (r) kmenyu(document.activeElement, suhbatBandlar(S.tanlov && S.tanlov.has(r.peer) ? tanlanganlar() : [r]));
  else if (S.peer != null && b) b.click();
}
async function javobSur(d) {
  // Ctrl+↑ — eskiroq, Ctrl+↓ — yangiroq xabarga javob; eng oxirgisidan keyin javob bekor bo'ladi
  const peer = S.peer, j = S.javobga;
  const top = () => {
    const r = S.xabar.filter(x => x.kind !== 'service' && !x.deleted);
    return d < 0 ? (j ? r.filter(x => x.id < j.id) : r).pop() : r.find(x => x.id > j.id);
  };
  if (d > 0 && !j) return;
  let x = top();
  if (!x && (d < 0 ? S.yana : S.uzilgan)) {
    await (d < 0 ? eskiYukla() : yangiYukla());
    if (S.peer !== peer || S.javobga !== j) return;
    x = top();
  }
  if (!x) { if (d > 0) javobQoy(null); return; }
  javobQoy(x);
  xabarKorsat(x.id);
}
function xabarKorsat(id) {
  // ekranda to'liq ko'rinmayotgan xabar o'rtaga suriladi va yoritib qo'yiladi
  const e = xabarEl.get(id), box = $('#xabarlar');
  if (!e || !box) return;
  const a = e.getBoundingClientRect(), b = box.getBoundingClientRect();
  if (a.top < b.top + 6 || a.bottom > b.bottom - 6) e.scrollIntoView({ block: 'center' });
  document.querySelectorAll('.xq.topilgan').forEach(q => q.classList.remove('topilgan'));
  e.classList.add('topilgan');
  setTimeout(() => e.classList.remove('topilgan'), 2600);
}
function tokcha() {
  // Ctrl+S: yozilayotgan matn olib qo'yiladi, yana bosilsa qaytadi (boshqa suhbatda ham)
  const ta = $('#matn');
  if (!ta) return;
  let bor = null;
  try { bor = JSON.parse(localStorage.getItem('tokcha') || 'null'); } catch (e) { /* buzilgan yozuv */ }
  const yangi = ta.value.trim() ? { t: ta.value, e: ta.bezak } : null;
  if (!bor && !yangi) return;
  try { if (yangi) localStorage.setItem('tokcha', JSON.stringify(yangi)); else localStorage.removeItem('tokcha'); } catch (e) { xabarBer("Matnni olib qo'yib bo'lmadi."); return; }
  ta.qoy(bor ? bor.t : '', bor ? bor.e : []);
  ta.dispatchEvent(new Event('input'));
  ta.focus();
  if (yangi) xabarBer(bor ? "Matn oldin olib qo'yilgani bilan almashtirildi." : "Matn olib qo'yildi. Yana Ctrl+S bosilsa qaytadi.", 3500);
}
function orqaga() {
  // Esc: har bosishda eng ustki bitta narsa yopiladi, hech narsa qolmasa — suhbatning o'zi
  const pl = document.querySelectorAll('.parda'), m = $('#matn');
  if (km) { kmYop(true); return; }
  if (yukP && !pl.length) { yukYop(true); return; }
  if (pl.length) { const p = pl[pl.length - 1]; if (p._yop) p._yop(); else pardaYop(p); return; }
  if (tjOchiq()) { tjYop(true); return; }
  if (!$('#suhbat')) { const b = $('.kartochka > .tugma:not(.asosiy)'); if (b) b.click(); return; }       // «Bot qo'shish» sahifasi
  if (S.tanlov) { tanlovYop(); return; }
  if (S.xtanlov) { xtanYop(); return; }
  if ($('#izla')) { $('#izla')._yop(); return; }
  if (S.sahifa === 'stat') { statYop(); return; }
  if (m && document.activeElement === $('#q')) { m.focus(); return; }        // qidiruvdan suhbatga qaytish
  if (md && (mdUstida() || md.q.contains(document.activeElement))) { mediaYop(); return; }
  if (S.tahrir && m) { tahrirBekor(); return; }
  if (S.uzat) { uzatBekor(); return; }
  if (ovozda()) { ovozBekor(ovozda()); return; }
  if (S.javobga) { javobQoy(null); return; }
  if (md) { mediaYop(); return; }
  if (S.peer != null) { suhbatYop(); return; }
  if (S.q) { qidirTozala(); $('#q').focus(); return; }
  if (S.tur !== 'hammasi') bolimOt('hammasi');
}
function korTugma(kr, e, ctrl) {
  const v = kr.querySelector('video'), k = e.key, c = e.code;
  if (ctrl && c === 'KeyS') { kr._saqla(); return true; }
  if (ctrl && c === 'KeyC' && window.getSelection().isCollapsed) { if (kr._x().kind === 'photo') rasmNusxa(kr._x()); return true; }
  if (ctrl || e.altKey || e.target.tagName === 'VIDEO') return false;                 // pleyerning o'z tugmalari qoladi
  if (k === 'ArrowLeft' || k === 'ArrowRight') { kr._ot(k === 'ArrowLeft' ? -1 : 1); return true; }
  if (v && (c === 'Space' || c === 'KeyK')) { if (v.paused) v.play().catch(() => {}); else v.pause(); return true; }
  if (v && (c === 'KeyJ' || c === 'KeyL')) { v.currentTime = Math.max(0, v.currentTime + (c === 'KeyJ' ? -10 : 10)); return true; }
  return false;
}
function tugma(e) {
  // true — tugma shu yerda ishlatildi, brauzerning o'z amali bekor qilinadi
  const ctrl = e.ctrlKey || e.metaKey, alt = e.altKey, shift = e.shiftKey, k = e.key, c = e.code, f = document.activeElement || document.body;
  const parda = $('.parda'), kr = $('.korgich'), m = $('#matn'), yozuv = yozmoqda(f);
  const d = k === 'ArrowDown' ? 1 : k === 'ArrowUp' ? -1 : 0, bet = k === 'PageDown' ? 1 : k === 'PageUp' ? -1 : 0;
  const bajar = (fn, ...a) => { kmYop(); tjYop(); fn(...a); return true; };
  if (k === 'Escape') { orqaga(); return true; }
  if (qobiq && ctrl && !alt) {
    const oyna = shift ? null : { KeyW: 'yop', KeyM: 'kichrayt' }[c], z = { Equal: 1, NumpadAdd: 1, Minus: -1, NumpadSubtract: -1, Digit0: 0, Numpad0: 0 }[c];
    if (oyna || z != null) { qobiq.postMessage(oyna ? { tur: oyna } : { tur: 'zoom', q: z }); return true; }
    if (c === 'KeyQ' && !shift) { if (!parda) bajar(ilovaYop); return true; }
  }
  if (k === 'F1' || (c === 'Slash' && shift && !ctrl && !alt && !yozuv)) { if ($('#tugmalar')) orqaga(); else if (!parda) bajar(tugmalarOch); return true; }
  if (kr) return korTugma(kr, e, ctrl);
  if (parda) { if (ctrl && !alt && !shift && c === 'KeyO' && bk && !bk.ketyapti) { bk.yana.click(); return true; } return false; }
  if (!$('#suhbat')) return false;
  if (alt) {
    if (d && !ctrl && !shift) return bajar(suhbatQadam, d);
    if (ctrl && (k === 'Home' || k === 'End')) return bajar(suhbatQadam, k === 'Home' ? 'bosh' : 'oxir');
    return k === 'Enter' && !ctrl && S.peer != null && bajar(pastgaBos);
  }
  if (ctrl) {
    if (k === 'Tab') return bajar(suhbatQadam, shift ? -1 : 1);
    if (bet) return bajar(suhbatQadam, bet);
    if (d && shift) return bajar(bolimOt, bolimRoyxat()[bolimRoyxat().indexOf(S.tur) + d]);
    if (d) return !!m && !S.tahrir && (f === m || !yozuv) && bajar(javobSur, d);
    if (shift) return false;
    const n = /^Digit([1-9])$/.exec(c), r = bolimRoyxat().filter(t => t !== 'arxiv');
    if (n) return bajar(bolimOt, n[1] === '9' ? 'arxiv' : n[1] === '8' ? r[r.length - 1] : r[n[1] - 1]);
    if (c === 'KeyF' && S.peer != null) return bajar(izlaOch);
    if (c === 'KeyF' || c === 'KeyK') return bajar(qidirOch);
    if (c === 'KeyG') { if (S.peer != null) bajar(mediaAlm); return true; }
    if (c === 'KeyJ') return bajar(yukOch);
    if (c === 'KeyP') { if (S.peer != null) bajar(profilOch, S.suhbat || { peer: S.peer }); return true; }
    if (c === 'KeyR') { oqildiQil(); return true; }
    if (c === 'Backslash' || c === 'IntlBackslash') { if (km) kmYop(true); else menyuKlav(); return true; }
    if (c === 'KeyO') { if (m && !S.tahrir) bajar(() => $('#faylq').click()); return true; }
    if (c === 'KeyD') { if (ovozda()) ovozToxta(ovozda()); else bajar(ovozBosh); return true; }
    if (c === 'KeyS') { if (!ovozda()) bajar(tokcha); return true; }
    if (c === 'KeyV' && !yozuv && m) m.focus();           // nusxa olingani javob maydoniga tushadi
    if (c === 'KeyC' && S.xtanlov) {
      // tanlangan xabarlardan nusxa — agar sichqoncha bilan matn belgilanmagan bo'lsa (belgilangan bo'lsa odatdagidek o'shandan nusxa olinadi)
      const tn = window.getSelection();
      if ((!tn || tn.isCollapsed) && !(yozuv && f.selectionStart !== f.selectionEnd)) { xtanNusxa(); return true; }
    }
    return false;
  }
  if (k === 'Delete' && S.xtanlov && !shift && !(yozuv && f.value)) { xtanOchir(); return true; }
  const box = $('#xabarlar');
  if (box && !shift && (f === m || !yozuv) && !/^(VIDEO|AUDIO)$/.test(f.tagName) && !f.closest('#royxat') && !f.closest('#media')) {
    if (bet) { box.scrollBy({ top: bet * (box.clientHeight - 60), behavior: e.repeat ? 'auto' : 'smooth' }); return true; }
    const bosh = !(m && f === m && m.value);
    if (d < 0 && m && f === m && bosh && !S.tahrir && !S.javobga && !e.repeat && tahrirOxirgi()) return true;
    if (d && bosh) { box.scrollBy({ top: d * 60 }); return true; }
  }
  // hech qaysi maydon tanlanmagan bo'lsa, yozilgan harf javob maydoniga (suhbat ochiq bo'lmasa — qidiruvga) tushadi
  if (!yozuv && !km && k.length === 1 && k !== ' ') (m || $('#q')).focus();
  return false;
}
document.addEventListener('keydown', e => { if (!e.isComposing && !e.defaultPrevented && tugma(e)) e.preventDefault(); });

// ---------------------------------------------------------------- umumiy hodisalar
document.addEventListener('contextmenu', ongMenyu);
// bir vaqtda bittasi eshitiladi: yangisi boshlansa, oldingi ovoz yoki video to'xtaydi (ovozsiz GIF bunga kirmaydi)
document.addEventListener('play', e => { if (!e.target.muted) document.querySelectorAll('audio, video').forEach(m => { if (m !== e.target && !m.muted) m.pause(); }); }, true);
window.addEventListener('focus', korildi);
document.addEventListener('visibilitychange', korildi);
window.addEventListener('blur', () => kmYop());
window.addEventListener('resize', () => { kmYop(); xabarchaJoy(); });
window.addEventListener('pagehide', () => { qorSaqla(); try { navigator.sendBeacon('/api/ketdi'); } catch (e) { /* muhim emas */ } });
function ishga() { mavzuAyt(); boshla(); }
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ishga); else ishga();
})();
