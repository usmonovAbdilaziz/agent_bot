"""Bepul rejim: ruxsatsiz yaratish, forma, mehmon javobi, manba hisobi va limit."""
import json
import time
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from config import Config
from test_minimal import n, api
from wedding import EVENTS, UZ_TZ, card_designs, event_of, has_glyph, render_samples, render_wedding, validate_field


@pytest_asyncio.fixture
async def f(n):
    n.cfg.free_mode = n.app.free = n.db.free_mode = True
    n.cfg.free_daily_limit = 10
    n.cfg.webapp_url = 'https://mini.example.test'
    return n


def form(**changes):
    date = (datetime.now(UZ_TZ) + timedelta(days=20)).strftime('%d.%m.%Y')
    return {'groom': 'Farrux', 'bride': 'Nasiba', 'date': date, 'time': '17:00', 'address': 'Qamashi, Shirinabonu'} | changes


async def published(f, api, uid=2):
    await f.msg(uid, '/start')
    await f.cb(uid, 'q:choose')
    await f.cb(uid, 'q:wedding')
    mid = (await f.db.flow(uid))['invite_id']
    await f.cb(uid, f'q:wpick:{mid}:wedding_anor')
    assert (await api('POST', f'/api/invites/{mid}/wedding', uid=uid, json=form()))[0] == 200
    await f.cb(uid, f'q:confirm:{mid}')
    return await f.db.invite(mid)


async def test_stranger_creates_wedding_without_permission(f, api):
    await f.msg(2, '/start')
    assert 'bepul yarating' in f.sent(2)[-1]['text']
    await f.cb(2, 'q:choose')
    await f.cb(2, 'q:wedding')
    mid = (await f.db.flow(2))['invite_id']
    assert f.sent(2, 'sendPhoto')[-1]['caption'].startswith('<b>1/4')
    await f.msg(2, 'kutilmagan matn')
    assert (await f.db.flow(2))['stage'] == 'wedding_design'
    await f.cb(2, f'q:wpick:{mid}:classic')
    assert (await f.db.flow(2))['stage'] == 'wedding_design'
    await f.cb(2, f'q:wpick:{mid}:wedding_anor')
    assert (await f.db.flow(2))['stage'] == 'wedding_form' and 'form=1' in f.sent(2)[-1]['reply_markup']
    assert (await api('GET', f'/api/invites/{mid}', uid=2))[0] == 200
    assert (await api('POST', f'/api/invites/{mid}/wedding', uid=2, json=form()))[0] == 200
    assert '3/4' in f.sent(2)[-1]['text']
    await f.cb(2, f'q:confirm:{mid}')
    item = await f.db.invite(mid)
    assert item['status'] == 'ready' and item['design'] == 'wedding_anor' and item['title'] == 'Farrux & Nasiba'
    assert not await f.db.all('SELECT * FROM q_sender_requests')


async def test_form_rejects_bad_input_and_other_users(f, api):
    item = await published(f, api)
    path = f'/api/invites/{item["id"]}/wedding'
    for bad in (form(date='01.01.2020'), form(time='25:00'), form(groom=' '), {'groom': 'A'}, form(address=5), []):
        assert (await api('POST', path, uid=2, json=bad))[0] == 400
    assert (await api('POST', path, uid=3, json=form()))[0] == 404
    await f.msg(3, f'/start i_{item["token"]}')
    assert (await api('POST', path, uid=3, json=form()))[0] == 404
    assert (await f.db.invite(item['id']))['details'] == item['details']


async def test_published_wedding_edit_keeps_link_and_moves_expiry(f, api):
    item = await published(f, api)
    later = (datetime.now(UZ_TZ) + timedelta(days=40)).strftime('%d.%m.%Y')
    assert (await api('POST', f'/api/invites/{item["id"]}/wedding', uid=2, json=form(date=later)))[0] == 200
    fresh = await f.db.invite(item['id'])
    assert fresh['token'] == item['token'] and fresh['status'] == 'ready' and fresh['expires_at'] > item['expires_at']
    assert not await f.db.flow(2)


async def test_guest_answers_and_host_sees_them(f, api):
    item = await published(f, api)
    path = f'/api/invites/{item["id"]}/rsvp'
    assert (await api('POST', path, uid=3, json={'attending': 1, 'guests': 3}))[0] == 404
    for uid, answer in ((3, {'attending': 1, 'guests': 3}), (4, {'attending': 0, 'guests': 0})):
        await f.msg(uid, f'/start i_{item["token"]}')
        assert (await api('POST', path, uid=uid, json=answer))[0] == 200
    assert (await api('POST', path, uid=2, json={'attending': 1, 'guests': 1}))[0] == 403
    data = (await api('GET', f'/api/invites/{item["id"]}', uid=3))[1]
    assert data['rsvp']['guests'] == 3 and data['create_url'].endswith(f'start=g_{item["id"]}')
    assert (await api('GET', f'/api/invites/{item["id"]}', uid=2))[1]['create_url'] == ''
    await f.cb(2, f'q:invite:{item["id"]}')
    assert 'Keladi: <b>3 kishi</b>' in f.sent(2)[-1]['text'] and 'Kela olmaydi: <b>1</b>' in f.sent(2)[-1]['text']
    await f.cb(2, f'q:guests:{item["id"]}:0')
    assert 'jami 3 kishi' in f.sent(2)[-1]['text']


async def test_guest_becomes_creator_and_source_is_reported(f, api):
    item = await published(f, api)
    await f.msg(3, f'/start i_{item["token"]}')
    assert 'q:mine' in f.sent(3)[-1]['reply_markup']
    await f.cb(3, 'q:mine')
    assert 'Nimaga taklif' in f.sent(3)[-1]['text']
    await f.msg(3, f'/start g_{item["id"]}')
    await published(f, api, uid=3)
    await f.msg(77, '/start s_insta')
    await f.msg(77, '/start s_boshqa')
    await f.msg(2, f'/start g_{item["id"]}')  # already a creator, not a conversion
    assert {(r['uid'], r['source']) for r in await f.db.all('SELECT * FROM q_sources')} == {(3, 'mehmon'), (77, 'insta')}
    await f.cb(1, 'q:settings')
    assert 'mehmon · 1 / 1' in f.sent(1)[-1]['text'] and 'insta · 1 / 0' in f.sent(1)[-1]['text']


async def test_daily_limit_keeps_draft_and_admin_is_exempt(f, api):
    f.cfg.free_daily_limit = 1
    await published(f, api)
    assert (await published(f, api))['status'] == 'draft'
    assert '24 soatda 1' in f.sent(2)[-1]['text']
    await f.db.run('UPDATE q_invites SET published_at=? WHERE sender=2 AND token IS NOT NULL', (time.time() - 90000,))
    mid = (await f.db.flow(2))['invite_id']
    await f.cb(2, f'q:confirm:{mid}')
    assert (await f.db.invite(mid))['status'] == 'ready'
    for _ in range(2): assert (await published(f, api, uid=1))['status'] == 'ready'


async def test_back_steps_design_change_and_chat_entry(f, api):
    await f.msg(2, '/start')
    await f.cb(2, 'q:wedding')
    mid = (await f.db.flow(2))['invite_id']
    await f.cb(2, f'q:wpick:{mid}:wedding_floral')
    await f.cb(2, f'q:wchat:{mid}')
    assert (await f.db.flow(2))['stage'] == 'wedding_groom'
    for stage in ('wedding_form', 'wedding_design'):
        await f.cb(2, 'q:back')
        assert (await f.db.flow(2))['stage'] == stage
    await f.cb(2, f'q:wpick:{mid}:wedding_floral')
    await f.cb(2, f'q:wchat:{mid}')
    for value in form().values(): await f.msg(2, value)
    assert (await f.db.flow(2))['stage'] == 'preview'
    await f.cb(2, f'q:design:{mid}')
    await f.cb(2, f'q:wpick:{mid}:wedding_classic')
    assert (await f.db.flow(2))['stage'] == 'preview' and (await f.db.invite(mid))['design'] == 'wedding_classic'
    await f.cb(2, f'q:design:{mid}')
    await f.cb(2, 'q:back')
    assert (await f.db.flow(2)) is None or (await f.db.flow(2))['stage'] == 'preview'


async def test_paid_mode_still_requires_permission_and_credits_survive(f, api):
    await f.msg(2, '/start')
    await f.db.run('INSERT INTO q_senders(uid) VALUES(2)')
    await f.db.run('INSERT INTO q_sender_credits(uid,remaining) VALUES(2,3)')
    await published(f, api)
    assert (await f.db.one('SELECT remaining FROM q_sender_credits WHERE uid=2'))['remaining'] == 3
    f.cfg.free_mode = f.app.free = f.db.free_mode = False
    await f.msg(3, '/start')
    await f.cb(3, 'q:wedding')
    assert not await f.db.flow(3)


async def test_ideas_do_not_need_phone_and_are_limited(f):
    for i in range(3):
        await f.msg(2, '/fikr')
        await f.msg(2, f'Fikr {i}')
    await f.msg(2, '/fikr')
    assert 'ko‘rib chiqilmoqda' in f.sent(2)[-1]['text']
    assert len(await f.db.all('SELECT * FROM q_suggestions')) == 3


def test_config_defaults_to_free(monkeypatch, tmp_path):
    env = tmp_path / '.env'
    env.write_text('')
    monkeypatch.setenv('BOT_TOKEN', '1:x'); monkeypatch.setenv('ADMIN_PHONE', '998900000000')
    monkeypatch.delenv('FREE_MODE', raising=False)
    assert Config.load(env).free_mode is True
    monkeypatch.setenv('FREE_MODE', 'false')
    assert Config.load(env).free_mode is False
    monkeypatch.setenv('FREE_DAILY_LIMIT', '0')
    with pytest.raises(ValueError): Config.load(env)


def test_samples_and_uzbek_cyrillic_fallback():
    assert render_samples()[:2] == b'\xff\xd8'
    assert has_glyph('S') and has_glyph('‘') and not has_glyph('Қ')


async def test_wedding_guest_list_shows_ten_per_page(f, api):
    item = await published(f, api)
    for uid in range(100, 112):
        await f.db.run('INSERT INTO q_rsvps(invite_id,telegram_user_id,attending,guests,responded_at,receiver_name,notice_status) VALUES(?,?,1,10,?,?,?)',
                       (item['id'], uid, uid, '&' * 200, 'sent'))
    await f.cb(2, f'q:guests:{item["id"]}:0')
    first = f.sent(2)[-1]
    assert first['text'].count('Kelaman —') == 10 and f'q:guests:{item["id"]}:1' in first['reply_markup']
    await f.cb(2, f'q:guests:{item["id"]}:1')
    assert f.sent(2)[-1]['text'].count('Kelaman —') == 2


KINDS = {'birthday': ('birthday_balloons', {'name': 'Madina', 'age': '7'}, 'Madina — tug‘ilgan kun'),
         'sunnat': ('sunnat_doppi', {'name': 'Ali va Vali', 'host': 'Karimovlar oilasi'}, 'Ali va Vali — sunnat to‘yi')}


def kind_form(own, **changes):
    values = form()
    del values['groom'], values['bride']
    return own | values | changes


@pytest.mark.parametrize('kind', KINDS)
async def test_other_kinds_reach_guest_through_form(f, api, kind):
    design, own, title = KINDS[kind]
    await f.msg(2, '/start')
    await f.cb(2, 'q:choose')
    assert all(f'q:{key}' in f.sent(2)[-1]['reply_markup'] for key in ('wedding', 'birthday', 'sunnat'))
    await f.cb(2, f'q:{kind}')
    mid = (await f.db.flow(2))['invite_id']
    markup = f.sent(2, 'sendPhoto')[-1]['reply_markup']
    assert design in markup and 'wedding_anor' not in markup
    await f.cb(2, f'q:wpick:{mid}:wedding_anor')  # a design of another kind
    assert (await f.db.flow(2))['stage'] == 'wedding_design'
    await f.cb(2, f'q:wpick:{mid}:{design}')
    status, draft = await api('GET', f'/api/invites/{mid}', uid=2)
    assert status == 200 and draft['details']['event'] == kind
    path = f'/api/invites/{mid}/wedding'
    assert (await api('POST', path, uid=2, json=form()))[0] == 400
    assert (await api('POST', path, uid=2, json=kind_form(own, event='wedding')))[0] == 200
    await f.cb(2, f'q:confirm:{mid}')
    item = await f.db.invite(mid)
    assert item['status'] == 'ready' and item['title'] == title and json.loads(item['details'])['event'] == kind
    await f.msg(3, f'/start i_{item["token"]}')
    detail = (await api('GET', f'/api/invites/{mid}', uid=3))[1]
    assert detail['design'] == design and detail['details']['name'] == own['name']
    assert (await api('GET', f'/api/invites/{mid}/wedding-image', uid=3))[0] == 200
    assert (await api('POST', f'/api/invites/{mid}/rsvp', uid=3, json={'attending': 1, 'guests': 2}))[0] == 200
    assert (await api('POST', path, uid=2, json=kind_form(own, time='19:30')))[0] == 200
    assert json.loads((await f.db.invite(mid))['details']) == kind_form(own, time='19:30', event=kind)


@pytest.mark.parametrize('kind', KINDS)
async def test_other_kinds_in_chat_back_and_edit(f, kind):
    design, own, _ = KINDS[kind]
    first, second = own
    await f.msg(2, '/start')
    await f.cb(2, f'q:{kind}')
    mid = (await f.db.flow(2))['invite_id']
    await f.cb(2, f'q:wpick:{mid}:{design}')
    await f.cb(2, f'q:wchat:{mid}')
    assert (await f.db.flow(2))['stage'] == f'wedding_{first}'
    await f.cb(2, 'q:back')
    assert (await f.db.flow(2))['stage'] == 'wedding_form'
    await f.cb(2, f'q:wchat:{mid}')
    await f.msg(2, own[first])
    await f.cb(2, 'q:back')
    assert (await f.db.flow(2))['stage'] == f'wedding_{first}'
    for value in kind_form(own).values(): await f.msg(2, value)
    assert (await f.db.flow(2))['stage'] == 'preview'
    await f.cb(2, f'q:style:{mid}:wedding_floral')
    assert (await f.db.invite(mid))['design'] == design
    await f.cb(2, f'q:wedit:{mid}:groom')
    assert (await f.db.flow(2))['stage'] == 'preview'
    await f.cb(2, f'q:wedit:{mid}:{second}')
    await f.msg(2, '30')
    assert json.loads((await f.db.invite(mid))['details'])[second] == '30'


async def test_kinds_survive_paid_mode(f):
    await f.msg(2, '/start')
    f.cfg.free_mode = f.app.free = f.db.free_mode = False
    await f.db.run('INSERT INTO q_senders(uid) VALUES(2)')
    await f.db.run('INSERT INTO q_sender_credits(uid,remaining) VALUES(2,1)')
    await f.cb(2, 'q:ceremony')
    assert 'q:sunnat' in f.sent(2)[-1]['reply_markup']
    await f.cb(2, 'q:birthday')
    assert (await f.db.flow(2))['stage'] == 'wedding_name'
    for value in kind_form(KINDS['birthday'][1]).values(): await f.msg(2, value)
    mid = (await f.db.flow(2))['invite_id']
    await f.cb(2, f'q:confirm:{mid}')
    assert (await f.db.invite(mid))['status'] == 'ready'


@pytest.mark.parametrize('age', ['0', '121', '-1', '7 yosh', '٧', ''])
def test_age_is_checked(age):
    with pytest.raises(ValueError): validate_field('age', age)


def test_every_card_design_renders_with_extreme_text():
    for kind, event in EVENTS.items():
        data = {field: 'Ҳ' * 60 for field in event['fields']} | {'event': kind, 'age': '120', 'date': '17.11.2027', 'time': '18:00', 'address': 'W' * 160}
        for item in card_designs(kind):
            assert render_wedding(data, item['id']).startswith(b'\x89PNG')
        assert render_samples(kind)[:2] == b'\xff\xd8'
    assert event_of('{"event":["x"]}') == event_of('buzuq') == event_of('{"event":"boshqa"}') == 'wedding'
