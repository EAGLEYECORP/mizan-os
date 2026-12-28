import type {
  Impact,
  AssistantAnswer, AssistantCapabilities, Case, CaseEvent, Citation, Draft, Doc, Hit,
  PackVerification, Principal, Provider, RetentionPurgeReport, RetentionStatus,
  SourceDescriptor, Span, TemporalCandidate, Version, WorkflowResult,
} from './types';

const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? '';
const USER_KEY = 'mizan-dev-user';

export const DEV_USERS = [
  'dev-greffier', 'dev-magistrat', 'dev-juriste', 'dev-juriste-sealed',
  'dev-daj', 'dev-auditor', 'dev-admin', 'dev-operator',
];

export function currentUser(): string {
  return localStorage.getItem(USER_KEY) || 'dev-greffier';
}

export function setCurrentUser(user: string): void {
  localStorage.setItem(USER_KEY, user);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  headers.set('X-Mizan-Dev-User', currentUser());
  const response = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (body.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch { /* non-JSON error */ }
    throw new Error(detail);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const api = {
  health: () => request<Record<string, unknown>>('/api/health'),
  me: () => request<Principal>('/api/me'),
  cases: () => request<Case[]>('/api/cases'),
  impact: () => request<Impact>('/api/impact'),
  case: (id: string) => request<Case>(`/api/cases/${encodeURIComponent(id)}`),
  documents: (caseId: string) => request<Doc[]>(`/api/cases/${encodeURIComponent(caseId)}/documents`),
  spans: (documentId: string) => request<Span[]>(`/api/documents/${encodeURIComponent(documentId)}/spans`),
  events: (caseId: string) => request<CaseEvent[]>(`/api/cases/${encodeURIComponent(caseId)}/events`),
  drafts: (caseId: string) => request<Draft[]>(`/api/cases/${encodeURIComponent(caseId)}/drafts`),
  tickets: (caseId: string) => request<{ id: string; status: string; reason: string }[]>(`/api/cases/${encodeURIComponent(caseId)}/review-tickets`),
  sources: () => request<{ id: string; reference: string; title_fr: string; title_ar: string; domain: string; status: string }[]>('/api/sources'),
  providers: () => request<Provider[]>('/api/sources/providers'),
  orientationSearch: (query: string, lang: string = 'auto') =>
    request<SourceDescriptor[]>('/api/orientation/search', json('POST', { query, lang, limit: 20 })),
  verifyPack: (pack: string) => request<PackVerification>('/api/packs/verify', json('POST', { pack })),
  importPack: (pack: string) => request<Record<string, unknown>>('/api/packs/import', json('POST', { pack })),
  versions: (sourceId: string) => request<Version[]>(`/api/sources/${encodeURIComponent(sourceId)}/versions`),
  search: (query: string, lang: string, caseId: string | null) =>
    request<Hit[]>('/api/search', json('POST', { query, lang, case_id: caseId, limit: 20 })),
  temporal: (onDate: string, sourceId: string, domain: string) =>
    request<TemporalCandidate[]>('/api/temporal/candidates', json('POST', { on_date: onDate, source_id: sourceId, domain })),
  upload: (caseId: string, file: File, language: string) => {
    const form = new FormData();
    form.append('file', file);
    form.append('language', language);
    return request<{ document: Doc; job: { id: string; status: string }; duplicate: boolean }>(
      `/api/cases/${encodeURIComponent(caseId)}/documents`, { method: 'POST', body: form },
    );
  },
  runJobs: () => request<{ processed: number; results: { status: string; error?: string }[] }>('/api/jobs/run', json('POST')),
  workflow: (caseId: string, name: string) =>
    request<WorkflowResult>(`/api/cases/${encodeURIComponent(caseId)}/workflows/${name}`, json('POST')),
  createDraft: (caseId: string, payload: unknown) =>
    request<WorkflowResult>(`/api/cases/${encodeURIComponent(caseId)}/drafts`, json('POST', payload)),
  submitReview: (draftId: string) => request<{ ticket_id: string; status: string; reason: string }>(`/api/drafts/${encodeURIComponent(draftId)}/submit-review`, json('POST')),
  decide: (ticketId: string, decision: string, note: string) =>
    request<{ status: string }>(`/api/review-tickets/${encodeURIComponent(ticketId)}/decision`, json('POST', { decision, note })),
  export: (draftId: string) => request<{ content: string; sha256: string; approved_by: string }>(`/api/drafts/${encodeURIComponent(draftId)}/export`, json('POST')),
  auditVerify: () => request<{ valid: boolean; checked: number; head_hash: string }>('/api/audit/verify'),
  createEvent: (caseId: string, payload: unknown) =>
    request<CaseEvent>(`/api/cases/${encodeURIComponent(caseId)}/events`, json('POST', payload)),
  updateEvent: (eventId: string, payload: unknown) =>
    request<CaseEvent>(`/api/events/${encodeURIComponent(eventId)}`, json('PATCH', payload)),
  createCase: (payload: unknown) => request<Case>('/api/cases', json('POST', payload)),
  assistantCapabilities: () => request<AssistantCapabilities>('/api/assistant/capabilities'),
  assistantAsk: (question: string, lang: string, factDate: string, limit = 3) =>
    request<AssistantAnswer>('/api/assistant/ask', json('POST', { question, lang, fact_date: factDate, limit })),
  retentionStatus: () => request<RetentionStatus>('/api/retention/status'),
  retentionPurge: (dryRun: boolean) => request<RetentionPurgeReport>('/api/retention/purge', json('POST', { dry_run: dryRun })),
  citation: (citation: Citation) => citation,
};
