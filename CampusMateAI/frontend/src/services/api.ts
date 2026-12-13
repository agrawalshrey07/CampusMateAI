import type { ChatResponsePayload, HealthStatus, NoticeFilter } from "../types";

const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";
const API_BASE = rawBaseUrl.replace(/\/$/, "");
const API_V1 = `${API_BASE}/api/v1`;

export async function checkBackendHealth(): Promise<HealthStatus> {
  const response = await fetch(`${API_V1}/health`);
  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`);
  }
  return response.json() as Promise<HealthStatus>;
}

export async function sendChatQuery(
  query: string,
  filter: NoticeFilter
): Promise<ChatResponsePayload> {
  const response = await fetch(`${API_V1}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      query,
      start_date: filter.startDate || null,
      end_date: filter.endDate || null,
    }),
  });

  if (!response.ok) {
    throw new Error(`Chat request failed with status ${response.status}`);
  }

  return response.json() as Promise<ChatResponsePayload>;
}
