# Test de transférabilité — doc2action

## 1. Protocole
- **Testeur** : _[prénom, filière]_ — n'a pas participé au projet.
- **Matériel remis** : `doc2action_workflow.json`, `README.md`, `CREDENTIALS.md`, `journal_entetes.csv`, `annonce_test.pdf`. Aucune aide orale pendant le test.
- **Machine du testeur** : _[OS, n8n via npx ou Docker]_
- **Objectif** : à partir des documents seuls, installer n8n, importer le workflow, créer les credentials, déposer `annonce_test.pdf` et voir les échéances dans son propre Google Calendar et son propre Sheet.
- **Mesures** : temps total, temps par étape, blocages, questions posées, résultat obtenu.

## 2. Résultats

| Étape | Temps | Réussi ? | Blocage ou remarque |
|---|---|---|---|
| Installer et lancer n8n | | | |
| Importer le workflow | | | |
| Clé Gemini (Header Auth) | | | |
| Client OAuth Google (console Cloud) | | | |
| Credentials Sheets + Calendar | | | |
| Préparer le Google Sheet | | | |
| Exécution avec `annonce_test.pdf` | | | |
| **Total** | | | |

Résultat final : _[nombre d'événements créés, lignes du journal, erreurs rencontrées]_

## 3. Réflexion
_À compléter après le test. Pistes :_
- **Ce qui a bien marché** : import du JSON, aucune dépendance à installer, document de test fourni…
- **Points de friction** : la configuration OAuth Google est souvent l'étape la plus longue (écran de consentement, utilisateurs de test, URI de redirection).
- **Améliorations apportées après le test** : _[ex : capture d'écran ajoutée au README, précision sur l'URI de redirection…]_
- **Limites** : PDF scannés non gérés, quota Gemini gratuit, jetons OAuth qui expirent au bout de 7 jours en mode test.
- **Conclusion** : _[l'automatisation est-elle transférable en moins de X minutes par une personne non initiée ?]_
