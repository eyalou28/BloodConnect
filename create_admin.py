import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "website2026.settings")
django.setup()

from django.contrib.auth.models import User
from magasin.models import ClientMagasin

# Créer l'utilisateur s'il n'existe pas
if not User.objects.filter(username='admin').exists():
    user = User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    ClientMagasin.objects.create(user=user, is_magasin_client=True)
    print("Succès : Le compte admin a été créé ! (Utilisateur: admin, Mot de passe: admin123)")
else:
    print("Info : Le compte 'admin' existe déjà.")
    
    # Assurons-nous qu'il a bien un profil ClientMagasin sinon il ne pourra pas voir l'interface du magasin
    user = User.objects.get(username='admin')
    if not hasattr(user, 'client_magasin'):
        ClientMagasin.objects.create(user=user, is_magasin_client=True)
        print("Info : Le profil ClientMagasin a été ajouté au compte admin existant.")
