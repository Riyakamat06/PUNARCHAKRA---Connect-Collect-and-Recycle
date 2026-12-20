// Used by seller and dealer. STEP 5 (dealer actions), 6 (chat), 7 (payment display), 8 (timeline + weight response).
import { useState } from 'react';
import { api } from '../services/api';
import { Badge, ErrorBox, Loading, NotYet, cap, money, reqId, statusOf, useLoad } from './common';
import ChatPanel from './ChatPanel';

function Timeline({ id }) {
  const { data, loading, error, status } = useLoad(() => api.timeline(id), [id]);
  if (loading) return <Loading />;
  if (status === 404) return <NotYet what="The timeline" />;
  return (<div><ErrorBox error={error} />
    <ol className="timeline">{(data || []).map((ev, i) => (
      <li key={i}><strong>{String(ev.status || ev.event || ev.label || '').replace(/_/g, ' ').toLowerCase()}</strong>
        <span className="muted"> {ev.created_at || ev.at || ''}</span>{(ev.note || ev.message) && <div>{ev.note || ev.message}</div>}</li>))}
    </ol>{!(data || []).length && !error && <p className="muted">No events yet.</p>}</div>);
}

export default function RequestCard({ req, role, onChanged, onPay }) {
  const id = reqId(req);
  const st = statusOf(req);
  const [chat, setChat] = useState(false);
  const [tl, setTl] = useState(false);
  const [kg, setKg] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const act = async (fn) => { setBusy(true); setErr(''); try { await fn(); onChanged && onChanged(); } catch (e) { setErr(e.message); } finally { setBusy(false); } };

  const pending = st === 'PENDING' || st === 'SENT';
  const counter = st.includes('COUNTER');
  const accepted = st.includes('ACCEPT');
  const picked = st.includes('PICKED') || st.includes('WEIGHT');
  const payment = req.payment || null;
  const paid = !!payment || st === 'PAID' || st === 'COMPLETED';
  const closed = ['REJECTED', 'WITHDRAWN', 'CANCELLED', 'EXPIRED'].some((x) => st.includes(x));
  const category = req.category || req.listing?.category;
  const weight = req.weight_kg ?? req.listing?.weight_kg;
  const rate = req.agreed_rate ?? req.counter_rate ?? req.rate;
  const who = role === 'SELLER' ? req.dealer_business_name || req.business_name || req.dealer?.business_name : req.seller_name || req.seller?.name;

  return (
    <div className="card">
      <div className="row between"><strong>{cap(category) || 'Request'} {weight != null && `· ${weight} kg`}</strong><Badge status={st} /></div>
      {who && <div>{role === 'SELLER' ? 'Dealer' : 'Seller'}: {who}</div>}
      {rate != null && <div>Rate: {money(rate)}/kg</div>}
      {req.actual_kg != null && <div>Actual weight: {req.actual_kg} kg</div>}
      {payment && <div className="ok">Paid {money(payment.amount)} via {String(payment.method || '').replace('_', ' ').toLowerCase()}{payment.reference ? ` (${payment.reference})` : ''}</div>}
      {!payment && st === 'PAID' && <div className="ok">Payment recorded</div>}
      <ErrorBox error={err} />

      <div className="row">
        {role === 'DEALER' && pending && (<>
          <button disabled={busy} onClick={() => act(() => api.accept(id))}>Accept</button>
          <button disabled={busy} className="ghost" onClick={() => act(() => api.reject(id))}>Reject</button>
          <button disabled={busy} className="ghost" onClick={() => setChat(true)}>Counter-offer</button>
        </>)}
        {role === 'SELLER' && pending && <button disabled={busy} className="ghost" onClick={() => act(() => api.withdraw(id))}>Withdraw</button>}
        {role === 'SELLER' && counter && (<>
          <button disabled={busy} onClick={() => act(() => api.accept(id))}>Accept offer</button>
          <button disabled={busy} className="ghost" onClick={() => act(() => api.reject(id))}>Reject offer</button>
        </>)}
        {(accepted || picked) && !paid && !closed && <button onClick={() => onPay(req)}>Go to payment</button>}
        {accepted && !closed && <button disabled={busy} className="ghost" onClick={() => { const note = window.prompt('Reason for cancelling (optional)'); if (note !== null) act(() => api.cancel(id, note || undefined)); }}>Cancel pickup</button>}
        <button className="ghost" onClick={() => setChat(!chat)}>{chat ? 'Hide chat' : 'Chat'}</button>
        <button className="ghost" onClick={() => setTl(!tl)}>{tl ? 'Hide timeline' : 'Timeline'}</button>
      </div>

      {role === 'DEALER' && accepted && (
        <form className="row" onSubmit={(e) => { e.preventDefault(); act(() => api.pickup(id, Number(kg))); }}>
          <input type="number" min="0.1" step="any" placeholder="Actual kg" value={kg} onChange={(e) => setKg(e.target.value)} required />
          <button disabled={busy}>Mark picked up</button>
        </form>)}

      {role === 'SELLER' && picked && req.actual_kg != null && !paid && (
        <div className="row"><span>Dealer weighed {req.actual_kg} kg (you listed {weight} kg).</span>
          <button disabled={busy} onClick={() => act(() => api.weightResponse(id, 'AGREE'))}>Agree</button>
          <button disabled={busy} className="ghost" onClick={() => act(() => api.weightResponse(id, 'DISAGREE'))}>Disagree</button></div>)}

      {chat && <ChatPanel role={role} requestId={id} status={st} onChanged={onChanged} />}
      {tl && <Timeline id={id} />}
    </div>
  );
}