import {
  AlertCircle,
  Bot,
  Check,
  Copy,
  FileSearch,
  RefreshCw,
  User,
} from "lucide-react";
import { useState } from "react";
import { SourceNoticeCard } from "./SourceNoticeCard";

function renderInlineSegments(text) {
  const tokens = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
  return tokens.map((token, idx) => {
    if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      return (
        <strong
          key={idx}
          className="font-semibold text-slate-900 dark:text-white"
        >
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith("*") && token.endsWith("*") && token.length > 2) {
      return (
        <em key={idx} className="italic text-slate-700 dark:text-slate-300">
          {token.slice(1, -1)}
        </em>
      );
    }
    return token;
  });
}

function FormattedAIContent({ content }) {
  const lines = content.split("\n");
  const blocks = [];
  let listBuffer = null;

  const flushList = () => {
    if (listBuffer) {
      blocks.push(listBuffer);
      listBuffer = null;
    }
  };

  lines.forEach((rawLine, index) => {
    const line = rawLine.trim();

    if (!line) {
      flushList();
      return;
    }

    const mdHeadingMatch = line.match(/^#{1,4}\s+(.*)$/);
    if (mdHeadingMatch) {
      flushList();
      blocks.push({
        type: "heading",
        text: mdHeadingMatch[1].replace(/^\*\*|\*\*$/g, ""),
        key: `h-${index}`,
      });
      return;
    }

    const bulletMatch = line.match(/^(?:•|-|\*)\s+(.*)$/);
    if (bulletMatch) {
      if (!listBuffer || listBuffer.type !== "ul") {
        flushList();
        listBuffer = { type: "ul", items: [], key: `ul-${index}` };
      }
      listBuffer.items.push(bulletMatch[1]);
      return;
    }

    const orderedMatch = line.match(/^(\d+)\.\s+(.*)$/);
    if (orderedMatch) {
      if (!listBuffer || listBuffer.type !== "ol") {
        flushList();
        listBuffer = { type: "ol", items: [], key: `ol-${index}` };
      }
      listBuffer.items.push({ num: orderedMatch[1], text: orderedMatch[2] });
      return;
    }

    flushList();

    const isHeading =
      line.startsWith("**") &&
      line.endsWith("**") &&
      !line.slice(2, -2).includes("**");
    blocks.push({
      type: isHeading ? "heading" : "paragraph",
      text: isHeading ? line.slice(2, -2) : line,
      key: `blk-${index}`,
    });
  });

  flushList();

  return (
    <div className="space-y-2.5 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
      {blocks.map((block) => {
        if (block.type === "heading") {
          return (
            <h3
              key={block.key}
              className="font-display text-[14px] font-semibold tracking-tight text-slate-900 dark:text-white"
            >
              {block.text}
            </h3>
          );
        }

        if (block.type === "ul") {
          return (
            <ul key={block.key} className="space-y-1.5 pl-0.5">
              {block.items.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2.5">
                  <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-500 dark:bg-cyan-400" />
                  <span>{renderInlineSegments(item)}</span>
                </li>
              ))}
            </ul>
          );
        }

        if (block.type === "ol") {
          return (
            <ol key={block.key} className="space-y-2 pl-0.5">
              {block.items.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2.5">
                  <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-indigo-50 text-[11px] font-semibold text-indigo-700 ring-1 ring-indigo-200/80 dark:bg-indigo-500/15 dark:text-indigo-300 dark:ring-indigo-500/30">
                    {item.num}
                  </span>
                  <span>{renderInlineSegments(item.text)}</span>
                </li>
              ))}
            </ol>
          );
        }

        return <p key={block.key}>{renderInlineSegments(block.text)}</p>;
      })}
    </div>
  );
}

export function ChatMessage({ message, onOpenNotice, onRetry }) {
  const [copied, setCopied] = useState(false);
  const isUser = message.role === "user";
  const isError = Boolean(message.isError || message.status === "error");

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard unavailable in restricted context
    }
  };

  if (isUser) {
    return (
      <div className="flex items-start justify-end gap-3 animate-fade-up">
        <div className="flex max-w-[85%] flex-col items-end sm:max-w-[75%]">
          <div className="rounded-2xl rounded-tr-md bg-gradient-to-br from-indigo-600 to-indigo-700 px-4 py-3 text-sm leading-relaxed text-white shadow-md shadow-indigo-500/20">
            <p className="whitespace-pre-wrap">{message.content}</p>
          </div>
          <span className="mt-1 px-1 text-[10px] font-medium text-slate-400 dark:text-slate-500">
            You • {message.timestamp}
          </span>
        </div>

        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-indigo-500/40 dark:bg-indigo-500/20 dark:text-indigo-200">
          <User className="h-4 w-4" />
        </div>
      </div>
    );
  }

  const badgeLabel = isError
    ? "Error"
    : message.status === "unconfigured"
    ? "Key Pending"
    : message.status === "no_notices"
    ? "No Matches"
    : "Gemini AI";

  const badgeClasses = isError
    ? "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/15 dark:text-rose-300"
    : message.status === "unconfigured" || message.status === "no_notices"
    ? "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-300"
    : "border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-indigo-500/25 dark:bg-indigo-500/10 dark:text-indigo-300";

  return (
    <div className="flex items-start gap-3 animate-fade-up">
      <div
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border shadow-sm dark:shadow-none ${
          isError
            ? "border-rose-200 bg-rose-50 text-rose-600 dark:border-rose-500/30 dark:bg-rose-500/15 dark:text-rose-300"
            : "border-cyan-200 bg-cyan-50 text-cyan-700 dark:border-cyan-500/30 dark:bg-cyan-500/15 dark:text-cyan-300"
        }`}
      >
        {isError ? (
          <AlertCircle className="h-4 w-4" />
        ) : (
          <Bot className="h-4 w-4" />
        )}
      </div>

      <div className="min-w-0 flex-1 sm:max-w-[82%]">
        <div
          className={`rounded-2xl rounded-tl-md border p-4 shadow-sm dark:shadow-none ${
            isError
              ? "border-rose-200/90 bg-rose-50/40 shadow-rose-100/40 dark:border-rose-500/30 dark:bg-rose-950/15"
              : "border-slate-200/90 bg-white shadow-slate-200/50 dark:border-white/[0.08] dark:bg-slate-900/90"
          }`}
        >
          <div className="mb-2.5 flex items-center justify-between gap-2 border-b border-slate-100 pb-2 dark:border-white/[0.06]">
            <div className="flex items-center gap-2">
              <span className="font-display text-xs font-semibold text-slate-900 dark:text-white">
                CampusMate AI
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${badgeClasses}`}
              >
                {badgeLabel}
              </span>
            </div>

            <div className="flex items-center gap-1.5">
              {isError && message.retryQuery && onRetry && (
                <button
                  type="button"
                  onClick={() =>
                    onRetry(message.retryQuery, message.retryOptions ?? {})
                  }
                  className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-2 py-1 text-[11px] font-medium text-rose-700 transition hover:bg-rose-50 dark:border-rose-500/30 dark:bg-slate-900 dark:text-rose-300 dark:hover:bg-rose-500/15"
                >
                  <RefreshCw className="h-3 w-3" />
                  <span>Retry</span>
                </button>
              )}

              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-medium text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                aria-label="Copy response"
              >
                {copied ? (
                  <>
                    <Check className="h-3 w-3 text-emerald-500" />
                    <span className="text-emerald-600 dark:text-emerald-400">
                      Copied
                    </span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3 w-3" />
                    <span>Copy</span>
                  </>
                )}
              </button>
            </div>
          </div>

          <FormattedAIContent content={message.content} />

          {message.sources && message.sources.length > 0 && (
            <div className="mt-4 border-t border-slate-100 pt-3.5 dark:border-white/[0.06]">
              <div className="mb-2.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                <FileSearch className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
                <span>Referenced MITS Notices ({message.sources.length})</span>
              </div>

              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {message.sources.map((source) => (
                  <SourceNoticeCard
                    key={source.id}
                    source={source}
                    onOpenNotice={onOpenNotice}
                  />
                ))}
              </div>
            </div>
          )}
        </div>

        <span className="mt-1.5 inline-block px-1 text-[10px] font-medium text-slate-400 dark:text-slate-500">
          {message.timestamp}
          {message.sources?.length > 0
            ? ` • ${message.sources.length} source${
                message.sources.length === 1 ? "" : "s"
              }`
            : ""}
        </span>
      </div>
    </div>
  );
}
