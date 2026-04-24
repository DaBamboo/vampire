# VAMPIRE — API REST pour manager des VM

API REST permettant de gérer le cycle de vie de machines virtuelles
s'exécutant sur des hyperviseurs de différentes technologies.

## Stack technique

- **Python 3** + **Flask**
- **Flask-SQLAlchemy** + **SQLite**
- **PyJWT** pour l'authentification par token

## Installation

```bash
# Créer et activer un environnement virtuel
python3 -m venv venv
source venv/bin/activate   # Windows : venv\Scripts\activate

# Installer les dépendances
pip install -r requirements.txt

# Lancer le serveur
python vampire.py
```

L'API écoute sur `http://127.0.0.1:5000`.

---

## Authentification

L'API utilise des **tokens JWT** (durée de vie : 60 min).  
Chaque requête protégée doit inclure le header :

```
Authorization: Bearer <token>
```

Un utilisateur ne voit et ne gère **que ses propres VM**.

---

## Endpoints

### Utilisateurs

| Méthode | URL              | Description                  |
|---------|------------------|------------------------------|
| POST    | /api/register    | Créer un compte               |
| POST    | /api/login       | Se connecter, obtenir un token |

### Machines virtuelles (toutes protégées par JWT)

| Méthode | URL                          | Description                      |
|---------|------------------------------|----------------------------------|
| POST    | /api/vms                     | Créer une VM                     |
| GET     | /api/vms                     | Lister ses VM                    |
| GET     | /api/vms/\<id\>              | Lire une VM                      |
| PUT     | /api/vms/\<id\>              | Mettre à jour une VM             |
| DELETE  | /api/vms/\<id\>              | Supprimer une VM                 |
| POST    | /api/vms/\<id\>/power_on     | Démarrer une VM                  |
| POST    | /api/vms/\<id\>/power_off    | Éteindre une VM                  |
| POST    | /api/vms/\<id\>/suspend      | Suspendre une VM                 |
| POST    | /api/vms/\<id\>/snapshot     | Prendre un snapshot              |
| POST    | /api/vms/\<id\>/backup       | Lancer une sauvegarde            |
| POST    | /api/vms/\<id\>/migrate      | Migrer vers un autre hyperviseur |
| GET     | /api/vms/\<id\>/status       | Interroger l'état                |
| GET     | /api/vms/search              | Rechercher selon des critères    |

### Paramètres de recherche (`/api/vms/search`)

| Paramètre   | Exemple              | Description                       |
|-------------|----------------------|-----------------------------------|
| `name`      | `?name=web`          | Recherche partielle sur le nom    |
| `status`    | `?status=running`    | Filtrer par état                  |
| `hypervisor`| `?hypervisor=172.17` | Recherche partielle sur l'hyperviseur |
| `cpu_min`   | `?cpu_min=4`         | Nombre de CPU minimum             |
| `ram_min`   | `?ram_min=8`         | RAM minimum (Go)                  |

---

## Exemple rapide avec curl

```bash
# 1. Créer un compte
curl -X POST http://127.0.0.1:5000/api/register \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret123"}'

# 2. Se connecter
curl -X POST http://127.0.0.1:5000/api/login \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret123"}'
# => récupérer le token

# 3. Créer une VM
curl -X POST http://127.0.0.1:5000/api/vms \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{
    "name": "P41_LINUX_RL_003",
    "title": "RockyLinux 9.5 serveur Web projet 41",
    "description": "Serveur web Nginx",
    "cpu": 2, "ram": 4,
    "disks": {"disk_1": 10, "disk_2": 100},
    "networks": ["NIC_1", "NIC_2"],
    "hypervisor": "qemu+kvm://172.17.3.2"
  }'

# 4. Démarrer la VM
curl -X POST http://127.0.0.1:5000/api/vms/1/power_on \
  -H "Authorization: Bearer <token>"
```

---

## Script de validation

```bash
# Lancer le serveur dans un terminal
python vampire.py

# Dans un autre terminal, lancer le script de test
bash test_vampire.sh
```

---

## Structure du projet

```
vampire/
├── vampire.py          # Application principale
├── requirements.txt    # Dépendances Python
├── test_vampire.sh     # Script de validation
└── README.md
```

La base de données SQLite (`vampire.db`) est créée automatiquement
au premier lancement dans le dossier `instance/`.
