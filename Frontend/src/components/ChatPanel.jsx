import { useCallback, useEffect, useRef, useState } from "react";
import * as rs from "../services/requestService";
import ErrorMessage from "./ErrorMessage";
import { rid, stat, rupee, fmtDate } from "../utils";

const MAX = 500; // backend limit for a chat message

function OfferCard({ rate, note, children }) {
  return (
    <div className="offer">
      <div className="muted">Counter-offer</div>
      <strong style={{ fontSize: 20 }}>{rupee(rate)} / kg</strong>
      {note ? <div>{note}</div> : null}
      {children}
    </div>
  );
}

export default function ChatPanel({ request, role, onChanged }) {
  const id = rid(request);
  const s = stat(request);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);
  const box = useRef(null);

  const load = useCallback(async () => {
    try {
      setMsgs(await rs.messages(id));
    } catch (e) {
      setErr(e.message);
    }
  }, [id]);

  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load]);

  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [msgs.length]);

  async function run(fn) {
    setBusy(true);
    setErr("");
    setInfo("");
    try {
      await fn();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  const sendText = (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    run(async () => {
      await rs.sendMessage(id, text.trim());
      setText("");
      await load();
    });
  };

  const sendCounter = (e) => {
    e.preventDefault();
    const n = Number(amount);
    if (!n || n <= 0) return setErr("Enter a counter rate in ₹/kg greater than 0.");
    run(async () => {
      await rs.action(id, "counter", { counter_rate: n, note: note.trim() || undefined });
      setAmount("");
      setNote("");
      await load();
      onChanged && onChanged();
    });
  };

  const acceptOffer = () =>
    run(async () => {
      await rs.action(id, "accept");
      setInfo("Offer accepted. Payment opens after the dealer completes the pickup.");
      await load();
      onChanged && onChanged();
    });

  const rejectOffer = () =>
    run(async () => {
      await rs.action(id, "reject");
      await load();
      onChanged && onChanged();
    });

  const offerOpen = s === "COUNTER_OFFER" && request.counter_rate != null;
  const canCounter = role === "DEALER" && s === "REQUESTED";

  return (
    <div className="chat">
      <ErrorMessage msg={err} />
      {info && <div className="success">{info}</div>}

      {offerOpen && (
        <OfferCard rate={request.counter_rate} note={request.counter_note}>
          {role === "SELLER" ? (
            <div className="row" style={{ marginTop: 8 }}>
              <button disabled={busy} onClick={acceptOffer}>Accept</button>
              <button className="danger" disabled={busy} onClick={rejectOffer}>Reject</button>
            </div>
          ) : (
            <div className="muted" style={{ marginTop: 6 }}>Waiting for the seller to accept or reject.</div>
          )}
        </OfferCard>
      )}

      <div className="msgs" ref={box}>
        {msgs.length === 0 && <p className="muted">No messages yet.</p>}
        {msgs.map((m, i) => {
          const mine = (m.sender_role ?? m.role) === role;
          const body = m.body ?? m.text ?? m.message;
          if (m.counter_rate != null && !body) {
            return (
              <div key={m.message_id ?? i} className={`msg ${mine ? "mine" : ""}`}>
                <OfferCard rate={m.counter_rate} note={m.note} />
              </div>
            );
          }
          return (
            <div key={m.message_id ?? i} className={`msg ${mine ? "mine" : ""}`}>
              {m.counter_rate != null && <strong>Counter-offer {rupee(m.counter_rate)} / kg · </strong>}
              {body}
              <div className="muted" style={{ fontSize: 11 }}>{fmtDate(m.created_at)}</div>
            </div>
          );
        })}
      </div>

      <form className="row" onSubmit={sendText}>
        <input
          style={{ flex: 1 }}
          maxLength={MAX}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type a message"
        />
        <button disabled={busy}>Send</button>
      </form>
      <div className="muted" style={{ fontSize: 12 }}>{text.length}/{MAX}</div>

      {canCounter && (
        <form style={{ marginTop: 8 }} onSubmit={sendCounter}>
          <strong>Send a counter-offer</strong>
          <div className="row">
            <input
              style={{ maxWidth: 160 }}
              type="number"
              min="0"
              step="0.01"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="₹ per kg"
            />
            <input
              style={{ flex: 1 }}
              maxLength={MAX}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Note (optional)"
            />
            <button className="secondary" disabled={busy}>Send counter-offer</button>
          </div>
        </form>
      )}
    </div>
  );
}
