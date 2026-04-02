import { describe, expect, it } from "vitest";
import { normalizeUpdateEvent } from "./streamUpdateEvent";

describe("normalizeUpdateEvent", () => {
  it("returns updates when input is a plain object", () => {
    const out = normalizeUpdateEvent({ generate_query: { search_query: ["q1"] } });
    expect(out).toEqual({ generate_query: { search_query: ["q1"] } });
  });

  it("returns updates when input is a [namespace, updates] tuple", () => {
    const out = normalizeUpdateEvent([
      ["research:abc"],
      { web_research: { sources_gathered: [{ label: "A" }] } },
    ]);
    expect(out).toEqual({ web_research: { sources_gathered: [{ label: "A" }] } });
  });

  it("returns null for non-object inputs", () => {
    expect(normalizeUpdateEvent(null)).toBeNull();
    expect(normalizeUpdateEvent(undefined)).toBeNull();
    expect(normalizeUpdateEvent("x")).toBeNull();
    expect(normalizeUpdateEvent(123)).toBeNull();
  });

  it("returns null for tuples that do not contain an update object", () => {
    expect(normalizeUpdateEvent([[], null])).toBeNull();
    expect(normalizeUpdateEvent([[], "x"])).toBeNull();
    expect(normalizeUpdateEvent([])).toBeNull();
  });
});

