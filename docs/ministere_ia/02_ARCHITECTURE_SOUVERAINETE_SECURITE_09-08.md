# 02 — Architecture, souveraineté, sécurité, traçabilité & matrice loi 09-08

## 1. Architecture (vue logique)

```text
[Utilisateurs habilités (SSO IdP)]  --HTTPS interne-->  [MIZAN Workbench FR/AR (navigateur)]
                                                             |
                                                        API FastAPI (RBAC+ABAC)
                                                             |
                 +-------------------+-----------------------+-------------------+
                 |                   |                       |                   |
          [PostgreSQL 16]     [Stockage pièces]      [Packs corpus offline]  [KMS/Secrets]
          métadonnées,         (volume chiffré)       (manifest + SHA-256,    (DSI)
          audit hashé,         hash SHA-256            VERIFIED_OFFICIAL)
          FTS/tsvector
                 |
          [Supervision/SIEM DSI]   (journaux techniques, sans contenu sensible)

Interfaces (contractées, pas d'appel Internet) :
  Mahakim/e-services  <---(lecture métadonnées/pièces ; dépôt export validé)--->  MIZAN (adaptateur)
  IdP SSO             ---(OIDC/SAML, JWKS local)--->  MIZAN
  Corpus officiel     ---(packs offline signés BO/Cour cassation/DAJ)--->  MIZAN
```

**Principes** : on-prem DSI, réseau interne, deny-by-default, pas d’egress Internet en exécution, séparation corpus public / dossiers nominatifs / audit.

## 2. Souveraineté & hébergement sécurisé
| Mesure | Implémenté (code) | À mettre en œuvre (prod) |
|---|---|---|
| Aucun appel externe à l’exécution | `MIZAN_SOVEREIGN_MODE` + garde-fou bloquant les sorties réseau ; assistant offline sans appel ; OCR/modèles locaux | Pare-feu sortant OS/réseau (B-13) ; liste blanche interne documentée ; test de blocage |
| Hébergement | Compose/Dockerfile (cible Postgres 16, réseau interne) | Hébergement DSI/État, segmentation réseau, durcissement OS, PRA (B-04/B-15) |
| Données en repos | Sauvegardes chiffrables (AES-256-CBC+PBKDF2+HMAC) ; option `required` | KMS/HSM, volumes chiffrés, rotation des clés, secrets hors dépôt (B-12) |
| Secrets | Aucun secret en dépôt ; `.env.example` | Secret manager DSI, rotation, pas de dev headers en prod |
| Supervision | Journal d’audit hashé (append-only) ; `/api/health` | SIEM/Prometheus/Grafana, alertes, conservation logs (B-13) |
| Supply chain | Dépendances épinglées, SBOM (`docs/evidence/SBOM.json`), scripts lockfile | Miroir interne de paquets, scan vulnérabilités, build reproductible |

## 3. Confidentialité & contrôle d’accès
- **RBAC + ABAC** refus-par-défaut (rôles : greffier, magistrat, juriste, DAJ, auditeur, admin_tech, opérateur). Attributs : juridiction, chambre, habilitation, `sealed_grants`.
- **Cloisonnement** : vérification avant recherche/lecture/génération/export ; dossiers scellés inaccessibles sans habilitation.
- **Séparation des tâches** : le demandeur ne peut approuver son propre brouillon ; export impossible sans approbation humaine.
- **Identité** : SSO OIDC/SAML (JWKS local, pas de fetch réseau) ; `X-Mizan-Dev-User` uniquement en mode dev explicite.
- **Minimisation des logs** : identifiants, actions, hashs, horodatage — pas de contenu documentaire ni secrets dans les logs.

## 4. Traçabilité des sources (exigence « juge augmenté »)
| Élément | Mécanisme |
|---|---|
| **Source** | `legal_sources` : type, référence, domaine, provenance (système, méthode de récupération, statut de vérification), classe `ORIENTATION`/`VERIFIED_OFFICIAL`. |
| **Version** | `legal_versions` : version_label, dates (publication/effet/abrogation), langue, corps, `sha256`. Comparaison par date des faits ; incertitude exposée (jamais tranchée automatiquement). |
| **Autorité** | Seul `VERIFIED_OFFICIAL` + `citation_eligible=true` + statut approuvé est citable. `ORIENTATION` ⇒ `ABSTAIN_ORIENTATION_NOT_AUTHORITY`. |
| **Ingestion corpus** | Packs offline : `manifest.json` + SHA-256 par fichier + validation + import par rôle DAJ. Aucun import non signé/non vérifié. |
| **Pièces dossier** | Original conservé, SHA-256, provenance, pages/spans avec coordonnées et hash de texte, confiance OCR. |
| **Citation** | Lien claim → `source_id/version_id/span_id`, citation exacte, `quote_in_span`, hash, `fact_date`, `temporal_status`. Vérificateur indépendant (`domain/citation_verifier.py`). |
| **Export** | Paquet : texte + citations + manifeste de provenance + dossier de revue/approbateur + SHA-256 du paquet. |
| **Audit** | Événements append-only chaînés (hash précédent), ancrage, vérification (`scripts/verify_audit.py`). |

**Sources cibles (production, sous autorisation)** : Bulletin officiel / textes consolidés (SGG) ; jurisprudence de la Cour de cassation ; textes DAJ/MJ validés. Le point d’entrée MMSP `mmsp.gov.ma/.../نصوص-قانونية` est un exemple de source publique à traiter via connecteur d’ingestion offline signé (provenance+hash+version), non par copie ad hoc.

## 5. Matrice de conformité — Loi n° 09-08 (protection des données personnelles)

> **Statut :** mesures techniques de soutien implémentées ; **conformité non déclarée**. AIPD/registre/décision = à réaliser avec le DPD/CNDP avant tout traitement réel.

| Exigence 09-08 (synthèse) | Mesure MIZAN | Preuve / artefact | Reste à faire (propriétaire) |
|---|---|---|---|
| **Licéité / finalité** | Finalité déterminée : aide documentaire judiciaire ; pas de réutilisation incompatible | Note de cadrage (doc 01), charte d’usage | Base légale formelle, décision d’autorisation (MJ/CSPJ) |
| **Minimisation** | Données limitées au dossier ; indicateurs agrégés ; pas de profilage/classement | `/api/impact` agrégé ; pas de score individu | Revue minimisation par type de dossier |
| **Exactitude** | OCR avec confiance ; relecture humaine ; abstention sur illisible | statut OCR, `REVIEW_REQUIRED` | Procédure de rectification |
| **Conservation limitée** | Rétention/purge fail-closed, calendrier configurable ; audit jamais supprimé par purge | `domain/retention.py`, B-14 | Barème de conservation approuvé (D7) + preuve d’effacement |
| **Sécurité** | RBAC/ABAC, chiffrement sauvegarde, hash, audit, souveraineté, séparation des tâches | code + tests + SBOM | Homologation SSI (Loi 05-20), pentest, KMS, durcissement (B-08/B-12) |
| **Confidentialité** | Cloisonnement juridiction/chambre/scellé ; accès audité | tests d’autorisation | Habilitations nominales, revue des accès |
| **Droits des personnes** | Données de dossier traçables/localisables (id, hash) | modèle de données | Procédure d’accès/rectification/suppression (DPD) |
| **Transferts / sous-traitance** | Aucun appel externe ; on-prem | garde-fou souverain | Clauses DSI/sous-traitants, pas de cloud hors souveraineté sans décision |
| **AIPD / registre** | — | — | **AIPD (DPIA) + registre des traitements + avis CNDP (B-07)** avant données réelles |
| **Violation** | Journal d’audit, alertes SIEM (cible) | audit chain | Procédure de notification incident (DSI/CNDP) |

## 6. Contrôles de sécurité (à vérifier en recette)
- [ ] Egress bloqué au niveau OS/pare-feu (preuve : tentative de connexion sortante échoue).
- [ ] SSO réel actif ; mode `dev` désactivé ; en-têtes dev rejetés.
- [ ] Comptes/rôles mappés ; test d’accès interdit (autre juridiction/dossier scellé) = refus.
- [ ] Export impossible sans approbation humaine distincte.
- [ ] Vérification audit `valid=True` après session pilote.
- [ ] Sauvegarde chiffrée restaurée ; somme de contrôle OK.
- [ ] Journalisation sans contenu sensible/secret.
- [ ] Scan vulnérabilités + SBOM revus ; dépendances à jour.
