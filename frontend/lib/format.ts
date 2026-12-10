// Number formatting and display names. Values stay non-dimensional; labels say so.

export function fmt(v: unknown, digits = 4): string {
  if (v === null || v === undefined) return "n/a";
  if (typeof v === "boolean") return v ? "yes" : "no";
  if (typeof v !== "number") return String(v);
  if (!Number.isFinite(v)) return String(v);
  if (v === 0) return "0";
  const a = Math.abs(v);
  if (a >= 1e4 || a < 1e-3) return v.toExponential(2);
  return Number(v.toPrecision(digits)).toString();
}

export const SERIES_LABEL: Record<string, string> = {
  GDF5_mRNA: "GDF5 mRNA (inferred)",
  NOG_mRNA: "NOG mRNA (inferred)",
  pSMAD: "pSMAD activity",
  GDF5: "GDF5 protein (free)",
  NOG: "NOG protein (free)",
  COMPLEX: "GDF5–NOG complex",
};

// Colour plus dash pattern, so curves stay distinguishable without colour.
export const SERIES_STYLE: Record<string, { color: string; dash: string }> = {
  GDF5_mRNA: { color: "#D8B374", dash: "solid" },
  NOG_mRNA: { color: "#E58F7B", dash: "dash" },
  pSMAD: { color: "#74CAB4", dash: "solid" },
  GDF5: { color: "#C9D88A", dash: "dot" },
  NOG: { color: "#B79FDB", dash: "dashdot" },
  COMPLEX: { color: "#8FB8DE", dash: "longdash" },
};

export const PARAM_INFO: Record<string, { label: string; group: string }> = {
  mu_G: { label: "GDF5 degradation μ_G", group: "Turnover" },
  mu_N: { label: "NOG removal μ_N", group: "Turnover" },
  mu_S: { label: "pSMAD turnover μ_S", group: "Turnover" },
  rho_G: { label: "max GDF5 production ρ_G", group: "Production" },
  rho_N: { label: "max NOG production ρ_N", group: "Production" },
  rho_S: { label: "pSMAD activation ρ_S", group: "Production" },
  k_on: { label: "complex binding k_on", group: "Binding" },
  k_off: { label: "complex unbinding k_off", group: "Binding" },
  K_G: { label: "GDF5 repression threshold K_G", group: "Repression" },
  K_N: { label: "NOG repression threshold K_N", group: "Repression" },
  n_G: { label: "GDF5 Hill coefficient n_G", group: "Repression" },
  n_N: { label: "NOG Hill coefficient n_N", group: "Repression" },
  D_G: { label: "GDF5 diffusion D_G", group: "Diffusion" },
  D_N: { label: "NOG diffusion D_N", group: "Diffusion" },
  D_C: { label: "complex diffusion D_C", group: "Diffusion" },
};

export function shortTime(iso: string): string {
  const d = new Date(iso.replace(/([+-]\d{2})(\d{2})$/, "$1:$2"));
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
