# doc2action — Documents hétérogènes → actions traçables

Automatisation n8n qui transforme un document (annonce, mail, syllabus ; PDF, PDF scanné, photo ou texte collé) en **actions concrètes et traçables** :
l'IA générative classe le document par module, extrait les échéances (examens, rendus, réunions, tâches), puis le workflow
vérifie chaque action et l'enregistre dans **Google Sheets** (journal) et **Google Calendar** (événements).

**Problématique** : comment exploiter l'IA générative pour extraire, organiser et relier automatiquement des informations
issues de différents supports numériques, afin de générer des actions pertinentes, traçables et adaptées au contexte de l'utilisateur ?

Projet réalisé en binôme : fusion de **SAHub** (dépôt et classification de documents par l'IA) et de **LifeOS**
(Malak, extraction d'actions avec citation justificative et validation déterministe).

---

## 1. Schéma de l'architecture

Le workflow principal est découpé en **six étapes**, visibles dans n8n sous forme de cadres colorés numérotés de ① à ⑥ :

| Étape (cadre n8n) | Rôle | Nœuds |
|---|---|---|
| ① **Entrées** (bleu) | Deux façons d'entrer | `Formulaire de dépôt` (PDF, PDF scanné, photo, capture, texte collé) · `Webhook SAHub` |
| ② **Lecture du document** (vert) | Ramener chaque support à un texte | `Détecter le support` → `Quel support ?` → `Extraire le texte du PDF` → `PDF avec texte ?` · OCR : `Fichier en base64` → `Construire la requête OCR` → `Gemini – lire l'image (OCR)` · `Préparer le texte` / `Préparer le texte (SAHub)` |
| ③ **IA générative** (violet) | Classer et extraire en JSON structuré, avec citation | `Construire la requête Gemini` → `Gemini – classer et extraire` → (en cas d'échec) `Gemini – modèle de secours` |
| ④ **Validation LifeOS** (jaune) | L'IA propose, le code décide | `Valider les actions (logique LifeOS)` |
| ⑤ **Actions traçables** (orange) | Journal, agenda sans doublon, retour SAHub | `Journal Google Sheets` · `Planifiable ?` → `Chercher l'événement dans l'agenda` → `Garder les nouveaux événements` → `Créer l'événement Google Calendar` · `Regrouper pour SAHub` → `Renvoyer les actions à SAHub` |
| ⑥ **Surveillance** (rouge) | Aucun échec silencieux | `En cas d'erreur` → `Décrire l'erreur` → `Journaliser l'erreur` |

Un **second workflow**, `doc2action – résumé quotidien par e-mail` (optionnel), envoie chaque matin le récapitulatif des échéances des 7 prochains jours.

```mermaid
flowchart LR
    subgraph E1["① Entrées"]
        FO["Formulaire<br/>PDF · scan · photo · texte"]
        WH["Webhook SAHub<br/>(jeton X-Doc2action-Token)"]
    end
    subgraph E2["② Lecture du document"]
        SW{"Quel support ?"}
        PDF["Texte du PDF"]
        OCR["OCR par Gemini<br/>(images, PDF scannés)"]
        PT["Texte prêt"]
    end
    subgraph E3["③ IA générative"]
        G["Gemini : module + échéances<br/>JSON structuré + citations"]
        GS["Modèle de secours"]
    end
    subgraph E4["④ Validation LifeOS"]
        V["Citation retrouvée ? confiance ≥ 0,6 ?<br/>dates, priorité, doublons"]
    end
    subgraph E5["⑤ Actions traçables"]
        SH["Google Sheets<br/>journal complet"]
        CK{"Déjà dans<br/>l'agenda ?"}
        CA["Google Calendar<br/>couleur + rappels par type"]
        SB["Retour à SAHub<br/>/echeances"]
    end
    subgraph E6["⑥ Surveillance"]
        ER["Erreur → ligne « erreur » dans le journal"]
    end
    U["Professeur dans SAHub<br/>dépôt + « Analyser »"] --> WH
    FO --> SW
    SW -->|texte| PT
    SW -->|pdf| PDF
    SW -->|image| OCR
    PDF -->|scanné| OCR
    PDF --> PT
    OCR --> PT
    WH --> PT
    PT --> G
    G -.->|panne| GS
    G --> V
    GS --> V
    V --> SH
    V -->|actions sûres et datées| CK
    CK -->|nouvelle| CA
    V -->|si venu de SAHub| SB
    D["Chaque matin 7 h 30"] --> M["Résumé par e-mail<br/>conflits, journées chargées"]
    CA -.-> M
```

**Sécurité** : le même secret `X-Doc2action-Token` protège les deux sens. n8n le vérifie sur le webhook (credential Header Auth « doc2action token »), SAHub le vérifie sur la route de retour (`N8N_WEBHOOK_TOKEN`). Un appel sans le bon jeton reçoit 403 (n8n) ou 401 (SAHub).

**Non bloquant** : si n8n est arrêté ou si `N8N_WEBHOOK_URL` est vide, SAHub logge un avertissement et le document reste classé normalement.

**Idempotent** : si n8n renvoie deux fois les actions d'un document, SAHub ne crée pas de doublon (clé LifeOS : titre normalisé + jour) et garde l'état « fait ».

### Pourquoi c'est « traçable » et « fiable »
- Chaque action contient une **citation exacte** du document source. Le workflow vérifie qu'elle existe vraiment dans le texte (comparaison insensible à la casse, aux accents, aux espaces et aux apostrophes ou guillemets typographiques) : si l'IA l'a inventée, l'action est marquée `citation_absente_du_texte`, son statut passe à `a_verifier`, et elle **n'est pas ajoutée au calendrier**.
- De même, une action dont la **confiance est inférieure à 0,6** est marquée `confiance_faible` et `a_verifier`, et n'est pas ajoutée au calendrier. Seules les actions sûres (citation vérifiée et confiance ≥ 0,6) y sont ajoutées.
- Les dates relatives (« vendredi prochain ») sont résolues par l'IA à partir de la date du jour, puis **revérifiées** (format, date passée). Une échéance n'est « en retard » que si son jour est passé, ou si son heure explicite est passée.
- Une échéance avec heure devient un événement horaire ; une échéance sans heure devient un événement **journée entière**.
- **Photos et PDF scannés** : Gemini transcrit d'abord le document mot pour mot ; la citation est ensuite vérifiée dans cette transcription. La colonne `support` du journal indique `image_ocr` ou `pdf_ocr`.
- **Pas de doublon dans l'agenda** : avant de créer un événement, le workflow cherche dans l'agenda un événement doc2action de même type, au même horaire et au titre compatible (les mots importants de l'un sont tous dans l'autre : « Examen final de GenAI » = « Examen final de GenAI Textuelle »). En cas de doute, l'événement est créé : mieux vaut un doublon qu'une échéance perdue.
- **Rappels et couleurs selon le type** : examen en rouge (rappels 7 jours et 1 jour avant), rendu en orange (2 jours et 3 h avant), réunion en bleu (1 jour et 30 min avant), tâche en vert (1 jour et 2 h avant). Sans heure : rappels la veille (ou plus tôt) à 18 h.
- **Modèle de secours** : si le modèle principal échoue après 4 essais (surcharge, quota, modèle retiré), `gemini-2.5-flash-lite` prend le relais. La colonne `modele` du journal indique le modèle réellement utilisé (Google peut servir une version plus récente que celle demandée).
- **Erreurs journalisées** : toute exécution de production en échec ajoute une ligne `type = erreur` au journal, avec le nœud fautif et le message.
- Chaque ligne du journal garde la source, le support, le module, la citation, la confiance, les flags et le modèle utilisé.

---

## 2. Environnement technique

| Élément | Version utilisée / recommandée |
|---|---|
| n8n | 2.x (testé avec 2.18.5) |
| Node.js (si installation `npx`) | 20 ou supérieur |
| Docker (alternative) | Docker Desktop récent |
| Système | Windows 11 (fonctionne aussi sous macOS et Linux) |
| IA | Google Gemini API, modèle `gemini-2.5-flash` (modifiable) |
| Services externes | Google Sheets, Google Calendar, Gmail (résumé quotidien, optionnel) |
| Fuseau du workflow | `Africa/Casablanca` (réglé dans les paramètres du workflow) |

## 3. Dépendances
- **Aucune bibliothèque à installer** : tout utilise des nœuds intégrés à n8n (`Form Trigger`, `Webhook`, `Extract From File`, `Switch`, `IF`, `Code`, `HTTP Request`, `Google Sheets`, `Google Calendar`, `Error Trigger`, et pour le résumé `Schedule Trigger` et `Gmail`).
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
2. Créez les 4 credentials décrits dans [CREDENTIALS.md](CREDENTIALS.md) (Gemini, doc2action token, Sheets, Calendar), puis sélectionnez-les dans les nœuds correspondants. Chaque credential sert à plusieurs nœuds :
   - **Gemini** : `Gemini – classer et extraire`, `Gemini – lire l'image (OCR)`, `Gemini – modèle de secours` ;
   - **doc2action token** : `Webhook SAHub`, `Renvoyer les actions à SAHub` ;
   - **Google Sheets** (et l'URL du Sheet) : `Journal Google Sheets`, `Journaliser l'erreur` ;
   - **Google Calendar** : `Chercher l'événement dans l'agenda`, `Créer l'événement Google Calendar`.
3. **Publiez** le workflow (bouton *Publish* / *Active* en haut à droite) : le webhook de production `http://localhost:5678/webhook/doc2action` n'existe que lorsque le workflow est publié. En ligne de commande : `npx n8n publish:workflow --id=doc2action0001`, puis redémarrez n8n.
4. *(Optionnel)* Importez aussi `doc2action_resume_quotidien.json` (id `doc2action0002`) : renseignez `DESTINATAIRE` dans le nœud « Paramètres », choisissez les credentials Google Calendar et **Gmail OAuth2**, puis publiez-le.

### 4.3 Préparer le Google Sheet
1. Créez un Google Sheet avec un onglet nommé **`Journal`**.
2. Dans la ligne 1, collez exactement ces en-têtes (une colonne chacun), ou importez `journal_entetes.csv` :
```
date_traitement,source,module,resume,type,titre,echeance,priorite,citation,citation_verifiee,confiance,flags,statut,planifiable,journee_entiere,debut,fin,resource_id,lien_sahub,support,modele
```
   Si une colonne manque (par exemple `support` et `modele` sur un ancien Sheet), le nœud l'ajoute automatiquement à la fin.
3. Copiez l'URL du Sheet et collez-la dans le champ **Document** des nœuds `Journal Google Sheets` et `Journaliser l'erreur`.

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
3. Déposez un PDF (même scanné), une photo ou une capture d'écran, ou collez un texte. Un exemple est fourni : `annonce_test.pdf`.
4. Résultat attendu avec `annonce_test.pdf` :
   - Le Sheet `Journal` contient 4 lignes : examen du 12/12 à 09:00, TD2 à rendre « vendredi prochain » à 18:00 (la date dépend du jour du test), réunion du 03/12 à 14:30, et une information « carte d'étudiant ».
   - Google Calendar contient les événements datés et à venir (la réunion du 03/12 est passée, elle est seulement journalisée), en couleur, avec leurs rappels, la citation et la source dans la description.
   - Redéposer le même fichier ne crée pas de nouvel événement.

## 6. Dépannage

| Problème | Solution |
|---|---|
| `No binary field 'Document'` | Ouvrez la dernière exécution, regardez l'onglet *Binary* du formulaire et reportez le nom exact dans le nœud `Extraire le texte du PDF`. |
| `Aucun texte lisible dans l'image ou le PDF scanné` | L'image est floue ou trop petite : déposez une photo plus nette. |
| `Formulaire vide` / `Format non pris en charge` | Déposez un PDF, une image PNG/JPG/WEBP, ou collez un texte. |
| Ligne `type = erreur` dans le journal | Une exécution a échoué : la colonne `source` donne le nœud fautif et `resume` le message. Ouvrez l'exécution dans l'onglet *Executions* (lien dans `lien_sahub`). |
| Résumé quotidien : `Renseignez DESTINATAIRE` | Ouvrez le nœud « Paramètres » du second workflow et indiquez votre adresse. |
| Erreur 401 Gemini | La clé est mal copiée ou l'en-tête n'est pas `x-goog-api-key`. Voir CREDENTIALS.md. |
| Erreur 404 Gemini | Le modèle n'existe pas : changez `MODEL` (ex : `gemini-2.5-flash`). |
| Erreur 429 / 503 Gemini | Quota ou surcharge : le nœud réessaie 4 fois, puis bascule sur le modèle de secours. Si les deux échouent, attendez quelques minutes. |
| Rien dans le calendrier | Vérifiez la colonne `planifiable` du journal : `non` si la date est absente ou passée, si la citation n'a pas été vérifiée, si la confiance est inférieure à 0,6, ou si c'est une simple `info`. |
| Erreur OAuth Google `redirect_uri_mismatch` | L'URI de redirection doit être exactement celle affichée par n8n. Voir CREDENTIALS.md. |
| `The requested webhook "POST doc2action" is not registered` (404) | Le workflow n'est pas publié, ou n8n vient de démarrer : attendez la ligne `Activated workflow` dans le terminal n8n. |
| `Authorization data is wrong!` (403) | Le jeton envoyé par SAHub (`N8N_WEBHOOK_TOKEN`) diffère de la valeur du credential « doc2action token ». |
| `Renvoyer les actions à SAHub` : *The service refused the connection* | Le backend SAHub est arrêté, ou l'URL de retour utilise `localhost` : gardez `SAHUB_API_URL=http://127.0.0.1:8000`. |

## 7. Fichiers

| Fichier | Rôle |
|---|---|
| `doc2action_workflow.json` | Workflow principal (id `doc2action0001`) |
| `doc2action_resume_quotidien.json` | Workflow optionnel : résumé quotidien par e-mail (id `doc2action0002`) |
| `README.md` | Ce guide |
| `CREDENTIALS.md` | Registre des credentials et des variables |
| `TRANSFERABILITE.md` | Protocole et compte rendu du test de transférabilité |
| `journal_entetes.csv` | En-têtes du Google Sheet |
| `annonce_test.pdf` | Document de démonstration |
