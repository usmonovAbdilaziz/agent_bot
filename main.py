"""Qadam: admin -> sender wizard -> one receiver -> thank you."""
import asyncio
import contextlib
import hashlib
import hmac
import html
import json
import logging
import os
import re
import time
from urllib.parse import urlencode
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import (CopyTextButton, LinkPreviewOptions, BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
    KeyboardButton, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove, WebAppInfo, MenuButtonCommands, BufferedInputFile)
from designs import DESIGNS, valid_design
from config import Config
from wedding import EVENTS, card_design_ok, card_designs, card_title, event_of, validate_field, validated_details, render_wedding, render_samples
from invitation_store import InvitationDB, parse_details, valid_ceremony_details, EVENT_KINDS, ceremony_expiry
from love_gift import DESIGN as GIFT_DESIGN, code_hash, music_url
from meeting import name as meeting_name, slots as meeting_slots, time_label, PLANS

MAX_MEDIA = 20 * 1024 * 1024
CEREMONY_LABELS = {'wedding':'To‘y', 'nikah':'Nikoh', 'beshik':'Beshik to‘y', 'sunnat':'Sunnat to‘y', 'fotiha':'Fotiha', 'birthday':'Tug‘ilgan kun', 'other':'Boshqa'}
CEREMONY_STAGES = ('c_kind','c_title','c_date','c_time','c_address','c_map','c_program','c_note','c_media','c_layout','c_design','c_share','c_preview')

def select_photo(photos):
    suitable = [photo for photo in photos if photo.width >= 720]
    selected = min(suitable, key=lambda photo: photo.width) if suitable else max(photos, key=lambda photo: photo.width)
    logging.warning('Photo dimensions: %d x %d', selected.width, selected.height)
    return selected

def esc(value):
    return html.escape(str(value or ''))

def kb(*rows):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=label,callback_data=data) for label,data in row] for row in rows])

def phone(value):
    digits = re.sub(r'\D','',value)
    return digits if 8 <= len(digits) <= 15 else None

class App:
    def __init__(self, bot, db, cfg, username):
        self.bot, self.db, self.cfg, self.username = bot, db, cfg, username
        self.lock = asyncio.Lock()
        self.notice_lock = asyncio.Lock()
        self.photo_cache = None
        self.photo_lock = asyncio.Lock()
        self.ready = False
        self.rsvp_requests = {}
        self.free = getattr(cfg,'free_mode',False)
        if self.free: db.free_mode = True

    async def admin(self):
        value = await self.db.setting('admin')
        return int(value) if value else None

    def phone_hash(self, value):
        return hmac.new(self.cfg.token.encode(),value.encode(),hashlib.sha256).hexdigest()

    async def is_sender(self, uid):
        return self.free or uid == await self.admin() or bool(await self.db.one('SELECT 1 FROM q_senders WHERE uid=?',(uid,)))

    async def call(self, uid, method, **kwargs):
        for attempt in range(2):
            try:
                return await method(chat_id=uid, **kwargs)
            except TelegramForbiddenError:
                await self.db.run('UPDATE users SET active=0 WHERE tg_id=?',(uid,))
                return None
            except TelegramRetryAfter as exc:
                if attempt or exc.retry_after > 3: raise
                await asyncio.sleep(exc.retry_after)

    async def send(self, uid, text, **kwargs):
        return await self.call(uid,self.bot.send_message,text=text,**kwargs)

    async def notify_acceptance(self, mid):
        async with self.notice_lock:
            notice = await self.db.one("SELECT 1 FROM q_accept_notices WHERE invite_id=? AND status='pending'", (mid,))
            if not notice:
                return
            item = await self.db.invite(mid)
            text = (f'✅ <b>Taklifingiz qabul qilindi!</b>\n'
                    f'Taklif #{mid}: {esc(item["title"])}\n'
                    f'Oluvchi “Ha”ni bosdi.\n'
                    f'“Yo‘q”ni bosishga urinishlar: <b>{item["no_attempts"]} marta</b>.')
            response = await self.db.one('SELECT * FROM q_meeting_responses WHERE invite_id=?',(mid,))
            if response:
                text += f'\n\n<b>Uchrashuv rejasi</b>\nVaqt: {esc(time_label(response["when_value"]))} (O‘zbekiston)'
                text += f'\nReja: {esc(PLANS[response["plan"]])}'
                if response['note']: text += f'\nIzoh: {esc(response["note"])}'
            try:
                sent = await asyncio.wait_for(self.send(item['sender'], text), timeout=10)
            except (TelegramAPIError, OSError, TimeoutError) as exc:
                logging.warning('Sender xabari keyinroq yuboriladi: %s', type(exc).__name__)
                return
            await self.db.run('UPDATE q_accept_notices SET status=? WHERE invite_id=?',
                              ('sent' if sent else 'failed', mid))

    async def notify_rsvp(self, mid, uid=None):
        async with self.notice_lock:
            response=await self.db.one("SELECT rowid AS notice_id,* FROM q_rsvps WHERE invite_id=? AND notice_status='pending' AND (? IS NULL OR telegram_user_id=?) ORDER BY rowid LIMIT 1",(mid,uid,uid))
            if not response: return
            item=await self.db.invite(mid)
            decision='Kelaman' if response['attending'] else 'Kela olmayman'
            text=(f'💌 <b>Taklifga javob</b>\nTaklif #{mid}: {esc(item["title"])}\n'
                  f'Oluvchi: {esc(response["receiver_name"])}\nJavob: {decision}\nMehmonlar soni: {response["guests"]}')
            try: sent=await asyncio.wait_for(self.send(item['sender'],text),timeout=10)
            except (TelegramAPIError,OSError,TimeoutError) as exc:
                logging.warning('RSVP xabari keyinroq yuboriladi: %s',type(exc).__name__)
                return
            await self.db.run('UPDATE q_rsvps SET notice_status=? WHERE rowid=?',('sent' if sent else 'failed',response['notice_id']))

    async def send_meeting_reminders(self, now=None):
        now = time.time() if now is None else now
        # Persistent scheduling also includes meetings accepted before this release.
        await self.db.run("""INSERT OR IGNORE INTO q_meeting_reminders(invite_id,uid,due_at,meeting_at)
            SELECT i.id, u.tg_id, CAST(strftime('%s',r.when_value) AS REAL)-3600,
                   CAST(strftime('%s',r.when_value) AS REAL)
            FROM q_meeting_responses r JOIN q_invites i ON i.id=r.invite_id
            JOIN users u ON u.tg_id=i.sender OR u.tg_id=i.receiver
            WHERE i.status='accepted' AND i.design='meeting'
              AND CAST(strftime('%s',r.when_value) AS REAL)>?""", (now,))
        await self.db.run("UPDATE q_meeting_reminders SET status='expired' WHERE status='pending' AND meeting_at<=?", (now,))
        rows = await self.db.all("""SELECT n.*, r.when_value, r.plan, r.note, i.title
            FROM q_meeting_reminders n JOIN q_meeting_responses r ON r.invite_id=n.invite_id
            JOIN q_invites i ON i.id=n.invite_id
            WHERE n.status='pending' AND n.due_at<=? AND n.retry_at<=? AND n.meeting_at>?
              AND i.status='accepted' ORDER BY n.due_at LIMIT 40""", (now,now,now))
        for row in rows:
            # Lease prevents concurrent workers from claiming the same delivery.
            claimed = await self.db.run("""UPDATE q_meeting_reminders SET retry_at=?, attempts=attempts+1
                WHERE invite_id=? AND uid=? AND status='pending' AND retry_at<=?""",
                (now+120,row['invite_id'],row['uid'],now))
            if not claimed: continue
            user = await self.db.one('SELECT active,is_blocked FROM users WHERE tg_id=?',(row['uid'],))
            if not user or not user['active'] or user['is_blocked']:
                await self.db.run("UPDATE q_meeting_reminders SET status='unavailable' WHERE invite_id=? AND uid=?",(row['invite_id'],row['uid']))
                continue
            minutes = max(1, int((row['meeting_at']-now+59)//60))
            text = (f'⏰ <b>Uchrashuv eslatmasi</b>\nUchrashuvgacha taxminan {minutes} daqiqa qoldi.\n'
                    f'Vaqt: {esc(time_label(row["when_value"]))} (O‘zbekiston vaqti)\n'
                    f'Reja: {esc(PLANS.get(row["plan"],row["plan"]))}')
            if row['note']: text += f'\nIzoh: {esc(row["note"])}'
            try:
                sent = await asyncio.wait_for(self.send(row['uid'],text),timeout=15)
            except (TelegramAPIError, OSError, TimeoutError) as exc:
                logging.warning('Uchrashuv eslatmasi keyinroq yuboriladi: %s',type(exc).__name__)
                await self.db.run("UPDATE q_meeting_reminders SET retry_at=? WHERE invite_id=? AND uid=? AND status='pending'",(now+60,row['invite_id'],row['uid']))
                continue
            await self.db.run("UPDATE q_meeting_reminders SET status=?,sent_at=? WHERE invite_id=? AND uid=?",
                              ('sent' if sent else 'unavailable',time.time() if sent else None,row['invite_id'],row['uid']))

    async def meeting_notifications(self):
        while True:
            try: await self.send_meeting_reminders()
            except Exception as exc: logging.error('Uchrashuv eslatmalari: %s',type(exc).__name__)
            await asyncio.sleep(15)

    async def acceptance_notifications(self):
        while True:
            try:
                notices = await self.db.all("SELECT invite_id FROM q_accept_notices WHERE status='pending' ORDER BY invite_id LIMIT 20")
                for notice in notices:
                    await self.notify_acceptance(notice['invite_id'])
                rsvps=await self.db.all("SELECT invite_id,telegram_user_id FROM q_rsvps WHERE notice_status='pending' ORDER BY invite_id LIMIT 20")
                for response in rsvps:
                    await self.notify_rsvp(response['invite_id'],response['telegram_user_id'])
                requests = await self.db.all("SELECT id FROM q_sender_requests WHERE (status='pending' AND admin_notified=0) OR (status!='pending' AND decision_notified=0) ORDER BY id LIMIT 20")
                for request in requests:
                    await self.notify_sender_request(request['id'])
                suggestions = await self.db.all("SELECT id FROM q_suggestions WHERE (status='pending' AND admin_notified=0) OR (status!='pending' AND decision_notified=0) ORDER BY id LIMIT 20")
                for suggestion in suggestions:
                    await self.notify_suggestion(suggestion['id'])
            except Exception as exc:
                logging.error('Sender xabari navbati: %s', type(exc).__name__)
            await asyncio.sleep(15)

    def web_button(self, label, mid, form=False):
        query={'invite':mid} | ({'form':1} if form else {})
        return InlineKeyboardButton(text=label,web_app=WebAppInfo(url=self.cfg.webapp_url+'/?'+urlencode(query)))

    async def home(self, uid):
        admin = uid == await self.admin()
        if self.free and not await self.admin(): return await self.contact_prompt(uid)
        sender = await self.is_sender(uid)
        flow = await self.db.flow(uid) if sender else None
        if sender:
            rows = [[('Davom etish' if flow else 'Taklif yaratish','q:continue' if flow else 'q:choose')],
                    [('Mening takliflarim','q:invites'),('Yordam','q:help')]]
            if admin: rows.append([('Admin','q:admin')])
            welcome='<b>Bosh menyu</b>'
            if self.free and not flow and not await self.db.one("SELECT 1 FROM q_invites WHERE sender=? AND token IS NOT NULL LIMIT 1",(uid,)):
                welcome=('<b>Taklifnomangizni bepul yarating</b>\n\n1. Dizaynni tanlang\n2. Ma’lumotlarni yozing\n3. Ko‘rib tasdiqlang\n'
                         '4. Havolani mehmonlarga yuboring\n\nKim kelishini shu botda ko‘rasiz.')
            await self.send(uid,welcome,reply_markup=kb(*rows))
        elif not await self.admin():
            await self.contact_prompt(uid)
        else:
            pending = await self.db.one("SELECT id FROM q_sender_requests WHERE uid=? AND status='pending'",(uid,))
            has_invites = bool(await self.db.one("SELECT 1 FROM q_invites WHERE sender=? AND status!='draft' LIMIT 1",(uid,)))
            if pending:
                await self.notify_sender_request(pending['id'])
                await self.send(uid,'Sender bo‘lish so‘rovingiz admin tasdig‘ini kutmoqda.',
                    reply_markup=kb([('Mening takliflarim','q:invites')]) if has_invites else None)
            else:
                registration=await self.db.one('SELECT phone FROM q_registration WHERE uid=?',(uid,))
                if registration and registration['phone']:
                    return await self.send(uid,'Nechta taklif yubormoqchisiz?',reply_markup=kb(
                        [('1 ta','q:quota:1'),('10 ta','q:quota:10'),('30 ta','q:quota:30')]))
                rows=[[('Boshlash','q:request')],[('Yordam','q:help')]]
                if has_invites: rows.insert(0,[('Mening takliflarim','q:invites')])
                await self.send(uid,'Taklifnoma yaratish uchun boshlang.',reply_markup=kb(*rows))

    async def admin_menu(self, uid):
        if uid != await self.admin(): return await self.home(uid)
        if self.free:
            return await self.send(uid,'<b>Admin</b>\nBepul rejim yoqilgan.',reply_markup=kb(
                [('⚙️ Hisobot','q:settings'),('Fikrlar','q:ideas')],[('Orqaga','q:home')]))
        await self.send(uid,'<b>Admin</b>',reply_markup=kb(
            [('O‘zim','q:choose'),('Boshqa raqam','q:phone')],
            [('Sender so‘rovlari','q:requests'),('Takliflar','q:ideas')],
            [('⚙️ Settings','q:settings')], [('Orqaga','q:home')]))

    async def settings_report(self, uid):
        if uid != await self.admin():
            return await self.home(uid)
        today = datetime.now(ZoneInfo('Asia/Tashkent')).date()
        first = today - timedelta(days=6)
        start = datetime.combine(first, datetime.min.time(), ZoneInfo('Asia/Tashkent')).timestamp()
        totals = await self.db.one("""SELECT (SELECT count(*) FROM q_profiles) AS users,
            count(DISTINCT sender) AS creators, count(*) AS invites FROM q_invites WHERE token IS NOT NULL""")
        active = await self.db.all("""SELECT day, count(*) AS n FROM q_daily_activity
            WHERE day >= ? GROUP BY day""", (first.isoformat(),))
        daily = await self.db.all("""SELECT date(published_at,'unixepoch','+5 hours') AS day,
            count(DISTINCT sender) AS creators, count(*) AS invites FROM q_invites
            WHERE published_at >= ? GROUP BY day""", (start,))
        activity = {row['day']: row['n'] for row in active}
        published = {row['day']: row for row in daily}
        since = await self.db.setting('report_since')
        lines = ['<b>Settings · Bot hisoboti</b>', '',
                 f'Jami foydalanuvchilar: <b>{totals["users"]}</b>',
                 f'Taklifnoma yaratganlar: <b>{totals["creators"]}</b>',
                 f'Tayyor taklifnomalar: <b>{totals["invites"]}</b>', '',
                 f'<b>Bugun · {today:%d.%m} · O‘zbekiston vaqti</b>']
        current = published.get(today.isoformat())
        lines.extend([f'Faol — {activity.get(today.isoformat(), 0)} kishi',
                      f'Yaratuvchi — {current["creators"] if current else 0} kishi',
                      f'Tayyor taklif — {current["invites"] if current else 0} ta'])
        if since[:10] < today.isoformat():
            lines.extend(['', '<b>Oldingi kunlar</b>', 'Sana · Faol / Yaratuvchi / Taklif'])
        for offset in range(1, 7):
            day = today - timedelta(days=offset)
            key = day.isoformat()
            if key < since[:10]:
                break
            row = published.get(key)
            lines.append(f'{day:%d.%m} · {activity.get(key,0)} / {row["creators"] if row else 0} / {row["invites"] if row else 0}')
        if self.free: lines.extend(await self.growth_lines())
        lines.extend(['', f'Kunlik hisob boshlangan vaqt: {esc(since)}.',
                      'Faol odam — botga xabar yuborgan yoki menyu tugmasini bosgan foydalanuvchi. Taklifnoma tasdiqlanganda hisoblanadi.'])
        return await self.send(uid, '\n'.join(lines), reply_markup=kb(
            [('Foydalanuvchilar','q:reportusers:0')], [('Yangilash','q:settings'),('Orqaga','q:admin')]))

    async def growth_lines(self):
        guests=await self.db.one('SELECT count(*) AS n FROM q_wedding_guests WHERE viewed_at IS NOT NULL')
        rows=await self.db.all('''SELECT s.source, count(*) AS came,
            sum(EXISTS(SELECT 1 FROM q_invites i WHERE i.sender=s.uid AND i.token IS NOT NULL)) AS created
            FROM q_sources s GROUP BY s.source ORDER BY came DESC, s.source LIMIT 8''')
        lines=['','<b>O‘sish</b>',f'Taklifnomani ochgan mehmonlar: <b>{guests["n"]}</b>']
        if rows:
            lines.append('Manba · Keldi / Taklifnoma yaratdi')
            lines.extend(f'{esc(row["source"])} · {row["came"]} / {row["created"]}' for row in rows)
        return lines

    async def report_users(self, uid, page):
        if uid != await self.admin():
            return await self.home(uid)
        rows = await self.db.all("""SELECT p.full_name, u.username, u.tg_id,
            (SELECT count(*) FROM q_invites i WHERE i.sender=p.uid AND i.token IS NOT NULL) AS invites
            FROM users u JOIN q_profiles p ON p.uid=u.tg_id
            ORDER BY u.created_at DESC, u.tg_id DESC LIMIT 11 OFFSET ?""", (page*10,))
        lines = ['<b>Foydalanuvchilar</b>', 'Oxirgi qo‘shilganlar birinchi.', '']
        for row in rows[:10]:
            handle = ' @' + esc(row['username']) if row['username'] else ''
            lines.append(f'{esc(row["full_name"][:80])}{handle} · {row["invites"]} ta taklifnoma')
        nav = []
        if page:
            nav.append(('Oldingi', f'q:reportusers:{page-1}'))
        if len(rows)>10:
            nav.append(('Keyingi', f'q:reportusers:{page+1}'))
        return await self.send(uid, '\n'.join(lines), reply_markup=kb(
            *([nav] if nav else []), [('Orqaga','q:settings')]))

    async def invite_list(self, uid, page=0):
        rows=await self.db.all('SELECT id,title,status,type FROM q_invites WHERE sender=? AND status!=\'draft\' ORDER BY id DESC LIMIT 10 OFFSET ?', (uid,page*10))
        if not rows: return await self.send(uid,'Tayyor takliflar hali yo‘q.',reply_markup=kb([('Orqaga','q:home')]))
        buttons=[]
        for row in rows:
            kind='Marosim' if row['type'] in ('ceremony','wedding') else 'Ko‘ngilochar'
            status={'ready':'Yangi','accepted':'Qabul qilingan','expired':'Muddati tugagan'}.get(row['status'],row['status'])
            buttons.append([(f'{kind}: {row["title"][:28]} · {status}',f'q:invite:{row["id"]}')])
        nav=[]
        if page: nav.append(('Oldingi','q:invites:'+str(page-1)))
        if len(rows)==10: nav.append(('Keyingi','q:invites:'+str(page+1)))
        if nav: buttons.append(nav)
        buttons.append([('Orqaga','q:home')])
        await self.send(uid,'<b>Mening takliflarim</b>',reply_markup=kb(*buttons))

    async def notify_sender_request(self, request_id, force=False):
        async with self.notice_lock:
            row = await self.db.one('SELECT * FROM q_sender_requests WHERE id=?',(request_id,))
            if not row: return
            pending = row['status']=='pending'
            column = 'admin_notified' if pending else 'decision_notified'
            if row[column] and not (pending and force): return
            if pending:
                target = await self.admin()
                if not target: return
                profile = await self.db.one('SELECT full_name FROM q_profiles WHERE uid=?',(row['uid'],))
                name = profile['full_name'] if profile else str(row['uid'])
                text = f'<b>Sender bo‘lish so‘rovi #{row["id"]}</b>\n{esc(name)} (ID: {row["uid"]})\nTelefon: {esc(row["phone"] or "avvalgi so‘rov")}\nSo‘ralgan havolalar: {row["quantity"]} ta'
                markup = kb([('Ruxsat berish',f'q:approve:{row["id"]}'),('Rad etish',f'q:deny:{row["id"]}')])
            else:
                target = row['uid']
                if row['status']=='approved':
                    text = f'✅ Admin {row["quantity"]} ta taklif havolasini yaratishga ruxsat berdi. Boshlash uchun /start bosing.'
                else:
                    text = 'Admin sender bo‘lish so‘rovingizni rad etdi. Keyinroq /start orqali qayta so‘rashingiz mumkin.'
                markup = None
            try:
                sent = await asyncio.wait_for(self.send(target,text,reply_markup=markup),timeout=10)
            except (TelegramAPIError,OSError,TimeoutError) as exc:
                logging.warning('Sender so‘rovi xabari keyinroq yuboriladi: %s',type(exc).__name__)
                return
            if sent or not pending:
                await self.db.run(f'UPDATE q_sender_requests SET {column}=1 WHERE id=?',(request_id,))

    async def request_sender(self, uid):
        if await self.is_sender(uid): return await self.home(uid)
        if not await self.admin():
            return await self.send(uid,'Admin hali sozlanmagan. Keyinroq /start bosing.')
        pending=await self.db.one("SELECT id FROM q_sender_requests WHERE uid=? AND status='pending'",(uid,))
        if pending:
            return await self.send(uid,'So‘rovingiz admin tasdig‘ini kutmoqda.')
        await self.db.run("INSERT OR IGNORE INTO q_registration(uid,phone) VALUES(?,'')",(uid,))
        await self.contact_prompt(uid)

    async def decide_sender(self, q, request_id, approve):
        uid = await self.db.decide_sender(request_id,q.from_user.id,approve)
        if uid is None:
            return await self.send(q.from_user.id,'Bu so‘rov allaqachon ko‘rib chiqilgan yoki ruxsat berib bo‘lmaydi.')
        await self.notify_sender_request(request_id)
        await self.send(q.from_user.id,'So‘ralgan miqdor uchun ruxsat berildi.' if approve else 'So‘rov rad etildi.')
        try:
            await self.bot.edit_message_reply_markup(chat_id=q.from_user.id,message_id=q.message.message_id,reply_markup=None)
        except TelegramAPIError:
            pass

    async def contact_prompt(self, uid):
        await self.send(uid,'O‘z telefon raqamingizni pastdagi tugma orqali ulashing. Raqamingiz so‘rov bilan adminga yuboriladi.',reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text='Raqamimni tasdiqlash',request_contact=True)]],resize_keyboard=True,one_time_keyboard=True))

    async def contact(self, m):
        uid, number = m.from_user.id, phone(m.contact.phone_number)
        if m.contact.user_id != uid or not number:
            await self.send(uid,'Pastdagi tugma orqali faqat o‘z raqamingizni yuboring.')
            return
        digest = self.phone_hash(number)
        admin = await self.admin()
        if not admin and number == self.cfg.admin_phone:
            await self.db.set_setting('admin',uid)
            await self.send(uid,'Admin tasdiqlandi.',reply_markup=ReplyKeyboardRemove())
            await self.home(uid)
            return
        # Only Telegram's self-contact can bind a number to an account.
        await self.db.run('UPDATE q_profiles SET phone_hash=NULL WHERE phone_hash=? AND uid!=?',(digest,uid))
        await self.db.run('UPDATE q_profiles SET phone_hash=? WHERE uid=?',(digest,uid))
        if await self.db.redeem_phone(uid,digest):
            await self.send(uid,'Raqamingiz tasdiqlandi.',reply_markup=ReplyKeyboardRemove())
            await self.db.begin(uid)
            await self.prompt(uid)
        elif uid == admin:
            await self.home(uid)
        else:
            await self.send(uid,'Raqamingiz saqlandi.',reply_markup=ReplyKeyboardRemove())
            registration=await self.db.one('SELECT uid FROM q_registration WHERE uid=?',(uid,))
            if registration:
                await self.db.run('UPDATE q_registration SET phone=? WHERE uid=?',('+'+number,uid))
                return await self.send(uid,'Nechta taklif yubormoqchisiz?',reply_markup=kb(
                    [('1 ta','q:quota:1'),('10 ta','q:quota:10'),('30 ta','q:quota:30')]))
            await self.home(uid)

    async def notify_suggestion(self, suggestion_id, force=False):
        async with self.notice_lock:
            row=await self.db.one('SELECT * FROM q_suggestions WHERE id=?',(suggestion_id,))
            if not row: return
            pending=row['status']=='pending'
            column='admin_notified' if pending else 'decision_notified'
            if row[column] and not (pending and force): return
            if pending:
                target=await self.admin()
                if not target: return
                profile=await self.db.one('SELECT full_name FROM q_profiles WHERE uid=?',(row['uid'],))
                name=profile['full_name'] if profile else str(row['uid'])
                text=f'<b>Taklif #{row["id"]}</b>\n{esc(name)} (ID: {row["uid"]})\n\n{esc(row["body"])}'
                markup=kb([('Ma’qullash' if self.free else '1 ta ruxsat berish',f'q:idea_yes:{row["id"]}'),('Rad etish',f'q:idea_no:{row["id"]}')])
            else:
                target=row['uid']
                text=('✅ Fikringiz ma’qullandi. Rahmat!' if self.free and row['status']=='approved' else
                      '✅ Taklifingiz ma’qullandi. Sizga 1 ta havola yaratish huquqi berildi. /start' if row['status']=='approved'
                      else 'Taklifingiz ko‘rib chiqildi, hozircha ma’qullanmadi.')
                markup=None
            try:
                sent=await asyncio.wait_for(self.send(target,text,reply_markup=markup),timeout=10)
            except (TelegramAPIError,OSError,TimeoutError) as exc:
                logging.warning('Taklif xabari keyinroq yuboriladi: %s',type(exc).__name__)
                return
            if sent or not pending:
                await self.db.run(f'UPDATE q_suggestions SET {column}=1 WHERE id=?',(suggestion_id,))

    async def choose_phone(self, uid, value):
        number = phone(value)
        if not number or not re.fullmatch(r'\+?[\d\s()\-]+',value):
            await self.send(uid,'Raqamni xalqaro formatda kiriting. Masalan: +998901234567')
            return
        digest = self.phone_hash(number)
        target = await self.db.grant_phone(digest)
        await self.db.run('DELETE FROM q_flows WHERE uid=?',(uid,))
        if target:
            await self.db.begin(target)
            await self.prompt(target)
        await self.send(uid,'Sender bitta havola uchun tanlandi. U ushbu bot havolasini ochib, /start bosadi va kerak bo‘lsa raqamini tasdiqlaydi:\n'
            f'https://t.me/{self.username}',reply_markup=kb([('Yangi taklif','q:home')]))

    async def select_type(self, uid):
        if not await self.is_sender(uid):
            return await self.send(uid,'Taklif yaratish uchun avval /start orqali sender ruxsatini oling.')
        if await self.db.one('SELECT uid FROM q_suggestion_drafts WHERE uid=?',(uid,)):
            return await self.send(uid,'Taklif matni kutilmoqda. Davom eting yoki /cancel bilan bekor qiling.')
        flow=await self.db.flow(uid)
        if flow and flow['stage']!='type':
            return await self.send(uid,'Sizda tugallanmagan jarayon bor. /start orqali davom eting yoki /cancel bilan qoralamani bekor qiling.')
        if not flow:
            draft=await self.db.one("SELECT id FROM q_invites WHERE sender=? AND status='draft'",(uid,))
            if draft:
                return await self.send(uid,'Tugallanmagan qoralama saqlangan. Uni bekor qilish uchun /cancel yuboring.')
            if await self.db.begin(uid) is None:
                return await self.send(uid,'Taklif yaratish uchun ruxsat kerak.')
        return await self.prompt(uid)

    async def prompt(self, uid):
        flow = await self.db.flow(uid)
        if not flow: return await self.home(uid)
        mid = flow['invite_id']
        stages={'media':'1/5','title':'2/5','description':'3/5','preview':'4/5','phone':'1/1'}
        progress=stages.get(flow['stage'],'')
        if flow['stage']=='phone':
            return await self.send(uid,f'<b>({progress}) Telefon</b>\nRaqamni xalqaro formatda kiriting.',reply_markup=kb([('Orqaga','q:home'),('Bekor qilish','q:home')]))
        item = await self.db.invite(mid)
        if not getattr(self.cfg,'enable_ceremony',False) and item['type']=='ceremony' and item['status']=='draft':
            return await self.send(uid,'Marosim yaratish vaqtincha o‘chirilgan. Qoralama saqlandi; bekor qilish: /cancel.')
        if flow['stage']=='type' and not getattr(self.cfg,'enable_ceremony',False):
            await self.db.stage(uid,'media',mid)
            return await self.prompt(uid)
        if flow['stage']=='type':
            return await self.send(uid,'<b>Taklif turini tanlang:</b>',reply_markup=kb(
                [('🎈 Ko‘ngilochar',f'q:ctype:{mid}:fun'),('💍 To‘y va marosimlar',f'q:ctype:{mid}:ceremony')],
                [('Orqaga',f'q:leave:{mid}'),('Bekor qilish',f'q:ccancel:{mid}')]))
        if flow['stage'].startswith('c_'):
            return await self.ceremony_prompt(uid,item,flow['stage'])
        if flow['stage'].startswith('meeting_'):
            details=json.loads(item['details'])
            labels={
                'meeting_recipient': 'Taklif kim uchun?\nOluvchining ismini yozing.',
                'meeting_sender': 'Taklif kimdan?\nYakuniy xatdagi imzo uchun ismingizni yozing.',
                'meeting_slots': 'Qachon uchrashamiz?\n1–3 ta sana va vaqtni alohida qatorda yuboring.\nShakl: KK.OO.YYYY SS:DD\nMasalan: 25.12.2026 19:00\n\nVaqtlar O‘zbekiston vaqti bilan. Oluvchi o‘ziga qulay boshqa vaqtni ham tanlay oladi.'}
            default_label = ('Vaqtni oluvchi tanlasin' if flow['stage']=='meeting_slots' else
                             'Shu ismni qoldirish')
            current = (details.get('meeting_recipient',item['title']) if flow['stage']=='meeting_recipient'
                       else details.get('meeting_sender') or (await self.db.one('SELECT full_name FROM q_profiles WHERE uid=?',(uid,)))['full_name'])
            suffix = '' if flow['stage']=='meeting_slots' else f'\n\n{esc(current)}'
            return await self.send(uid,'<b>Uchrashuvni sozlash</b>\n'+labels[flow['stage']]+suffix,
                reply_markup=kb(*([[(default_label,f'q:mskip:{mid}')]] if current or flow['stage']=='meeting_slots' else []),[('Orqaga','q:back'),('Bekor qilish','q:cancel')]))
        if flow['stage']=='gift_code':
            return await self.send(uid,'<b>Syurpriz kodi</b>\n4 ta raqam yuboring. Kodni oluvchiga alohida ayting yoki kodsiz davom eting.',
                reply_markup=kb([('Kodsiz davom etish',f'q:gskip:{mid}')],[('Orqaga','q:back'),('Bekor qilish','q:cancel')]))
        elif flow['stage']=='gift_music':
            return await self.send(uid,'<b>Sizlarning musiqangiz</b>\nSpotify, YouTube, Apple Music yoki Telegram musiqa havolasini yuboring. Ixtiyoriy.',
                reply_markup=kb([('Musiqasiz davom etish',f'q:gskip:{mid}')],[('Orqaga','q:back'),('Bekor qilish','q:cancel')]))
        elif flow['stage']=='media':
            await self.send(uid,f'<b>({progress}) Rasm yoki video</b>\nIxtiyoriy: yuboring yoki o‘tkazing.',
                reply_markup=kb([('O‘tkazib yuborish',f'q:skip:{mid}')],[('Orqaga','q:back'),('Bekor qilish','q:cancel')]))
        elif flow['stage']=='title':
            await self.send(uid,f'<b>({progress}) Ism</b>\n{esc(item["title"])}',
                reply_markup=kb([('Shu ismni qoldirish',f'q:name:{mid}')],[('Orqaga','q:back'),('Bekor qilish','q:cancel')]))
        elif flow['stage']=='description':
            await self.send(uid,f'<b>({progress}) Taklif matni</b>\nQisqa matn yuboring.',reply_markup=kb([('Orqaga','q:back'),('Bekor qilish','q:cancel')]))
        elif flow['stage']=='layout':
            await self.send(uid,'<b>Matn qayerda joylashsin?</b>', reply_markup=kb(
                [('Yuqorida',f'q:layout:{mid}:top'),('O‘rtada',f'q:layout:{mid}:center')],
                [('Pastda',f'q:layout:{mid}:bottom'),('O‘tkazib yuborish',f'q:layout:{mid}:bottom')]))
        elif flow['stage']=='preview':
            await self.preview(uid,item)
        elif flow['stage']=='wedding_design':
            choices=[(f"{d['emoji']} {d['label_uz']}",f"q:wpick:{mid}:{d['id']}") for d in card_designs(event_of(item['details']))]
            samples=await asyncio.to_thread(render_samples,event_of(item['details']))
            await self.call(uid,self.bot.send_photo,photo=BufferedInputFile(samples,filename='dizaynlar.jpg'),
                caption='<b>1/4 · Dizaynni tanlang</b>\nKeyin istalgan payt almashtirasiz.',
                reply_markup=kb(choices,[('Orqaga','q:back'),('Bekor qilish','q:cancel')]))
        elif flow['stage']=='wedding_form':
            await self.send(uid,'<b>2/4 · Ma’lumotlar</b>\nIsm, sana, vaqt va manzilni bitta formada to‘ldiring.',
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[self.web_button('Formani to‘ldirish',mid,form=True)],
                    [InlineKeyboardButton(text='Chatda yozaman',callback_data=f'q:wchat:{mid}')],
                    [InlineKeyboardButton(text='Orqaga',callback_data='q:back'),InlineKeyboardButton(text='Bekor qilish',callback_data='q:cancel')]]))
        elif flow['stage'].startswith(('wedding_', 'wededit_')):
            event=EVENTS[event_of(item['details'])]
            labels=dict(zip(event['fields'],event['ask']))
            field=flow['stage'].split('_',1)[1]
            if field in labels:
                await self.send(uid, f'<b>{event["label"]} taklifnomasi ({event["fields"].index(field)+1}/5)</b>\n{labels[field]}',
                    reply_markup=kb([('Orqaga','q:back'),('Bekor qilish','q:cancel')]))

    async def preview(self, uid, item):
        if item['type']=='wedding':
            details=validated_details(item['details'])
            if not details: return await self.send(uid,'Taklifnoma ma’lumotlarini to‘liq kiriting.')
            await self.call(uid,self.bot.send_photo,photo=BufferedInputFile(render_wedding(details,item['design']),filename='taklifnoma.png'))
            rows=[]
            if self.cfg.webapp_url: rows.append([self.web_button('Ko‘rinishini ochish',item['id'])])
            if self.free:
                edit=(self.web_button('Tahrirlash',item['id'],form=True) if self.cfg.webapp_url else
                      InlineKeyboardButton(text='Tahrirlash',callback_data=f'q:edit:{item["id"]}'))
                rows.extend([[InlineKeyboardButton(text='Tasdiqlash va havola olish',callback_data=f'q:confirm:{item["id"]}')],
                             [InlineKeyboardButton(text='Boshqa dizayn',callback_data=f'q:design:{item["id"]}'),edit]])
                return await self.send(uid,'<b>3/4 · Tekshiring</b>\nHammasi to‘g‘ri bo‘lsa, tasdiqlang.',reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
            rows.extend([[InlineKeyboardButton(text='🎨 Dizaynni tanlash',callback_data=f'q:design:{item["id"]}')],
                         [InlineKeyboardButton(text='Tasdiqlash',callback_data=f'q:confirm:{item["id"]}'),
                          InlineKeyboardButton(text='Tahrirlash',callback_data=f'q:edit:{item["id"]}')]])
            return await self.send(uid,f'<b>{EVENTS[event_of(details)]["label"]} taklifnomasini tekshiring.</b> Tasdiqlasangiz, umumiy havola yaratiladi.',reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        if json.loads(item['details']).get('meeting_direct'):
            details = json.loads(item['details'])
            rows = []
            if self.cfg.webapp_url: rows.append([self.web_button('Ko‘rinishini ochish',item['id'])])
            rows.append([InlineKeyboardButton(text='Ma’lumotlarni tahrirlash',callback_data=f'q:meeting:{item["id"]}')])
            rows.append([InlineKeyboardButton(text='Tasdiqlash',callback_data=f'q:confirm:{item["id"]}')])
            times = '\n'.join(time_label(value) for value in details.get('meeting_slots', [])) or 'Vaqtni oluvchi tanlaydi'
            return await self.send(uid, '<b>Uchrashuv taklifini tekshiring</b>\nYo‘nalish: ' + ('Do‘stona' if details.get('meeting_kind')=='friendship' else 'Sevgi') + '\nKim uchun: ' + esc(details.get('meeting_recipient','')) + '\nKimdan: ' + esc(details.get('meeting_sender','')) + '\n' + esc(times), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        kind, file_id = item['media_kind'], item['file_id']
        if kind=='photo': await self.call(uid,self.bot.send_photo,photo=file_id)
        elif kind=='video': await self.call(uid,self.bot.send_video,video=file_id)
        elif kind=='video_note': await self.call(uid,self.bot.send_video_note,video_note=file_id)
        if item['type']=='ceremony':
            details=parse_details(item['details']) or {}
            program='\n'.join('• '+esc(line) for line in details.get('program',[])) or '—'
            text=(f'<b>{esc(item["title"])}</b>\nMarosim: {esc(CEREMONY_LABELS.get(details.get("event_kind"),"—"))}'
                  f'\nSana: {esc(details.get("date","—"))}\nVaqt: {esc(details.get("time","—"))}'
                  f'\nManzil: {esc(details.get("address","—"))}\nXarita: {esc(details.get("map_url") or "—")}'
                  f'\nDastur:\n{program}\nQo‘shimcha matn: {esc(details.get("note","—"))}'
                  f'\nMedia: {esc(kind)}\nMatn joyi: {esc(details.get("layout",{}).get("text_position","bottom"))}'
                  f'\nDizayn: {esc(DESIGNS.get(item["design"],{}).get("label_uz","—"))}'
                  f'\nHavola amal qilish muddati: {datetime.fromtimestamp(ceremony_expiry(details),ZoneInfo("Asia/Tashkent")).strftime("%d.%m.%Y %H:%M")} (Toshkent)')
            rows=[]
            if self.cfg.webapp_url: rows.append([self.web_button('Ko‘rinishini ochish',item['id'])])
            rows.append([InlineKeyboardButton(text='Tasdiqlash',callback_data=f'q:confirm:{item["id"]}')])
            rows.append([InlineKeyboardButton(text='Orqaga',callback_data=f'q:cback:{item["id"]}'),InlineKeyboardButton(text='Bekor qilish',callback_data=f'q:ccancel:{item["id"]}')])
            return await self.send(uid,text,reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        rows = []
        if self.cfg.webapp_url: rows.append([self.web_button('Ko‘rinishini ochish',item['id'])])
        rows.append([InlineKeyboardButton(text='🎨 Dizaynni tanlash',callback_data=f'q:design:{item["id"]}')])
        if item['design']=='meeting':
            rows.append([InlineKeyboardButton(text='Uchrashuvni sozlash',callback_data=f'q:meeting:{item["id"]}')])
        gift_note = ''
        if item['design']==GIFT_DESIGN:
            details=json.loads(item['details'])
            rows.append([InlineKeyboardButton(text='Kod va musiqani sozlash',callback_data=f'q:gift:{item["id"]}')])
            gift_note = '\n\nSovg‘alar: maktub, musiqa va lolalar.\nKod: ' + ('yoqilgan' if details.get('gift_code_hash') else 'yo‘q')
            gift_note += '\nMusiqa: ' + ('qo‘shilgan' if details.get('gift_music_url') else 'yo‘q')
        rows.append([InlineKeyboardButton(text='Tasdiqlash',callback_data=f'q:confirm:{item["id"]}'),
                     InlineKeyboardButton(text='Tahrirlash',callback_data=f'q:edit:{item["id"]}')])
        await self.send(uid,f'<b>{esc(item["title"])}</b>\n\n{esc(item["description"])}\n\nHa  /  Yo‘q\n\nDizayn: {DESIGNS.get(item["design"], DESIGNS["classic"])["label_uz"]}{gift_note}',
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

    async def ceremony_prompt(self,uid,item,stage):
        mid=item['id']
        labels={'c_title':'Sarlavha yoki ismlarni kiriting (1–120 belgi).', 'c_date':'Sanani DD.MM.YYYY formatida kiriting.',
                'c_time':'Vaqtni HH:MM formatida kiriting.', 'c_address':'Manzilni kiriting (1–300 belgi).',
                'c_map':'Xarita HTTPS havolasini yuboring yoki o‘tkazib yuboring.', 'c_program':'Dasturni har bandni alohida qatorda yuboring yoki o‘tkazib yuboring.',
                'c_note':'Qo‘shimcha matnni kiriting (1–500 belgi).', 'c_media':'Rasm yoki 60 soniyagacha video yuboring yoki o‘tkazib yuboring.',
                'c_layout':'Matn qayerda joylashsin?', 'c_design':'Dizaynni tanlang.', 'c_share':'Havola rejimini tanlang. Ochiq havolani olgan har kim manzil va vaqtni ko‘radi.'}
        rows=[]
        if stage=='c_kind':
            choices=[(label,f'q:cevent:{mid}:{key}') for key,label in CEREMONY_LABELS.items()]
            rows.extend(choices[i:i+2] for i in range(0,len(choices),2))
        elif stage=='c_layout': rows.extend([[('Yuqorida',f'q:clayout:{mid}:top'),('O‘rtada',f'q:clayout:{mid}:center')],[('Pastda',f'q:clayout:{mid}:bottom'),('O‘tkazib yuborish',f'q:clayout:{mid}:bottom')]])
        elif stage=='c_design':
            choices=[(f"{d['emoji']} {d['label_uz']}",f"q:cdesign:{mid}:{d['id']}") for d in DESIGNS.values() if d['type']=='ceremony']
            rows.extend(choices[i:i+2] for i in range(0,len(choices),2))
        elif stage=='c_share': rows.extend([[('🌐 Ochiq havola (standart)',f'q:cshare:{mid}:open')],[('🔒 Shaxsiy havola',f'q:cshare:{mid}:single')]])
        elif stage=='c_preview': return await self.preview(uid,item)
        if stage in ('c_map','c_program','c_media'): rows.append([('O‘tkazib yuborish',f'q:cskip:{mid}')])
        rows.append([('Orqaga',f'q:cback:{mid}'),('Bekor qilish',f'q:ccancel:{mid}')])
        await self.send(uid,'<b>Marosim turini tanlang:</b>' if stage=='c_kind' else esc(labels[stage]),reply_markup=kb(*rows))

    async def cancel_draft(self,uid,quiet=False):
        async with self.photo_lock:
            drafts=await self.db.all("SELECT file_id FROM q_invites WHERE sender=? AND status='draft' AND media_kind='photo'",(uid,))
            await self.db.run('DELETE FROM q_flows WHERE uid=?',(uid,))
            await self.db.run("DELETE FROM q_invites WHERE sender=? AND status='draft'",(uid,))
            if self.photo_cache:
                for draft in drafts: self.photo_cache.remove(draft['file_id'])
        if quiet: return
        if uid==await self.admin(): return await self.home(uid)
        return await self.send(uid,'Qoralama bekor qilindi.',reply_markup=kb([('Yangi taklif','q:choose' if self.free else 'q:new')]))

    async def show_link(self, uid, item):
        link = f'https://t.me/{self.username}?start=i_{item["token"]}'
        if item['type'] == 'wedding':
            instruction = ('Havolani barcha mehmonlarga yuboring. Javoblar “Mening takliflarim” bo‘limida.' if self.free else
                           'Havolani barcha mehmonlarga yuboring.')
        elif item['share_mode'] == 'open':
            instruction = 'Havolani mehmonlarga yuboring. Javoblarni /guests orqali ko‘ring.'
        else:
            instruction = 'Havolani bitta oluvchiga yuboring.'
        new_action = 'q:choose' if self.free else 'q:home' if uid == await self.admin() else 'q:new'
        buttons = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text='Ulashish', url='https://t.me/share/url?' + urlencode({'url': link} | ({'text': item['title']+(' — to‘y taklifnomasi' if event_of(item['details'])=='wedding' else '. Sizni taklif qilamiz!')} if self.free and item['type']=='wedding' else {}))),
             InlineKeyboardButton(text='Nusxalash', copy_text=CopyTextButton(text=link))],
            [InlineKeyboardButton(text='Yangi taklif', callback_data=new_action)],
        ])
        return await self.send(uid, f'<b><a href="{esc(link)}">Taklifnoma tayyor</a></b>\n{instruction}',
                               reply_markup=buttons, link_preview_options=LinkPreviewOptions(is_disabled=True))

    async def guests(self, uid, mid=None, page=0):
        if mid is None:
            items=await self.db.all("SELECT id,title FROM q_invites WHERE sender=? AND type IN ('ceremony','wedding') AND status!='draft' ORDER BY id DESC",(uid,))
            if not items: return await self.send(uid,'Marosim takliflari topilmadi.')
            if len(items)==1: return await self.guests(uid,items[0]['id'])
            # Limit each selection page so Telegram message and keyboard limits are respected.
            page=max(0,page); chunk=items[page*15:(page+1)*15]
            rows=[[(f"#{x['id']} {x['title'][:45]}",f"q:guests:{x['id']}:0")] for x in chunk]
            nav=[]
            if page: nav.append(('⬅️',f'q:glist:{page-1}'))
            if (page+1)*15<len(items): nav.append(('➡️',f'q:glist:{page+1}'))
            if nav: rows.append(nav)
            return await self.send(uid,'Taklifni tanlang:',reply_markup=kb(*rows))
        item=await self.db.one("SELECT * FROM q_invites WHERE id=? AND sender=? AND type IN ('ceremony','wedding') AND status!='draft'",(mid,uid))
        if not item: return await self.send(uid,'Taklif topilmadi.')
        # Short names keep ten escaped rows inside Telegram's 4096-character limit.
        size=10 if item['type']=='wedding' else 2
        stats=await self.db.one('SELECT COALESCE(SUM(attending),0) yes,COALESCE(SUM(CASE WHEN attending=1 THEN guests ELSE 0 END),0) total,COALESCE(SUM(CASE WHEN attending=0 THEN 1 ELSE 0 END),0) no FROM q_rsvps WHERE invite_id=?',(mid,))
        responses=await self.db.all('SELECT receiver_name,attending,guests FROM q_rsvps WHERE invite_id=? ORDER BY responded_at,rowid LIMIT ? OFFSET ?',(mid,size,max(0,page)*size))
        lines=[f"{esc(x['receiver_name'][:60] if size>2 else x['receiver_name'])}: {'Kelaman' if x['attending'] else 'Kela olmayman'} — {x['guests']} kishi" for x in responses]
        text=f"<b>{esc(item['title'])}</b>\nKelaman: {stats['yes']} (jami {stats['total']} kishi)\nKela olmayman: {stats['no']}\n\n"+'\n'.join(lines)
        nav=[]
        if page>0: nav.append(('⬅️',f'q:guests:{mid}:{page-1}'))
        if (page+1)*size < stats['yes']+stats['no']: nav.append(('➡️',f'q:guests:{mid}:{page+1}'))
        return await self.send(uid,text,reply_markup=kb(nav) if nav else None)

    async def meeting_value(self, uid, item, stage, text=None):
        details=json.loads(item['details'])
        if stage=='meeting_recipient':
            details['meeting_recipient']=meeting_name(details.get('meeting_recipient', item['title']) if text is None else text)
            next_stage='meeting_sender'
        elif stage=='meeting_sender':
            profile=await self.db.one('SELECT full_name FROM q_profiles WHERE uid=?',(uid,))
            details['meeting_sender']=meeting_name(details.get('meeting_sender', profile['full_name']) if text is None else text)
            next_stage='meeting_slots'
        elif stage=='meeting_slots':
            details['meeting_slots']=[] if text is None else meeting_slots(text)
            details['meeting_configured']=True
            next_stage='preview'
        else: return
        await self.db.run('UPDATE q_invites SET details=? WHERE id=?',(json.dumps(details,ensure_ascii=False),item['id']))
        if details.get('meeting_direct') and details.get('meeting_recipient'):
            await self.db.run('UPDATE q_invites SET title=?, description=? WHERE id=?', (details['meeting_recipient'], details.get('meeting_sender', '') + (' sizni do‘stona uchrashuvga taklif qiladi.' if details.get('meeting_kind')=='friendship' else ' sizni uchrashuvga taklif qiladi.'), item['id']))
        await self.db.stage(uid,next_stage,item['id'])
        return await self.prompt(uid)

    async def deliver_link(self, q, item):
        if not item['link_sent']:
            sent = await self.show_link(q.from_user.id,item)
            if sent:
                await self.db.run('UPDATE q_invites SET link_sent=1 WHERE id=?',(item['id'],))
                try:
                    await self.bot.edit_message_reply_markup(chat_id=q.from_user.id,
                        message_id=q.message.message_id,reply_markup=None)
                except TelegramAPIError:
                    pass

    async def open_invite(self, uid, token):
        mid = await self.db.claim(token,uid)
        if mid is None:
            await self.send(uid,'Bu taklif ishlatilgan yoki muddati tugagan.')
        elif not self.cfg.webapp_url:
            await self.send(uid,'Sahifa hozir ishlamayapti. Keyinroq havolani qayta oching.')
        else:
            rows=[[self.web_button('Taklifni ochish',mid)]]
            if self.free: rows.append([InlineKeyboardButton(text='Men ham taklifnoma yarataman',callback_data='q:mine')])
            await self.send(uid,'Siz uchun taklif bor.',reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

    async def message(self, m):
        uid = m.from_user.id
        known = not self.free or await self.db.one('SELECT 1 FROM q_profiles WHERE uid=?',(uid,))
        await self.db.profile(m.from_user)
        user = await self.db.one('SELECT * FROM users WHERE tg_id=?',(uid,))
        if user['is_blocked']: return
        text = (m.text or '').strip()
        cmd = text.split(maxsplit=1)[0].split('@')[0] if text else ''
        if cmd=='/start':
            parts=text.split(maxsplit=1)
            if len(parts)>1 and parts[1].startswith('i_'):
                return await self.open_invite(uid,parts[1][2:])
            if self.free and len(parts)>1:
                # g_<id>: guest page button; s_<name>: advert or partner link.
                if parts[1].startswith('g_'):
                    await self.db.add_source(uid,'mehmon')
                    if await self.admin(): return await self.type_menu(uid)
                elif not known and re.fullmatch(r's_[A-Za-z0-9_-]{1,32}',parts[1]):
                    await self.db.add_source(uid,parts[1][2:])
            if await self.db.one('SELECT uid FROM q_suggestion_drafts WHERE uid=?',(uid,)):
                return await self.send(uid,'Taklifingizni matn ko‘rinishida yuboring. Bekor qilish: /cancel')
            # A spent sender permission must not prevent recovery of a created link.
            unsent=await self.db.one("SELECT * FROM q_invites WHERE sender=? AND status='ready' AND link_sent=0 ORDER BY id DESC LIMIT 1",(uid,))
            if unsent:
                sent=await self.show_link(uid,unsent)
                if sent: await self.db.run('UPDATE q_invites SET link_sent=1 WHERE id=?',(unsent['id'],))
                return
            return await self.home(uid)
        if cmd=='/check': return await self.select_type(uid)
        if cmd=='/guests': return await self.guests(uid)
        if m.contact: return await self.contact(m)
        if cmd=='/admin' and uid==await self.admin(): return await self.home(uid)
        if cmd in ('/taklif','/fikr'):
            profile=await self.db.one('SELECT phone_hash FROM q_profiles WHERE uid=?',(uid,))
            if self.free:
                waiting=await self.db.one("SELECT count(*) AS n FROM q_suggestions WHERE uid=? AND status='pending'",(uid,))
                if waiting['n']>=3: return await self.send(uid,'Avvalgi fikrlaringiz ko‘rib chiqilmoqda.')
            elif not profile or not profile['phone_hash']:
                return await self.send(uid,'Avval /start orqali ro‘yxatdan o‘ting va telefon raqamingizni tasdiqlang.')
            await self.db.run('INSERT OR IGNORE INTO q_suggestion_drafts VALUES(?)',(uid,))
            return await self.send(uid,'Taklifingizni matn ko‘rinishida yuboring. Bekor qilish: /cancel')
        if cmd=='/cancel' and await self.db.one('SELECT uid FROM q_suggestion_drafts WHERE uid=?',(uid,)):
            await self.db.run('DELETE FROM q_suggestion_drafts WHERE uid=?',(uid,))
            return await self.send(uid,'Taklif yozish bekor qilindi.')
        if await self.db.one('SELECT uid FROM q_suggestion_drafts WHERE uid=?',(uid,)):
            if not text or cmd.startswith('/') or len(text)>2000:
                return await self.send(uid,'Taklifni 1–2000 belgili matn sifatida yuboring.')
            async with self.db.connect(True) as connection:
                result=await connection.execute('INSERT INTO q_suggestions(uid,body,created_at) VALUES(?,?,?)',(uid,text,time.time()))
                suggestion_id=result.lastrowid
                await connection.execute('DELETE FROM q_suggestion_drafts WHERE uid=?',(uid,))
            await self.notify_suggestion(suggestion_id)
            suggestion=await self.db.one('SELECT admin_notified FROM q_suggestions WHERE id=?',(suggestion_id,))
            return await self.send(uid,'Taklifingiz adminga yuborildi.' if suggestion['admin_notified'] else 'Taklifingiz saqlandi; adminga qayta yuboriladi.')
        if cmd=='/cancel' and await self.is_sender(uid):
            return await self.cancel_draft(uid)
        if not await self.is_sender(uid): return
        flow = await self.db.flow(uid)
        if not flow: return await self.home(uid)
        if flow['stage']=='phone': return await self.choose_phone(uid,text)
        item = await self.db.invite(flow['invite_id'])
        if not item or item['status']!='draft': return await self.home(uid)
        if flow['stage'].startswith('meeting_'):
            try: return await self.meeting_value(uid,item,flow['stage'],text)
            except ValueError as exc: return await self.send(uid,esc(str(exc)))
        if flow['stage'] in ('gift_code','gift_music'):
            details=json.loads(item['details'])
            try:
                if flow['stage']=='gift_code':
                    details['gift_code_hash']=await asyncio.to_thread(code_hash,text)
                    next_stage='gift_music'
                else:
                    details['gift_music_url']=music_url(text)
                    details['gift_configured']=True
                    next_stage='preview'
            except ValueError as exc:
                return await self.send(uid,esc(exc))
            await self.db.run('UPDATE q_invites SET details=? WHERE id=?',(json.dumps(details,ensure_ascii=False),item['id']))
            await self.db.stage(uid,next_stage,item['id'])
            return await self.prompt(uid)
        if flow['stage'] in ('wedding_design','wedding_form'): return await self.prompt(uid)
        if flow['stage'].startswith(('wedding_', 'wededit_')):
            field=flow['stage'].split('_',1)[1]
            try:
                if not text or cmd.startswith('/'): raise ValueError('Ma’lumotni matn shaklida kiriting.')
                value=validate_field(field,text)
            except ValueError as exc:
                return await self.send(uid,esc(exc))
            details=json.loads(item['details'])
            details[field]=value
            fields=EVENTS[event_of(details)]['fields']
            if field not in fields: return await self.prompt(uid)
            title=card_title(details)
            await self.db.run('UPDATE q_invites SET details=?,title=? WHERE id=?',(json.dumps(details,ensure_ascii=False),title,item['id']))
            next_index=fields.index(field)+1
            next_stage = 'preview' if flow['stage'].startswith('wededit_') else ('wedding_'+fields[next_index] if next_index<len(fields) else 'preview')
            await self.db.stage(uid,next_stage,item['id'])
            return await self.prompt(uid)
        stage=flow['stage']
        if item['type']=='ceremony' and not getattr(self.cfg,'enable_ceremony',False): return await self.prompt(uid)
        if item['type']=='ceremony' and stage in ('c_title','c_date','c_time','c_address','c_map','c_program','c_note'):
            if not text or cmd.startswith('/'):
                return await self.send(uid,'Ma’lumotni matn ko‘rinishida yuboring.')
            if stage=='c_title':
                if len(text)>120: return await self.send(uid,'Sarlavha 1–120 belgidan iborat bo‘lsin.')
                await self.db.run('UPDATE q_invites SET title=? WHERE id=?',(text,item['id']))
            else:
                field={'c_date':'date','c_time':'time','c_address':'address','c_map':'map_url','c_program':'program','c_note':'note'}[stage]
                value=[line.strip() for line in text.splitlines() if line.strip()] if stage=='c_program' else text
                if not await self.db.update_ceremony_details(item['id'],uid,{field:value}):
                    return await self.send(uid,'Ma’lumot noto‘g‘ri yoki belgilangan chegaradan oshgan. Qayta kiriting.')
                if stage=='c_note': await self.db.run('UPDATE q_invites SET description=? WHERE id=?',(text,item['id']))
            await self.db.stage(uid,CEREMONY_STAGES[CEREMONY_STAGES.index(stage)+1],item['id'])
            return await self.prompt(uid)
        if stage in ('media','c_media'):
            media, kind = (select_photo(m.photo), 'photo') if m.photo else (m.video,'video') if m.video else (m.video_note,'video_note') if m.video_note else (None,None)
            if not media:
                return await self.prompt(uid)
            if kind!='photo' and media.duration>60:
                return await self.send(uid,'Video 1 daqiqadan oshmasin. Qisqaroq video yuboring.')
            if kind=='video' and m.video.mime_type not in (None,'video/mp4'):
                return await self.send(uid,'Videoni MP4 formatida yuboring.')
            size=media.file_size
            if size is None:
                size=(await self.bot.get_file(media.file_id)).file_size
            if size is None or size>MAX_MEDIA:
                return await self.send(uid,'Fayl 20 MB dan oshmasin. Kichikroq fayl yuboring.')
            await self.db.run('UPDATE q_invites SET media_kind=?,file_id=? WHERE id=?',(kind,media.file_id,item['id']))
            await self.db.stage(uid,'c_layout' if stage=='c_media' else 'title',item['id'])
            return await self.prompt(uid)
        if flow['stage'] in ('title','description'):
            limit=120 if flow['stage']=='title' else 2000
            if not text or cmd.startswith('/') or len(text)>limit:
                return await self.send(uid,f'Matn 1–{limit} belgidan iborat bo‘lsin.')
            column=flow['stage']
            await self.db.run(f'UPDATE q_invites SET {column}=? WHERE id=?',(text,item['id']))
            await self.db.stage(uid,'description' if column=='title' else 'layout',item['id'])
            return await self.prompt(uid)
        return await self.prompt(uid)

    async def type_menu(self, uid):
        if await self.db.flow(uid): return await self.prompt(uid)
        rows=[[(f"{event['emoji']} {event['label']}",f'q:{kind}')] for kind,event in EVENTS.items()]+[[('🎉 Do‘stona yoki sevgi taklifi','q:fun')]]
        if getattr(self.cfg,'enable_ceremony',False): rows.append([('📋 Boshqa marosimlar','q:check')])
        rows.append([('Orqaga','q:home')])
        return await self.send(uid,'<b>Nimaga taklif qilasiz?</b>',reply_markup=kb(*rows))

    async def fun_menu(self, uid):
        back = 'q:home' if await self.db.flow(uid) else 'q:choose'
        return await self.send(uid, '<b>Ko‘ngilochar — yo‘nalishni tanlang:</b>\nDo‘st bilan yaxshi vaqt yoki sevgan insoningiz bilan uchrashuv.',
                               reply_markup=kb([('🤝 Do‘stona','q:friendship')],[('❤️ Sevgi','q:love')],[('Orqaga',back)]))

    async def callback(self, q):
        uid=q.from_user.id
        await self.db.profile(q.from_user)
        await self.bot.answer_callback_query(q.id)
        user=await self.db.one('SELECT is_blocked FROM users WHERE tg_id=?',(uid,))
        if user['is_blocked']: return
        parts=(q.data or '').split(':')
        if len(parts)<2 or parts[0]!='q': return await self.home(uid)
        action=parts[1]
        if action=='home':
            await self.db.run("DELETE FROM q_flows WHERE uid=? AND stage='phone'",(uid,))
            return await self.home(uid)
        if action=='help': return await self.send(uid,'Taklif yaratish: “Taklif yaratish”ni bosing.\nRasm ixtiyoriy.\nIsmni qoldiring yoki o‘zgartiring.\nMatnni yozib, tasdiqlang.',reply_markup=kb([('Orqaga','q:home')]))
        if action=='settings': return await self.settings_report(uid)
        if action=='reportusers' and len(parts)==3 and parts[2].isascii() and parts[2].isdigit() and len(parts[2])<=8:
            return await self.report_users(uid,int(parts[2]))
        if action=='admin': return await self.admin_menu(uid)
        if action=='mine' and self.free:
            await self.db.add_source(uid,'mehmon')
            return await self.type_menu(uid)
        if action=='continue':
            flow=await self.db.flow(uid)
            return await self.prompt(uid) if flow and await self.is_sender(uid) else await self.home(uid)
        if action in ('choose','ceremony','banquet','wedding','birthday','sunnat','fun','friendship','love'):
            if not await self.is_sender(uid): return await self.home(uid)
            flow=await self.db.flow(uid)
            if flow and not (action in ('fun','friendship','love') and flow['stage']=='meeting_recipient'):
                return await self.prompt(uid)
            if action=='fun':
                return await self.fun_menu(uid)
            if action=='choose' and self.free: return await self.type_menu(uid)
            if action=='choose':
                rows=[[('💐 To‘y va marosimlar','q:ceremony')],[('🎉 Ko‘ngilochar','q:fun')]]
                if getattr(self.cfg,'enable_ceremony',False): rows.append([('📋 Marosim va javoblar','q:check')])
                rows.append([('Orqaga','q:home')])
                return await self.send(uid,'<b>Taklif turini tanlang:</b>',reply_markup=kb(*rows))
            if action=='ceremony':
                return await self.send(uid,'<b>Marosim turini tanlang:</b>',reply_markup=kb(*[[(f"{event['emoji']} {event['label']}",f'q:{kind}')] for kind,event in EVENTS.items()],[('Orqaga','q:choose')]))
            if action=='banquet':
                return await self.send(uid,'Banket, jumladan tug‘ilgan kun taklifnomalari, keyingi bosqichda qo‘shiladi.',reply_markup=kb([('Orqaga','q:ceremony')]))
            mid = flow['invite_id'] if flow else await (self.db.begin(uid,'wedding',action) if action in EVENTS else self.db.begin(uid,'fun'))
            if action in ('friendship','love') and mid:
                await self.db.run("UPDATE q_invites SET design='meeting', title='', description='Uchrashuvga taklif', details=? WHERE id=?",
                                  (json.dumps({'meeting_direct': True, 'meeting_kind': action}), mid))
                await self.db.stage(uid,'meeting_recipient',mid)
            return await self.prompt(uid)
        if action=='invites' and len(parts)==3 and parts[2].isdigit(): return await self.invite_list(uid,int(parts[2]))
        if action=='invites': return await self.invite_list(uid)
        if action=='invite' and len(parts)==3 and parts[2].isdigit():
            item=await self.db.one('SELECT * FROM q_invites WHERE id=? AND sender=? AND status!=\'draft\'',(int(parts[2]),uid))
            if not item: return await self.home(uid)
            rows=[[('Havolani qayta yuborish','q:resend:'+str(item['id']))],[('Orqaga','q:invites')]]
            extra=[]
            count=''
            if item['type']=='wedding':
                stats=await self.db.one('SELECT COUNT(*) AS count FROM q_wedding_guests WHERE invite_id=? AND viewed_at IS NOT NULL',(item['id'],))
                count=f'\nKo‘rganlar: <b>{stats["count"]} kishi</b>'
                answers=await self.db.one('SELECT COALESCE(SUM(CASE WHEN attending=1 THEN guests ELSE 0 END),0) yes,COALESCE(SUM(attending=0),0) no FROM q_rsvps WHERE invite_id=?',(item['id'],))
                count+=f'\nKeladi: <b>{answers["yes"]} kishi</b>\nKela olmaydi: <b>{answers["no"]}</b>'
                rows.insert(0,[('Mehmonlar ro‘yxati',f'q:guests:{item["id"]}:0')])
                if self.free and self.cfg.webapp_url and item['status']=='ready' and item['expires_at']>time.time():
                    extra=[[self.web_button('Ma’lumotni tahrirlash',item['id'],form=True)]]
            markup=InlineKeyboardMarkup(inline_keyboard=extra+kb(*rows).inline_keyboard)
            return await self.send(uid,f'<b>{esc(item["title"])}</b>{count}',reply_markup=markup)
        if action=='resend' and len(parts)==3 and parts[2].isdigit():
            item=await self.db.one('SELECT * FROM q_invites WHERE id=? AND sender=? AND status!=\'draft\'',(int(parts[2]),uid))
            if not item: return await self.home(uid)
            return await self.show_link(uid,item)
        if action=='back':
            flow=await self.db.flow(uid)
            previous={'title':'media','description':'title','preview':'description','gift_code':'preview','gift_music':'gift_code',
                      'meeting_recipient':'preview','meeting_sender':'meeting_recipient','meeting_slots':'meeting_sender'}
            if flow and flow['invite_id']:
                current=await self.db.invite(flow['invite_id'])
                fields=EVENTS[event_of(current['details']) if current else 'wedding']['fields']
                if current and json.loads(current['details']).get('meeting_direct'):
                    if flow['stage']=='meeting_recipient': return await self.fun_menu(uid)
                    if flow['stage']=='preview':
                        await self.db.stage(uid,'meeting_slots',current['id'])
                        return await self.prompt(uid)
                if current and current['type']=='wedding' and flow['stage'].startswith('wededit_'):
                    await self.db.stage(uid,'preview',flow['invite_id'])
                    return await self.prompt(uid)
                if current and current['type']=='wedding' and self.free and flow['stage'] in ('wedding_design','wedding_form','wedding_'+fields[0]):
                    if flow['stage']=='wedding_design':
                        await self.cancel_draft(uid,quiet=True)
                        return await self.type_menu(uid)
                    earlier='wedding_form' if flow['stage']=='wedding_'+fields[0] and self.cfg.webapp_url else 'wedding_design'
                    await self.db.stage(uid,earlier,flow['invite_id'])
                    return await self.prompt(uid)
                if current and current['type']=='wedding':
                    stages=['wedding_'+field for field in fields]+['preview']
                    index=stages.index(flow['stage']) if flow['stage'] in stages else 0
                    if index: await self.db.stage(uid,stages[index-1],flow['invite_id']); return await self.prompt(uid)
                    return await self.home(uid)
            if flow and flow['stage'] in previous:
                await self.db.stage(uid,previous[flow['stage']],flow['invite_id'])
                return await self.prompt(uid)
            return await self.home(uid)
        if action=='cancel':
            return await self.cancel_draft(uid)
        if not getattr(self.cfg,'enable_ceremony',False):
            if (action=='ctype' and len(parts)==4 and parts[3]=='ceremony') or action in ('cevent','clayout','cdesign','cshare','cback','cskip'):
                return await self.send(uid,'Marosim yaratish vaqtincha o‘chirilgan.')
            if action=='confirm' and len(parts)==3 and parts[2].isdigit():
                draft=await self.db.invite(int(parts[2]))
                if draft and draft['sender']==uid and draft['type']=='ceremony' and draft['status']=='draft':
                    return await self.send(uid,'Marosim yaratish vaqtincha o‘chirilgan.')
        if action=='check': return await self.select_type(uid)
        if action=='guests' and len(parts)==4 and parts[2].isdigit() and parts[3].isdigit(): return await self.guests(uid,int(parts[2]),int(parts[3]))
        if action=='glist' and len(parts)==3 and parts[2].isdigit(): return await self.guests(uid,page=int(parts[2]))
        if action=='request': return await self.request_sender(uid)
        if action=='quota' and len(parts)==3 and parts[2] in ('1','10','30'):
            row=await self.db.sender_request(uid,int(parts[2]))
            if row:
                await self.notify_sender_request(row['id'])
                notified=await self.db.one('SELECT admin_notified FROM q_sender_requests WHERE id=?',(row['id'],))
                text='So‘rovingiz adminga yuborildi. Admin tasdiqlasa, ishni boshlaymiz.' if notified['admin_notified'] else 'So‘rovingiz saqlandi; adminga qayta yuboriladi.'
                return await self.send(uid,text)
            return await self.send(uid,'Avval /start orqali ro‘yxatdan o‘ting yoki avvalgi so‘rovingiz javobini kuting.')
        if action=='later': return await self.send(uid,'Tushunarli. Kerak bo‘lsa /start bosing.')
        if action=='contact': return await self.contact_prompt(uid)
        if action in ('approve','deny','requests','ideas','idea_yes','idea_no'):
            if uid!=await self.admin(): return
            if action=='ideas':
                rows=await self.db.all("SELECT id FROM q_suggestions WHERE status='pending' ORDER BY id LIMIT 20")
                if not rows: return await self.send(uid,'Kutilayotgan takliflar yo‘q.')
                for row in rows: await self.notify_suggestion(row['id'],force=True)
                return
            if action in ('idea_yes','idea_no') and len(parts)==3 and parts[2].isdigit():
                suggestion_id=int(parts[2])
                result=await self.db.decide_suggestion(suggestion_id,uid,action=='idea_yes')
                if result is None: return await self.send(uid,'Taklif avval ko‘rib chiqilgan yoki ruxsat berib bo‘lmaydi.')
                await self.notify_suggestion(suggestion_id)
                await self.send(uid,'Taklif ko‘rib chiqildi.')
                try: await self.bot.edit_message_reply_markup(chat_id=uid,message_id=q.message.message_id,reply_markup=None)
                except TelegramAPIError: pass
                return
            if action=='requests':
                rows=await self.db.all("SELECT id FROM q_sender_requests WHERE status='pending' ORDER BY id LIMIT 20")
                if not rows: return await self.send(uid,'Kutilayotgan sender so‘rovlari yo‘q.')
                for row in rows: await self.notify_sender_request(row['id'],force=True)
                return
            if len(parts)==3 and parts[2].isdigit():
                return await self.decide_sender(q,int(parts[2]),action=='approve')
            return
        if action=='confirm' and len(parts)==3 and parts[2].isdigit():
            item=await self.db.invite(int(parts[2]))
            if item and item['sender']==uid and item['status']!='draft':
                return await self.deliver_link(q,item)
        if action=='new' and not await self.is_sender(uid): return await self.home(uid)
        if not await self.is_sender(uid): return
        if action=='home':
            if uid==await self.admin():
                # Leave an unfinished invitation resumable, but leave phone entry.
                await self.db.run("DELETE FROM q_flows WHERE uid=? AND stage='phone'",(uid,))
            return await self.home(uid)
        if action in ('self','phone'):
            if uid!=await self.admin(): return
            if action=='phone':
                await self.db.stage(uid,'phone')
            else:
                await self.db.run("DELETE FROM q_flows WHERE uid=? AND stage='phone'",(uid,))
                await self.db.begin(uid)
            return await self.prompt(uid)
        if action=='new':
            await self.db.begin(uid)
            return await self.prompt(uid)
        if action in ('ctype','cevent','clayout','cdesign','cshare') and len(parts)==4 and parts[2].isdigit():
            mid=int(parts[2]); item=await self.db.invite(mid); flow=await self.db.flow(uid)
            if not item or item['sender']!=uid or item['status']!='draft' or not flow or flow['invite_id']!=mid: return
            choice=parts[3]
            if action=='ctype' and flow['stage']=='type' and choice in ('fun','ceremony'):
                if item['type']!=choice:
                    await self.db.run('UPDATE q_invites SET type=?,design=?,details=?,description=?,share_mode=? WHERE id=?',
                        (choice,'nafis' if choice=='ceremony' else 'classic','{}','', 'open' if choice=='ceremony' else 'single',mid))
                elif choice=='ceremony' and not valid_design(item['design'],'ceremony'):
                    await self.db.run("UPDATE q_invites SET design='nafis' WHERE id=?",(mid,))
                await self.db.stage(uid,'c_kind' if choice=='ceremony' else 'media',mid)
            elif item['type']=='ceremony' and action=='cevent' and flow['stage']=='c_kind' and choice in EVENT_KINDS:
                if not await self.db.update_ceremony_details(mid,uid,{'event_kind':choice}): return
                await self.db.stage(uid,'c_title',mid)
            elif item['type']=='ceremony' and action=='clayout' and flow['stage']=='c_layout' and choice in ('top','center','bottom'):
                if not await self.db.update_ceremony_details(mid,uid,{'layout':{'text_position':choice}}): return
                await self.db.stage(uid,'c_design',mid)
            elif item['type']=='ceremony' and action=='cdesign' and flow['stage']=='c_design' and valid_design(choice,'ceremony'):
                await self.db.run('UPDATE q_invites SET design=? WHERE id=?',(choice,mid))
                await self.db.stage(uid,'c_share',mid)
            elif item['type']=='ceremony' and action=='cshare' and flow['stage']=='c_share' and choice in ('open','single'):
                await self.db.run('UPDATE q_invites SET share_mode=? WHERE id=?',(choice,mid))
                await self.db.stage(uid,'c_preview',mid)
            else: return
            return await self.prompt(uid)
        if action in ('cback','cskip','ccancel','leave') and len(parts)==3 and parts[2].isdigit():
            mid=int(parts[2]); item=await self.db.invite(mid); flow=await self.db.flow(uid)
            if not item or item['sender']!=uid or item['status']!='draft' or not flow or flow['invite_id']!=mid: return
            if action=='ccancel': return await self.cancel_draft(uid)
            if action=='leave' and flow['stage']=='type':
                if uid==await self.admin(): return await self.home(uid)
                return await self.send(uid,'Qoralama saqlandi. Davom etish uchun /start bosing.')
            if item['type']!='ceremony' or flow['stage'] not in CEREMONY_STAGES: return
            stage=flow['stage']
            if action=='cback':
                index=CEREMONY_STAGES.index(stage)
                await self.db.stage(uid,CEREMONY_STAGES[index-1] if index else 'type',mid)
            elif action=='cskip' and stage in ('c_map','c_program','c_media'):
                if stage=='c_media': await self.db.run("UPDATE q_invites SET media_kind='none',file_id='' WHERE id=?",(mid,))
                else: await self.db.update_ceremony_details(mid,uid,{'map_url':''} if stage=='c_map' else {'program':[]})
                await self.db.stage(uid,CEREMONY_STAGES[CEREMONY_STAGES.index(stage)+1],mid)
            else: return
            return await self.prompt(uid)
        if action=='layout' and len(parts)==4 and parts[2].isdigit():
            mid=int(parts[2])
            item=await self.db.invite(mid)
            flow=await self.db.flow(uid)
            if not item or item['sender']!=uid or item['status']!='draft' or not flow or flow['invite_id']!=mid or flow['stage']!='layout': return
            if parts[3] not in ('top','center','bottom'): return
            details=parse_details(item['details'])
            if details is None: return await self.send(uid,'Taklif ma’lumotlari noto‘g‘ri.')
            details['layout']={**details.get('layout',{}), 'text_position':parts[3]}
            await self.db.run('UPDATE q_invites SET details=? WHERE id=?',(json.dumps(details,ensure_ascii=False),mid))
            await self.db.stage(uid,'preview',mid)
            return await self.preview(uid,await self.db.invite(mid))
        if action=='style' and len(parts)==4 and parts[2].isdigit():
            mid=int(parts[2])
            item=await self.db.invite(mid)
            flow=await self.db.flow(uid)
            if not item or item['sender']!=uid or item['status']!='draft' or not flow or flow['invite_id']!=mid or flow['stage']!='preview' or not (card_design_ok(parts[3],event_of(item['details'])) if item['type']=='wedding' else valid_design(parts[3], item['type'])): return
            if json.loads(item['details']).get('meeting_direct'): return await self.prompt(uid)
            await self.db.run('UPDATE q_invites SET design=? WHERE id=?',(parts[3],mid))
            if parts[3]==GIFT_DESIGN and not json.loads(item['details']).get('gift_configured'):
                await self.db.stage(uid,'gift_code',mid)
                return await self.prompt(uid)
            if parts[3]=='meeting' and not json.loads(item['details']).get('meeting_configured'):
                await self.db.stage(uid,'meeting_recipient',mid)
                return await self.prompt(uid)
            return await self.preview(uid,await self.db.invite(mid))
        if action=='wpick' and len(parts)==4 and parts[2].isdigit():
            mid=int(parts[2]); item=await self.db.invite(mid); flow=await self.db.flow(uid)
            if not item or item['sender']!=uid or item['status']!='draft' or not flow or flow['invite_id']!=mid or flow['stage']!='wedding_design' or item['type']!='wedding' or not card_design_ok(parts[3],event_of(item['details'])): return
            await self.db.run('UPDATE q_invites SET design=? WHERE id=?',(parts[3],mid))
            await self.db.stage(uid,'preview' if validated_details(item['details']) else 'wedding_form' if self.cfg.webapp_url else 'wedding_'+EVENTS[event_of(item['details'])]['fields'][0],mid)
            return await self.prompt(uid)
        if action=='wedit' and len(parts)==4 and parts[2].isdigit():
            mid=int(parts[2])
            item=await self.db.invite(mid)
            flow=await self.db.flow(uid)
            if not item or item['sender']!=uid or item['status']!='draft' or item['type']!='wedding' or not flow or flow['invite_id']!=mid or flow['stage']!='preview' or parts[3] not in EVENTS[event_of(item['details'])]['fields']: return
            await self.db.stage(uid,'wededit_'+parts[3],mid)
            return await self.prompt(uid)
        if len(parts)!=3 or not parts[2].isdigit(): return
        mid=int(parts[2])
        item=await self.db.invite(mid)
        if not item or item['sender']!=uid: return
        if action=='confirm' and item['status']!='draft':
            return await self.deliver_link(q,item)
        flow=await self.db.flow(uid)
        if not flow or flow['invite_id']!=mid or item['status']!='draft': return
        if action=='wchat' and flow['stage']=='wedding_form':
            await self.db.stage(uid,'wedding_'+EVENTS[event_of(item['details'])]['fields'][0],mid)
            return await self.prompt(uid)
        if action=='design' and flow['stage']=='preview' and item['type']=='wedding' and self.free:
            await self.db.stage(uid,'wedding_design',mid)
            return await self.prompt(uid)
        if action=='meeting' and flow['stage']=='preview' and item['design']=='meeting':
            await self.db.stage(uid,'meeting_recipient',mid)
            return await self.prompt(uid)
        if action=='mskip' and flow['stage'].startswith('meeting_') and item['design']=='meeting':
            try: return await self.meeting_value(uid,item,flow['stage'])
            except ValueError as exc: return await self.send(uid,esc(str(exc)))
        if action=='gift' and flow['stage']=='preview' and item['design']==GIFT_DESIGN:
            await self.db.stage(uid,'gift_code',mid)
            return await self.prompt(uid)
        if action=='gskip' and flow['stage'] in ('gift_code','gift_music') and item['design']==GIFT_DESIGN:
            details=json.loads(item['details'])
            code=flow['stage']=='gift_code'
            details['gift_code_hash' if code else 'gift_music_url']=''
            if not code: details['gift_configured']=True
            await self.db.run('UPDATE q_invites SET details=? WHERE id=?',(json.dumps(details,ensure_ascii=False),mid))
            await self.db.stage(uid,'gift_music' if code else 'preview',mid)
            return await self.prompt(uid)
        if action in ('design','style') and json.loads(item['details']).get('meeting_direct'): return await self.prompt(uid)
        if action=='design' and flow['stage']=='preview':
            choices = [(f"{d['emoji']} {d['label_uz']}", f"q:style:{mid}:{d['id']}")
                       for d in (card_designs(event_of(item['details'])) if item['type']=='wedding' else DESIGNS.values()) if d['type']==item['type']]
            return await self.send(uid,'<b>Taklif dizaynini tanlang:</b>\nTanlagandan so‘ng ko‘rinishini ochib tekshirishingiz mumkin.',reply_markup=kb(
                *(choices[i:i+2] for i in range(0,len(choices),2))))
        if action=='skip' and flow['stage']=='media':
            await self.db.run("UPDATE q_invites SET media_kind='none',file_id='' WHERE id=?",(mid,))
            await self.db.stage(uid,'title',mid)
        elif action=='name' and flow['stage']=='title':
            await self.db.stage(uid,'description',mid)
        elif action=='edit' and flow['stage']=='preview':
            if json.loads(item['details']).get('meeting_direct'):
                await self.db.stage(uid,'meeting_recipient',mid)
                return await self.prompt(uid)
            if item['type']=='wedding':
                event=EVENTS[event_of(item['details'])]
                return await self.send(uid,'Qaysi ma’lumotni tahrirlaymiz?',reply_markup=kb(*[[(label,f'q:wedit:{mid}:{field}')] for label,field in zip(event['short'],event['fields'])]))
            await self.db.stage(uid,'media',mid)
        elif action=='confirm' and flow['stage'] in ('preview','c_preview'):
            if item['design']==GIFT_DESIGN and not json.loads(item['details']).get('gift_configured'):
                await self.db.stage(uid,'gift_code',mid)
                return await self.prompt(uid)
            if item['design']=='meeting' and not json.loads(item['details']).get('meeting_configured'):
                await self.db.stage(uid,'meeting_recipient',mid)
                return await self.prompt(uid)
            if not self.cfg.webapp_url:
                return await self.send(uid,'HTTPS sahifa ishlamayapti. Botni run.py orqali ishga tushiring, keyin tasdiqlang.')
            if self.free and uid!=await self.admin():
                made=await self.db.one('SELECT count(*) AS n FROM q_invites WHERE sender=? AND published_at>?',(uid,time.time()-86400))
                if made['n']>=self.cfg.free_daily_limit:
                    return await self.send(uid,f'24 soatda {self.cfg.free_daily_limit} tagacha taklifnoma yaratish mumkin. Qoralama saqlandi, ertaga davom eting.')
            item=await self.db.publish(mid,uid,self.cfg.ttl)
            if item: return await self.deliver_link(q,item)
            return await self.send(uid,'Taklif ma’lumotlari noto‘g‘ri yoki sana o‘tgan. Orqaga qaytib tekshiring.')
        else: return
        await self.prompt(uid)

    async def guard(self, event, callback=False):
        async with self.lock:
            try:
                if not callback:
                    if not await self.db.run('INSERT OR IGNORE INTO q_seen VALUES(?,?)',(event.from_user.id,event.message_id)):
                        return
                await (self.callback(event) if callback else self.message(event))
            except Exception as exc:
                logging.error('Taklif amali: %s',type(exc).__name__)
                # State persists; /start resumes the current step after delivery errors.
                try:
                    await self.send(event.from_user.id,'Amal tugamadi. Davom etish uchun /start bosing.')
                except TelegramAPIError:
                    pass

def dispatcher(app):
    dp=Dispatcher()
    async def message(m: Message): await app.guard(m)
    async def callback(q: CallbackQuery): await app.guard(q,True)
    dp.message.register(message,F.chat.type=='private')
    dp.callback_query.register(callback,F.message.chat.type=='private')
    return dp

async def main():
    env_file=os.getenv('CONFIG_ENV_FILE')
    cfg=Config.load(env_file) if env_file else Config.load()
    if not cfg.webapp_url:
        raise ValueError('HTTPS sahifa kerak. Botni python run.py orqali ishga tushiring.')
    db=InvitationDB(cfg.db_path)
    await db.init()
    bot=Bot(cfg.token,default=DefaultBotProperties(parse_mode='HTML'))
    async with bot:
        me=await bot.get_me()
        app=App(bot,db,cfg,me.username)
        from webapp import start_web_app
        runner=await start_web_app(app)
        notices = asyncio.create_task(app.acceptance_notifications())
        reminders = asyncio.create_task(app.meeting_notifications())
        try:
            await bot.set_chat_menu_button(menu_button=MenuButtonCommands())
            await bot.set_my_commands([BotCommand(command='start',description='Boshlash yoki davom etish'),BotCommand(command='check',description='Taklif turini tanlash'),BotCommand(command='fikr',description='Fikr yoki g‘oya yuborish'),BotCommand(command='guests',description='Mehmonlar ro‘yxati')])
            await bot.delete_webhook(drop_pending_updates=False)
            app.ready=True
            logging.warning('Minimal taklif boti ishga tushdi: @%s',me.username)
            await dispatcher(app).start_polling(bot,handle_as_tasks=False)
        finally:
            app.ready=False
            reminders.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await reminders
            notices.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await notices
            await runner.cleanup()

if __name__=='__main__':
    logging.basicConfig(level=logging.WARNING,format='%(asctime)s %(levelname)s %(message)s')
    try: asyncio.run(main())
    except (ValueError,TelegramAPIError) as exc:
        print(str(exc) if isinstance(exc,ValueError) else f'Telegram ulanishi: {type(exc).__name__}.')
        raise SystemExit(1)
