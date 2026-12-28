# MIZAN OS — Dossier de saisine des autorités

**Document de travail — proposition technique, non homologuée.**
Date : 2026-12-26 · Référence : `docs/PLAN_GOUVERNEMENT.md`, `docs/BLOCKED.md`,
`docs/TECHNICAL_DONE.md`, `docs/evidence/G3_PILOT_CHARTER.md`.

> **Avertissement.** Le paquet livré est **techniquement terminé sur données synthétiques**
> (`SYNTHETIC / SYNTHÉTIQUE / تركيبية`). Il ne contient ni texte de loi marocain réel,
> ni dossier judiciaire réel, ni identité institutionnelle, ni secret de production,
> ni appel réseau externe à l'exécution. **Aucune affirmation de conformité, de
> certification, d'homologation ou de préparation au déploiement national n'est faite.**
> Ce dossier ne remplace aucune décision ni signature d'autorité : il liste
> exactement ce qui doit être fourni, par qui, et comment la levée de chaque
> blocage sera vérifiée.

## 1. Objet

Permettre au comité de pilotage de **saisir les autorités compétentes** avec une
demande précise, sans ambiguïté sur l'état réel du logiciel : 16 blocages
(B-01…B-16), 8 décisions (D1–D8), 0 blocage levé à ce jour. Tant que D1–D8 ne sont
pas tranchées, aucune ingestion de droit réel, connexion SSO réelle, intégration
judiciaire ou mise en service ne doit être engagée.

## 2. Tableau de saisine — blocage → pièce signée attendue

Chaque ligne est **vérifiable** : la colonne « Preuve de levée » indique l'artefact
ou la commande qui permettra de constater objectivement que le blocage n'est plus
ouvert. Aucune ligne n'est pré-remplie ni pré-supposée obtenue.

| ID | Blocage | Décision | Autorité / propriétaire | Pièce ou décision attendue | Preuve de levée | Jalon |
|---|---|---|---|---|---|---|
| **B-01** | Corpus normatif autorisé | D1 | SGG + DAJ (+ détenteur de droits) | Licence/ autorisation écrite d'export et de réutilisation ; export officiel versionné avec manifeste et empreintes SHA-256 ; source d'état en vigueur / consolidation ; politique de revue OCR AR/FR ; liste nominative des validateurs | `GET /api/sources` unchanged until import, then `POST /api/packs/verify` + `POST /api/packs/import` by `daj_reviewer` with `VERIFIED_OFFICIAL` and `citation_eligible=true`; zéro texte non autorisé | G3 |
| **B-02** | SSO institutionnel | D2 | Propriétaire IdP + DSI | Métadonnées IdP signées, JWKS/clé publique, attributs rôles / juridictions / chambres / scellés, comptes de test | `MIZAN_AUTH_MODE=oidc` (ou `saml`) actif avec jeton réel ; `X-Mizan-Dev-User` rejeté ; profils de test validés | G3/G4 |
| **B-03** | MAHAKIM / KHADAMAT | D3 | Propriétaire système + autorité judiciaire | Contrat d'interface signé, spécification des endpoints, autorisation et identifiants de service — **ou** décision écrite d'absence d'intégration pour le pilote | Interface contractuelle versée au dossier ; aucun appel non autorisé | G4 |
| **B-04** | Docker / PostgreSQL 16 | D4 | DSI | Environnement Docker + miroir interne de paquets ; exécution et réception de `docker-compose.yml` | `docs/evidence/COMPOSE.md` renseigné sur Postgres réel : migrations, `tsvector`/GIN, sauvegarde/restauration, contrôle d'audit | G3 |
| **B-05** | OCR `fra,ara` sur scans réels | D4 | DSI | Packages Tesseract et données de langue `fra,ara` pré-positionnés hors ligne ; jeu de scans autorisés | Mesure réelle du taux `ocr_low_conf` / `ocr_failed` et de la qualité par langue (rapport G3) | G3 |
| **B-06** | Migration depuis v0.2.0 | D8 | Propriétaire du dépôt v0.2.0 + comité | Accès au dépôt v0.2.0 et mapping de données — **ou** acte formel retenant le socle propre comme point de départ | `migration_from_v0_2_0` passé de `PENDING` à `DONE` ou `NOT_APPLICABLE` signé | W0 |
| **B-07** | DPIA / CNDP (Loi 09-08) | D6 | CNDP (référent) + juridique | Dossier de l'analyse d'impact et décision / avis du référent | `docs/evidence/PRIVACY_ASSESSMENT_TEMPLATE.md` complété et signé ; numéro de décision | G4 |
| **B-08** | Étude SSI / homologation (Loi 05-20) | D6 | SSI / autorité compétente | Étude de sécurité et décision d'homologation | `docs/evidence/SECURITY_AUDIT_TEMPLATE.md` complété ; décision SSI | G4 |
| **B-09** | Validation DAJ / CSPJ | D6 | DAJ + CSPJ | Validation juridique et validation d'usage judiciaire signées | `docs/evidence/LEGAL_REVIEW_TEMPLATE.md` + `G4_EXTERNAL_APPROVALS_TEMPLATE.md` signés | G3/G4 |
| **B-10** | Pilote métier supervisé | D5 | Autorité judiciaire + greffe | Désignation de 1–2 juridictions, 1–2 contentieux, dossiers autorisés et superviseurs | `docs/evidence/G3_METIER_PILOT_TEMPLATE.md` rempli et signé ; `G3_PILOT_CHARTER.md` validé | G3 |
| **B-11** | Déploiement par vagues | Comité de pilotage | Comité de pilotage | Décision de mise en service par vague après G3 + G4 signés | `docs/evidence/G5_ROLLOUT_TEMPLATE.md` complété, indicateurs réels par vague | G5 |
| **B-12** | Chiffrement au repos, rotation, secrets | D4 | DSI | KMS / gestionnaire de secrets, volumes chiffrés, politique de rotation | Aucun secret dans le dépôt ; chiffrement et rotation vérifiés en environnement DSI | G4/G5 |
| **B-13** | Pare-feu de sortie OS & supervision | D4 | DSI (réseau + supervision) | Règles de filtrage de sortie, pile Prometheus/Grafana, alertes et destinataires | Test de sortie bloquée au niveau système (au-delà du garde-fou applicatif `MIZAN_SOVEREIGN=1`) ; alertes reçues | G5 |
| **B-14** | Application de la conservation / effacement | D7 | Juridique + CNDP + DSI | Barème de conservation approuvé, configuration et tâche de purge testée | tâche de purge « fail-closed » implémentée, désactivée tant qu'aucun barème n'est approuvé ; preuve d'effacement | G4 |
| **B-15** | Identifiants et matériel de production | D4 | Infrastructure owner | Environnement dimensionné et provisionné ; secrets de production hors dépôt | Rapport de dimensionnement et exercice de charge représentatif sur Postgres | G5 |
| **B-16** | Mesure du gain de temps (2–3 h/jour) | D5 | Superviseurs du pilote G3 | Sessions supervisées et protocole de mesure | Temps par dossier mesuré dans `G3_METIER_PILOT_TEMPLATE.md` ; **hypothèse non promesse** | G3 |

## 3. Décisions à acter (D1–D8) — formulaire vierge

| # | Décision | Décision prise (à remplir) | Référence / signature | Date |
|---|---|---|---|---|
| D1 | Corpus normatif autorisé (licence, manifeste, en vigueur, revue OCR, validateurs) | ☐ approuvée ☐ refusée ☐ à compléter | `________` | `________` |
| D2 | IdP institutionnel et mappage des habilitations | ☐ approuvée ☐ refusée ☐ à compléter | `________` | `________` |
| D3 | Démarches MAHAKIM / KHADAMAT ou absence d'intégration au pilote | ☐ approuvée ☐ refusée ☐ à compléter | `________` | `________` |
| D4 | Environnement souverain (Postgres, OCR, KMS, pare-feu, supervision, matériel) | ☐ approuvée ☐ refusée ☐ à compléter | `________` | `________` |
| D5 | Juridictions, contentieux, dossiers et superviseurs du pilote G3 | ☐ approuvée ☐ refusée ☐ à compléter | `________` | `________` |
| D6 | Saisines DPIA/CNDP, SSI/homologation, DAJ/CSPJ | ☐ approuvée ☐ refusée ☐ à compléter | `________` | `________` |
| D7 | Politique de conservation et seuils DSI à convenir (§6 du plan) | ☐ approuvée ☐ refusée ☐ à compléter | `________` | `________` |
| D8 | Sort du dépôt v0.2.0 ou adoption du socle propre | ☐ approuvée ☐ refusée ☐ à compléter | `________` | `________` |

**Règle d'arrêt :** aucune des cases ci-dessus n'est pré-cochée. Leur validation
conditionne les fenêtres `S0+semaines` du `PLAN_GOUVERNEMENT.md` §4 et l'entrée
dans G3 ; aucune échéance calendaire n'est garantie.

## 4. Séquence de levée (conditionnelle)

```
S0 : D1–D8 actées
 ├─ W0 cadrage (D1–D8, B-06) ────────────────────────────────────────┐
 ├─ W1 infra souveraine (D4 : B-04, B-05, B-12, B-13, B-15) ─────────┤
 ├─ W2 corpus autorisé (D1 : B-01) ──────────────────────────────────┼─► G3 (B-10, B-16)
 └─ W3 identité + interfaces (D2, D3 : B-02, B-03) ──────────────────┘        │
                                                                              ▼
                          G4 (D6, D7 : B-07, B-08, B-09, B-14) ◄── G3 signé
                                       │
                                       ▼
                          G5 (B-11, B-13) par vagues validées
```

**Note LegiMaroc (vérifié 2026-12-24).** Le moteur de recherche du SGG est une
source officielle d'**orientation**, non un corpus licencié ni une source d'état
en vigueur ; ses pages plein texte sont issues d'un OCR explicitement susceptible
d'erreurs et aucune licence de réutilisation en bloc n'a été trouvée. Le modèle
`ORIENTATION` / `VERIFIED_OFFICIAL` implémenté interdit toute citation fondée sur
ces résultats (`ABSTAIN_ORIENTATION_NOT_AUTHORITY`). MIZAN OS se positionne comme
un atelier complémentaire consommant uniquement des exports officiels autorisés,
versionnés et vérifiés par empreintes — ni concurrent ni republication de
LegiMaroc. **B-01 reste ouvert.**

## 5. Modèle de lettre de saisine (à compléter)

> **Objet :** Saisine relative au cadrage d'un pilote métier supervisé du socle
> documentaire MIZAN OS (données synthétiques, non homologué)
>
> Mesdames, Messieurs,
>
> Le socle logiciel MIZAN OS, développé sur données entièrement synthétiques et
> étiquetées `SYNTHETIC / SYNTHÉTIQUE / تركيبية`, a atteint sa complétion technique
> au sens des 8 sections de `docs/TECHNICAL_DONE.md` (50 tests Python, 5 tests
> frontend, banc 50 000 dossiers synthétiques, audit chaîné vérifié, sauvegarde et
> restauration vérifiées). Il ne contient aucun texte de loi réel, aucune donnée
> nominative réelle, aucune identité institutionnelle et aucun appel réseau externe
> à l'exécution. **Il n'est ni conforme, ni certifié, ni homologué, ni prêt pour un
> déploiement national.**
>
> Afin d'examiner une éventuelle phase de pilote métier supervisé (G3), nous
> sollicitons votre décision sur les points suivants, détaillés dans
> `docs/DOSSIER_SAISINE.md` (tableaux B-01…B-16 et D1–D8) :
>
> 1. `__________________________________________________________` (D1, corpus)
> 2. `__________________________________________________________` (D2, identité)
> 3. `__________________________________________________________` (D4, environnement)
> 4. `__________________________________________________________` (D5, périmètre pilote)
> 5. `__________________________________________________________` (D6, saisines)
>
> Pour : `________________________________` · Date : `____________` ·
> Signataire / service : `________________________________`
>
> Pièces jointes : `docs/EXECUTIVE_TECHNICAL_SUMMARY.md`,
> `docs/PLAN_GOUVERNEMENT.md`, `docs/BLOCKED.md`, `docs/DOSSIER_SAISINE.md`,
> `docs/evidence/G3_PILOT_CHARTER.md`, `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`.

## 6. ملخص عربي للسحب

هذا الملف يحوّل قائمة العوائق الـ16 (B-01…B-16) والقرارات الثمانية (D1–D8) إلى
جدول سحب رسمي يحدّد الجهة المختصة والوثيقة المطلوبة وطريقة التحقق من رفع كل
عائق، مع نموذج مراسلة وميثاق التجريب المهني (G3). **لم يُرفع أي عائق بعد**، ولا
يدّعي التسليم الامتثال أو الاعتماد أو الجاهزية الوطنية؛ ويبقى الانتقال إلى G3 ثم
G4 ثم G5 رهناً بقرارات وتوقيعات الجهات المذكورة في `docs/PLAN_GOUVERNEMENT.md` §8.
