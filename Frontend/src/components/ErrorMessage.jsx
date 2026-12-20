export default function ErrorMessage({ msg }) {
  return msg ? <div className="error">{msg}</div> : null;
}