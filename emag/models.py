from django.db import models

class Categorie(models.Model):
    name = models.CharField(max_length=50)
    
    def __str__(self):
        return self.name

class Produit(models.Model):
    libelle = models.CharField(max_length=100)
    description = models.TextField(default='Non définie')
    prix = models.DecimalField(max_digits=10, decimal_places=3)
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT, null=True)
    
    def __str__(self):
        return self.libelle