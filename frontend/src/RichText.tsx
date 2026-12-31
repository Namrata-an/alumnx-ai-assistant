import type { ReactNode } from "react";

const PATTERN = /(\*\*[^*\n]+\*\*|https?:\/\/[^\s)]+|[\w.+-]+@[\w-]+\.[\w.]+\w)/g;

function inline(text: string): ReactNode[] {
  return text.split(PATTERN).map((part, i) => {
    if (i % 2 === 0) return part;
    if (part.startsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
    const href = part.startsWith("http") ? part : `mailto:${part}`;
    return <a key={i} href={href} target="_blank" rel="noopener noreferrer">{part}</a>;
  });
}

/** Shows bold text, links and lists. It never inserts raw HTML, so a reply cannot run code. */
export function RichText({ text }: { text: string }) {
  return (
    <>
      {text.split("\n").map((line, i) => {
        const bullet = line.match(/^\s*[-*•]\s+(.*)/);
        if (bullet) return <div key={i} className="bullet">{inline(bullet[1])}</div>;
        return <div key={i} className="line">{inline(line)}</div>;
      })}
    </>
  );
}
