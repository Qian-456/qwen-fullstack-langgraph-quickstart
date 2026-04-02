import { useStream } from "@langchain/langgraph-sdk/react";
import type { Message } from "@langchain/langgraph-sdk";
import { useState, useEffect, useRef, useCallback } from "react";
import { ProcessedEvent } from "@/components/ActivityTimeline";
import { WelcomeScreen } from "@/components/WelcomeScreen";
import { ChatMessagesView } from "@/components/ChatMessagesView";
import { Button } from "@/components/ui/button";
import {
  cloneProcessedEvents,
  upsertProcessedEvent,
} from "@/lib/activityTimeline";
import { deriveUiMode, shouldShowWebSearchIndicator, UiMode } from "@/lib/uiMode";
import { filterWebSearchToolMessages } from "@/lib/messageVisibility";
import { normalizeUpdateEvent } from "@/lib/streamUpdateEvent";
import {
  createEmptyResearchSourceStats,
  mergeTavilySources,
  summarizeLabels,
  type ResearchSourceStats,
} from "@/lib/researchSourcesAggregator";

export default function App() {
  const [processedEventsTimeline, setProcessedEventsTimeline] = useState<
    ProcessedEvent[]
  >([]);
  const [historicalActivities, setHistoricalActivities] = useState<
    Record<string, ProcessedEvent[]>
  >({});
  const scrollAreaRef = useRef<HTMLDivElement>(null);
  const hasFinalizeEventOccurredRef = useRef(false);
  const shouldAcceptEventsRef = useRef(false);
  const uiModeRef = useRef<UiMode>("none");
  const [error, setError] = useState<string | null>(null);
  const [lastUpdateEvent, setLastUpdateEvent] = useState<any>(null);
  const [uiMode, setUiMode] = useState<UiMode>("none");
  const currentLoopSourcesRef = useRef<ResearchSourceStats>(
    createEmptyResearchSourceStats()
  );
  const activeLoopIndexRef = useRef(1);
  const expectedQueriesRef = useRef<Set<string>>(new Set());
  const completedQueriesRef = useRef<Set<string>>(new Set());
  const pendingNextLoopRef = useRef<{
    loopIndex: number;
    expectedQueries: string[];
  } | null>(null);
  const lastReflectionRef = useRef<{
    loopIndex: number;
    isSufficient: boolean;
  } | null>(null);
  const thread = useStream<{
    messages: Message[];
    effort: string;
    reasoning_model: string;
  }>({
    apiUrl: import.meta.env.DEV
      ? "http://localhost:2024"
      : "http://localhost:8123",
    assistantId: "agent",
    messagesKey: "messages",
    onUpdateEvent: (data: any) => {
      setLastUpdateEvent(data);
      const update = normalizeUpdateEvent(data);
      if (!update) return;
      let newEvents: ProcessedEvent[] = [];

      if (update.generate_query) {
        currentLoopSourcesRef.current = createEmptyResearchSourceStats();
        activeLoopIndexRef.current = 1;
        pendingNextLoopRef.current = null;
        lastReflectionRef.current = null;
        completedQueriesRef.current = new Set();
        const queries = Array.isArray(update.generate_query?.search_query)
          ? update.generate_query.search_query
          : [];
        expectedQueriesRef.current = new Set(
          queries.filter((q: any) => typeof q === "string" && q.trim())
        );
        const loopIndex = activeLoopIndexRef.current;
        newEvents.push({
          step: `generate_query:${loopIndex}`,
          title: "生成搜索查询",
          data: update.generate_query?.search_query?.join(", ") || "",
        });
        newEvents.push({
          step: `web_research:${loopIndex}`,
          title: "网页检索中",
          data: [
            "已收集 0 个来源（去重）。",
            `本轮检索进度：0/${expectedQueriesRef.current.size || 0}`,
          ].join("\n"),
        });
      } else if (update.web_research) {
        if (pendingNextLoopRef.current) {
          activeLoopIndexRef.current = pendingNextLoopRef.current.loopIndex;
          expectedQueriesRef.current = new Set(
            (pendingNextLoopRef.current.expectedQueries || []).filter(
              (q) => typeof q === "string" && q.trim()
            )
          );
          completedQueriesRef.current = new Set();
          currentLoopSourcesRef.current = createEmptyResearchSourceStats();
          pendingNextLoopRef.current = null;
        }

        const loopIndex = activeLoopIndexRef.current;
        const sources = update.web_research.sources_gathered || [];
        currentLoopSourcesRef.current = mergeTavilySources(
          currentLoopSourcesRef.current,
          sources
        );
        const queryRaw = update.web_research?.search_query;
        const query =
          Array.isArray(queryRaw) && typeof queryRaw[0] === "string"
            ? queryRaw[0].trim()
            : typeof queryRaw === "string"
            ? queryRaw.trim()
            : "";
        if (query) completedQueriesRef.current.add(query);

        const numSources = currentLoopSourcesRef.current.urls.length;
        const requestCount = currentLoopSourcesRef.current.requestCount;
        const expectedCount = expectedQueriesRef.current.size;
        const completedCount = completedQueriesRef.current.size;
        const exampleLabels = summarizeLabels(
          currentLoopSourcesRef.current.labels,
          3
        );
        const progressText =
          expectedCount > 0
            ? `本轮检索进度：${Math.min(completedCount, expectedCount)}/${expectedCount}`
            : `本轮检索进度：${completedCount}`;
        const dataText = [
          `已收集 ${numSources} 个来源（去重）。`,
          `本轮已运行 ${requestCount} 次检索。`,
          progressText,
          `相关主题：${exampleLabels || "无"}。`,
        ].join("\n");

        const webStep = `web_research:${loopIndex}`;
        const reflectionStep = `reflection:${loopIndex}`;
        const isLoopComplete =
          expectedCount > 0 && completedCount >= expectedCount;
        if (isLoopComplete) {
          newEvents.push({
            step: webStep,
            title: "网页检索",
            data: dataText,
          });
          newEvents.push({
            step: reflectionStep,
            title: "反思中",
            data: "正在分析网页检索结果",
          });
        } else {
          newEvents.push({
            step: webStep,
            title: "网页检索中",
            data: dataText,
          });
        }
      } else if (update.reflection) {
        const loopIndex = activeLoopIndexRef.current;
        const isSufficient = !!update.reflection.is_sufficient;
        const knowledgeGap = String(update.reflection.knowledge_gap || "").trim();
        const followUps = Array.isArray(update.reflection.follow_up_queries)
          ? update.reflection.follow_up_queries
          : [];
        const decision = isSufficient ? "开始生成最终答案" : "继续网页检索搜集信息";

        const numSources = currentLoopSourcesRef.current.urls.length;
        const requestCount = currentLoopSourcesRef.current.requestCount;
        const exampleLabels = summarizeLabels(currentLoopSourcesRef.current.labels, 3);

        newEvents.push({
          step: `web_research:${loopIndex}`,
          title: "网页检索",
          data: [
            `已收集 ${numSources} 个来源（去重）。`,
            `本轮共运行 ${requestCount} 次检索。`,
            `相关主题：${exampleLabels || "无"}。`,
          ].join("\n"),
        });

        currentLoopSourcesRef.current = createEmptyResearchSourceStats();
        expectedQueriesRef.current = new Set();
        completedQueriesRef.current = new Set();
        lastReflectionRef.current = { loopIndex, isSufficient };
        newEvents.push({
          step: `reflection:${loopIndex}`,
          title: "反思完毕",
          data: [
            `是否还需要补充信息：${isSufficient ? "否" : "是"}`,
            knowledgeGap ? `信息缺口：${knowledgeGap}` : "",
            followUps.length > 0 ? `建议后续检索：${followUps.slice(0, 3).join("；")}` : "",
            `下一步：${decision}`,
          ]
            .filter(Boolean)
            .join("\n"),
        });
        if (isSufficient) {
          newEvents.push({
            step: `finalize_answer:${loopIndex}`,
            title: "生成最终答案中",
            data: "正在组织并输出最终答案",
          });
        } else {
          pendingNextLoopRef.current = {
            loopIndex: loopIndex + 1,
            expectedQueries: followUps.filter((q: any) => typeof q === "string" && q.trim()),
          };
        }
      } else if (update.finalize_answer) {
        const loopIndex =
          lastReflectionRef.current?.loopIndex ?? activeLoopIndexRef.current;
        newEvents.push({
          step: `finalize_answer:${loopIndex}`,
          title: "生成最终答案完毕",
          data: "最终结果已返回",
        });
        hasFinalizeEventOccurredRef.current = true;
      }
      if (newEvents.length > 0) {
        shouldAcceptEventsRef.current = true;
        setProcessedEventsTimeline((prevEvents) => {
          let updated = [...prevEvents];
          for (const ev of newEvents) {
            updated = upsertProcessedEvent(updated, ev);
          }
          if (
            newEvents.some((e) => typeof e.step === "string" && e.step.startsWith("finalize_answer:")) &&
            lastReflectionRef.current &&
            !lastReflectionRef.current.isSufficient
          ) {
            const reflectionStep = `reflection:${lastReflectionRef.current.loopIndex}`;
            const idx = updated.findIndex((e) => e.step === reflectionStep);
            if (idx >= 0 && typeof updated[idx].data === "string") {
              const prevData = updated[idx].data as string;
              const nextData = prevData.replace(
                /下一步：.*$/m,
                "下一步：已达到最大轮次，开始生成最终答案"
              );
              updated[idx] = { ...updated[idx], data: nextData };
            }
          }
          return updated;
        });
      }
    },
    onError: (error: any) => {
      setError(error.message);
    },
  });

  useEffect(() => {
    if (scrollAreaRef.current) {
      const scrollViewport = scrollAreaRef.current.querySelector(
        "[data-radix-scroll-area-viewport]"
      );
      if (scrollViewport) {
        scrollViewport.scrollTop = scrollViewport.scrollHeight;
      }
    }
  }, [thread.messages]);

  useEffect(() => {
    if (!thread.isLoading && thread.messages.length > 0) {
      const lastMessage = thread.messages[thread.messages.length - 1];
      if (
        lastMessage &&
        lastMessage.type === "ai" &&
        lastMessage.id &&
        processedEventsTimeline.length > 0
      ) {
        setHistoricalActivities((prev) => ({
          ...prev,
          [lastMessage.id!]: cloneProcessedEvents(processedEventsTimeline),
        }));
      }
      hasFinalizeEventOccurredRef.current = false;
      shouldAcceptEventsRef.current = false;
    }
  }, [thread.messages, thread.isLoading, processedEventsTimeline]);

  useEffect(() => {
    const nextMode = deriveUiMode({
      messages: thread.messages,
      lastEvent: lastUpdateEvent,
    });
    setUiMode(nextMode);
    uiModeRef.current = nextMode;
    shouldAcceptEventsRef.current = nextMode === "research";
  }, [thread.messages, lastUpdateEvent]);

  const handleSubmit = useCallback(
    (submittedInputValue: string, effort: string, model: string) => {
      if (!submittedInputValue.trim()) return;
      thread.stop();
      setProcessedEventsTimeline([]);
      hasFinalizeEventOccurredRef.current = false;
      shouldAcceptEventsRef.current = false;
      uiModeRef.current = "none";
      setUiMode("none");
      setLastUpdateEvent(null);

      const newMessages: Message[] = [
        ...(thread.messages || []),
        {
          type: "human",
          content: submittedInputValue,
          id: Date.now().toString(),
        },
      ];
      thread.submit({
        messages: newMessages,
        effort: effort,
        reasoning_model: model,
      }, { streamMode: ["updates"], streamSubgraphs: true });
    },
    [thread]
  );

  const handleCancel = useCallback(() => {
    thread.stop();
    window.location.reload();
  }, [thread]);

  const displayMessages = filterWebSearchToolMessages(
    thread.messages.filter((m: Message) => {
    if (m.type === "ai" && typeof m.content === "string") {
      const cleanStr = m.content.replace(/^```json\s*/, "").trim();
      if (!cleanStr.startsWith("{")) return true;

      try {
        const parsed = JSON.parse(cleanStr);
        if (
          parsed.rationale !== undefined ||
          parsed.query !== undefined ||
          parsed.is_sufficient !== undefined
        ) {
          return false;
        }
      } catch (e) {
        if (/^\{\s*"(rationale|query|is_sufficient)/.test(cleanStr)) {
          return false;
        }
        if (cleanStr.length < 20 && /^\{\s*"?[a-z_]*"?\s*:?/.test(cleanStr)) {
          return false;
        }
      }
    }
    return true;
    })
  );

  return (
    <div className="flex h-screen bg-neutral-800 text-neutral-100 font-sans antialiased">
      <main className="h-full w-full max-w-4xl mx-auto">
          {thread.messages.length === 0 ? (
            <WelcomeScreen
              handleSubmit={handleSubmit}
              isLoading={thread.isLoading}
              onCancel={handleCancel}
            />
          ) : error ? (
            <div className="flex flex-col items-center justify-center h-full">
              <div className="flex flex-col items-center justify-center gap-4">
                <h1 className="text-2xl text-red-400 font-bold">错误</h1>
                <p className="text-red-400">{JSON.stringify(error)}</p>

                <Button
                  variant="destructive"
                  onClick={() => window.location.reload()}
                >
                  重试
                </Button>
              </div>
            </div>
          ) : (
            <ChatMessagesView
              messages={displayMessages}
              isLoading={thread.isLoading}
              webSearchIndicator={shouldShowWebSearchIndicator({
                mode: uiMode,
                isLoading: thread.isLoading,
              })}
              scrollAreaRef={scrollAreaRef}
              onSubmit={handleSubmit}
              onCancel={handleCancel}
              liveActivityEvents={processedEventsTimeline}
              historicalActivities={historicalActivities}
            />
          )}
      </main>
    </div>
  );
}
