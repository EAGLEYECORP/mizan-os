# G3 — Charte de cadrage du pilote métier supervisé

**Statut : NON COMMENCÉ / BLOQUÉ. Aucun pilote n'a été réalisé. À compléter et
signer par les autorités et les professionnels ; ce document ne constitue pas une
preuve de conformité, d'homologation ou de préparation au déploiement national.**

Références : `docs/PLAN_GOUVERNEMENT.md` §4 (W4) et §5 (critères G3),
`docs/DOSSIER_SAISINE.md` (B-01…B-16 / D1–D8), `docs/evidence/G3_METIER_PILOT_TEMPLATE.md`
(feuille de saisie des résultats), `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`
(preuves synthétiques déjà enregistrées).

## 1. Conditions d'entrée (à vérifier une par une avant tout dossier réel)

| # | Condition | Référence de preuve à produire | Vérifiée (oui/non) |
|---|---|---|---|
| E1 | Corpus normatif autorisé importé en `VERIFIED_OFFICIAL`, avec manifeste, empreintes et validateurs DAJ | D1 / B-01 ; `POST /api/packs/verify`, `POST /api/packs/import`, `GET /api/sources` | ☐ |
| E2 | SSO institutionnel actif ; `MIZAN_AUTH_MODE=dev` désactivé ; mappage rôles/juridictions/chambres/scellés validé | D2 / B-02 ; `GET /api/me` sur profils de test réels | ☐ |
| E3 | Environnement DSI souverain vérifié : Docker + PostgreSQL 16, migrations, `tsvector`/GIN, sauvegarde/restauration | D4 / B-04 ; `docs/evidence/COMPOSE.md` renseigné | ☐ |
| E4 | OCR `fra,ara` hors ligne réceptionné sur un jeu de scans autorisés ; taux `ocr_low_conf` / `ocr_failed` observé | D4 / B-05 ; journal d'ingestion | ☐ |
| E5 | Juridictions, contentieux, dossiers autorisés et superviseurs désignés par l'autorité judiciaire | D5 / B-10 ; acte de désignation | ☐ |
| E6 | Procédure d'incident et de remontée (DSI + CNDP/SSI) connue des superviseurs | D6 / B-07, B-08 ; procédure signée | ☐ |
| E7 | Seuils de service DSI convenus (latence, reprise, débit OCR, taux d'abstention) pour l'interprétation des mesures | D7 ; `docs/PLAN_GOUVERNEMENT.md` §6 | ☐ |
| E8 | Position du dépôt v0.2.0 tranchée (migration ou socle propre retenu) | D8 / B-06 | ☐ |

**Règle d'arrêt :** si une seule case E1–E8 est non vérifiée, le pilote avec
données réelles ne démarre pas. Les répétitions sur données synthétiques restent
autorisées pour la formation, sans jamais être comptées comme résultats G3.

## 2. Périmètre figé (à remplir avant la première session)

| Paramètre | Valeur à renseigner |
|---|---|
| Juridiction(s) / greffe(s) | `________________________________________` |
| Contentieux autorisés (1–2) | `________________________________________` |
| Référence du corpus approuvé et des versions en vigueur | `________________________________________` |
| Référence de la décision D1 (licence + validateurs DAJ) | `________________________________________` |
| IdP, profils de test et mappage des habilitations | `________________________________________` |
| Jeu de dossiers réels autorisés (identifiants, volume, langues) | `________________________________________` |
| Dates, durée et superviseur métier | `________________________________________` |
| Référent DSI et référent audit | `________________________________________` |
| Intégration MAHAKIM / KHADAMAT | ☐ absente du périmètre ☐ autorisée (réf. `______`) |

Le principe directeur reste inchangé : le produit **assiste** la recherche
documentaire et la préparation des dossiers ; il ne rend pas de décision, ne
prédit pas de jugement et ne classe pas les magistrats.

## 3. Rôles et séparation des responsabilités pendant le pilote

| Rôle | Actions autorisées | Interdictions contrôlées |
|---|---|---|
| Greffier / juriste habilité | Créer un dossier, déposer une pièce autorisée, relire l'OCR, préparer un projet avec citations | Approuver ou exporter ; lire d'autres juridictions, chambres ou dossiers scellés |
| Magistrat habilité (droit élevé) | Consulter, soumettre à revue, approuver une revue **autre que la sienne**, exporter | Exporter sans approbation humaine enregistrée ni citations toutes `VERIFIED` |
| Validateur DAJ | Approuver sources/versions et décisions de revue ; nommer les réviseurs | Se substituer au juge ou à la CNDP/SSI |
| Auditeur | Vérifier la chaîne d'audit (`GET /api/audit/verify`, `scripts/verify_audit.py`) | Lire le contenu nominatif des dossiers |
| DSI / administrateur technique | Exploiter, sauvegarder, superviser | Accéder au contenu par privilège technique ; introduire des sorties réseau externes |

La séparation des tâches est appliquée par le code (`decide_review` refuse
l'auto-approbation et tout dossier contenant une citation non `VERIFIED`) ; elle
doit être **re-éprouvée** avec les identités réelles du pilote.

## 4. Protocole d'une session supervisée

1. Authentification via l'IdP institutionnel ; vérifier `GET /api/me` (aucun en-tête de développement).
2. Création ou ouverture d'un dossier autorisé ; dépôt d'une pièce réelle autorisée (`POST /api/cases`, ingestion).
3. Relecture humaine de l'OCR : confirmer la provenance, les empreintes, la confiance ; toute pièce `ocr_failed` ou `ocr_low_conf` est isolée et signalée, jamais complétée automatiquement.
4. Recherche bilingue sur le corpus `VERIFIED_OFFICIAL` uniquement ; une éventuelle recherche `ORIENTATION` ne produit aucune citation recevable (`ABSTAIN_ORIENTATION_NOT_AUTHORITY`).
5. Consultation des versions candidates par date des faits : le système expose l'incertitude (`REVIEW_REQUIRED`) sans choisir automatiquement la version applicable ; le professionnel tranche.
6. Rédaction du projet avec passages source, hash, date des faits et domaine ; lecture du statut du vérificateur indépendant par citation (`VERIFIED`, `REVIEW_REQUIRED`, `ABSTAIN_MISSING_SOURCE`).
7. Soumission à revue ; approbation par une **autre** personne habilitée ; tout refus ou abstention est consigné.
8. Export uniquement après approbation : le paquet contient la provenance complète, le dossier de revue, l'approbateur, une empreinte SHA-256 et la mention de données réelles autorisées / périmètre pilote.
9. Vérification de la chaîne d'audit à la fin de la session (`scripts/verify_audit.py` → `valid=True`) et contrôle de l'absence de sortie réseau externe.
10. Remplissage d'une ligne dans `docs/evidence/G3_METIER_PILOT_TEMPLATE.md` (rôle, tâche, résultat observé, temps mesuré, anomalie).

## 5. Protocole de mesure (seuils à convenir avec la DSI et la DAJ)

| Indicateur | Définition opérationnelle | Modalité | Seuil de réception |
|---|---|---|---|
| Références inventées | Nombre d'articles, décisions ou dates non rattachés à une source vérifiée | Relecture systématique des projets et exports | **0** (critère G3) |
| Citations rattachées | Part des citations `VERIFIED` avec source/version/passage/date cohérents | Vérificateur + relecture DAJ | **100 %** des exports (critère G3) |
| Accès interdit réussi | Toute lecture hors juridiction, chambre, scellé ou rôle | Journal d'audit + tentatives de test supervisées | **0** (critère G3) |
| Sortie réseau externe | Toute connexion sortante en mode souverain | Garde-fou applicatif + contrôle réseau DSI | **0** (critère G3) |
| Approbation avant export | Part des exports avec approbation humaine distincte enregistrée | Dossier de revue + audit | **100 %** (critère G3) |
| Erreurs non détectées | Erreurs de contenu laissées passer par le produit sur dossiers relus | Relecture métier indépendante, méthode documentée | **À convenir** (mesurer, non estimer) |
| Faux positifs | Alertes, contradictions ou citations erronées signalées à tort | Registre d'anomalies de session | **À convenir** |
| Temps par dossier / gain | Durée réelle observée par tâche, comparée à la procédure actuelle | Feuille de session, superviseurs | **À convenir** (hypothèse 2–3 h/jour non validée) |
| Taux `ABSTAIN_MISSING_SOURCE` / `REVIEW_REQUIRED` | Fréquence des abstentions et revues sur cas réels | Statistiques agrégées, sans classement individuel | **À convenir** avec la DAJ |
| Taux `ocr_low_conf` / `ocr_failed` | Part des pièces nécessitant relecture ou échec OCR | Journal d'ingestion | **À convenir** avec la DSI |

## 6. Critères d'arrêt immédiat et conduite à tenir

Arrêt immédiat du pilote, conservation de la chaîne d'audit et notification
DAJ + DSI + superviseur en cas de :
- référence inventée ou citation présentée comme autorité alors qu'elle est `ORIENTATION` ;
- accès réussi à un dossier scellé ou hors périmètre ;
- export sans approbation humaine distincte ;
- sortie réseau externe observée en mode souverain ;
- complétion silencieuse d'un passage illisible ou masquage d'un `ocr_failed` ;
- vérification d'audit en échec (`valid=False`) ou altération de pièce ;
- incident de confidentialité ou anomalie de conservation.

Aucune mesure ne peut être « corrigée » en effaçant le journal : la chaîne est
append-only ; l'incident est documenté et transmis aux autorités compétentes.

## 7. Critères de sortie vers G4

- Toutes les cases de `docs/evidence/G3_METIER_PILOT_TEMPLATE.md` cochées et
  chiffres réels renseignés (erreurs non détectées, faux positifs, temps/dossier).
- Quatre signatures métier/DAJ/DSI apposées sur le modèle G3.
- Décision écrite du comité de pilotage : poursuite vers G4, correction, ou arrêt.
- **Aucune** mise en production avant G4 signé (DPIA/CNDP, SSI/homologation,
  DAJ/CSPJ, audit indépendant, exercice de reprise, politique de conservation éprouvée).

## 8. Signatures (à remplir par les professionnels et les autorités)

- Greffier / juriste superviseur : `__________________` Date : `________`
- Magistrat superviseur : `__________________` Date : `________`
- Représentant DAJ : `__________________` Date : `________`
- Représentant DSI : `__________________` Date : `________`

Jusqu'à ces signatures, **G3 reste BLOQUÉ** et aucun résultat de pilote ne peut
être annoncé.

### ملخص عربي

ميثاق التجريب المهني المُشرَف (G3): لا يبدأ إلا بعد تحقق 8 شروط دخول (E1–E8)
تشمل corpus رسمي مرخّص، هوية موحدة، بيئة DSI سيادية، OCR حقيقي، وتحديد نطاق
التجريب. يحدّد بروتوكول الجلسة، أدوار الفصل بين المهام، مؤشرات القياس (صفر مراجع
مخترعة، 100% اقتباسات موثّقة، صفر وصول ممنوع، صفر اتصال خارجي، قياس الأخطاء
والوقت بدل افتراضه)، ومعايير الإيقاف الفوري. **لم يبدأ التجريب بعد**، وتبقى G3
محظورة إلى حين التوقيعات المبينة أعلاه.
