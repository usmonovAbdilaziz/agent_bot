#!/bin/bash
# Optimallashtirilgan versiyani deploy qilish scripti

set -e

echo "🚀 Qadam Optimallashtirilgan Deploy Script"
echo "=========================================="

# 1. Backup
echo "📦 Database backup olinmoqda..."
if [ -f "data/bot.sqlite3" ]; then
    cp data/bot.sqlite3 "data/bot.sqlite3.backup.$(date +%Y%m%d_%H%M%S)"
    echo "✅ Backup saqlandi"
else
    echo "⚠️  Database topilmadi, yangi yaratiladi"
fi

# 2. Virtual environment update
echo "🔧 Virtual environment yangilanmoqda..."
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
echo "✅ Kutubxonalar o'rnatildi"

# 3. Database migration
echo "🗄️  Database migratsiyasi..."
python3 -c "
from invitation_store import InvitationDB
import asyncio
async def migrate():
    db = InvitationDB('data/bot.sqlite3')
    await db.init()
    print('✅ Database migratsiyasi tugadi')
asyncio.run(migrate())
"
echo "✅ Database yangilandi"

# 4. Frontend build
echo "🎨 Frontend build..."
cd react_src
npm install
npm run build
cd ..
echo "✅ Frontend build tugadi"

# 5. Tests
echo "🧪 Testlar ishga tushirilmoqda..."
python3 -m pytest tests/test_integration.py -v --tb=short
echo "✅ Testlar muvaffaqiyatli tugadi"

# 6. Cleanup old data (optional)
echo "🧹 Eski ma'lumotlarni tozalash (optional)..."
read -p "Eski ma'lumotlarni tozalaysizmi? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    python3 -c "
from invitation_store import InvitationDB
import asyncio
async def cleanup():
    db = InvitationDB('data/bot.sqlite3')
    await db.cleanup_old_data(days_invites=90, days_logs=180, days_activity=365)
    await db.optimize_database()
    print('✅ Eski ma'lumotlar tozalandi')
asyncio.run(cleanup())
"
fi

# 7. Start service
echo "🚀 Servis ishga tushirilmoqda..."
echo "Servisni ishga tushirish uchun:"
echo "  macOS: sh start.command"
echo "  Windows: start.bat"
echo "  Linux: python3 run.py"
echo ""
echo "✅ Deploy tugadi!"
echo ""
echo "📊 Monitoring:"
echo "  Health check: curl http://localhost:8080/healthz"
echo "  Logs: LOG_LEVEL=DEBUG python3 run.py"
