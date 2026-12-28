# 01 — Note de cadrage « Juge augmenté » (MIZAN OS)

## 1. Finalité
Aider les acteurs judiciaires à absorber le volume (recherche jurisprudentielle + analyse de dossiers) en réduisant le temps de préparation documentaire, **sans jamais se substituer au magistrat**. MIZAN est un atelier de travail documentaire ; la décision reste humaine.

## 2. Périmètre fonctionnel (ce que fait / ne fait pas MIZAN)

| Besoin « juge augmenté » | Fonction MIZAN (livrée, synthétique) | Garde-fou |
|---|---|---|
| Recherche jurisprudentielle / textes | Recherche FR/AR (plein texte + référence exacte) sur corpus versionné ; comparaison des versions à une date des faits | Seules les sources `VERIFIED_OFFICIAL` (autorisées, versionnées, hashées) sont citables. LegiMaroc/SGG = **ORIENTATION** (non autorité, non citable). |
| Analyse de dossiers | Import de pièces, OCR, extraction de texte/spans (coordonnées + hash), inventaire, chronologie, contradictions candidates, checklist pièces manquantes | Résultats **candidats** déterministes ; contenu des pièces = donnée non fiable (jamais instruction) ; OCR bas/échec isolé, jamais complété silencieusement. |
| Aide à la rédaction | Brouillon lié à des citations (source, version, span, citation exacte, date des faits) ; vérificateur indépendant de citation | Une citation “VERIFIED” = support structurel (source/version/hash/date), **pas** vérité juridique. `ABSTAIN_*` / `REVIEW_REQUIRED` si non prouvé. |
| Assistance locale | Assistant offline **extractif** (sélection d’extraits littéraux de sources vérifiées, revérifiés) ; aucune génération, aucun appel externe | Réponse = extraits + citations ; abstention si date des faits manquante/incertitude. Pas d’avis juridique. |
| Traçabilité / export | Export uniquement après **approbation humaine** et séparation des tâches ; paquet = document + manifeste de provenance + revue/approbateur + SHA-256 | Interdiction technique d’export sans approbation ou avec citation non vérifiée. Audit append-only chaîné. |

**Hors périmètre (par conception) :** prédiction de jugement, scoring/profilage de personnes, classement de magistrats/agents, décision automatique, génération libre, scraping/ingestion non autorisée.

## 3. Principes non négociables (dossier ministre)
1. **Aide à la décision uniquement.** L’IA/le système ne se substitue jamais au pouvoir de décision du magistrat. L’humain valide, décide, signe.
2. **Souveraineté & confidentialité.** Données judiciaires sensibles : hébergement sécurisé souverain, aucun appel externe à l’exécution, contrôle d’accès strict, chiffrement/gestion des secrets, journalisation.
3. **Traçabilité des sources.** Chaque élément rattaché à une source identifiée (Bulletin officiel, jurisprudence Cour de cassation, corpus autorisé), versionnée, hashée (SHA-256), avec date d’effet et méthode de récupération.
4. **Conformité loi 09-08 (CNDP).** Minimisation, base légale, droits des personnes, sécurité, AIPD avant traitement réel (voir doc 02).
5. **Abstention par défaut.** Source manquante, version incertaine, OCR illisible, orientation non autorité ⇒ pas de citation, pas d’export “vérifié”.

## 4. Imbrication dans l’écosystème (complément, pas remplacement)

| Système / acteur | Rôle (source de vérité) | Imbrication MIZAN |
|---|---|---|
| **Mahakim / e-services (MJ)** | Gestion des affaires, actes/état procédural, services en ligne | MIZAN référence l’affaire par identifiant métier (`external_system`/`external_case_id`) et réinjecte un **export validé** (provenance+SHA-256) ; ne modifie jamais l’état procédural. |
| **S@J2 (CSPJ)** | Pilotage/statistiques de performance | MIZAN remonte des indicateurs **agrégés** (volumes, délais de traitement, backlog) ; aucun classement individuel. |
| **Corpus officiel (SGG/BO, Cour de cassation, DAJ)** | Textes/versions faisant autorité | Ingestion par **packs offline signés** (manifest + SHA-256, revue DAJ) => `VERIFIED_OFFICIAL`. LegiMaroc = découverte uniquement. |
| **IdP institutionnel (SSO)** | Identités/habilitations | OIDC/SAML (JWKS local), mapping rôle/juridiction/chambre/habilitation/scellés. Pas de comptes locaux en prod. |
| **DSI / SSI** | Infra, secrets, supervision, réseau | On-prem, KMS, egress fermé, SIEM, sauvegardes chiffrées/PRA. |
| **CSPJ / Ministère de la Justice** | Gouvernance métier & modernisation | Cadrage pilote, validation usages, charte d’utilisation. |
| **B2B LegalTech (cabinets/directions juridiques)** | Validation techno hors commande publique | Même noyau on-prem sur corpus autorisé (contrat) ; données isolées. |

## 5. Acteurs et parcours cibles (volume)
- **Greffier** : créer/relier un dossier (N° Mahakim), déposer pièces, lancer OCR, compléter la checklist, préparer le dossier.
- **Juriste / rédacteur** : rechercher texte/version à date des faits, assembler chronologie, rédiger le projet avec citations vérifiées.
- **Magistrat** : consulter synthèse/chronologie/sources, contrôler les citations, demander correction, **décider** ; approuver/rejeter la revue (distinct du rédacteur).
- **DAJ / validateur** : valider les sources/versions (packs) et les règles.
- **DSI / Auditeur** : exploiter, superviser, vérifier l’audit (sans accès contenu non justifié).

## 6. Flux « incontournable » (dans le travail réel)
1. **Recevoir** : ouvrir le dossier MIZAN lié à l’ID affaire Mahakim (ou création pilote) → pièces déposées.
2. **Comprendre** : OCR + indexation + chronologie/contradictions candidates + pièces manquantes.
3. **Fonder** : recherche FR/AR sur corpus officiel ; sélection version applicable à la date des faits (incertitude exposée).
4. **Rédiger** : brouillon + citations vérifiées ; assistant extractif local (optionnel) = extraits sourcés ou abstention.
5. **Contrôler** : vérificateur de citation + revue humaine (autre personne) ; corrections si `ABSTAIN/REVIEW_REQUIRED`.
6. **Livrer** : export approuvé (provenance+SHA-256) → versé au dossier Mahakim ; journal d’audit scellé.

## 7. Critères de succès (pilote)
- 0 citation inventée ; 100 % des exports avec approbation humaine distincte et citations vérifiées.
- 0 accès interdit réussi ; 0 sortie réseau externe ; 0 export sans revue.
- Gain de temps mesuré par dossier (avant/après, protocole doc 04) ; adoption > seuil convenu.
- Abstentions traitées (revue humaine), jamais contournées.

## 8. Limites assumées
Socle sur données synthétiques ; pas de corpus réel/SSO réel/intégration Mahakim réelle en l’état ; pas de valeur juridique ; chiffres de performance = banc synthétique, non engagement de capacité. La mise en production exige les décisions B-01…B-16 (doc 05).
