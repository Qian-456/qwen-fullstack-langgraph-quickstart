import type { ProcessedEvent } from "../components/ActivityTimeline";

export function upsertProcessedEvent(
  prev: ProcessedEvent[],
  next: ProcessedEvent,
  key: (e: ProcessedEvent) => string = (e) => e.title
): ProcessedEvent[] {
  if (prev.length === 0) return [next];

  const nextKey = key(next);
  const lastIndex = prev.length - 1;
  const lastKey = key(prev[lastIndex]);

  // 如果最后一个事件与新事件同类型（例如并行的网页检索事件），则更新最后一个事件
  if (lastKey === nextKey) {
    const newPrev = [...prev];
    newPrev[lastIndex] = next;
    return newPrev;
  }

  // 否则表示进入新阶段或新一轮循环，直接追加
  return [...prev, next];
}

export function cloneProcessedEvents(events: ProcessedEvent[]): ProcessedEvent[] {
  return events.map((e) => ({ ...e }));
}
