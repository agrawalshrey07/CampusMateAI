export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  environment: string;
  gemini_configured: boolean;
  timestamp: string;
}

export interface NoticeFilter {
  startDate: string;
  endDate: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  sources?: string[];
  isScaffold?: boolean;
}

export interface ChatResponsePayload {
  status: string;
  answer: string;
  sources: string[];
  gemini_configured: boolean;
}
