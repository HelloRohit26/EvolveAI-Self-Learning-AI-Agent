import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import type { Panel } from "../types";

/** Every number on the dashboard can be traced back to the query that produced it. */
export function SqlToggle({ panel }: { panel: Panel }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="sql-toggle">
      <div className="sql-row">
        <button className="link" onClick={() => setOpen((o) => !o)}>
          {open ? "Hide SQL" : "View SQL"}
        </button>
        {panel.repairs.length > 0 && (
          <span className="chip warn" title={panel.repairs.join("\n")}>
            auto-fixed
          </span>
        )}
        {panel.drilldown && <span className="chip accent">drill-down</span>}
      </div>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25 }}
            style={{ overflow: "hidden" }}
          >
            <pre className="sql">{panel.sql.trim()}</pre>
            {panel.repairs.map((r, i) => (
              <div key={i} className="repair-note">
                Fixed: {r}
              </div>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
