# agent_bot — lokal tekshiruv, 2026-11-23

Tekshirilgan papka: `/home/abdilaziz/Desktop/agent_bot`.
Commit: `b3e23c3868757bacd856d332a1253bf4bfec5efa`; mavjud commit qilinmagan o‘zgarishlar bilan tekshirildi.

## Natijalar

- `python3 -m pytest -q`: 147 passed, 8 skipped. Ikki aiohttp NotAppKeyWarning bor.
- Postman simulyatoriga `POSTMAN_TEST_URL` orqali ulangan to‘rtta integratsion test fayli: 8 passed. O‘tkazib yuborilgan barcha testlar shu yurishda bajarildi; jami 155 test o‘tdi.
- `npm run build`: PASS; web_minimal build fayllari qayta yaratildi.
- `tests/ui_minimal.cjs`, `tests/ui_meeting.cjs`, `tests/ui_love_gift.cjs`, `tests/ui_wedding.cjs`: PASS, 280/390/1280px.
- Simulyator mavjud `postman/mocks/telegram` modelini ishlatdi. Logda 219 HTTP request hodisasi bor. Haqiqiy Telegram akkauntlariga xabar yuborilmadi.

## Ishga tushirish holati

1. `.venv/bin/python` macOS ARM64 Mach-O fayli, Linux uchun yaroqsiz. To‘g‘ridan-to‘g‘ri ishga tushirish permission denied berdi. Testlar tizimdagi Python 3.14.6 orqali bajarildi. `run.py` yaroqsiz muhitni tekshirib, zaxiraga ko‘chirish va qayta yaratish mantiqiga ega; ushbu tekshiruvda haqiqiy launcher ishga tushirilmadi.
2. `.env` dagi WEBAPP_PORT=8081. Port tekshiruvida bu portda server ishlamayotgan edi.
3. Tailscale BackendState=Running; `tailscale serve status --json` natijasi `{}`. Mahalliy Serve/Funnel yo‘naltirishi yo‘q.

## Chegaralar

Natijalar lokal kod va repozitoriydagi Telegram modeliga tegishli. Haqiqiy Telegram tokenining amal qilishi, jonli foydalanuvchiga yetkazish, native Mini App yopilishi va tashqi serverdagi deploy bu safar tekshirilmadi. Asosiy `.env` va ishchi bazaga o‘zgartirish kiritilmadi. Brauzer testlari output ichidagi test rasmlarini yangiladi.

Sandbox lokal simulyatorga kirish va bitta Chromium sinovini chekladi; tegishli testlar ruxsat bilan cheklovdan tashqarida qayta bajarilib o‘tdi. Simulyator tekshiruv yakunida to‘xtatildi.
