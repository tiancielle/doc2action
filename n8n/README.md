# doc2action — Documents hétérogènes → actions traçables

Automatisation n8n qui transforme un document (annonce, mail, syllabus en PDF) en **actions concrètes et traçables** :
l'IA générative classe le document par module, extrait les échéances (examens, rendus, réunions, tâches), puis le workflow
vérifie chaque action et l'enregistre dans **Google Sheets** (journal) et **Google Calendar** (événements).

**Problématique** : comment exploiter l'IA générative pour extraire, organiser et relier automatiquement des informations
issues de différents supports numériques, afin de générer des actions pertinentes, traçables et adaptées au contexte de l'utilisateur ?

Projet réalisé en binôme : fusion de **SAHub** (dépôt et classification de documents par l'IA) et de **LifeOS**
(Malak, extraction d'actions avec citation justificative et validation déterministe).

---

## 1. Schéma de l'architecture

Le workflow a **deux points d'entrée** qui rejoignent le même pipeline :
- **SAHub** (chemin principal) : un professeur dépose un document dans SAHub et clique sur « Analyser ». SAHub extrait le texte, classe le document par module avec Gemini, puis l'envoie au webhook n8n en tâche de fond. n8n renvoie ensuite les actions à SAHub, qui les affiche (page `/echeances`, page du document, tableau de bord).
- **Formulaire n8n** (autonome) : dépôt direct d'un PDF, sans SAHub. Les actions vont dans le Sheet et l'agenda, mais pas dans SAHub.

```mermaid
flowchart LR
    U["Professeur"] -->|"dépôt + « Analyser »"| S["SAHub (FastAPI)<br/>extraction du texte<br/>+ classification du module (Gemini)"]
    S -->|"POST /webhook/doc2action<br/>X-Doc2action-Token<br/>{resource_id, titre, module, texte, url}"| W["① Webhook SAHub<br/>(jeton vérifié par n8n)"]
    FO["① Formulaire n8n<br/>(PDF, sans SAHub)"] --> X["② Extraction du texte PDF"]
    W --> P["② Préparer le texte<br/>(texte déjà extrait)"]
    X --> C
    P --> C["③ Construction du prompt<br/>date du jour, fuseau, modules<br/>+ module déjà classé par SAHub"]
    C --> D["④ IA — Gemini API<br/>extraction des échéances<br/>(JSON structuré + citation)"]
    D --> E["⑤ Validation déterministe (LifeOS)<br/>citation, confiance ≥ 0,6,<br/>dates, priorité, doublons"]
    E -->|toutes les actions| F["⑥ Google Sheets<br/>journal (+ resource_id, lien_sahub)"]
    E -->|actions sûres et datées| H["⑥ Google Calendar<br/>événement + citation + lien SAHub"]
    E -->|"si venu de SAHub"| B["⑥ Retour à SAHub<br/>POST /api/v1/integrations/n8n/actions<br/>X-Doc2action-Token"]
    B --> V["⑦ SAHub : /echeances,<br/>page du document, tableau de bord"]
```

| Étape | Nœud n8n | Données entrantes → sortantes |
|---|---|---|
| ① Déclencheurs | `Webhook SAHub` (Webhook, Header Auth) **ou** `Formulaire de dépôt` (Form Trigger) | JSON `{resource_id, titre, module, texte, url, callback_url}` **ou** binaire `Document` |
| ② Traitement | `Préparer le texte (SAHub)` **ou** `Extraire le texte du PDF` + `Préparer le texte` | → `{text, source, origine, resource_id, lien_sahub, module_sahub, callback_url}` |
| ③ Préparation IA | `Construire la requête Gemini` | texte (+ module SAHub comme contexte) → prompt + schéma JSON (`responseSchema`) |
| ④ IA | `Gemini – classer et extraire` (HTTP Request) | prompt → `{module, resume, actions[{type, titre, date, heure, citation, confiance}]}` |
| ⑤ Validation | `Valider les actions (logique LifeOS)` | JSON IA → une ligne par action : `priorite`, `flags`, `statut`, `planifiable`, `debut`, `fin`, `resource_id`, `lien_sahub` |
| ⑥ Intégrations | `Journal Google Sheets`, `Planifiable ?`, `Créer l'événement Google Calendar`, `Regrouper pour SAHub`, `Renvoyer les actions à SAHub` | lignes du Sheet, événements du calendrier, et (chemin SAHub seulement) un seul `POST {resource_id, actions[]}` vers SAHub |
| ⑦ Résultat | — | échéances dans SAHub, dans l'agenda (rappels natifs) et dans le journal |

**Sécurité** : le même secret `X-Doc2action-Token` protège les deux sens. n8n le vérifie sur le webhook (credential Header Auth « doc2action token »), SAHub le vérifie sur la route de retour (`N8N_WEBHOOK_TOKEN`). Un appel sans le bon jeton reçoit 403 (n8n) ou 401 (SAHub).

**Non bloquant** : si n8n est arrêté ou si `N8N_WEBHOOK_URL` est vide, SAHub logge un avertissement et le document reste classé normalement.

**Idempotent** : si n8n renvoie deux fois les actions d'un document, SAHub ne crée pas de doublon (clé LifeOS : titre normalisé + jour) et garde l'état « fait ».

### Pourquoi c'est « traçable » et « fiable »
- Chaque action contient une **citation exacte** du document source. Le workflow vérifie qu'elle existe vraiment dans le texte (comparaison insensible à la casse, aux accents, aux espaces et aux apostrophes ou guillemets typographiques) : si l'IA l'a inventée, l'action est marquée `citation_absente_du_texte`, son statut passe à `a_verifier`, et elle **n'est pas ajoutée au calendrier**.
- De même, une action dont la **confiance est inférieure à 0,6** est marquée `confiance_faible` et `a_verifier`, et n'est pas ajoutée au calendrier. Seules les actions sûres (citation vérifiée et confiance ≥ 0,6) y sont ajoutées.
- Les dates relatives (« vendredi prochain ») sont résolues par l'IA à partir de la date du jour, puis **revérifiées** (format, date passée). Une échéance n'est « en retard » que si son jour est passé, ou si son heure explicite est passée.
- Une échéance avec heure devient un événement horaire ; une échéance sans heure devient un événement **journée entière**.
- Chaque ligne du journal garde la source, le module, la citation, la confiance et les flags.
- Les doublons sont éliminés : même titre, même jour et même module.

---

## 2. Environnement technique

| Élément | Version utilisée / recommandée |
|---|---|
| n8n | 2.x (testé avec 2.18.5) |
| Node.js (si installation `npx`) | 20 ou supérieur |
| Docker (alternative) | Docker Desktop récent |
| Système | Windows 11 (fonctionne aussi sous macOS et Linux) |
| IA | Google Gemini API, modèle `gemini-2.5-flash` (modifiable) |
| Services externes | Google Sheets, Google Calendar |
| Fuseau du workflow | `Africa/Casablanca` (réglé dans les paramètres du workflow) |

## 3. Dépendances
- **Aucune bibliothèque à installer** : tout utilise des nœuds intégrés à n8n (`Form Trigger`, `Extract From File`, `Code`, `HTTP Request`, `IF`, `Google Sheets`, `Google Calendar`).
- Les nœuds `Code` utilisent uniquement Luxon (`DateTime`, `$now`), déjà inclus dans n8n.
- Comptes nécessaires : un compte Google (Sheets + Calendar) et une clé API Gemini (gratuite sur Google AI Studio).

---

## 4. Installation

### 4.1 Lancer n8n
**Option A : npx** (Node.js 20+ requis)
```powershell
npx n8n
```
**Option B : Docker**
```powershell
docker volume create n8n_data
docker run -it --rm --name n8n -p 5678:5678 -e GENERIC_TIMEZONE=Africa/Casablanca -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n
```
Ouvrez ensuite http://localhost:5678 et créez le compte propriétaire local.

### 4.2 Importer le workflow
1. Dans n8n, ouvrez **Workflows**, cliquez sur **⋯**, puis **Import from File** et choisissez `doc2action_workflow.json`.
   En ligne de commande (depuis la racine du dépôt) : `npx n8n import:workflow --input=n8n\doc2action_workflow.json`. Le workflow a l'id fixe `doc2action0001` : réimporter le fichier met à jour le même workflow au lieu d'en créer un doublon.
2. Créez les 4 credentials décrits dans [CREDENTIALS.md](CREDENTIALS.md) (Gemini, doc2action token, Sheets, Calendar), puis sélectionnez-les dans les nœuds correspondants. Le credential « doc2action token » sert à deux nœuds : `Webhook SAHub` et `Renvoyer les actions à SAHub`.
3. **Publiez** le workflow (bouton *Publish* / *Active* en haut à droite) : le webhook de production `http://localhost:5678/webhook/doc2action` n'existe que lorsque le workflow est publié. En ligne de commande : `npx n8n publish:workflow --id=doc2action0001`, puis redémarrez n8n.

### 4.3 Préparer le Google Sheet
1. Créez un Google Sheet avec un onglet nommé **`Journal`**.
2. Dans la ligne 1, collez exactement ces en-têtes (une colonne chacun), ou importez `journal_entetes.csv` :
```
date_traitement,source,module,resume,type,titre,echeance,priorite,citation,citation_verifiee,confiance,flags,statut,planifiable,journee_entiere,debut,fin,resource_id,lien_sahub
```
   Si une colonne manque (par exemple `resource_id` et `lien_sahub` sur un ancien Sheet), le nœud l'ajoute automatiquement à la fin.
3. Copiez l'URL du Sheet et collez-la dans le champ **Document** du nœud `Journal Google Sheets`.

### 4.4 (Optionnel) Adapter les paramètres
Dans le nœud `Construire la requête Gemini`, en haut du code :
- `MODEL` : le modèle Gemini à utiliser.
- `MODULES` : la liste de vos modules ou catégories.

---

## 5. Utilisation

### 5.1 Depuis SAHub (chemin principal)
Le pas-à-pas complet (backend, frontend, n8n, variables `.env`) est dans [LANCEMENT.md](../LANCEMENT.md).
1. Dans SAHub, déposez `annonce_test.pdf` (compte professeur), puis cliquez sur **Analyser**.
2. Environ 20 secondes plus tard, les échéances apparaissent dans SAHub (page **Échéances**, page du document, tableau de bord), dans l'agenda et dans le Sheet (avec `resource_id` et `lien_sahub`).

### 5.2 Depuis le formulaire n8n (sans SAHub)
1. Publiez le workflow. Pour un test, vous pouvez aussi cliquer sur **Execute workflow**.
2. Ouvrez l'URL du formulaire, visible dans le nœud `Formulaire de dépôt` (*Production URL* ou *Test URL*).
3. Déposez un PDF. Un exemple est fourni : `annonce_test.pdf`.
4. Résultat attendu avec `annonce_test.pdf` :
   - Le Sheet `Journal` contient 3 ou 4 lignes : examen du 12/12 à 09:00, TD2 à rendre le vendredi suivant à 18:00, réunion du 03/12 à 14:30, et une information « carte d'étudiant » sans date.
   - Google Calendar contient les 3 événements datés, avec la citation et la source dans la description. L'information sans date est seulement journalisée.

## 6. Dépannage

| Problème | Solution |
|---|---|
| `No binary field 'Document'` | Ouvrez la dernière exécution, regardez l'onglet *Binary* du formulaire et reportez le nom exact dans le nœud `Extraire le texte du PDF`. |
| `Texte vide ou trop court` | Le PDF est scanné (image) : utilisez un PDF qui contient du texte. |
| Erreur 401 Gemini | La clé est mal copiée ou l'en-tête n'est pas `x-goog-api-key`. Voir CREDENTIALS.md. |
| Erreur 404 Gemini | Le modèle n'existe pas : changez `MODEL` (ex : `gemini-2.5-flash`). |
| Erreur 429 / 503 Gemini | Quota ou surcharge : le nœud réessaie déjà 4 fois. Sinon, attendez ou changez de modèle. |
| Rien dans le calendrier | Vérifiez la colonne `planifiable` du journal : `non` si la date est absente ou passée, si la citation n'a pas été vérifiée, si la confiance est inférieure à 0,6, ou si c'est une simple `info`. |
| Erreur OAuth Google `redirect_uri_mismatch` | L'URI de redirection doit être exactement celle affichée par n8n. Voir CREDENTIALS.md. |
| `The requested webhook "POST doc2action" is not registered` (404) | Le workflow n'est pas publié, ou n8n vient de démarrer : attendez la ligne `Activated workflow` dans le terminal n8n. |
| `Authorization data is wrong!` (403) | Le jeton envoyé par SAHub (`N8N_WEBHOOK_TOKEN`) diffère de la valeur du credential « doc2action token ». |
| `Renvoyer les actions à SAHub` : *The service refused the connection* | Le backend SAHub est arrêté, ou l'URL de retour utilise `localhost` : gardez `SAHUB_API_URL=http://127.0.0.1:8000`. |

## 7. Fichiers

| Fichier | Rôle |
|---|---|
| `doc2action_workflow.json` | Workflow n8n exporté |
| `README.md` | Ce guide |
| `CREDENTIALS.md` | Registre des credentials et des variables |
| `TRANSFERABILITE.md` | Protocole et compte rendu du test de transférabilité |
| `journal_entetes.csv` | En-têtes du Google Sheet |
| `annonce_test.pdf` | Document de démonstration |
