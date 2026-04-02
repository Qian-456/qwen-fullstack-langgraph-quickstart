import { describe, expect, it } from "vitest";
import {
  createEmptyResearchSourceStats,
  mergeTavilySources,
  summarizeLabels,
} from "./researchSourcesAggregator";

describe("researchSourcesAggregator", () => {
  it("dedupes by url (value) and increments requestCount", () => {
    const s0 = createEmptyResearchSourceStats();
    const s1 = mergeTavilySources(s0, [
      { value: "https://a", label: "A" },
      { value: "https://b", label: "B" },
      { value: "https://a", label: "A2" },
    ]);
    expect(s1.requestCount).toBe(1);
    expect(new Set(s1.urls)).toEqual(new Set(["https://a", "https://b"]));
    expect(new Set(s1.labels)).toEqual(new Set(["A", "B", "A2"]));

    const s2 = mergeTavilySources(s1, [
      { value: "https://b", label: "B2" },
      { value: "https://c", label: "C" },
    ]);
    expect(s2.requestCount).toBe(2);
    expect(new Set(s2.urls)).toEqual(new Set(["https://a", "https://b", "https://c"]));
    expect(new Set(s2.labels)).toEqual(new Set(["A", "B", "A2", "B2", "C"]));
  });

  it("supports reset by creating a new empty stats object", () => {
    const s0 = createEmptyResearchSourceStats();
    const s1 = mergeTavilySources(s0, [{ value: "https://a", label: "A" }]);
    const reset = createEmptyResearchSourceStats();
    expect(reset.urls).toEqual([]);
    expect(reset.labels).toEqual([]);
    expect(reset.requestCount).toBe(0);
    expect(s1.requestCount).toBe(1);
  });

  it("summarizes labels with limit", () => {
    expect(summarizeLabels(["A", " B ", "C", "D"], 3)).toBe("A, B, C");
  });
});

