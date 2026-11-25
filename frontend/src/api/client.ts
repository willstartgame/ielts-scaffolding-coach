import type {
  DashboardSummaryResponse,
  EssayHistoryItem,
  SessionStateResponse,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) {
        detail = payload.detail;
      }
    } catch {
      // Keep status text fallback when response body is not JSON.
    }
    throw new Error(detail);
  }

  return (await response.json()) as T;
}

export function startSession(
  originalEssay: string,
  userId: string
): Promise<SessionStateResponse> {
  return requestJson<SessionStateResponse>("/api/v1/sessions", {
    method: "POST",
    body: JSON.stringify({
      original_essay: originalEssay,
      user_id: userId,
    }),
  });
}

export function getSession(threadId: string): Promise<SessionStateResponse> {
  return requestJson<SessionStateResponse>(
    `/api/v1/sessions/${encodeURIComponent(threadId)}`
  );
}

export function unlockHint(
  threadId: string,
  targetEditId: string
): Promise<SessionStateResponse> {
  return requestJson<SessionStateResponse>(
    `/api/v1/sessions/${encodeURIComponent(threadId)}/hint`,
    {
      method: "POST",
      body: JSON.stringify({ target_edit_id: targetEditId }),
    }
  );
}

export function verifyRevision(
  threadId: string,
  targetEditId: string,
  studentRevision: string
): Promise<SessionStateResponse> {
  return requestJson<SessionStateResponse>(
    `/api/v1/sessions/${encodeURIComponent(threadId)}/verify`,
    {
      method: "POST",
      body: JSON.stringify({
        target_edit_id: targetEditId,
        student_revision: studentRevision,
      }),
    }
  );
}

export function getDashboardSummary(
  userId: string,
  limit = 20
): Promise<DashboardSummaryResponse> {
  const params = new URLSearchParams({
    user_id: userId,
    limit: String(limit),
  });
  return requestJson<DashboardSummaryResponse>(
    `/api/v1/dashboard/summary?${params.toString()}`
  );
}

export function getDashboardHistory(
  userId: string,
  limit = 20
): Promise<EssayHistoryItem[]> {
  const params = new URLSearchParams({
    user_id: userId,
    limit: String(limit),
  });
  return requestJson<EssayHistoryItem[]>(
    `/api/v1/dashboard/history?${params.toString()}`
  );
}
