# Smart Academic Hub

Plateforme de gestion des ressources pédagogiques full-stack avec Next.js frontend et FastAPI backend.

> 🚀 **Pour tout lancer (backend, frontend, n8n) et faire la démo : voir [LANCEMENT.md](LANCEMENT.md).**

## ⚙️ Automatisation n8n

Le dossier [`n8n/`](n8n/) contient **doc2action**, le workflow n8n du projet. C'est la fusion de **SAHub** (point d'entrée des documents : dépôt et classification par Gemini) et de **LifeOS** (couche « actions » : extraction des échéances avec citation et validation déterministe) :
SAHub (dépôt + « Analyser ») → webhook n8n → Gemini (JSON structuré) → validation LifeOS → Google Sheets (journal) + Google Calendar (événements) + retour des échéances dans SAHub (page **Échéances**, page du document, tableau de bord).
Le workflow garde aussi un formulaire autonome, utilisable sans SAHub. Il accepte un PDF, un PDF scanné, une photo ou un texte collé : les images et les scans sont transcrits par Gemini.
Il évite les doublons dans l'agenda, pose des rappels et une couleur selon le type d'échéance, bascule sur un modèle de secours si Gemini est en panne et inscrit chaque échec dans le journal. Un second workflow, optionnel, envoie chaque matin un résumé des échéances par e-mail.

Côté étudiant, **Mon espace** reprend LifeOS dans SAHub. On y dépose ses propres sources : message WhatsApp, e-mail, annonce, PDF, DOCX ou TXT. Gemini en extrait les échéances, puis le code de LifeOS (Malak) les vérifie : dates relatives, citation, confiance, doublons. **Mon planning** place des créneaux de travail avant chaque échéance, détecte conflits et surcharges, et exporte l'agenda en `.ics`.

Installation, credentials et utilisation : voir [n8n/README.md](n8n/README.md).

## 🏗️ Architecture

```
SAHub/
├── frontend/              # Next.js application (current directory)
│   ├── src/
│   │   ├── app/          # Pages Next.js
│   │   ├── components/   # Composants UI
│   │   ├── contexts/     # Contexte d'authentification
│   │   ├── lib/          # Types et utilitaires
│   │   └── services/     # Services API (connectés au backend)
│   └── package.json
├── backend/              # FastAPI backend
│   ├── app/
│   │   ├── config.py     # Configuration
│   │   ├── database.py   # SQLAlchemy et DB
│   │   ├── models.py     # Modèles de données
│   │   ├── schemas.py    # Schémas Pydantic
│   │   ├── auth.py       # Authentification JWT
│   │   └── main.py       # Application FastAPI
│   ├── alembic/          # Migrations de base de données
│   ├── data/             # Base SQLite et fichiers uploadés
│   ├── tests/            # Tests backend
│   ├── requirements.txt  # Dépendances Python
│   └── .env.example      # Configuration backend
└── README.md
```

## 🚀 Installation et Configuration

### Prérequis

- Node.js 18+
- Python 3.12+
- npm ou yarn

### Backend (FastAPI)

1. **Créer un environnement virtuel Python** (PowerShell) :
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate
```

2. **Installer les dépendances** :
```powershell
pip install -r requirements.txt
```

3. **Configurer les variables d'environnement** :
```powershell
Copy backend\.env.example backend\.env
```

4. **Initialiser la base de données** :
```powershell
python seed.py
```

5. **Lancer le serveur FastAPI** :
```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API: **http://localhost:8000**
Docs: **http://localhost:8000/docs**

### Frontend (Next.js)

1. **Installer les dépendances** :
```powershell
npm install
```

2. **Configurer .env.local** :
```powershell
Copy .env.example .env.local
```

3. **Lancer le serveur** :
```powershell
npm run dev
```

Frontend: **http://localhost:3000**

## � Comptes de démonstration

| Rôle | Email | Mot de passe |
|------|-------|--------------|
| Étudiant | etudiant@demo.com | demo123 |
| Professeur | professeur@demo.com | demo123 |
| Administrateur | admin@demo.com | demo123 |

## 🌐 Routes

Frontend: `/`, `/login`, `/dashboard`, `/resources`, `/search`, `/upload`, `/processing`, `/review`, `/modules`, `/admin`

Backend API: `/api/v1/auth/*`, `/api/v1/modules/*`, `/api/v1/resources/*`

## ⚠️ Limitations

IA NON implémentée : classification, OCR, embeddings, recherche sémantique sont réservés pour une phase future.

## � Stack

Frontend: Next.js 16, TypeScript, Tailwind CSS
Backend: FastAPI, SQLAlchemy, SQLite, JWT, Pydantic
