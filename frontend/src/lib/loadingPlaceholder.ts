export function shouldRenderLoadingPlaceholder(args: {
  isLoading: boolean;
  messages: any[];
  webSearchIndicator: boolean;
  liveActivityEventCount: number;
}): boolean {
  if (!args.isLoading) return false;

  const messages = args.messages || [];
  const last = messages.length > 0 ? messages[messages.length - 1] : null;
  const lastIsHuman = !last || last.type === "human";
  if (!lastIsHuman) return false;

  if (args.webSearchIndicator && args.liveActivityEventCount <= 0) return false;
  return true;
}
