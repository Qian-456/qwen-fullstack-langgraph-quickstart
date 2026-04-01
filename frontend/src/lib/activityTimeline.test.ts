import { describe, expect, it } from "vitest";
import type { ProcessedEvent } from "../components/ActivityTimeline";
import { cloneProcessedEvents, upsertProcessedEvent } from "./activityTimeline";

describe("upsertProcessedEvent", () => {
  it("当 key 不匹配时追加", () => {
    const prev: ProcessedEvent[] = [{ title: "A", data: "1" }];
    const next: ProcessedEvent = { title: "B", data: "2" };
    expect(upsertProcessedEvent(prev, next)).toEqual([
      { title: "A", data: "1" },
      { title: "B", data: "2" },
    ]);
  });

  it("仅当最后一项 key 匹配时替换，否则追加", () => {
    const prev: ProcessedEvent[] = [
      { title: "生成搜索查询", data: "q1" },
      { title: "网页检索", data: "old" },
    ];

    // 情况 1：最后一项匹配，则替换
    const next1: ProcessedEvent = { title: "网页检索", data: "new" };
    expect(upsertProcessedEvent(prev, next1)).toEqual([
      { title: "生成搜索查询", data: "q1" },
      { title: "网页检索", data: "new" },
    ]);

    // 情况 2：最后一项不匹配，则追加（模拟新一轮循环）
    const prev2: ProcessedEvent[] = [
      { title: "生成搜索查询", data: "q1" },
      { title: "网页检索", data: "new" },
      { title: "反思", data: "r" },
    ];
    const next2: ProcessedEvent = { title: "网页检索", data: "loop2" };
    expect(upsertProcessedEvent(prev2, next2)).toEqual([
      { title: "生成搜索查询", data: "q1" },
      { title: "网页检索", data: "new" },
      { title: "反思", data: "r" },
      { title: "网页检索", data: "loop2" },
    ]);
  });
});

describe("cloneProcessedEvents", () => {
  it("创建新数组且元素为新对象", () => {
    const input: ProcessedEvent[] = [{ title: "网页检索", data: "x" }];
    const cloned = cloneProcessedEvents(input);

    expect(cloned).toEqual(input);
    expect(cloned).not.toBe(input);
    expect(cloned[0]).not.toBe(input[0]);
  });
});
