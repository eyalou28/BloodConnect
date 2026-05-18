from django.contrib import admin
from .models import Produit, Categorie, Fournisseur, Panier, LignePanier, Commande, LigneCommande, CodePromo

admin.site.register(Produit)
admin.site.register(Categorie)
admin.site.register(Fournisseur)
admin.site.register(Panier)
admin.site.register(LignePanier)
admin.site.register(Commande)
admin.site.register(LigneCommande)
admin.site.register(CodePromo)
