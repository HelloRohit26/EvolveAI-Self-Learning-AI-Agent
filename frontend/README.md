# EvolveAI Analyst: web app

Two modes, switched with the toggle at the top (the choice is remembered):

- **📊 Analyst**: ask a business question; watch the AI analyst plan, query, fix and
  analyse live, then read the dashboard and the report it produces.
- **💻 General**: give any task (code, maths, questions). Watch it recall memories,
  plan, run Python and the calculator, grade its own answer, retry if needed, and
  learn from the task. Answers render Markdown, code blocks with copy, and math.

```bash
npm install
npm run dev        # http://localhost:5173
```

The backend must be running on port 8000 (`uvicorn src.api.app:app --port 8000` in
`../backend`). Vite forwards `/api/*` to it, so no CORS setup is needed.

| File | What it does |
|---|---|
| `src/App.tsx` | Page layout; turns the analyst's live events into dashboard state |
| `src/api.ts` | Calls the backend and reads the Server-Sent Events stream |
| `src/components/ActivityFeed.tsx` | The agent's steps as they happen |
| `src/components/KpiCard.tsx` | Headline numbers that count up, with change vs the previous period |
| `src/components/ChartPanel.tsx` | Line/area, bar, hbar, stacked, combo, donut, treemap, radar, scatter and table panels, pins on notable points, a live pulse on the latest point, plus loading skeletons |
| `src/components/CustomCharts.tsx` | Gauge (needle dial), funnel and heatmap |
| `src/components/PanelCard.tsx` | Frame for every panel: mouse spotlight, 3D tilt, shine on arrival, full-screen view |
| `src/palettes.ts` | The colour palettes the analyst picks per dashboard, and panel widths in the 12-column grid |
| `src/components/InsightsPanel.tsx` | Headline, findings and recommendations |
| `src/components/ReportView.tsx` | Printable report; Download PDF uses the browser's print-to-PDF |
| `src/components/RulesDrawer.tsx` | What the agent has learned (database rules in Analyst mode, other lessons in General mode) |
| `src/components/ModeToggle.tsx` | Analyst / General switch |
| `src/components/Hero3D.tsx` | The glossy 3D object (Three.js): a database stack in Analyst mode, blocks in General mode. Follows the mouse, comes apart on hover and while the agent works |
| `src/components/GeneralAnswer.tsx`, `src/generalRun.ts` | General mode: live steps, plan, answer with self-check score, lessons learned |

## Pages

| URL | What | Entry |
|---|---|---|
| `/` | Landing page (Three.js objects, smooth scroll via Lenis) | `index.html` → `src/landing/main.js`, `src/landing/landing.css` |
| `/app/` | The analyst app (React) | `app/index.html` → `src/main.tsx` |

Both are built by `npm run build` into `dist/` (`dist/index.html` and `dist/app/index.html`).
