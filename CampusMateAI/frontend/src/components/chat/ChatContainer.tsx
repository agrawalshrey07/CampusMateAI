import { Calendar, FileSearch, Sparkles } from "lucide-react";
import type { ChatMessage, NoticeFilter } from "../../types";
import { ChatInput } from "./ChatInput";
import { MessageBubble } from "./MessageBubble";

interface ChatContainerProps {
  messages: ChatMessage[];
  input: string;
  onInputChange: (value: string) => void;
  onSend: () => void;
  isLoading: boolean;
  filter: NoticeFilter;
}

const FEATURE_CARDS = [
  {
    icon: FileSearch,
    title: "Fetch Notices & PDFs",
    description:
      "Retrieves publicly available college circulars and parses attached PDF documents.",
  },
  {
    icon: Calendar,
    title: "Date-Range Filtering",
    description:
      "Narrow down announcements by date so you never miss urgent deadlines.",
  },
  {
    icon: Sparkles,
    title: "Gemini Summaries",
    description:
      "Turns dense multi-page academic PDFs into clear, actionable takeaways.",
  },
];

export function ChatContainer({
  messages,
  input,
  onInputChange,
  onSend,
  isLoading,
  filter,
}: ChatContainerProps) {
  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-6">
        {messages.length === 0 ? (
          <div className="mx-auto flex h-full max-w-3xl flex-col items-center justify-center text-center">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-1 text-xs font-medium text-indigo-300">
              <Sparkles className="h-3.5 w-3.5" />
              <span>AI-Powered College Notice Assistant</span>
            </div>

            <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              Welcome to CampusMate AI
            </h2>
            <p className="mt-2.5 max-w-xl text-sm leading-relaxed text-slate-400">
              Ask questions about official campus announcements, filter notices by
              date, and get concise AI-generated summaries powered by Google Gemini.
            </p>

            <div className="mt-8 grid w-full gap-3 text-left sm:grid-cols-3">
              {FEATURE_CARDS.map((card) => {
                const Icon = card.icon;
                return (
                  <div
                    key={card.title}
                    className="rounded-2xl border border-slate-800/90 bg-slate-900/50 p-4 transition hover:border-slate-700"
                  >
                    <div className="mb-3 flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400">
                      <Icon className="h-4 w-4" />
                    </div>
                    <h3 className="text-sm font-semibold text-slate-100">
                      {card.title}
                    </h3>
                    <p className="mt-1 text-xs leading-relaxed text-slate-400">
                      {card.description}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-5">
            {messages.map((message) => (
              <MessageBubble key={message.id} message={message} />
            ))}
            {isLoading && (
              <div className="text-xs text-slate-400">
                CampusMate AI is checking the backend...
              </div>
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-800/80 bg-slate-950/80 px-4 py-4 backdrop-blur-md sm:px-6">
        <ChatInput
          value={input}
          onChange={onInputChange}
          onSubmit={onSend}
          isLoading={isLoading}
          filter={filter}
        />
      </div>
    </div>
  );
}
