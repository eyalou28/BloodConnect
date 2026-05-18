from django import forms
from django.contrib.auth.models import User
from .models import Produit, Categorie, Fournisseur, CodePromo, Avis


class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categorie
        fields = ['name']


class FournisseurForm(forms.ModelForm):
    class Meta:
        model = Fournisseur
        fields = ['nom', 'adresse', 'email', 'telephone']


class AvisForm(forms.ModelForm):
    class Meta:
        model = Avis
        fields = ['note', 'commentaire']
        widgets = {
            'note': forms.Select(choices=[(i, f"{i} ⭐") for i in range(1, 6)]),
            'commentaire': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Partagez votre expérience...'}),
        }


class ProduitForm(forms.ModelForm):
    class Meta:
        model = Produit
        fields = ['libelle', 'description', 'prix', 'image', 'stock', 'categorie', 'fournisseur']


class UserRegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput)
    confirm_password = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ['username', 'email', 'password']

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if password != confirm_password:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        return cleaned_data


class CodePromoForm(forms.ModelForm):
    class Meta:
        model = CodePromo
        fields = ['code', 'type_reduction', 'valeur', 'date_expiration', 'nombre_utilisations_max', 'actif']
        widgets = {
            'date_expiration': forms.DateInput(attrs={'type': 'date'}),
        }


# ─── Livreur Forms ─────────────────────────────────────────────────────────────
from .models import ProfilLivreur, Commande


class LivreurCreationForm(forms.Form):
    """Form to create a new livreur account (User + ProfilLivreur)."""
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'placeholder': "Nom d'utilisateur", 'class': 'form-control'})
    )
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={'placeholder': 'Email (optionnel)', 'class': 'form-control'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Mot de passe', 'class': 'form-control'}),
        min_length=6
    )
    telephone = forms.CharField(
        max_length=20, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Téléphone', 'class': 'form-control'})
    )
    vehicule = forms.CharField(
        max_length=100, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Ex: Moto, Voiture, Vélo', 'class': 'form-control'})
    )
    zone_livraison = forms.CharField(
        max_length=200, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Zone géographique couverte', 'class': 'form-control'})
    )
    actif = forms.BooleanField(required=False, initial=True)

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Ce nom d'utilisateur est déjà pris.")
        return username


class LivreurUpdateForm(forms.Form):
    """Form to update an existing livreur profile."""
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={'placeholder': 'Email (optionnel)', 'class': 'form-control'})
    )
    telephone = forms.CharField(
        max_length=20, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Téléphone', 'class': 'form-control'})
    )
    vehicule = forms.CharField(
        max_length=100, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Ex: Moto, Voiture, Vélo', 'class': 'form-control'})
    )
    zone_livraison = forms.CharField(
        max_length=200, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Zone géographique couverte', 'class': 'form-control'})
    )
    actif = forms.BooleanField(required=False)


class CommandeGestionForm(forms.ModelForm):
    """Admin form to manage a commande: status, livreur, delivery date, notes."""
    class Meta:
        model = Commande
        fields = ['statut', 'livreur', 'date_livraison_prevue', 'note_livraison']
        widgets = {
            'statut': forms.Select(attrs={'class': 'form-select'}),
            'livreur': forms.Select(attrs={'class': 'form-select'}),
            'date_livraison_prevue': forms.DateInput(
                attrs={'type': 'date', 'class': 'form-control'}
            ),
            'note_livraison': forms.Textarea(
                attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Notes pour le livreur...'}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show active livreurs in the dropdown
        self.fields['livreur'].queryset = User.objects.filter(
            profil_livreur__isnull=False,
            profil_livreur__actif=True
        )
        self.fields['livreur'].required = False
        self.fields['livreur'].empty_label = "— Non assigné —"