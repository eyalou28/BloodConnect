# BloodConnect — Plateforme de don de sang

Application web Django pour la mise en relation de donneurs de sang
et d'établissements hospitaliers.

## Prérequis
- Python 3.10+
- pip

## Installation

```bash
git clone <url-du-repo>
cd website2026
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata miniprojet/fixtures/initial_data.json
python manage.py runserver
```

## Comptes de test

| Rôle | Identifiant | Mot de passe |
|------|-------------|--------------|
| Admin | admin | admin123 |
| Donneur 1 (A+) | donneur1 | testpass |
| Donneur 2 (B+) | donneur2 | testpass |
| Hôpital 1 | hopital1 | testpass |
| Hôpital 2 | hopital2 | testpass |

## Fonctionnalités

### Donneur
- Tableau de bord avec historique des dons et badges
- Calcul automatique d'éligibilité (56 jours hommes / 84 jours femmes)
- Réponse aux demandes urgentes filtrées par compatibilité sanguine
- Inscription aux campagnes de collecte avec choix de créneau
- Désactivation temporaire du compte

### Hôpital
- Publication et gestion des demandes urgentes de sang
- Validation des réponses des donneurs
- Création et gestion de campagnes de collecte

### Administrateur
- Tableau de bord avec statistiques globales
- Validation des comptes hospitaliers
- Export CSV de la liste des donneurs

## Règles métier
- Compatibilité sanguine respectée (matrice complète intégrée)
- Délai entre dons : 56 jours (homme), 84 jours (femme)
- Capacité par créneau horaire vérifiée à l'inscription
- Un donneur ne peut répondre qu'une seule fois à une même demande

## Stack technique
- Django 4.x / Python 3.10
- SQLite (développement)
- Bootstrap 5
- Django messages framework
