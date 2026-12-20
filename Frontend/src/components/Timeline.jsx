import { useEffect, useState } from "react";
import * as rs from "../services/requestService";
import Loading from "./Loading";
import ErrorMessage from "./ErrorMessage";
import { label, fmtDate } from "../utils";

export default function Timeline({ requestId }) {
  const [events, setEvents] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    rs.timeline(requestId).then(setEvents).catch((e) => setErr(e.message));
  }, [requestId]);

  if (err) return <ErrorMessage msg={err} />;
  if (!events) return <Loading />;
  if (events.length === 0) return <p className="muted">No events yet.</p>;

  return (
    <ul className="timeline">
      {events.map((e, i) => (
        <li key={e.event_id ?? i}>
          <strong>{label(e.status ?? e.event ?? e.action)}</strong>
          {e.note ? <div>{e.note}</div> : null}
          <div className="muted">{fmtDate(e.created_at ?? e.timestamp)}</div>
        </li>
      ))}
    </ul>
  );
}