# Registre des credentials et des variables — doc2action

> ⚠️ Ne jamais commiter de vraie clé ni de secret OAuth dans le dépôt. Les credentials sont stockés chiffrés dans n8n, pas dans le fichier JSON exporté.

## 1. Vue d'ensemble

| # | Service | Utilisé par le nœud | Type d'identifiant n8n | Droits requis | Gratuit ? |
|---|---|---|---|---|---|
| 1 | Google Gemini API | `Gemini – classer et extraire`, `Gemini – lire l'image (OCR)`, `Gemini – modèle de secours` | **Header Auth** | appel de `generateContent` (clé API AI Studio) | Oui (quota gratuit) |
| 4 | Jeton SAHub ↔ n8n | `Webhook SAHub` (vérification) et `Renvoyer les actions à SAHub` (envoi) | **Header Auth** « doc2action token » : Name `X-Doc2action-Token`, Value = la même valeur que `N8N_WEBHOOK_TOKEN` dans `backend\.env` | secret partagé, choisi par vous | — |
| 2 | Google Sheets | `Journal Google Sheets`, `Journaliser l'erreur` | **Google Sheets OAuth2 API** | lecture et écriture des feuilles (`spreadsheets`) | Oui |
| 3 | Google Calendar | `Chercher l'événement dans l'agenda`, `Créer l'événement Google Calendar` (et `Lire les échéances à venir` du résumé) | **Google Calendar OAuth2 API** | lecture et création d'événements (`calendar.events`) | Oui |
| 5 | Gmail (optionnel) | `Envoyer par Gmail` (workflow résumé quotidien) | **Gmail OAuth2 API** | envoi d'e-mails (`gmail.send`) | Oui |
| — | Formulaire n8n | `Formulaire de dépôt` | aucun | — | — |

## 2. Variables et paramètres

| Nom | Où | Valeur par défaut | Rôle |
|---|---|---|---|
| `MODEL` | nœud `Construire la requête Gemini` | `gemini-2.5-flash` | Modèle Gemini principal (Google peut servir une version plus récente : voir la colonne `modele` du journal) |
| `MODEL` (OCR) | nœud `Construire la requête OCR` | `gemini-2.5-flash` | Modèle qui transcrit les photos et PDF scannés |
| Modèle de secours | nœud `Gemini – modèle de secours` → URL | `gemini-2.5-flash-lite` | Utilisé si le modèle principal échoue après 4 essais |
| `RAPPELS`, `COULEURS` | nœud `Garder les nouveaux événements` | voir README | Rappels (minutes avant) et couleur de l'événement selon le type |
| `CONFIANCE_MIN` | nœud `Valider les actions (logique LifeOS)` | `0.6` | Seuil de confiance en dessous duquel une action n'est pas planifiée |
| `MODULES` | nœud `Construire la requête Gemini` | liste des modules EMSI | Catégories possibles pour la classification |
| `TZ` | nœuds Code | `Africa/Casablanca` | Fuseau de résolution des dates |
| Fuseau du workflow | Workflow → Settings → Timezone | `Africa/Casablanca` | Heure des événements Calendar |
| URL du Google Sheet | nœuds `Journal Google Sheets` et `Journaliser l'erreur` → Document | *à renseigner* | Journal des actions et des erreurs |
| Nom de l'onglet | nœud `Journal Google Sheets` → Sheet | `Journal` | Onglet cible |
| Calendrier | nœud `Créer l'événement…` → Calendar | `primary` | Calendrier principal du compte |
| `GENERIC_TIMEZONE` | variable d'environnement Docker (optionnelle) | `Africa/Casablanca` | Fuseau par défaut de n8n |
| `N8N_WEBHOOK_URL` | `backend\.env` (SAHub) | `http://localhost:5678/webhook/doc2action` | Où SAHub envoie les documents classés (vide = intégration désactivée) |
| `N8N_WEBHOOK_TOKEN` | `backend\.env` (SAHub) | *à choisir* | Secret `X-Doc2action-Token`, identique au credential « doc2action token » |
| `SAHUB_API_URL` | `backend\.env` (SAHub) | `http://127.0.0.1:8000` | Adresse de retour des actions (envoyée à n8n dans `callback_url`) |
| `DESTINATAIRE`, `JOURS` | nœud `Paramètres` du résumé quotidien | *à renseigner*, `7` | Adresse qui reçoit le résumé, période couverte |

## 3. Créer les connexions sur une nouvelle machine

### 3.1 Clé Gemini (Header Auth)
1. Allez sur https://aistudio.google.com/apikey et cliquez sur **Create API key**. Les nouvelles clés commencent par `AQ.`, c'est normal.
2. Dans n8n : **Credentials → Add credential → Header Auth**.
   - **Name** : `x-goog-api-key`
   - **Value** : votre clé
   - Nom du credential : `Gemini API key`
3. Sélectionnez ce credential dans les **trois** nœuds Gemini : `Gemini – classer et extraire`, `Gemini – lire l'image (OCR)` et `Gemini – modèle de secours`.
4. Test rapide (PowerShell) :
   ```powershell
   $key = "VOTRE_CLE"
   $body = '{"contents":[{"parts":[{"text":"Reply only: OK"}]}]}'
   Invoke-RestMethod -Method Post -Uri "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent" -Headers @{ "x-goog-api-key" = $key } -ContentType "application/json" -Body $body
   ```
   Une erreur 503 indique une surcharge temporaire : la clé est acceptée. Une erreur 401 indique une clé invalide.

### 3.2 Client OAuth Google (commun à Sheets et Calendar)
1. Allez sur https://console.cloud.google.com/ et créez un projet (ex : `doc2action`).
2. Dans **APIs & Services → Library**, activez **Google Sheets API**, **Google Calendar API** et **Google Drive API** (cette dernière sert à choisir le fichier par URL ou par liste).
3. Dans **APIs & Services → OAuth consent screen** :
   - Type : **External** ; nom de l'application : `doc2action` ; email de support : le vôtre.
   - **Test users** : ajoutez le compte Gmail qui utilisera l'automatisation. Sans cela, Google refuse la connexion.
4. Dans **APIs & Services → Credentials → Create credentials → OAuth client ID** :
   - Type : **Web application**.
   - **Authorized redirect URI** : copiez l'URL affichée par n8n dans la fenêtre du credential, en général `http://localhost:5678/rest/oauth2-credential/callback`.
5. Copiez le **Client ID** et le **Client Secret**.

### 3.3 Google Sheets OAuth2 API
1. Dans n8n : **Credentials → Add credential → Google Sheets OAuth2 API**.
2. Collez le Client ID et le Client Secret, puis cliquez sur **Sign in with Google** et acceptez les autorisations.
3. Sélectionnez ce credential dans les nœuds `Journal Google Sheets` et `Journaliser l'erreur`, et collez l'URL du Sheet dans leur champ **Document**.

### 3.4 Google Calendar OAuth2 API
Même procédure que pour Sheets, avec le type **Google Calendar OAuth2 API**, puis sélectionnez-le dans les nœuds `Chercher l'événement dans l'agenda` et `Créer l'événement Google Calendar` (et `Lire les échéances à venir` du résumé quotidien).

### 3.4 bis Gmail OAuth2 API (résumé quotidien, optionnel)
1. Dans la console Google Cloud, activez aussi **Gmail API** (même projet, même client OAuth).
2. Dans n8n : **Credentials → Add credential → Gmail OAuth2 API**, collez le même Client ID et Client Secret, puis **Sign in with Google**.
3. Sélectionnez-le dans le nœud `Envoyer par Gmail` du workflow `doc2action – résumé quotidien par e-mail`.

### 3.5 Jeton SAHub ↔ n8n (Header Auth « doc2action token »)
1. Choisissez un secret long, par exemple en PowerShell :
   ```powershell
   [Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Maximum 256 }))
   ```
2. Dans `backend\.env` (SAHub), ajoutez `N8N_WEBHOOK_TOKEN=<ce secret>`.
3. Dans n8n : **Credentials → Add credential → Header Auth**.
   - **Name** : `X-Doc2action-Token`
   - **Value** : le même secret
   - Nom du credential : `doc2action token (X-Doc2action-Token)`
4. Sélectionnez ce credential dans **deux** nœuds : `Webhook SAHub` (*Authentication : Header Auth*) et `Renvoyer les actions à SAHub`.

## 4. Points de vigilance
- Le mode « Testing » de l'écran de consentement Google expire les jetons au bout de 7 jours : il suffit alors de cliquer à nouveau sur *Sign in with Google*.
- Le quota gratuit Gemini est limité. Le nœud HTTP réessaie automatiquement 4 fois avec 5 s d'attente, puis passe au modèle de secours. Une photo ou un PDF scanné consomme un appel de plus (OCR).
- Ne partagez pas la clé Gemini : chaque utilisateur crée la sienne (étape 3.1).
