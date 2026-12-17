import { ArrowUpRight, Bot, RotateCcw, Sparkles } from "lucide-react";
import { useEffect, useRef } from "react";
import { SUGGESTED_CHAT_QUESTIONS } from "../../data/mockData";
import { Badge } from "../common/Badge";
import { ChatComposer } from "./ChatComposer";
import { ChatMessage } from "./ChatMessage";
import { TypingIndicator } from "./TypingIndicator";

export function ChatView({
  messages,
  input,
  isResponding,
  onInputChange,
  onSendMessage,
  onResetChat,
  onPreviewNotice,
}) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isResponding]);

  const showEmptyState = messages.length === 0 && !isResponding;

  return (
    <div className="mx-auto flex h-full w-full max-w-4xl flex-col px-4 py-5 sm:px-6">
      {/* Chat Header */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/90 bg-white px-4 py-3 shadow-sm shadow-slate-200/50 dark:border-white/[0.07] dark:bg-slate-900/55 dark:shadow-none">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-600 dark:border-indigo-500/30 dark:bg-indigo-500/15 dark:text-indigo-300">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-display text-sm font-semibold text-slate-900 dark:text-white">
                CampusMate AI Chat
              </h1>
              <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 dark:border-emerald-500/25 dark:bg-emerald-500/10 dark:text-emerald-300">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 dark:bg-emerald-400" />
                MITS Gwalior
              </span>
            </div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Ask questions grounded in official MITS Gwalior notices &amp; PDFs
            </p>
          </div>
        </div>

        {messages.length > 0 && (
          <button
            type="button"
            onClick={onResetChat}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100 dark:border-white/[0.08] dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>New chat</span>
          </button>
        )}
      </div>

      {/* Scrollable Conversation Area */}
      <div className="flex-1 overflow-y-auto rounded-2xl border border-slate-200/90 bg-slate-50/70 p-4 shadow-sm shadow-slate-200/40 sm:p-6 dark:border-white/[0.06] dark:bg-[#0B1120]/75 dark:shadow-none">
        {showEmptyState ? (
          <div className="flex h-full min-h-[320px] flex-col items-center justify-center py-4 text-center">
            <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-indigo-200 bg-white text-indigo-600 shadow-sm dark:border-indigo-500/30 dark:bg-gradient-to-br dark:from-indigo-500/20 dark:to-cyan-500/20 dark:text-indigo-300 dark:shadow-none">
              <Sparkles className="h-6 w-6" />
            </div>

            <h2 className="font-display text-xl font-bold tracking-tight text-slate-900 dark:text-white">
              How can I help with MITS Gwalior today?
            </h2>
            <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-600 sm:text-sm dark:text-slate-400">
              Choose a suggested question below or ask anything about campus
              notices, timetables, scholarships, and deadlines.
            </p>

            <div className="mt-6 grid w-full max-w-2xl grid-cols-1 gap-3 text-left sm:grid-cols-2">
              {SUGGESTED_CHAT_QUESTIONS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSendMessage(item.question)}
                  className="group flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50 transition-all duration-200 hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md dark:border-white/[0.08] dark:bg-slate-900/70 dark:shadow-none dark:hover:border-indigo-500/40 dark:hover:bg-slate-900"
                >
                  <div>
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <Badge variant="indigo">{item.category}</Badge>
                      <ArrowUpRight className="h-3.5 w-3.5 text-slate-400 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-indigo-600 dark:text-slate-500 dark:group-hover:text-indigo-300" />
                    </div>
                    <p className="font-display text-xs font-semibold leading-snug text-slate-900 group-hover:text-indigo-700 sm:text-[13px] dark:text-slate-100 dark:group-hover:text-white">
                      {item.question}
                    </p>
                  </div>
                  <p className="mt-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                    {item.description}
                  </p>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="space-y-5">
            {messages.map((message) => (
              <ChatMessage
                key={message.id}
                message={message}
                onOpenNotice={onPreviewNotice}
                onRetry={onSendMessage}
              />
            ))}

            {isResponding && <TypingIndicator />}

            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Bottom Message Composer */}
      <ChatComposer
        value={input}
        onChange={onInputChange}
        onSubmit={onSendMessage}
        isResponding={isResponding}
      />
    </div>
  );
}
