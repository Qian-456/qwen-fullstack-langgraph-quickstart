import type { ProcessedEvent } from "../components/ActivityTimeline";

export function upsertProcessedEvent(
  prev: ProcessedEvent[],
  next: ProcessedEvent,
  key: (e: ProcessedEvent) => string = (e) => e.step || e.title
): ProcessedEvent[] {
  if (prev.length === 0) return [next];

  const nextKey = key(next);
  for (let i = prev.length - 1; i >= 0; i--) {
    if (key(prev[i]) === nextKey) {
      const newPrev = [...prev];
      newPrev[i] = next;
      return newPrev;
    }
  }

  return [...prev, next];
}

export function cloneProcessedEvents(events: ProcessedEvent[]): ProcessedEvent[] {
  return events.map((e) => ({ ...e }));
}
