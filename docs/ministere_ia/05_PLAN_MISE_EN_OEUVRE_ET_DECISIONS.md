# 05 — Plan de mise en œuvre & décisions (juge augmenté)

## 1. Résumé exécutif
MIZAN OS est prêt côté **socle technique vérifié sur données synthétiques** (81 tests Python + 6 frontend, build OK) pour un pilote « juge augmenté » cadré : recherche jurisprudentielle + analyse de dossiers, **aide à la décision uniquement**, souverain, traçable (BO/Cour de cassation via packs officiels signés), conforme au cadre loi 09-08 à instruire (AIPD). 

Le passage à la « vraie version » institutionnelle n’est pas un saut de code : il dépend de **décisions/accès externes** (corpus autorisé, SSO, interface Mahakim, infra DSI, validations CNDP/SSI/DAJ/CSPJ). Le plan ci-dessous les ordonne pour livrer de la valeur vite (pilote à côté de Mahakim) sans risque juridique.

## 2. Jalons (conditionnels)

| Jalon | Fenêtre (après S0) | Contenu | Sortie / Go-NoGo |
|---|---:|---|---|
| **S0 Cadrage** | S+0–2 sem. | Nommer propriétaires (CSPJ/MJ/DSI/DAJ/SGG), choisir 1 site + 2-3 flux, trancher D1–D8 | décisions signées (doc 05 §4) |
| **J1 Pré-pilote synthétique** | S+2–4 | Installer sur infra DSI (ou poste isolé), former 4-6 utilisateurs, exécuter le protocole sur données synthétiques | équipe formée, audit OK, 0 egress |
| **J2 Pilote G3 (données autorisées)** | S+4–10 | Corpus officiel initial (flux ciblés) + SSO ou comptes nominatifs contrôlés + 10–30 dossiers réels autorisés ; mode « à côté de Mahakim » | KPIs §3 atteints, 0 incident |
| **J3 Intégration lecture seule** | S+10–16 | Contrat B-03 phase A : lien/référencement affaire Mahakim (et métadonnées si API) | réconciliation n° affaire OK |
| **J4 Export contrôlé vers Mahakim** | S+16–22 | Phase B : dépôt export validé (hash + accusé) | traçabilité bout-en-bout |
| **J5 Extension vagues** | après G4 | Nouveaux sites/contentieux, corpus élargi | G4 signé (CNDP/SSI/DAJ/CSPJ) |

*Fenêtres indicatives, conditionnelles aux décisions. Aucune date calendaire garantie.*

## 3. Indicateurs (go/no-go) — pilote

| KPI | Cible | Source |
|---|---:|---|
| Citations inventées / non sourcées exportées | **0** | vérificateur + relecture |
| Exports avec approbation humaine distincte | **100%** | audit + dossier revue |
| Accès interdit réussi | **0** | tests + audit |
| Sortie réseau externe (mode souverain) | **0** | test pare-feu + garde-fou |
| Gain temps préparation dossier (flux ciblés) | >= seuil fixé au S0 (ex. -30%) | fiche avant/après |
| Dossiers avec checklist complète au 1er passage | >= 95% | workflow inventory |
| Abstentions (`ABSTAIN/REVIEW_REQUIRED`) traitées humainement | 100% | registre |
| Adoption utilisateurs pilotes / semaine | >= 80% | logs agrégés |
| Incidents sécurité/confidentialité | 0 | SIEM/registre |

## 4. Décisions à acter (RACI simplifié)

| Décision (blocage) | Qui décide (A) | Responsable (R) | Consultés (C) | Livrable attendu |
|---|---|---|---|---|
| D1 Corpus officiel autorisé (BO, Cour de cassation, textes MJ) (B-01) | SGG + DAJ | DAJ | CSPJ, MJ | licence/autorisation, export/pack signé, manifest+SHA-256, validateurs, politique OCR AR/FR |
| D2 SSO IdP + mapping habilitations (B-02) | DSI + propriétaire IdP | DSI | CSPJ/MJ | métadonnées/JWKS, attributs, comptes test, table de mapping signée |
| D3 Interface Mahakim/KHADAMAT ou “sans intégration pilote” (B-03) | MJ/DSI/propriétaire Mahakim | DSI | CSPJ | contrat + spec endpoints + credentials service **ou** décision écrite “manuel au pilote” |
| D4 Environnement souverain (B-04/05/12/13/15) | DSI | DSI | SSI | Postgres, OCR fra/ara, KMS, pare-feu sortie, supervision, dimensionnement |
| D5 Périmètre pilote (B-10/16) | CSPJ + MJ | superviseur site | DAJ, DSI | 1 site, 2-3 flux, dossiers autorisés, protocole de mesure |
| D6 Saisines conformité (B-07/08/09) | MJ/CSPJ (mandat) | DPD/juridique + DSI | CNDP, SSI, DAJ | AIPD déposée, étude SSI/homologation, validation usage DAJ/CSPJ |
| D7 Conservation / seuils DSI (B-14) | juridique + DSI | DSI | CNDP | barème approuvé, purge testée (fail-closed) |
| D8 Sort du dépôt v0.2.0 (B-06) | comité | tech | — | “non applicable / socle propre retenu” ou mapping migration |

## 5. Backlog de mise en production (technique, ordonné)

**Fait (dans le code, vérifié) :**
- lien affaire externe (Mahakim) + type/priorité ; indicateurs de charge agrégés (`/api/impact`) ; onboarding ; SSO OIDC/SAML (JWKS local) ; RBAC/ABAC ; audit hashé ; garde-fou souverain ; packs offline manifest+SHA-256 ; vérificateur citations ; assistant extractif offline ; rétention fail-closed ; sauvegarde chiffrable ; SBOM.

**À faire au démarrage pilote (configuration/intégration, pas de refonte) :**
1. Déployer sur DSI (Postgres, TLS interne, secrets/KMS, volumes chiffrés, egress bloqué OS).
2. Activer SSO réel (`MIZAN_AUTH_MODE=oidc|saml`), charger JWKS/métadonnées, désactiver `dev`.
3. Importer le corpus officiel initial (packs signés) pour les flux ciblés (B-01).
4. Former + exécuter charte G3 (doc 04) ; mesurer.
5. Construire connecteur Mahakim phase A (lecture seule) selon doc 03 après contrat B-03.
6. Construire dépôt export phase B (après G3 concluant).

**À ne pas faire (garde-fous) :**
- pas de génération libre / pas de décision automatique / pas de classement de personnes ;
- pas d’ingestion de sources non autorisées ni citables par orientation ;
- pas de cloud/egress hors souveraineté ; pas de données réelles avant E1–E8 + AIPD cadrée.

## 6. Livrables de ce paquet
- `docs/ministere_ia/00_INDEX.md` à `05_*.md` (ce dossier).
- Code fonctionnel : workbench FR/AR, API, migrations, tests (81+6), build web.
- Preuves existantes : `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`, `docs/evidence/SBOM.json`, `docs/TESTING.md`.
- Dossier de saisine existant : `docs/DOSSIER_SAISINE.md`, `docs/PLAN_GOUVERNEMENT.md`.

## 7. Formulation prête à communiquer (prudente)
> « MIZAN OS est un outil souverain d’aide à la décision pour les magistrats et greffes : il accélère la recherche jurisprudentielle et l’analyse documentaire (pièces, chronologie, citations vérifiées, sources officielles traçables) sans jamais se substituer à la décision du magistrat. Il fonctionne en environnement sécurisé, sans appel externe, avec contrôle d’accès, traçabilité complète et validation humaine obligatoire avant tout export. Une version pilote peut être déployée sur données autorisées après cadrage DSI/CNDP/CSPJ/MJ. »
