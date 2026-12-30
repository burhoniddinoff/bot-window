# Bot oynasi

Telegram botingizga kim yozganini, nima yozganini va qancha yozganini ko'rsatadigan Windows ilovasi. Chapda yozganlar,
o'ngda yozishma, pastda bot nomidan javob.

<img src="docs/rasm/suhbat.png" width="860" alt="Bot oynasi: chapda botga yozganlar ro'yxati, o'ngda tanlangan odam bilan yozishma, pastda javob yozish maydoni">

**Hozirgi versiya: 2.9.1** · [Yuklab olish](https://github.com/burhoniddinoff/bot-window/releases/latest) · [English](README.md) · [Texnik hujjat](docs/TEXNIK.md)

<img src="docs/rasm/qidiruv.gif" width="760" alt="Jonli ko'rinish: qidiruvga so'z yoziladi, topilgan xabar bosiladi va yozishmaning o'sha joyi ochiladi">

*Rasmlardagi ismlar va xabarlar namunaviy.*

## Mundarija

1. [O'rnatish](#1-ornatish)
2. [Yozishmalar](#2-yozishmalar)
3. [Tahrirlash va tayyor javoblar](#3-tahrirlash-va-tayyor-javoblar)
4. [Rasm va fayl yuborish](#4-rasm-va-fayl-yuborish)
5. [Ovozli xabar va uzatish](#5-ovozli-xabar-va-uzatish)
6. [So'rovnoma, stiker va dumaloq video](#6-sorovnoma-stiker-va-dumaloq-video)
7. [Rasm va fayllar, yuklab olish](#7-rasm-va-fayllar-yuklab-olish)
8. [O'qilmaganlar, qadash, jildlar](#8-oqilmaganlar-qadash-jildlar)
9. [Javobsiz suhbatlar va kuzatuv so'zlari](#9-javobsiz-suhbatlar-va-kuzatuv-sozlari)
10. [Bir nechta xabar, faylga saqlash, zaxira](#10-bir-nechta-xabar-faylga-saqlash-zaxira)
11. [Qidiruv](#11-qidiruv)
12. [Klaviatura tugmalari](#12-klaviatura-tugmalari)
13. [Statistika](#13-statistika)
14. [Bildirishnoma va fon](#14-bildirishnoma-va-fon)
15. [Eski xabarlar va tarix fayli](#15-eski-xabarlar-va-tarix-fayli)
16. [Odamning profili](#16-odamning-profili)
17. [Nimani qila olmaydi](#17-nimani-qila-olmaydi)
18. [Ma'lumot qayerda turadi](#18-malumot-qayerda-turadi)

---

## 1. O'rnatish

1. [Releases](https://github.com/burhoniddinoff/bot-window/releases/latest) sahifasidan zipni yuklab oling. Ochishdan oldin ustida o'ng tugma → «Свойства» →
   «Разблокировать» → OK: ilova imzolanmagan, Windows shuning uchun ogohlantiradi.
2. [my.telegram.org](https://my.telegram.org) → «API development tools» dan o'zingizning `api_id` va `api_hash` ni oling, `api.txt`
   fayliga yozib `kod\` papkasiga qo'ying:

   ```
   api_id: 1234567
   api_hash: 0123456789abcdef0123456789abcdef
   ```

3. `Bot oynasi.exe` ni oching va bot tokenini kiriting: @BotFather → /mybots → bot → API Token.

Python o'rnatish shart emas, u ilovaning ichida. Kerak bo'ladigani: Windows 10 yoki 11.

Yana bot qo'shish, botni olib tashlash va sozlamalar chap tepadagi `⋯` tugmasida.

## 2. Yozishmalar

- Shaxsiy yozishmalar va oddiy guruhlar: matn, rasm, video, ovozli xabar, fayl, kontakt, joylashuv, tugmalar.
- Rasm va video bosilsa katta ochiladi: `←` `→` keyingisi, `Esc` yopadi.
- Ro'yxat tartibi (qidiruv yonidagi tugma): oxirgi yozganlar, yangi kelganlar, eng eskilari yoki ko'p yozganlar.
- `⋯` → «Ro'yxatni yuklash (Excel)» hamma yozganlarni Excel ochadigan faylga saqlaydi.
- Xabar ustida o'ng tugma: javob berish, tahrirlash, uzatish, matnidan yoki rasmidan nusxa olish, faylni saqlash, o'chirish. Havola ustida
  uni ochish va undan nusxa olish, yozish maydonida esa kesib olish, nusxa olish, qo'yish va bezak chiqadi.
- Yozib tugatilmagan javob qoralama bo'lib saqlanadi, ro'yxatda qizil «Qoralama» yozuvi bilan ko'rinadi.
- Matnni bezash: so'zni belgilab olib `Ctrl + B` (qalin), `Ctrl + I` (qiya), `Ctrl + K` (havola) bosiladi. Kod, iqtibos va
  yashirin matn ham bor. Odamga Telegram'da xuddi shu ko'rinishda boradi.
- Yozishma surilganda tepada o'sha joyning sanasi ko'rinib turadi. Sana bosilsa taqvim ochiladi va yozishmaning tanlangan kuniga
  o'tiladi. Taqvim sarlavhasi bosilsa oy tanlanadi.
- Yorug' va qorong'i mavzu.

<img src="docs/rasm/bezak.png" width="640" alt="Yozish maydoni: narx qalin, «bugun» qiya, chegirma kodi va havola alohida ko'rinishda">

<img src="docs/rasm/qorongi.png" width="860" alt="Qorong'i mavzu: o'sha yozishma oynasi to'q fonda">

## 3. Tahrirlash va tayyor javoblar

<img src="docs/rasm/tahrir.png" width="640" alt="Yuborilgan xabarni tahrirlash: tepada asl matni, yozish maydonida yangisi, yonida Saqlash tugmasi">

- **Tahrirlash**: xabar ustida o'ng tugma → «Tahrirlash» yoki bo'sh maydonda `↑` (o'zingiz yozgan oxirgi xabar).
  `Enter` saqlaydi, `Esc` bekor qiladi. Xabar odamning chatida ham o'zgaradi.
- Botning o'zi yuborgan xabarni ham tahrirlasa bo'ladi: ostidagi tugmalari va bezagi saqlanadi. Rasm yoki faylda izohi o'zgaradi.
- Pastki klaviatura bilan yuborilgan xabarni Telegram tahrirlatmaydi, ilova buni darrov aytadi.
- **O'chirish**: xabar odamning chatidan ham o'chadi, shu ilovada esa «o'chirilgan» belgisi bilan qoladi. Telegram botlarga faqat
  oxirgi 48 soatda yuborilganini o'chirtiradi.

**Tayyor javoblar.** Tez-tez yoziladigan gapni bir marta saqlab qo'yasiz, keyin xabar boshida `/` yozib yoki chaqmoq tugmasidan tanlaysiz.

<img src="docs/rasm/tayyor.png" width="640" alt="Xabar boshida / yozilganda chiqadigan ro'yxat: Salomlashish, Yetkazib berish, Narxlar, To'lov, Ish vaqti">

- Tanlangani maydonga qo'yiladi: xohlasangiz o'zgartirasiz, yuborishni o'zingiz bosasiz.
- Matnda `{ism}` yozilsa, o'rniga suhbatdoshning ismi tushadi.
- Yozishmadagi xabarni ham saqlasa bo'ladi: ustida o'ng tugma → «Tayyor javob qilib saqlash».
- Har botning tayyor javoblari alohida, faqat shu kompyuterda turadi.

## 4. Rasm va fayl yuborish

<img src="docs/rasm/yuborish.png" width="640" alt="Fayl yuborish oynachasi: uchta rasm, narxlar ro'yxati fayli, izoh maydoni va Yuborish tugmasi">

- Uch xil yo'l bor: yozish maydoni yonidagi qisqich tugmasi, **Ctrl + V** (skrinshot yoki nusxalangan rasm) yoki
  faylni oynaga sudrab tashlash.
- Avval ko'rib chiqiladi: ortiqchasini olib tashlash, yana qo'shish, izoh yozish mumkin. «Yuborish» bosilmaguncha hech narsa ketmaydi.
- Bir yo'la 30 tagacha fayl, har biri 2 GB gacha. Bir nechta rasm albom bo'lib boradi.
- Rasm Telegram'dagidek siqiladi. Asl holicha kerak bo'lsa, «Fayl qilib yuborish» ni belgilang.
- Necha foizi ketgani ko'rinib turadi va yarim yo'lda bekor qilsa bo'ladi. Aloqa uzilsa, ilova o'zi davom ettiradi.

## 5. Ovozli xabar va uzatish

<img src="docs/rasm/ovoz.png" width="640" alt="Ovozli xabar yozilyapti: vaqti, ovoz balandligi, To'xtatish va Yuborish tugmalari">

- **Ovozli xabar**: «Yuborish» yonidagi mikrofon tugmasi yoki `Ctrl + D`. «To'xtatish» bosilsa avval tinglab ko'rasiz,
  «Yuborish» bosilsa darrov ketadi. Odamga oddiy ovozli xabar bo'lib boradi.
- Boshqa suhbatga o'tilsa yoki oyna yopilsa yozish to'xtaydi, yozilgani esa o'sha suhbatda saqlanib turadi.
- Mikrofon faqat shu tugma bosilganda ochiladi. Bitta xabar 30 daqiqagacha.
- **Tinglash**: kelgan ovoz istalgan joyiga suriladi (`←` `→` 5 soniyadan), tezligi 1,5 yoki 2 barobar qilinadi va eslab qolinadi.
  Yangi ovoz boshlansa, oldingisi o'zi to'xtaydi.

<img src="docs/rasm/uzatish.png" width="640" alt="Xabarni uzatish: yozish maydoni tepasida uzatiladigan xabar, Ismini yashirish belgisi va Uzatish tugmasi">

- **Uzatish**: xabar ustida o'ng tugma → «Uzatish…», keyin kimga ekani tanlanadi. Xabar yozish maydoni tepasida kutib turadi,
  «Uzatish» bosilgandagina ketadi. Qo'shimcha gap yozilsa, u uzatilgan xabardan oldin boradi.
- «Ismini yashirish» belgilansa, xabar kimdan olingani ko'rinmaydi: botning o'zi yozgandek boradi.

## 6. So'rovnoma, stiker va dumaloq video

<img src="docs/rasm/sorov.png" width="640" alt="Yozishmada so'rovnoma (variantlar yonida ovozlar foizi va soni), stiker va dumaloq video; pastda yozish maydoni, yonida «+» tugmasi">

Yozish maydoni yonidagi «+» tugmasi: matn va fayldan boshqa turdagi xabarlar shu yerda.

- **So'rovnoma**: savol va 2 tadan 12 tagacha variant. «Anonim ovoz berish», «Bir nechta javob tanlash mumkin» va «Viktorina»
  (bitta to'g'ri javob, xohlasangiz izohi bilan) belgilanadi. Ovozlar yozishmaning o'zida foizi bilan ko'rinadi. Xabar ustida o'ng tugma: «Natijani yangilash» va «So'rovnomani yopish».
- Ilova yopiq turgan paytda berilgan ovozlar o'zi kelmaydi: «Natijani yangilash» bosilganda ko'rinadi.
- **Stiker**: botlarning tayyor stikerlari bo'lmaydi, shuning uchun to'plam bir marta qo'shiladi: Telegram'da to'plamni ochib,
  «Ulashish» havolasini (`t.me/addstickers/…`) oynachaga qo'ying. Suhbatga kelgan stiker ustida o'ng tugma → «Stiker to'plamini qo'shish»
  ham shuni qiladi. Stiker bir bosishda tanlanadi, «Yuborish» yoki ikki marta bosish bilan ketadi. 30 tagacha to'plam saqlanadi.
- Jonli va video stikerlar ilovada qimirlamaydi (rasmi ko'rinadi), odamga esa o'z holicha boradi.
- **Dumaloq video** (Telegram'dagi «video xabar»): video fayl tanlang yoki «Kameradan yozish» ni bosing. Video markazidan kvadrat qilib
  kesiladi, eng uzuni 1 daqiqa. Fayl haqiqiy vaqtda tayyorlanadi: 30 soniyali video 30 soniyada tayyor bo'ladi; «To'xtatish» bosilsa
  shu yergacha bo'lgan qismi olinadi. Tayyor videoni doirani bosib ko'rasiz, keyin «Yuborish».
- Kamera va mikrofon faqat «Kameradan yozish» bosilganda ochiladi, oynacha yopilganda bo'shaydi. Ilova oynasi yopilsa yoki yig'ilsa
  kamera ham yopiladi: yozilayotgan video shu yerda tugaydi, yozilgani esa oynachada tayyor bo'lib turadi.

## 7. Rasm va fayllar, yuklab olish

<img src="docs/rasm/media.png" width="860" alt="Yozishmaning o'ng tomonida shu suhbatdagi rasmlar oyma-oy, tepasida Rasm, Fayl, Ovoz va Havola bo'limlari soni bilan">

- Suhbat tepasidagi rasm belgisi yoki `Ctrl + G`: shu odam bilan yozishmadagi hamma rasm va video, fayl, ovoz va havolalar
  oyma-oy, soni bilan.
- Rasm bosilsa katta ochiladi, `←` `→` bilan eng eskisigacha yuriladi.
- O'ng tugma: «Suhbatda ko'rsatish» (yozishmaning o'sha joyi ochiladi), uzatish, nusxa olish, saqlash.

<img src="docs/rasm/yuklash.png" width="860" alt="Yozishmadagi faylda yuklab olish foizi va tezligi; chap tepada «Yuklanmalar» oynachasi: bitta fayl yuklanyapti, biri navbatda, ikkitasi tayyor">

- **Yuklab olish**: fayl bosilganda uning o'zida foizi, qancha yuklangani va tezligi ko'rinadi, `✕` bilan to'xtatiladi.
  Fayl «Yuklanmalar\Bot oynasi» papkasiga o'z nomi bilan tushadi. Tugagach «Ochish» va «Papkada ko'rsatish» chiqadi.
- Chap tepadagi pastga strelka belgisi yoki `Ctrl + J`: hamma yuklanayotgan va yuklangan fayllar bir joyda.

## 8. O'qilmaganlar, qadash, jildlar

<img src="docs/rasm/menyu.png" width="560" alt="Suhbat ustida o'ng tugma bosilganda chiqadigan menyu: o'qilgan deb belgilash, qadash, arxivlash, ovozsiz qilish, jildga qo'shish, tanlash, izoh yozish">

- Ism yonidagi son: siz hali ko'rmagan xabarlar. Suhbat ochilib, xabar ekranda ko'ringach yo'qoladi.
- Suhbat ustida **o'ng tugma**: qadash, arxivlash, ovozsiz qilish (1 soatdan doimiygacha), jildga qo'shish,
  o'qilmagan deb belgilash, izoh yozish, @username yoki ID dan nusxa.
- Bir nechta suhbat birdaniga: **Ctrl** bosib turib tanlang, keyin pastdagi «Amallar».
- Ro'yxat tepasidagi bo'limlar: Hammasi, O'qilmagan, Javobsiz, Kuzatuv, o'z jildlaringiz va Arxiv. Bo'lim ustida o'ng tugma:
  «Hammasini o'qilgan qilish».
- Arxivdagi odam yana yozsa, suhbat ro'yxatga qaytadi (ovozsiz bo'lsa arxivda qoladi).

Bu belgilar faqat shu ilovada saqlanadi: Telegram'ga ham, suhbatdoshga ham hech narsa yuborilmaydi.

## 9. Javobsiz suhbatlar va kuzatuv so'zlari

<img src="docs/rasm/javobsiz.png" width="860" alt="«Javobsiz» bo'limi: bot javob bermagan olti suhbat, ikkitasida kuzatuv so'zi belgisi; o'ngda tanlangan odam bilan yozishma">

- **Javobsiz**: odam yozgan-u, bot bir daqiqa ichida javob bermagan suhbatlar ro'yxat tepasidagi «Javobsiz» bo'limida yig'iladi.
  Bot yoki siz javob yozsangiz, suhbat bo'limdan o'zi chiqadi.
- Javob kutilmaydigan suhbat: ustida o'ng tugma → «Javob kerak emas». Odam yana yozsa-yu, bot javob bermasa, suhbat bo'limga qaytadi.
- Sozlamalarda «Bot javob bermasa ogohlantirish»: suhbat tanlangan muddat (2 daqiqadan 1 soatgacha) javobsiz qolsa, bildirishnoma chiqadi.
  Bot ishlamay qolganini shundan bilasiz.
- «Bot javob bergan suhbatlar o'qilgan hisoblansin» yoqilsa, «O'qilmagan» da faqat bot javobsiz qoldirgan xabarlar qoladi.
- **Kuzatuv so'zlari**: sozlamalarda so'z yoki iboralar kiritiladi, masalan «to'lov», «admin», «pul qaytar». Odam yozgan xabarda
  shulardan biri uchrasa, suhbat «Kuzatuv» bo'limiga tushadi va bildirishnoma chiqadi. Qator bosilsa, yozishma o'sha xabardan ochiladi.
- 30 tagacha so'z, katta-kichik harf farq qilmaydi. So'z xabardagi so'zning boshidan qidiriladi: «admin» yozilsa «adminga» ham topiladi.

## 10. Bir nechta xabar, faylga saqlash, zaxira

<img src="docs/rasm/tanlash.png" width="640" alt="Uchta xabar tanlangan: suhbat tepasida «3 ta xabar tanlandi» yozuvi, Uzatish, Nusxa va O'chirish tugmalari">

- **Bir nechta xabarni tanlash**: xabarni `Ctrl` bosib turib bosing (yoki o'ng tugma → «Tanlash»), qolganlarini oddiy bosing.
  `Shift` bilan bosilsa oradagi hammasi tanlanadi. Tanlangani bo'yalib, yonida belgi chiqadi. Suhbat tepasida «Uzatish», «Nusxa» va «O'chirish» chiqadi, `Esc` tanlovni bekor qiladi.
- Bir yo'la 100 tagacha xabar uzatiladi. O'chirish faqat bot o'zi yuborgan va 48 soatdan oshmagan xabarlarga ishlaydi:
  tanlanganlardan nechta xabar o'chishi oldindan aytiladi.
- **Suhbatni faylga saqlash**: suhbat tepasidagi `⋯` → «Faylga saqlash…». Sahifa (HTML) brauzerda yozishma ko'rinishida ochiladi,
  oddiy matn (TXT) bloknotda. Fayl «Yuklanmalar» papkasiga tushadi. Rasm va fayllarning o'zi kirmaydi, o'rnida nomi yoziladi.
- **Belgilar zaxirasi** (sozlamalarda): qadalgan, arxivlangan va ovozsiz suhbatlar, izohlar, jildlar, tayyor javoblar va kuzatuv so'zlari
  bitta faylga yoziladi. «Fayldan tiklash» hech narsani o'chirmaydi: fayldagi belgilar hozirgilariga qo'shiladi. Boshqa kompyuterga
  ko'chganda ham shu fayl bilan tiklanadi: suhbati hali o'qib olinmagan odamning belgisi suhbat paydo bo'lganda o'zi qo'yiladi.
- Zaxirani Telegram'da saqlash: o'zingiz bilan yozishmani ochib, «Ochiq suhbatga yuborish» ni bosing. Fayl odatdagi yuborish
  oynachasiga tushadi, «Yuborish» ni o'zingiz bosasiz.

## 11. Qidiruv

- **Ctrl + K**: hamma joyda. Ism, @username, ID, izoh va xabar matni bo'yicha. Topilgan xabar bosilsa,
  yozishmaning aynan o'sha joyi ochiladi va topilgan so'z sariq bilan ajralib turadi. Telefon raqami bo'yicha faqat botga kontaktini yuborgan odam topiladi.
- **Ctrl + F**: ochiq turgan suhbat ichida. `Enter` eskirog'iga, `Shift + Enter` yangirog'iga o'tadi.

## 12. Klaviatura tugmalari

Telegram'ning kompyuterdagi ilovasida ishlaydigan tugmalar shu yerda ham ishlaydi, klaviatura ruschada tursa ham.
To'liq ro'yxat ilovaning o'zida: **F1**.

| Tugma | Nima qiladi |
|---|---|
| `Esc` | Ochiq narsani bittalab yopadi: menyu, oynacha, qidiruv, javob berish, suhbat |
| `Alt + ↓`, `Alt + ↑` | Keyingi va oldingi suhbat (`Ctrl + Tab` ham shunday) |
| `Ctrl + 1` … `Ctrl + 8` | Bo'lim yoki jildga o'tish, `Ctrl + 9` arxiv |
| `↑` (maydon bo'sh bo'lsa) | O'zingiz yozgan oxirgi xabarni tahrirlash |
| `/` (xabar boshida) | Tayyor javoblar ro'yxati |
| `Ctrl + ↑`, `Ctrl + ↓` | Oldingi yoki keyingi xabarga javob berish |
| `Ctrl + R` | Suhbatni o'qilgan deb belgilash |
| `Ctrl + O` | Rasm, video yoki fayl tanlash |
| `Ctrl + D` | Ovozli xabar yozish, yana bosilsa to'xtatish |
| `Ctrl + G` | Suhbatdagi rasm, fayl, ovoz va havolalar |
| `Ctrl + J` | Yuklab olinayotgan va olingan fayllar |
| `Ctrl + P` | Suhbatdoshning profili |
| `Ctrl` bosib turib xabarni bosish | Bir nechta xabarni tanlash (`Shift`: oradagilari ham). `Ctrl + C` nusxa oladi, `Delete` o'chiradi |
| `Ctrl + W`, `Ctrl + M` | Oynani yopish (ilova fonda qoladi), kichraytirish |

<img src="docs/rasm/tugmalar.png" width="760" alt="F1 bosilganda chiqadigan ro'yxat: suhbatlar, qidirish, xabar yozish, matnni bezash, rasm va oyna tugmalari">

## 13. Statistika

<img src="docs/rasm/statistika.png" width="860" alt="Statistika sahifasi: yangi odamlar, yozgan odamlar, kelgan xabarlar va bot javoblari, pastda kunma-kun grafik">

- Yangi odamlar, yozganlar, kelgan xabarlar va bot javoblari. Har biri oldingi davr bilan solishtiriladi.
- Kunma-kun grafik, kun soatlari, eng ko'p yozganlar, Telegram tili.
- Davr: 7, 30, 90 kun yoki hammasi. Har grafikni jadval qilib ham ko'rish mumkin.

<img src="docs/rasm/statistika_past.png" width="860" alt="Statistikaning davomi: kun soatlari, eng ko'p yozganlar va Telegram tili bo'yicha taqsimot">

## 14. Bildirishnoma va fon

- `X` bosilganda ilova yopilmaydi: soat yonidagi belgiga tushib, yangi xabarlarni yozib boradi.
  Butunlay yopish: belgi ustida o'ng tugma → «Chiqish».
- Bildirishnoma har bot uchun alohida: o'chiq, faqat yangi odam yozganda yoki har xabarda. Ovozsiz suhbatdan chiqmaydi.
- Kuzatuv so'zi uchraganda va bot javob bermay qolganda chiqadigan ogohlantirish alohida yoqiladi: bildirishnomalar o'chiq bo'lsa ham chiqadi.
- O'qilmagan suhbatlar soni oyna sarlavhasida ham turadi: `Bot oynasi (3)`.
- Kompyuter yoqilganda o'zi ochilishi mumkin (sozlamalarda).
- Internet bo'lmagan paytda ochilsa ham bot ulanmay qolib ketmaydi: ilova o'zi qayta urinib turadi (5 soniyadan 1 daqiqagacha oraliq bilan).

## 15. Eski xabarlar va tarix fayli

<img src="docs/rasm/oqilish.png" width="363" alt="Ro'yxat tepasidagi karta: eski xabarlar o'qilmoqda, 62 foiz, 85 000 tadan 52 700 tasi, 5 daqiqa qoldi, hozir 14-mart">

Yangi xabarlar darrov ko'rinadi. Eskilarini ilova bir marta o'qib chiqadi va shu kompyuterga saqlaydi: ro'yxat tepasidagi
kartada foizi, nechtadan nechtasi o'qilgani, qancha vaqt qolgani va hozir qaysi kun o'qilayotgani ko'rinib turadi.
Shu paytda ham yozishmalarni ochib, javob yozaverasiz. Istalgan payt to'xtatib, keyin davom ettirsa bo'ladi.

- Tezligi sekundiga taxminan 100 ta xabar (2.9 dan oldin 2 ta edi). Botning o'zi ishlatadigan cheklovga tegilmaydi,
  shuning uchun bot sekinlashmaydi.
- Juda eskilarini (odatda ikki yildan oshganini) Telegram bu yo'l bilan bermaydi. Ular avvalgidek sekin o'qiladi: sekundiga 2 ta.
- Katta botda o'zi faqat oxirgi 20 000 ta xabar o'qiladi. Undan eskisi kartadagi «O'qish…» tugmasi bilan: qancha o'qish va
  taxminan qancha vaqt ketishi oldindan ko'rinadi.
- Kompyuter diski band payt (masalan, katta fayl ko'chirilyapti) o'qish biroz kutib turadi, kartada shunday yoziladi. Ilova qotmaydi.

**Boshqa kompyuterda qaytadan o'qimaslik uchun tarix fayli:**

<img src="docs/rasm/tarix.png" width="600" alt="Tarixni faylga saqlash oynachasi: bot, undagi xabar va odamlar soni, profil rasmlari va fayllarni qo'shish belgilari, faylning taxminiy hajmi">

1. O'qib bo'lingan kompyuterda: chap tepadagi `⋯` → «Tarixni faylga saqlash…». Bitta bot yoki hammasi birga saqlanadi.
2. Faylni (`.bottarix`) fleshka yoki Telegram orqali olib o'ting.
3. Ikkinchi kompyuterda faylni bosing (Telegram'da yoki papkada): Bot oynasi o'zi ochilib, ichidagi botlarni ko'rsatadi,
   «Yozishmalarni qo'shish» ni bosasiz. Buning uchun ilova u yerda kamida bir marta ochilgan bo'lsin. Boshqa yo'li: `⋯` →
   «Tarix faylini ochish…» (yangi ilovada kirish oynasining pastida) yoki faylni oynaga tashlash.
4. Bot tokenini bir marta kiriting. Ilova faqat fayl saqlangandan keyin yozilganlarni o'qiydi.

<img src="docs/rasm/tarix_ochish.png" width="600" alt="Tarix fayli bosilganda chiqadigan oynacha: fayl nomi, ichidagi ikki bot, har birining xabar va odamlar soni; biri bu kompyuterda bor, ikkinchisi yangi bot bo'lib qo'shiladi; pastda Yozishmalarni qo'shish tugmasi">

Faylda yozishmalar, odamlar, profil rasmlari, belgilar, izohlar va tayyor javoblar bor. Token va kirish kaliti faylga kirmaydi.
Ichida yozishmalar borligi uchun uni begonaga bermang. Fayl ochilganda bor ma'lumotga qo'shiladi, hech narsa o'chmaydi.
Telegram bunday faylni birinchi marta ochishdan oldin so'raydi: qayta so'ramasligini belgilab qo'ysa bo'ladi.

## 16. Odamning profili

<img src="docs/rasm/profil.png" width="760" alt="Odamning profili: tepasida rasmi, ismi, Yozish, Ovozsiz, Qadash va Telegram tugmalari, ma'lumotlari; pastida nechta xabar yozgani, haftalar bo'yicha faolligi, rasm va fayllar soni">

Ro'yxatda odamning rasmi, suhbat tepasida rasmi yoki ismi, guruhda esa yozganning ismi bosilsa profili ochiladi (`Ctrl + P`):

- rasmi (bosilsa kattalashadi, bir nechta bo'lsa hammasi), ismi, @username, ID va telefoni: bosilsa nusxa olinadi;
- o'zi haqida yozgani, tug'ilgan kuni va kanali, agar Telegram botga ko'rsatsa;
- nechta xabar yozgani, birinchi va oxirgi xabari, qachon faol bo'lgani grafikda;
- shu suhbatdagi rasm, fayl, ovoz va havolalar, umumiy guruhlar, izoh va jildlar.

## 17. Nimani qila olmaydi

- Faqat tokeni sizda bor bot ishlaydi, begona botning yozishmalarini ko'rib bo'lmaydi.
- Superguruh va kanallar ko'rsatilmaydi.
- Bot odamga birinchi bo'lib yoza olmaydi. Botni bloklagan odamga xabar yetmaydi.
- Suhbatdosh onlaynmi, yozyaptimi, bot javobini o'qidimi: Telegram buni botlarga aytmaydi.
- So'rovnomada kim qaysi javobni tanlagani ko'rsatilmaydi, faqat sonlar. Stikerlar ilovada qimirlamaydi.
- Statistika faqat ilova o'qib olgan xabarlar bo'yicha hisoblanadi.

## 18. Ma'lumot qayerda turadi

Hammasi shu kompyuterda: `%USERPROFILE%\BotOyna`. Token saqlanmaydi, ichki server faqat ilova oynasiga javob beradi.
Ochib ko'rilgan rasm, video va fayllar ham shu yerda saqlanadi: qancha joy olgani sozlamalarda ko'rinadi, «Tozalash» bilan bo'shatiladi,
2 GB dan oshsa eng avval ochilganlari o'zi o'chadi (ular Telegram'da turadi va ochilganda qayta yuklanadi).
Qadash, jild, izoh va tayyor javoblar ham shu papkada: nusxasini sozlamalardagi «Belgilar zaxirasi» bilan faylga olib qo'ysa bo'ladi.
Botning o'zi va sozlamalari o'zgarmaydi, xabarlaridan esa faqat siz tahrirlagan yoki o'chirgani. Boshqa kompyuterga yozishmalar tarix fayli bilan ko'chiriladi (15-bo'lim), token esa u yerda alohida kiritiladi: `.session` faylini ko'chirmang.

## Litsenziya

[MIT](LICENSE). Ilova ichidagi kutubxonalar o'z litsenziyasida qoladi: ular ilovaning `litsenziyalar` papkasida. Bu mustaqil
loyiha, Telegram kompaniyasiga aloqasi yo'q.
