import React, { useEffect, useRef, useState } from 'react';
import tulips from './assets/tulips.webp';

function Mark({ kind = 'heart', ...props }) {
  const paths = {
    heart: 'M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z',
    back: 'm14 6-6 6 6 6M8 12h13',
    music: 'M9 18V5l12-2v13M9 9l12-2M9 18a3 3 0 1 1-3-3h3m12 1a3 3 0 1 1-3-3h3',
    arrow: 'M4 12h16m-6-6 6 6-6 6',
    letter: 'M3 5h18v14H3zM3 5l9 8 9-8',
    flower: 'M12 21V11M12 16c-6 0-7-4-7-4 6 0 7 4 7 4Zm0-5c-6 0-7-7-4-8l4 3 4-3c3 1 2 8-4 8Z',
    erase: 'M9 5h12v14H9l-7-7 7-7Zm3 4 6 6m0-6-6 6'
  };
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}><path d={paths[kind]} /></svg>;
}

function GiftBox({ index }) {
  return <svg className={`gift-box box-${index}`} viewBox="0 0 180 166" fill="none" aria-hidden="true">
    <rect x="28" y="76" width="124" height="78" rx="4" fill="var(--gift-box)" />
    <rect x="22" y="62" width="136" height="23" rx="4" fill="var(--gift-lid)" />
    <path d="M81 62h18v92H81z" fill="#ba657d" />
    <path d="M90 61C40 65 38 17 61 24c16 5 29 37 29 37Zm0 0c50 4 52-44 29-37-16 5-29 37-29 37Z" fill="#f4c6d1" stroke="#ba657d" strokeWidth="2" />
    <circle cx="90" cy="60" r="8" fill="#ba657d" />
  </svg>;
}

const gifts = [
  { id: 'letter', title: 'Maktubim', kind: 'letter', note: 'Yuragimdagi gaplar' },
  { id: 'music', title: 'Bizning kuyimiz', kind: 'music', note: 'Birga tinglaymiz' },
  { id: 'flowers', title: 'Sizga lolalar', kind: 'flower', note: 'Har doim siz uchun' }
];

export default function LoveGift({ invite, api, onStatus, renderMedia, renderInvitation }) {
  const [data, setData] = useState(invite);
  const [scene, setScene] = useState(invite.details?.gift_locked ? 'code' : invite.status === 'accepted' ? 'gifts' : 'cover');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [opened, setOpened] = useState([]);
  const heading = useRef(null);
  const [celebrate, setCelebrate] = useState(false);
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' });
    heading.current?.focus({ preventScroll: true });
  }, [scene]);
  const changeScene = next => { onStatus(''); setScene(next); window.scrollTo({ top: 0, behavior: 'instant' }); };
  const unlock = async event => {
    event.preventDefault();
    if (code.length !== 4 || busy) return;
    setBusy(true);
    onStatus('');
    try {
      setData(await api(`/invites/${invite.id}/unlock`, { method: 'POST', json: { code } }));
      setCode('');
      changeScene('cover');
    } catch (error) {
      onStatus(error.message || 'Aloqa uzildi. Qayta urinib ko‘ring.', true);
      setCode('');
    } finally { setBusy(false); }
  };
  const openGift = id => {
    setOpened(current => current.includes(id) ? current : [...current, id]);
    changeScene(id);
  };
  const preview = data.preview && <p className="gift-preview">Ko‘rib chiqish: sovg‘alarni sinab ko‘ring. Havola botda tasdiqlanadi.</p>;
  return <section className="love-gift" aria-label="Sevgi syurprizi">
    <div className="gift-frame" aria-hidden="true"><Mark /><span /><Mark /></div>
    {scene === 'code' && <div className="gift-code-scene">
      {renderMedia(data)}
      <h1 ref={heading} tabIndex="-1">Ikkimiz bilgan kod</h1>
      <p>{data.title}</p>
      <form onSubmit={unlock}>
        <label className="code-label" htmlFor="gift-code">4 xonali syurpriz kodini kiriting</label>
        <input id="gift-code" type="password" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} autoComplete="off" value={code} onChange={event => setCode(event.target.value.replace(/[^0-9]/g, '').slice(0, 4))} disabled={busy} required aria-describedby="code-hint" />
        <div className="gift-keypad">
          {['1','2','3','4','5','6','7','8','9'].map(digit => <button type="button" key={digit} disabled={busy || code.length === 4} onClick={() => setCode(value => value + digit)}>{digit}</button>)}
          <button type="button" aria-label="Oxirgi raqamni o‘chirish" disabled={busy || !code} onClick={() => setCode(value => value.slice(0,-1))}><Mark kind="erase" /></button>
          <button type="button" disabled={busy || code.length === 4} onClick={() => setCode(value => value + '0')}>0</button>
          <button type="submit" className="gift-submit" aria-label="Kodni tekshirish" disabled={busy || code.length !== 4}><Mark kind="heart" /></button>
        </div>
        <p id="code-hint" className="gift-hint">{busy ? 'Kod tekshirilmoqda…' : 'Kodni syurpriz yuborgan insondan so‘rang.'}</p>
      </form>
    </div>}
    {scene === 'cover' && <>
      {renderInvitation(data, () => { setCelebrate(true); changeScene('gifts'); })}
      {data.preview && <button type="button" className="gift-action" onClick={() => changeScene('gifts')}>Sovg‘alarni ko‘rib chiqish <Mark kind="arrow" /></button>}
    </>}
    {scene === 'gifts' && <div className={`gift-selection${celebrate ? ' gift-reveal' : ''}`}>
      <h1 ref={heading} tabIndex="-1">Siz uchun, chin yurakdan</h1>
      <p>Uchta kichik sovg‘a. Har birida bir bo‘lak mehr.</p>
      <div className="gift-boxes">
        {gifts.map((gift, index) => <button type="button" className="gift-choice" key={gift.id} onClick={() => openGift(gift.id)}>
          <GiftBox index={index} /><span className="gift-choice-title">{gift.title}</span><span className="gift-choice-note">{opened.includes(gift.id) ? 'Yana ochish' : gift.note}</span>
        </button>)}
      </div>
      <p className="gift-signature">{data.title}</p>
      {preview}
      {!data.preview && <button className="gift-text-button" type="button" onClick={() => window.Telegram?.WebApp?.close()}>Sahifani yopish</button>}
    </div>}
    {['letter','music','flowers'].includes(scene) && <>
      <button type="button" className="gift-back" onClick={() => changeScene('gifts')}><Mark kind="back" /> Sovg‘alarga qaytish</button>
      {scene === 'letter' && <article className="gift-letter">
        <Mark kind="letter" /><h1 ref={heading} tabIndex="-1">Yuragimdan maktub</h1>
        <p className="gift-letter-body">{data.description}</p><p className="gift-signature">Mehr bilan, {data.title}</p>
      </article>}
      {scene === 'music' && <div className="gift-music">
        <h1 ref={heading} tabIndex="-1">Bizning kuyimiz</h1>
        <div className="gift-record" aria-hidden="true"><div><Mark kind="heart" /></div></div>
        <p>{data.details?.gift_music_url ? 'Ba’zi tuyg‘ularni musiqa aytadi.' : 'Bizning kuyimiz hali tanlanmagan.'}</p>
        {data.details?.gift_music_url && <a className="gift-action" href={data.details.gift_music_url} target="_blank" rel="noopener noreferrer">Musiqani ochish <Mark kind="arrow" /></a>}
      </div>}
      {scene === 'flowers' && <div className="gift-flowers">
        <h1 ref={heading} tabIndex="-1">Bu lolalar siz uchun</h1>
        <img src={tulips} width="480" height="640" alt="Pushti bant bilan bog‘langan lolalar guldastasi" />
        <p>Kunlaringiz shu gullardek chiroyli bo‘lsin.</p>
      </div>}
      {preview}
    </>}
    <div className="gift-footer" aria-hidden="true"><span /><Mark /><span /></div>
  </section>;
}
