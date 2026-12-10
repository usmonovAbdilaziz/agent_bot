# Birlashtirilgan versiya — 2026-11-19

Joriy branch: `feat/m8-navigation`.

Bir versiyaga jamlangan imkoniyatlar:

- Telegram menyulari, taklif yaratish, ruxsatlar va yuborilgan takliflar ro‘yxati.
- To‘y/marosim shakllari, tasvirlar, umumiy mehmon havolasi va ko‘rish sanog‘i.
- Sevgi syurprizi: kod, maktub, musiqa havolasi va gullar.
- Uchrashuvning olti bosqichi, oy kalendari, soat-daqiqa, reja va izoh.
- Yakuniy tasdiqlashda o‘zgarmas javob va yuboruvchiga qayta urinishli xabar.
- Telefon kalendariga qo‘shish uchun himoyalangan `.ics` yuklash.
- Katta «Ha» va uning chegarasi atrofida tasodifiy ko‘chadigan «Yo‘q».
- Harakatni kamaytirish rejimi va versiyali JavaScript/CSS manzillari.
- Barcha yangi modullar, shriftlar va tasvirlarning tarqatish paketiga kiritilishi.

Tekshiruvlar:

- Python asosiy to‘plami: 144 passed; 8 Postman testi alohida bajariladi.
- Postman orqali Telegram modeli: 8 passed.
- ZIP alohida papkada mustaqil ochilishi va modullar/aktivlar: 1 passed.
- Jami: 153 ta test muvaffaqiyatli bajarildi.
- To‘rtta brauzer to‘plami: minimal, Uchrashuv, Sevgi syurprizi, to‘y — PASS.
- 280, 390 va 1280px ekranlar, sichqoncha, teginish va klaviatura tekshirildi.
- Haqiqiy №6 Uchrashuv javobi: 22.11.2026 20:15 UTC+5, qahva rejasi va
  o‘zbekcha izoh saqlandi; yuboruvchiga to‘liq kelganini foydalanuvchi tasdiqladi.
- Haqiqiy №6 `.ics` brauzerda yuklandi; vaqt, reja va izoh mosligi tekshirildi.
- Docker daemon ishlamayotgani sabab konteyner tasviri yig‘ilmadi;
  kerakli modullar va aktivlar `.dockerignore` ro‘yxatiga qo‘shildi.

Asosiy `.env` va asosiy baza avvalgi SHA256 qiymatlari bilan bir xil.
Haqiqiy ishchi o‘zgartirishlar faqat alohida `@en_quizbot` test xizmatida tekshirildi.
ZIP `.env`, baza, haqiqiy tokenlar, Git tarixi va virtual muhitni o‘z ichiga olmaydi.
