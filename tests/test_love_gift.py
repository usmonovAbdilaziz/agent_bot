"""Love-gift wizard, private code gate and existing invitation guarantees."""
import asyncio
import json
import pytest
from invitation_store import InvitationDB
from love_gift import music_url
from test_minimal import n, api, draft


async def gift_draft(n, code='1402', music='https://open.spotify.com/track/example'):
    mid=await draft(n)
    await n.cb(1,f'q:style:{mid}:love_gift')
    assert (await n.db.flow(1))['stage']=='gift_code'
    if code: await n.msg(1,code)
    else: await n.cb(1,f'q:gskip:{mid}')
    if music: await n.msg(1,music)
    else: await n.cb(1,f'q:gskip:{mid}')
    assert (await n.db.flow(1))['stage']=='preview'
    return mid


async def test_gift_wizard_validation_restart_owner_and_publish(n,api):
    mid=await draft(n)
    await n.cb(1,f'q:style:{mid}:love_gift')
    await n.msg(1,'12ab')
    assert (await n.db.flow(1))['stage']=='gift_code'
    await n.cb(2,f'q:gskip:{mid}')
    assert (await n.db.flow(1))['stage']=='gift_code'
    assert not await n.db.publish(mid,1,n.cfg.ttl)
    await n.msg(1,'1402')
    await n.msg(1,'javascript:alert(1)')
    assert (await n.db.flow(1))['stage']=='gift_music'
    restored=InvitationDB(n.db.path)
    await restored.init()
    assert (await restored.flow(1))['stage']=='gift_music'
    await n.msg(1,'https://youtu.be/example')
    details=json.loads((await n.db.invite(mid))['details'])
    assert '1402' not in details['gift_code_hash'] and ':' in details['gift_code_hash']
    status,preview=await api('GET',f'/api/invites/{mid}',uid=1)
    assert status==200 and not preview['details']['gift_locked']
    assert 'gift_code_hash' not in str(preview)
    await n.cb(1,f'q:confirm:{mid}')
    assert (await n.db.invite(mid))['token']


async def test_gift_code_gate_rate_limit_and_acceptance_idempotence(n,api):
    mid=await gift_draft(n)
    await n.cb(1,f'q:confirm:{mid}')
    item=await n.db.invite(mid)
    await n.msg(2,f'/start i_{item["token"]}')
    status,data=await api('GET',f'/api/invites/{mid}')
    assert status==200 and data['description']=='' and data['details']['gift_music_url']==''
    assert data['details']['gift_locked'] and 'gift_code_hash' not in str(data)
    assert (await api('POST',f'/api/invites/{mid}/accept',json={}))[0]==403
    assert (await api('POST',f'/api/invites/{mid}/unlock',uid=3,json={'code':'1402'}))[0]==404
    assert (await api('POST',f'/api/invites/{mid}/unlock',auth='bad',json={'code':'1402'}))[0]==401
    assert (await api('POST',f'/api/invites/{mid}/unlock',json=[]))[0]==400
    attempts=await asyncio.gather(*[api('POST',f'/api/invites/{mid}/unlock',json={'code':'0000'}) for _ in range(5)])
    assert [status for status,_ in attempts].count(400)==4
    assert [status for status,_ in attempts].count(429)==1
    assert (await api('POST',f'/api/invites/{mid}/unlock',json={'code':'1402'}))[0]==429
    restored=InvitationDB(n.db.path)
    await restored.init()
    assert (await restored.one('SELECT failures FROM q_gift_access WHERE invite_id=?',(mid,)))['failures']==5
    await n.db.run('UPDATE q_gift_access SET blocked_until=1 WHERE invite_id=?',(mid,))
    status,data=await api('POST',f'/api/invites/{mid}/unlock',json={'code':'1402'})
    assert status==200 and data['description']==item['description']
    assert not data['details']['gift_locked'] and data['details']['gift_music_url']
    for _ in range(2):
        assert (await api('POST',f'/api/invites/{mid}/accept',json={'no_attempts':7}))[0]==200
    assert (await n.db.invite(mid))['no_attempts']==7
    assert len([call for call in n.sent(1) if 'Taklifingiz qabul qilindi!' in call.get('text','')])==1
    assert not (await api('GET',f'/api/invites/{mid}'))[1]['details']['gift_locked']


async def test_gift_optional_setup_edit_and_switch_never_leaks_hash(n,api):
    mid=await gift_draft(n,code=None,music=None)
    assert not (await api('GET',f'/api/invites/{mid}',uid=1))[1]['details']['gift_music_url']
    await n.cb(1,f'q:gift:{mid}')
    await n.msg(1,'2468')
    await n.cb(1,f'q:gskip:{mid}')
    await n.cb(1,f'q:style:{mid}:romantic')
    assert (await api('GET',f'/api/invites/{mid}',uid=1))[1]['details']=={}
    await n.cb(1,f'q:style:{mid}:love_gift')
    assert (await n.db.flow(1))['stage']=='preview'
    await n.cb(1,f'q:gift:{mid}')
    await n.cb(1,f'q:gskip:{mid}'); await n.cb(1,f'q:gskip:{mid}')
    await n.cb(1,f'q:confirm:{mid}')
    item=await n.db.invite(mid)
    await n.msg(2,f'/start i_{item["token"]}')
    assert not (await api('GET',f'/api/invites/{mid}'))[1]['details']['gift_locked']
    assert (await api('POST',f'/api/invites/{mid}/accept',json={}))[0]==200


@pytest.mark.parametrize('url',['https://evil.test/song','https://youtube.com.evil.test/song',
    'https://user:pass@youtube.com/song','http://youtu.be/song','https://youtu.be:123/song',
    'https://youtu.be/','https://youtu.be/a\nb','javascript:alert(1)'])
def test_music_links_reject_unsafe_or_unsupported_urls(url):
    with pytest.raises(ValueError): music_url(url)
