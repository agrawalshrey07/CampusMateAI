import { useEffect, useRef, useState } from "react";
import { ChatView } from "./components/chat/ChatView";
import { NoticePreviewModal } from "./components/common/NoticePreviewModal";
import { DashboardView } from "./components/dashboard/DashboardView";
import { DeadlinesView } from "./components/deadlines/DeadlinesView";
import { Sidebar } from "./components/layout/Sidebar";
import { TopBar } from "./components/layout/TopBar";
import { NoticeExplorerView } from "./components/notices/NoticeExplorerView";
import { SettingsView } from "./components/settings/SettingsView";
import {
  checkBackendHealth,
  fetchDeadlines,
  getDateRangeFromDays,
  sendChatQuery,
} from "./services/api";

function formatTimestamp() {
  return new Date().toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function createMessageId(prefix) {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function getInitialTheme() {
  try {
    const saved = localStorage.getItem("campusmate-theme");
    if (saved === "light" || saved === "dark") {
      return saved;
    }
  } catch {
    // Ignore storage access errors
  }
  return "dark";
}

export default function App() {
  const [theme, setTheme] = useState(getInitialTheme);
  const [activeView, setActiveView] = useState("dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dashboardPrompt, setDashboardPrompt] = useState("");
  const [chatInput, setChatInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [isResponding, setIsResponding] = useState(false);
  const [dueSoonCount, setDueSoonCount] = useState(null);
  const [backendOnline, setBackendOnline] = useState(null);
  const [previewNotice, setPreviewNotice] = useState(null);
  const [settings, setSettings] = useState({
    branch: "Computer Science & Engineering",
    semester: "7th Semester",
    examAlerts: true,
    deadlineAlerts: true,
  });

  const isSubmittingRef = useRef(false);
  const chatAbortRef = useRef(null);

  const updateSettings = (key, value) => {
    setSettings((prev) => ({ ...prev, [key]: value }));
  };

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    try {
      localStorage.setItem("campusmate-theme", theme);
    } catch {
      // Ignore storage access errors
    }
  }, [theme]);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function loadAppStatus() {
      const [healthResult, deadlineResult] = await Promise.allSettled([
        checkBackendHealth({ signal: controller.signal }),
        fetchDeadlines(
          { status: "Due Soon", limit: 1, offset: 0 },
          { signal: controller.signal }
        ),
      ]);

      if (!active) return;

      if (healthResult.status === "fulfilled") {
        setBackendOnline(healthResult.value.ok);
      } else if (healthResult.reason?.code !== "ABORTED") {
        setBackendOnline(false);
      }

      if (deadlineResult.status === "fulfilled") {
        setDueSoonCount(deadlineResult.value.total);
      }
    }

    loadAppStatus();

    return () => {
      active = false;
      controller.abort();
      chatAbortRef.current?.abort();
    };
  }, []);

  const toggleTheme = () => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  };

  const handleSendChatQuery = async (promptText, queryOptions = {}) => {
    const cleanPrompt = promptText.trim();
    if (!cleanPrompt || isSubmittingRef.current) return;

    isSubmittingRef.current = true;
    chatAbortRef.current?.abort();

    const controller = new AbortController();
    chatAbortRef.current = controller;

    const userTimestamp = formatTimestamp();
    setMessages((prev) => [
      ...prev,
      {
        id: createMessageId("user"),
        role: "user",
        content: cleanPrompt,
        timestamp: userTimestamp,
      },
    ]);

    setDashboardPrompt("");
    setChatInput("");
    setActiveView("chat");
    setIsResponding(true);

    try {
      const response = await sendChatQuery(
        {
          query: cleanPrompt,
          startDate: queryOptions.startDate ?? null,
          endDate: queryOptions.endDate ?? null,
          category: queryOptions.category ?? null,
        },
        { signal: controller.signal }
      );

      setMessages((prev) => [
        ...prev,
        {
          id: createMessageId("assistant"),
          role: "assistant",
          content: response.answer,
          sources: response.citations,
          status: response.status,
          isError: response.status === "error",
          geminiConfigured: response.geminiConfigured,
          retryQuery: response.status === "error" ? cleanPrompt : null,
          retryOptions: response.status === "error" ? queryOptions : null,
          timestamp: formatTimestamp(),
        },
      ]);
    } catch (err) {
      if (err?.code === "ABORTED") return;

      setMessages((prev) => [
        ...prev,
        {
          id: createMessageId("assistant"),
          role: "assistant",
          content:
            err?.message ||
            "Unable to reach the CampusMate AI backend. Please try again.",
          sources: [],
          status: "error",
          isError: true,
          retryQuery: cleanPrompt,
          retryOptions: queryOptions,
          timestamp: formatTimestamp(),
        },
      ]);
    } finally {
      if (chatAbortRef.current === controller) {
        chatAbortRef.current = null;
      }
      isSubmittingRef.current = false;
      setIsResponding(false);
    }
  };

  const handleResetChat = () => {
    chatAbortRef.current?.abort();
    chatAbortRef.current = null;
    isSubmittingRef.current = false;
    setIsResponding(false);
    setMessages([]);
  };

  const handleQuickAction = (action) => {
    if (action.id === "upcoming-deadlines") {
      setActiveView("deadlines");
      return;
    }
    if (action.id === "summarize-10-days") {
      const { startDate, endDate } = getDateRangeFromDays(10);
      handleSendChatQuery(action.prompt, { startDate, endDate });
      return;
    }
    if (action.id === "exam-updates") {
      handleSendChatQuery(action.prompt, { category: "Examination" });
      return;
    }
    handleSendChatQuery(action.prompt);
  };

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 text-slate-900 transition-colors duration-200 dark:bg-[#070B14] dark:text-slate-100">
      <Sidebar
        activeView={activeView}
        onSelectView={setActiveView}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        showDeadlineBadge={settings.deadlineAlerts}
        dueSoonCount={dueSoonCount}
      />

      <div className="relative flex flex-1 flex-col overflow-hidden bg-grid-subtle">
        {/* Ambient background glow */}
        <div className="pointer-events-none absolute inset-x-0 top-0 h-80 bg-[radial-gradient(ellipse_at_top,_rgba(99,102,241,0.08),_transparent_70%)] dark:bg-[radial-gradient(ellipse_at_top,_rgba(99,102,241,0.14),_transparent_70%)]" />

        <TopBar
          activeView={activeView}
          theme={theme}
          backendOnline={backendOnline}
          onToggleTheme={toggleTheme}
          onToggleSidebar={() => setSidebarOpen((prev) => !prev)}
          onNewChat={() => setActiveView("chat")}
        />

        <main className="relative flex-1 overflow-y-auto">
          {activeView === "dashboard" && (
            <DashboardView
              promptInput={dashboardPrompt}
              isResponding={isResponding}
              onPromptInputChange={setDashboardPrompt}
              onAskAI={handleSendChatQuery}
              onQuickAction={handleQuickAction}
              onNavigate={setActiveView}
              onPreviewNotice={setPreviewNotice}
              prioritizeExams={settings.examAlerts}
            />
          )}

          {activeView === "chat" && (
            <ChatView
              messages={messages}
              input={chatInput}
              isResponding={isResponding}
              onInputChange={setChatInput}
              onSendMessage={handleSendChatQuery}
              onResetChat={handleResetChat}
              onPreviewNotice={setPreviewNotice}
            />
          )}

          {activeView === "notices" && (
            <NoticeExplorerView
              onPreviewNotice={setPreviewNotice}
              onAskAI={handleSendChatQuery}
            />
          )}

          {activeView === "deadlines" && (
            <DeadlinesView
              onAskAI={handleSendChatQuery}
              onPreviewNotice={setPreviewNotice}
            />
          )}

          {activeView === "settings" && (
            <SettingsView
              settings={settings}
              onUpdateSettings={updateSettings}
            />
          )}
        </main>
      </div>

      <NoticePreviewModal
        notice={previewNotice}
        onClose={() => setPreviewNotice(null)}
        onAskAI={handleSendChatQuery}
      />
    </div>
  );
}
