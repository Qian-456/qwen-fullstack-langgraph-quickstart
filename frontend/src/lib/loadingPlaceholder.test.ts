import { describe, expect, it } from "vitest";
import { shouldRenderLoadingPlaceholder } from "./loadingPlaceholder";

describe("shouldRenderLoadingPlaceholder", () => {
  it("does not render placeholder when webSearchIndicator is true and there are no activity events", () => {
    expect(
      shouldRenderLoadingPlaceholder({
        isLoading: true,
        messages: [{ type: "human", content: "天气", id: "h1" }],
        webSearchIndicator: true,
        liveActivityEventCount: 0,
      })
    ).toBe(false);
  });

  it("renders placeholder when loading and last message is human (no webSearchIndicator)", () => {
    expect(
      shouldRenderLoadingPlaceholder({
        isLoading: true,
        messages: [{ type: "human", content: "hi", id: "h1" }],
        webSearchIndicator: false,
        liveActivityEventCount: 0,
      })
    ).toBe(true);
  });

  it("renders placeholder when loading and there are live activity events (even if webSearchIndicator is true)", () => {
    expect(
      shouldRenderLoadingPlaceholder({
        isLoading: true,
        messages: [{ type: "human", content: "hi", id: "h1" }],
        webSearchIndicator: true,
        liveActivityEventCount: 1,
      })
    ).toBe(true);
  });

  it("does not render placeholder when not loading", () => {
    expect(
      shouldRenderLoadingPlaceholder({
        isLoading: false,
        messages: [{ type: "human", content: "hi", id: "h1" }],
        webSearchIndicator: false,
        liveActivityEventCount: 0,
      })
    ).toBe(false);
  });
});

