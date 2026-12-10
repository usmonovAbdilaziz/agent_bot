"""Gift creation and failed-notice recovery against the existing Telegram mock."""
import os
import aiohttp
import pytest
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from test_love_gift import gift_draft
from test_minimal import n, api

URL=os.getenv('POSTMAN_TEST_URL')
pytestmark=pytest.mark.skipif(not URL,reason='Postman simulation is run separately')


async def test_gift_creation_and_notice_retry_through_postman(n,api):
    original=n.bot.session
    n.bot.session=AiohttpSession(api=TelegramAPIServer.from_base(URL))
    try:
        async with aiohttp.ClientSession() as http:
            async with http.post(URL+'/_test/reset',json={}) as response:
                assert response.status==200
            mid=await gift_draft(n)
            await n.cb(1,f'q:confirm:{mid}')
            await n.cb(1,f'q:confirm:{mid}')
            item=await n.db.invite(mid)
            assert item['token']
            await n.msg(2,f'/start i_{item["token"]}')
            assert (await api('POST',f'/api/invites/{mid}/unlock',json={'code':'1402'}))[0]==200
            async with http.post(URL+'/_test/fail-next',json={'method':'sendMessage','chat_id':1,'code':500}) as response:
                assert response.status==200
            assert (await api('POST',f'/api/invites/{mid}/accept',json={'no_attempts':3}))[0]==200
            assert (await n.db.invite(mid))['status']=='accepted'
            assert (await n.db.one('SELECT status FROM q_accept_notices WHERE invite_id=?',(mid,)))['status']=='pending'
            await n.app.notify_acceptance(mid)
            assert (await n.db.one('SELECT status FROM q_accept_notices WHERE invite_id=?',(mid,)))['status']=='sent'
            assert (await api('POST',f'/api/invites/{mid}/accept',json={}))[0]==200
            async with http.get(URL+'/_test/calls') as response:
                calls=await response.json()
            notices=[c for c in calls if c['method']=='sendMessage' and 'Taklifingiz qabul qilindi!' in c['body'].get('text','')]
            assert len(notices)==2  # one explicit failure and one successful retry
            assert '3 marta' in notices[-1]['body']['text']
            assert not await n.db.all('SELECT * FROM sessions')
    finally:
        await n.bot.session.close()
        n.bot.session=original
