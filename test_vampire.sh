#!/usr/bin/env bash
# ===============================================================================
#
#         FILE: test_vampire.sh
#
#  DESCRIPTION: Script de validation de l'API VAMPIRE
#               Lance tous les appels dans l'ordre pour tester le bon
#               fonctionnement de l'API.
#
#        USAGE: bash test_vampire.sh
#
# REQUIREMENTS: curl, jq
#
# ===============================================================================

BASE_URL="http://127.0.0.1:5000"
PASS=0
FAIL=0

# Couleurs pour les messages
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

ok()   { echo -e "${GREEN}[OK]${NC}  $1"; PASS=$((PASS+1)); }
fail() { echo -e "${RED}[KO]${NC}  $1"; FAIL=$((FAIL+1)); }

check_status() {
    local description="$1"
    local expected="$2"
    local actual="$3"
    if [ "$actual" -eq "$expected" ]; then
        ok "$description (HTTP $actual)"
    else
        fail "$description (attendu HTTP $expected, reçu HTTP $actual)"
    fi
}

echo "======================================================="
echo "  VAMPIRE - Script de validation de l'API"
echo "======================================================="

# -------------------------------------------------------
# 1. Inscription
# -------------------------------------------------------
echo ""
echo "--- 1. Inscription ---"

HTTP=$(curl -s -o /tmp/resp.json -w "%{http_code}" -X POST "$BASE_URL/api/register" \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret123"}')
check_status "Inscription alice" 201 "$HTTP"

# Double inscription => 409
HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/register" \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret123"}')
check_status "Inscription alice (doublon => 409)" 409 "$HTTP"

# -------------------------------------------------------
# 2. Connexion
# -------------------------------------------------------
echo ""
echo "--- 2. Connexion ---"

HTTP=$(curl -s -o /tmp/login.json -w "%{http_code}" -X POST "$BASE_URL/api/login" \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret123"}')
check_status "Login alice" 200 "$HTTP"

TOKEN=$(jq -r '.token' /tmp/login.json)

# Mauvais mot de passe => 401
HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/login" \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "wrong"}')
check_status "Login mauvais mot de passe (=> 401)" 401 "$HTTP"

# -------------------------------------------------------
# 3. Création de VM
# -------------------------------------------------------
echo ""
echo "--- 3. Création de VM ---"

HTTP=$(curl -s -o /tmp/vm1.json -w "%{http_code}" -X POST "$BASE_URL/api/vms" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "name": "P41_LINUX_RL_003",
    "title": "RockyLinux 9.5 serveur Web projet 41",
    "description": "Serveur web Nginx",
    "cpu": 2,
    "ram": 4,
    "disks": {"disk_1": 10, "disk_2": 100},
    "networks": ["NIC_1", "NIC_2"],
    "hypervisor": "qemu+kvm://172.17.3.2"
  }')
check_status "Création VM 1" 201 "$HTTP"
VM1_ID=$(jq -r '.vm.id' /tmp/vm1.json)

HTTP=$(curl -s -o /tmp/vm2.json -w "%{http_code}" -X POST "$BASE_URL/api/vms" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "name": "P41_LINUX_RL_004",
    "title": "RockyLinux 9.5 DB projet 41",
    "description": "Serveur MariaDB",
    "cpu": 4,
    "ram": 8,
    "disks": {"disk_1": 20, "disk_2": 200},
    "networks": ["NIC_1"],
    "hypervisor": "qemu+kvm://172.17.3.3"
  }')
check_status "Création VM 2" 201 "$HTTP"
VM2_ID=$(jq -r '.vm.id' /tmp/vm2.json)

# Sans token => 401
HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms" \
  -H "Content-Type: application/json" \
  -d '{"name": "hack", "cpu": 1, "ram": 1}')
check_status "Création VM sans token (=> 401)" 401 "$HTTP"

# -------------------------------------------------------
# 4. Liste des VM
# -------------------------------------------------------
echo ""
echo "--- 4. Liste des VM ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X GET "$BASE_URL/api/vms" \
  -H "Authorization: Bearer $TOKEN")
check_status "Liste des VM" 200 "$HTTP"

# -------------------------------------------------------
# 5. Lire une VM
# -------------------------------------------------------
echo ""
echo "--- 5. Lecture d'une VM ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X GET "$BASE_URL/api/vms/$VM1_ID" \
  -H "Authorization: Bearer $TOKEN")
check_status "Lecture VM 1" 200 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X GET "$BASE_URL/api/vms/9999" \
  -H "Authorization: Bearer $TOKEN")
check_status "Lecture VM inexistante (=> 404)" 404 "$HTTP"

# -------------------------------------------------------
# 6. Mise à jour
# -------------------------------------------------------
echo ""
echo "--- 6. Mise à jour d'une VM ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X PUT "$BASE_URL/api/vms/$VM1_ID" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"cpu": 4, "ram": 8, "description": "Serveur web Nginx (mis à jour)"}')
check_status "Mise à jour VM 1" 200 "$HTTP"

# -------------------------------------------------------
# 7. Actions de cycle de vie
# -------------------------------------------------------
echo ""
echo "--- 7. Cycle de vie ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms/$VM1_ID/power_on" \
  -H "Authorization: Bearer $TOKEN")
check_status "Power ON VM 1" 200 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms/$VM1_ID/power_on" \
  -H "Authorization: Bearer $TOKEN")
check_status "Power ON VM 1 déjà démarrée (=> 409)" 409 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms/$VM1_ID/suspend" \
  -H "Authorization: Bearer $TOKEN")
check_status "Suspend VM 1" 200 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms/$VM1_ID/power_off" \
  -H "Authorization: Bearer $TOKEN")
check_status "Power OFF VM 1 (depuis suspended)" 200 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms/$VM1_ID/power_off" \
  -H "Authorization: Bearer $TOKEN")
check_status "Power OFF VM 1 déjà arrêtée (=> 409)" 409 "$HTTP"

# -------------------------------------------------------
# 8. Snapshot et sauvegarde
# -------------------------------------------------------
echo ""
echo "--- 8. Snapshot et sauvegarde ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms/$VM1_ID/snapshot" \
  -H "Authorization: Bearer $TOKEN")
check_status "Snapshot VM 1" 201 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms/$VM1_ID/backup" \
  -H "Authorization: Bearer $TOKEN")
check_status "Backup VM 1" 201 "$HTTP"

# -------------------------------------------------------
# 9. Migration
# -------------------------------------------------------
echo ""
echo "--- 9. Migration ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE_URL/api/vms/$VM1_ID/migrate" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"target_hypervisor": "qemu+kvm://172.17.3.5"}')
check_status "Migration VM 1" 200 "$HTTP"

# -------------------------------------------------------
# 10. État
# -------------------------------------------------------
echo ""
echo "--- 10. Interrogation de l'état ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X GET "$BASE_URL/api/vms/$VM1_ID/status" \
  -H "Authorization: Bearer $TOKEN")
check_status "Statut VM 1" 200 "$HTTP"

# -------------------------------------------------------
# 11. Recherche
# -------------------------------------------------------
echo ""
echo "--- 11. Recherche ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" \
  "$BASE_URL/api/vms/search?name=LINUX" \
  -H "Authorization: Bearer $TOKEN")
check_status "Recherche par nom" 200 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" \
  "$BASE_URL/api/vms/search?status=stopped" \
  -H "Authorization: Bearer $TOKEN")
check_status "Recherche par statut" 200 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" \
  "$BASE_URL/api/vms/search?cpu_min=4&ram_min=8" \
  -H "Authorization: Bearer $TOKEN")
check_status "Recherche par ressources (cpu_min=4, ram_min=8)" 200 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" \
  "$BASE_URL/api/vms/search?hypervisor=172.17.3" \
  -H "Authorization: Bearer $TOKEN")
check_status "Recherche par hyperviseur" 200 "$HTTP"

# -------------------------------------------------------
# 12. Suppression
# -------------------------------------------------------
echo ""
echo "--- 12. Suppression ---"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X DELETE "$BASE_URL/api/vms/$VM2_ID" \
  -H "Authorization: Bearer $TOKEN")
check_status "Suppression VM 2" 204 "$HTTP"

HTTP=$(curl -s -o /dev/null -w "%{http_code}" -X DELETE "$BASE_URL/api/vms/$VM2_ID" \
  -H "Authorization: Bearer $TOKEN")
check_status "Suppression VM 2 déjà supprimée (=> 404)" 404 "$HTTP"

# -------------------------------------------------------
# Résumé
# -------------------------------------------------------
echo ""
echo "======================================================="
echo "  Résultats : $PASS OK  /  $FAIL KO"
echo "======================================================="
