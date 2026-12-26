# Qadam — bitta taklif, bitta javob

## To‘y va marosimlar

**Taklif yaratish → To‘y va marosimlar → To‘y** bo‘limida kuyov va kelin
ismlari, sana (`KK.OO.YYYY`), vaqt (`SS:DD`) va manzil kiritiladi. Hafta kuni
sanadan aniqlanadi. Sender tayyor rasmni ko‘rib, har bir maydonni tahrirlashi
va dizaynni tanlashi mumkin. “Oltin hoshiyali” va “Oq gullar” shablonlari
mavjud; kiritilgan ma’lumotlar tanlangan rasmga joylashtiriladi.

Tasdiqlanganda barcha mehmonlarga yuboriladigan bitta havola yaratiladi. Havola
to‘y kuni oxirigacha (O‘zbekiston vaqti bilan) ishlaydi. Har bir mehmon Telegram
orqali sahifadagi rasmni ochsa, **Mening takliflarim** ichida bir kishi sifatida
sanalanadi; sender preview'i va takroriy ochishlar hisoblanmaydi. Boshqa joyga
yuborilgan rasm yoki screenshot ko‘rishlari hisoblanmaydi. Ruxsat sarflangandan
keyin ham sender o‘z takliflari va ko‘rishlar sonini ko‘ra oladi.

**Banket** tanlovi hozircha tayyorlanish holatida. Marosim takliflarida
ko‘ngilochar “Ha / Yo‘q” tugmalari mavjud emas.

Admin senderni tanlaydi. Sender ixtiyoriy rasm/video, ism va tavsif tayyorlaydi.
Receiver taklifni Telegram ichidagi sahifada ochadi. **Ha** → mushaklar →
**Tanlovingiz uchun rahmat!** → sahifa yopiladi. Bir martalik cheklov har bir
taklifga tegishli: shu odam keyin boshqa yangi havolani ham ochishi mumkin.
Oddiy `/start` sender bo‘lish uchun tasdiq taklif qiladi. Suhbat ochilmaydi.

## Bepul rejim (standart)

`FREE_MODE=true` bo‘lsa, istalgan foydalanuvchi telefon yubormasdan va admin
ruxsatisiz taklifnoma yaratadi. Uchta tur bor: **To‘y** (3 dizayn), **Tug‘ilgan kun** (2) va
**Sunnat to‘yi** (2). Oqim bir xil: **dizayn → bitta forma → ko‘rish → havola**.
Mehmonlar javob beradi, egasi **Mening takliflarim** bo‘limida ro‘yxatni ko‘radi va
ma’lumotni havolani almashtirmasdan tahrirlaydi. Spamga qarshi limit: 24 soatda
`FREE_DAILY_LIMIT` (10) ta tayyor taklif; adminga limit yo‘q.

Reklama havolasi: `https://t.me/BOT?start=s_insta` (`s_` dan keyin 1–32 lotin harfi,
raqam, `_` yoki `-`). **Admin → Hisobot** har manbadan nechta yangi odam kelgani va
nechtasi taklifnoma yaratganini ko‘rsatadi. `mehmon` — taklifnomani ochib, o‘ziniki
uchun tugmani bosganlar.

`FREE_MODE=false` quyida yozilgan admin ruxsati va havola limitini qaytaradi.
Saqlangan ruxsatlar bepul rejimda sarflanmaydi.

## Ishga tushirish

macOS: `sh start.command`. Windows: `start.bat`. Yoki `python3 run.py`.
Windows uchun `agent_bot_windows.zip`ni **Extract All** bilan chiqaring va
`agent_bot/start.bat`ni ikki marta bosing. Python 3.11–3.13 (64-bit) topilmasa,
launcher Python.org dan tekshirilgan Python 3.13.17 installerini yuklab, joriy
foydalanuvchi uchun o‘rnatadi. Birinchi ochishda BOT_TOKEN, ADMIN_PHONE va
Tailscale o‘rnatilgan, ulangan va Funnel uchun ruxsat berilgan bo‘lishi kerak.
To‘liq Windows yo‘riqnomasi: `WINDOWS_README.txt`.
Launcher kutubxonalar, Tailscale Funnel, web server va botni birga boshqaradi.
Har safar virtual muhitdagi kerakli modullar tekshiriladi; modul yetishmasa,
kutubxonalar qayta o‘rnatiladi (internet kerak).
Birinchi ishga tushirishda `.env` ichida `BOT_TOKEN`, `ADMIN_PHONE` kerak.
Haqiqiy tokenlarni chatga yubormang.

Tailscale HTTPS manzili avtomatik olinadi; `WEBAPP_URL`ni ko‘chirish kerak emas.
Terminal va kompyuter ishlab turishi kerak. Ctrl+C hammasini yopadi.
Bir token uchun faqat bitta bot jarayonini ishga tushiring. Lokal port band bo‘lsa
`.env`dagi WEBAPP_PORTni bo‘sh portga almashtiring; ushbu kompyuterda 8081 ishlatilmoqda.

Windows’da eski nusxada `No module named 'dotenv'` chiqsa, `start.bat` turgan
papkada CMD ochib bajaring:

```bat
.venv\Scripts\python.exe -m pip install --force-reinstall -r requirements.txt
start.bat
```

`launch.py` o‘rniga `start.bat` yoki `run.py` orqali ishga tushiring.

## Admin

`/start` → ilk marta o‘z kontaktini tasdiqlash → **O‘zim / Boshqa raqam**.
Avval tasdiqlangan admin yangi versiyada ham saqlanadi.

- **O‘zim**: taklif yaratishni boshlaydi yoki tugallanmagan qoralamani davom ettiradi.
- **Boshqa raqam**: xalqaro telefon raqamini kiriting, masalan `+998901234567`.
  Senderga oddiy bot havolasini yuboring. U `/start` bosib, **Raqamimni tasdiqlash**
  orqali aynan o‘z kontaktini ulashadi. Tasdiqlangan raqam admin tanlagan raqamga
  mos kelsa taklif tayyorlaydi. Avval raqamini tasdiqlagan foydalanuvchi tanlansa,
  bot unga yaratish bosqichini yuboradi.
- **Sender so‘rovlari**: kutilayotgan so‘rovlarni ko‘rsatadi. **Ruxsat berish**
  foydalanuvchi tanlagan 1, 10 yoki 30 ta havola uchun huquq beradi; **Rad etish** so‘rovni yopadi.
  Eski qaror tugmasini takror bosish qo‘shimcha ruxsat bermaydi.

## Sender bo‘lish so‘rovi

Oddiy `/start` → **Yuboruvchi bo‘lib ro‘yxatdan o‘tish** → o‘z telefon kontaktini
ulashish → 1, 10 yoki 30 ta tanlash → admin tasdig‘i → foydalanuvchiga xabar.
So‘ng `/start` bilan taklif yaratish boshlanadi. Admin raqam orqali tayinlagan bo‘lsa
**Admin raqamim orqali tanlagan** tugmasi ishlatiladi.

Admin tasdig‘i tanlangan miqdorda, raqam orqali tayinlash esa bitta ruxsat beradi.
Har bir tayyor havola yaratilganda bitta ruxsat sarflanadi. Qoralamani tahrirlash yoki `/cancel`
qilish ruxsatni sarflamaydi; eski kontaktni qayta yuborish uni yangilamaydi.
Adminning o‘zi yaratadigan takliflarga bu cheklov qo‘llanmaydi.

Telefonini tasdiqlagan foydalanuvchi `/taklif` orqali g‘oyasini matn qilib yuborishi
mumkin. Admin uni ko‘rib ma’qullasa, bitta qo‘shimcha havola ruxsati beriladi.

So‘rov, ruxsat va qoralama restartdan keyin ham saqlanadi. Xabar yuborishda
vaqtinchalik uzilish bo‘lsa navbatdan qayta yuboriladi. Tayyor havola xabari
yetib bormagan bo‘lsa `/start` aynan shu havolani qayta yetkazadi.

Telegram bot telefon raqamidan odamni qidirib topa olmaydi va botni ochmagan
odamga birinchi bo‘lib yozolmaydi. Shu sabab bir martalik kontakt tasdig‘i kerak.
Ro‘yxatdan o‘tish so‘rovida telefon raqami admin ko‘rishi uchun saqlanadi;
profilni taqqoslash uchun bot tokeni bilan HMAC ham saqlanadi.
Bot tokeni o‘zgarsa sender telefonini qayta tasdiqlash/tanlash kerak bo‘ladi.

## Sender

1. **Rasm / video**: rasm, MP4 video yoki Telegram video xabar yuboring (Mini App’da fon to‘liq ekranda, aylana emas). Video
   60 soniyagacha, fayl 20 MiB gacha. Media kerak bo‘lmasa **Rasm/videosiz davom etish**.
2. **Ism**: Telegram full name avtomatik chiqadi. **Shu ismni qoldirish** yoki
   o‘zingiz yangi ism/matn yozing (1–120 belgi).
3. **Tavsif**: taklif matnini yuboring (1–2000 belgi); keyin matnni yuqori, o‘rta yoki pastga joylashtiring yoki standart pastki joyni tanlang.
4. **Ko‘rib chiqish**: media va matn chatda chiqadi. **Ko‘rinishini ochish** receiver
   sahifasining aynan o‘zini ko‘rsatadi. **Dizaynni tanlash** orqali Sodda, Romantik,
   Quvnoq, Nafis, Tug‘ilgan kun, Neon yoki Yangi yil ko‘rinishini tanlang va preview orqali tekshiring. **Tahrirlash**
   bosqichlarni qayta ochadi.
5. **Tasdiqlash**: fun receiver uchun bitta bir martalik havola yaratadi. Adminning
   ikkinchi tasdig‘i yo‘q. Takror bosish yangi havola yaratmaydi.

`ENABLE_CEREMONY=true` bo‘lsa yangi qoralamada **Ko‘ngilochar** yoki **To‘y va marosimlar** tanlanadi; standart o‘chiq holatda fun oqimi darhol boshlanadi.
Marosim oqimida tur, sarlavha, sana, vaqt, manzil, ixtiyoriy xarita va dastur,
qo‘shimcha matn, ixtiyoriy media, matn joyi va Atlas, Nafis, Gold, Envelope yoki Ticket dizayni tanlanadi. Sana
Toshkent sanasiga nisbatan o‘tgan bo‘lmasligi kerak. Mini Appda marosim ma’lumotlari,
xarita va taqvim havolalari hamda bir martalik RSVP ko‘rinadi. Kelmaslik uchun
mehmonlar soni 0 saqlanadi; kelishda 1–10 tanlanadi. Shaxsiy havola bitta oluvchiga bog‘lanadi; ochiq havolani bir nechta mehmon ochishi mumkin.

Qoralama va bosqich SQLite bazasida saqlanadi. Uzilishdan keyin `/start` bilan
davom eting. `/cancel` tugallanmagan qoralamani bekor qiladi. Bu yordamchi buyruq
asosiy menyuga qo‘shilmagan.

## Receiver

Havola `https://t.me/BOT?start=i_TOKEN` ko‘rinishida. Birinchi receiver `/start`
bosganda fun yoki shaxsiy ceremony havolasi unga birikadi; ochiq ceremony havolasi ko‘p foydalanuvchiga ishlaydi. Bot faqat **Taklifni ochish** tugmasini yuboradi.
Telegram `/start` javobidan Mini Appni avtomatik ochishga ruxsat bermaydi:
foydalanuvchi bu tugmani bir marta bosadi.

Sahifada rasm/video butun ekran foni bo‘ladi; media bo‘lmasa dizayn gradienti ko‘rinadi. Uning ustida ism, tavsif va **Ha / Yo‘q** turadi.
Video ovozsiz o‘ynaydi; **Ovozni yoqish** bilan ovoz yoqiladi. Yo‘q tugmasi
sichqoncha/teginish/klaviaturadan qochadi, Ha esa kattalashadi. Beshinchi urinishdan
iboralar, har o‘ninchi urinishda vaqtinchalik 😡 va yigirmanchi urinishdan kuchliroq
reaksiya ko‘rinadi. Reduced motion sozlamasida titrash o‘chiriladi. Telegramning yopish tugmasi
mavjud; rad etishga majburlovchi server amali yo‘q.

**Ha** faqat server javobni saqlagach bayram animatsiyasini chiqaradi va 2.8 soniyadan
keyin Telegram.WebApp.close() chaqiriladi. Eski klient yopishni bajarmasa sahifada
yopish tugmasi chiqadi. Aloqa uzilsa xatolik ko‘rsatiladi va qayta urinish mumkin.
Senderga **“Taklifingiz qabul qilindi! Oluvchi ‘Ha’ni bosdi”** hamda **“Yo‘q”ni
bosishga urinishlar soni** yuboriladi (bosilmasa 0). Qochadigan tugmaning har bir
qochishi bitta urinish hisoblanadi. Hisob shu qurilma/browserda saqlanadi; preview
hisoblanmaydi. Takroriy “Ha” odatda ikkinchi xabar yaratmaydi. Telegram vaqtincha
ishlamasa xabar bazadagi navbatdan qayta yuboriladi; botni bloklagan senderga
yuborish to‘xtatiladi. Yangi imkoniyatdan oldin qabul qilingan takliflar uchun
eski bildirishnomalar yuborilmaydi.
Keyingi yangi havoladagi `/start i_TOKEN` yangi taklifni ochadi, foydalanuvchi
oldin botni ishlatgan bo‘lsa ham. Oddiy `/start` ruxsatli senderning qoralamasini
davom ettiradi yoki sender bo‘lish taklifini ko‘rsatadi. Eski qabul qilingan
havola qayta ishlamaydi. Oddiy receiver matnlariga javob berilmaydi.

Fun havolasi odatda 48 soat amal qiladi; ceremony muddati quyida berilgan. Egasi o‘z havolasini ishlatib yubormaydi.
Hali javob bermagan receiver eski taklif havolasini qayta ochsa, yangi HTTPS manzilli
tugma oladi. Eski xabardagi tugma eski manzilga bog‘langan.

## Tuzilma va xavfsizlik

- `main.py`: minimal Telegram oqimi; `config.py`: sozlamalar.
- `invitation_store.py`: atomik claim/accept, qoralamalar, rollar va q_* jadvallar.
- `react_src/`: receiver Mini App React komponentlari (media, tanlov, reaksiya va bayram holati).
- `web_minimal/`: React build natijasi; Python server shu tayyor, statik fayllarni uzatadi.
- `webapp.py`, `web_common.py`: receiver API va imzoli autentifikatsiya.
- `run.py`, `launch.py`: Tailscale Funnel HTTPS va jarayon boshqaruvi.
- `db.py`: umumiy SQLite yordamchilari va avvalgi sxemani saqlash.
- `legacy_bot.py`, `legacy_webapp.py`, `web/`: eski funksiyalar regressiya tekshiruvi va
  tiklash uchun arxiv. Amaldagi main.py bu menyu va marshrutlarni ishga tushirmaydi.

Eski bazadagi foydalanuvchilar va admin o‘chirilmaydi. Yangi versiya q_* jadvallarni
qo‘shadi. Eski relay sessiyalari va eski formatdagi rasm havolalari yangi oqimda
faollashtirilmaydi; ular bazada qoladi. Manbaning avvalgi nusxasi
`backups/source-before-minimal-20261103.zip` ichida.

API Telegram initData imzosi va 1 soatlik muddatni tekshiradi. Begona odam taklif
va mediani ololmaydi. Token/file_id browserga berilmaydi. Media server orqali
chegaralangan hajmda olinadi. Javob atomik/idempotent; hech qanday relay sessiya yo‘q.
`API_CONTRACT.md`da faol endpointlar keltirilgan.

## Testlar

```sh
npm install
npx playwright install chromium
npm run build
npm run test:ui
.venv/bin/python -m pytest -q
postman simulation run postman/simulations/telegram.sim.yaml --port 4629 --no-history
# Alohida terminal:
POSTMAN_TEST_URL=http://127.0.0.1:4629/telegram .venv/bin/python -m pytest -q
```

Yangi oqim `tests/test_minimal.py`da. HTTP testlar vaqtinchalik baza va soxta token
bilan ishlaydi; haqiqiy akkauntlarga xabar yubormaydi. UI sinovi Playwright o‘rnatilgan
muhitda `npm run test:ui`; `output/minimal/`da screenshotlar saqlanadi.
React frontendini tahrirlash uchun `react_src/`ni o‘zgartiring va `npm run build`ni
bajaring; natija avtomatik `web_minimal/`ga yoziladi. UI testida namunaviy ism/rasm
ishlatiladi, Telegram klienti simulyatsiya qilinadi.
Jonli Telegram, qurilmadagi yopilish va Tailscale Funnel alohida qabul sinovini talab qiladi.

ZIP uchun `python3 package.py`; tokenlar, baza va virtual muhit paketga kirmaydi.
Windows ZIP: `python3 package.py --windows`. Boshqa kompyuterda ayni bot tokeni
ishlayotgan bo‘lsa, Windows nusxasini ochishdan oldin uni to‘xtating.

Server `main` branchni har 5 daqiqada tekshiradi. Faqat aynan shu commit uchun
GitHub Actions `Verify` muvaffaqiyatli tugagach yangi Docker tasviri quriladi va
health tekshiriladi. Baza va `.env` checkoutdan tashqarida saqlanadi; har bir
deploy oldidan SQLite backup olinadi. Yangi konteyner tayyor bo‘lmasa avvalgi
konteyner qayta ishga tushadi. Baza avtomatik orqaga qaytarilmaydi; schema
migratsiyalari eski versiya bilan mos bo‘lishi kerak. GitHub API limiti yoki
tarmoq uzilishida keyingi tekshiruvda qayta uriniladi.
# agent_bot
# agent_bot

### Ceremony ochiq havolasi

Yangi ceremony uchun standart ochiq havola: bot rejim tanlashda havola egalariga manzil va vaqt ochiqligini ko‘rsatadi. Tasdiqlangandan keyin Telegram ulashish tugmasi mavjud. Shaxsiy rejim bitta oluvchiga biriktiriladi. `/guests` faqat senderning ceremony takliflari va sahifalangan RSVP ro‘yxatini ko‘rsatadi. Dastlabki 50 ta javobga alohida bildirishnoma yuboriladi; qolganlari ro‘yxatda ko‘rinadi.

`RSVP_MAX_RESPONSES` (standart `500`) va `RSVP_RATE_LIMIT_PER_MINUTE` (standart `30`) sozlanadi. Tezlik chegarasi jarayon xotirasida saqlanadi. Mavjud takliflar migratsiyada shaxsiy qoladi va avvalgi RSVP oluvchiga bog‘lanadi.

Ceremony dizaynlari: `atlas`, `nafis`, `gold`, `envelope`, `ticket`. Ilgari saqlangan `ceremony_elegant` qiymati `nafis`ga migratsiya qilinadi. Aktivlar lokal CSS, tizim serif shriftlari va mavjud rasm/video fonidan iborat; tashqi shrift yoki CDN ishlatilmaydi.

### Taklif turini tanlash

Ruxsatli sender `/check` buyrug‘i bilan taklif yaratishni boshlaydi; admin menyusida **Taklif turini tanlash** tugmasi ham mavjud. `ENABLE_CEREMONY=true` bo‘lsa fun yoki marosim turi tanlanadi; o‘chiq bo‘lsa fun oqimi ochiladi. Tugallanmagan qoralama saqlanadi va `/start` bilan davom ettiriladi.

### Release flag va dizayn qo‘shish

`ENABLE_CEREMONY=false` standart qiymat: yangi taklif fun oqimiga o‘tadi. `true` yangi ceremony yaratishni ko‘rsatadi; oldin yaratilgan ceremony havolalari va RSVP flagdan qat’i nazar ishlaydi. Lokal sozlama loyiha `.env` faylida; production deployer `/home/ubuntu/apps/agent_bot/.env` faylini Docker `--env-file` bilan o‘qiydi. Prod’da yoqish uchun operator shu faylda `ENABLE_CEREMONY=true` belgilaydi va keyingi Verified `main` deployida konteynerni yangidan yaratadi; `docker restart` env faylini qayta o‘qimaydi. Keyin health va test taklifni tekshiradi. Hech qachon tokenni hujjatga yozmang.

Yangi dizayn: `react_src/designs.json`ga yagona ID, tur, nom va behavior yozing; `react_src/style.css`da kontrastli CSS qo‘shing; fun effekt kerak bo‘lsa `react_src/main.jsx`dagi lokal effektga ulang (ceremony hazil effektlarisiz); registry, Playwright, kontrast va reduced-motion testlarini yangilang, `npm run build` bilan `web_minimal`ni qayta yarating. Deploy va bazani qaytarish: [ROLLBACK.md](ROLLBACK.md).

Ceremony havolasi Toshkent vaqti bilan marosim kuni tugaganidan keyin yana 24 soatgacha, nashrdan ko‘pi bilan 400 kungacha amal qiladi. Avvalgi havolalarning saqlangan muddati o‘zgarmaydi; avval javob bergan mehmon o‘z javobini keyin ham ko‘radi. Fun havolasining sozlangan TTL muddati o‘zgarmaydi. Media cache xotirada 16 MiB jami, 2 MiB har bir fayl va 15 daqiqa bilan cheklangan; katta videolar cache qilinmaydi. `MEDIA_DOWNLOAD_CONCURRENCY` (standart 4), `MEDIA_RATE_LIMIT_PER_MINUTE` (standart 120) sozlanadi; Range so‘rovi 206 qaytaradi.

### Uchrashuv yaratish

Taklif yaratish → Ko‘ngilochar → Kim uchun → Kimdan → Sana-vaqt → Oldindan ko‘rish → Tasdiqlash. Dizayn avtomatik tanlanadi. Oluvchi uchrashuv rejasini tasdiqlashi va kalendarga qo‘shishi mumkin.

Uchrashuvda “Yo‘q” tugmasi har urinishda sakkiz hazildan birini tasodifiy ko‘rsatadi; bir xil gap ketma-ket chiqmaydi. Sana-vaqt yakuniy tasdiqda saqlanadi. Bot 15 soniyada eslatmalar navbatini tekshiradi va uchrashuvdan bir soat oldin ikkala ishtirokchiga alohida Telegram xabari yuboradi. Bir soatdan kam vaqt qolgan yangi tasdiq uchun eslatma darhol navbatga tushadi. Restartdan keyin navbat davom etadi; vaqtinchalik xatolar qayta sinaladi, o‘tgan uchrashuvlar yuborilmaydi. Telegram xabarni qabul qilganidan keyin jarayon to‘xtasa, kamdan-kam takroriy yetkazish mumkin: Telegram sendMessage idempotency kaliti bermaydi.

Uchrashuv sahifasida foydalanuvchi bergan “SXYBIT — Love You” MP3 fon musiqasi takroriy ijro etiladi. Sevgi taklifi ochilganda musiqa o‘chiq turadi. MP3 “Musiqani yoqish” bosilganda yuklanadi. Ovoz asta ko‘tariladi, sahifa yashirilganda ijro pauzaga o‘tadi. Tanlovlarga mayin shishib-yoriladigan emoji stikerlar javob beradi; reduced-motion rejimida faqat sokin so‘nish ishlatiladi.


Ko‘ngilochar bo‘limida **Do‘stona** va **Sevgi** yo‘nalishlari bor. Sevgi avvalgi yurakli uchrashuv ko‘rinishini saqlaydi. Do‘stona ko‘k-oq ranglar, suhbat belgisi va do‘stona matnlar bilan ochiladi; qahva, kino/sayr yoki o‘yin rejalarini tanlash mumkin. Har ikki yo‘nalishda kun-vaqt, izoh, tasdiqlash va kalendarga saqlash ishlaydi. Eski uchrashuv havolalari Sevgi ko‘rinishida qoladi.

Do‘stona brauzer tekshiruvi: `node tests/ui_meeting.cjs --friendship`.


Do‘stona va Sevgi uchrashuvlarida «Yo‘q» tugmasi faqat bosilganda (sichqoncha, teginish yoki Enter/Space) tasodifiy yozuv va yangi joyga o‘tadi. Kutish yoki sichqonchani ustiga olib borish tugmani siljitmaydi va urinish sanog‘ini oshirmaydi.
