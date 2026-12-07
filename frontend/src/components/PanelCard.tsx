import { AnimatePresence, motion, useMotionValue, useSpring, useTransform } from "framer-motion";
import { useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

const SPAN: Record<string, string> = { quarter: "s-quarter", third: "s-third", half: "s-half", two_thirds: "s-two-thirds", full: "s-full" };

/**
 * The frame every panel sits in: a light that follows the mouse, a small 3D tilt,
 * a shine that sweeps across once when the panel lands, and an expand button that
 * opens the panel full-screen.
 */
export function PanelCard({ id, size, className = "", index, children, expanded, tilt = 4 }: {
  id: string;
  size: string;
  className?: string;
  index: number;
  children: ReactNode;
  expanded?: ReactNode;
  tilt?: number;
}) {
  const [open, setOpen] = useState(false);
  const mx = useMotionValue(0.5);
  const my = useMotionValue(0.5);
  const rotateX = useSpring(useTransform(my, [0, 1], [tilt, -tilt]), { stiffness: 180, damping: 18 });
  const rotateY = useSpring(useTransform(mx, [0, 1], [-tilt, tilt]), { stiffness: 180, damping: 18 });

  return (
    <>
      <motion.div
        layout
        className={`card panel ${SPAN[size] ?? "s-half"} ${className}`}
        style={{ rotateX, rotateY, transformPerspective: 1100 }}
        initial={{ opacity: 0, y: 46, scale: 0.94, rotate: index % 2 ? 1.4 : -1.4 }}
        animate={{ opacity: 1, y: 0, scale: 1, rotate: 0 }}
        transition={{ type: "spring", stiffness: 130, damping: 17, delay: Math.min(index, 6) * 0.04 }}
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
          mx.set(x); my.set(y);
          e.currentTarget.style.setProperty("--mx", `${x * 100}%`);
          e.currentTarget.style.setProperty("--my", `${y * 100}%`);
        }}
        onPointerLeave={() => { mx.set(0.5); my.set(0.5); }}
      >
        <span className="spotlight" aria-hidden />
        <span className="shine" aria-hidden />
        {expanded && (
          <button className="expand" onClick={() => setOpen(true)} aria-label="Open full screen" title="Full screen">
            <svg viewBox="0 0 16 16" width="14" height="14"><path d="M2 6V2h4M14 6V2h-4M2 10v4h4M14 10v4h-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
          </button>
        )}
        {children}
      </motion.div>

      {createPortal(
        <AnimatePresence>
          {open && (
            <motion.div key={id} className="focus-backdrop" data-lenis-prevent initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
              onClick={() => setOpen(false)}>
              <motion.div className="card focus-card" onClick={(e) => e.stopPropagation()}
                initial={{ opacity: 0, scale: 0.85, y: 40, rotateX: 12 }} animate={{ opacity: 1, scale: 1, y: 0, rotateX: 0 }}
                exit={{ opacity: 0, scale: 0.9, y: 30 }} transition={{ type: "spring", stiffness: 160, damping: 20 }}
                style={{ transformPerspective: 1200 }}>
                <button className="expand close" onClick={() => setOpen(false)} aria-label="Close">✕</button>
                {expanded}
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>,
        document.body,
      )}
    </>
  );
}
