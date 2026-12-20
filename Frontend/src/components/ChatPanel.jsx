import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as rs from "../services/requestService";
import ErrorMessage from "./ErrorMessage";
import { rid, stat, rupee } from "../utils";

export default function ChatPanel({ request, role, onChanged }) {
  const id = rid(request);
  const s = stat(request);
  const navigate = useNavigate();
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [amount, setAmount] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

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

  async function run(fn) {
    setBusy(true);
    setErr("");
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
      await rs.action(id, "counter", { counter_rate: n });
      setAmount("");
      await load();
      onChanged && onChanged();
    });
  };

  const acceptOffer = () =>
    run(async () => {
      await rs.action(id, "accept");
      onChanged && onChanged();
      navigate(`/requests/${id}/payment`);
    });

  const rejectOffer = () =>
    run(async () => {
      await rs.action(id, "reject");
      await load();
      onChanged && onChanged();
    });

  const showOffer = role === "SELLER" && s.includes("COUNTER") && request.counter_rate != null;
  const canCounter = role === "DEALER" && ["REQUESTED", "PENDING", "SENT"].includes(s);

  return (
    <div className="chat">
      <ErrorMessage msg={err} />

      {showOffer && (
        <div className="offer">
          <strong>Counter-offer: {rupee(request.counter_rate)} / kg</strong>
          <div className="row" style={{ marginTop: 8 }}>
            <button disabled={busy} onClick={acceptOffer}>Accept</button>
            <button className="danger" disabled={busy} onClick={rejectOffer}>Reject</button>
          </div>
        </div>
      )}

      <div className="msgs">
        {msgs.length === 0 && <p className="muted">No messages yet.</p>}
        {msgs.map((m, i) => {
          const body = m.text ?? m.body ?? m.message;
          const mine = (m.sender_role ?? m.role) === role;
          return (
            <div key={m.message_id ?? i} className={`msg ${mine ? "mine" : ""}`}>
              {m.counter_rate != null && <strong>Counter-offer: {rupee(m.counter_rate)} / kg </strong>}
              {body}
            </div>
          );
        })}
      </div>

      <form className="row" onSubmit={sendText}>
        <input style={{ flex: 1 }} value={text} onChange={(e) => setText(e.target.value)} placeholder="Type a message" />
        <button disabled={busy}>Send</button>
      </form>

      {canCounter && (
        <form className="row" style={{ marginTop: 8 }} onSubmit={sendCounter}>
          <input
            style={{ flex: 1 }}
            type="number"
            min="0"
            step="0.01"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="Counter rate in ₹/kg"
          />
          <button className="secondary" disabled={busy}>Send counter-offer</button>
        </form>
      )}
    </div>
  );
}