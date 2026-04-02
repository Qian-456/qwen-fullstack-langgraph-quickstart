export function normalizeUpdateEvent(
  event: unknown
): Record<string, any> | null {
  if (!event) return null;
  if (Array.isArray(event)) {
    if (event.length !== 2) return null;
    const update = event[1];
    if (!update || typeof update !== "object" || Array.isArray(update)) return null;
    return update as Record<string, any>;
  }
  if (typeof event !== "object") return null;
  return event as Record<string, any>;
}
