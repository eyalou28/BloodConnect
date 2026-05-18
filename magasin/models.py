from django.db import models
from django.contrib.auth.models import User
from datetime import date


class ProfilLivreur(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil_livreur')
    telephone = models.CharField(max_length=20, blank=True)
    vehicule = models.CharField(max_length=100, blank=True, help_text="Ex: Moto, Voiture, Vélo")
    zone_livraison = models.CharField(max_length=200, blank=True, help_text="Zone géographique couverte")
    actif = models.BooleanField(default=True)

    def __str__(self):
        return f"Livreur: {self.user.username}"

class ClientMagasin(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='client_magasin')
    telephone = models.CharField(max_length=20, blank=True)
    adresse = models.TextField(blank=True)
    date_inscription = models.DateTimeField(auto_now_add=True)
    is_magasin_client = models.BooleanField(default=True)

    def __str__(self):
        return f"Client: {self.user.username}"

class Categorie(models.Model):
    name = models.CharField(max_length=50)
    
    def __str__(self):
        return self.name

class Fournisseur(models.Model):
    nom = models.CharField(max_length=100)
    adresse = models.TextField()
    email = models.EmailField()
    telephone = models.CharField(max_length=8)
    
    def __str__(self):
        return self.nom

class Produit(models.Model):
    libelle = models.CharField(max_length=100)
    description = models.TextField(default='Non définie')
    prix = models.DecimalField(max_digits=10, decimal_places=3)
    image = models.ImageField(upload_to='produits/', null=True, blank=True)
    stock = models.IntegerField(default=100)
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT, null=True)
    fournisseur = models.ForeignKey(Fournisseur, on_delete=models.SET_NULL, null=True)
  
    def __str__(self):
        return self.libelle

class Panier(models.Model):
    client = models.OneToOneField(User, on_delete=models.CASCADE, related_name='panier')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Panier de {self.client.username}"

    def get_total(self):
        return sum(item.get_sous_total() for item in self.lignes.all())
    
    def get_items_count(self):
        return sum(item.quantite for item in self.lignes.all())

class LignePanier(models.Model):
    panier = models.ForeignKey(Panier, on_delete=models.CASCADE, related_name='lignes')
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE)
    quantite = models.IntegerField(default=1)

    def get_sous_total(self):
        return self.produit.prix * self.quantite

class CodePromo(models.Model):
    TYPE_CHOICES = [
        ('pourcentage', 'Pourcentage'),
        ('montant_fixe', 'Montant fixe'),
    ]
    code = models.CharField(max_length=50, unique=True)
    type_reduction = models.CharField(max_length=20, choices=TYPE_CHOICES)
    valeur = models.DecimalField(max_digits=10, decimal_places=3)
    date_expiration = models.DateField()
    nombre_utilisations_max = models.IntegerField(default=100)
    nombre_utilisations_actuel = models.IntegerField(default=0)
    actif = models.BooleanField(default=True)

    def __str__(self):
        return self.code

    def est_valide(self):
        return self.actif and self.date_expiration >= date.today() and self.nombre_utilisations_actuel < self.nombre_utilisations_max

class Commande(models.Model):
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('confirmee', 'Confirmée'),
        ('en_livraison', 'En livraison'),
        ('livree', 'Livrée'),
        ('annulee', 'Annulée'),
    ]
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='commandes')
    date_commande = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    code_promo = models.ForeignKey(CodePromo, on_delete=models.SET_NULL, null=True, blank=True)
    reduction = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    total_avant_reduction = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    total_apres_reduction = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    # Delivery fields
    livreur = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='commandes_a_livrer',
        limit_choices_to={'profil_livreur__isnull': False}
    )
    date_livraison_prevue = models.DateField(null=True, blank=True)
    note_livraison = models.TextField(blank=True, default='')

    def __str__(self):
        return f"Commande {self.id} - {self.client.username}"

class LigneCommande(models.Model):
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='lignes')
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE)
    quantite = models.IntegerField()
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=3)

    def get_sous_total(self):
        return self.prix_unitaire * self.quantite

class Wishlist(models.Model):
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist_items')
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE)
    date_ajout = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('client', 'produit')

    def __str__(self):
        return f"Wishlist: {self.client.username} - {self.produit.libelle}"

class Avis(models.Model):
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name='avis')
    client = models.ForeignKey(User, on_delete=models.CASCADE)
    note = models.IntegerField(choices=[(i,i) for i in range(1,6)])
    commentaire = models.TextField()
    date_avis = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('produit', 'client')
        
    def __str__(self):
        return f"Avis de {self.client.username} sur {self.produit.libelle} ({self.note}/5)"
