import { Bot, User } from "lucide-react";
import type { ChatMessage } from "../../types";

interface MessageBubbleProps {
  message: ChatMessage;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <div
      className={`flex items-start gap-3 ${
        isUser ? "flex-row-reverse" : "flex-row"
      }`}
    >
      <div
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border ${
          isUser
            ? "border-indigo-500/40 bg-indigo-500/20 text-indigo-300"
            : "border-cyan-500/30 bg-cyan-500/15 text-cyan-300"
        }`}
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>

      <div
        className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
          isUser
            ? "bg-indigo-600 text-white"
            : "border border-slate-800 bg-slate-900/80 text-slate-200"
        }`}
      >
        <p className="whitespace-pre-wrap">{message.content}</p>

        {message.sources && message.sources.length > 0 && (
          <div className="mt-2.5 flex flex-wrap gap-1.5 border-t border-slate-800 pt-2">
            {message.sources.map((src) => (
              <span
                key={src}
                className="rounded-md bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300"
              >
                {src}
              </span>
            ))}
          </div>
        )}

        <div
          className={`mt-1.5 text-[10px] ${
            isUser ? "text-indigo-200/80" : "text-slate-500"
          }`}
        >
          {message.timestamp}
        </div>
      </div>
    </div>
  );
}
