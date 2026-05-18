import os
from celery import Celery

# Définir le module de configuration par défaut pour Celery
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'website2026.settings')

app = Celery('website2026')

# Charger la configuration depuis Django, en utilisant le namespace 'CELERY'
app.config_from_object('django.conf:settings', namespace='CELERY')

# Découvrir automatiquement les tâches dans les applications installées (ex: miniprojet/tasks.py)
app.autodiscover_tasks()
