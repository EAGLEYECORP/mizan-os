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
    id: 'SYN-CASE-001', title_fr: 'Dossier synthétique', title_ar: 'ملف تركيبي',
    jurisdiction: 'Casablanca-Synthetic', chamber: 'civil', sealed: 0, sensitivity: 'synthetic', description: '',
  }],
  '/api/sources/providers': [
    { source_system: 'LEGIMAROC_SYNTHETIC_ORIENTATION', source_class: 'ORIENTATION', authoritative: false, citation_eligible: false, note: 'Discovery only' },
    { source_system: 'SYNTHETIC_CURATED_CORPUS', source_class: 'VERIFIED_OFFICIAL', authoritative: true, citation_eligible: true, note: 'Curated pack' },
  ],
  '/api/sources': [{
    id: 'SYN-SRC-PROC-001', reference: 'MIZAN-SYN-PROC-001', domain: 'procedure',
    title_fr: 'Règle synthétique', title_ar: 'قاعدة تركيبية',
  }],
  '/api/cases/SYN-CASE-001/documents': [],
  '/api/cases/SYN-CASE-001/events': [],
  '/api/cases/SYN-CASE-001/drafts': [],
  '/api/cases/SYN-CASE-001/review-tickets': [],
  '/api/sources/SYN-SRC-PROC-001/versions': [],
  '/api/packs/verify': {
    pack_id: 'curated_synthetic', source_system: 'SYNTHETIC_CURATED_CORPUS', source_class: 'VERIFIED_OFFICIAL',
    synthetic: true, manifest_sha256: 'a'.repeat(64), files_verified: 4, citation_eligible: true, disclaimer: 'synthetic only',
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
    if (url === '/api/orientation/search') {
      return jsonResponse([{
        source_id: 'SYN-SRC-ORIENT-001', version_id: 'SYN-VER-ORIENT-001', reference: 'MIZAN-SYN-ORIENT-001',
        title: 'Orientation synthétique', snippet: 'extrait d’orientation', source_system: 'LEGIMAROC_SYNTHETIC_ORIENTATION',
        source_class: 'ORIENTATION', version_date: '2026-01-01', retrieval_method: 'orientation_lookup',
        verification_status: 'UNVERIFIED_ORIENTATION', citation_eligible: false,
      }]);
    }
    if (url === '/api/cases/SYN-CASE-001/drafts' && method === 'POST') {
      return jsonResponse({
        workflow: 'draft', case_id: 'SYN-CASE-001', status: 'ABSTAIN_ORIENTATION_NOT_AUTHORITY', items: [], warnings: [],
        citations: [{
          claim_id: 'SYN-CLAIM-001', status: 'ABSTAIN_ORIENTATION_NOT_AUTHORITY',
          reasons: ['ORIENTATION_RESULT_NOT_LEGAL_AUTHORITY'], source_id: 'SYN-SRC-ORIENT-001',
          version_id: 'SYN-VER-ORIENT-001', span_id: '', reference: 'MIZAN-SYN-ORIENT-001',
          page_no: null, sha256_prefix: '', quote_in_span: false, temporal_status: 'not_applicable',
          source_system: 'LEGIMAROC_SYNTHETIC_ORIENTATION', source_class: 'ORIENTATION',
          version_date: '2026-01-01', retrieval_method: 'orientation_lookup',
          verification_status: 'UNVERIFIED_ORIENTATION', citation_eligible: false,
        }],
      });
    }
    return jsonResponse(fixtures[url] ?? []);
  }));
});

describe('source model visual states', () => {
  it('shows orientation results and explains blocked citations without authority', async () => {
    render(<App />);
    expect(await screen.findByText(/Simulation de rôle/)).toBeInTheDocument();
    expect(screen.getByText(/ORIENTATION — non autorité/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Recherche d’orientation (découverte) — Rechercher' }));
    expect(await screen.findByText('MIZAN-SYN-ORIENT-001')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Tester une citation d’orientation/ }));

    expect((await screen.findAllByText('ABSTAIN_ORIENTATION_NOT_AUTHORITY')).length).toBeGreaterThan(0);
    expect(screen.getByText(/Pourquoi cette citation est bloquée/)).toBeInTheDocument();
    expect(screen.getByText(/ORIENTATION_RESULT_NOT_LEGAL_AUTHORITY/)).toBeInTheDocument();
    expect(screen.getAllByText(/Jamais citables comme autorité juridique/).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole('button', { name: 'Vérifier pack curaté' }));
    await waitFor(() => expect(screen.getByText(/VERIFIED_OFFICIAL/)).toBeInTheDocument());
  });
});
