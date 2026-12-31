import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, RefObject } from "react";
import { api } from "./api";
import type { Conversation, ConversationItem, Job, Message } from "./api";
import { FeedbackCard } from "./Feedback";
import { Icon } from "./Icon";
import { Mascot } from "./Mascot";
import { readPhoto } from "./photo";
import { RichText } from "./RichText";

const SUGGESTIONS = [
  "What does the Accelerator cost?",
  "Who teaches the course?",
  "How do I become an FDE?",
  "Show me AI Engineer jobs",
];
const RESUME_MESSAGE = "Here's my resume. Please find jobs that fit me.";

/** Ask for a rating once per chat, after the person has used it for this long. */
const ASK_AFTER_MS = 5 * 60 * 1000;

const time = (iso: string) => new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
const day = (iso: string) => {
  const date = new Date(iso);
  return date.toDateString() === new Date().toDateString() ? time(iso) : date.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
};

function JobCard({ job }: { job: Job }) {
  return (
    <a className="job" href={job.url} target="_blank" rel="noopener noreferrer">
      <div className="job-top">
        <strong>{job.title}</strong>
        {job.score !== null && <span className="score">{job.score}% fit</span>}
      </div>
      <div className="muted">{[job.company, job.location].filter(Boolean).join(" · ")}</div>
      {job.reason && <div className="job-reason">{job.reason}</div>}
      <div className="job-link">View job ↗</div>
    </a>
  );
}

/** Shows a new reply word by word, the way a person would type it. */
function useTyping(text: string, active: boolean, onStep: () => void, onDone: () => void) {
  const words = text.split(/(?<=\s)/);
  const [count, setCount] = useState(active ? 0 : words.length);
  const done = !active || count >= words.length;
  useEffect(() => {
    if (!active) return;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) { setCount(words.length); onDone(); return; }
    const timer = setInterval(() => setCount((now) => now + 1), 28);
    return () => clearInterval(timer);
  }, [active]);
  useEffect(() => { if (active) { onStep(); if (done) onDone(); } }, [count]);
  return { shown: done ? text : words.slice(0, count).join(""), done };
}

type BubbleProps = {
  message: Message; isNew: boolean; onStep: () => void; onTyped: () => void;
};

function Bubble({ message, isNew, onStep, onTyped }: BubbleProps) {
  const mine = message.role === "user";
  const row = useRef<HTMLDivElement>(null);
  const { shown, done } = useTyping(message.content, isNew, onStep, () => {
    onTyped();
    // Job cards are long. Go back to the start of the reply, so it is read from the top.
    if (message.jobs.length) setTimeout(() => row.current?.scrollIntoView({ block: "start" }), 50);
  });
  return (
    <div ref={row} className={`row ${mine ? "mine" : "theirs"}`}>
      <div className="bubble">
        <RichText text={shown} />
        {done && message.jobs.length > 0 && <div className="jobs">{message.jobs.map((job) => <JobCard key={job.url} job={job} />)}</div>}
        {done && <div className="meta"><span>{time(message.created_at)}{mine && <span className="ticks" aria-hidden> ✓✓</span>}</span></div>}
      </div>
    </div>
  );
}

type Props = { compact?: boolean; onExpand?: () => void; onClose: () => void };

/** compact: the small window over a page. Otherwise the chat fills the screen. */
export function Chat({ compact, onExpand, onClose }: Props) {
  const [chats, setChats] = useState<ConversationItem[] | null>(null); // null while loading
  const [current, setCurrent] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [showList, setShowList] = useState(false);
  const [newId, setNewId] = useState<number | null>(null); // the reply being typed out
  const [rating, setRating] = useState(false);
  const [attach, setAttach] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const photoInput = useRef<HTMLInputElement>(null);
  const cameraInput = useRef<HTMLInputElement>(null);
  const textBox = useRef<HTMLTextAreaElement>(null);

  const loadChats = () => api.conversations().then(setChats).catch((e: Error) => { setChats((now) => now ?? []); setError(e.message); });

  function show(conversation: Conversation | null, shown: Message[]) {
    setCurrent(conversation);
    setMessages(shown);
    if (conversation) sessionStorage.setItem("last-chat", conversation.id);
    else sessionStorage.removeItem("last-chat");
  }

  async function open(id: string) {
    setShowList(false);
    setNewId(null);
    setRating(false);
    setError("");
    try {
      const chat = await api.open(id);
      show(chat.conversation, chat.messages);
    } catch (e) {
      show(null, []);
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    loadChats();
    // Kept for this tab only: a refresh continues the chat, a new visit starts with a greeting.
    const last = sessionStorage.getItem("last-chat");
    if (last) open(last);
  }, []);

  const scrollDown = () => end.current?.scrollIntoView({ block: "end" });
  useEffect(() => { scrollDown(); }, [messages, busy, newId]);

  useEffect(() => {
    const box = textBox.current;
    if (box) { box.style.height = "auto"; box.style.height = `${Math.min(box.scrollHeight, 120)}px`; }
  }, [draft]);

  // The start time is kept for this tab, so full screen or a refresh does not restart the 5 minutes.
  useEffect(() => {
    if (!current || current.feedback) return;
    const timer = setInterval(() => {
      const started = Number(sessionStorage.getItem(`started-${current.id}`));
      if (started && Date.now() - started >= ASK_AFTER_MS && !sessionStorage.getItem(`asked-${current.id}`)) {
        sessionStorage.setItem(`asked-${current.id}`, "yes");
        setRating(true);
      }
    }, 5000);
    return () => clearInterval(timer);
  }, [current]);

  /** Shows the user's message at once, then replaces it with the saved question and reply. */
  async function exchange(shownText: string, status: string, call: () => ReturnType<typeof api.send>) {
    const before = messages;
    const temporary: Message = {
      id: -1, role: "user", content: shownText, created_at: new Date().toISOString(), jobs: [],
    };
    setMessages([...before, temporary]);
    setBusy(status);
    setError("");
    try {
      const result = await call();
      const startKey = `started-${result.conversation.id}`;
      if (!sessionStorage.getItem(startKey)) sessionStorage.setItem(startKey, String(Date.now()));
      setNewId(result.messages[1].id);
      show(result.conversation, [...before, ...result.messages]);
      loadChats();
      api.label(result.conversation.id);
      return true;
    } catch (e) {
      setMessages(before);
      setError((e as Error).message);
      return false;
    } finally {
      setBusy("");
    }
  }

  async function send(text: string) {
    text = text.trim();
    if (!text || busy) return;
    setDraft("");
    if (!(await exchange(text, "typing…", () => api.send(text, current?.id ?? null)))) setDraft(text);
  }

  async function upload(file: File | undefined) {
    if (!file || busy) return;
    if (file.type.startsWith("image/")) {
      await exchange(RESUME_MESSAGE, "reading your photo…", async () => {
        const text = await readPhoto(file).catch(() => {
          throw new Error("I could not read that photo. Please try a clearer one, or a PDF or Word file.");
        });
        setBusy("finding jobs…");
        return api.upload(text, current?.id ?? null);
      });
      return;
    }
    if (file.size > 4 * 1024 * 1024) return setError("That file is too large. Please upload a resume under 4 MB.");
    await exchange(RESUME_MESSAGE, "reading your resume…", () => api.upload(file, current?.id ?? null));
  }

  const picked = (e: ChangeEvent<HTMLInputElement>) => { upload(e.target.files?.[0]); e.target.value = ""; };
  const pick = (input: RefObject<HTMLInputElement | null>) => { setAttach(false); input.current?.click(); };

  async function remove(id: string) {
    setDeleting(null);
    try {
      await api.remove(id);
      if (current?.id === id) { show(null, []); setRating(false); }
      loadChats();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <div className={`chat-app ${showList ? "list-open" : ""} ${compact ? "compact" : ""}`}>
      <aside>
        <header>
          <button className="icon back" aria-label="Back to the chat" onClick={() => setShowList(false)}><Icon name="back" /></button>
          <h1>Chats</h1>
          <button className="primary" disabled={!!busy} onClick={() => { show(null, []); setRating(false); setShowList(false); setError(""); textBox.current?.focus(); }}>+ New chat</button>
        </header>
        <nav>
          {chats?.length === 0 && <p className="muted empty">Your chats will be saved here.</p>}
          {chats?.map((chat) => (
            <div key={chat.id} className={`chat-item ${chat.id === current?.id ? "active" : ""}`}>
              <button className="chat-open" disabled={!!busy} onClick={() => open(chat.id)}>
                <span className="chat-title"><strong>{chat.title}</strong><small>{day(chat.updated_at)}</small></span>
                <span className="muted preview">{(chat.last_message ?? "").replace(/\*\*/g, "")}</span>
              </button>
              {deleting === chat.id
                ? <span className="confirm"><button className="danger" onClick={() => remove(chat.id)}>Delete</button><button onClick={() => setDeleting(null)}>Keep</button></span>
                : <button className="icon" disabled={!!busy} aria-label={`Delete chat: ${chat.title}`} onClick={() => setDeleting(chat.id)}><Icon name="trash" /></button>}
            </div>
          ))}
        </nav>
      </aside>

      <main>
        <header>
          <button className="icon back" aria-label="Show chats" onClick={() => setShowList(true)}><Icon name="menu" /></button>
          <div className="avatar"><Mascot /></div>
          <div className="who"><strong>Alumnx AI Assistant</strong><span className="sr-only" role="status">{busy}</span></div>
          {current && !current.feedback && <button className="icon light" aria-label="Rate this chat" title="Rate this chat" onClick={() => setRating(true)}><Icon name="star" /></button>}
          {onExpand && <button className="icon light" disabled={!!busy} aria-label="Open full screen" title="Full screen" onClick={onExpand}><Icon name="expand" /></button>}
          <button className="icon light" aria-label="Close chat" title="Close" onClick={onClose}><Icon name="close" /></button>
        </header>

        <section className="messages">
          {messages.length === 0 && !busy && chats && (chats.length === 0 ? (
            <div className="welcome">
              <h2>Hi, welcome to Alumnx</h2>
              <p>Ask about our programs and fees, get career advice, or send your resume to see jobs that fit you.</p>
              <div className="suggestions">
                {SUGGESTIONS.map((text) => <button key={text} onClick={() => send(text)}>{text}</button>)}
                <button onClick={() => fileInput.current?.click()}>Find jobs for my resume</button>
              </div>
              <p className="muted">We remove your name, phone, email and links before the AI reads your resume. We don't keep the file.</p>
            </div>
          ) : (
            <div className="row theirs"><div className="bubble">Welcome back. What can I help you with?</div></div>
          ))}
          {messages.map((m) => <Bubble key={m.id} message={m} isNew={m.id === newId} onStep={scrollDown} onTyped={() => setNewId(null)} />)}
          {busy && <div className="row theirs"><div className="bubble typing" aria-hidden><i /><i /><i /></div></div>}
          <div ref={end} />
        </section>

        {rating && current && (
          <FeedbackCard key={current.id} chatId={current.id} onClose={() => setRating(false)}
            onSaved={(feedback) => setCurrent((now) => now && { ...now, feedback })} />
        )}
        {error && <div className="error" role="alert"><span>{error}</span><button className="icon" aria-label="Close" onClick={() => setError("")}><Icon name="close" /></button></div>}
        <form onSubmit={(e) => { e.preventDefault(); send(draft); }}>
          <input ref={fileInput} type="file" hidden accept=".pdf,.docx" onChange={picked} />
          <input ref={photoInput} type="file" hidden accept="image/jpeg,image/png,image/webp" onChange={picked} />
          <input ref={cameraInput} type="file" hidden accept="image/*" capture="environment" onChange={picked} />
          <div className="attach">
            {attach && (
              <div className="attach-menu">
                <button type="button" onClick={() => pick(fileInput)}><Icon name="file" />File</button>
                <button type="button" onClick={() => pick(photoInput)}><Icon name="photo" />Photo</button>
                <button type="button" className="phone-only" onClick={() => pick(cameraInput)}><Icon name="camera" />Camera</button>
              </div>
            )}
            <button type="button" className="icon" disabled={!!busy} aria-expanded={attach} aria-label="Attach" title="Attach" onClick={() => setAttach(!attach)}><Icon name="attach" /></button>
          </div>
          <textarea ref={textBox} rows={1} value={draft} maxLength={1000} placeholder="Type a message" aria-label="Message"
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(draft); } }} />
          <button className="send" disabled={!!busy || !draft.trim()} aria-label="Send"><Icon name="send" /></button>
        </form>
      </main>
    </div>
  );
}
