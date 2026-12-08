# Taurus Capital

Taurus Capital est une application web de **gestion de patrimoine** developpee avec Django. Elle permet de centraliser plusieurs types d'actifs, suivre leur evolution, consulter les transactions et suivre les marches financiers.

![Logo de Taurus Capital](src/static/logo_taurus_capital.png)

## Fonctionnalites

- Gestion des comptes courants, livrets, enveloppes fiscales, actions, private equity, cryptomonnaies, biens mobiliers et immobiliers.
- Suivi historique du patrimoine et consultation filtree des transactions.
- Ajout, modification, cloture et suppression d'actifs.
- Suivi des cours et des actifs financiers.
- Alertes de prix et notifications en temps reel via Redis.
- Authentification personnelle avec verification TOTP.

## Stack technique

- Python 3.12 et Django
- Daphne / Channels pour le temps reel
- PostgreSQL 16
- Redis 7
- Nginx
- Docker Compose
- `yfinance` pour les donnees de marche

## Lancement avec Docker

### Prerequis

- Docker Desktop ou Docker Engine
- Docker Compose

Verifier Docker :

```bash
docker --version
docker compose version
```

### Installation

```bash
git clone https://github.com/ama-vo/PRO8501-Finance.git
cd PRO8501-Finance
```

Le projet a besoin d'un fichier `.env` a la racine. Deux methodes au choix :

**Methode 1 (toutes plateformes)** : copier le fichier d'exemple, puis lancer Compose.

```bash
cp .env.example .env
docker compose up --build
```

Sous PowerShell, remplacer `cp` par `Copy-Item .env.example .env`. Les valeurs de `.env.example` sont des valeurs de developpement : a remplacer avant tout deploiement reel.

**Methode 2 (Linux, macOS, WSL)** : le script `start.sh` genere un `.env` avec un mot de passe PostgreSQL et une cle Django aleatoires, puis lance Compose.

```bash
./start.sh
```

Si le script est refuse (`permission denied`), lancer d'abord `chmod +x start.sh`. Le script ne modifie jamais un `.env` existant.

Au demarrage, l'application applique automatiquement les migrations, cree le compte administrateur et collecte les fichiers statiques.

Ouvrir ensuite [http://localhost:8080](http://localhost:8080).

| Service | URL | Identifiants |
|---|---|---|
| Application | http://localhost:8080 | |
| Administration Django | http://localhost:8080/admin/ | `admin` / `projetinfo1A` |

Seul le port 8080 (Nginx) est expose. Django et PostgreSQL ne sont accessibles qu'a l'interieur du reseau Docker.


### Arreter l'application

```bash
docker compose down
```

Pour supprimer egalement les donnees PostgreSQL et repartir d'une base vierge :

```bash
docker compose down -v
```

L'interface d'administration est disponible sur [http://localhost:8080/admin](http://localhost:8080/admin).

## Identifiants

Il n'existe aucun compte utilisateur ou mot de passe administrateur preconfigure dans le depot.

- Chaque utilisateur doit creer son compte depuis la page d'inscription.
- Lors de l'inscription ou de la premiere connexion compatible, la page TOTP permet d'enregistrer une application d'authentification.
- Les identifiants PostgreSQL sont generes automatiquement dans `.env` au premier lancement. Ce fichier est ignore par Git et ne doit pas etre partage ni committe.
- Pour acceder a l'administration Django, creez un superutilisateur avec la commande documentee ci-dessus.

Variables principales utilisees par Docker :

| Variable | Usage |
|---|---|
| `NAME_DB` | Nom de la base PostgreSQL |
| `USERNAME_DB` | Utilisateur PostgreSQL |
| `PASSWORD_DB` | Mot de passe PostgreSQL |
| `PORT_DB` | Port PostgreSQL interne |
| `DJANGO_SECRET_KEY` | Cle secrete Django |

## Roadmap

### Realise / MVP

- [x] Authentification avec gestion de compte
- [x] Authentification TOTP
- [x] Suivi des actifs patrimoniaux
- [x] Historique des transactions
- [x] Consultation des marches financiers
- [x] Alertes de prix
- [x] Couverture fonctionnelle complete de tous les types d'actifs

### Lot 1

- [x] Gestion des depenses courantes et des revenus
- [x] Categories personnalisees
- [ ] Audit interne et scoring FIRE
- [ ] Projection lineaire du plan d'investissement
- [ ] Gestion des credits
- [ ] Partage de strategies
- [ ] Investissements immobiliers et mobiliers enrichis

### Lot 2

- [ ] Synthese d'actualites financieres
- [ ] Conseils bases sur l'IA
- [ ] Partage avance de strategies

La roadmap detaillee, les delais et les livrables du projet sont disponibles dans [le cahier des charges](docs/cahier_des_charges.md).

## Documentation

- [TaskGraph du projet](docs/TaskGraph.png) (source : [TaskGraph.dot](docs/TaskGraph.dot))
- [Graphe des modèles](docs/graphe_modeles.md)
- [Cahier des charges](docs/cahier_des_charges.md)
- [Cahier de laboratoire](docs/cahier_de_labo.md)
