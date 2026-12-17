# DEPLOY_RENDER.md - Guide de déploiement sur Render.com

## 1. Prérequis
- Un compte GitHub avec le projet pushé
- Accès au tableau de bord Render (render.com)

## 2. Commandes Git pour pousser le projet

```bash
# Dans le dossier journal-caisse (Windows PowerShell ou cmd git)
git init
git add .
git commit -m "Journal de Caisse - Prêt production"
git remote add origin https://github.com/VOTRE_USERNAME/journal-caisse.git
git push -u origin main
```

## 2. Création du service sur Render

1. Allez sur https://render.com et connectez-vous
2. Cliquez sur "New +" → "Web Service"
3. Choisissez "Upload Git Repository" et sélectionnez votre repo GitHub
4. Nom du service : `journal-caisse`
5. Environnement : `Python`
6. Commande de démarrage : `uvicorn main:app --host 0.0.0.0 --port $PORT`
7. Commande de construction : `pip install -r requirements.txt`
8. Cliquez sur "Create Web Service"

## 3. Configuration des variables d'environnement

Dans le tableau de bord du service, allez dans l'onglet "Environment" et ajoutez :

| Variable | Valeur | Description |
|----------|--------|-------------|
| `SECRET_KEY` | `votre_cle_secrète_32_chars` | Clé pour le signing des cookies |
| `DATABASE_PATH` | `./caisse.db` | Chemin relatif vers la base SQLite |
| `ADMIN_USER` | `admin` | Nom d'utilisateur admin |
| `ADMIN_PASSWORD` | `caisse2026` | Mot de passe admin (hashé dans le code) |
| `DG_USER` | `dg` | Nom d'utilisateur Directeur Général |
| `DG_PASSWORD` | `dg2026` | Mot de passe DG (accès lecture seule) |

**Important :** Changez `SECRET_KEY`, `ADMIN_PASSWORD` et `DG_PASSWORD` par des valeurs fortes après le premier déploiement.

## 4. Accès à l'application

- **URL publique** : `https://journal-caisse.onrender.com`
- **Health Check** : `https://journal-caisse.onrender.com/health` (obligatoire pour Render)
- **Page de connexion** : `https://journal-caisse.onrender.com/login`

### Rôles d'accès :

| Utilisateur | Mot de passe | Droits |
|-------------|------------|--------|
| `admin` | `caisse2026` | Accès complet : ajouter/modifier opérations, souscriptions, export CSV |
| `dg` (Directeur Général) | `dg2026` | Lecture seule : KPI, journal, alertes, filtres, export CSV/impression |

### Mot de passe par défaut (à changer) :
- Admin : `caisse2026`
- DG : `dg2026`

## 4. Procédure pour changer le mot de passe

1. Connectez-vous en tant qu'admin à `https://journal-caisse.onrender.com/login`
2. Allez dans les paramètres Render du service
3. Modifiez la variable `ADMIN_PASSWORD` ou `DG_PASSWORD`
4. Redéployez le service (ou cliquez sur "Manual deploy")
5. Connectez-vous avec le nouveau mot de passe

## 5. Sauvegarde de la base de données

### Option A : Disque persistant Render (recommandé)
1. Dans le tableau de bord Render, allez dans "Service Settings"
2. Cliquez sur "Add Persistent Disk"
3. Nom : `data`, Taille : `1 Go`, Montage : `/var/data`
4. Modifiez `DATABASE_PATH` en `/var/data/caisse.db`
5. Copiez votre base de données locale dans `/var/data/` (via les outils Render ou SSH)

### Option B : PostgreSQL (recommandé pour la production à long terme)
1. Créez une base PostgreSQL sur Render (Ajouter → PostgreSQL)
2. Mettez à jour `DATABASE_PATH` ou ajoutez `DATABASE_URL`
3. Mettez à jour les fonctions `get_conn()` et `init_db()` pour utiliser psycopg2/asyncpg

## 6. Support

En cas de problème :
- Vérifiez les logs dans l'onglet "Logs" de Render
- Testez `https://journal-caisse.onrender.com/health`
- Consultez les variables d'environnement
- Redéployez après avoir modifié les env vars
