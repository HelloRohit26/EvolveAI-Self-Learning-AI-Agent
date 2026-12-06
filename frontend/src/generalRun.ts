import type { Activity, AnalystEvent, Evaluation } from "./types";

/** State of a general-mode run (plan, tools, self-check, retries, learning). */
export interface GeneralRun {
  task: string;
  plan: string[];
  attempt: number;
  answer: string;
  evaluation: Evaluation | null;
  attempts: number;
  finished: boolean;
  learning: boolean;
  learned: { type: string; text: string }[] | null;
  activity: Activity[];
  error: string;
}

export const EMPTY_GENERAL: GeneralRun = {
  task: "", plan: [], attempt: 0, answer: "", evaluation: null, attempts: 0, finished: false,
  learning: false, learned: null, activity: [], error: "",
};

let nextId = 100000;
const act = (kind: Activity["kind"], text: string, detail?: string[]): Activity => ({ id: nextId++, kind, text, detail });
const clip = (s: string, n = 150) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);

const TOOL_LABEL: Record<string, string> = {
  run_python_code: "Ran Python code",
  calculator: "Used the calculator",
  current_datetime: "Checked the date and time",
  run_sql: "Ran a SQL query",
  describe_table: "Inspected a table",
  list_tables: "Listed the tables",
};

export function reduceGeneral(s: GeneralRun, ev: AnalystEvent): GeneralRun {
  const push = (...items: Activity[]) => {
    const list = s.activity.length && s.activity[s.activity.length - 1].kind === "status" ? s.activity.slice(0, -1) : s.activity;
    return [...list, ...items];
  };
  if (ev.type === "step") {
    switch (ev.node) {
      case "retrieve_memory":
        return {
          ...s,
          activity: push(
            ev.memories
              ? act("memory", `Recalled ${ev.memories} relevant memor${ev.memories > 1 ? "ies" : "y"}`, ev.items.map((x: string) => clip(x, 120)))
              : act("memory", "No relevant memories yet: solving from scratch"),
            act("status", "Planning"),
          ),
        };
      case "planner":
        return {
          ...s, plan: ev.plan, attempt: ev.attempt,
          activity: push(act("plan", ev.attempt > 1 ? `New plan (attempt ${ev.attempt})` : "Made a plan", ev.plan), act("status", "Working through the plan")),
        };
      case "executor": {
        const tools = (ev.tool_calls as { name: string; result: string }[]).map((t) =>
          act("tool", TOOL_LABEL[t.name] ?? `Used ${t.name}`, [clip(t.result.replace(/\s+/g, " ").trim() || "done", 110)]),
        );
        return { ...s, activity: push(...tools, act("panel", `Wrote an answer (${ev.seconds}s)`), act("status", "Checking my own work")) };
      }
      case "evaluate":
        return {
          ...s,
          activity: push(
            ev.passed
              ? act("check", `Self-check passed · score ${ev.score.toFixed(2)}`)
              : act("error", `Self-check failed · score ${ev.score.toFixed(2)}`, [clip(ev.feedback, 220), ...ev.errors.map((e: string) => clip(e, 160))]),
          ),
        };
    }
    return s;
  }
  if (ev.type === "done") {
    return {
      ...s, answer: ev.final_output ?? "", evaluation: ev.evaluation, attempts: ev.attempts, plan: ev.plan?.length ? ev.plan : s.plan,
      finished: true, learning: true,
      activity: push(act("done", "Answer ready"), act("status", "Reflecting on the task to learn from it")),
    };
  }
  if (ev.type === "learned") {
    const rules = ev.rules as { type: string; text: string }[];
    return {
      ...s, learning: false, learned: rules,
      activity: push(
        rules.length
          ? act("memory", `Learned ${rules.length} new lesson${rules.length > 1 ? "s" : ""}`, rules.map((r) => clip(r.text, 140)))
          : act("insight", ev.reflected ? "Reflected, nothing new worth remembering" : "Clean first-try pass: saved the episode, no new lesson needed"),
      ),
    };
  }
  if (ev.type === "error") {
    const msg = ev.detail ?? ev.message ?? "Something went wrong.";
    return { ...s, error: msg, finished: true, learning: false, activity: push(act("error", msg)) };
  }
  return s;
}

export function startGeneral(task: string): GeneralRun {
  return { ...EMPTY_GENERAL, task, activity: [act("status", "Looking through my memory")] };
}
