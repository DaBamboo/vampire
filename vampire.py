#!/usr/bin/env python
# -*- coding: utf-8 -*-
# ===============================================================================
#
#         FILE: vampire.py
#
#        USAGE: python vampire.py
#
#  DESCRIPTION: API REST pour manager des machines virtuelles (VAMPIRE)
#
#       AUTHOR: (votre nom)
#      VERSION: 1.0
#      CREATED: 2025
#
# ===============================================================================

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
import jwt
import datetime
import uuid
import json
from functools import wraps

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///vampire.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'VAMPIRE_SECRET_CHANGE_ME_IN_PRODUCTION'
db = SQLAlchemy(app)


# =============================================================================
# MODÈLES
# =============================================================================

class User(db.Model):
    id       = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    # Clé unique générée à la création, utilisée pour signer les tokens JWT
    secret   = db.Column(db.String(36), unique=True, nullable=False)
    vms      = db.relationship('VirtualMachine', backref='owner', lazy=True)


class VirtualMachine(db.Model):
    id          = db.Column(db.Integer, primary_key=True)
    uuid_hyp    = db.Column(db.String(36), unique=True, nullable=False)
    name        = db.Column(db.String(100), nullable=False)
    title       = db.Column(db.String(200), nullable=True)
    description = db.Column(db.String(500), nullable=True)
    cpu         = db.Column(db.Integer, nullable=False, default=1)
    ram         = db.Column(db.Integer, nullable=False, default=1)
    # Disques et interfaces réseau stockés en JSON (ex: '{"disk_1": 10, "disk_2": 100}')
    disks       = db.Column(db.Text, nullable=True, default='{}')
    networks    = db.Column(db.Text, nullable=True, default='[]')
    hypervisor  = db.Column(db.String(200), nullable=True)
    # État de la VM : stopped | running | suspended
    status      = db.Column(db.String(20), nullable=False, default='stopped')
    user_id     = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


with app.app_context():
    db.create_all()


# =============================================================================
# UTILITAIRES
# =============================================================================

def vm_to_dict(vm):
    """Convertit une VM en dictionnaire JSON-serialisable."""
    return {
        'id':          vm.id,
        'uuid':        vm.uuid_hyp,
        'name':        vm.name,
        'title':       vm.title,
        'description': vm.description,
        'cpu':         vm.cpu,
        'ram':         vm.ram,
        'disks':       json.loads(vm.disks),
        'networks':    json.loads(vm.networks),
        'hypervisor':  vm.hypervisor,
        'status':      vm.status,
    }


def token_required(f):
    """Décorateur : vérifie le token JWT dans le header Authorization."""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({'error': 'Token manquant'}), 401

        try:
            token = auth_header.split(' ')[1]
            data  = jwt.decode(token, app.config['SECRET_KEY'],
                               algorithms=['HS512'])
            user  = db.session.get(User, data['user_id'])
            if not user:
                return jsonify({'error': 'Token invalide'}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token expiré'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Token invalide'}), 401

        return f(user, *args, **kwargs)
    return decorated


# =============================================================================
# AUTHENTIFICATION
# =============================================================================

@app.route('/api/register', methods=['POST'])
def register():
    """Crée un nouvel utilisateur avec une clé unique générée automatiquement."""
    data     = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'error': 'username et password requis'}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Utilisateur déjà existant'}), 409

    # Génération d'une clé unique pour l'utilisateur
    user_secret = str(uuid.uuid4())
    new_user    = User(username=username, password=password,
                       secret=user_secret)
    db.session.add(new_user)
    db.session.commit()

    return jsonify({'message': 'Utilisateur créé', 'secret': user_secret}), 201


@app.route('/api/login', methods=['POST'])
def login():
    """Authentifie l'utilisateur et retourne un token JWT."""
    data     = request.get_json()
    username = data.get('username')
    password = data.get('password')

    user = User.query.filter_by(username=username, password=password).first()
    if not user:
        return jsonify({'error': 'Identifiants invalides'}), 401

    payload = {
        'user_id':  user.id,
        'username': user.username,
        'exp':      datetime.datetime.now(datetime.UTC)
                    + datetime.timedelta(minutes=60)
    }
    token = jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS512')
    return jsonify({'token': token})


# =============================================================================
# CRUD DES MACHINES VIRTUELLES
# =============================================================================

@app.route('/api/vms', methods=['POST'])
@token_required
def creer_vm(current_user):
    """Crée une nouvelle machine virtuelle."""
    data = request.get_json()

    name = data.get('name')
    cpu  = data.get('cpu')
    ram  = data.get('ram')

    if not name or cpu is None or ram is None:
        return jsonify({'error': 'name, cpu et ram sont requis'}), 400

    vm = VirtualMachine(
        uuid_hyp    = str(uuid.uuid4()),
        name        = name,
        title       = data.get('title', ''),
        description = data.get('description', ''),
        cpu         = cpu,
        ram         = ram,
        disks       = json.dumps(data.get('disks', {})),
        networks    = json.dumps(data.get('networks', [])),
        hypervisor  = data.get('hypervisor', ''),
        status      = 'stopped',
        user_id     = current_user.id,
    )
    db.session.add(vm)
    db.session.commit()

    return jsonify({'vm': vm_to_dict(vm)}), 201


@app.route('/api/vms', methods=['GET'])
@token_required
def lister_vms(current_user):
    """Retourne la liste des VM de l'utilisateur connecté."""
    vms = VirtualMachine.query.filter_by(user_id=current_user.id).all()
    return jsonify({'vms': [vm_to_dict(v) for v in vms]})


@app.route('/api/vms/<int:vm_id>', methods=['GET'])
@token_required
def lire_vm(current_user, vm_id):
    """Retourne les détails d'une VM."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404
    return jsonify({'vm': vm_to_dict(vm)})


@app.route('/api/vms/<int:vm_id>', methods=['PUT'])
@token_required
def modifier_vm(current_user, vm_id):
    """Met à jour les attributs d'une VM."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    data = request.get_json()

    if 'name' in data:
        vm.name = data['name']
    if 'title' in data:
        vm.title = data['title']
    if 'description' in data:
        vm.description = data['description']
    if 'cpu' in data:
        vm.cpu = data['cpu']
    if 'ram' in data:
        vm.ram = data['ram']
    if 'disks' in data:
        vm.disks = json.dumps(data['disks'])
    if 'networks' in data:
        vm.networks = json.dumps(data['networks'])
    if 'hypervisor' in data:
        vm.hypervisor = data['hypervisor']

    db.session.commit()
    return jsonify({'vm': vm_to_dict(vm)})


@app.route('/api/vms/<int:vm_id>', methods=['DELETE'])
@token_required
def supprimer_vm(current_user, vm_id):
    """Supprime une VM."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    db.session.delete(vm)
    db.session.commit()
    return '', 204


# =============================================================================
# ACTIONS SUR LES MACHINES VIRTUELLES
# =============================================================================

@app.route('/api/vms/<int:vm_id>/power_on', methods=['POST'])
@token_required
def power_on(current_user, vm_id):
    """Démarre une VM (stopped -> running)."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    if vm.status == 'running':
        return jsonify({'error': 'La VM est déjà démarrée'}), 409

    vm.status = 'running'
    db.session.commit()
    return jsonify({'message': f'VM {vm.name} démarrée', 'status': vm.status})


@app.route('/api/vms/<int:vm_id>/power_off', methods=['POST'])
@token_required
def power_off(current_user, vm_id):
    """Éteint une VM (running/suspended -> stopped)."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    if vm.status == 'stopped':
        return jsonify({'error': 'La VM est déjà arrêtée'}), 409

    vm.status = 'stopped'
    db.session.commit()
    return jsonify({'message': f'VM {vm.name} arrêtée', 'status': vm.status})


@app.route('/api/vms/<int:vm_id>/suspend', methods=['POST'])
@token_required
def suspend(current_user, vm_id):
    """Suspend une VM (running -> suspended)."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    if vm.status != 'running':
        return jsonify({'error': 'Seule une VM en cours peut être suspendue'}), 409

    vm.status = 'suspended'
    db.session.commit()
    return jsonify({'message': f'VM {vm.name} suspendue', 'status': vm.status})


@app.route('/api/vms/<int:vm_id>/snapshot', methods=['POST'])
@token_required
def snapshot(current_user, vm_id):
    """Prend un snapshot de la VM (simulation)."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    snapshot_id = str(uuid.uuid4())
    return jsonify({
        'message':     f'Snapshot de {vm.name} créé',
        'snapshot_id': snapshot_id,
        'vm_status':   vm.status,
    }), 201


@app.route('/api/vms/<int:vm_id>/backup', methods=['POST'])
@token_required
def backup(current_user, vm_id):
    """Lance une sauvegarde de la VM (simulation)."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    backup_id = str(uuid.uuid4())
    return jsonify({
        'message':   f'Sauvegarde de {vm.name} lancée',
        'backup_id': backup_id,
    }), 201


@app.route('/api/vms/<int:vm_id>/migrate', methods=['POST'])
@token_required
def migrate(current_user, vm_id):
    """Migre la VM vers un autre hyperviseur."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    data             = request.get_json()
    new_hypervisor   = data.get('target_hypervisor')

    if not new_hypervisor:
        return jsonify({'error': 'target_hypervisor requis'}), 400

    old_hypervisor   = vm.hypervisor
    vm.hypervisor    = new_hypervisor
    db.session.commit()

    return jsonify({
        'message':          f'VM {vm.name} migrée',
        'old_hypervisor':   old_hypervisor,
        'new_hypervisor':   new_hypervisor,
    })


# =============================================================================
# ÉTAT ET RECHERCHE
# =============================================================================

@app.route('/api/vms/<int:vm_id>/status', methods=['GET'])
@token_required
def get_status(current_user, vm_id):
    """Retourne l'état courant d'une VM."""
    vm = VirtualMachine.query.filter_by(id=vm_id,
                                        user_id=current_user.id).first()
    if not vm:
        return jsonify({'error': 'VM non trouvée'}), 404

    return jsonify({'id': vm.id, 'name': vm.name, 'status': vm.status})


@app.route('/api/vms/search', methods=['GET'])
@token_required
def rechercher_vms(current_user):
    """
    Recherche des VM selon des critères passés en paramètres de requête.
    Critères disponibles : name, status, hypervisor, cpu_min, ram_min
    Exemples :
      GET /api/vms/search?name=web
      GET /api/vms/search?status=running
      GET /api/vms/search?cpu_min=4&ram_min=8
      GET /api/vms/search?hypervisor=172.17.3.2
    """
    query = VirtualMachine.query.filter_by(user_id=current_user.id)

    name       = request.args.get('name')
    status     = request.args.get('status')
    hypervisor = request.args.get('hypervisor')
    cpu_min    = request.args.get('cpu_min', type=int)
    ram_min    = request.args.get('ram_min', type=int)

    if name:
        query = query.filter(VirtualMachine.name.contains(name))
    if status:
        query = query.filter_by(status=status)
    if hypervisor:
        query = query.filter(VirtualMachine.hypervisor.contains(hypervisor))
    if cpu_min is not None:
        query = query.filter(VirtualMachine.cpu >= cpu_min)
    if ram_min is not None:
        query = query.filter(VirtualMachine.ram >= ram_min)

    vms = query.all()
    return jsonify({'vms': [vm_to_dict(v) for v in vms]})


# =============================================================================
# LANCEMENT
# =============================================================================

if __name__ == '__main__':
    app.run(debug=True)
