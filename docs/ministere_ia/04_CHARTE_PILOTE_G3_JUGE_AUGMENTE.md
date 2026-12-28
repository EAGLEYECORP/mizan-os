# 04 — Charte pilote G3 « Juge augmenté » (capacité de traitement)

**Statut : NON DÉMARRÉ / BLOQUÉ.** À compléter et signer par CSPJ / MJ / DSI / DAJ / superviseurs. Ce document n'autorise aucun traitement de données réelles tant que les conditions d'entrée ne sont pas vérifiées.

## 1. Objectif du pilote
Mesurer le gain réel apporté par MIZAN sur des flux à fort volume, en mode **aide à la décision uniquement**, sans intégrer ni perturber Mahakim.

**Hypothèse à mesurer (pas une promesse) :** réduction du temps de préparation documentaire sur les flux ciblés, avec 0 citation inventée et 100 % d’exports revus humainement.

## 2. Périmètre (à figer)

| Paramètre | Valeur (à renseigner) |
|---|---|
| Site pilote (1) | `________________________` (juridiction / greffe) |
| Contentieux (1–2) | `________________________` |
| Flux ciblés (2-3 max) | ☐ Intake/classement pièces + OCR  ☐ Synthèse/chronologie de dossier  ☐ Recherche texte/version à date des faits + citation vérifiée |
| Volume | `___` dossiers / `___` semaines |
| Période | du `____` au `____` |
| Mode d’intégration | **À côté de Mahakim** (pas d’écriture). Lien par n° affaire saisi manuellement. Export importé manuellement dans Mahakim. |
| Données | ☐ synthétiques (pré-pilote) ☐ réelles autorisées (pilote G3) — *réelles seulement si E1–E8 vérifiées* |
| Superviseur métier | `________________________` |
| Référent DSI | `________________________` |
| Référent DAJ / corpus | `________________________` |

## 3. Conditions d’entrée (GO avant données réelles) — E1–E8

| # | Condition | Preuve | OK |
|---|---|---|---|
| E1 | Corpus officiel autorisé importé `VERIFIED_OFFICIAL` (BO/jurisprudence Cour de cassation/textes MJ), manifest+SHA-256, validateurs DAJ | registre pack + `GET /api/sources` | ☐ |
| E2 | SSO institutionnel actif, `dev` désactivé, mapping rôles/juridiction/chambre/scellés testé | tests `GET /api/me` | ☐ |
| E3 | Environnement DSI souverain : Postgres, migrations, sauvegarde/restauration, volumes chiffrés | rapport DSI | ☐ |
| E4 | OCR `fra,ara` installé hors ligne, test sur échantillon de scans autorisés | rapport qualité OCR | ☐ |
| E5 | Juridiction/contentieux/dossiers autorisés et superviseurs désignés | décision écrite | ☐ |
| E6 | Procédure incident/confidentialité/remontée (DSI + CNDP/SSI) connue | procédure signée | ☐ |
| E7 | Seuils DSI convenus (latence, disponibilité, RPO/RTO) | annexe DSI | ☐ |
| E8 | Charte d’usage « aide à la décision uniquement » signée par les utilisateurs pilotes | signatures §8 | ☐ |

**Stop rule :** une case non cochée = pas de données réelles. Pré-pilote synthétique autorisé pour formation.

## 4. Rôles (pilote)

| Rôle | Fait | Ne fait pas |
|---|---|---|
| Greffier | importe pièces, lance OCR, relit, complète checklist | approuve/exporte seul sans revue ; ne décide pas |
| Juriste / rédacteur | recherche, chronologie, brouillon, citations | approuve son propre brouillon |
| Magistrat superviseur | contrôle, demande correction, **décide**, approuve (si distinct du rédacteur) | n’utilise pas MIZAN comme décision automatique |
| Validateur DAJ | valide corpus/versions/règles | ne certifie pas la conformité CNDP/SSI |
| Référent DSI | déploie, surveille, sauvegarde, contrôle egress | n’accède pas au contenu sans habilitation |
| Observateur qualité | mesure les temps/erreurs sur fiche | n’intervient pas dans le fond |

## 5. Protocole par dossier (session)

1. **Référencer** l’affaire : créer/ouvrir le dossier MIZAN avec le n° Mahakim (manuel).
2. **Intake** : déposer les pièces ; lancer OCR ; relire les passages `ocr_low_conf`/`ocr_failed` (pas de complétion silencieuse).
3. **Analyser** : générer inventaire + chronologie + contradictions candidates ; corriger les faits/événements.
4. **Fonder** : rechercher le texte ; fixer la date des faits ; consulter les versions candidates ; sélectionner la version (humain) ; noter l’incertitude.
5. **Rédiger** : brouillon + citations (source/version/span/date). Lancer le vérificateur.
6. **Revoir** : second habilité approuve ou rejette (motif). Si `ABSTAIN_*`/`REVIEW_REQUIRED` non résolu → pas d’export.
7. **Exporter** : export approuvé (manifeste+SHA-256) ; verser manuellement dans Mahakim ; consigner l’ID de versement.
8. **Clore** : vérifier audit `valid=True` ; remplir la fiche de mesure (§6).

## 6. Mesure (avant / après) — fiche par dossier

| Indicateur | Avant (process actuel) | Avec MIZAN | Preuve |
|---|---:|---:|---|
| Temps total préparation (min) | | | chronomètre / fiche |
| Temps intake/classement (min) | | | |
| Temps recherche texte/version (min) | | | |
| Temps rédaction/synthèse (min) | | | |
| Nb pièces / pages | | | |
| Pièces manquantes détectées | | | checklist |
| Citations utilisées | | | export |
| Citations vérifiées / abstentions | | | vérificateur |
| **Citations inventées** | n/a | **0 exigé** | relecture |
| Erreurs non détectées (relecture) | | | superviseur |
| Faux positifs (alerte inutile) | | | fiche |
| Export sans approbation | n/a | **0 exigé** | audit |
| Satisfaction utilisateur (1-5) | | | enquête |

**Mesure agrégée (hebdo, sans classement individuel) :** dossiers traités, temps médian, taux OCR revue, taux abstention, incidents, disponibilité.

## 7. Critères Go / No-Go

**Go vers extension (phase suivante)** si :
- 0 citation inventée, 0 accès interdit réussi, 0 sortie réseau externe, 0 export sans approbation.
- Gain de temps mesuré >= seuil convenu (à fixer avant démarrage) sur les flux ciblés.
- Taux d’adoption >= seuil convenu ; incidents de sécurité = 0.
- Audit vérifié `valid=True` à chaque fin de session.

**No-Go / arrêt immédiat** si : citation inventée présentée comme fondée ; fuite/confidentialité compromise ; accès hors périmètre réussi ; egress externe observé ; export non approuvé ; altération d’audit. (Conserver preuves, notifier DSI/DAJ/CSPJ/CNDP selon procédure.)

## 8. Signatures (obligatoires avant données réelles)

| Rôle | Nom | Signature | Date |
|---|---|---|---|
| Autorité judiciaire / CSPJ (périmètre) | | | |
| Ministère de la Justice (modernisation) | | | |
| DSI (environnement/sécurité) | | | |
| DAJ (corpus/règles) | | | |
| Superviseur métier pilote | | | |
| DPD/CNDP référent (AIPD cadrage) | | | |

**Annexes liées :** `docs/evidence/G3_METIER_PILOT_TEMPLATE.md` (fiche de saisie), `docs/ministere_ia/02_ARCHITECTURE_SOUVERAINETE_SECURITE_09-08.md`, `docs/ministere_ia/03_SPEC_INTERFACE_MAHAKIM_SSO.md`.
