export type TavilySource = {
  value?: unknown;
  label?: unknown;
};

export type ResearchSourceStats = {
  urls: string[];
  labels: string[];
  requestCount: number;
};

export function createEmptyResearchSourceStats(): ResearchSourceStats {
  return { urls: [], labels: [], requestCount: 0 };
}

export function mergeTavilySources(
  prev: ResearchSourceStats,
  sources: TavilySource[]
): ResearchSourceStats {
  const urlSet = new Set(prev.urls);
  const labelSet = new Set(prev.labels);

  for (const s of sources || []) {
    const url = typeof s?.value === "string" ? s.value.trim() : "";
    if (url) urlSet.add(url);

    const label = typeof s?.label === "string" ? s.label.trim() : "";
    if (label) labelSet.add(label);
  }

  return {
    urls: Array.from(urlSet),
    labels: Array.from(labelSet),
    requestCount: prev.requestCount + 1,
  };
}

export function summarizeLabels(labels: string[], limit = 3): string {
  const cleaned = (labels || []).map((s) => String(s).trim()).filter(Boolean);
  return cleaned.slice(0, limit).join(", ");
}

