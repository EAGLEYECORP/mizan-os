# MIZAN OS — Synthèse technique d'une page (décideurs)

**Date :** 2026-12-24 · **Version :** `v0.2.0-scaffold`, techniquement terminé sur données synthétiques ·
**Périmètre :** logiciel, documentation et preuves d'ingénierie uniquement.

## Ce qui est livré et vérifié

Un atelier documentaire bilingue FR/AR à **RTL natif** (3 volets : pièces et provenance, chronologie et rédaction, textes et versions), une API FastAPI typée (33 chemins / 37 opérations), des migrations SQLite et PostgreSQL, des workflows déterministes sur contenu non fiable, un contrôle d'accès **refus-par-défaut** (RBAC + ABAC, dossiers scellés, cloisonnement par juridiction/chambre), un journal d'audit **append-only chaîné** avec ancrage et vérification, un garde-fou de souveraineté interdisant les sorties réseau à l'exécution, et des scripts d'exploitation reproductibles.

Le modèle de sources sépare strictement :
- **`ORIENTATION`** (découverte, style LegiMaroc) : `authoritative=false`, `citation_eligible=false`, statut `UNVERIFIED_ORIENTATION` ; toute tentative de citation s'abstient (`ABSTAIN_ORIENTATION_NOT_AUTHORITY`) et ne peut être approuvée.
- **`VERIFIED_OFFICIAL`** : source autorisée, versionnée et revue, importable depuis un **pack hors ligne** dont le `manifest.json` et chaque fichier sont vérifiés par SHA-256 ; corpus éditable uniquement par `daj_reviewer`.

Chaque citation porte système source, classe, date de version, méthode d'acquisition et statut de vérification. Un **vérificateur indépendant** contrôle source/version approuvées, empreinte du passage, correspondance exacte du texte et date des faits ; en cas de doute : `REVIEW_REQUIRED` ou `ABSTAIN_MISSING_SOURCE`. L'export exige une revue humaine distincte, une séparation des responsabilités, une habilitation élevée et inclut la provenance complète et le dossier d'approbation. **Zéro référence inventée** dans les parcours testés.

**Preuves enregistrées :** 50 tests Python (dont E2E sur socket réel, 5 cas limites nommés, séparation des sources), 5 tests frontend, build de production, banc de 50 000 dossiers synthétiques / 200 requêtes (p50 103,858 ms · p95 113,532 ms · p99 116,570 ms · 0 échec), sauvegarde/restauration SQLite avec sommes de contrôle, audit `valid=True`, G1 reproduit (8 tests, 14/14 questions). Détails : `docs/TECHNICAL_DONE.md`, `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`, `docs/evidence/TEST_REPORT.md`.

## Positionnement vis-à-vis de LegiMaroc

LegiMaroc (`sgg.gov.ma/legimaroc`, vérifié le 2026-12-24) est une source officielle **d'orientation** vers le Bulletin officiel : texte de page OCR susceptible d'erreurs, aucun état « en vigueur » ni version consolidée, aucune licence de masse trouvée. MIZAN OS est un **atelier de travail complémentaire** qui ne concurrence pas et ne republie pas LegiMaroc : il consommera, après autorisation écrite SGG + DAJ, des exports officiels versionnés et contrôlés par empreintes. Aucun texte de LegiMaroc n'est importé ; le blocage **B-01 reste ouvert**.

## Limites et décisions attendues

Toutes les données sont étiquetées `SYNTHETIC / SYNTHÉTIQUE / تركيبية`. Aucun texte de loi marocain réel, dossier réel, identité institutionnelle, secret de production ou appel réseau externe n'est inclus. **Aucune affirmation de conformité, de certification, d'homologation ou de préparation au déploiement national n'est faite.** Le gain de 2 à 3 h/jour reste une hypothèse à mesurer.

Le passage au pilote métier (G3) puis aux autorisations (G4) et au déploiement (G5) dépend des **16 blocages** (`docs/BLOCKED.md`) et des **8 décisions D1–D8** (`docs/PLAN_GOUVERNEMENT.md`) : corpus autorisé, SSO institutionnel, contrats d'interface, environnement DSI souverain (dont Docker/PostgreSQL, OCR `fra,ara`, KMS, pare-feu), périmètre pilote, saisines CNDP/SSI/DAJ/CSPJ, politique de conservation et seuils à convenir, sort du dépôt v0.2.0.

---

### ملخص تنفيذي من صفحة واحدة

منصة عمل وثائقي FR/AR بواجهة RTL أصيلة، مكتملة **تقنياً على بيانات تركيبية فقط**، تفرّق بدقة بين «التوجيه» غير القابل للاقتباس و«المصادر الرسمية الموثّقة» المستوردة من حزم دون اتصال تتحقق ببيان البصمات SHA-256، وتفرض abstention ومراجعة بشرية واعتماداً قبل أي تصدير. تحقّق 50 اختباراً خلفياً و5 اختبارات للواجهة وبنchmark 50 ألف ملف دون إخفاقات. ليغيمراك مصدر توجيه رسمي مُكمِّل وليس منافساً ولا رخصة corpus؛ العائق B-01 مفتوح. **لا يُدّى الامتثال أو الاعتماد أو الجاهزية الوطنية**؛ يبقى الانتقال إلى G3/G4/G5 رهناً بـ16 عائقاً و8 قرارات موثّقة في `docs/BLOCKED.md` و`docs/PLAN_GOUVERNEMENT.md`.
