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

  it("优先使用 step 作为 key，其次使用 title", () => {
    const prev: ProcessedEvent[] = [
      { step: "s1", title: "A", data: "1" },
    ];
    // 相同 step 但不同 title，会替换
    const next1: ProcessedEvent = { step: "s1", title: "B", data: "2" };
    expect(upsertProcessedEvent(prev, next1)).toEqual([
      { step: "s1", title: "B", data: "2" },
    ]);

    // 没有 step 但 title 相同，会替换
    const prev2: ProcessedEvent[] = [{ title: "A", data: "1" }];
    const next2: ProcessedEvent = { title: "A", data: "2" };
    expect(upsertProcessedEvent(prev2, next2)).toEqual([
      { title: "A", data: "2" },
    ]);
  });

  it("会替换任意位置的同 key 事件（避免交替刷屏）", () => {
    const prev: ProcessedEvent[] = [
      { title: "生成搜索查询", data: "q1" },
      { title: "网页检索", data: "old" },
    ];

    // 情况 1：匹配最后一项，则替换
    const next1: ProcessedEvent = { title: "网页检索", data: "new" };
    expect(upsertProcessedEvent(prev, next1)).toEqual([
      { title: "生成搜索查询", data: "q1" },
      { title: "网页检索", data: "new" },
    ]);

    // 情况 2：匹配非最后一项，也会替换而不是追加
    const prev2: ProcessedEvent[] = [
      { title: "生成搜索查询", data: "q1" },
      { title: "网页检索", data: "new" },
      { title: "反思", data: "r" },
    ];
    const next2: ProcessedEvent = { title: "网页检索", data: "loop2" };
    expect(upsertProcessedEvent(prev2, next2)).toEqual([
      { title: "生成搜索查询", data: "q1" },
      { title: "网页检索", data: "loop2" },
      { title: "反思", data: "r" },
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
