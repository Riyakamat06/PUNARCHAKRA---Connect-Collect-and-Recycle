// STEP 6 – chat + counter-offer for one request.
import { useState } from 'react';
import { api } from '../services/api';
import { ErrorBox, Loading, NotYet, useLoad, money } from './common';

export default function ChatPanel({ role, requestId, status, onChanged }) {
  const { data, loading, error, status: loadStatus, reload } = useLoad(() => api.messages(requestId), [requestId]);
  const [text, setText] = useState('');
  const [rate, setRate] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const msgs = data || [];
  const isCounterOpen = status.includes('COUNTER');

  const run = async (fn) => { setBusy(true); setErr(''); try { await fn(); await reload(); onChanged && onChanged(); } catch (e) { setErr(e.message); } finally { setBusy(false); } };
  const lastOfferId = [...msgs].reverse().find((m) => m.counter_rate != null)?.message_id;

  return (
    <div className="chat">
      {loading && <Loading />}{loadStatus === 404 ? <NotYet what="Chat" /> : <ErrorBox error={error} />}
      {msgs.map((m, i) => {
        const mine = String(m.sender_role || m.role || '').toUpperCase() === role;
        const txt = m.message ?? m.body ?? m.text ?? '';
        if (m.counter_rate != null) return (
          <div key={m.message_id ?? i} className={`offer ${mine ? 'mine' : ''}`}>
            <div>Counter-offer: <strong>{money(m.counter_rate)}/kg</strong></div>
            {txt && <div className="muted">{txt}</div>}
            {role === 'SELLER' && !mine && isCounterOpen && (m.message_id == null || m.message_id === lastOfferId) && (
              <div className="row">
                <button disabled={busy} onClick={() => run(() => api.accept(requestId))}>Accept</button>
                <button disabled={busy} className="ghost" onClick={() => run(() => api.reject(requestId))}>Reject</button>
              </div>)}
          </div>);
        return <div key={m.message_id ?? i} className={`msg ${mine ? 'mine' : ''}`}>{txt}</div>;
      })}
      {!loading && !error && !msgs.length && <p className="muted">No messages yet.</p>}
      <ErrorBox error={err} />
      {role === 'DEALER' && (status === 'PENDING' || isCounterOpen) && (
        <div className="row"><input type="number" min="0" step="any" placeholder="Counter rate (₹/kg)" value={rate} onChange={(e) => setRate(e.target.value)} />
          <button disabled={busy || !rate} onClick={() => run(async () => { await api.counter(requestId, Number(rate)); setRate(''); })}>Send counter-offer</button></div>)}
      <form className="row" onSubmit={(e) => { e.preventDefault(); if (text.trim()) run(async () => { await api.sendMessage(requestId, text.trim()); setText(''); }); }}>
        <input placeholder="Type a message" value={text} onChange={(e) => setText(e.target.value)} />
        <button disabled={busy}>Send</button>
      </form>
    </div>
  );
}