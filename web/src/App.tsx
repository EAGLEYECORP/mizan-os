import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { api, currentUser, DEV_USERS, setCurrentUser } from './api';
import { translate, type Locale } from './i18n';
import type {
  AssistantAnswer, AssistantCapabilities, Case, CaseEvent, Citation, Draft, Doc, Hit, Impact,
  PackVerification, Principal, Provider, RetentionPurgeReport, RetentionStatus,
  SourceDescriptor, Span, TemporalCandidate, Version, WorkflowResult,
} from './types';

const EMPTY_CLAIM = {
  id: 'SYN-CLAIM-001',
  text: 'La requête synthétique doit être déposée au greffe.',
  source_id: 'SYN-SRC-PROC-001',
  version_id: 'SYN-VER-PROC-V1',
  span_id: 'SPAN-SYN-DOC-001-0002',
  quote: 'La requête synthétique doit être déposée au greffe.',
  sha256: '',
  fact_date: '2025-06-01',
  domain: 'procedure',
};

function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'good' | 'warn' | 'bad' }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

function statusTone(status: string): 'good' | 'warn' | 'bad' | 'neutral' {
  if (/orientation/i.test(status)) return 'warn';
  if (/abstain|missing|fail|error|invalid/i.test(status)) return 'bad';
  if (/review|low_conf|pending|required|quarantine|candidate/i.test(status)) return 'warn';
  if (/approved|verified|valid|done|exported|applicable/i.test(status)) return 'good';
  return 'neutral';
}

function CitationPanel({ citation, t }: { citation: Citation; t: (key: string) => string }) {
  const stateLabel = citation.status === 'VERIFIED' ? t('verifiedState')
    : citation.status === 'ABSTAIN_ORIENTATION_NOT_AUTHORITY' ? t('abstainState')
    : citation.status.startsWith('ABSTAIN_') ? t('abstainState')
    : t('needsReviewState');
  const blocked = citation.status !== 'VERIFIED';
  return (
    <div className={`oc-box citation-panel ${blocked ? 'citation-blocked' : 'citation-verified'}`} aria-label={t('citations')} role="status">
      <div className="citation-head">
        <Badge tone={statusTone(citation.status)}>{citation.status}</Badge>
        <strong>{stateLabel}</strong>
      </div>
      <div className="meta">
        <span>{t('sourceSystem')}: {citation.source_system || '—'}</span>
        <span>{t('sourceClass')}: {citation.source_class || '—'}</span>
        <span>{t('verificationStatus')}: {citation.verification_status || '—'}</span>
        <span>{t('retrievalMethod')}: {citation.retrieval_method || '—'}</span>
        <span>{t('citationEligible')}: {citation.citation_eligible ? t('eligible') : t('notEligible')}</span>
      </div>
      <ul className="list compact">
        <li>{t('claim')}: {citation.claim_id} · {citation.reference}</li>
        <li>{t('versionId')}: {citation.version_id} · {t('spanId')}: {citation.span_id || '—'} · {citation.version_date || '—'}</li>
        <li>{t('hash')}: {citation.sha256_prefix || '—'}… · {citation.temporal_status}</li>
      </ul>
      {blocked && (
        <div className="callout-warn">
          <strong>{t('blockedExplanation')}</strong>
          <ul className="list compact">
            {citation.reasons.map((reason) => <li key={reason}><code>{reason}</code> — {t(`reason_${reason}`)}</li>)}
          </ul>
          {citation.status === 'ABSTAIN_ORIENTATION_NOT_AUTHORITY' && <p>{t('orientationWarning')}</p>}
        </div>
      )}
      {!blocked && <p className="oc-muted">{t('reason_STRUCTURAL_SUPPORT_ONLY')}</p>}
    </div>
  );
}

function RoleSimulation({ me, t }: { me: Principal; t: (key: string) => string }) {
  const roles = new Set(me.roles ?? []);
  const contentWrite = ['greffier', 'magistrat', 'juriste'].some((r) => roles.has(r));
  const canDecide = ['daj_reviewer', 'magistrat'].some((r) => roles.has(r)) && me.clearance !== 'standard';
  const canExport = contentWrite && me.clearance !== 'standard';
  const canCorpus = roles.has('daj_reviewer');
  const canAudit = roles.has('auditor');
  const capability = (label: string, ok: boolean) => (
    <span className="capability">{label}: <Badge tone={ok ? 'good' : 'bad'}>{ok ? t('yes') : t('no')}</Badge></span>
  );
  return (
    <div className="oc-box role-simulation" aria-label={t('roleSimulation')}>
      <strong>{t('roleSimulation')} — {me.id}</strong>
      <div className="meta">
        <span>rôles: {(me.roles ?? []).join(', ')}</span>
        <span>juridictions: {(me.jurisdictions ?? []).join(', ')}</span>
        <span>chambres: {(me.chambers ?? []).join(', ')}</span>
        <span>clearance: {me.clearance}</span>
        <span>sealed: {(me.sealed_grants ?? []).join(', ') || '—'}</span>
      </div>
      <div className="capabilities">
        {capability(t('canReview'), canDecide)}
        {capability(t('canExport'), canExport)}
        {capability(t('canCorpus'), canCorpus)}
        {capability(t('canAudit'), canAudit)}
      </div>
    </div>
  );
}

export default function App() {
  const [locale, setLocale] = useState<Locale>('fr');
  const t = useCallback((key: string) => translate(locale, key), [locale]);
  const [user, setUser] = useState(currentUser());
  const [me, setMe] = useState<Principal | null>(null);
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);
  const [cases, setCases] = useState<Case[]>([]);
  const [caseId, setCaseId] = useState('');
  const [docs, setDocs] = useState<Doc[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<Doc | null>(null);
  const [spans, setSpans] = useState<Span[]>([]);
  const [events, setEvents] = useState<CaseEvent[]>([]);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [tickets, setTickets] = useState<{ id: string; status: string; reason: string }[]>([]);
  const [sources, setSources] = useState<{ id: string; reference: string; title_fr: string; title_ar: string; domain: string }[]>([]);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [sourceId, setSourceId] = useState('');
  const [versions, setVersions] = useState<Version[]>([]);
  const [selectedVersion, setSelectedVersion] = useState<Version | null>(null);
  const [temporal, setTemporal] = useState<TemporalCandidate[]>([]);
  const [factDate, setFactDate] = useState('2026-03-10');
  const [query, setQuery] = useState('');
  const [orientationQuery, setOrientationQuery] = useState('1912');
  const [hits, setHits] = useState<Hit[]>([]);
  const [orientationHits, setOrientationHits] = useState<SourceDescriptor[]>([]);
  const [packReport, setPackReport] = useState<PackVerification[]>([]);
  const [result, setResult] = useState<WorkflowResult | null>(null);
  const [citation, setCitation] = useState<Citation | null>(null);
  const [exportText, setExportText] = useState('');
  const [audit, setAudit] = useState<{ valid: boolean; checked: number } | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');
  const [claim, setClaim] = useState({ ...EMPTY_CLAIM });
  const [reviewNote, setReviewNote] = useState('Validation humaine du dossier synthétique');
  const [editingEvent, setEditingEvent] = useState<string | null>(null);
  const [eventForm, setEventForm] = useState({ id: '', event_date: '2026-03-14', title: '' });
  const [newCase, setNewCase] = useState(false);
  const [caseForm, setCaseForm] = useState({ id: '', title_fr: '', title_ar: '', jurisdiction: 'Casablanca-Synthetic', chamber: 'civil', case_year: 2026, external_system: 'mahakim', external_case_id: '', case_type: 'civil', priority: 'normal', assigned_to: '' });
  const [assistantCaps, setAssistantCaps] = useState<AssistantCapabilities | null>(null);
  const [assistantQuestion, setAssistantQuestion] = useState('La requête synthétique doit être déposée au greffe');
  const [assistantDate, setAssistantDate] = useState('2025-06-01');
  const [assistantAnswer, setAssistantAnswer] = useState<AssistantAnswer | null>(null);
  const [retentionState, setRetentionState] = useState<RetentionStatus | null>(null);
  const [purgeReport, setPurgeReport] = useState<RetentionPurgeReport | null>(null);
  const [impact, setImpact] = useState<Impact | null>(null);
  const [widths, setWidths] = useState([32, 40, 28]);
  const [showOnboarding, setShowOnboarding] = useState(() => {
    try { return localStorage.getItem('mizan.onboarding.dismissed') !== '1'; } catch { return true; }
  });

  const searchRef = useRef<HTMLInputElement>(null);
  const paneRefs = [useRef<HTMLElement>(null), useRef<HTMLElement>(null), useRef<HTMLElement>(null)];
  const gridRef = useRef<HTMLDivElement>(null);
  const dragging = useRef<{ index: number; x: number; before: number; after: number } | null>(null);

  const run = async (label: string, fn: () => Promise<void>) => {
    setBusy(label);
    setError('');
    try {
      await fn();
    } catch (exc) {
      setError(`${t('error')}: ${exc instanceof Error ? exc.message : String(exc)}`);
    } finally {
      setBusy('');
    }
  };

  const loadCases = useCallback(async () => {
    const list = await api.cases();
    setCases(list);
    setCaseId((previous) => previous || list[0]?.id || '');
  }, []);

  const loadCaseData = useCallback(async (id: string) => {
    if (!id) return;
    const [documentList, eventList, draftList, ticketList] = await Promise.all([
      api.documents(id), api.events(id), api.drafts(id), api.tickets(id),
    ]);
    setDocs(documentList);
    setEvents(eventList);
    setDrafts(draftList);
    setTickets(ticketList);
    setSelectedDoc(documentList[0] ?? null);
  }, []);

  const loadSources = useCallback(async () => {
    const [list, providerList] = await Promise.all([api.sources(), api.providers()]);
    setSources(list);
    setProviders(providerList);
    setSourceId((previous) => previous || list[0]?.id || '');
  }, []);

  useEffect(() => {
    void run('init', async () => {
      setHealth(await api.health());
      const principal = await api.me();
      setMe(principal);
      const canQuery = ['greffier', 'magistrat', 'juriste', 'daj_reviewer'].some((r) => principal.roles.includes(r));
      const canRetention = ['admin_tech', 'auditor', 'daj_reviewer'].some((r) => principal.roles.includes(r));
      const canStats = ['greffier','magistrat','juriste','daj_reviewer','auditor','operator','admin_tech'].some((r) => principal.roles.includes(r));
      const [caps, retention, impactData] = await Promise.all([
        canQuery ? api.assistantCapabilities() : Promise.resolve(null),
        canRetention ? api.retentionStatus() : Promise.resolve(null),
        canStats ? api.impact().catch(() => null) : Promise.resolve(null),
      ]);
      setAssistantCaps(caps);
      setRetentionState(retention);
      setImpact(impactData);
      await Promise.all([loadCases(), loadSources()]);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  useEffect(() => { void run('case', () => loadCaseData(caseId)); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [caseId]);
  useEffect(() => {
    if (!selectedDoc) { setSpans([]); return; }
    void run('spans', async () => setSpans(await api.spans(selectedDoc.id)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedDoc]);
  useEffect(() => {
    if (!sourceId) { setVersions([]); return; }
    void run('versions', async () => {
      const list = await api.versions(sourceId);
      setVersions(list);
      setSelectedVersion(list[0] ?? null);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceId]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.ctrlKey && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        searchRef.current?.focus();
      }
      paneRefs.forEach((ref, index) => {
        if (event.ctrlKey && event.key === String(index + 1)) {
          event.preventDefault();
          ref.current?.focus();
        }
      });
    };
    const onMove = (event: PointerEvent) => {
      const drag = dragging.current;
      if (!drag || !gridRef.current) return;
      const delta = ((event.clientX - drag.x) / gridRef.current.clientWidth) * 100 * (locale === 'ar' ? -1 : 1);
      setWidths((previous) => {
        const next = [...previous];
        next[drag.index] = Math.min(70, Math.max(15, drag.before + delta));
        next[drag.index + 1] = Math.min(70, Math.max(15, drag.after - delta));
        return next;
      });
    };
    const onUp = () => { dragging.current = null; };
    window.addEventListener('keydown', onKey);
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    return () => {
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [locale]);

  const changeUser = (value: string) => {
    setCurrentUser(value);
    setUser(value);
  };

  const doSearch = async () => {
    await run('search', async () => {
      const lang = /[\u0600-\u06ff]/.test(query) ? 'ar' : 'fr';
      setHits(await api.search(query, lang, caseId || null));
    });
  };

  const doOrientationSearch = async () => {
    await run('orientation', async () => {
      const lang = /[\u0600-\u06ff]/.test(orientationQuery) ? 'ar' : 'auto';
      setOrientationHits(await api.orientationSearch(orientationQuery, lang));
    });
  };

  const doOrientationCitation = async (item: SourceDescriptor) => {
    await run('orientation-cite', async () => {
      const workflow = await api.createDraft(caseId, {
        id: `SYN-DRAFT-ORIENT-${Date.now().toString().slice(-8)}`,
        lang: locale,
        title: 'Test de citation d’orientation (doit être refusé)',
        claims: [{ ...EMPTY_CLAIM, source_id: item.source_id, version_id: item.version_id, span_id: '', quote: item.snippet.slice(0, 40), sha256: '' }],
      });
      setResult(workflow);
      setCitation(workflow.citations[0] ?? null);
      await loadCaseData(caseId);
    });
  };

  const doAssistantAsk = async () => {
    await run('assistant', async () => {
      const lang = /[\u0600-\u06ff]/.test(assistantQuestion) ? 'ar' : 'fr';
      const answer = await api.assistantAsk(assistantQuestion, lang, assistantDate);
      setAssistantAnswer(answer);
      if (answer.citations[0]) setCitation(answer.citations[0]);
    });
  };

  const doRetentionStatus = async () => {
    await run('retention', async () => setRetentionState(await api.retentionStatus()));
  };

  const doRetentionDryRun = async () => {
    await run('retention-dry-run', async () => {
      setPurgeReport(await api.retentionPurge(true));
      setRetentionState(await api.retentionStatus());
    });
  };

  const dismissOnboarding = () => {
    setShowOnboarding(false);
    try { localStorage.setItem('mizan.onboarding.dismissed', '1'); } catch { /* ignore */ }
  };
  const openOnboarding = () => {
    setShowOnboarding(true);
    try { localStorage.removeItem('mizan.onboarding.dismissed'); } catch { /* ignore */ }
  };

  const doVerifyPack = async (pack: string) => {
    await run('pack', async () => {
      const report = await api.verifyPack(pack);
      setPackReport((previous) => [report, ...previous.filter((item) => item.pack_id !== report.pack_id)]);
    });
  };

  const doImportPack = async () => {
    await run('pack-import', async () => {
      await api.importPack('curated_synthetic');
      await loadSources();
    });
  };

  const doTemporal = async () => {
    await run('temporal', async () => setTemporal(await api.temporal(factDate, sourceId, 'any')));
  };

  const doWorkflow = async (name: string) => {
    await run(name, async () => {
      const workflow = await api.workflow(caseId, name);
      setResult(workflow);
      if (workflow.citations[0]) setCitation(workflow.citations[0]);
    });
  };

  const doUpload = async (file: File) => {
    await run('upload', async () => {
      const uploaded = await api.upload(caseId, file, /[\u0600-\u06ff]/.test(file.name) ? 'ar' : 'fr');
      await loadCaseData(caseId);
      setSelectedDoc(docs.find((doc) => doc.id === uploaded.document.id) ?? uploaded.document);
    });
  };

  const doCreateCase = async () => {
    await run('create-case', async () => {
      await api.createCase(caseForm);
      setNewCase(false);
      await loadCases();
    });
  };

  const doSaveEvent = async () => {
    await run('event', async () => {
      if (editingEvent) {
        await api.updateEvent(editingEvent, { event_date: eventForm.event_date, title: eventForm.title });
      } else {
        await api.createEvent(caseId, {
          id: eventForm.id || `SYN-EVT-${Date.now().toString().slice(-8)}`,
          event_date: eventForm.event_date,
          precision: 'day',
          title: eventForm.title,
          description: 'Événement synthétique saisi dans l’atelier.',
          certainty: 'candidate',
          source_span_id: spans[0]?.id ?? null,
        });
      }
      setEditingEvent(null);
      setEventForm({ id: '', event_date: '2026-03-14', title: '' });
      await loadCaseData(caseId);
    });
  };

  const doCreateDraft = async () => {
    await run('draft', async () => {
      const workflow = await api.createDraft(caseId, {
        id: `SYN-DRAFT-${Date.now().toString().slice(-8)}`,
        lang: locale,
        title: locale === 'ar' ? 'مسودة تركيبية' : 'Note synthétique préparatoire',
        claims: [claim],
      });
      setResult(workflow);
      setCitation(workflow.citations[0] ?? null);
      await loadCaseData(caseId);
      if (workflow.citations[0]?.source_id) {
        setSourceId(workflow.citations[0].source_id);
      }
    });
  };

  const doSubmit = async (draftId: string) => {
    await run('review', async () => {
      const ticket = await api.submitReview(draftId);
      setResult({ workflow: 'review', case_id: caseId, status: ticket.status, items: [ticket as unknown as Record<string, unknown>], citations: [], warnings: [ticket.reason] });
      await loadCaseData(caseId);
    });
  };

  const doDecide = async (ticketId: string, decision: string) => {
    await run('decision', async () => {
      const outcome = await api.decide(ticketId, decision, reviewNote);
      setResult({ workflow: 'review', case_id: caseId, status: outcome.status, items: [], citations: [], warnings: [] });
      await loadCaseData(caseId);
    });
  };

  const doExport = async (draftId: string) => {
    await run('export', async () => {
      const exported = await api.export(draftId);
      setExportText(exported.content);
      setResult({ workflow: 'export', case_id: caseId, status: 'exported', items: [{ sha256: exported.sha256, approved_by: exported.approved_by }], citations: [], warnings: [] });
      await loadCaseData(caseId);
    });
  };

  const selectedDraft = useMemo(() => drafts.find((draft) => draft.status === 'approved' || draft.status === 'exported') ?? null, [drafts]);
  const activeCase = cases.find((item) => item.id === caseId) ?? null;

  return (
    <div className="app" dir={locale === 'ar' ? 'rtl' : 'ltr'} lang={locale}>
      <a className="skip" href="#workbench">{locale === 'ar' ? 'تخطَّ إلى مساحة العمل' : 'Aller à l’espace de travail'}</a>
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <span className="brand-seal" aria-hidden="true">م</span>
            <div>
              <strong>MIZAN OS</strong>
              <div className="brand-sub">{locale === 'ar' ? 'مساحة عمل قضائية تركيبة' : 'Atelier documentaire judiciaire'}</div>
            </div>
          </div>
          <span className="brand-context">{locale === 'ar' ? 'مصادر موثّقة، استشهاد قابل للتحقق، ومراجعة بشرية قبل أي تصدير.' : 'Provenance, citations vérifiables et validation humaine avant tout export.'}</span>
        </div>
        <div className="top-actions">
          <label className="field">
            <span>{t('devIdentity')}</span>
            <select value={user} onChange={(event) => changeUser(event.target.value)} aria-label={t('devIdentity')}>
              {DEV_USERS.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </label>
          <div className="segmented" aria-label="Language">
            <button type="button" aria-pressed={locale === 'fr'} onClick={() => setLocale('fr')}>FR</button>
            <button type="button" aria-pressed={locale === 'ar'} onClick={() => setLocale('ar')}>ع</button>
          </div>
        </div>
      </header>

      <div className="statusbar" aria-label="Status">
        <Badge tone="warn">SYNTHETIC / SYNTHÉTIQUE / تركيبية</Badge>
        <div className="statusbar-meta">
          <span className="status-label">{String(health?.status_label ?? t('loading'))}</span>
          {me && <span>{me.display_name} — {me.roles.join(', ')}</span>}
          {me?.roles.includes('admin_tech') && <span className="oc-muted">{t('adminNote')}</span>}
        </div>
        <div className="statusbar-actions">
          <button type="button" className="ghost-action" onClick={openOnboarding} aria-expanded={showOnboarding}>{t('onboardingShow')}</button>
          <button type="button" onClick={() => void run('audit', async () => setAudit(await api.auditVerify()))}>
            {t('audit')}: {audit ? (audit.valid ? `${t('valid')} (${audit.checked})` : t('invalid')) : '—'}
          </button>
        </div>
      </div>

      {showOnboarding && (
        <section className="onboarding" aria-label={t('onboardingTitle')}>
          <div className="onboarding-head">
            <div>
              <p className="pane-kicker">{locale === 'ar' ? 'دليل البدء' : 'Guide de prise en main'}</p>
              <h2>{t('onboardingTitle')}</h2>
              <p className="onboarding-lead">{t('onboardingLead')}</p>
            </div>
            <button type="button" className="primary-action" onClick={dismissOnboarding}>{t('onboardingDismiss')}</button>
          </div>
          <ol className="onboarding-steps">
            {[
              ['onboardingStep1Title', 'onboardingStep1'],
              ['onboardingStep2Title', 'onboardingStep2'],
              ['onboardingStep3Title', 'onboardingStep3'],
              ['onboardingStep4Title', 'onboardingStep4'],
              ['onboardingStep5Title', 'onboardingStep5'],
            ].map(([titleKey, bodyKey]) => (
              <li key={titleKey} className="onboarding-step">
                <h3>{t(titleKey)}</h3>
                <p>{t(bodyKey)}</p>
              </li>
            ))}
          </ol>
          <div className="onboarding-foot">
            <span className="oc-muted">SYNTHETIC / SYNTHÉTIQUE / تركيبية — {locale === 'ar' ? 'يمكنك إعادة فتح هذا الدليل من شريط الحالة.' : 'Vous pouvez rouvrir ce guide depuis la barre de statut.'}</span>
            <button type="button" className="ghost-action" onClick={dismissOnboarding}>{t('onboardingHide')}</button>
          </div>
        </section>
      )}

      {impact && impact.backlog && (
        <section className="impact-bar" aria-label={t('impactTitle')}>
          <div className="impact-head">
            <div>
              <p className="pane-kicker">{locale === 'ar' ? 'قدرة المعالجة' : 'Capacité de traitement'}</p>
              <strong>{t('impactTitle')}</strong>
              <span className="oc-muted"> — {t('impactNote')}</span>
            </div>
            <button type="button" className="ghost-action" onClick={() => void run('impact', async () => setImpact(await api.impact()))}>{t('refresh')}</button>
          </div>
          <div className="impact-grid">
            {[
              [t('kpiOpenCases'), impact.backlog.cases_open, impact.backlog.cases_total],
              [t('kpiDocsIndexed'), impact.backlog.documents_indexed, impact.backlog.documents_total],
              [t('kpiPendingOcr'), impact.backlog.documents_pending_ocr, null],
              [t('kpiPendingReview'), impact.backlog.drafts_pending_review, null],
              [t('kpiApproved'), impact.backlog.drafts_approved_or_exported, impact.backlog.drafts_total],
              [t('kpiReviewsOpen'), impact.backlog.reviews_open, null],
            ].map(([label, value, total]) => (
              <div className="kpi" key={String(label)}>
                <span className="kpi-value">{String(value ?? 0)}{total != null ? <small>/{String(total)}</small> : null}</span>
                <span className="kpi-label">{String(label)}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {me && <RoleSimulation me={me} t={t} />}
      {error && <div className="error" role="alert">{error}</div>}
      {busy && <div className="busy" role="status">{t('loading')}: {busy}</div>}

      <div className="toolbar">
        <label className="field">
          <span>{t('case')}</span>
          <select value={caseId} onChange={(event) => setCaseId(event.target.value)} aria-label={t('case')}>
            {cases.length === 0 && <option value="">{t('empty')}</option>}
            {cases.map((item) => <option key={item.id} value={item.id}>{locale === 'ar' ? item.title_ar : item.title_fr} — {item.id}</option>)}
          </select>
        </label>
        <div className="toolbar-group">
          <button type="button" onClick={() => setNewCase((value) => !value)}>{t('newCase')}</button>
        </div>
        <label className="search-box">
          <input ref={searchRef} value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') void doSearch(); }} placeholder={t('searchPlaceholder')} aria-label={t('search')} />
          <button type="button" onClick={() => void doSearch()}>{t('search')}</button>
        </label>
        <button type="button" className="primary-action" onClick={() => void run('jobs', async () => { const summary = await api.runJobs(); setResult({ workflow: 'ocr', case_id: caseId, status: summary.processed ? 'done' : 'empty', items: summary.results as unknown as Record<string, unknown>[], citations: [], warnings: [] }); })}>
          {t('runOcr')}
        </button>
      </div>

      {newCase && (
        <div className="inline-form oc-box">
          <strong>{t('newCase')}</strong>
          <input aria-label="ID" placeholder="SYN-CASE-005" value={caseForm.id} onChange={(e) => setCaseForm({ ...caseForm, id: e.target.value })} />
          <input aria-label={t('title')} placeholder={t('title')} value={caseForm.title_fr} onChange={(e) => setCaseForm({ ...caseForm, title_fr: e.target.value, title_ar: e.target.value })} />
          <input aria-label={t('jurisdiction')} value={caseForm.jurisdiction} onChange={(e) => setCaseForm({ ...caseForm, jurisdiction: e.target.value })} />
          <input aria-label={t('externalCaseId')} placeholder={t('externalCaseId')} value={caseForm.external_case_id} onChange={(e) => setCaseForm({ ...caseForm, external_case_id: e.target.value })} />
          <select aria-label={t('caseType')} value={caseForm.case_type} onChange={(e) => setCaseForm({ ...caseForm, case_type: e.target.value })}>
            <option value="civil">{t('typeCivil')}</option>
            <option value="commercial">{t('typeCommercial')}</option>
            <option value="administrative">{t('typeAdministrative')}</option>
            <option value="penal">{t('typePenal')}</option>
            <option value="social">{t('typeSocial')}</option>
          </select>
          <select aria-label={t('priority')} value={caseForm.priority} onChange={(e) => setCaseForm({ ...caseForm, priority: e.target.value })}>
            <option value="normal">{t('priorityNormal')}</option>
            <option value="high">{t('priorityHigh')}</option>
            <option value="urgent">{t('priorityUrgent')}</option>
          </select>
          <button type="button" className="primary-action" onClick={() => void doCreateCase()}>{t('create')}</button>
          <button type="button" onClick={() => setNewCase(false)}>{t('cancel')}</button>
          <p className="oc-muted" style={{width:'100%', margin:0}}>{t('externalCaseHint')}</p>
        </div>
      )}

      <main id="workbench" className="grid" ref={gridRef} style={{ gridTemplateColumns: `${widths[0]}% 6px ${widths[1]}% 6px ${widths[2]}%` }}>
        <section ref={paneRefs[0]} tabIndex={0} aria-label={t('documents')} className="pane">
          <h2>{t('documents')}</h2>
          {!activeCase ? <p className="oc-muted">{t('empty')}</p> : (
            <>
              <p className="oc-muted">{locale === 'ar' ? activeCase.title_ar : activeCase.title_fr} · {activeCase.jurisdiction} · {activeCase.sensitivity}</p>
              {(activeCase.external_case_id || activeCase.case_type) && (
                <div className="meta" style={{marginBottom:'.6rem'}}>
                  {activeCase.external_case_id && <span><Badge tone="neutral">{activeCase.external_system || 'ID'}</Badge> {activeCase.external_case_id}</span>}
                  {activeCase.case_type && <span><Badge tone="neutral">{activeCase.case_type}</Badge></span>}
                  {activeCase.priority && <span><Badge tone={activeCase.priority === 'urgent' ? 'bad' : activeCase.priority === 'high' ? 'warn' : 'neutral'}>{activeCase.priority}</Badge></span>}
                </div>
              )}
              <ul className="list">
                {docs.length === 0 && <li>{t('empty')}</li>}
                {docs.map((doc) => (
                  <li key={doc.id}>
                    <button type="button" className={selectedDoc?.id === doc.id ? 'selected row-button' : 'row-button'} onClick={() => setSelectedDoc(doc)}>
                      <span>{doc.original_name}</span>
                      <Badge tone={statusTone(doc.status)}>{doc.status}</Badge>
                    </button>
                    <div className="meta">
                      <span>{t('hash')}: {doc.sha256.slice(0, 16)}…</span>
                      <span>{t('confidence')}: {doc.ocr_confidence ?? '—'}</span>
                      <span>{t('provenance')}: {String(doc.provenance.origin ?? '')}</span>
                      {doc.error && <span className="badge badge-bad">{doc.error}</span>}
                    </div>
                  </li>
                ))}
              </ul>
              <label className="upload">
                <span>{t('upload')}</span>
                <input type="file" aria-label={t('upload')} onChange={(event) => { const file = event.target.files?.[0]; if (file) void doUpload(file); }} />
              </label>
              {selectedDoc && (
                <div className="oc-box">
                  <strong>{t('pages')}: {selectedDoc.page_count}</strong>
                  <ul className="list compact">
                    {spans.length === 0 && <li>{t('empty')}</li>}
                    {spans.map((span) => (
                      <li key={span.id}>
                        <button type="button" className="row-button" onClick={() => setClaim({ ...claim, span_id: span.id, quote: span.text, sha256: span.text_sha256 })}>
                          p.{span.page_no} [{span.x0},{span.y0},{span.x1},{span.y1}] — {span.text.slice(0, 80)}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </section>

        <div className="handle" role="separator" aria-orientation="vertical" onPointerDown={(event) => { dragging.current = { index: 0, x: event.clientX, before: widths[0], after: widths[1] }; }} />

        <section ref={paneRefs[1]} tabIndex={0} aria-label={t('chronology')} className="pane">
          <h2>{t('chronology')}</h2>
          <div className="button-row">
            {['inventory', 'chronology', 'contradictions', 'checklist'].map((name) => (
              <button key={name} type="button" onClick={() => void doWorkflow(name)} disabled={!caseId}>{t('workflow')}: {name}</button>
            ))}
          </div>
          <h3>{t('events')}</h3>
          <ul className="list">
            {events.length === 0 && <li>{t('empty')}</li>}
            {events.map((event) => (
              <li key={event.id}>
                <button type="button" className="row-button" onClick={() => { setEditingEvent(event.id); setEventForm({ id: event.id, event_date: event.event_date, title: event.title }); }}>
                  <strong>{event.event_date}</strong> — {event.title} <Badge tone={statusTone(event.certainty)}>{event.certainty}</Badge>
                </button>
                {event.source_span_id && <div className="meta">{event.source_span_id}</div>}
              </li>
            ))}
          </ul>
          <div className="inline-form oc-box">
            <input aria-label="ID" value={eventForm.id} placeholder="SYN-EVT-…" onChange={(e) => setEventForm({ ...eventForm, id: e.target.value })} disabled={Boolean(editingEvent)} />
            <input aria-label={t('date')} type="date" value={eventForm.event_date} onChange={(e) => setEventForm({ ...eventForm, event_date: e.target.value })} />
            <input aria-label={t('title')} value={eventForm.title} placeholder={t('title')} onChange={(e) => setEventForm({ ...eventForm, title: e.target.value })} />
            <button type="button" onClick={() => void doSaveEvent()} disabled={!eventForm.title}>{editingEvent ? t('save') : t('addEvent')}</button>
            {editingEvent && <button type="button" onClick={() => setEditingEvent(null)}>{t('cancel')}</button>}
          </div>

          <h3>{t('draft')}</h3>
          <div className="inline-form oc-box">
            <input aria-label={t('sourceId')} value={claim.source_id} onChange={(e) => setClaim({ ...claim, source_id: e.target.value })} />
            <input aria-label={t('versionId')} value={claim.version_id} onChange={(e) => setClaim({ ...claim, version_id: e.target.value })} />
            <input aria-label={t('spanId')} value={claim.span_id} onChange={(e) => setClaim({ ...claim, span_id: e.target.value })} />
            <input aria-label={t('quote')} value={claim.quote} onChange={(e) => setClaim({ ...claim, quote: e.target.value })} />
            <input aria-label={t('factDate')} type="date" value={claim.fact_date} onChange={(e) => setClaim({ ...claim, fact_date: e.target.value })} />
            <button type="button" onClick={() => void doCreateDraft()} disabled={!caseId}>{t('createDraft')}</button>
          </div>
          {result && (
            <div className="oc-box result" role="status">
              <strong>{result.workflow} — {result.status}</strong>
              <ul className="list compact">
                {result.citations.map((item) => (
                  <li key={item.claim_id}>
                    <button type="button" className="row-button" onClick={() => { setCitation(item); if (item.source_id) setSourceId(item.source_id); }}>
                      {item.claim_id}: <Badge tone={statusTone(item.status)}>{item.status}</Badge> {item.reference}
                    </button>
                  </li>
                ))}
                {result.warnings.map((warning, index) => <li key={index} className="oc-muted">{warning}</li>)}
              </ul>
            </div>
          )}
          <ul className="list">
            {drafts.length === 0 && <li>{t('empty')}</li>}
            {drafts.map((draft) => (
              <li key={draft.id}>
                <div><strong>{draft.title}</strong> <Badge tone={statusTone(draft.status)}>{draft.status}</Badge></div>
                <div className="button-row">
                  {draft.status === 'draft' && <button type="button" onClick={() => void doSubmit(draft.id)}>{t('submitReview')}</button>}
                  {draft.status === 'approved' && <button type="button" onClick={() => void doExport(draft.id)}>{t('export')}</button>}
                </div>
              </li>
            ))}
          </ul>
          {tickets.filter((ticket) => ticket.status === 'open').map((ticket) => (
            <div className="oc-box" key={ticket.id}>
              <strong>{ticket.id}</strong> — {ticket.reason}
              <input aria-label={t('reviewNote')} value={reviewNote} onChange={(e) => setReviewNote(e.target.value)} />
              <div className="button-row">
                <button type="button" onClick={() => void doDecide(ticket.id, 'approve')}>{t('approveReview')}</button>
                <button type="button" onClick={() => void doDecide(ticket.id, 'reject')}>{t('rejectReview')}</button>
              </div>
            </div>
          ))}
          {assistantCaps && (
            <div className="oc-box assistant-box" aria-label={t('assistant')}>
              <strong><Badge tone="neutral">{t('assistant')}</Badge></strong>
              <p className="oc-muted">{t('assistantHelp')}</p>
              <p className="meta">{t('assistantCaps')} · {assistantCaps.provider}</p>
              <div className="inline-form">
                <input aria-label={t('assistantQuestion')} value={assistantQuestion} onChange={(e) => setAssistantQuestion(e.target.value)} />
                <input aria-label={t('factDate')} type="date" value={assistantDate} onChange={(e) => setAssistantDate(e.target.value)} />
                <button type="button" onClick={() => void doAssistantAsk()} disabled={!assistantQuestion.trim()}>{t('assistantAsk')}</button>
              </div>
              {assistantAnswer && (
                <div className="result" role="status">
                  <div className="citation-head">
                    <Badge tone={statusTone(assistantAnswer.status)}>{assistantAnswer.status}</Badge>
                    <strong>{assistantAnswer.status === 'ANSWERED' ? t('verifiedState') : t('assistantNoAnswer')}</strong>
                  </div>
                  {assistantAnswer.answer && <pre className="export" dir={assistantAnswer.lang === 'ar' ? 'rtl' : 'ltr'}>{assistantAnswer.answer}</pre>}
                  <ul className="list compact">
                    {assistantAnswer.reasons.map((reason) => <li key={reason}><code>{reason}</code> — {t(`reason_${reason}`)}</li>)}
                    {assistantAnswer.citations.map((c) => (
                      <li key={c.claim_id}>
                        <button type="button" className="row-button" onClick={() => { setCitation(c); if (c.source_id) setSourceId(c.source_id); }}>
                          <Badge tone={statusTone(c.status)}>{c.status}</Badge> {c.reference}
                        </button>
                      </li>
                    ))}
                  </ul>
                  <p className="oc-muted">{assistantAnswer.disclaimer}</p>
                </div>
              )}
            </div>
          )}
          {selectedDraft && <p className="oc-muted">{t('approved')}: {selectedDraft.approved_by || '—'}</p>}
          {exportText && (
            <div className="oc-box">
              <strong>{t('exportPackage')}</strong>
              <pre className="export" aria-label={t('export')}>{exportText}</pre>
            </div>
          )}
        </section>

        <div className="handle" role="separator" aria-orientation="vertical" onPointerDown={(event) => { dragging.current = { index: 1, x: event.clientX, before: widths[1], after: widths[2] }; }} />

        <section ref={paneRefs[2]} tabIndex={0} aria-label={t('sources')} className="pane">
          <h2>{t('sources')}</h2>
          <h3>{t('search')}</h3>
          <ul className="list">
            {hits.length === 0 && <li>{t('noResult')}</li>}
            {hits.map((hit) => (
              <li key={`${hit.id}-${hit.kind}`}>
                <button type="button" className="row-button" onClick={() => {
                  if (hit.source_id) setSourceId(hit.source_id);
                  if (hit.case_id) { setCaseId(hit.case_id); const doc = docs.find((item) => item.id === hit.span_id); if (doc) setSelectedDoc(doc); }
                }}>
                  <Badge tone={statusTone(hit.source_class)}>{hit.source_class}</Badge>{' '}
                  <Badge tone="neutral">{hit.match_type === 'exact_reference' ? t('exact') : t('fulltext')}</Badge>{' '}
                  {hit.title} — {hit.reference || hit.id}
                </button>
                <div className="meta">
                  <span>{hit.source_system} · {hit.verification_status} · {t('citationEligible')}: {hit.citation_eligible ? t('eligible') : t('notEligible')}</span>
                  <span>{hit.snippet}</span>
                </div>
              </li>
            ))}
          </ul>

          <div className="oc-box orientation-box">
            <strong><Badge tone="warn">{t('orientation')}</Badge> — {t('orientationSearch')}</strong>
            <p className="oc-muted">{t('orientationWarning')}</p>
            <div className="inline-form">
              <input aria-label={t('orientationSearch')} value={orientationQuery} onChange={(e) => setOrientationQuery(e.target.value)} />
              <button type="button" aria-label={`${t('orientationSearch')} — ${t('search')}`} onClick={() => void doOrientationSearch()}>{t('search')}</button>
            </div>
            <ul className="list compact">
              {orientationHits.map((item) => (
                <li key={`${item.source_id}-${item.version_id}`}>
                  <div><strong>{item.reference}</strong> — {item.title}</div>
                  <div className="meta"><span>{item.retrieval_method} · {item.verification_status}</span></div>
                  <button type="button" className="row-button" onClick={() => void doOrientationCitation(item)}>
                    {t('orientationTest')} → {t('abstainState')}
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <div className="oc-box">
            <strong>{t('packs')}</strong>
            <div className="button-row">
              <button type="button" onClick={() => void doVerifyPack('orientation_synthetic')}>{t('verifyOrientationPack')}</button>
              <button type="button" onClick={() => void doVerifyPack('curated_synthetic')}>{t('verifyCuratedPack')}</button>
              <button type="button" onClick={() => void doImportPack()}>{t('importCuratedPack')}</button>
            </div>
            {packReport.map((pack) => (
              <div className="meta" key={pack.pack_id}>
                <Badge tone={pack.citation_eligible ? 'good' : 'warn'}>{pack.source_class}</Badge>
                <span>{pack.pack_id} · {pack.files_verified} · {pack.manifest_sha256.slice(0, 16)}… · {pack.disclaimer}</span>
              </div>
            ))}
            {providers.map((provider) => (
              <div className="meta" key={provider.source_class}>
                <Badge tone={provider.authoritative ? 'good' : 'warn'}>{provider.source_class}</Badge>
                <span>{provider.note}</span>
              </div>
            ))}
          </div>

          <h3>{t('sourceViewer')}</h3>
          <label className="field"><span>{t('sources')}</span>
            <select value={sourceId} onChange={(event) => setSourceId(event.target.value)} aria-label={t('sources')}>
              {sources.length === 0 && <option value="">{t('empty')}</option>}
              {sources.map((source) => <option key={source.id} value={source.id}>{locale === 'ar' ? source.title_ar : source.title_fr} — {source.reference}</option>)}
            </select>
          </label>
          <div className="inline-form">
            <input aria-label={t('factDate')} type="date" value={factDate} onChange={(e) => setFactDate(e.target.value)} />
            <button type="button" onClick={() => void doTemporal()} disabled={!sourceId}>{t('temporal')}</button>
          </div>
          <ul className="list compact">
            {temporal.length === 0 && <li>{t('empty')}</li>}
            {temporal.map((candidate) => (
              <li key={candidate.version_id}>
                <button type="button" className="row-button" onClick={() => setSelectedVersion(versions.find((item) => item.id === candidate.version_id) ?? selectedVersion)}>
                  <Badge tone={statusTone(candidate.status)}>{candidate.status}</Badge> {candidate.version_label} — {candidate.effective_from || '…'}
                </button>
                <div className="meta">{candidate.uncertainty.join(', ') || '—'}</div>
              </li>
            ))}
          </ul>
          <h3>{t('versionsTitle')}</h3>
          <div className="button-row">
            {versions.map((version) => (
              <button key={version.id} type="button" aria-pressed={selectedVersion?.id === version.id} onClick={() => setSelectedVersion(version)}>{version.version_label} ({version.lang})</button>
            ))}
          </div>
          {selectedVersion ? (
            <blockquote className="source-body" dir={selectedVersion.lang === 'ar' ? 'rtl' : 'ltr'}>
              {selectedVersion.body}
              <footer>{selectedVersion.id} · {selectedVersion.effective_from} → {selectedVersion.effective_to || '…'} · {selectedVersion.repealed_on || '—'}</footer>
            </blockquote>
          ) : <p className="oc-muted">{t('noVersion')}</p>}
          {retentionState && (
            <div className="oc-box" aria-label={t('retention')}>
              <strong>{t('retention')}</strong>
              <div className="meta">
                <Badge tone={retentionState.enabled ? 'good' : 'warn'}>{retentionState.enabled ? t('yes') : t('no')}</Badge>
                <span>{t('retentionDisabled')}</span>
              </div>
              <div className="button-row">
                <button type="button" onClick={() => void doRetentionStatus()}>{t('retentionStatus')}</button>
                <button type="button" onClick={() => void doRetentionDryRun()}>{t('retentionDryRun')}</button>
              </div>
              <p className="meta">{JSON.stringify(retentionState.candidates)}</p>
              {purgeReport && <p className="meta">{JSON.stringify({ dry_run: purgeReport.dry_run, deleted: purgeReport.deleted, audit_chain_valid: purgeReport.audit_chain_valid, warnings: purgeReport.warnings })}</p>}
            </div>
          )}
          {citation && <CitationPanel citation={citation} t={t} />}
        </section>
      </main>

      <footer className="app-footer">
        <div>
          <div className="footer-brand">MIZAN OS</div>
          <p className="footer-note">{t('footer')}</p>
        </div>
        <div className="footer-meta">
          <span>v0.2.0-scaffold</span>
          <span>{String(health?.database ?? '—')}</span>
          <span>{String(health?.identity_mode ?? '—')}</span>
          <span>{String(health?.dataset ?? 'synthetic-only')}</span>
        </div>
        <div className="footer-disclaimer">
          <div>SYNTHETIC / SYNTHÉTIQUE / تركيبية</div>
          <div>{locale === 'ar' ? 'لا قرار آلي · مراجعة بشرية إلزامية' : 'Aucune décision automatique · Revue humaine obligatoire'}</div>
        </div>
      </footer>
    </div>
  );
}
