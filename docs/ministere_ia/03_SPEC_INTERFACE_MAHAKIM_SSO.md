# 03 — Spécification d’interface cible (Mahakim / e-services) & SSO

**Statut :** spécification cible (proposition). **Aucune intégration réelle n’est implémentée.** Toute connexion requiert contrat signé, autorisation, environnement DSI et recette (B-02, B-03).

## 1. Principes d’intégration
- **Mahakim/S@J2 = source de vérité** du dossier et de l’état procédural. MIZAN = atelier documentaire (préparation, vérification, preuve).
- **Sens des flux (progressif)** : Phase A lecture seule / référencement → Phase B dépôt d’export validé. Jamais d’écriture de l’état procédural par MIZAN.
- **Souveraineté** : API internes uniquement (réseau DSI), mTLS/IP allowlist, pas d’Internet. Comptes de service nominatifs, audit des appels.
- **Minimisation** : échanger uniquement les métadonnées nécessaires ; pas de copie massive non contrôlée.
- **Idempotence & traçabilité** : chaque échange porte un `correlation_id`, horodatage, hash, identifiant acteur.

## 2. SSO / Identité (B-02) — cible

| Élément | Cible |
|---|---|
| Protocole | OIDC (préféré) ou SAML 2.0, via IdP institutionnel |
| Mode MIZAN | `MIZAN_AUTH_MODE=oidc` ou `saml` ; `dev` désactivé en recette/prod |
| Clés | JWKS / métadonnées IdP signées, provisionnées localement (`MIZAN_OIDC_JWKS_PATH`) ; pas de fetch réseau runtime |
| Claims/attributs requis | `sub` (identifiant stable), `name`, `roles`, `jurisdiction(s)`, `chamber(s)`, `clearance`, `sealed_grants` (ou équivalent) |
| Mapping | Table de mapping signée (groupe IdP → rôle MIZAN) ; rôles MIZAN : `greffier`, `magistrat`, `juriste`, `daj_reviewer`, `auditor`, `admin_tech`, `operator` |
| Provisioning | JIT à la première connexion (profil minimal) ou provisionnement préalable ; désactivation immédiate à la révocation IdP |
| Journalisation | connexion/échec, `sub`, rôle appliqué, juridiction (sans secret) |

**Critères d’acceptation SSO :** jeton réel accepté ; jeton expiré/invalide/mauvaise audience rejeté ; utilisateur sans rôle = refus ; `X-Mizan-Dev-User` rejeté ; accès scellé refusé sans grant.

## 3. Objet d’interface Mahakim — modèle de données (lien)

Champ MIZAN (existant) | Source Mahakim (à confirmer) | Règle
---|---|---
`external_system` | constante `mahakim` | identifie le système de référence
`external_case_id` | N° affaire / identifiant métier Mahakim | **clé de lien** ; unique par système+juridiction
`jurisdiction` | code juridiction | doit correspondre au périmètre habilité
`chamber` | chambre/section | contrôle ABAC
`case_type` | type de contentieux | taxonomie à aligner (table de correspondance)
`priority` | priorité métier | optionnel ; jamais une décision
`title_*`, `case_year` | intitulé/année | métadonnées d’affichage
(documents) `original_name`, `sha256`, `mime` | pièces jointes | hash pour dédup/preuve
(export) `manifest.sha256` | — | preuve d’export MIZAN à reverser

> MIZAN ne porte pas l’état procédural (audiences, jugements, voies de recours). Ces champs restent dans Mahakim.

## 4. Flux Phase A — Référencement / lecture seule (priorité pilote)

**A1. Ouvrir un dossier MIZAN depuis une affaire Mahakim (manuel ou API)**
- Entrée : `external_case_id` (+ juridiction/chambre).
- Action MIZAN : créer/ouvrir le dossier lié (`POST /api/cases` avec `external_*`).
- Résultat : dossier MIZAN prêt ; aucun changement Mahakim.

**A2. Consulter les métadonnées d’affaire (si contrat API)**
- `GET (Mahakim) /cases/{external_case_id}` (à spécifier par propriétaire) → métadonnées (identifiant, juridiction, chambre, type, parties masquées/références, statut *lecture seule*).
- MIZAN affiche en lecture seule ; ne persiste que le lien + métadonnées minimales autorisées.

**A3. Importer des pièces (si contrat API)**
- `GET (Mahakim) /cases/{id}/documents` (liste) + téléchargement contrôlé.
- MIZAN stocke la copie de travail, calcule SHA-256, conserve la provenance (système source, id, horodatage, hash).

**Critères A :** aucune écriture vers Mahakim ; traçabilité de l’origine ; refus si affaire hors périmètre/habilitation.

## 5. Flux Phase B — Dépôt d’export validé (après G3)

**B1. Déposer l’export MIZAN dans le dossier Mahakim**
- Précondition MIZAN : brouillon `approved`, approbateur distinct, toutes citations `VERIFIED` (ou abstention gérée), manifeste + SHA-256 générés.
- Appel (cible) : `POST (Mahakim) /cases/{external_case_id}/attachments`
- Payload (proposition) :
```json
{
  "correlation_id": "uuid",
  "source_system": "mizan-os",
  "mizan_case_id": "SYN-CASE-001",
  "external_case_id": "MAH-...",
  "export_id": "…",
  "filename": "mizan-export-….pdf|json",
  "sha256": "…",
  "approved_by": "user-id",
  "approved_at": "ISO-8601",
  "provenance_manifest": { "…": "…" },
  "label": "SYNTHETIC / note de synthèse validée"
}
```
- Réponse attendue : `201` + identifiant de pièce Mahakim ; en cas d’échec : aucune suppression côté MIZAN, retry idempotent.

**B2. Accusé de versement**
- MIZAN enregistre l’ID de versement Mahakim dans l’audit (preuve bout-en-bout).

**Critères B :** seul un export approuvé est déposable ; hash identique côté réception ; aucun changement d’état procédural ; journalisation bout-en-bout.

## 6. Flux C — Indicateurs (optionnel)
- MIZAN → supervision/S@J2 : export d’indicateurs **agrégés** (pas de données nominatives, pas de classement individuel) : volumes, délais moyens, taux OCR, taux abstention, backlog. Format CSV/JSON signé, lot périodique.

## 7. API MIZAN utiles (déjà exposées)
| Endpoint MIZAN | Usage intégration |
|---|---|
| `POST /api/cases` | créer le dossier lié (`external_system`, `external_case_id`, …) |
| `GET /api/cases/{id}` | métadonnées dossier |
| `POST /api/cases/{id}/documents` | dépôt pièce (copie de travail) |
| `GET /api/cases/{id}/documents` | liste pièces + statuts/hash |
| `POST /api/cases/{id}/drafts` / `GET /api/drafts/{id}` | brouillon & citations |
| `POST /api/drafts/{id}/review-request` / `review-decision` | revue humaine (séparation des tâches) |
| `GET /api/drafts/{id}/export` | export validé (provenance + SHA-256) |
| `GET /api/impact` / `GET /api/stats` | indicateurs agrégés |
| `GET /api/audit/verify` | intégrité de la chaîne d’audit |
| `GET /api/me` | identité/attributs effectifs |

(Auth : Bearer token IdP en prod ; `X-Mizan-Dev-User` dev uniquement.)

## 8. Sécurité de l’interface
- mTLS + réseau interne + allowlist IP.
- Compte de service dédié, moindre privilège, rotation des secrets (KMS).
- Quotas / rate limit ; timeouts ; pas de données sensibles dans les URLs.
- Journal d’audit des appels (qui, quand, quel dossier, quel hash).
- Contrat : SLA, gestion d’incident, réversibilité, propriété des données, RGPD/loi 09-08.

## 9. Critères d’acceptation (recette d’interface)
1. Un dossier Mahakim peut être lié par `external_case_id` et retrouvé.
2. Aucune écriture d’état procédural dans Mahakim (test négatif).
3. Un export non approuvé est refusé au dépôt (test négatif).
4. Un export approuvé est déposé avec hash identique et accusé de versement.
5. Un utilisateur hors juridiction/chambre/scellé est refusé (tests ABAC).
6. Tous les appels sont journalisés ; audit MIZAN `valid=True`.
7. Aucun flux sortant Internet (preuve pare-feu).

## 10. Points à trancher avec le propriétaire Mahakim/DSI (à l’atelier)
- Propriétaire de l’API (MJ/DSI) et disponibilité sandbox.
- Contrat d’interface (REST/SOAP), schéma exact, authentification service.
- Taxonomie type de contentieux ↔ `case_type`.
- Sens phase pilote : A seule, ou A+B.
- Politique des pièces (copie vs référence) et volume.
- Exigences d’homologation SSI pour le connecteur.
