# MIZAN OS — Plan de mise en œuvre souveraine présenté aux autorités

**Document de travail — proposition technique, non homologuée.**
Date de l'état des lieux : 2026-12-24 · Version : `v0.2.0-scaffold` ·
Référence : `MIZAN_OS_Dossier_Conception.pdf` (décembre 2026), §10 « Jalons et recette » et §11 « Livrables et responsabilités ».

> **Avertissement préalable.** Le paquet livré est un **socle technique exécutable sur données synthétiques**, clairement étiqueté `SYNTHETIC / SYNTHÉTIQUE / تركيبية`. Il ne contient ni texte de loi marocain réel, ni dossier judiciaire réel, ni identité institutionnelle, ni secret de production, ni appel réseau externe à l'exécution. **Aucune affirmation de conformité, de certification, d'homologation ou de préparation au déploiement national n'est faite.** Les gains de 2 à 3 h/jour sont une hypothèse à mesurer, pas une promesse. Le jalon de 90 jours mentionné dans le dossier est une **cible de préproduction conditionnelle**, pas une garantie nationale.

---

## 1. Synthèse exécutive

| Question | Réponse factuelle |
|---|---|
| Qu'est-ce qui est livré ? | Une application de travail documentaire FR/AR à RTL natif (3 volets), une API FastAPI typée, des migrations SQLite/PostgreSQL, un modèle de sources publiques séparant `ORIENTATION` et `VERIFIED_OFFICIAL` avec packs hors ligne vérifiés par manifeste/empreintes, des workflows déterministes et un vérificateur indépendant des citations, une autorisation RBAC+ABAC refus-par-défaut, un journal d'audit chaîné, des scripts d'exploitation et un environnement de démonstration entièrement synthétique. **Techniquement terminé** au sens des 8 sections de `docs/TECHNICAL_DONE.md`. |
| Qu'est-ce qui est mesuré ? | 50 tests Python (dont 2 tests E2E sur socket HTTP réel et la suite des cas limites), 5 tests frontend, build de production, 50 000 dossiers synthétiques / 200 requêtes (p50 103,858 ms · p95 113,532 ms · p99 116,570 ms · 0 échec), sauvegarde/restauration SQLite avec sommes de contrôle, reproduction du pilote G1 (8 tests OK, 14/14 questions, 5 sources vérifiées). Détails : `docs/evidence/TEST_REPORT.md` et `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`. |
| Où s'arrête le livrable ? | À la frontière du transfert. **16 blocages (B-01…B-16)** exigent des textes, des signatures, une infrastructure ou des autorisations externes ; aucun n'est contourné ni déguisé en « terminé ». Registre : `docs/BLOCKED.md`. |
| Que demande-t-on au gouvernement ? | **8 décisions** (§8) : corpus normatif autorisé, identité institutionnelle, contrats d'interface, environnement DSI souverain, juridiction/contentieux pilote, saisines CNDP/SSI/DAJ/CSPJ, politique de conservation et seuils de service, sort du dépôt v0.2.0. |
| Quel est l'ordre des jalons ? | G1 (réproduit) → G2 (réussi sur synthétique) → **G3 pilote métier supervisé** → **G4 autorisations externes et homologation** → **G5 déploiement par vagues**. Aucune phase ne précède son jalon. |

**Principe directeur :** le produit *assiste* la recherche documentaire et la préparation des dossiers ; il ne rend pas de décision, ne prédit pas de jugement et ne note pas les magistrats. Toute affirmation juridique doit être rattachée à un passage source vérifié, avec version et empreinte ; en cas de doute, le système s'abstient (`ABSTAIN_MISSING_SOURCE`) ou demande une revue humaine (`REVIEW_REQUIRED`). L'export exige une validation humaine explicite et une séparation des responsabilités.

---

## 2. Périmètre conventionnel et garde-fous non négociables

1. **Périmètre initial** : un ou deux contentieux choisis avec les professionnels, un corpus normatif autorisé, des dossiers synthétiques puis des dossiers réels autorisés ; l'édition « entreprise » reste séparée de l'environnement judiciaire.
2. **Séparation des données** : corpus normatif public (`legal_sources`, `legal_versions`) distinct des dossiers nominatifs cloisonnés par juridiction, chambre, dossier et scellé ; vérification des droits *avant* recherche, lecture, génération et export.
3. **Souveraineté** : aucun appel réseau externe à l'exécution en mode souverain ; OCR et modèle linguistique exécutés localement, avec licences et versions documentées ; le garde-fou applicatif (`MIZAN_SOVEREIGN=1`) sera complété par un pare-feu système (B-13).
4. **Traçabilité** : original conservé, empreinte SHA-256, provenance, version, pages, coordonnées du passage, langue et confiance OCR ; journal append-only chaîné en UTC avec ancrage indépendant et vérification (`scripts/verify_audit.py`).
5. **Contenu non fiable** : les pièces et textes du corpus sont traités comme des données, jamais comme des instructions ; pas de complétion des mots illisibles (`OCR_LOW_CONF`), pas d'invention de référence, pas de choix arbitraire entre versions AR/FR.
6. **Validation humaine** : les règles procédurales sont versionnées et explicables ; les juridistes valident le corpus et les règles ; les utilisateurs habilités valident les actes.

---

## 3. État livré et preuves reproductibles

| Jalon | État | Preuve |
|---|---|---|
| **G1 — Inventaire et référence** | **PASS** (référence reproduite) | `docs/evidence/G1_BASELINE.md` : 8 tests OK, 14/14 questions, 5 sources vérifiées, `READY: extraction can run`, 14 documents. Le dépôt v0.2.0 n'a pas été fourni → `migration_from_v0_2_0 = PENDING` (B-06) ; le pilote `../moroccan-justice-assistant/` est intact. |
| **G2 — Pilote technique (synthétique)** | **PASS (synthétique uniquement)** | `docs/evidence/G2_TECHNICAL_PILOT.md`, `TEST_REPORT.md`, `TECHNICAL_DONE_EVIDENCE.md`, `benchmark.json` : 50 tests Python, 5 tests frontend, build OK, 50 000 dossiers / 0 échec, audit `valid=True`, sauvegarde/restauration OK, OpenAPI 33 chemins / 37 opérations. |
| **G3 — Pilote métier supervisé** | **NON COMMENCÉ / BLOQUÉ** | Charte de cadrage vierge : `docs/evidence/G3_PILOT_CHARTER.md` (conditions d'entrée E1–E8, protocole, mesures, arrêt) ; modèle de saisie vierge : `docs/evidence/G3_METIER_PILOT_TEMPLATE.md`. |
| **G4 — Autorisations externes** | **NON OBTENU / BLOQUÉ** | Modèle vierge : `docs/evidence/G4_EXTERNAL_APPROVALS_TEMPLATE.md`. |
| **G5 — Déploiement par vagues** | **NON COMMENCÉ / BLOQUÉ** | Modèle vierge : `docs/evidence/G5_ROLLOUT_TEMPLATE.md`. |

Commandes de reproduction exactes : `docs/TESTING.md` et `docs/evidence/TEST_REPORT.md`.
L'artefact `docker-compose.yml` et la cible PostgreSQL 16 sont **fournis mais non exécutés** sur l'hôte de livraison (absence de Docker/PostgreSQL) : `docs/evidence/COMPOSE.md`, blocage B-04.

---

## 4. Feuille de route — lots de travail ordonnés par dépendance

Les durées sont exprimées **en semaines relatives après la levée des décisions correspondantes (`S0`)** : elles ne constituent pas un engagement calendaire et sont conditionnelles à la disponibilité des autorisations, des données et de l'environnement DSI.

| Lot | Objectif | Responsable principal | Dépendances / blocages | Livrable de sortie | Fenêtre indicative |
|---|---|---|---|---|---|
| **W0 — Cadrage et décisions** | Acter le périmètre (contentieux, juridictions), le mandat corpus, l'IdP, la politique de conservation et les seuils à convenir | Comité de pilotage + DAJ + DSI + SGG | Décisions D1–D8 (§8) | Décisions signées, `docs/BLOCKED.md` mis à jour, périmètre G3 figé | S0 → S0+2 sem. |
| **W1 — Environnement souverain** | Vérifier Compose/PostgreSQL (migrations, `tsvector`/GIN, sauvegarde/restauration), réceptions des modèles OCR `fra,ara` hors ligne, KMS/secrets, pare-feu de sortie, supervision, dimensionnement matériel | DSI | D4 ; B-04, B-05, B-12, B-13, B-15 | `docs/evidence/COMPOSE.md` renseigné sur Postgres réel, seuils DSI validés, restauration testée | S0+2 → S0+8 sem. |
| **W2 — Corpus normatif autorisé** | Obtenir licence/export officiel, manifeste versionné avec empreintes, source d'état en vigueur/consolidation, politique de revue OCR AR/FR, liste de validateurs DAJ | SGG + DAJ (appui technique) | D1 ; B-01 (voir note LegiMaroc ci-dessous) | Corpus approuvé via `/api/corpus/*`, registre des versions et réviseurs, zéro texte non autorisé | S0+2 → S0+10 sem. |
| **W3 — Identité et interfaces** | Intégrer le SSO institutionnel (OIDC/SAML) et le mappage des habilitations ; contracter les interfaces MAHAKIM/KHADAMAT si retenues | Propriétaire IdP + DSI + propriétaire système | D2, D3 ; B-02, B-03 | Métadonnées/clés signées, profils de test, aucun mode `dev` en environnement autorisé | S0+3 → S0+10 sem. |
| **W4 — Pilote métier supervisé (G3)** | Exploiter le produit sur 1–2 contentieux avec professionnels habilités ; mesurer temps par dossier, qualité des citations, erreurs non détectées et faux positifs | Juridiction pilote / greffe / magistrats, encadrés par DAJ + DSI | W1, W2, W3, D5 ; B-10, B-16 | `G3_METIER_PILOT_TEMPLATE.md` rempli et signé, registre des anomalies, mesures réelles | S0+10 → S0+16 sem. |
| **W5 — Conformité, sécurité et recette (G4)** | DPIA (Loi 09-08 / CNDP), étude SSI (Loi 05-20), validation DAJ/CSPJ, audit indépendant, exercice de reprise, vérification des contrôles | CNDP, SSI, DAJ, CSPJ, DSI | W4 + D6, D7 ; B-07, B-08, B-09, B-14 | `G4_EXTERNAL_APPROVALS_TEMPLATE.md` avec décisions signées, rapport d'audit et de reprise | S0+16 → S0+22 sem. |
| **W6 — Déploiement par vagues (G5)** | Mise en service progressive, formation, supervision, support, mesure continue | Comité de pilotage + DSI + juridictions | G3 + G4 signés ; B-11, B-13 | `G5_ROLLOUT_TEMPLATE.md` complété, indicateurs réels par vague | Après G4, par vagues validées |

**Note sur LegiMaroc et positionnement (vérifié le 2026-12-24).** Le moteur du SGG (`https://www.sgg.gov.ma/legimaroc`) est une source officielle d'**orientation** vers le Bulletin officiel : il n'indique pas si un texte est en vigueur, son texte de page est issu d'OCR explicitement réputé pouvoir comporter des erreurs, et aucune licence de réutilisation en bloc n'a été trouvée. Il ne lève donc pas B-01 à lui seul ; il peut servir de base à la négociation d'un export officiel autorisé avec le SGG et la DAJ. Aucun texte n'a été importé. MIZAN OS se positionne comme **un atelier de travail complémentaire**, consommant uniquement des exports officiels autorisés, versionnés et vérifiés par empreintes — non comme un concurrent ni une republication de LegiMaroc, et non comme une source d'autorité juridique. Le modèle `ORIENTATION` vs `VERIFIED_OFFICIAL` et les packs hors ligne sont implémentés et testés ; les deux packs fournis sont synthétiques. Détails : `docs/ARCHITECTURE.md` §1.1, `docs/BLOCKED.md` note B-01.

---

## 5. Jalons et critères de recette (dossier §10)

| Jalon | Conditions d'entrée | Critères de sortie vérifiables | État actuel |
|---|---|---|---|
| **G1** | Dépôt/pilote disponible | Tests de référence reproduits ; inventaire des écarts documenté | **PASS** (référence reproduite ; migration PENDING) |
| **G2** | Socle exécutable | Persistance, ingestion, recherche bilingue, contrôles d'accès, benchmark 50 000 dossiers synthétiques, **seuils à convenir avec la DSI avant tout test de réception** | **PASS (synthétique)** ; seuils DSI non encore convenus |
| **G3** | Corpus autorisé + SSO + environnement DSI + juridiction désignée | 1–2 contentieux réels autorisés ; **zéro référence inventée** ; **100 % des citations rattachées à une source vérifiée** ; **zéro accès interdit réussi** ; **zéro sortie réseau externe** ; erreurs non détectées et faux positifs mesurés ; temps par dossier mesuré ; approbation humaine enregistrée avant chaque export | **BLOQUÉ** |
| **G4** | G3 signé | DPIA/CNDP, SSI/homologation, DAJ/CSPJ, audit indépendant, exercice de reprise, politique de conservation éprouvée ; aucune mise en production sans autorisations écrites | **BLOQUÉ** |
| **G5** | G3 + G4 signés | Déploiement par vagues, formation, supervision, support ; indicateurs de flux agrégés **sans classement individuel des magistrats** | **BLOQUÉ** |

**Critères transversaux déjà vérifiés sur le socle synthétique** (à revalider sur données réelles en G3/G4) : zéro référence inventée dans les tests, 100 % des citations liées à une source dans les parcours testés, zéro accès interdit réussi dans les tests, zéro sortie réseau externe en mode souverain. Les taux d'erreurs non détectées et de faux positifs ne peuvent être mesurés qu'en G3 sur données réelles autorisées.

---

## 6. Objectifs de service à convenir avec la DSI (dossier §09)

Aucun SLA n'est annoncé : les seuils ci-dessous sont **à valider avec la DSI avant le pilote**. La colonne « Mesure disponible » ne concerne que le banc synthétique local.

| Objectif | Mesure disponible (synthétique, hôte de livraison) | Seuil de réception | Modalité de mesure |
|---|---|---|---|
| Latence de recherche p50 / p95 / p99 | 103,858 / 113,532 / 116,570 ms (50 000 dossiers, 200 requêtes ; matériel dans `benchmark.json`) | **À convenir** | `scripts/benchmark.py`, puis charge représentative sur Postgres |
| Débit d'ingestion / OCR | Non mesuré (modèles `fra,ara` absents) | **À convenir** | Jeu de pièces autorisées, tailles et volumes réels |
| Disponibilité | Non mesurée (pas de déploiement haute disponibilité) | **À convenir** | Supervision W1/W6 |
| RPO / RTO | Restauration SQLite vérifiée (4 affaires / 3 pièces / 1 événement d'audit) | **À convenir** | Exercice de reprise en G4 sur Postgres |
| Taux OCR basse confiance / échec | Comportement d'échec visible vérifié ; taux réel non mesuré | **À convenir** | Contrôle qualité sur scans réels |
| Taux `ABSTAIN_MISSING_SOURCE` / `REVIEW_REQUIRED` | Comportements vérifiés par tests unitaires | **À convenir** avec la DAJ | Relecture métier en G3 |
| Temps par dossier / gain | **Non mesuré** (hypothèse 2–3 h/jour non validée) | **À convenir** | Sessions supervisées G3 (`G3_METIER_PILOT_TEMPLATE.md`) |

Règle de dégradation : en cas de surcharge, réduire les fonctions non essentielles sans jamais contourner l'autorisation, la vérification des citations, l'approbation humaine ni l'audit ; isoler les documents corrompus et afficher une couverture partielle (`docs/OPS.md`).

---

## 7. Rôles et responsabilités (dossier §11)

| Acteur | Responsabilité | Ne peut pas |
|---|---|---|
| **Équipe technique / DSI** | Construire, tester, déployer, exploiter, sauvegarder, superviser, fournir l'environnement souverain | Délivrer une autorisation juridique, homologuer, accéder au contenu des dossiers par privilège technique |
| **DAJ** | Valider le corpus normatif, les versions et les règles procédurales ; nommer les réviseurs ; valider juridiquement G3/G4 | Remplacer la décision du juge ou le contrôle de la CNDP/SSI |
| **CSPJ / autorité judiciaire** | Valider l'usage judiciaire, désigner le périmètre pilote, contribuer à G3/G4 | Certifier la sécurité informatique à la place de la SSI |
| **SGG / détenteur de droits** | Fournir l'autorisation d'export et de réutilisation du corpus officiel et son manifeste de versions | Conférer une valeur probante aux résultats OCR non vérifiés |
| **CNDP (Loi 09-08) / SSI (Loi 05-20)** | Instruire la DPIA et l'étude de sécurité ; rendre les avis/décisions | Être substitués par une déclaration du logiciel |
| **Greffiers et magistrats habilités** | Utiliser le produit sur dossiers autorisés, contrôler l'OCR et la chronologie, approuver ou rejeter chaque export | Exporter sans validation explicite ni citations vérifiées |
| **Comité de pilotage** | Arbitrer priorités, périmètre, financement et séquence des vagues | Passer outre un jalon non satisfait |

Registre détaillé des risques, propriétaires et mesures : `docs/RISK_REGISTER.md`. Modèle de menaces : `docs/THREAT_MODEL.md`. Conservation : `docs/RETENTION.md`.

---

## 8. Décisions demandées aux autorités (synthèse des blocages)

| # | Décision attendue | Autorité | Blocages levés |
|---|---|---|---|
| **D1** | Mandater la constitution d'un corpus normatif autorisé : licence/export officiel, manifeste versionné avec empreintes, source d'état en vigueur, politique de revue OCR AR/FR, liste de validateurs | SGG + DAJ | B-01 |
| **D2** | Désigner l'IdP institutionnel, fournir métadonnées/JWKS et valider le mappage rôles/juridictions/chambres | Propriétaire IdP + DSI | B-02 |
| **D3** | Autoriser les démarches contractuelles MAHAKIM / KHADAMAT (ou acter l'absence d'intégration pour le pilote) | Propriétaire système + autorité judiciaire | B-03 |
| **D4** | Provisionner l'environnement souverain : Docker/Postgres + miroir interne, modèles OCR `fra,ara` hors ligne, KMS/secrets, pare-feu de sortie, supervision/alertes, matériel dimensionné | DSI | B-04, B-05, B-12, B-13, B-15 |
| **D5** | Désigner 1–2 juridictions, 1–2 contentieux, dossiers autorisés et superviseurs du pilote G3 | Autorité judiciaire + greffe | B-10, B-16 |
| **D6** | Engager les dossiers DPIA/CNDP (Loi 09-08), SSI/homologation (Loi 05-20) et validations DAJ/CSPJ | CNDP + SSI + DAJ + CSPJ | B-07, B-08, B-09 |
| **D7** | Approuver la politique de conservation/effacement et convenir des seuils de performance et de reprise avec la DSI | Legal + CNDP + DSI | B-14, seuils §6 |
| **D8** | Fournir le dépôt v0.2.0 pour migration ou acter formellement le socle propre comme point de départ | Propriétaire v0.2.0 + comité | B-06 |

**Règle d'arrêt :** tant que D1–D8 ne sont pas tranchées par les autorités nommées, aucune tâche de production (ingestion de droit réel, connexion SSO réelle, intégration judiciaire, mise en service) ne doit être engagée. Le détail de chaque blocage figure dans `docs/BLOCKED.md` ; le tableau de saisine prêt à l'emploi (pièce signée attendue, propriétaire, preuve de levée par B-01…B-16) figure dans `docs/DOSSIER_SAISINE.md`.

---

## 9. Séquence conditionnelle (pas de calendrier garanti)

```
Décisions D1–D8 (S0)
   ├── W0 cadrage ──────────────────────────────┐
   ├── W1 infra souveraine ───────┐             │
   ├── W2 corpus autorisé ────────┼─────────────┼──► G3 pilote métier supervisé
   └── W3 identité + interfaces ──┘             │         │
                                                └──► seuils DSI validés ─┤
                                                                         ▼
                                                          G4 DPIA/SSI/DAJ/CSPJ/audit/reprise
                                                                         │
                                                                         ▼
                                                          G5 déploiement par vagues
```

La cible de **90 jours de préproduction** du dossier de conception ne peut être évaluée qu'à compter de `S0`, une fois les décisions et l'environnement disponibles ; elle ne vaut pas engagement de mise en service nationale.

---

## 10. Livrables exigés (dossier §11) — état de couverture

| Livrable §11 | Disponible dans ce paquet | À fournir par les autorités / la DSI |
|---|---|---|
| Code et licences | `src/mizan_os/`, `web/`, `requirements.txt` (versions figées), `.env.example` | Licences des modèles OCR/linguistiques hors ligne ; licence du corpus |
| Application installable, migrations, configuration | `Dockerfile`, `docker-compose.yml`, `migrations/`, `scripts/` | Exécution et réception sur infrastructure DSI |
| Corpus autorisé | **Absent** — uniquement `data/corpus.json` synthétique | Export officiel autorisé + manifeste + validateurs (D1) |
| Documentation d'architecture, utilisateur, administrateur | `ARCHITECTURE.md`, `USER_GUIDE.md`, `OPS.md`, `API.md`, `openapi.json`, `RETENTION.md` | Validation DSI/DAJ des procédures et de la conservation |
| Sauvegarde et restauration | `scripts/backup.sh`, `scripts/restore.sh` (vérifiés en SQLite) | Exécution chiffrée et exercice de reprise sur PostgreSQL (W1/G4) |
| Tests et rapports reproductibles | `TESTING.md`, `tests/`, `web/tests/`, `docs/evidence/TEST_REPORT.md`, `benchmark.json` | Seuils DSI, jeux de tests métier G3, résultats réels |
| Registre des risques | `docs/RISK_REGISTER.md`, `THREAT_MODEL.md` | Revue et acceptation SSI/CNDP |
| Dossier de recette | `G1_BASELINE.md`, `G2_TECHNICAL_PILOT.md`, modèles G3/G4/G5, `LEGAL_REVIEW_TEMPLATE.md`, `PRIVACY_ASSESSMENT_TEMPLATE.md`, `SECURITY_AUDIT_TEMPLATE.md`, `HANDOFF.md` | Remplissage et signatures G3 → G4 → G5 |

---

## 11. Annexes — pièces du dossier à présenter

- `docs/EXECUTIVE_TECHNICAL_SUMMARY.md` — synthèse technique d'une page pour les décideurs.
- `docs/DOSSIER_SAISINE.md` — tableau de saisine B-01…B-16 / D1–D8, preuve de levée et modèle de lettre.
- `docs/evidence/G3_PILOT_CHARTER.md` — charte de cadrage du pilote supervisé (conditions d'entrée, protocole, mesures, arrêt).
- `docs/TECHNICAL_DONE.md` — liste des 8 objectifs « techniquement terminé » cochée.
- `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` — commandes et résultats enregistrés.
- `docs/STATUS.md` — état instantané et limites honnêtes.
- `docs/BLOCKED.md` — registre B-01…B-16 et note LegiMaroc.
- `docs/RISK_REGISTER.md` — registre des risques et mesures résiduelles.
- `docs/IMPLEMENTATION_PLAN.md` — tranches techniques et critères d'acceptation (DONE / BLOCKED).
- `docs/HANDOFF.md` — conditions de transfert et zones de signature.
- `docs/evidence/` — rapports G1/G2, `TEST_REPORT.md`, `benchmark.json`, `COMPOSE.md`, modèles G3/G4/G5 et fiches vierges de revue juridique, d'évaluation de la vie privée et d'audit de sécurité.

### ملخص تنفيذي (arabe)

هذا التسليم **نموذج تقني قابل للتشغيل ببيانات تركيبية فقط**، موسوم بوضوح بـ «تركيبية / SYNTHETIC»، ولا يحتوي على نصوص قانونية مغربية حقيقية ولا ملفات قضائية حقيقية ولا هويات مؤسسية ولا اتصالات شبكية خارجية. تم التحقق من 50 اختباراً خلفياً و5 اختبارات للواجهة واختبار أداء على 50 ألف ملف تركيبي دون إخفاقات، وتكرار خط الأساس G1، مع فصل صارم بين نتائج «التوجيه» غير القابلة للاقتباس والمصادر الرسمية الموثّقة عبر حزم دون اتصال. **لا يدّعي النظام الامتثال أو الاعتماد أو الجاهزية الوطنية.** يبقى الانتقال إلى التجريب المهني (G3) ثم الموافقات الخارجية (G4) ثم النشر التدريجي (G5) موقوفاً على 16 عائقاً موثقاً في `docs/BLOCKED.md`، وأهمها: corpus قانوني مؤسسي مرخّص، هوية موحدة، بنية DSI سيادية، وقرارات وتوقيعات الجهات المختصة الموضحة في القسم 8 أعلاه.
