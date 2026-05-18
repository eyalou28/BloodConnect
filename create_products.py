import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'website2026.settings')
django.setup()

from magasin.models import Produit

# Data for 4 new products
new_products = [
    {
        'libelle': 'Chaise',
        'description': 'Chaise roulante',
        'prix': 120.500,
        'type': 'em'
    },
    {
        'libelle': 'Couverture',
        'description': '220x240 double face',
        'prix': 120.000,
        'type': 'em'
    },
    {
        'libelle': 'Confiture',
        'description': 'Boite 400gr',
        'prix': 2.500,
        'type': 'cs'
    },
    {
        'libelle': 'Orange',
        'description': 'Orange tompson',
        'prix': 2.500,
        'type': 'fr'
    }
]

# Create products
created_count = 0
for product_data in new_products:
    product, created = Produit.objects.get_or_create(
        libelle=product_data['libelle'],
        defaults={
            'description': product_data['description'],
            'prix': product_data['prix'],
            'type': product_data['type']
        }
    )
    if created:
        print(f"✓ Produit '{product.libelle}' créé (ID: {product.id})")
        created_count += 1
    else:
        print(f"→ Produit '{product.libelle}' existe déjà (ID: {product.id})")

print(f"\n{'='*50}")
print(f"Total produits créés: {created_count}")
print(f"Total produits dans la BD: {Produit.objects.count()}")
print(f"{'='*50}")
print("\nProchain étape:")
print("1. Allez à http://127.0.0.1:8000/admin/magasin/produit/")
print("2. Téléchargez les images pour chaque produit")
print("3. Editez chaque produit et ajoutez l'image correspondante")
