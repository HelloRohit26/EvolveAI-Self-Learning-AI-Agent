import type { AnalystEvent, AnalystInfo, Mode } from "./types";

const API = "/api";

/** Tables and learned lessons. Analyst mode lists database rules; general mode lists the other lessons. */
export async function fetchInfo(mode: Mode): Promise<AnalystInfo> {
  const res = await fetch(`${API}/analyst/info?mode=${mode}`);
  if (!res.ok) throw new Error(`Backend answered ${res.status}`);
  return res.json();
}

/** Analyst mode: build a dashboard, one event per step. */
export function streamDashboard(question: string, useMemory: boolean, onEvent: (ev: AnalystEvent) => void, signal: AbortSignal) {
  return streamSSE(`${API}/analyst/dashboard/stream`, { question, use_memory: useMemory }, onEvent, signal);
}

/** General mode: plan, use tools, self-check, retry; then learn from the task. */
export function streamTask(task: string, mode: Mode, useMemory: boolean, onEvent: (ev: AnalystEvent) => void, signal: AbortSignal) {
  return streamSSE(`${API}/run/stream`, { task, mode, use_memory: useMemory, learn: true }, onEvent, signal);
}

/** POST a JSON body and call onEvent for every Server-Sent Event. `type` is the event name. */
async function streamSSE(url: string, body: object, onEvent: (ev: AnalystEvent) => void, signal: AbortSignal): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok || !res.body) {
    const text = await res.text().catch(() => "");
    let detail = text;
    try {
      const parsed = JSON.parse(text).detail;
      detail = typeof parsed === "string" ? parsed : JSON.stringify(parsed);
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
      let event = "message";
      const data: string[] = [];
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
      }
      if (data.length) onEvent({ type: event, ...JSON.parse(data.join("\n")) });
    }
  }
}
