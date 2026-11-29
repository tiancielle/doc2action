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

```mermaid
flowchart LR
    A["① Déclencheur<br/>Formulaire n8n<br/>(dépôt d'un PDF)"] -->|fichier binaire| B["② Traitement<br/>Extraction du texte PDF<br/>+ nettoyage"]
    B -->|texte, nom du fichier| C["③ Construction du prompt<br/>date du jour, fuseau,<br/>liste des modules, schéma JSON"]
    C -->|requête JSON| D["④ IA — Gemini API<br/>classification du module<br/>+ extraction des échéances"]
    D -->|"JSON : module, résumé, actions[]"| E["⑤ Validation déterministe<br/>citation présente dans le texte ?<br/>dates, priorité, doublons, flags"]
    E -->|toutes les actions| F["⑥ Google Sheets<br/>journal traçable"]
    E -->|actions planifiables| G{"Planifiable ?"}
    G -->|oui| H["⑥ Google Calendar<br/>événement + citation + source"]
    F --> R["⑦ Résultat<br/>calendrier à jour + rappels du téléphone<br/>+ historique consultable"]
    H --> R
```

| Étape | Nœud n8n | Données entrantes → sortantes |
|---|---|---|
| ① Déclencheur | `Formulaire de dépôt` (Form Trigger) | l'utilisateur dépose un PDF → binaire `Document` |
| ② Traitement | `Extraire le texte du PDF`, `Préparer le texte` | binaire → `{text, source, nb_caracteres}` |
| ③ Préparation IA | `Construire la requête Gemini` | texte → prompt + schéma JSON (`responseSchema`) |
| ④ IA | `Gemini – classer et extraire` (HTTP Request) | prompt → `{module, resume, actions[{type, titre, date, heure, citation, confiance}]}` |
| ⑤ Validation | `Valider les actions (logique LifeOS)` | JSON IA → une ligne par action avec `priorite`, `flags`, `statut`, `planifiable`, `debut`, `fin` |
| ⑥ Intégrations | `Journal Google Sheets`, `Planifiable ?`, `Créer l'événement Google Calendar` | actions → lignes du Sheet + événements du calendrier |
| ⑦ Résultat | — | échéances visibles dans le calendrier (rappels natifs) et historique traçable dans le Sheet |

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
2. Créez les 3 credentials décrits dans [CREDENTIALS.md](CREDENTIALS.md), puis sélectionnez-les dans les nœuds correspondants.

### 4.3 Préparer le Google Sheet
1. Créez un Google Sheet avec un onglet nommé **`Journal`**.
2. Dans la ligne 1, collez exactement ces en-têtes (une colonne chacun), ou importez `journal_entetes.csv` :
```
date_traitement,source,module,resume,type,titre,echeance,priorite,citation,citation_verifiee,confiance,flags,statut,planifiable,journee_entiere,debut,fin
```
3. Copiez l'URL du Sheet et collez-la dans le champ **Document** du nœud `Journal Google Sheets`.

### 4.4 (Optionnel) Adapter les paramètres
Dans le nœud `Construire la requête Gemini`, en haut du code :
- `MODEL` : le modèle Gemini à utiliser.
- `MODULES` : la liste de vos modules ou catégories.

---

## 5. Utilisation
1. Activez le workflow avec l'interrupteur **Active**. Pour un test, vous pouvez aussi cliquer sur **Test workflow**.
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

## 7. Fichiers

| Fichier | Rôle |
|---|---|
| `doc2action_workflow.json` | Workflow n8n exporté |
| `README.md` | Ce guide |
| `CREDENTIALS.md` | Registre des credentials et des variables |
| `TRANSFERABILITE.md` | Protocole et compte rendu du test de transférabilité |
| `journal_entetes.csv` | En-têtes du Google Sheet |
| `annonce_test.pdf` | Document de démonstration |
