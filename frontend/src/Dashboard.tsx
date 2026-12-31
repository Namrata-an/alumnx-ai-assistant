import { Fragment, useEffect, useRef, useState } from "react";
import { api, cost, FACES, number, rupees, STAGES, tokens } from "./api";
import type { Activity, ChatRow, DashboardData, QuestionCost, Sentiment } from "./api";
import { Icon } from "./Icon";
import { Mascot } from "./Mascot";

type Money = (usd: number) => string;
const ORDER: Sentiment[] = ["happy", "neutral", "not_happy"];
const NAMES: Record<Sentiment, string> = { happy: "Happy", neutral: "Neutral", not_happy: "Sad" };
const PERIODS = [{ days: 1, label: "24 hours" }, { days: 7, label: "7 days" }, { days: 30, label: "30 days" }];
const percent = (part: number, all: number) => (all ? Math.round((100 * part) / all) : 0);
const plural = (count: number, word: string) => `${number(count)} ${word}${count === 1 ? "" : "s"}`;
/** The user's own rating wins over the AI's guess. */
const feeling = (chat: ChatRow) => chat.feedback ?? chat.ai_latest;
const needsAttention = (chat: ChatRow) => feeling(chat) === "not_happy" || chat.unanswered > 0;

function Switch<T extends string | number>({ options, value, onChange, label, plain }:
  { options: { value: T; label: string }[]; value: T; onChange: (value: T) => void; label: string; plain?: boolean }) {
  return (
    <div className={`switch ${plain ? "plain" : ""}`} role="group" aria-label={label}>
      {options.map((o) => <button key={o.value} aria-pressed={o.value === value} onClick={() => onChange(o.value)}>{o.label}</button>)}
    </div>
  );
}

function Summary({ data, period }: { data: DashboardData; period: string }) {
  const { totals, categories, conversations } = data;
  if (!totals.questions) return <section className="card summary"><p>No chats in this period yet.</p></section>;
  const attention = conversations.filter(needsAttention).length;
  return (
    <section className="card summary">
      <p>
        In the last {period}, people asked <strong>{plural(totals.questions, "question")}</strong> in {plural(totals.conversations, "conversation")}
        {categories[0] && <>, mostly about <strong>{categories[0].name.toLowerCase()}</strong></>}.{" "}
        {attention ? <><strong>{plural(attention, "chat")}</strong> {attention === 1 ? "needs" : "need"} your attention.</> : "Nothing needs your attention."}
      </p>
    </section>
  );
}

/** A line like a stock chart. Pointing at a date (or tapping it on a phone) shows its numbers. */
function ActivityChart({ activity, byHour, money }: { activity: Activity[]; byHour: boolean; money: Money }) {
  const [picked, setPicked] = useState<string | null>(null);
  const top = Math.max(...activity.map((a) => a.questions), 1);
  const name = (time: string) => new Date(time).toLocaleString("en-IN", byHour ? { hour: "numeric" } : { day: "numeric", month: "short" });
  // Positions in percent, so the line fits any width.
  const points = activity.map((a, i) => ({ ...a, x: (100 * (i + 0.5)) / activity.length, y: 94 - (74 * a.questions) / top }));
  const line = points.map((p) => `${p.x},${p.y}`).join(" ");
  const chosen = points.find((p) => p.time === picked);
  const every = Math.ceil(points.length / 7);
  if (!points.length) return null;
  return (
    <section className="card">
      <div className="card-top"><div><h2>Activity</h2><p className="muted">Questions per {byHour ? "hour" : "day"}. Move over the line to see more.</p></div></div>
      <div className="stock" onMouseLeave={() => setPicked(null)}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden>
          <defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#f26b0f" stopOpacity=".28" /><stop offset="1" stopColor="#f26b0f" stopOpacity="0" /></linearGradient></defs>
          <polygon points={`${points[0].x},94 ${line} ${points[points.length - 1].x},94`} fill="url(#fade)" />
          <polyline points={line} fill="none" stroke="#f26b0f" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
        </svg>
        {points.map((p) => (
          <button key={p.time} style={{ left: `${p.x - 50 / points.length}%`, width: `${100 / points.length}%` }} aria-pressed={picked === p.time}
            aria-label={`${name(p.time)}: ${plural(p.conversations, "conversation")}, ${plural(p.questions, "question")}, ${number(p.tokens)} tokens, ${money(p.cost_usd)}`}
            onMouseEnter={() => setPicked(p.time)} onFocus={() => setPicked(p.time)} onBlur={() => setPicked(null)} onClick={() => setPicked(p.time)} />
        ))}
        {chosen && (
          <>
            <i className="stock-line" style={{ left: `${chosen.x}%` }} />
            <i className="stock-dot" style={{ left: `${chosen.x}%`, top: `${chosen.y}%` }} />
            <div className="stock-info" style={chosen.x > 50 ? { right: `calc(${100 - chosen.x}% + 12px)` } : { left: `calc(${chosen.x}% + 12px)` }} role="status">
              <strong>{name(chosen.time)}</strong>
              <span>Conversations <b>{number(chosen.conversations)}</b></span><span>Questions <b>{number(chosen.questions)}</b></span>
              <span>Tokens <b>{number(chosen.tokens)}</b></span><span>Cost <b>{money(chosen.cost_usd)}</b></span>
            </div>
          </>
        )}
      </div>
      <div className="stock-dates">
        {points.map((p, i) => (points.length - 1 - i) % every === 0 && <span key={p.time} style={{ left: `${p.x}%` }}>{name(p.time)}</span>)}
      </div>
    </section>
  );
}

/** A small box with three faces. Clicking a face opens a popup that shows why people felt that way. */
function Feelings({ data }: { data: DashboardData }) {
  const [open, setOpen] = useState<Sentiment | null>(null);
  const popup = useRef<HTMLDialogElement>(null);
  const count = (key: Sentiment | null, source?: "human" | "ai") =>
    data.sentiment.filter((s) => (!key || s.sentiment === key) && (!source || s.source === source)).reduce((sum, s) => sum + s.count, 0);
  const show = (key: Sentiment) => { setOpen(key); popup.current?.showModal(); };
  return (
    <div className="card">
      <span>How users feel</span>
      <div className="faces">
        {ORDER.map((key) => (
          <button key={key} aria-haspopup="dialog" title={`${NAMES[key]}: ${plural(count(key), "chat")}. Click to see why.`} aria-label={`${NAMES[key]}, ${percent(count(key), count(null))}%, see why`} onClick={() => show(key)}>
            <i>{FACES[key].icon}</i><strong>{percent(count(key), count(null))}%</strong>
          </button>
        ))}
      </div>
      <small>{count(null, "human")} rated by users · {count(null, "ai")} by AI</small>
      <dialog ref={popup} className="popup" aria-labelledby="feeling-title" onClose={() => setOpen(null)} onClick={(e) => { if (e.target === popup.current) popup.current.close(); }}>
        {open && (
          <div className="popup-body">
            <header><i>{FACES[open].icon}</i><h2 id="feeling-title">{NAMES[open]}<small>{plural(count(open), "chat")}, {percent(count(open), count(null))}% of all</small></h2>
              <button className="icon" aria-label="Close" onClick={() => popup.current?.close()}><Icon name="close" /></button></header>
            <FeelingAnalysis feeling={open} data={data} human={count(open, "human")} ai={count(open, "ai")} />
          </div>
        )}
      </dialog>
    </div>
  );
}

function FeelingAnalysis({ feeling: key, data, human, ai }: { feeling: Sentiment; data: DashboardData; human: number; ai: number }) {
  const topics = new Map<string, number>();
  for (const s of data.sentiment) if (s.sentiment === key) topics.set(s.topic, (topics.get(s.topic) ?? 0) + s.count);
  const sorted = [...topics].sort((a, b) => b[1] - a[1]);
  const chats = data.conversations.filter((c) => feeling(c) === key);
  const rated = chats.filter((c) => c.feedback);
  const guessed = chats.filter((c) => !c.feedback);
  if (!human && !ai) return <div className="analysis"><p className="muted">No {NAMES[key].toLowerCase()} chats in this period.</p></div>;
  return (
    <div className="analysis">
      <div>
        <h3>What these chats were about</h3>
        <div className="bars">
          {sorted.map(([name, n]) => (
            <div key={name}><span>{name}</span><div className="track"><i style={{ width: `${(100 * n) / sorted[0][1]}%` }} /></div><b>{n}</b></div>
          ))}
        </div>
      </div>
      <div>
        <h3>Human Provided <span className="muted">{plural(human, "chat")} rated by the user</span></h3>
        {rated.slice(0, 5).map((c) => <p key={c.id} className="why">{c.feedback_comment ? `“${c.feedback_comment}”` : "No comment written."}<small>{c.main_category} · Chat {c.id}</small></p>)}
        {human === 0 && <p className="muted">None yet.</p>}
        <h3>AI Evaluated <span className="muted">{plural(ai, "chat")} judged by the AI</span></h3>
        {guessed.slice(0, 5).map((c) => <p key={c.id} className="why">{c.ai_reason || "No reason saved for this chat."}<small>{c.main_category} · Chat {c.id}</small></p>)}
        {ai === 0 && <p className="muted">None yet.</p>}
        {(rated.length > 5 || guessed.length > 5) && <p className="muted">Showing the latest 5 of each.</p>}
      </div>
    </div>
  );
}

/** Opens under a chat: what each question used, stage by stage. */
function ChatCosts({ id, money }: { id: string; money: Money }) {
  const [questions, setQuestions] = useState<QuestionCost[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { api.conversationCosts(id).then(setQuestions).catch(() => setFailed(true)); }, [id]);
  if (failed) return <p className="muted">Could not load this chat. Please try again.</p>;
  if (!questions) return <p className="muted">Loading…</p>;
  return (
    <table className="usage">
      <thead><tr><th>Question and stage</th><th>AI Evaluated</th><th>Input tokens</th><th>Output tokens</th><th>Cost</th></tr></thead>
      <tbody>
        {questions.map((q, i) => (
          <Fragment key={q.id}>
            <tr className="question">
              <td>Question {i + 1}: {q.category ?? "not labelled"} {q.answered === false && <span className="flag">Not answered</span>}</td>
              <td>{q.ai_sentiment ? NAMES[q.ai_sentiment] : "–"}</td>
              <td colSpan={2}>{number(tokens(q.usage))} in total</td>
              <td>{money(cost(q.usage))}</td>
            </tr>
            {q.usage.map((call, j) => (
              <tr key={j}><td>{STAGES[call.stage] ?? call.stage}<small>{call.model}</small></td><td /><td>{number(call.input_tokens)}</td><td>{number(call.output_tokens)}</td><td>{money(call.cost_usd)}</td></tr>
            ))}
          </Fragment>
        ))}
      </tbody>
    </table>
  );
}

function Chats({ chats, money, expanded, onToggle }: { chats: ChatRow[]; money: Money; expanded: boolean; onToggle: () => void }) {
  const [filter, setFilter] = useState<"all" | "attention" | "rated">("all");
  const [open, setOpen] = useState<string | null>(null);
  const attention = chats.filter(needsAttention);
  const rated = chats.filter((c) => c.feedback);
  const shown = filter === "attention" ? attention : filter === "rated" ? rated : chats;
  return (
    <section className="card" id="chats">
      <button className="fold" aria-expanded={expanded} onClick={onToggle}>
        <span><h2>Chats</h2><small>{plural(chats.length, "chat")} · {attention.length} {attention.length === 1 ? "needs" : "need"} attention</small></span>
        <Icon name="down" />
      </button>
      {expanded && <><div className="card-top fold-body">
        <p className="muted">Click a date to see that chat's tokens and cost. Messages are not shown, to protect users.</p>
        <Switch plain label="Filter chats" value={filter} onChange={setFilter} options={[
          { value: "all", label: `All ${chats.length}` }, { value: "attention", label: `Needs attention ${attention.length}` }, { value: "rated", label: `Rated ${rated.length}` }]} />
      </div>
      {shown.length === 0 ? <p className="muted">No chats here.</p> : (
        <div className="scroll"><table className="chats">
          <thead><tr><th>Last active</th><th>Main topic</th><th>Human Provided</th><th>AI Evaluated</th><th>Needs attention</th><th>Questions</th><th>Tokens</th><th>Cost</th></tr></thead>
          <tbody>{shown.map((c) => (
            <Fragment key={c.id}>
              <tr>
                <td><button className="link" aria-expanded={open === c.id} onClick={() => setOpen(open === c.id ? null : c.id)}>{new Date(c.updated_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</button><small>Chat {c.id}</small></td>
                <td>{c.main_category ?? "–"}</td>
                <td>{c.feedback ? NAMES[c.feedback] : "–"}</td>
                <td>{c.ai_latest ? NAMES[c.ai_latest] : "–"}</td>
                <td>{feeling(c) === "not_happy" && <span className="flag">Sad</span>}{c.unanswered > 0 && <span className="flag">{c.unanswered} not answered</span>}{!needsAttention(c) && "–"}</td>
                <td>{c.questions}</td><td>{number(c.tokens)}</td><td>{money(c.cost_usd)}</td>
              </tr>
              {open === c.id && <tr className="detail"><td colSpan={8}><ChatCosts id={c.id} money={money} /></td></tr>}
            </Fragment>
          ))}</tbody>
        </table></div>
      )}</>}
    </section>
  );
}

/** Stages grouped into five parts, always in this order so each part keeps its colour. */
const COST_PARTS = [
  { name: "Writing replies", color: "#3557a5", stages: ["write_reply"] },
  { name: "Understanding questions", color: "#f26b0f", stages: ["choose_tool", "choose_job_search"] },
  { name: "Labels for this dashboard", color: "#1a9e8f", stages: ["label_message"] },
  { name: "Reading resumes", color: "#8a4fbf", stages: ["resume_analysis"] },
  { name: "Searching the document", color: "#ee7fac", stages: ["search_embedding", "kb_indexing"] },
];
const RADIUS = 78;
const AROUND = 2 * Math.PI * RADIUS;

function CostRing({ data, money }: { data: DashboardData; money: Money }) {
  const [picked, setPicked] = useState<string | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  const total = data.stages.reduce((sum, s) => sum + s.cost_usd, 0);
  let start = 0;
  const parts = COST_PARTS.map((part) => {
    const stages = data.stages.filter((s) => part.stages.includes(s.stage));
    const spent = stages.reduce((sum, s) => sum + s.cost_usd, 0);
    const item = { ...part, stages, spent, start };
    start += total ? spent / total : 0;
    return item;
  }).filter((p) => p.spent > 0);
  const chosen = parts.find((p) => p.name === picked);
  const shown = parts.find((p) => p.name === hovered) ?? chosen;
  const share = (spent: number) => { const n = percent(spent, total); return n ? `${n}%` : "under 1%"; };
  const pick = (name: string) => { setPicked(picked === name ? null : name); setAll(false); };
  const rows = all ? data.stages : chosen?.stages ?? [];
  if (!total) return <section className="card"><h2>Money spent on AI</h2><p className="muted">Nothing spent in this period.</p></section>;
  return (
    <section className="card">
      <div className="card-top"><div><h2>Money spent on AI</h2><p className="muted">Move over a part to see what it cost. Click it for its tokens.</p></div></div>
      <div className="ring-row">
        <div className="ring">
          <svg viewBox="0 0 200 200" role="group" aria-label="Money spent on AI, by part">
            {parts.map((p) => {
              const length = (p.spent / total) * AROUND;
              const gap = parts.length > 1 ? Math.min(2, length / 2) : 0;
              return (
                <circle key={p.name} cx="100" cy="100" r={RADIUS} fill="none" stroke={p.color} strokeWidth={shown === p ? 34 : 27}
                  strokeDasharray={`${length - gap} ${AROUND - length + gap}`} strokeDashoffset={-p.start * AROUND} transform="rotate(-90 100 100)"
                  opacity={shown && shown !== p ? 0.35 : 1} onMouseEnter={() => setHovered(p.name)} onMouseLeave={() => setHovered(null)} onClick={() => pick(p.name)}>
                  <title>{`${p.name}: ${money(p.spent)} (${share(p.spent)})`}</title>
                </circle>
              );
            })}
          </svg>
          <div className="ring-middle" aria-live="polite">
            <b>{money(shown ? shown.spent : total)}</b>
            <small>{shown ? <>{shown.name}<br />{share(shown.spent)}</> : "Total spent"}</small>
          </div>
        </div>
        <div className="parts">
          {parts.map((p) => (
            <button key={p.name} aria-pressed={chosen === p} onMouseEnter={() => setHovered(p.name)} onMouseLeave={() => setHovered(null)} onClick={() => pick(p.name)}>
              <i style={{ background: p.color }} /><span>{p.name}</span><b>{money(p.spent)}</b><small>{share(p.spent)}</small>
            </button>
          ))}
          <button className="link all-steps" aria-expanded={all} onClick={() => { setAll(!all); setPicked(null); }}>{all ? "Hide all steps" : "Show all steps and tokens"}</button>
        </div>
      </div>
      {rows.length > 0 && (
        <div className="scroll"><table>
          <thead><tr><th>Stage</th><th>Calls</th><th>Input tokens</th><th>Output tokens</th><th>Cost</th></tr></thead>
          <tbody>{rows.map((s) => (
            <tr key={s.stage + s.model}><td>{STAGES[s.stage] ?? s.stage}<small>{s.model}</small></td><td>{number(s.calls)}</td><td>{number(s.input_tokens)}</td><td>{number(s.output_tokens)}</td><td>{money(s.cost_usd)}</td></tr>
          ))}</tbody>
          {all && <tfoot><tr><td><b>Total</b></td><td /><td><b>{number(data.totals.input_tokens)}</b></td><td><b>{number(data.totals.output_tokens)}</b></td><td><b>{money(data.totals.cost_usd)}</b></td></tr></tfoot>}
        </table></div>
      )}
      <p className="muted note">Estimated from Google's list prices at $1 = ₹{data.usd_to_inr}. Tokens are small pieces of text the AI reads (input) and writes (output).</p>
    </section>
  );
}

export function Dashboard() {
  const [days, setDays] = useState(7);
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");
  const [showChats, setShowChats] = useState(false);

  useEffect(() => {
    let active = true;
    const load = () => api.dashboard(days)
      .then((d) => { if (active) { setData(d); setError(""); } })
      .catch((e: Error) => { if (active) setError(e.message); });
    load();
    const timer = setInterval(load, 20_000);
    return () => { active = false; clearInterval(timer); };
  }, [days]);

  const money: Money = (usd) => rupees(usd, data?.usd_to_inr);
  const totals = data?.totals;

  return (
    <>
      <header className="dash-top"><div>
        <div className="avatar"><Mascot /></div>
        <h1>Alumnx Assistant<small>Analytics for the Alumnx team</small></h1>
        <Switch label="Period" value={days} onChange={setDays} options={PERIODS.map((p) => ({ value: p.days, label: p.label }))} />
      </div></header>
      <div className="dashboard">
        {error && <div className="error" role="alert">{error}</div>}
        {!data && !error && <p className="muted">Loading…</p>}
        {data && totals && (
          <>
            <Summary data={data} period={PERIODS.find((p) => p.days === days)!.label} />
            <section className="tiles">
              <button className="card tile-button" title="Open the list of chats" onClick={() => { setShowChats(true); setTimeout(() => document.getElementById("chats")?.scrollIntoView()); }}>
                <span>Conversations</span><b>{number(totals.conversations)}</b><small>{plural(totals.resumes, "resume")} checked</small>
              </button>
              <div className="card"><span>Questions asked</span><b>{number(totals.questions)}</b><small>{number(totals.unanswered)} not answered</small></div>
              <div className="card"><span>Tokens used</span><b>{number(totals.input_tokens + totals.output_tokens)}</b><small>{number(totals.input_tokens)} in · {number(totals.output_tokens)} out</small></div>
              <Feelings data={data} />
              <div className="card"><span>Estimated AI cost</span><b>{money(totals.cost_usd)}</b><small>{totals.questions ? `${money(totals.cost_usd / totals.questions)} per question` : "at list prices"}</small></div>
            </section>

            <div className="two">
              <ActivityChart activity={data.activity} byHour={days === 1} money={money} />
              <section className="card">
                <div className="card-top"><h2>What people ask about</h2></div>
                {data.categories.length === 0 && <p className="muted">No questions yet.</p>}
                <div className="bars">
                  {data.categories.map((c) => (
                    <div key={c.name} title={`${c.name}: ${plural(c.count, "question")}, ${c.unanswered} not answered`}>
                      <span>{c.name}</span>
                      <div className="track"><i style={{ width: `${(100 * c.count) / data.categories[0].count}%` }} /></div>
                      <span><b>{c.count}</b> <span className="muted">({percent(c.count, data.categories.reduce((sum, x) => sum + x.count, 0))}%)</span></span>
                    </div>
                  ))}
                </div>
              </section>
            </div>

            <CostRing data={data} money={money} />

            <Chats chats={data.conversations} money={money} expanded={showChats} onToggle={() => setShowChats(!showChats)} />
          </>
        )}
      </div>
    </>
  );
}
