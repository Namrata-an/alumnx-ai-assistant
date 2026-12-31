export type Sentiment = "happy" | "neutral" | "not_happy";
export type Call = { stage: string; model: string; input_tokens: number; output_tokens: number; cost_usd: number };
export type Job = { title: string; company: string; location: string; url: string; score: number | null; reason: string };
export type Message = {
  id: number; role: "user" | "assistant"; content: string; created_at: string;
  jobs: Job[];
};
export type QuestionCost = {
  id: number; created_at: string; category: string | null;
  ai_sentiment: Sentiment | null; answered: boolean | null; usage: Call[];
};
export type Conversation = { id: string; title: string; feedback: Sentiment | null };
export type ConversationItem = { id: string; title: string; updated_at: string; last_message: string | null };
export type Exchange = { conversation: Conversation; messages: Message[] };
export type ChatRow = {
  id: string; updated_at: string; feedback: Sentiment | null; feedback_comment: string;
  questions: number; unanswered: number; main_category: string | null; ai_latest: Sentiment | null; ai_reason: string | null;
  tokens: number; cost_usd: number;
};
export type Activity = { time: string; conversations: number; questions: number; tokens: number; cost_usd: number };
export type DashboardData = {
  usd_to_inr: number;
  totals: {
    conversations: number; questions: number; unanswered: number; resumes: number;
    input_tokens: number; output_tokens: number; cost_usd: number;
  };
  categories: { name: string; count: number; unanswered: number }[];
  sentiment: { source: "human" | "ai"; sentiment: Sentiment; topic: string; count: number }[];
  activity: Activity[];
  stages: (Call & { calls: number })[];
  conversations: ChatRow[];
};

/** A random ID kept in this browser. It is what brings a person's chats back next time. */
function visitorId() {
  let id = localStorage.getItem("visitor-id");
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem("visitor-id", id);
  }
  return id;
}

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const headers: Record<string, string> = { "X-Visitor-Id": visitorId() };
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { method, headers, body: isForm ? body : body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new Error("No connection. Please check your internet and try again.");
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Something went wrong. Please try again.");
  return data as T;
}

export const api = {
  conversations: () => request<ConversationItem[]>("/conversations"),
  open: (id: string) => request<Exchange>(`/conversations/${id}`),
  remove: (id: string) => request<void>(`/conversations/${id}`, "DELETE"),
  /** Asks for the dashboard label of the last reply. If it fails, the user is not affected. */
  label: (id: string) => request<void>(`/conversations/${id}/label`, "POST").catch(() => undefined),
  send: (text: string, conversation_id: string | null) => request<Exchange>("/chat", "POST", { text, conversation_id }),
  /** content: a PDF or Word file, or the text read from a photo */
  upload: (content: File | string, conversationId: string | null) => {
    const form = new FormData();
    form.append(typeof content === "string" ? "text" : "file", content);
    if (conversationId) form.append("conversation_id", conversationId);
    return request<Exchange>("/resume", "POST", form);
  },
  feedback: (id: string, value: Sentiment, comment: string) => request<void>(`/conversations/${id}/feedback`, "PUT", { value, comment }),
  conversationCosts: (id: string) => request<QuestionCost[]>(`/dashboard/conversations/${id}`),
  dashboard: (days: number) => request<DashboardData>(`/dashboard?days=${days}`),
};

export const number = (value: number) => Number(value).toLocaleString("en-IN");
export const rupees = (usd: number, rate = 94) => {
  const value = usd * rate;
  return `₹${value.toFixed(value > 0 && value < 0.1 ? 3 : 2)}`;
};
export const tokens = (calls: Call[]) => calls.reduce((sum, c) => sum + c.input_tokens + c.output_tokens, 0);
export const cost = (calls: Call[]) => calls.reduce((sum, c) => sum + c.cost_usd, 0);

export const STAGES: Record<string, string> = {
  choose_tool: "Understand and choose a tool",
  search_embedding: "Search the Knowledge Base",
  resume_analysis: "Analyse the resume",
  choose_job_search: "Choose the job search",
  write_reply: "Write the reply",
  label_message: "Label question and sentiment",
  kb_indexing: "Index the Knowledge Base (one time)",
};
export const FACES: Record<Sentiment, { icon: string; label: string }> = {
  happy: { icon: "😊", label: "Happy" },
  neutral: { icon: "😐", label: "Neutral" },
  not_happy: { icon: "🙁", label: "Not happy" },
};
