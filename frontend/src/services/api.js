/**
 * CampusMate AI — Frontend API Client Foundation
 * -----------------------------------------------------------------------------
 * Communicates with the FastAPI backend through Vite's `/api` proxy (`/api/v1`)
 * and normalizes backend `snake_case` payloads into the `camelCase` structures
 * expected by CampusMate AI React components.
 *
 * NOTE: Not yet wired into UI views; existing placeholder data remains active.
 */

const rawBaseUrl = import.meta.env?.VITE_API_BASE_URL ?? "";
const API_BASE = rawBaseUrl.replace(/\/$/, "");
const API_V1 = `${API_BASE}/api/v1`;

const DEFAULT_TIMEOUT_MS = 20000;
const LONG_TIMEOUT_MS = 45000;

export class ApiError extends Error {
  constructor(message, { status = 0, code = "API_ERROR", details = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function createAbortContext(externalSignal, timeoutMs) {
  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => {
    controller.abort(externalSignal?.reason);
  };

  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort(externalSignal.reason);
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  const timerId =
    timeoutMs > 0
      ? setTimeout(() => {
          timedOut = true;
          controller.abort();
        }, timeoutMs)
      : null;

  const cleanup = () => {
    if (timerId !== null) {
      clearTimeout(timerId);
    }
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  };

  return {
    signal: controller.signal,
    didTimeout: () => timedOut,
    cleanup,
  };
}

async function requestJson(path, options = {}) {
  const {
    method = "GET",
    headers = {},
    body,
    signal: externalSignal,
    timeoutMs = DEFAULT_TIMEOUT_MS,
  } = options;

  const abortCtx = createAbortContext(externalSignal, timeoutMs);

  let response;
  try {
    response = await fetch(`${API_V1}${path}`, {
      method,
      headers: {
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: abortCtx.signal,
    });
  } catch (err) {
    abortCtx.cleanup();

    if (err?.name === "AbortError") {
      if (abortCtx.didTimeout()) {
        throw new ApiError("Request timed out while waiting for the backend.", {
          status: 408,
          code: "TIMEOUT",
        });
      }
      throw new ApiError("Request was cancelled.", {
        status: 0,
        code: "ABORTED",
      });
    }

    throw new ApiError(
      "Unable to reach the CampusMate AI backend. Ensure FastAPI is running on port 8000.",
      {
        status: 0,
        code: "NETWORK_ERROR",
        details: err?.message ?? null,
      }
    );
  }

  abortCtx.cleanup();

  let payload = null;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    try {
      payload = await response.json();
    } catch {
      throw new ApiError("Received invalid JSON from the backend.", {
        status: response.status,
        code: "INVALID_JSON",
      });
    }
  } else {
    const textBody = await response.text();
    if (!response.ok) {
      throw new ApiError(
        textBody || `Request failed with status ${response.status}.`,
        {
          status: response.status,
          code: "HTTP_ERROR",
        }
      );
    }
    return textBody;
  }

  if (!response.ok) {
    const detailMessage =
      typeof payload?.detail === "string"
        ? payload.detail
        : typeof payload?.message === "string"
        ? payload.message
        : `Request failed with status ${response.status}.`;

    throw new ApiError(detailMessage, {
      status: response.status,
      code: "HTTP_ERROR",
      details: payload,
    });
  }

  return payload;
}

function extractPdfFilename(url) {
  if (!url || typeof url !== "string") return "Notice_Attachment.pdf";
  try {
    const parsed = new URL(url, "https://web.mitsgwalior.in");
    const lastSegment = parsed.pathname.split("/").filter(Boolean).pop();
    return lastSegment ? decodeURIComponent(lastSegment) : "Notice_Attachment.pdf";
  } catch {
    const fallback = url.split("/").filter(Boolean).pop();
    return fallback || "Notice_Attachment.pdf";
  }
}

function formatPublishedDate(isoString) {
  if (!isoString) return "Date unavailable";
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return "Date unavailable";
  return parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "2-digit",
    year: "numeric",
  });
}

function computeDaysAgo(isoString) {
  if (!isoString) return null;
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return null;

  const now = new Date();
  const todayUtc = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  const pubUtc = Date.UTC(
    parsed.getUTCFullYear(),
    parsed.getUTCMonth(),
    parsed.getUTCDate()
  );
  return Math.max(0, Math.round((todayUtc - pubUtc) / 86400000));
}

function formatRelativeTime(daysAgo) {
  if (daysAgo === null) return "Date unavailable";
  if (daysAgo === 0) return "Today";
  if (daysAgo === 1) return "1 day ago";
  return `${daysAgo} days ago`;
}

function buildExcerpt(text, maxChars = 220) {
  if (!text || typeof text !== "string") return "";
  const cleaned = text.replace(/\s+/g, " ").trim();
  if (cleaned.length <= maxChars) return cleaned;
  return `${cleaned.slice(0, maxChars).trimEnd()}...`;
}

export function normalizePdfDocument(raw) {
  const url = raw?.url ?? "";
  return {
    url,
    name: extractPdfFilename(url),
    status: raw?.status ?? "unknown",
    text: raw?.text ?? null,
    pageCount: raw?.page_count ?? 0,
    cached: Boolean(raw?.cached),
    contentSha256: raw?.content_sha256 ?? null,
    etag: raw?.etag ?? null,
    lastModified: raw?.last_modified ?? null,
    lastCheckedAt: raw?.last_checked_at ?? null,
    error: raw?.error ?? null,
  };
}

/**
 * Normalize a backend NoticeSummary, NoticeRecord, or NoticeCitation into
 * the camelCase shape consumed by NoticeCard, NoticePreviewModal, and SourceNoticeCard.
 */
export function normalizeNotice(raw) {
  const pdfUrls = Array.isArray(raw?.pdf_urls)
    ? raw.pdf_urls.filter((url) => typeof url === "string" && url.trim())
    : [];

  const normalizedPdfs = Array.isArray(raw?.pdfs)
    ? raw.pdfs.map(normalizePdfDocument)
    : [];

  const pdfFiles =
    normalizedPdfs.length > 0
      ? normalizedPdfs
      : pdfUrls.map((url) => ({
          url,
          name: extractPdfFilename(url),
          status: raw?.pdf_extraction_status ?? "none",
        }));

  const publishedAt = raw?.published_date ?? null;
  const daysAgo = computeDaysAgo(publishedAt);
  const description = raw?.description?.trim() || null;
  const extractedPdfText = raw?.extracted_pdf_text ?? null;

  const summary =
    description ||
    buildExcerpt(extractedPdfText) ||
    "Open the notice link or attached PDF to view complete circular details.";

  return {
    id: raw?.id ?? "",
    title: raw?.title ?? "Untitled Notice",
    category: raw?.category ?? "Notifications",
    department: raw?.department ?? raw?.category ?? "MITS Gwalior",
    publishedAt,
    publishedDate: formatPublishedDate(publishedAt),
    daysAgo,
    relativeTime: formatRelativeTime(daysAgo),
    isNew: daysAgo !== null && daysAgo <= 3,
    link: raw?.link ?? null,
    sourceUrl: raw?.source_url ?? raw?.link ?? pdfUrls[0] ?? null,
    description,
    summary,
    pdfUrls,
    pdfFiles,
    pdfName: pdfUrls.length > 0 ? extractPdfFilename(pdfUrls[0]) : null,
    hasPdf: Boolean(raw?.has_pdf || pdfUrls.length > 0),
    extractedPdfText,
    pdfExtractionStatus: raw?.pdf_extraction_status ?? "none",
    pdfs: normalizedPdfs,
    contentHash: raw?.content_hash ?? "",
    createdAt: raw?.created_at ?? null,
    updatedAt: raw?.updated_at ?? null,
    lastSyncedAt: raw?.last_synced_at ?? null,
  };
}

export function normalizeSyncResponse(raw) {
  return {
    status: raw?.status ?? "ok",
    message: raw?.message ?? "",
    fetched: raw?.fetched ?? 0,
    inserted: raw?.inserted ?? 0,
    updated: raw?.updated ?? 0,
    unchanged: raw?.unchanged ?? 0,
    pdfsExtracted: raw?.pdfs_extracted ?? 0,
    pdfsReused: raw?.pdfs_reused ?? 0,
    pdfsRevalidatedNotModified: raw?.pdfs_revalidated_not_modified ?? 0,
    pdfsDeferred: raw?.pdfs_deferred ?? 0,
  };
}

export function normalizeChatResponse(raw) {
  const normalizedCitations = Array.isArray(raw?.citations)
    ? raw.citations.map(normalizeNotice)
    : [];

  return {
    status: raw?.status ?? "error",
    ok: raw?.status === "ok",
    answer: raw?.answer ?? "",
    citations: normalizedCitations,
    sources: normalizedCitations,
    sourceLabels: Array.isArray(raw?.sources) ? raw.sources : [],
    matchedNotices: raw?.matched_notices ?? normalizedCitations.length,
    geminiConfigured: Boolean(raw?.gemini_configured),
  };
}

/**
 * Compute an ISO YYYY-MM-DD startDate/endDate range for relative day windows
 * (e.g. Last 7 days, Last 10 days, Last 30 days).
 */
export function getDateRangeFromDays(days) {
  if (!Number.isFinite(days) || days <= 0) {
    return { startDate: null, endDate: null };
  }
  const end = new Date();
  const start = new Date(end);
  start.setDate(end.getDate() - days);

  const toDateOnly = (dt) => dt.toISOString().slice(0, 10);
  return {
    startDate: toDateOnly(start),
    endDate: toDateOnly(end),
  };
}

/**
 * Check FastAPI service health and Gemini configuration readiness.
 * GET /api/v1/health
 */
export async function checkBackendHealth(options = {}) {
  const data = await requestJson("/health", {
    signal: options.signal,
    timeoutMs: options.timeoutMs ?? DEFAULT_TIMEOUT_MS,
  });

  return {
    status: data?.status ?? "unknown",
    ok: data?.status === "ok",
    service: data?.service ?? "CampusMate AI",
    version: data?.version ?? "0.1.0",
    environment: data?.environment ?? "development",
    geminiConfigured: Boolean(data?.gemini_configured),
    timestamp: data?.timestamp ?? null,
  };
}

/**
 * Fetch persisted notices from SQLite with optional filtering and pagination.
 * GET /api/v1/notices
 */
export async function fetchNotices(filters = {}, options = {}) {
  const params = new URLSearchParams();

  if (filters.search && filters.search.trim()) {
    params.set("search", filters.search.trim());
  }
  if (
    filters.category &&
    filters.category.trim() &&
    filters.category.trim().toLowerCase() !== "all"
  ) {
    params.set("category", filters.category.trim());
  }
  if (filters.startDate) {
    params.set("start_date", filters.startDate);
  }
  if (filters.endDate) {
    params.set("end_date", filters.endDate);
  }
  if (filters.limit !== undefined && filters.limit !== null) {
    params.set("limit", String(filters.limit));
  }
  if (filters.offset !== undefined && filters.offset !== null) {
    params.set("offset", String(filters.offset));
  }
  if (typeof filters.sync === "boolean") {
    params.set("sync", String(filters.sync));
  }

  const queryString = params.toString();
  const path = queryString ? `/notices?${queryString}` : "/notices";

  const data = await requestJson(path, {
    signal: options.signal,
    timeoutMs:
      options.timeoutMs ?? (filters.sync ? LONG_TIMEOUT_MS : DEFAULT_TIMEOUT_MS),
  });

  const items = Array.isArray(data?.items) ? data.items.map(normalizeNotice) : [];

  return {
    status: data?.status ?? "ok",
    message: data?.message ?? "",
    total: data?.total ?? items.length,
    limit: data?.limit ?? null,
    offset: data?.offset ?? 0,
    items,
  };
}

/**
 * Fetch full details and extracted PDF records for a single notice.
 * GET /api/v1/notices/{notice_id}
 */
export async function fetchNoticeById(noticeId, options = {}) {
  if (!noticeId || typeof noticeId !== "string") {
    throw new ApiError("A valid notice ID is required.", {
      status: 400,
      code: "VALIDATION_ERROR",
    });
  }

  const data = await requestJson(`/notices/${encodeURIComponent(noticeId)}`, {
    signal: options.signal,
    timeoutMs: options.timeoutMs ?? DEFAULT_TIMEOUT_MS,
  });

  return {
    status: data?.status ?? "ok",
    notice: data?.notice ? normalizeNotice(data.notice) : null,
  };
}

/**
 * Trigger an explicit MITS Gwalior RSS + PyMuPDF synchronization into SQLite.
 * POST /api/v1/notices/sync
 */
export async function syncNotices(params = {}, options = {}) {
  const searchParams = new URLSearchParams();
  if (typeof params.verifyPdfChanges === "boolean") {
    searchParams.set("verify_pdf_changes", String(params.verifyPdfChanges));
  }

  const queryString = searchParams.toString();
  const path = queryString ? `/notices/sync?${queryString}` : "/notices/sync";

  const data = await requestJson(path, {
    method: "POST",
    signal: options.signal,
    timeoutMs: options.timeoutMs ?? LONG_TIMEOUT_MS,
  });

  return normalizeSyncResponse(data);
}

/**
 * Send a chat query grounded in MITS Gwalior notices and extracted PDF text.
 * POST /api/v1/chat
 *
 * Accepts either `{ query, startDate, endDate, category }` or `(queryString, filterObj)`.
 */
export async function sendChatQuery(queryOrParams, maybeFilterOrOptions = {}, maybeOptions = {}) {
  let payload;
  let options;

  if (typeof queryOrParams === "string") {
    payload = {
      query: queryOrParams.trim(),
      startDate: maybeFilterOrOptions?.startDate ?? null,
      endDate: maybeFilterOrOptions?.endDate ?? null,
      category: maybeFilterOrOptions?.category ?? null,
    };
    options = maybeOptions;
  } else {
    payload = {
      query: (queryOrParams?.query ?? "").trim(),
      startDate: queryOrParams?.startDate ?? null,
      endDate: queryOrParams?.endDate ?? null,
      category: queryOrParams?.category ?? null,
    };
    options = maybeFilterOrOptions;
  }

  if (!payload.query) {
    throw new ApiError("Please enter a question before sending.", {
      status: 400,
      code: "VALIDATION_ERROR",
    });
  }

  const category =
    payload.category && payload.category.trim().toLowerCase() !== "all"
      ? payload.category.trim()
      : null;

  const data = await requestJson("/chat", {
    method: "POST",
    body: {
      query: payload.query,
      start_date: payload.startDate || null,
      end_date: payload.endDate || null,
      category,
    },
    signal: options?.signal,
    timeoutMs: options?.timeoutMs ?? LONG_TIMEOUT_MS,
  });

  return normalizeChatResponse(data);
}

function formatDateOnly(isoDate) {
  if (!isoDate || typeof isoDate !== "string") return "Date unavailable";
  const match = isoDate.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (match) {
    const year = Number(match[1]);
    const month = Number(match[2]) - 1;
    const day = Number(match[3]);
    const localDate = new Date(year, month, day);
    if (!Number.isNaN(localDate.getTime())) {
      return localDate.toLocaleDateString("en-US", {
        month: "short",
        day: "2-digit",
        year: "numeric",
      });
    }
  }
  return formatPublishedDate(isoDate);
}

/**
 * Normalize a backend DeadlineItem into the camelCase shape consumed by
 * DeadlineCard, DeadlinesView, and UpcomingDeadlinesSection.
 */
export function normalizeDeadline(raw) {
  const pdfUrls = Array.isArray(raw?.pdf_urls)
    ? raw.pdf_urls.filter((url) => typeof url === "string" && url.trim())
    : [];

  const pdfFiles = pdfUrls.map((url) => ({
    url,
    name: extractPdfFilename(url),
  }));

  const dueDateRaw = raw?.due_date ?? null;
  const daysRemaining =
    typeof raw?.days_remaining === "number" ? raw.days_remaining : null;
  const status = raw?.status ?? "Upcoming";
  const category = raw?.category ?? "Notifications";

  return {
    id: raw?.id ?? "",
    noticeId: raw?.notice_id ?? "",
    title: raw?.title ?? "Untitled Deadline",
    dueDateRaw,
    dueDate: formatDateOnly(dueDateRaw),
    daysRemaining,
    daysLeft: daysRemaining,
    category,
    department: category,
    status,
    isUrgent: status === "Due Soon",
    description: raw?.description?.trim() || null,
    sourceNoticeTitle: raw?.source_notice_title ?? "Official MITS Notice",
    sourceTitle: raw?.source_notice_title ?? "Official MITS Notice",
    sourceUrl: raw?.source_url ?? pdfUrls[0] ?? null,
    pdfUrls,
    pdfFiles,
    pdfName: pdfUrls.length > 0 ? extractPdfFilename(pdfUrls[0]) : null,
    hasPdf: pdfUrls.length > 0,
    createdAt: raw?.created_at ?? null,
    updatedAt: raw?.updated_at ?? null,
  };
}

/**
 * Fetch extracted submission deadlines from SQLite (fast, read-only).
 * GET /api/v1/deadlines
 */
export async function fetchDeadlines(filters = {}, options = {}) {
  const params = new URLSearchParams();

  if (
    filters.category &&
    filters.category.trim() &&
    filters.category.trim().toLowerCase() !== "all"
  ) {
    params.set("category", filters.category.trim());
  }
  if (
    filters.status &&
    filters.status.trim() &&
    filters.status.trim().toLowerCase() !== "all"
  ) {
    params.set("status", filters.status.trim());
  }
  if (filters.limit !== undefined && filters.limit !== null) {
    params.set("limit", String(filters.limit));
  }
  if (filters.offset !== undefined && filters.offset !== null) {
    params.set("offset", String(filters.offset));
  }

  const queryString = params.toString();
  const path = queryString ? `/deadlines?${queryString}` : "/deadlines";

  const data = await requestJson(path, {
    signal: options.signal,
    timeoutMs: options.timeoutMs ?? DEFAULT_TIMEOUT_MS,
  });

  const items = Array.isArray(data?.items)
    ? data.items.map(normalizeDeadline)
    : [];

  return {
    status: data?.status ?? "ok",
    message: data?.message ?? "",
    total: data?.total ?? items.length,
    limit: data?.limit ?? null,
    offset: data?.offset ?? 0,
    asOfDate: data?.as_of_date ?? null,
    items,
  };
}

/**
 * Trigger explicit deadline extraction from unprocessed notices.
 * POST /api/v1/deadlines/extract
 */
export async function extractDeadlines(params = {}, options = {}) {
  const searchParams = new URLSearchParams();
  if (typeof params.syncNotices === "boolean") {
    searchParams.set("sync_notices", String(params.syncNotices));
  }
  if (typeof params.background === "boolean") {
    searchParams.set("background", String(params.background));
  }

  const queryString = searchParams.toString();
  const path = queryString
    ? `/deadlines/extract?${queryString}`
    : "/deadlines/extract";

  const data = await requestJson(path, {
    method: "POST",
    signal: options.signal,
    timeoutMs: options.timeoutMs ?? LONG_TIMEOUT_MS,
  });

  return {
    status: data?.status ?? "ok",
    message: data?.message ?? "",
    noticesProcessed: data?.notices_processed ?? 0,
    deadlinesExtracted: data?.deadlines_extracted ?? 0,
    duplicatesRemoved: data?.duplicates_removed ?? 0,
  };
}
