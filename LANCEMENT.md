# Lancer SAHub + n8n (Windows)

Guide pas à pas pour relancer tout le projet les jours suivants : **SAHub** (backend FastAPI + frontend Next.js), qui sert de point d'entrée des documents, et **n8n** (workflow `doc2action`), qui est la couche « actions » reprenant la logique LifeOS.

```
Professeur → SAHub (dépôt + « Analyser » : extraction + classification Gemini)
          → webhook n8n → Gemini (échéances + citation) → validation LifeOS
          → Google Sheets + Google Calendar + retour à SAHub (/echeances)
```

Il faut **3 terminaux** ouverts en même temps : backend, frontend et n8n.

---

## 1. Prérequis (une seule fois)

| Outil | Version | Vérifier |
|---|---|---|
| Python | 3.11 ou plus (testé avec 3.13) | `python --version` |
| Node.js | 20 ou plus (testé avec 24) | `node --version` |
| n8n | 2.x (testé avec 2.18.5) | `npx n8n --version` |
| Compte Google | Sheets + Calendar, client OAuth créé | voir [n8n/CREDENTIALS.md](n8n/CREDENTIALS.md) |
| Clé Gemini | Google AI Studio | voir [n8n/CREDENTIALS.md](n8n/CREDENTIALS.md) |

Première installation :
```powershell
cd C:\Users\<vous>\...\SAHub
# Backend
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env        # puis remplir .env (section 5)
.venv\Scripts\python seed.py  # crée les comptes et modules de démo
cd ..
# Frontend
npm install
# n8n (installation globale, optionnelle : npx n8n marche aussi sans)
npm install -g n8n@2
```

---

## 2. Backend SAHub (terminal 1, port 8000)

```powershell
cd ...\SAHub\backend
.venv\Scripts\activate
uvicorn app.main:app --reload --port 8000
```
- C'est prêt quand le terminal affiche `Application startup complete`. La documentation de l'API est sur http://127.0.0.1:8000/docs.
- **Utilisez `.venv`, pas `venv`** : le dossier `backend\venv` est un ancien environnement qui n'a pas toutes les dépendances (voir le dépannage).
- Les tables de la couche actions (`actions`, `personal_sources`, `action_states`) sont créées automatiquement au démarrage si elles n'existent pas. Votre base `data\sahub.db` est déjà sous Alembic (révision `add_actions_table`) : après une future migration, lancez `.venv\Scripts\alembic upgrade head`.

## 3. Frontend SAHub (terminal 2, port 3000)

```powershell
cd ...\SAHub
npm run dev
```
Ouvrez ensuite http://localhost:3000. Le frontend appelle l'API sur `http://localhost:8000` (modifiable avec `NEXT_PUBLIC_API_BASE_URL`).

## 4. n8n (terminal 3, port 5678)

```powershell
$env:GENERIC_TIMEZONE = "Africa/Casablanca"
npx n8n
```
- Attendez la ligne `Activated workflow "doc2action – …"` : avant, le webhook répond 404.
- Ouvrez http://localhost:5678 et connectez-vous avec le compte propriétaire n8n.

**La première fois seulement :**
1. **Importez le workflow** (depuis la racine du dépôt) avec `npx n8n import:workflow --input=n8n\doc2action_workflow.json`, ou dans l'interface via *Import from File*. L'id fixe `doc2action0001` évite les doublons si vous réimportez.
2. **Créez les credentials** et sélectionnez-les dans les nœuds (détail dans [n8n/CREDENTIALS.md](n8n/CREDENTIALS.md)) :
   - **Header Auth « Gemini »** : `x-goog-api-key` = votre clé Gemini, dans le nœud `Gemini – classer et extraire` ;
   - **Header Auth « doc2action token »** : `X-Doc2action-Token` = le même secret que `N8N_WEBHOOK_TOKEN`, dans les nœuds `Webhook SAHub` et `Renvoyer les actions à SAHub` ;
   - **Google Sheets OAuth2**, dans le nœud `Journal Google Sheets`, avec l'URL de votre Sheet (onglet `Journal`) ;
   - **Google Calendar OAuth2**, dans le nœud `Créer l'événement Google Calendar` (champ Calendar en mode *From list*).
3. **Publiez** le workflow avec le bouton *Publish* en haut à droite (ou `npx n8n publish:workflow --id=doc2action0001`, puis redémarrez n8n). Sans publication, l'URL `/webhook/doc2action` n'existe pas.

---

## 5. Variables `backend\.env`

Ne commitez jamais `.env`. Le modèle complet se trouve dans [backend/.env.example](backend/.env.example).

| Variable | Exemple | Rôle |
|---|---|---|
| `GEMINI_API_KEY` | *(votre clé, commence par `AIza` ou `AQ.`)* | Classification des documents par SAHub |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Modèle principal |
| `GEMINI_FALLBACK_MODELS` | `gemini-2.5-flash,gemini-2.5-flash-lite` | Modèles de secours (surcharge 503/429) |
| `SECRET_KEY` | *(chaîne longue et aléatoire)* | Signature des jetons de connexion SAHub |
| `N8N_WEBHOOK_URL` | `http://localhost:5678/webhook/doc2action` | Où SAHub envoie les documents classés (vide = intégration désactivée) |
| `N8N_WEBHOOK_TOKEN` | *(secret partagé)* | En-tête `X-Doc2action-Token`, identique au credential n8n « doc2action token » |
| `SAHUB_PUBLIC_URL` | `http://localhost:3000` | Liens vers SAHub dans le Sheet et l'agenda |
| `SAHUB_API_URL` | `http://127.0.0.1:8000` | Adresse où n8n renvoie les actions (gardez `127.0.0.1`) |

Après toute modification de `.env`, redémarrez le backend.

## 6. Comptes de démo (créés par `seed.py`)

| Rôle | Email | Mot de passe |
|---|---|---|
| Étudiant | `etudiant@demo.com` | `demo123` |
| Professeur | `professeur@demo.com` | `demo123` |
| Administrateur | `admin@demo.com` | `demo123` |

Le compte n8n est séparé : c'est le compte propriétaire créé dans n8n lui-même.

---

## 7. Scénario de démo (5 minutes)

Avant de commencer : les 3 terminaux tournent, n8n affiche `Activated workflow`, et le Sheet et l'agenda sont ouverts dans le navigateur.

1. **Connexion** (30 s) : sur http://localhost:3000, connectez-vous avec `professeur@demo.com` / `demo123`.
2. **Dépôt** (1 min) : allez dans **Dépôts et traitements**, déposez `n8n\annonce_test.pdf`, puis cliquez sur **Analyser avec l'IA**. SAHub extrait le texte et classe le document dans le module *IA Generative Textuelle*. SAHub refuse un fichier déjà présent (doublon) : si `annonce_test.pdf` a déjà été déposé, supprimez l'ancien document ou utilisez un autre PDF.
3. **n8n au travail** (20 s) : dans n8n, l'onglet *Executions* montre l'exécution venue du webhook : Gemini, puis validation, puis Sheets, Calendar et retour à SAHub.
4. **Échéances dans SAHub** (1 min) : ouvrez **Échéances** dans le menu. Les 4 échéances s'affichent, triées par date : réunion du 03/12 à 14:30, TD2 du 04/12 à 18:00, carte d'étudiant le 12/12, examen du 12/12 à 09:00. Chacune porte sa priorité en couleur et le badge *Vérifiée*. Cochez « fait » sur l'une d'elles. Ouvrez ensuite le document source (lien sous l'échéance) : la section **Échéances détectées** montre les citations exactes. Le **tableau de bord** affiche les 3 prochaines échéances.
5. **Agenda et journal** (1 min) : Google Calendar contient 3 événements. Leur description donne la citation et le lien vers le document SAHub, et l'information sans date n'y figure pas. Le Sheet `Journal` contient 4 lignes avec `resource_id` et `lien_sahub`.
6. **Côté étudiant : la partie LifeOS** (2 min, à ajouter si vous avez le temps) :
   - Déconnectez-vous, puis connectez-vous avec `etudiant@demo.com` / `demo123`.
   - Dans **Mon espace**, choisissez « Message WhatsApp » et collez un extrait de discussion de classe, par exemple : « le rapport de Computer Vision est à rendre vendredi prochain avant 23h59 », « contrôle de Big Data le 10/12/2026 à 9h », « réunion demain 14h ».
   - Cliquez sur **Extraire les échéances**. Une échéance à date relative (« vendredi prochain », « demain ») est calculée par le code de LifeOS, puis mise **à vérifier** : validez-la ou rejetez-la.
   - **Mon planning** montre les créneaux de travail de 1 h 30 placés avant chaque échéance, les conflits et le score « dans les temps ». **Exporter mon agenda (.ics)** télécharge un fichier à importer dans n'importe quel agenda.
   - Ces sources et échéances sont privées : un autre étudiant ne les voit pas, et la case « fait » est personnelle.
7. **Message à faire passer** (1 min) : l'IA propose, des règles déterministes vérifient. Une citation absente du texte ou une confiance inférieure à 0,6 donnent une action « à vérifier », qui n'est jamais ajoutée à l'agenda ni au planning.

Variante sans SAHub : le formulaire du workflow n8n (nœud `Formulaire de dépôt`) accepte directement un PDF, un PDF scanné, une photo de l'annonce ou un texte collé. Les actions vont alors dans le Sheet et l'agenda, mais pas dans SAHub.

**Montrer le workflow au professeur** (2 min) : ouvrez `doc2action – documents → actions traçables` dans n8n. Les cadres colorés numérotés ① à ⑥ suivent le parcours, et chaque nœud porte une courte légende. Ouvrez l'onglet *Executions*, puis cliquez sur la dernière exécution : le chemin réellement suivi s'affiche en vert. Pour montrer l'anti-doublon, redéposez le même fichier : aucun nouvel événement n'apparaît dans l'agenda.

---

## 8. Dépannage (erreurs déjà rencontrées)

| Symptôme | Cause | Solution |
|---|---|---|
| Clé Gemini commençant par `AQ.` jugée « invalide » | Ce n'est pas une erreur : les nouvelles clés AI Studio commencent par `AQ.` | Gardez-la. Testez-la avec `backend\.venv\Scripts\python scripts\test_gemini.py`. |
| Gemini **401** / `API key not valid` | La clé est mal copiée (espaces, guillemets) ou révoquée | Recopiez-la dans `.env` (SAHub) et dans le credential n8n, puis redémarrez le backend. |
| Gemini **503** `UNAVAILABLE` / **429** | Modèle surchargé ou quota gratuit atteint | SAHub bascule tout seul sur `GEMINI_FALLBACK_MODELS` et le nœud n8n réessaie 4 fois. Sinon, attendez 1 minute ou passez `GEMINI_MODEL` à `gemini-2.5-flash`. |
| Gemini **404** | Le nom du modèle n'existe pas | Corrigez `GEMINI_MODEL` (SAHub) ou `MODEL` (nœud `Construire la requête Gemini`). |
| `ModuleNotFoundError` (fastapi, dateparser…) au lancement | Vous utilisez `backend\venv` au lieu de `backend\.venv` | `.venv\Scripts\activate`, ou `.venv\Scripts\pip install -r requirements.txt`. Le prompt doit afficher `(.venv)`. |
| `No module named 'app'` avec pytest | Pytest lancé hors de `backend` | `cd backend`, puis `.venv\Scripts\python -m pytest`. |
| Google : `invalid_grant` / `Token has been expired or revoked` dans les nœuds Sheets ou Calendar | En mode « Test » de l'écran de consentement, Google expire les jetons OAuth **au bout de 7 jours** | Dans n8n, ouvrez les credentials Google Sheets et Calendar, puis cliquez à nouveau sur **Sign in with Google**. |
| Google : `access_denied` / « accès bloqué » | Le compte Google n'est pas dans les *Test users* | Console Google Cloud → écran de consentement OAuth → *Test users* → ajoutez le compte. |
| Webhook n8n **404** `"POST doc2action" is not registered` | Workflow non publié, ou n8n en cours de démarrage | Publiez le workflow et attendez `Activated workflow`. |
| Webhook n8n **403** `Authorization data is wrong!` | `N8N_WEBHOOK_TOKEN` différent du credential « doc2action token » | Remettez la même valeur des deux côtés, puis redémarrez le backend. |
| Backend : `n8n injoignable … (ReadTimeout / ConnectError)` | n8n arrêté ou pas encore prêt | Sans gravité : le document reste classé. Relancez « Analyser » quand n8n est prêt. |
| Backend : `N8N_WEBHOOK_URL vide` | Variable absente de `.env` | Ajoutez les variables de la section 5. |
| Nœud `Renvoyer les actions à SAHub` : *The service refused the connection* | Backend arrêté, ou URL de retour en `localhost` (n8n tente l'IPv6 `::1`) | Lancez le backend et gardez `SAHUB_API_URL=http://127.0.0.1:8000`. |
| Page 404 ou mauvaise application sur http://localhost:3000 | Une autre application Next.js (par exemple `C:\dev\AgentFlow\web`) occupe déjà le port 3000, et SAHub démarre alors sur 3001 | Arrêtez l'autre application, puis relancez `npm run dev` dans `SAHub`. Le terminal doit afficher `Local: http://localhost:3000`. |
| `OPTIONS … 400 Bad Request` dans le terminal du backend | Le frontend tourne sur un port absent de `ALLOWED_ORIGINS` (3001 par exemple) | Relancez le frontend sur le port 3000, ou ajoutez l'origine à `ALLOWED_ORIGINS`. |
| « Not authenticated » après un changement de port ou au bout d'une heure | Le jeton de connexion est stocké par adresse (port) et expire après `ACCESS_TOKEN_EXPIRE_MINUTES` | Reconnectez-vous. L'application vous renvoie désormais d'elle-même vers la page de connexion. |
| Mon espace : source « Erreur » | Gemini est indisponible (503/429) ou la clé est invalide | Cliquez sur **Réessayer** sur la source. Pour une clé invalide, voir plus haut. |
| Rien dans `/echeances` après l'analyse | Le workflow n'a pas tourné ou a échoué | Regardez l'onglet *Executions* de n8n : le nœud en rouge donne la raison. |
| Mot de passe n8n oublié | — | Arrêtez n8n, sauvegardez `%USERPROFILE%\.n8n\database.sqlite`, lancez `npx n8n user-management:reset` (workflows et credentials conservés), puis relancez n8n et recréez le compte. |
| Événements en double dans l'agenda | Le même document a été analysé plusieurs fois | Supprimez les doublons dans Google Calendar. SAHub, lui, ne duplique pas les échéances. |
