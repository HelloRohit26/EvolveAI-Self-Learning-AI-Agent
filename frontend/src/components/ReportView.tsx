import { motion } from "framer-motion";
import { columnFormat, formatLabel, formatValue, humanize } from "../format";
import type { Insights, Panel } from "../types";

interface Props {
  title: string;
  subtitle: string;
  question: string;
  insights: Insights;
  panels: Panel[];
  markdown: string;
  onClose: () => void;
}

/** A printable analyst report. "Download PDF" uses the browser's print-to-PDF. */
export function ReportView({ title, subtitle, question, insights, panels, markdown, onClose }: Props) {
  const kpis = panels.filter((p) => p.kind === "kpi" || p.kind === "gauge");
  const others = panels.filter((p) => p.kind !== "kpi" && p.kind !== "gauge");

  const downloadMd = () => {
    const url = URL.createObjectURL(new Blob([markdown], { type: "text/markdown" }));
    const a = Object.assign(document.createElement("a"), {
      href: url,
      download: `${title.replace(/[^\w]+/g, "_").toLowerCase()}.md`,
    });
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <motion.div className="report-overlay" data-lenis-prevent initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
      <div className="report-actions no-print">
        <button className="btn" onClick={onClose}>
          ← Back to dashboard
        </button>
        <div style={{ flex: 1 }} />
        <button className="btn" onClick={downloadMd}>
          Download Markdown
        </button>
        <button className="btn primary" onClick={() => window.print()}>
          Download PDF
        </button>
      </div>
      <motion.article
        className="report"
        initial={{ y: 40, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
      >
        <header>
          <div className="report-brand">EvolveAI Analyst · Report</div>
          <h1>{title}</h1>
          <p className="report-sub">{subtitle}</p>
          <p className="report-q">
            <b>Question:</b> {question}
          </p>
          <p className="report-date">Prepared {new Date().toLocaleString("en-IN", { dateStyle: "long", timeStyle: "short" })}</p>
        </header>

        <blockquote>{insights.headline}</blockquote>

        {kpis.length > 0 && (
          <div className="report-kpis">
            {kpis.map((k) => (
              <div key={k.id}>
                <div className="rk-label">{k.title}</div>
                <div className="rk-value">{formatValue(k.data.rows[0][k.data.columns.indexOf("value")], k.format)}</div>
              </div>
            ))}
          </div>
        )}

        <h2>Executive summary</h2>
        <p>{insights.summary}</p>

        <h2>Key findings</h2>
        {insights.findings.map((f, i) => (
          <div key={i} className={`report-finding ${f.tone}`}>
            <h3>
              {i + 1}. {f.title}
            </h3>
            <p>{f.detail}</p>
          </div>
        ))}

        <h2>Recommendations</h2>
        <ol>
          {insights.recommendations.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ol>

        {insights.caveats.length > 0 && (
          <>
            <h2>Caveats</h2>
            <ul>
              {insights.caveats.map((c, i) => (
                <li key={i}>{c}</li>
              ))}
            </ul>
          </>
        )}

        <h2>Appendix: the data behind each chart</h2>
        {others.map((p) => (
          <section key={p.id} className="appendix">
            <h3>{p.title}</h3>
            <p className="report-why">{p.why}</p>
            <table>
              <thead>
                <tr>{p.data.columns.map((c) => <th key={c}>{humanize(c)}</th>)}</tr>
              </thead>
              <tbody>
                {p.data.rows.slice(0, 25).map((r, i) => (
                  <tr key={i}>
                    {r.map((v, j) => (
                      <td key={j} className={typeof v === "number" ? "num" : ""}>
                        {typeof v === "number" ? formatValue(v, columnFormat(p.data.columns[j], p.format)) : formatLabel(v)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <pre className="sql">{p.sql.trim()}</pre>
          </section>
        ))}
      </motion.article>
    </motion.div>
  );
}
