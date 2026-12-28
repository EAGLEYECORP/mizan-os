import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from '../src/App';

const fixtures: Record<string, unknown> = {
  '/api/health': { status: 'ok', status_label: 'technical-scaffold-not-production', dataset: 'synthetic-only' },
  '/api/me': {
    id: 'dev-greffier', display_name: 'Greffier synthétique', roles: ['greffier'],
    jurisdictions: ['Casablanca-Synthetic'], chambers: ['civil'], clearance: 'standard', auth_mode: 'dev',
  },
  '/api/cases': [{
    id: 'SYN-CASE-001', title_fr: 'Dossier synthétique — requête civile', title_ar: 'ملف تركيبي — طلب مدني',
    jurisdiction: 'Casablanca-Synthetic', chamber: 'civil', sealed: 0, sensitivity: 'synthetic', description: '',
    external_system: 'mahakim', external_case_id: 'MAH-SYN-2026-0001', case_type: 'civil', priority: 'high', assigned_to: '',
  }],
  '/api/sources': [{
    id: 'SYN-SRC-PROC-001', reference: 'MIZAN-SYN-PROC-001', domain: 'procedure',
    title_fr: 'Règle synthétique de procédure — dépôt (FICTIF)', title_ar: 'قاعدة تركيبية للإجراءات — الإيداع (خيالي)',
  }],
  '/api/cases/SYN-CASE-001/documents': [],
  '/api/cases/SYN-CASE-001/events': [],
  '/api/cases/SYN-CASE-001/drafts': [],
  '/api/cases/SYN-CASE-001/review-tickets': [],
  '/api/sources/SYN-SRC-PROC-001/versions': [{
    id: 'SYN-VER-PROC-V1', source_id: 'SYN-SRC-PROC-001', version_label: 'v1', lang: 'fr',
    body: "Règle fictive — aucune valeur juridique.", effective_from: '2024-01-01', effective_to: '', repealed_on: '', status: 'approved',
  }],
  '/api/audit/verify': { valid: true, checked: 3, head_hash: 'abc' },
  '/api/assistant/capabilities': {
    provider: 'synthetic-extractive', offline: true, generative: false, external_calls: false, autonomous: false,
    allowed_source_class: 'VERIFIED_OFFICIAL', verifier: 'domain/citation_verifier.py',
    citation_policy: 'verified', data_label: 'SYNTHETIC / SYNTHÉTIQUE / تركيبية',
    disclaimer_fr: 'Ne constitue ni un avis ni une décision ; validation humaine.', disclaimer_ar: '', limits: [],
  },
  '/api/retention/status': {
    enabled: false, case_days: 0, audit_days: 1825, backup_days: 35,
    candidates: { cases: 4, audit_events: 1 }, warnings: [], note: 'B-14',
  },
  '/api/impact': {
    synthetic_only: true, no_personal_ranking: true, note: 'agrégé',
    backlog: { cases_total: 4, cases_open: 4, documents_total: 1, documents_indexed: 1, documents_pending_ocr: 0, documents_ocr_failed: 0, drafts_total: 0, drafts_pending_review: 0, drafts_approved_or_exported: 0, reviews_open: 0, events_total: 2 },
    by_case_type: [{ case_type: 'civil', n: 3 }], by_priority: [{ priority: 'normal', n: 2 }],
    controls: { audit_chain_valid: true, human_review_required: true, sovereign_mode: true },
  },
};

function jsonResponse(body: unknown) {
  return { ok: true, status: 200, json: async () => body } as Response;
}

beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/me') {
      const who = new Headers(init?.headers).get('X-Mizan-Dev-User') || 'dev-greffier';
      return jsonResponse({
        ...(fixtures['/api/me'] as Record<string, unknown>),
        id: who,
        roles: who === 'dev-admin' ? ['admin_tech'] : ['greffier'],
      });
    }
    if (url === '/api/search' && method === 'POST') {
      return jsonResponse([{
        id: '1', kind: 'public_corpus', case_id: '', source_id: 'SYN-SRC-PROC-001', version_id: 'SYN-VER-PROC-V1',
        span_id: '', title: 'Règle synthétique', snippet: 'Règle fictive', reference: 'MIZAN-SYN-PROC-001/v1',
        sha256: 'abc', score: 3, match_type: 'exact_reference',
      }]);
    }
    if (url.includes('/workflows/inventory')) {
      return jsonResponse({ workflow: 'inventory', case_id: 'SYN-CASE-001', status: 'DONE', items: [], citations: [], warnings: [] });
    }
    if (url === '/api/temporal/candidates') return jsonResponse([]);
    if (url.includes('/spans')) return jsonResponse([]);
    if (url === '/api/assistant/ask' && method === 'POST') {
      return jsonResponse({
        status: 'ANSWERED', answer: '[1] MIZAN-SYN-PROC-001/v1 — « La requête synthétique doit être déposée au greffe. »',
        lang: 'fr', provider: 'synthetic-extractive', generated: false, offline: true,
        citations: [{
          claim_id: 'assistant-SYN-SRC-PROC-001-SYN-VER-PROC-V1', status: 'VERIFIED',
          reasons: ['STRUCTURAL_SUPPORT_ONLY'], source_id: 'SYN-SRC-PROC-001', version_id: 'SYN-VER-PROC-V1',
          span_id: '', reference: 'MIZAN-SYN-PROC-001/v1', page_no: null, sha256_prefix: 'abcdef',
          quote_in_span: true, temporal_status: 'applicable_candidate',
          source_system: 'SYNTHETIC_CURATED_CORPUS', source_class: 'VERIFIED_OFFICIAL',
          version_date: '2024-01-01', retrieval_method: 'full_text', verification_status: 'REVIEWED_APPROVED',
          citation_eligible: true, quote: 'La requête synthétique doit être déposée au greffe.',
        }],
        reasons: ['STRUCTURAL_SUPPORT_ONLY'],
        disclaimer: 'Assistant local hors ligne sur données synthétiques.',
      });
    }
    if (url === '/api/retention/purge' && method === 'POST') {
      return jsonResponse({
        dry_run: true, deleted: { cases: 0 }, files_removed: 0, audit_chain_valid: true,
        warnings: [], policy: { case_days: 0 }, disclaimer: 'B-14',
      });
    }
    return jsonResponse(fixtures[url] ?? []);
  }));
});

describe('MIZAN OS workbench', () => {
  it('renders three accessible panes and switches to real RTL Arabic layout', async () => {
    const { container } = render(<App />);
    expect(await screen.findByRole('heading', { name: 'Pièces & provenance' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Chronologie & rédaction' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Textes & versions' })).toBeInTheDocument();
    expect(container.querySelector('.app')).toHaveAttribute('dir', 'ltr');
    fireEvent.click(screen.getByRole('button', { name: 'ع' }));
    await waitFor(() => expect(container.querySelector('.app')).toHaveAttribute('dir', 'rtl'));
    expect(await screen.findByRole('heading', { name: 'الوثائق والمصدر' })).toBeInTheDocument();
  });

  it('runs a deterministic workflow through the API and shows the actual result', async () => {
    render(<App />);
    const button = await screen.findByRole('button', { name: 'Analyser: inventory' });
    fireEvent.click(button);
    await waitFor(() => expect(fetch).toHaveBeenCalledWith(
      '/api/cases/SYN-CASE-001/workflows/inventory',
      expect.objectContaining({ method: 'POST' }),
    ));
    expect(await screen.findByText(/inventory — DONE/)).toBeInTheDocument();
  });

  it('navigates from a search hit to the legal source viewer', async () => {
    render(<App />);
    const input = await screen.findByPlaceholderText(/Rechercher en français/);
    fireEvent.change(input, { target: { value: 'MIZAN-SYN-PROC-001' } });
    fireEvent.click(screen.getByRole('button', { name: 'Rechercher' }));
    const hit = await screen.findByRole('button', { name: /Règle synthétique/ });
    fireEvent.click(hit);
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Textes & versions' })).toHaveValue('SYN-SRC-PROC-001'));
  });

  it('supports the keyboard shortcut for search and does not expose export before approval', async () => {
    render(<App />);
    const search = await screen.findByPlaceholderText(/Rechercher en français/);
    fireEvent.keyDown(window, { key: 'k', ctrlKey: true });
    expect(document.activeElement).toBe(search);
    expect(screen.queryByRole('button', { name: 'Exporter après validation' })).not.toBeInTheDocument();
  });

  it('shows the offline grounded assistant for content roles and retention controls for admin only', async () => {
    render(<App />);
    expect(await screen.findByText(/Assistant local hors ligne/)).toBeInTheDocument();
    expect(screen.queryByText(/Purge désactivée tant qu/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Interroger (hors ligne)' }));
    expect(await screen.findByText(/ANSWERED/)).toBeInTheDocument();
    expect(screen.getByText(/Assistant local hors ligne sur données synthétiques/)).toBeInTheDocument();

    fireEvent.change(screen.getByRole('combobox', { name: /Identité de développement/ }), { target: { value: 'dev-admin' } });
    expect(await screen.findByText(/Purge désactivée tant qu/)).toBeInTheDocument();
    expect(screen.queryByText(/Assistant local hors ligne/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Simulation de purge (aucune écriture)' }));
    await waitFor(() => expect(fetch).toHaveBeenCalledWith(
      '/api/retention/purge', expect.objectContaining({ method: 'POST' }),
    ));
  });
});
