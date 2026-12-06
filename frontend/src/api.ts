import type { AnalystEvent, AnalystInfo } from "./types";

const API = "/api";

export async function fetchInfo(): Promise<AnalystInfo> {
  const res = await fetch(`${API}/analyst/info`);
  if (!res.ok) throw new Error(`Backend answered ${res.status}`);
  return res.json();
}

/** POST a question and call onEvent for every Server-Sent Event the analyst sends. */
export async function streamDashboard(
  question: string,
  useMemory: boolean,
  onEvent: (ev: AnalystEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API}/analyst/dashboard/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, use_memory: useMemory }),
    signal,
  });
  if (!res.ok || !res.body) {
    const text = await res.text().catch(() => "");
    let detail = text;
    try {
      detail = JSON.parse(text).detail ?? text;
    } catch {
      /* not JSON */
    }
    throw new Error(detail || `Backend answered ${res.status}`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    let cut: number;
    while ((cut = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      const data = block
        .split("\n")
        .filter((l) => l.startsWith("data:"))
        .map((l) => l.slice(5).trimStart())
        .join("\n");
      if (data) onEvent(JSON.parse(data));
    }
  }
}
