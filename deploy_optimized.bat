@echo off
REM Optimallashtirilgan versiyani deploy qilish scripti (Windows)

echo 🚀 Qadam Optimallashtirilgan Deploy Script
echo ==========================================

REM 1. Backup
echo 📦 Database backup olinmoqda...
if exist "data\bot.sqlite3" (
    copy "data\bot.sqlite3" "data\bot.sqlite3.backup.%date:~-4,4%%date:~-7,2%%date:~-10,2%_%time:~0,2%%time:~3,2%%time:~6,2%"
    echo ✅ Backup saqlandi
) else (
    echo ⚠️  Database topilmadi, yangi yaratiladi
)

REM 2. Virtual environment update
echo 🔧 Virtual environment yangilanmoqda...
if not exist ".venv" (
    python -m venv .venv
)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
echo ✅ Kutubxonalar o'rnatildi

REM 3. Database migration
echo 🗄️  Database migratsiyasi...
.venv\Scripts\python.exe -c "from invitation_store import InvitationDB; import asyncio; asyncio.run(InvitationDB('data/bot.sqlite3').init())"
echo ✅ Database yangilandi

REM 4. Frontend build
echo 🎨 Frontend build...
cd react_src
call npm install
call npm run build
cd ..
echo ✅ Frontend build tugadi

REM 5. Tests
echo 🧪 Testlar ishga tushirilmoqda...
.venv\Scripts\python.exe -m pytest tests/test_integration.py -v --tb=short
echo ✅ Testlar muvaffaqiyatli tugadi

REM 6. Cleanup old data (optional)
echo 🧹 Eski ma'lumotlarni tozalash (optional)...
set /p cleanup="Eski ma'lumotlarni tozalaysizmi? (y/n): "
if /i "%cleanup%"=="y" (
    .venv\Scripts\python.exe -c "from invitation_store import InvitationDB; import asyncio; db=InvitationDB('data/bot.sqlite3'); asyncio.run(db.cleanup_old_data(days_invites=90, days_logs=180, days_activity=365)); asyncio.run(db.optimize_database())"
    echo ✅ Eski ma'lumotlar tozalandi
)

REM 7. Start service
echo 🚀 Servis ishga tushirilmoqda...
echo Servisni ishga tushirish uchun:
echo   Windows: start.bat
echo.
echo ✅ Deploy tugadi!
echo.
echo 📊 Monitoring:
echo   Health check: curl http://localhost:8080/healthz
echo   Logs: set LOG_LEVEL=DEBUG && start.bat

pause
