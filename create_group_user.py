import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'website2026.settings')
django.setup()

from django.contrib.auth.models import User, Group, Permission
from django.contrib.contenttypes.models import ContentType
from magasin.models import Produit

# Create the group 'groupeDSI'
group, created = Group.objects.get_or_create(name='groupeDSI')
if created:
    print("✓ Groupe 'groupeDSI' créé")
else:
    print("✓ Groupe 'groupeDSI' existe déjà")

# Get content type for Produit model
content_type = ContentType.objects.get_for_model(Produit)

# Get CRUD permissions for Produit
permissions = Permission.objects.filter(
    content_type=content_type,
    codename__in=['add_produit', 'change_produit', 'delete_produit', 'view_produit']
)

# Add permissions to group
for perm in permissions:
    group.permissions.add(perm)
    print(f"  ✓ Permission '{perm.codename}' ajoutée au groupe")

# Create second user and assign to group
user, created = User.objects.get_or_create(
    username='dsi_user',
    defaults={
        'first_name': 'DSI',
        'last_name': 'User',
        'email': 'dsi@example.com',
    }
)

if created:
    user.set_password('dsi123')
    user.save()
    print(f"\n✓ Utilisateur 'dsi_user' créé")
else:
    print(f"\n✓ Utilisateur 'dsi_user' existe déjà")

# Add user to group
user.groups.add(group)
user.save()
print(f"✓ Utilisateur 'dsi_user' ajouté au groupe 'groupeDSI'")

print("\n" + "="*50)
print("CREDENTIALS FOR DSI USER:")
print("="*50)
print(f"  Username: dsi_user")
print(f"  Password: dsi123")
print(f"  Group: groupeDSI (CRUD permissions on Produit)")
print("\nAccess admin at: http://127.0.0.1:8000/admin")
