# Bot oynasi: texnik hujjat

Umumiy tanishuv: [README.uz.md](../README.uz.md)

Bot tokeni bilan kirib, botga yozgan odamlar ro'yxatini, yozishmalarni va statistikani ko'rsatadigan Windows ilovasi.
Chapda — yozganlar (ism, @username, oxirgi xabar), o'ngda — yozishma, pastda — bot nomidan javob.

Versiya 2.9.1 (30.12.2026): tarix fayli Windows'da ilovaga bog'lanadi: bosilganda (Telegram'da, papkada) Bot oynasi ochiladi va ichidagi botlarni ko'rsatadi.
Versiya 2.9.0 (30.12.2026): tarix fayli (`.bottarix`) — hamma yozishmani boshqa kompyuterga ko'chirish; eski xabarlarni hodisalar tarixi bo'yicha tez o'qish (`farq.py`) va o'qilish kartasi; faylni «Yuklanmalar» ga yuklab olish, foizi va tezligi bilan (`yuklash.py`); profil oynasi (`profil.py`); ko'rinishda sayqallar.
Versiya 2.8.0 (26.12.2026): ko'rinish — xabarlar (vaqt matn yonida, guruhlash, ramkasiz rasm va stiker, tanlash belgisi, suzuvchi sana, topilgan so'z), o'z ovoz pleyeri, o'zbekcha taqvim va o'ng tugma menyulari, ustki oynalar (sarlavha va tugma joyida, Tab ichida), tor oyna, o'qiladigan ranglar.
Versiya 2.7.2 (25.12.2026): tuzatish — Telegram serverining o'z nosozligi vaqtinchalik holat deb olinadi (xato yozilmaydi, shoshmasdan qayta uriniladi); qayta ulanish yarim yo'lda bekor qilinmaydi, «yarim ulangan» mijoz o'zi tuzatiladi.
Versiya 2.7.1 (25.12.2026): tuzatish — Telegram bilan aloqa uzoq uzilganda bot osilib qolmaydi: har bir so'rovga vaqt chegarasi, vaqti o'tgan so'rov Telethon navbatidan olinadi.
Versiya 2.7.0 (25.12.2026): so'rovnoma va viktorina, stiker yuborish, dumaloq video xabar (fayldan yoki kameradan).
Versiya 2.6.0 (25.12.2026): «Javobsiz» bo'limi va ogohlantirish, kuzatuv so'zlari, bir nechta xabarni tanlash, suhbatni faylga saqlash, belgilar zaxirasi.
Versiya 2.5.1 (25.12.2026): tuzatishlar — birinchi ulanish o'zi qayta uriniladi, fayllar keshi chegarasi va tozalash, 600 dan uzun ro'yxat, statistika tezligi, oynadagi xatolar jurnalda.
Versiya 2.5.0 (24.12.2026): xabarni uzatish, ovozli xabar yozish, suhbatdagi rasm va fayllar ro'yxati.
Versiya 2.4.0 (24.12.2026): yuborilgan xabarni tahrirlash va o'chirish, tayyor javoblar.
Versiya 2.3.0 (24.12.2026): Telegram Desktop'dagidek klaviatura tugmalari (F1), bezakli yozish maydoni.
Versiya 2.2.0 (24.12.2026): rasm, video va istalgan faylni bot nomidan yuborish.
Versiya 2.1.0 (24.12.2026): o'qilmagan sanog'i, qadash, arxiv, ovozsiz, jildlar, izoh, javob berish, suhbat ichida qidirish.
Versiya 2.0.0 (23.12.2026): alohida ilova (`Bot oynasi.exe`), o'z oynasi, soat yonidagi belgi, ichida o'z Python'i.

## Yuklab olish

Tayyor ilova (`.exe`, ichidagi Python bilan): [Releases](https://github.com/burhoniddinoff/bot-window/releases/latest). Arxivda `api.txt` yo'q, uni
qanday olish `O'QING.txt` da yozilgan. Repoda faqat manba kodi turadi.

## Ishga tushirish

- `Bot oynasi\Bot oynasi.exe`. Python o'rnatish shart emas.
- Birinchi marta: oynada bot tokenini kiriting (@BotFather → /mybots → bot → API Token).
- Yana bot qo'shish, botni olib tashlash, statistika, sozlamalar, ilovadan chiqish — chap tepadagi `⋯` tugmasi.
- «X» bosilganda ilova yopilmaydi: soat yonidagi belgiga tushadi va yangi xabarlarni yozib boradi.
  Butunlay yopish: belgi ustida o'ng tugma → «Chiqish» yoki `⋯` → «Ilovadan chiqish».
- Ilova ochiq turganda yorliq yana bosilsa, ikkinchi nusxa ochilmaydi — o'sha oyna oldinga chiqadi.

## Nimalar bor

- Shaxsiy yozishmalar va oddiy guruhlar: matn, rasm, video, ovozli xabar, fayl, kontakt, joylashuv, tugmalar.
- Qidiruv (Ctrl+K; suhbat ochiq bo'lmasa Ctrl+F ham): ism, @username, ID, izoh, telefon (telefon faqat odam botga
  kontaktini yuborgan bo'lsa) va **xabar matni**. «Odamlar | Xabarlar» yorliqlari; topilgan xabar bosilsa, yozishmaning
  o'sha joyi ochiladi. Arxivdagilar ham topiladi.
- Klaviatura tugmalari: Esc, Alt+↓/↑, Ctrl+Tab, Ctrl+1…9, Ctrl+↑/↓ va boshqalar. To'liq ro'yxat ilovada: F1, Shift+? yoki `⋯` →
  «Klaviatura tugmalari». Ruscha klaviaturada ham ishlaydi. Yozish maydoni tanlanmagan bo'lsa, yozila boshlagan harf o'zi maydonga tushadi.
- Bezakli yozish: qalin, qiya, tagi va usti chizilgan, kod, yashirin matn, iqtibos, havola. Fayl izohida ham ishlaydi.
- Suhbat ichida qidirish (Ctrl+F): sanoq «2 / 14», Enter / ↑ — eskirog'i, Shift+Enter / ↓ — yangirog'i, Esc — yopish.
- O'qilmagan sanog'i: faqat odam yozgan, siz hali ko'rmagan xabarlar. Xabar suhbat ochiq, oyna oldinda va xabar ekranda
  ko'ringanda o'qilgan bo'ladi. Bot o'zi avtomatik javob bersa ham xabar o'qilmagan bo'lib turadi; javob shu ilovadan
  yuborilsa — o'qilgan. Sanoq 2.1 birinchi ochilgan (yangi botda — ulangan) paytdan boshlanadi, undan oldingisi o'qilgan.
- Suhbat ustida o'ng tugma (yoki suhbat tepasidagi `⋯`): o'qilgan/o'qilmagan deb belgilash, qadash, arxivlash,
  ovozsiz qilish (1 soat, 8 soat, 1 kun, 1 hafta, doimiy), jildga qo'shish, tanlash, izoh, @username va ID raqamidan nusxa.
  Ctrl+bosish — bir nechta suhbat tanlash. Klaviaturada: ↑ ↓, menyu tugmasi yoki Shift+F10, Enter, Esc.
- Bo'limlar: Hammasi, O'qilmagan, Javobsiz (bo'sh bo'lmasa), Kuzatuv (so'z kiritilgan bo'lsa), jildlar (20 tagacha), Arxiv (bo'sh bo'lmasa
  ko'rinadi). Bo'lim ustida o'ng tugma: hammasini o'qilgan qilish, jild nomini o'zgartirish, jildni o'chirish (suhbatlar o'chmaydi).
- «Javobsiz»: oxirgi xabari odamniki bo'lib, unga bir daqiqadan beri javob yo'q shaxsiy suhbatlar (guruhlar, botni to'xtatganlar va
  «Javob kerak emas» deyilganlar kirmaydi). Sozlamada «Bot javob bermasa ogohlantirish» (2, 5, 15 daqiqa yoki 1 soat): bildirishnoma
  10 daqiqada ko'pi bilan bir marta chiqadi, bosilsa bo'lim ochiladi. «Bot javob bergan suhbatlar o'qilgan hisoblansin» ham shu yerda.
- Kuzatuv so'zlari (har botda 30 tagacha, 2–40 belgi): odam yozgan xabar matnida so'zning boshidan mos kelsa, suhbat «Kuzatuv» bo'limiga
  tushadi, qatorda o'sha xabar ko'rinadi va bosilsa yozishma undan ochiladi. So'zlar o'zgarsa, bor xabarlar qayta tekshiriladi.
- Bir nechta xabar: Ctrl+bosish yoki menyudagi «Tanlash», Shift+bosish — oradagilari. Tepada «Uzatish», «Nusxa», «O'chirish»; Ctrl+C, Delete,
  Esc. Xizmat xabarlari tanlanmaydi.
- Suhbatni faylga saqlash (`⋯` → «Faylga saqlash…»): HTML (yozishma ko'rinishida, bezagi bilan) yoki TXT. Rasm va fayllar o'rnida nomi.
- Belgilar zaxirasi (sozlamalar): faylga saqlash, fayldan tiklash (faqat qo'shadi), ochiq suhbatga yuborish.
- Arxivlangan suhbatga yangi xabar kelsa ro'yxatga qaytadi, ovozsiz bo'lsa arxivda qoladi. Ovozsiz suhbatdan
  bildirishnoma chiqmaydi.
- Xabar ustida o'ng tugma: javob berish, tahrirlash, uzatish, nusxa olish (butun matn yoki belgilangan qismi), rasmdan nusxa, faylni saqlash,
  tayyor javob qilib saqlash, o'chirish. Havola ustida: ochish, nusxa olish. Matn maydonlarida: kesib olish, nusxa olish, qo'yish, bezak
  (yozish maydonida), hammasini belgilash, bekor qilish. Bo'sh joyda hech narsa ochilmaydi (brauzerning ruscha menyusi hech qayerda chiqmaydi).
- Ovoz pleyeri: surish (← → 5 soniya), 1×, 1,5×, 2× tezlik (hamma ovozga birdan, eslab qolinadi); bir vaqtda bittasi eshitiladi.
- Tahrirlash: bot yuborgan har qanday xabar (bot dasturi yuborgani ham), muddati cheklanmagan; bo'sh maydonda ↑ — shu ilovadan qo'lda
  yozilgan oxirgi xabar. Uzatilgan xabar, stiker, so'rovnoma va pastki klaviatura bilan yuborilgani tahrirlanmaydi.
- O'chirish: oxirgi 48 soatda yuborilgani, odamning chatidan ham o'chadi; bazada «o'chirilgan» belgisi bilan qoladi.
- Tayyor javoblar (har botda 200 tagacha): xabar boshida «/» yoki chaqmoq tugmasi. Bezagi saqlanadi, `{ism}` o'rniga suhbatdoshning
  ismi tushadi. Tanlangani maydonga qo'yiladi, o'zi yuborilmaydi.
- Rasm, video va fayl yuborish: qisqich tugmasi, Ctrl+V yoki sudrab tashlash. Ko'rib chiqish oynachasida ro'yxat, izoh
  (1024 belgigacha) va «Fayl qilib yuborish». Bir yo'la 30 tagacha, har biri 2 GB gacha; rasm va videolar 10 tadan albom,
  audio va fayllar alohida albom, GIF bittadan. Javob berish ham ishlaydi. Yozish maydoni tepasida foizi, «Bekor qilish»,
  xatoda sababi va «Qayta urinish». Oyna yopilsa ham fonda davom etadi; chiqilsa yuborilmay qoladi (oldin so'raladi).
- Uzatish: xabar menyusi yoki rasm ko'rgichdan «Uzatish…», kimga ekani tanlanadi, xabar yozish maydoni tepasida kutadi va «Uzatish»
  bosilgandagina ketadi. «Ismini yashirish» — asl egasi ko'rinmaydi. Tanlangan bir nechta xabar (100 tagacha) bitta so'rov bilan ketadi.
- Ovozli xabar: mikrofon tugmasi yoki Ctrl+D; to'xtatib tinglab ko'rish, o'chirish (5 soniyadan uzuni so'ralib). 30 daqiqagacha. Suhbat
  almashsa, oyna yopilsa yoki yig'ilsa yozish to'xtaydi, yozilgani o'sha suhbatda qoladi (ro'yxatda «Qoralama: ovozli xabar»),
  ilovadan chiqishdan oldin so'raladi.
- «+» tugmasi (yozish maydoni yonida): so'rovnoma, stiker, dumaloq video.
  So'rovnoma: savol (300 belgigacha), 2–12 variant (har biri 100 belgigacha), anonim yoki ochiq ovoz, bir nechta javob, viktorina (to'g'ri javob,
  200 belgigacha izoh). Ovozlar yozishmada foizi bilan; xabar menyusida «Natijani yangilash» va «So'rovnomani yopish».
  Stiker: to'plam havolasi yoki nomi bilan qo'shiladi (har botda 30 tagacha), suhbatdagi stikerdan ham («Stiker to'plamini qo'shish»); tanlab
  yuboriladi. Jonli (.tgs) va video stikerlarning faqat rasmi ko'rinadi.
  Dumaloq video: video fayldan yoki kameradan, markazidan kesilgan 384×384, 1 daqiqagacha; tayyorini ko'rib yuborish, javob tariqasida ham.
- Rasm va fayllar (suhbat tepasidagi rasm belgisi yoki Ctrl+G): o'ngdagi ustunda shu suhbatdagi rasm va video, fayl, ovoz, havolalar oyma-oy,
  soni bilan. O'ng tugma: suhbatda ko'rsatish, uzatish, nusxa, saqlash, o'chirish. Tor oynada suhbat ustida ochiladi.
- Qoralama: tugallanmagan javob har suhbatda alohida saqlanadi (veb-oyna xotirasida, shu kompyuterda).
- Sana yozuvi, surilganda tepada chiqadigan sana yoki `⋯` → «Sanaga o'tish» — taqvim (← → ↑ ↓, PgUp, PgDn, Home, End; sarlavhasi bosilsa oylar). Iqtibos qilingan javob bosilsa, asl xabarga o'tiladi.
- Matn bezagi: qalin, qiya, chizilgan, kod, iqtibos, yashirin matn (bosilsa ochiladi), havolalar (asl manzili ustiga
  borilganda ko'rinadi; faqat http, https va tg havolalari bosiladi).
- «Botni to'xtatgan» belgisi: odam botni bloklasa (Telegram xabar bersa yoki javob yetib bormasa) qo'yiladi, yana yozsa olinadi.
- Rasm va video ko'rgich: bosilsa katta ochiladi, ← → — keyingisi, bosib kattalashtirish, yuklab olish, Esc — yopish.
- Statistika (tepadagi ustunchalar belgisi): yangi odamlar, yozgan odamlar, kelgan xabarlar va bot javoblari
  (oldingi davrning xuddi shu paytigacha bo'lgan qismi bilan solishtiriladi), kunma-kun grafiklar, kun soatlari,
  eng ko'p yozganlar, Telegram tili. Davr: 7 / 30 / 90 kun yoki hammasi. Har grafik jadval ko'rinishiga o'tadi.
- Bildirishnoma — har bot uchun alohida: o'chiq (boshida shunday), faqat yangi odam yozganda yoki har bir xabarda.
  Oyna oldinda ochiq turganda chiqmaydi; bosilsa o'sha yozishma ochiladi.
- Sozlamalar: mavzu (tizimdagidek / yorug' / qorong'i), fonda qolish, kompyuter yoqilganda o'zi ochilish,
  bildirishnomalar, ma'lumot papkasi va jurnalni ochish.
- Tartib (qidiruv yonidagi tugma): oxirgi yozganlar, yangi kelganlar, eng eski kelganlar, ko'p yozganlar.
- `⋯` → «Ro'yxatni yuklash (Excel)» — hamma yozganlar Excel ochadigan CSV faylda.
- Oxirgi ochilgan yozishma eslab qolinadi.

## Telegram ilovasidan farqi

Bu belgilar (o'qilgan, qadalgan, arxiv, ovozsiz, jild, izoh) faqat shu ilovaning bazasida turadi: Telegram botlarga bunday
ro'yxat bermaydi, shuning uchun hech narsa yuborilmaydi. Ataylab qo'shilmagan yoki imkonsiz:

- Onlayn holati, «yozyapti…», bot javobi o'qilganini ko'rish — Telegram buni botlarga aytmaydi.
- Suhbatni yoki tarixni o'chirish — yozishmaning yagona nusxasi shu yerda, qaytarib bo'lmaydi. O'rniga arxivlash bor.
- So'rovnomada kim qaysi javobni tanlagani — ko'rsatilmaydi (faqat sonlar). Stikerlar qimirlamaydi: jonli stiker o'ynatgichi qo'shilmagan.

## Cheklovlar

- Faqat tokeni bor botlar. Begona botning yozishmalarini ko'rib bo'lmaydi.
- Skanerdan oldin o'chirilgan xabarlar ko'rinmaydi.
- Superguruh va kanallar ko'rsatilmaydi (ularning xabarlari alohida hisoblanadi).
- Bot odamga birinchi bo'lib yoza olmaydi; botni bloklagan odamga xabar yetmaydi.
- Statistika faqat ilova o'qib olgan xabarlar bo'yicha (sahifada «… dan beri yozib olingan» deb ko'rsatiladi).

## Eski xabarlar (katta botlar uchun muhim)

- Yangi xabarlar ilova ishlab turganda (fonda ham) darrov, so'rovsiz keladi.
- **Tez yo'l (2.9, `farq.py`)**: Telegram har botning hodisalarini (yangi xabar, tahrir, o'chirish) ketma-ket raqamlaydi — `pts`.
  `updates.getDifference` «shu raqamdan keyin nima bo'lgan» degan so'rovga bir yo'la ≈100 ta hodisani beradi. 30.12.2026 da o'lchandi:
  27 soniyada ketma-ket 60 ta so'rov (3 557 xabar), FLOOD yo'q; `messages.getMessages` cheklovidan **alohida**, ya'ni jonli botga tegmaydi.
  Kichik botda boshigacha, katta botda kamida 2 yil orqagacha beradi; undan pastida «juda uzoq» deydi — qolgani eski usulda o'qiladi.
  `qts` navbati hech qachon oldinga surilmaydi (botning o'ziga keladigan hodisalar yo'qolmasin).
- Tartibi: (1) ilova yopiq turgan davr — oxirgi ko'rilgan hodisadan hozirgacha, tahrir va o'chirishlari bilan (pauzaga qaramaydi); (2) eski
  oraliqlar tepadan pastga, `FARQ_OYNA` hodisalik oynalar bilan, har oynadan keyin joyi saqlanadi; (3) bo'sh qolgan raqamlar `getMessages` bilan
  bir tekshiriladi (yo'q xabar cheklovni yemaydi). Ketma-ket `FARQ_XATO` ta tushunarsiz xatodan keyin shu ochilishda eski usulga o'tiladi.
- **Eski usul** (`messages.getMessages`): taxminan 200 ta xabar / 30 soniya va bu cheklov **botning o'zi bilan umumiy**. Uni tugatib qo'ysa,
  ishlab turgan bot ham kutib qoladi (23.12.2026 da katta bir botda o'lchandi: javoblar 0,2 s o'rniga 29 s gacha kechikdi). Shuning uchun
  sekundiga 2 ta (cheklovning ~30% i), kichik bo'laklarda; cheklovga urilsa 5 daqiqa to'xtaydi va tezlik ikki baravar kamayadi.
  `tg.py` dagi `TEZLIK` ni oshirmang.
- Katta botda o'zi faqat oxirgi 20 000 ta raqam o'qiladi (`CHUQURLIK`, ≈5 daqiqa). Undan eskisi — kartadagi «O'qish…»: 20 000, 100 000,
  500 000 ta yoki hammasi, har birining taxminiy vaqti yonida. Istalgan payt to'xtatiladi.
- O'qish ilova ishlab turganda ketadi (oyna yopiq, fonda bo'lsa ham); to'xtagan joyidan davom etadi.
- Karta (`oyna.js`, `skanKarta`): holati `/api/holat` va `/api/kut` dagi `skan` dan — `tepa, qoldi, eski, jami, hol, bosqich, sana, qolgan_s, eski_s, tin, kutish,
  tez, aloqa`. Yangilanishlar orasida soni har soniyada tezligiga qarab yuradi (ko'pi bilan bir bo'lak oldinga).

## Tarix fayli (`tarix.py`)

- `.bottarix` — oddiy zip: `tarif.json` va har bot uchun papka (`holat.json`, `odamlar.jsonl`, `guruhlar.jsonl`, `xabarlar.jsonl`, `suhbatlar.jsonl`,
  `belgilar.json`, `rasm/`, ixtiyoriy `fayl/`). O'lchov: 32 305 xabar → 2,1 MB, 0,7 soniya.
- Token ham, `.session` ham kirmaydi: bitta sessiya ikki kompyuterda ishlatilsa Telegram uni yopib qo'yadi. `pts` va `langar` esa kiradi:
  token kiritilgach faqat fayl saqlangandan keyingi hodisalar olinadi. `access_hash` bot akkauntiga tegishli, shuning uchun boshqa kompyuterda ham yaraydi.
- Ochishda fayl avval oxirigacha tekshiriladi (buzilgan bo'lsa hech narsa yozilmaydi), keyin bor ma'lumotga qo'shiladi: xabar, belgi va izohlar
  o'chmaydi, bir xil xabarning yangiroq ko'rinishi qoladi. Ochilgan bot tokensiz ham ko'rinadi (`meta.tarixdan`), token esa keyin so'raladi.
- Fayl bosilganda (2.9.1): `FaylTuri` (`Qobiq.cs`) har ishga tushishda `HKCU\Software\Classes\.bottarix` → `BotOynasi.Tarix` yozuvini qaraydi, ilova papkasi
  ko'chgan bo'lsa yo'lini to'g'rilaydi (`--data`, `--dev`, `--sinov` bilan ochilgan nusxa tegmaydi). Windows ilovani fayl yo'li bilan ochadi. Ilova ochiq
  bo'lsa ikkinchi nusxa yo'lni nomli quvur (`BotOynasi_<xesh>_fayl`) orqali birinchisiga beradi, oldinga chiqish huquqini ham o'tkazadi va yopiladi. Yo'l
  sahifaga («salom» dan keyin) `tur: tarix` xabari bo'lib boradi, `tarixYoldan` uni `amal: yol` bilan so'raydi: ichki qism fayldan nusxa oladi, asliga tegilmaydi.
  Bog'lanishni butunlay olib tashlash (ilova papkasi o'chirilsa): `reg delete HKCU\Software\Classes\.bottarix /f` va `reg delete HKCU\Software\Classes\BotOynasi.Tarix /f`.
- API: `/api/tarix` (saqlash, holati, bekor qilish; `yol` — bosilgan fayl), `/api/tarix_yukla` (ochish). `.bottarix` fayllari repoga kirmaydi (`.gitignore`).

## Yuklab olish va profil

- `yuklash.py`: fayl to'g'ridan-to'g'ri «Yuklanmalar\Bot oynasi» ga o'z nomi bilan tushadi, yuklanayotganda nomi oxirida `.yuklanmoqda` turadi.
  512 KB li bo'laklar uchtadan, orasida `YUK_ORA` me'yori bilan (sekundiga ≈12 bo'lak, hamma fayllarga umumiy). 30.12.2026 da o'lchandi: oldin 0,7 MB/s,
  chegarasiz 7,9 MB/s, lekin 5–6 soniyada FLOOD; me'yor bilan 4,5–6 MB/s va 240 MB da birorta FLOOD yo'q. FLOOD baribir kelsa oraliq 1,5 barobar
  uzayadi va 8 soniyadan keyin asta tiklanadi (`FLOOD_PREMIUM_WAIT` ham shu yo'lda: u `FloodWaitError` avlodi emas, `_KUT_XATO` bilan ushlanadi). Bir botda birga 2 ta fayl,
  navbat 100 ta, oxirgi 200 tasi `meta.yuklangan` da eslab turiladi. Ishga tushadigan turlar (`XAVFLI`) ilovadan ochilmaydi, faqat papkada ko'rsatiladi.
  Ilovadan chiqishda yuklanayotgan fayl bo'lsa so'raladi (`/api/holat` dagi `olish`).
- `profil.py`: `hisob()` — bazadan darrov (yozishma soni, faolligi, media, umumiy guruhlar), `profil_tg()` — Telegram'dan (o'zi haqida, tug'ilgan kuni, kanali,
  30 tagacha profil rasmi); javobi bazada qoladi va 10 daqiqa qayta so'ralmaydi. API: `/api/profil`, `/api/profil_rasm`.

## Botning o'z bazasidan ro'yxat

- Telegram «kim yozgan» ro'yxatini bermaydi, lekin bot o'z bazasida foydalanuvchilarini saqlaydi. Shu ro'yxatni
  ilovaga qo'shish: `python azolar.py <bot id yoki @username> <fayl>` (JSON qatorlar yoki sarlavhali CSV; `-` — standart kirish).
- Bunday odamlar ro'yxatda «yozishmasi hali o'qilmagan» bo'lib turadi; ochilganda ismi, rasmi va yozish imkoniyati
  Telegram'dan bitta so'rov bilan olinadi.

## Rasm va fayl qanday yuboriladi

- Rasm oynaning o'zida JPEG ga o'giriladi (eng uzun tomoni 2560 gacha, sifati 0,92; hajmi 10 MB dan oshsa 0,75). Shu bilan ichidagi
  joylashuv ma'lumoti (EXIF) ham ketmaydi, telefonda burib olingan rasm to'g'ri turadi. Ochilmaydigan yoki tomonlari 20 baravardan
  ko'p farq qiladigan rasm oddiy fayl bo'lib boradi. Videoning uzunligi, o'lchami va muqovasi ham shu yerda olinadi.
- Oyna faylni ichki qismga beradi (`POST /api/biriktir`, to'g'ridan-to'g'ri diskka: `fayl\<bot id>\yubor\`), keyin
  `POST /api/yubor_fayl` navbatga qo'yadi. Ichki qism uni Telegram'ga 512 KB li bo'laklarda yuklaydi (bir vaqtda 3 ta: 24.12.2026 da
  o'lchandi, bittadan 1,5 barobar tez, 6 tasi foyda bermaydi) va bitta so'rov bilan odamga yuboradi.
- Har xabarning tasodifiy raqami oldindan belgilanadi: aloqa uzilib qayta urinilganda ikki marta bormaydi. Albomlarning bir qismi
  ketgan bo'lsa, «Qayta urinish» faqat qolganini yuboradi.
- Yuborilgan fayl (50 MB gacha) keshga o'tadi, Telegram'dan qayta yuklanmaydi. Vaqtinchalik nusxalar yuborilgach, bekor qilingach va
  ilova yopilganda o'chadi.
- Yuborish eski xabarlarni o'qish navbatiga aralashmaydi, `TEZLIK` cheklovi unga tegishli emas.

## Yozish maydoni va tugmalar qanday ishlaydi

- Yozish maydoni bezakli (`contenteditable`), lekin ichidagi HTML hech qayerga ketmaydi: `oyna.js` undan toza matn va bezaklar ro'yxatini
  (turi, boshi, uzunligi) o'qiydi. Nusxalab qo'yilgan matn bezaksiz tushadi (faqat `text/plain`). Ctrl+Z / Ctrl+Y tarixi o'ziniki.
- `POST /api/yubor` va `/api/yubor_fayl` da bezaklar `bezak` bo'lib boradi. `tg.py` (`_bezakli`) ularni qayta tekshiradi: 100 tagacha, faqat
  matn chegarasida, havola faqat http, https yoki tg.
- Enter bosilganda matn maydondan darrov emas, haqiqatan yuborilgach olinadi. Yuborilayotganda yana Enter bosilsa, yangi yozilgani
  navbatga alohida xabar bo'lib qo'yiladi. Xato bo'lsa matn, bezagi va javob belgisi joyida qoladi.
- Hamma tugmalar bitta joyda ushlanadi (`oyna.js`, `tugma(e)`), ro'yxati `TUGMALAR` da: yangi tugma qo'shilsa ikkalasiga ham yoziladi.
  Esc har bosishda bitta narsani yopadi, tartibi `orqaga()` da.
- Ctrl+W, Ctrl+M va Ctrl + − 0 ni oynaning o'zi bajaradi: sahifa qobiqqa `yop`, `kichrayt`, `zoom` xabarini beradi.

## Ko'rinish qanday qurilgan

Yangi joy qo'shilganda shu tayyor bo'laklar ishlatiladi, yangi uslub o'ylab topilmaydi:

- **Yozuv o'lchamlari** faqat 11, 12, 13, 14, 15, 17, 22 va 26 piksel (katta stiker 72, xizmat sahifalari 52), burchaklar 4, 8, 12, 14 va 99
  (ro'yxati `oyna.css` boshida). Rang faqat o'zgaruvchi orqali; xira yozuv (`--matn3`, yuborilgan xabarda `--chiq2`, `--chiq3`) o'z fonida
  kamida 4,5:1 o'qilishi kerak. `sinov\dizayn_sinov.py --qism rang` buni ikkala mavzuda o'lchaydi.
- **Vaqt matn yonida**: `.matnv` ichida `.matn` va `.ost`. Matn oxirida vaqtning o'zi kenglikda ko'rinmas joy qoladi (`data-vaqt` →
  `.matn::after`), sig'masa keyingi qatorga tushadi. `data-vaqt` va `.ost` ning matni har doim bir xil bo'lsin.
- **Guruhlash**: bitta odamning 15 daqiqa ichida ketma-ket yozganlari (`GURUH_ORA`) `davomi` va `oxiri` belgisini oladi. Belgi xabarni
  qayta chizmasdan qo'yiladi: o'ynab turgan ovoz uzilmaydi.
- **Ustki oyna**: `pardaOch(parda, tanlanadigan tugma yoki maydon)` va `pardaYop(parda)`. Orqadagi sahifa `inert` bo'ladi, Tab oyna ichida
  aylanadi. Mazmuni `.oynai` ichida (faqat shu qism suriladi), sarlavha `h3` va tugmalar `.oynat` joyida turadi.
- **Menyu**: `kmenyu(hodisa yoki tugma, bandlar, ongda)`. Band: `{ ik, t, fn | ich, belgi, xavfli, kl }`. Joy bo'lmasa o'zi teskari tomonga ochiladi.
- **Taqvim**: `taqvim(tugma, boshidagi vaqt, tanla)`. Brauzerning `input type=date` i ishlatilmaydi: u Windows tilida ochiladi.
- **Ovoz pleyeri**: `pleyer(manzil, { dur, nom, izoh, tur, tayyor })`. Fayl «Tinglash» bosilgandagina olinadi.
- **Topilgan so'z**: CSS Highlight API (`::highlight(topilgan)`), xabarning o'zi o'zgarmaydi.
- **Xabarnoma** (`xabarBer`): joyini `xabarchaJoy()` belgilaydi, yozish maydoni va oyna tugmalarini to'smaydi.
- **Tor oyna**: ro'yxat 280–370 piksel; suhbat ustuni 620 pikseldan tor bo'lsa (`@container suhbat`) yozuvli tugmalar belgiga aylanadi.

## Tahrirlash, o'chirish va tayyor javoblar qanday ishlaydi

- Telegram qoidasi: tahrir so'rovida yuborilmagan tugma va bezak xabardan o'chib ketadi. Shuning uchun `tg.py` (`tahrirla`) avval xabarning
  asl nusxasini Telegram'dan o'qiydi, tugmalari, premium emoji va oldindan ko'rish (havola) sozlamasini yangi matnga ko'chiradi, keyin saqlaydi.
- Tahrir boshlanganda ilova xabarni bir marta tekshiradi (`POST /api/tahrir`, `matn` siz): Telegram ruxsat bermasa sababi darrov chiqadi,
  bot xabarni shu orada o'zgartirgan bo'lsa yangi matni maydonga tushadi.
- Aloqa uzilib javob kelmay qolsa, xabar qayta o'qiladi: ilova Telegram'dagi haqiqiy holatni ko'rsatadi.
- Tugmasiz xabar tahrirlansa, Telegram uni `edit_hide` bilan qaytaradi: «tahrirlangan» belgisi suhbatdoshda ham, ilovada ham chiqmaydi.
- Tahrirlanayotgan matn suhbat almashganda ham turadi; shu paytgacha yozib turilgan javob qoralamada saqlanib, tahrirdan keyin qaytadi.
- `POST /api/ochir` 48 soatdan eski xabarga Telegram'dan rad javobini oladi; oyna buni so'rov yubormasdan oldin tushuntiradi.
- `GET/POST /api/tayyor` — tayyor javoblar (`tayyor` jadvali). Telegram'ga hech narsa yuborilmaydi.

## Uzatish, ovozli xabar va rasm-fayllar ro'yxati qanday ishlaydi

- `POST /api/uzat` (`kimdan`, `id`, `peer`, `yashir`) — Telegram'ning o'z uzatish so'rovi (`messages.ForwardMessages`), fayl qayta yuklanmaydi.
  Aloqa uzilib javob kelmasa, xuddi o'sha tasodifiy raqam bilan qayta so'raladi: xabar ikki marta bormaydi. Himoyalangan xabarni Telegram
  uzattirmaydi, sababi yoziladi. Uzatilgan rasmning keshdagi nusxasi yangi xabarga ham bog'lanadi.
- Ovoz `MediaRecorder` bilan yoziladi (Opus, 32 kbit/s). Brauzer uni WebM qilib beradi, Telegram esa OGG kutadi: `oyna.js` (`webmOqi`, `oggQur`)
  ovozni qayta siqmasdan OGG ga ko'chiradi, tashqi dastur kerak emas. Yuborilishi odatdagi fayl yo'lidan (`/api/biriktir`, `/api/yubor_fayl`,
  turi `voice`), ovoz to'lqini va uzunligi bilan. Tinglab ko'rilgani va yuborilgani — bitta fayl.
- Qobiq ruxsatlardan faqat mikrofon va kamerani, faqat ilovaning o'z sahifasiga beradi (`PermissionRequested`), qolgani rad etiladi.
- Yuborilmagan ovoz, tayyorlangan dumaloq video yoki saqlanmagan tahrir turganda sahifa qobiqqa `band` xabarini beradi: fonda veb-oyna yopib yuborilmaydi, chiqishdan oldin so'raladi.
- `GET /api/media` (`peer`, `tur`: rasm, fayl, ovoz, havola; `oldin`, `limit`) faqat shu kompyuterdagi bazadan o'qiydi. Telegram'dan faqat ekranda
  0,15 s dan ko'p ko'rinib turgan rasmlarning kichik nusxasi, uchtadan navbat bilan so'raladi (eski xabarlar cheklovi bot bilan umumiy). Surib
  o'tib ketilgani navbatdan tushadi, bir marta olingani keshda qoladi.

## So'rovnoma, stiker va dumaloq video qanday ishlaydi

- So'rovnoma: `POST /api/sorovnoma` (`savol`, `variantlar`, `anonim`, `kop`, `togri`, `izoh`, `javob`) → `messages.SendMedia` + `InputMediaPoll`.
  Bazada `kind='poll'`, `info` da savol, variantlar `[matn, ovozlar, belgi]`, turi va (viktorinada) to'g'ri javob bilan izoh: Telegram ularni
  botning o'ziga qaytarmaydi, shuning uchun yuborilganda saqlab qo'yiladi. Ovozlar `UpdateMessagePoll` bilan keladi (`_h_sorovnoma`,
  `baza.sorovnoma_yoz`); bu yangilanish navbatga tushmaydi, ya'ni ilova yopiq paytdagisi yo'qoladi: `POST /api/sorovnoma_amal`
  (`amal`: `yangila` — xabarni bitta so'rov bilan qayta o'qiydi, `yop` — `EditMessage` bilan yopadi).
- Stiker: `GET /api/stiker` (ro'yxat yoki `toplam` tarkibi), `POST /api/stiker` (`amal`: `qosh`, `ochir`, `yubor`), `GET /api/stiker_rasm`.
  To'plamlar ro'yxati `meta.stiker` da (nomi, sarlavhasi, soni); tarkibi `messages.GetStickerSet` bilan olinib, bir soat xotirada turadi.
  Bu so'rov o'qish navbatidan (`_sorov`) o'tmaydi: Telegram kutishni so'rasa, eski xabarlarni o'qish sekinlashmaydi. Rasmlari
  `fayl\<bot id>\st<hujjat id>_k.*` ga keshlanadi, bir vaqtda uchtadan yuklanadi. Yuborish — `InputMediaDocument` (fayl qayta yuklanmaydi);
  fayl havolasi eskirgan bo'lsa to'plam bir marta yangilanib, qayta uriniladi.
- So'rovnoma va stikerning tasodifiy raqami 10 daqiqa eslab qolinadi (`_md_rid`): javobi kelmay qolib qayta bosilsa, xabar ikki marta bormaydi.
- Dumaloq video: sahifa manbani (video fayl yoki kamera) 384×384 tuvalga markazidan kesib chizadi va `MediaRecorder` bilan H.264 + AAC qilib
  yozadi (haqiqiy vaqtda, 1 Mbit/s). Brauzer «bo'lakli» MP4 beradi (har bo'lakning o'z jadvali — `moof`); `oyna.js` `mp4Yaxlit` uni kadrlarni
  qayta siqmasdan oddiy MP4 ga yig'adi: boshida bitta to'liq jadval (`moov`), keyin kadrlar (`mdat`). Shunda fayl har qanday Telegram
  ilovasida o'ynaydi va uzunligi ma'lum bo'ladi. Kompyuter band bo'lib oxirgi kadrlar chizilmay qolsa, tasvir izi ovozdan qisqa chiqadi:
  bunda oxirgi kadrning muddati ovoz tugaguncha uzaytiriladi, uzunlik esa butun fayl bo'yicha hisoblanadi. Video fayl tayyorlanganda avval
  yozgich ishga tushadi, keyin ijro boshlanadi: sahifa shu lahzada qotib qolsa ham videoning boshi yozuvdan tashqarida qolmaydi. Yuborilishi odatdagi fayl yo'lidan (`/api/biriktir`, `/api/yubor_fayl`, turi `round`):
  `DocumentAttributeVideo(round_message=True)`, 320×320 muqova bilan. Ichki qism faqat kvadrat, 640 pikseldan va 1 daqiqadan oshmaydigan
  MP4 ni qabul qiladi, izohsiz va yakka o'zi.
- Oyna yashirilsa yoki yig'ilsa brauzer kadr chizishni to'xtatadi. Video fayl tayyorlanayotgan bo'lsa, yozish to'xtab turadi
  (`MediaRecorder.pause`) va oyna qaytganda davom etadi. Kamera esa ko'rinmas oynada ochiq qolmaydi: yozilayotgan video shu yerda tugaydi
  (yozilgani tayyor turadi), hali yozilmayotgan bo'lsa kamera yopiladi.
- Tayyorlanayotgan yoki tayyor video turganda sahifa qobiqqa `band` xabarini beradi (ovozli xabardagi kabi): fonda veb-oyna yopib
  yuborilmaydi, chiqishdan oldin so'raladi. Kameradan yozilgan 5 soniyadan uzun video so'ralmasdan o'chmaydi.

## Javobsiz, kuzatuv, tanlash, faylga saqlash va zaxira qanday ishlaydi

- «Javobsiz» alohida saqlanmaydi: har so'rovda `dialogs` dan hisoblanadi (`baza.py`, `_jv_sql`: `last_in = last_id`, `last_date` bir daqiqadan
  eski, `javob_k` dan keyin). «Javob kerak emas» `dialogs.javob_k` ga oxirgi xabar raqamini yozadi. `tg.py` `_jv_vaz` har 15 soniyada sanaydi va
  kerak bo'lsa `majbur` belgili bildirishnoma so'raydi: qobiq uni bot rejimi «o'chiq» bo'lsa ham ko'rsatadi, bosilganda sahifaga bo'lim nomini beradi.
- Kuzatuv so'zlari `meta.s_kuzat` da; har yangi kelgan xabar `kuzat_re` bilan tekshiriladi, topilsa `dialogs.kuzat` ga xabar raqami yoziladi,
  `kuzat_k` — ko'rilgani. Har botning sozlamalari (`jv_ogoh`, `oq_javob`, `kuzat_bildir`) `meta.s_*` da, `POST /api/sozlama`.
- `POST /api/ochir` va `POST /api/uzat` `id` o'rniga `idlar` (100 tagacha butun son) ham oladi: bitta `messages.DeleteMessages` /
  `messages.ForwardMessages` so'rovi. O'chirishda Telegram hammasini o'chirmasa, qolganlari qayta tekshiriladi va faqat haqiqatan
  o'chgani belgilanadi. Uzatish uzilib qolsa, o'sha tasodifiy raqamlar bilan qayta so'raladi (ikki marta bormaydi).
- `GET /api/eksport` (`bot`, `peer`, `tur`: html yoki txt) — `eksport.py` faylni faqat shu kompyuterdagi bazadan, alohida ulanishda, bitta
  o'qish tranzaksiyasida va 2 000 xabardan bo'laklab yig'adi; Telegram'ga hech narsa so'ralmaydi. HTML da begona matn to'liq zararsizlantiriladi,
  sahifaning o'zida skriptlar taqiqlangan (CSP), havolalardan faqat http, https va tg qoladi. Javob `attachment` bo'lib keladi.
- `GET /api/zaxira` — hamma botlarning belgilari bitta JSON faylda (`tur: bot-oynasi-belgilar`, `versiya: 1`): suhbatlar (qadalgan, arxiv,
  ovozsiz, izoh, jildlar), jild nomlari, tayyor javoblar, kuzatuv so'zlari, bot sozlamalari. O'qilgan-o'qilmagan holati va xabarlar kirmaydi.
  `POST /api/zaxira` (16 MB gacha) avval butun faylni tekshiradi (bitta noto'g'ri yozuv bo'lsa hech narsa yozilmaydi), keyin faqat qo'shadi:
  bor qadash, izoh va tayyor javob o'zgarmaydi. Suhbati hali yo'q odamning belgisi `belgi_kut` jadvalida kutadi va suhbat paydo bo'lganda
  (`xabar_yoz`, `azolar_yoz`) o'zi qo'yiladi. Ilovaga ulanmagan botning bo'limi o'tkazib yuboriladi.

## Ma'lumot qayerda

- `%USERPROFILE%\BotOyna` — har kompyuterda alohida:
  `<bot id>.session` (ulanish kaliti), `<bot id>.db` (yozishmalar va qidiruv jadvali), `fayl\`, `rasm\` (yuklangan fayllar),
  `sozlama.json` (ilova sozlamalari), `jurnal.log` (ichki qism), `qobiq.log` (oyna), `oyna\` (veb-oyna keshi).
- `fayl\<bot id>\` — ochib ko'rilgan (yoki ilovadan yuborilgan) rasm va fayllarning nusxalari, ya'ni kesh: `<xabar id>.<kengaytma>`, kichik ko'rinishi `<xabar id>_k.jpg`.
  Hajmi sozlamalarda ko'rinadi (`/api/kesh`), «Tozalash» hammasini o'chiradi. `KESH_JAMI` (2 GB) dan oshsa, eng avval ochilganlari o'chirilib,
  chegaraning 75 % iga tushiriladi (fayl ochilganda uning «oxirgi ochilgan» vaqti yangilanadi). Fayllar Telegram'da turadi: so'ralganda qayta yuklanadi;
  faqat Telegram'dan o'chirilgan xabarning fayli qaytmaydi. `rasm\<bot id>\` — profil rasmlari, odam rasmini almashtirsa eskisi o'chiriladi.
- Bot birinchi ulanishda ulanmasa (internet yo'q, Telegram javob bermadi yoki kutishni so'radi), `Ilova.ulan` o'zi qayta urinadi: oraliq 5 s dan
  boshlanib 60 s gacha uzayadi, holat satridagi «Hozir urinish» kutmasdan urinadi. Token, api_id yoki kutilmagan xatoda urinilmaydi.
- Aloqa ish paytida uzilsa: Telethon o'zi qayta ulanadi (≈5 daqiqa urinadi), voz kechsa — navbatdagi so'rov xato oladi va `_sorov` mijozni o'zi qayta ulaydi (`ALOQA_TIN` oralig'i bilan, aloqa qaytguncha). Har bir so'rovning vaqt chegarasi bor: o'qishda `SOROV_KUT` (60 s), yuborishda `YUB_SOROV_KUT` (120 s), foydalanuvchi amallarida `AMAL_KUT` (25 s), Telethon ichidan ketadigan har qanday so'rovda `MIJOZ_KUT` (150 s, `_chegarala`). Chegara shart: Telethon qayta ulanayotgan paytda berilgan so'rov uning navbatida turadi va qayta ulanish muvaffaqiyatsiz tugasa abadiy javobsiz qoladi — 25.12.2026 da Telegram 2 soat ochilmaganda asosiy botning o'qish navbati shu sabab 4 soat qulflanib turgan (2.7.1 da tuzatilgan). Vaqti o'tgan yoki voz kechilgan so'rov Telethon navbatidan olib tashlanadi (`_navbat_tozala`): aks holda aloqa tiklangach o'zicha ketib qolardi. Jurnalda: «aloqa xatosi …», keyin «aloqa tiklandi».
- Qayta ulash `_tikla` orqali (2.7.2): `connect()` yarim yo'lda BEKOR QILINMAYDI. U avval tarmoqqa ulanadi (`is_connected()` True bo'ladi), keyin serverning birinchi javobini kutadi va faqat shundan so'ng yangilanishlar tinglovchisini (`_updates_handle`) ishga tushiradi; shu oraliqda bekor qilinsa mijoz «yarim ulangan» qoladi: so'rovlar ishlaydi, yangi xabar, tahrir, o'chirish va ovoz hodisalari kelmaydi. Shuning uchun `ULAN_KUT` (30 s) ichida ulgurmagan urinish fonda davom etadi (`Bot._ulanish`), keyingi chaqiruv o'shani kutadi; `ULAN_ENG` (150 s) dan uzoq qotgani bekor qilinadi. Qayta ulashdan oldin mijoz har safar toza uziladi (`_qayta_ulan`): Telethon'ning eski tinglovchisi hali tugamagan bo'lishi mumkin, `connect()` esa yangisini ishga tushiradi. «Yarim ulangan» holatni (`_yarim_ulangan`: ulangan, tinglovchisi yo'q yoki tugagan) `_dum_vaz` har aylanishda tekshiradi (`_tinglovchi_tekshir`) va o'qish qulfi ostida mijozni uzib, qayta ulaydi; ko'pi bilan `YARIM_ORA` (600 s) da bir marta. Uzish paytida yo'lda bo'lgan so'rovni Telethon bekor qiladi: `_qorovul` buni vazifaning o'zi bekor qilinganidan ajratadi (`Task.cancelling()`) va vazifani davom ettiradi. Botga tegishli bo'lmay qolgan (eski) mijoz qayta ulanmaydi.
- Telegram serverining o'z nosozligi («internal issues», «No workers running»; Telethon so'rovni olti marta takrorlab `ValueError: Request was unsuccessful` bilan voz kechadi) — `_nosozlik`. `_sorov` buni vaqtinchalik holat deb oladi: `NOSOZ_TIN` (5, 15, 30, 60 s) oralig'i bilan qayta urinadi, jurnalga «Telegram nosozligi …» yozadi (traceback emas). Fon so'rovi javob kelguncha urinadi; odam kutib turgan (muhim) so'rov `NOSOZ_URIN` (3) urinishdan keyin `AloqaXato` bilan qaytadi, fon vazifasi esa `QOROVUL_TIN` (30 s) dan keyin davom etadi (`_qorovul`). 25.12.2026 22:22 da shunday nosozlikda jurnalga to'rtta xato yozilgan edi (ish to'xtamagan).
- Oynadagi (sahifadagi) kutilmagan JavaScript xatosi `/api/jurnal` orqali `jurnal.log` ga «oyna xatosi: …» bo'lib yoziladi (daqiqasiga ko'pi bilan 20 ta).
- Token saqlanmaydi. Ichki server faqat shu kompyuterdan ochiladi (127.0.0.1) va faqat ilova oynasiga javob beradi:
  har ishga tushishda yangi tasodifiy kalit beriladi, brauzerdan ochilsa «Ruxsat yo'q».
- Ilova alohida sessiya bo'lib ulanadi: botning tokeni va sozlamalari o'zgarmaydi, xabarlaridan esa faqat siz tahrirlagan yoki o'chirgani.
  Yagona ta'sir — eski usulda o'qish cheklovi umumiy (yuqoridagi bo'limga qarang); tez yo'l bunga tegmaydi.
- «Bu botni olib tashlash» ilovaning sessiyasini yopadi; botning o'zi va tokeni o'zgarmaydi.
- `.session` faylini boshqa kompyuterga ko'chirmang — har kompyuterda token bilan alohida kiring. Yozishmalar tarix fayli bilan ko'chadi.

## Boshqa kompyuterda

- `Bot oynasi` papkasi o'zi yetarli: ichida Python va kerakli kutubxonalar bor. Kerak: Windows 10/11 va
  «Microsoft Edge WebView2 Runtime» (Windows 11 da doim bor).
- Zip: [Releases](https://github.com/burhoniddinoff/bot-window/releases/latest), yoki `python -X utf8 yig.py --zip` ish stoliga `Bot oynasi.zip` (≈15 MB) qo'yadi.
  Arxivga `api.txt` kirmaydi: uni `Bot oynasi\kod\` yoki `%USERPROFILE%\BotOyna\` ga alohida qo'ying.
  Yo'riqnoma: `Bot oynasi\O'QING.txt`.

## Tuzilishi

```
Bot oynasi.exe  (qobiq\Qobiq.cs — C#, .NET Framework 4.8, WebView2)
   │  oyna, soat yonidagi belgi, bildirishnoma, bitta nusxa, sozlama.json, avtostart, bosilgan tarix fayli
   │  ichki qismni ishga tushiradi, kuzatadi, qulasa qayta ko'taradi
   ▼
tizim\pythonw.exe kod\ilova.py --oynasiz --qol --port P --data D --ota <jarayon>
   │  ilova.py — lokal server (aiohttp), tg.py — Telegram (Telethon), baza.py — SQLite (WAL, FTS5), azolar.py — ro'yxat qo'shish,
   │  eksport.py — suhbatni faylga saqlash va zaxira fayli, farq.py — tez o'qish, yuklash.py — yuklab olish, tarix.py — tarix fayli, profil.py — profil
   ▼
oyna.html / oyna.css / oyna.js — ko'rinish (kutubxonasiz, qat'iy CSP)
```

- Belgilar bazada: `dialogs` (`korilgan`, `belgi`, `qadalgan`, `arxiv`, `ovozsiz`, `izoh`, `last_in`, `javob_k`, `kuzat`, `kuzat_k`), `users.toxtatgan`,
  `messages.ent`, `messages.qol` (shu ilovadan qo'lda yozilgan), `jild`, `jild_azo`, `tayyor` va `belgi_kut` jadvallari; `meta.oqil_asos` — shu raqamgacha hamma xabar o'qilgan. Eski baza ilova
  ochilganda o'zi kengayadi (`baza.py`, `_kengaytir`).
- Bitta bazaga faqat bitta ulanish yozadi (`Baza.c`), qolganlari o'qiydi. Yozuvlar avval `-wal` fayliga tushadi, 4000 bet (16 MB, `WAL_BET`) yig'ilgach asosiy
  faylga ko'chiriladi. Ko'chirish diskni kutadi: diskni boshqa dastur band qilib turgan payt bittasi 10–35 soniya oladi. SQLite buni odatda yozayotgan
  ulanishning o'zida qiladi va 2.9.0 gacha ilova shu payt qotib turardi. Endi alohida oqimda ketadi (`baza.py`, `Yozuvchi`): 30.12.2026 da bir xil band diskda
  eng uzun to'xtash 12,7 soniyadan 0,7 soniyaga tushdi. Tez o'qish va tarix faylini ochish shu payt kutib turadi, kartada «Disk band, kutilyapti» yoziladi.
- Ko'chirish qoidasi: uni faqat yozuvchining o'zi, commit tugagach va jurnalda hali ko'chirilmagan bet bor paytda boshlaydi, bir vaqtda bittadan ko'p emas.
  SQLite 3.51.3 gacha (ilovada 3.50.4) hammasi ko'chirib bo'lingan jurnalda ko'chirish boshlanib, ayni lahzada yozuvchi jurnalni boshidan boshlasa baza
  buzilishi mumkin (sqlite.org/wal.html, 11-bo'lim); bu qoida bilan bunday lahza bo'lmaydi. Shuning uchun `wal_checkpoint` ni boshqa joydan chaqirmang.
- Telethon sessiyasi ham WAL jurnalda (`tg.py`, `_Sessiya`): Telethon uni har daqiqada asosiy oqimda saqlaydi, odatdagi jurnalda har saqlash diskni bir necha
  marta kutib, band payt ilovani yarim soniyadan bir necha soniyagacha to'xtatardi (o'lchandi: 312 ms, endi 0,4 ms).
- Qobiq ichki qismga `BOTOYNA_KALIT` muhit o'zgaruvchisi orqali kalit beradi va uni veb-oynaga HttpOnly cookie qilib qo'yadi.
- Sahifa ↔ qobiq: `chrome.webview.postMessage` (sahifadan: `salom`, `mavzu`, `sozla`, `papka`, `yop`, `kichrayt`, `zoom`, `qoy` (nusxa olinganini qo'yish: Ctrl+V bosiladi), `band`, `chiqish`; qobiqdan: `sozlama`, `och`).
- Bitta ma'lumot papkasida bitta nusxa (`qulf` fayli + nomli mutex). Eski usulda (`pythonw ilova.py`) ishlab turgan
  nusxa bo'lsa, ilova uni o'zi to'xtatib, o'rnini oladi.

## Yig'ish

```
python -X utf8 yig.py                 kodni «Bot oynasi\kod» ga yangilaydi (ilova ochiq bo'lsa ham bo'ladi)
python -X utf8 yig.py --exe           + Bot oynasi.exe ni qaytadan yasaydi (ilova yopiq bo'lishi kerak)
python -X utf8 yig.py --toliq         + ichidagi Python'ni ham qaytadan yig'adi (ilova yopiq bo'lishi kerak)
python -X utf8 yig.py --zip [papka]   + Bot oynasi.zip (api.txt siz; papka berilmasa — ish stoliga)
```

- Shu papkadagi `oyna.*`, `ilova.py`, `tg.py`, `farq.py`, `yuklash.py`, `profil.py`, `tarix.py`, `baza.py`, `azolar.py`, `eksport.py` — asl nusxa; `Bot oynasi\kod\` ga `yig.py` ko'chiradi.
- `oyna.*` o'zgarsa ochiq oyna o'zi yangilanadi; `ilova.py` / `tg.py` / `baza.py` o'zgarsa ilovani yopib qayta oching.
- `--exe` faqat `qobiq\Qobiq.cs` o'zgarganda kerak. Alohida kompilyator shart emas (Windows'dagi `csc.exe` ishlatiladi);
  WebView2 kutubxonalari `qobiq\webview2\` da.
- `--toliq` Python yoki kutubxona (Telethon, aiohttp) yangilanganda kerak.

## Sinov

Hammasi sun'iy ma'lumotda, Telegram'ga chiqmaydi, oynalar ekrandan tashqarida ochiladi. Har biriga bo'sh vaqtinchalik papka bering:

```
python -X utf8 sinov\dv_sinov.py     <papka>   ichki qism: kalit, qidiruv, statistika, bildirishnoma manbai      (42 tekshiruv)
python -X utf8 sinov\soxta_sinov.py  <papka>   soxta Telegram bilan o'qish, cheklov, uzilish                      (24)
python -X utf8 sinov\azolar_sinov.py <papka>   botning o'z ro'yxatini qo'shish                                    (24)
python -X utf8 sinov\qobiq_sinov.py  <papka> [--qism asosiy|nusxada|fayl]   Bot oynasi.exe: oyna, fon, sozlamalar, bildirishnoma, tugmalar, qayta
                                               ko'tarilish, mikrofon va kamera, ovoz va dumaloq video yozish, «Qo'yish», bosilgan tarix fayli; qismlari
                                               bir vaqtda yursa ≈70 s   (66)
python -X utf8 sinov\belgi_sinov.py  <papka> [--rasm papka] [--qism nom]   o'qilmagan, qadash, arxiv, jild, menyu, javob, qoralama,
                                               suhbat ichida qidirish: baza, API va sahifa (ko'rinmas Edge); 4 qism birga, ≈35 s   (61)
python -X utf8 sinov\fayl_sinov.py   <papka> [--rasm papka] [--qism nom]   rasm va fayl yuborish: bo'laklab yuklash, albom, uzilish, bekor
                                               qilish, API, oynacha, Ctrl+V, sudrash (soxta Telegram, ko'rinmas Edge); ≈15 s   (44)
python -X utf8 sinov\tugma_sinov.py  <papka> [--rasm papka] [--qism nom]   klaviatura tugmalari va bezakli yozish: haqiqiy tugma bosishlari
                                               (ko'rinmas Edge); 5 qism birga, ≈45 s                                 (86)
python -X utf8 sinov\tahrir_sinov.py <papka> [--rasm papka] [--qism nom]   tahrirlash, o'chirish, tayyor javoblar: Telegram qoidalari, API va
                                               sahifa (haqiqiy tugma bosishlari, ko'rinmas Edge); 3 qism birga, ≈20 s   (66)
python -X utf8 sinov\uzat_sinov.py   <papka> [--rasm papka] [--qism nom]   uzatish, ovozli xabar (soxta mikrofon, OGG alohida tekshiriladi), rasm va
                                               fayllar ro'yxati (ko'rinmas Edge); 5 qism birga, ≈25 s                  (72)
python -X utf8 sinov\ulanish_sinov.py <papka>  birinchi ulanish muvaffaqiyatsiz bo'lsa o'zi qayta urinish, botning ismi va rasmi (soxta Telegram); ≈17 s   (19)
python -X utf8 sinov\osilish_sinov.py <papka>  so'rov javobsiz qolsa bot osilib qolmasligi: o'qish, yuborish, matn, Telethon navbati; ≈12 s   (12)
                                               OSILISH_CHEGARASIZ=1 bilan (chegaralar o'chiq) 8 ta XATO berishi kerak — sinov xatoni ushlashining isboti
python -X utf8 sinov\tiklanish_sinov.py <papka>  Telegram nosozligi (xato yozilmaydi, qayta uriniladi), qayta ulanish bekor qilinmasligi,
                                               «yarim ulangan» mijozni tuzatish; ≈12 s   (18)
                                               TIKLA_ESKI=1 bilan (eski tiklash yo'li) 6 ta XATO berishi kerak
python -X utf8 sinov\disk_sinov.py   <papka> [--qism nom]   disk band payt qotmaslik: yozuvlarni ko'chirish alohida oqimda, to'xtovsiz yozish-o'qish-ko'chirish,
                                               yopish va botni olib tashlash, Telethon sessiyasi; 5 qism birga, ≈12 s   (17)
                                               KOCHIR_ESKI=1 bilan (ko'chirish asosiy oqimda) 2 ta XATO berishi kerak
python -X utf8 sinov\kesh_sinov.py   <papka> [--qism nom]   fayllar keshi (hajm, tozalash, chegara), 600 dan uzun ro'yxat, statistika so'rovlari,
                                               oynadagi xatolar jurnali, ulanmagan bot holati (ko'rinmas Edge); 2 qism birga, ≈15 s   (23)
python -X utf8 sinov\javob_sinov.py  <papka> [--rasm papka] [--qism nom]   «Javobsiz» bo'limi va ogohlantirish, kuzatuv so'zlari, bot sozlamalari: baza, API
                                               va sahifa (ko'rinmas Edge); 3 qism birga, ≈20 s                          (60)
python -X utf8 sinov\tanla_sinov.py  <papka> [--rasm papka] [--qism nom]   bir nechta xabarni tanlash (uzatish, nusxa, o'chirish), suhbatni faylga
                                               saqlash, belgilar zaxirasi va tiklash (ko'rinmas Edge); 3 qism birga, ≈15 s   (52)
python -X utf8 sinov\sorov_sinov.py  <papka> [--rasm papka] [--qism nom]   so'rovnoma va viktorina: yuborish, ovozlarning kelishi, yangilash, yopish, API va
                                               sahifa (soxta Telegram, ko'rinmas Edge); 2 qism birga, ≈10 s             (42)
python -X utf8 sinov\stiker_sinov.py <papka> [--rasm papka] [--qism nom]   stiker to'plamlari: qo'shish, o'chirish, rasmlar keshi, yuborish, eskirgan fayl
                                               havolasi, API va sahifa (ko'rinmas Edge); 2 qism birga, ≈15 s            (42)
python -X utf8 sinov\dumaloq_sinov.py <papka> [--rasm papka] [--qism nom]  dumaloq video: ichki qism qoidalari, video fayldan va soxta kameradan yozish,
                                               yig'ilgan MP4 ning tuzilishi, kadrlar kechikkan holat, oyna yashirilishi, xatolar (ko'rinmas Edge);
                                               3 qism birga, ≈25 s                                                    (37)
python -X utf8 sinov\dizayn_sinov.py <papka> [--rasm papka] [--qism nom]   ko'rinish (2.8.0): vaqt matnga tegmasligi, guruhlash, rasm va stiker, tanlash belgisi,
                                               suzuvchi sana, topilgan so'z, ovoz pleyeri, ustki oynalar va Tab, xabarnoma, taqvim, o'ng tugma menyulari,
                                               ranglarning o'qilishi, tor oyna (ko'rinmas Edge); 5 qism birga, ≈25 s     (54)
python -X utf8 sinov\farq_sinov.py   <papka>   eski xabarlarni tez o'qish: uch bosqichi, uzilish va qayta ochish, FLOOD, eski usulga qaytish, disk band holat (soxta Telegram); ≈15 s   (22)
python -X utf8 sinov\tarix_sinov.py  <papka> [--rasm papka] [--qism nom]   tarix fayli: saqlash, buzilgan fayl, qo'shish, boshqa kompyuterda davom ettirish va
                                               oynachalari (ko'rinmas Edge); 3 qism birga, ≈20 s                        (53)
python -X utf8 sinov\yuklash_sinov.py <papka> [--rasm papka] [--qism nom]  yuklab olish: bo'laklar, uzilish, bekor qilish, nomlar, xavfli turlar, ro'yxati va
                                               fayl kartasi (ko'rinmas Edge); 2 qism birga, ≈20 s                       (49)
python -X utf8 sinov\profil_sinov.py <papka> [--rasm papka] [--qism nom]   profil oynasi: hisoblar, Telegram javobi, rasmlari, guruh, Esc tartibi (ko'rinmas Edge);
                                               2 qism birga, ≈10 s                                                    (42)
python -X utf8 sinov\skan_sinov.py   <papka> [--rasm papka]   o'qilish kartasi: hamma holati, jonli soni, to'xtatish, tanlov, tor oyna (ko'rinmas Edge); ≈30 s   (21)
python -X utf8 sinov\zip_sinov.py    <papka> [tayyor.zip]   zip nusxasi: tarkibi, ochib ishga tushirish             (10)
                                               (zip berilsa yig'ilmaydi — aynan o'sha fayl sinaladi, masalan Releases'dan olingani)
python -X utf8 sinov\qobiq_rasm.py   <papka> <rasmlar papkasi>              sun'iy ma'lumotda ilova sahifalarining rasmlari
python -X utf8 sinov\haqiqiy_olchov.py %USERPROFILE%\BotOyna <papka>        haqiqiy bazaning vaqtinchalik nusxasida tezlik (faqat sonlar)
```

`qobiq_sinov.py` bitta sinov bildirishnomasini ekranga chiqaradi («Bot oynasi sinovi») — bu kutilgan holat.

## Buyruq satri

```
"Bot oynasi.exe" [FAYL.bottarix] [--fon] [--data PAPKA] [--port 8930] [--dev]
python ilova.py [--port 8930] [--data PAPKA] [--oynasiz] [--qol] [--token-fayl FAYL]
```

- `--fon` — oynasiz, fonda ochiladi (avtostart shuni ishlatadi) · `--dev` — brauzer asboblari (F12) yoqiladi.
- `--token-fayl` — fayl ichidagi token bilan botni qo'shadi va chiqadi (tokenni oynaga yozmasdan qo'shish uchun; ilova yopiq turganda).
- `--sinov`, `--tur`, `--cdp N`, `--joy x,y,w,h` — faqat avtomatik sinov uchun.

## Fayllar

`ilova.py` — lokal server · `tg.py` — Telegram (Telethon) · `baza.py` — SQLite · `azolar.py` — ro'yxat qo'shish ·
`eksport.py` — suhbatni faylga saqlash, zaxira fayli · `farq.py` — eski xabarlarni tez o'qish · `yuklash.py` — faylni kompyuterga yuklash ·
`tarix.py` — tarix fayli · `profil.py` — profil oynasi ma'lumoti ·
`oyna.html`, `oyna.css`, `oyna.js` — ko'rinish · `qobiq\` — ilova oynasi manbasi (C#) va `O'QING.txt` · `yig.py` — yig'ish ·
`sinov\` — sinovlar · `Bot oynasi\` — tayyor ilova (`yig.py` natijasi).
