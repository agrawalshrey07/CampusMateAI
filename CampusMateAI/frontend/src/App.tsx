import { useEffect, useState } from "react";
import { ChatContainer } from "./components/chat/ChatContainer";
import { Header } from "./components/layout/Header";
import { Sidebar } from "./components/layout/Sidebar";
import { checkBackendHealth, sendChatQuery } from "./services/api";
import type { ChatMessage, HealthStatus, NoticeFilter } from "./types";

function formatTimestamp(): string {
  return new Date().toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [backendOnline, setBackendOnline] = useState(false);
  const [filter, setFilter] = useState<NoticeFilter>({
    startDate: "",
    endDate: "",
  });
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    let active = true;

    async function pollHealth() {
      try {
        const status = await checkBackendHealth();
        if (active) {
          setHealth(status);
          setBackendOnline(true);
        }
      } catch {
        if (active) {
          setHealth(null);
          setBackendOnline(false);
        }
      }
    }

    pollHealth();
    const interval = setInterval(pollHealth, 15000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  const handleSend = async (overrideQuery?: string) => {
    const query = (overrideQuery ?? input).trim();
    if (!query || isLoading) return;

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: query,
      timestamp: formatTimestamp(),
    };

    setMessages((prev) => [...prev, userMessage]);
    if (!overrideQuery) {
      setInput("");
    }
    setIsLoading(true);

    try {
      const response = await sendChatQuery(query, filter);
      const assistantMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: response.answer,
        timestamp: formatTimestamp(),
        sources: response.sources,
        isScaffold: response.status === "scaffold",
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch {
      const fallbackMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content:
          "Unable to reach the FastAPI backend at /api/v1/chat. Make sure uvicorn is running on port 8000.",
        timestamp: formatTimestamp(),
      };
      setMessages((prev) => [...prev, fallbackMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-screen flex-col bg-slate-950 text-slate-100">
      <Header
        health={health}
        backendOnline={backendOnline}
        onToggleSidebar={() => setSidebarOpen((prev) => !prev)}
      />

      <div className="flex flex-1 overflow-hidden">
        <Sidebar
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
          filter={filter}
          onFilterChange={setFilter}
          onSelectPrompt={(prompt) => setInput(prompt)}
        />

        <main className="flex flex-1 flex-col overflow-hidden bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-indigo-950/25 via-slate-950 to-slate-950">
          <ChatContainer
            messages={messages}
            input={input}
            onInputChange={setInput}
            onSend={() => handleSend()}
            isLoading={isLoading}
            filter={filter}
          />
        </main>
      </div>
    </div>
  );
}
