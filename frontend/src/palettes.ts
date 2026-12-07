import { createContext, useContext } from "react";
import type { PaletteName, PanelHeader, PanelSize } from "./types";

/** Each dashboard picks a colour mood that fits its topic. */
export interface Palette {
  name: PaletteName;
  series: string[];
  accent: string;
  soft: string;
}

const make = (name: PaletteName, series: string[], soft: string): Palette => ({ name, series, accent: series[0], soft });

export const PALETTES: Record<PaletteName, Palette> = {
  indigo: make("indigo", ["#4B4BF5", "#E5489A", "#141414", "#9AD14B", "#F59E42", "#1FB5A6", "#8B5CF6", "#8C8FA3"], "#E6E6FF"),
  sunset: make("sunset", ["#FF6B35", "#E5489A", "#FFB627", "#7B2CBF", "#141414", "#F25C54", "#2EC4B6", "#8C8FA3"], "#FFE8DC"),
  forest: make("forest", ["#2D6A4F", "#9AD14B", "#F4A261", "#40916C", "#141414", "#E76F51", "#52B788", "#8C8FA3"], "#DFF1E6"),
  ocean: make("ocean", ["#0077B6", "#00B4D8", "#141414", "#F4A261", "#90E0EF", "#023E8A", "#48CAE4", "#8C8FA3"], "#DDF2FB"),
  candy: make("candy", ["#7C5CFF", "#FF4D8D", "#FFC233", "#00C2A8", "#141414", "#FF7A59", "#5B8CFF", "#8C8FA3"], "#EEE8FF"),
  mono: make("mono", ["#141414", "#4B4BF5", "#8C8FA3", "#9AD14B", "#5A5D70", "#C9CBD6", "#2A2B33", "#E5489A"], "#ECEDF3"),
};

export const PaletteContext = createContext<Palette>(PALETTES.indigo);
export const usePalette = () => useContext(PaletteContext);

/** Width in the 12-column bento grid. Old runs without a size get a sensible one. */
export function panelSize(p: PanelHeader): PanelSize {
  if (p.size) return p.size;
  if (p.kind === "kpi" || p.kind === "gauge") return "quarter";
  if (p.kind === "line" || p.kind === "area" || p.kind === "table" || p.kind === "heatmap") return "full";
  return "half";
}
