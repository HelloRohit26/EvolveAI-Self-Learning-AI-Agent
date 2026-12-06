# EvolveAI Analyst: web app

Ask a business question; watch the AI analyst plan, query, fix and analyse live, then
read the dashboard and the report it produces.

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
| `src/components/ChartPanel.tsx` | Line/area, bar, horizontal bar, donut and table panels, plus loading skeletons |
| `src/components/InsightsPanel.tsx` | Headline, findings and recommendations |
| `src/components/ReportView.tsx` | Printable report; Download PDF uses the browser's print-to-PDF |
| `src/components/RulesDrawer.tsx` | The company rules the analyst has learned |
