import { useState } from "react";
import { Chat } from "./Chat";
import { Icon } from "./Icon";
import { Mascot } from "./Mascot";

const CARDS = [
  { title: "AI FDE Accelerator", text: "A live 6-week program where engineers build and deploy AI agents, RAG apps and MCP tools." },
  { title: "Personalised AI Mentorship", text: "One-on-one guidance from Vijender Pochampally for senior professionals." },
  { title: "Alumnx Jobs", text: "AI, data and software jobs. Send your resume in the chat to see which ones fit." },
];

/** A sample page that shows how the assistant sits in the corner of a website. */
export function Home({ onExpand }: { onExpand: () => void }) {
  const [open, setOpen] = useState(false);
  const [started, setStarted] = useState(false); // once opened, the chat stays loaded while it is closed
  const [hint, setHint] = useState(true);
  const show = () => { setStarted(true); setOpen(true); setHint(false); };

  return (
    <div className="home">
      <header><strong>Alumnx AI Labs</strong></header>
      <div className="hero">
        <h1>Learn AI by building it.<br />Get hired for it.</h1>
        <p>Questions about our programs or your career? Ask away, or send your resume to see jobs that fit.</p>
        <button className="primary" onClick={show}>Start a chat</button>
      </div>
      <div className="home-cards">
        {CARDS.map((card) => <div key={card.title} className="card"><h2>{card.title}</h2><p>{card.text}</p></div>)}
      </div>
      <footer>Demo page made for the AI FDE Talent Hunt. The official website is <a href="https://alumnx.com" target="_blank" rel="noopener noreferrer">alumnx.com</a>.</footer>

      {started && (
        <div className="widget" role="dialog" aria-label="Alumnx AI Assistant" hidden={!open}>
          <Chat compact onExpand={onExpand} onClose={() => setOpen(false)} />
        </div>
      )}
      {!open && (
        <div className="launcher">
          {hint && <div className="hint"><button onClick={show}>Need help?</button><button aria-label="Hide this message" onClick={() => setHint(false)}><Icon name="close" /></button></div>}
          <button className="launch" aria-label="Open chat" onClick={show}><Mascot wave /></button>
        </div>
      )}
    </div>
  );
}
