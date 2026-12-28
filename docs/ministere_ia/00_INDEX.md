# Dossier « Juge augmenté » — MIZAN OS (livrable suivant)

**Date :** 2026-12-27 · **Version :** `v0.2.0-scaffold` (techniquement terminé sur données synthétiques) · **Statut :** document de travail, non homologué.

> **Avertissement (à reproduire sur tout support).** MIZAN OS est un outil d'**aide à la décision uniquement**. Il ne rend aucune décision, ne prédit aucun jugement et ne se substitue jamais au magistrat. Toute affirmation doit être rattachée à une source vérifiée (version, passage, empreinte, date des faits) ; en cas de doute le système s'abstient (`ABSTAIN_*`) ou demande une revue humaine (`REVIEW_REQUIRED`). L'export exige une approbation humaine explicite et une séparation des responsabilités.
>
> Le socle livré fonctionne sur données **synthétiques** (`SYNTHETIC / SYNTHÉTIQUE / تركيبية`). Il ne contient aucun texte de loi marocain réel, aucun dossier réel, aucune identité institutionnelle, aucun secret de production. **Aucune conformité, certification, homologation ni préparation au déploiement national n'est affirmée.**

## Contexte (demande)
- Chantier « juge augmenté » (recherche jurisprudentielle + analyse des dossiers), **sans remplacer** le pouvoir de décision du magistrat.
- Institutions concernées : **CSPJ** (outils magistrats, plateforme judiciaire intégrant l'IA annoncée avec Présidence du ministère public et ministère de la Justice) ; **Ministère de la Justice** (modernisation administrative tribunaux/greffes) ; écosystème **LegalTech B2B** (validation avant commande publique).
- Exigences dossier : **aide à la décision uniquement** ; **souveraineté & confidentialité** (hébergement sécurisé, traçabilité des sources Bulletin officiel / jurisprudence Cour de cassation, conformité **loi 09-08 CNDP**).

## Contenu du dossier
| # | Document | Objet |
|---|---|---|
| 1 | [01_NOTE_CADRAGE_JUGE_AUGMENTE.md](01_NOTE_CADRAGE_JUGE_AUGMENTE.md) | Positionnement, cas d'usage, garde-fous « non-substitution », imbrication écosystème (CSPJ/MJ/Mahakim-S@J2/B2B) |
| 2 | [02_ARCHITECTURE_SOUVERAINETE_SECURITE_09-08.md](02_ARCHITECTURE_SOUVERAINETE_SECURITE_09-08.md) | Architecture souveraine, sécurité/confidentialité, traçabilité des sources, matrice de conformité loi 09-08 (AIPD) |
| 3 | [03_SPEC_INTERFACE_MAHAKIM_SSO.md](03_SPEC_INTERFACE_MAHAKIM_SSO.md) | Spécification d'interface cible Mahakim/e-services + SSO IdP (champs, flux, responsabilités, critères d'acceptation) |
| 4 | [04_CHARTE_PILOTE_G3_JUGE_AUGMENTE.md](04_CHARTE_PILOTE_G3_JUGE_AUGMENTE.md) | Paquet pilote G3 (1 site, 2-3 flux volume), protocole, mesures avant/après, critères go/no-go |
| 5 | [05_PLAN_MISE_EN_OEUVRE_ET_DECISIONS.md](05_PLAN_MISE_EN_OEUVRE_ET_DECISIONS.md) | Jalons, RACI, décisions à acter (B-01…B-16 / D1–D8), budget de risques |

## Preuves techniques déjà disponibles (synthétique)
- Code et tests : **81 tests Python passés**, **6 tests frontend passés**, build web OK (voir `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`).
- Socle : API 37 chemins / 41 opérations, FR/AR RTL, RBAC+ABAC refus-par-défaut, audit append-only chaîné, garde-fou souverain (aucune sortie réseau à l'exécution), packs offline manifest+SHA-256, vérificateur de citation indépendant, export conditionné à approbation humaine.
- Évolutions « écosystème » livrées dans ce code : lien d'affaire externe (`external_system`/`external_case_id`, ex. Mahakim — Mahakim reste source de vérité), indicateurs de charge **agrégés** (`/api/impact`, sans classement de personnes), migration `0002_ecosystem`.
- Limites : données synthétiques uniquement ; corpus officiel, SSO réel, contrats Mahakim, infra DSI/KMS, DPIA/homologation, pilote réel = **bloqués** (voir `docs/BLOCKED.md`, `docs/DOSSIER_SAISINE.md`).
