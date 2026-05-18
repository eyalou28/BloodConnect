import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'website2026.settings')
django.setup()

from magasin.models import Panier, Commande

print(f"Paniers: {Panier.objects.count()}")
print(f"Commandes: {Commande.objects.count()}")

# If you want to clear them to ensure clean state
# Panier.objects.all().delete()
# Commande.objects.all().delete()
