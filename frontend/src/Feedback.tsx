import { useState } from "react";
import { api, FACES } from "./api";
import type { Sentiment } from "./api";
import { Icon } from "./Icon";

type Props = { chatId: string; onSaved: (value: Sentiment) => void; onClose: () => void };

/** One question about the whole chat, with room for a comment. */
export function FeedbackCard({ chatId, onSaved, onClose }: Props) {
  const [value, setValue] = useState<Sentiment | null>(null);
  const [comment, setComment] = useState("");
  const [state, setState] = useState<"asking" | "saving" | "thanks">("asking");
  const [error, setError] = useState("");

  async function save() {
    if (!value) return;
    setState("saving");
    setError("");
    try {
      await api.feedback(chatId, value, comment);
      setState("thanks");
      onSaved(value);
      setTimeout(onClose, 2500);
    } catch (e) {
      setState("asking");
      setError((e as Error).message);
    }
  }

  if (state === "thanks") return <div className="rate" role="status"><strong>Thanks for your feedback.</strong></div>;
  return (
    <div className="rate" role="group" aria-label="Rate this chat">
      <div className="rate-top"><strong>How was this chat?</strong><button className="icon" aria-label="Not now" title="Not now" onClick={onClose}><Icon name="close" /></button></div>
      <div className="rate-faces">
        {(Object.keys(FACES) as Sentiment[]).map((key) => (
          <button key={key} aria-pressed={value === key} onClick={() => setValue(key)}><i>{FACES[key].icon}</i>{FACES[key].label}</button>
        ))}
      </div>
      {value && (
        <>
          <textarea rows={2} maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} aria-label="Your comment (optional)"
            placeholder={value === "happy" ? "What did you like? (optional)" : "What could be better? (optional)"} />
          <div className="rate-send"><small className="muted">The Alumnx team will see this.</small><button className="primary" disabled={state === "saving"} onClick={save}>Send</button></div>
        </>
      )}
      {error && <small role="alert" className="rate-error">{error}</small>}
    </div>
  );
}
