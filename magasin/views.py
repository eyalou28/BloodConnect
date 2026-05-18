from django.shortcuts import render, get_object_or_404, redirect
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, TemplateView
from django.urls import reverse_lazy
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.http import HttpResponse
from django.db.models import Q, Sum, Avg, Count
from functools import wraps
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from .models import Produit, Categorie, Panier, LignePanier, Commande, LigneCommande, ClientMagasin, Wishlist, CodePromo, Avis, Fournisseur, ProfilLivreur
from .forms import ProduitForm, UserRegistrationForm, CodePromoForm, CategorieForm, FournisseurForm, AvisForm, LivreurCreationForm, LivreurUpdateForm, CommandeGestionForm
from decimal import Decimal
import base64
import ollama
import logging
import os
from django.core.files.storage import FileSystemStorage
from django.conf import settings
from rest_framework import viewsets
from .serializers import CategorieSerializer, ProduitSerializer

logger = logging.getLogger(__name__)


# --- Custom Security ---

def magasin_login_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('connexion')
        
        # Ensure regular users have a client profile (seamlessly)
        if not request.user.is_staff and not hasattr(request.user, 'client_magasin'):
            ClientMagasin.objects.create(user=request.user)
            
        return view_func(request, *args, **kwargs)
    return _wrapped_view

class MagasinRequiredMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        
        # Ensure regular users have a client profile
        if not request.user.is_staff and not hasattr(request.user, 'client_magasin'):
            ClientMagasin.objects.create(user=request.user)
            
        return super().dispatch(request, *args, **kwargs)

# --- Product Views ---
class ProduitListView(ListView):
    model = Produit
    template_name = 'magasin/produit_list.html'
    context_object_name = 'produits'

    def dispatch(self, request, *args, **kwargs):
        # Admins should be able to see the products too
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        queryset = Produit.objects.all()
        
        # Search
        q = self.request.GET.get('q', '')
        if q:
            queryset = queryset.filter(Q(libelle__icontains=q) | Q(description__icontains=q))
        
        # Price Filters
        prix_min = self.request.GET.get('prix_min')
        prix_max = self.request.GET.get('prix_max')
        if prix_min:
            queryset = queryset.filter(prix__gte=prix_min)
        if prix_max:
            queryset = queryset.filter(prix__lte=prix_max)
        
        # Stock Filter
        stock_only = self.request.GET.get('stock')
        if stock_only == '1':
            queryset = queryset.filter(stock__gt=0)
            
        # Sorting
        tri = self.request.GET.get('tri', '')
        if tri == 'prix_asc':
            queryset = queryset.order_by('prix')
        elif tri == 'prix_desc':
            queryset = queryset.order_by('-prix')
        elif tri == 'nouveautes':
            queryset = queryset.order_by('-id')
        elif tri == 'nom':
            queryset = queryset.order_by('libelle')
            
        queryset = queryset.annotate(
            avg_note=Avg('avis__note'),
            count_avis=Count('avis')
        )
        
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Get the filtered products
        filtered_produits = self.get_queryset()
        
        # Best sellers (top 3 all-time)
        meilleures_ventes = Produit.objects.annotate(
            total_vendus=Sum('lignecommande__quantite', filter=~Q(lignecommande__commande__statut='annulee'))
        ).order_by('-total_vendus')[:3]
        context['meilleures_ventes_ids'] = list(meilleures_ventes.values_list('id', flat=True))
        
        # Get IDs of categories that have at least one product in the filtered list
        active_cat_ids = filtered_produits.values_list('categorie_id', flat=True).distinct()
        
        # Only show categories that have products matching the filters
        context['categories'] = Categorie.objects.filter(id__in=active_cat_ids).prefetch_related('produit_set')
        
        context['wishlist_ids'] = []
        if self.request.user.is_authenticated:
            context['wishlist_ids'] = Wishlist.objects.filter(client=self.request.user).values_list('produit_id', flat=True)
            
        return context

class ProduitDetailView(DetailView):
    model = Produit
    template_name = 'magasin/produit_detail.html'
    context_object_name = 'produit'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        produit = self.get_object()
        # Similar products
        context['similaires'] = Produit.objects.filter(
            categorie=produit.categorie
        ).exclude(pk=produit.pk)[:4]
        
        context['in_wishlist'] = False
        context['a_commande'] = False
        context['mon_avis'] = None
        
        if self.request.user.is_authenticated:
            context['in_wishlist'] = Wishlist.objects.filter(client=self.request.user, produit=produit).exists()
            context['a_commande'] = Commande.objects.filter(
                client=self.request.user,
                lignes__produit=produit
            ).exclude(statut='annulee').exists()
            context['mon_avis'] = Avis.objects.filter(produit=produit, client=self.request.user).first()
            
        # Reviews stats
        avis_list = produit.avis.all().order_by('-date_avis')
        context['avis_list'] = avis_list
        context['avg_note'] = avis_list.aggregate(Avg('note'))['note__avg']
        context['count_avis'] = avis_list.count()
            
        return context

# --- Avis Views ---
@magasin_login_required
def ajouter_avis(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    
    # Verify user ordered it
    a_commande = Commande.objects.filter(
        client=request.user,
        lignes__produit=produit
    ).exclude(statut='annulee').exists()
    
    if not a_commande:
        messages.error(request, "Vous devez avoir commandé ce produit pour laisser un avis.")
        return redirect('produit_detail', pk=produit.pk)
        
    if request.method == 'POST':
        form = AvisForm(request.POST)
        if form.is_valid():
            try:
                avis = form.save(commit=False)
                avis.produit = produit
                avis.client = request.user
                avis.save()
                messages.success(request, "Votre avis a été ajouté avec succès !")
            except Exception as e:
                messages.error(request, "Vous avez déjà laissé un avis pour ce produit.")
        return redirect('produit_detail', pk=produit.pk)
    return redirect('produit_detail', pk=produit.pk)

@magasin_login_required
def modifier_avis(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    avis = get_object_or_404(Avis, produit=produit, client=request.user)
    
    if request.method == 'POST':
        form = AvisForm(request.POST, instance=avis)
        if form.is_valid():
            form.save()
            messages.success(request, "Votre avis a été modifié avec succès !")
        return redirect('produit_detail', pk=produit.pk)
    return redirect('produit_detail', pk=produit.pk)

# --- Auth Views ---
def inscription(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.set_password(form.cleaned_data['password'])
            user.save()
            ClientMagasin.objects.create(user=user)
            messages.success(request, "Compte magasin créé avec succès. Connectez-vous !")
            return redirect('connexion')
    else:
        form = UserRegistrationForm()
    return render(request, 'magasin/inscription.html', {'form': form})

def connexion(request):
    # Redirect already logged in users
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect('admin_dashboard')
        if hasattr(request.user, 'profil_livreur'):
            return redirect('livreur_dashboard')
        return redirect('produit_list')

    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()

            # Staff members are redirected to the admin dashboard
            if user.is_staff:
                login(request, user)
                messages.success(request, f"Bienvenue, Administrateur {user.username} !")
                return redirect('admin_dashboard')

            # Livreur role
            if hasattr(user, 'profil_livreur'):
                login(request, user)
                messages.success(request, f"Bienvenue, {user.username} ! Voici votre dashboard de livraisons.")
                return redirect('livreur_dashboard')

            # Regular users
            login(request, user)
            # Ensure they have a profile
            if not hasattr(user, 'client_magasin'):
                ClientMagasin.objects.create(user=user)

            return redirect('produit_list')
    else:
        form = AuthenticationForm()
    return render(request, 'magasin/connexion.html', {'form': form})

def deconnexion(request):
    logout(request)
    return redirect('connexion')

# --- Cart Views ---
@magasin_login_required
def appliquer_promo(request):
    if request.method == 'POST':
        code = request.POST.get('code_promo')
        if code:
            promo = CodePromo.objects.filter(code=code).first()
            if promo and promo.est_valide():
                request.session['promo_code'] = promo.code
                messages.success(request, f"Code promo '{promo.code}' appliqué avec succès.")
            else:
                messages.error(request, "Code promo invalide ou expiré.")
    return redirect('voir_panier')

@magasin_login_required
def supprimer_promo(request):
    if 'promo_code' in request.session:
        del request.session['promo_code']
        messages.success(request, "Code promo retiré.")
    return redirect('voir_panier')

@magasin_login_required
def voir_panier(request):
    panier, created = Panier.objects.get_or_create(client=request.user)
    context = {'panier': panier}
    
    sous_total = panier.get_total()
    reduction = Decimal(0)
    promo_code = request.session.get('promo_code')
    promo_obj = None

    if promo_code:
        promo_obj = CodePromo.objects.filter(code=promo_code).first()
        if promo_obj and promo_obj.est_valide():
            if promo_obj.type_reduction == 'pourcentage':
                reduction = (sous_total * promo_obj.valeur) / Decimal(100)
            else:
                reduction = promo_obj.valeur
            if reduction > sous_total:
                reduction = sous_total
            context['promo'] = promo_obj
            context['reduction'] = reduction
        else:
            del request.session['promo_code']
    
    context['total_apres_reduction'] = sous_total - reduction

    return render(request, 'magasin/panier.html', context)

@magasin_login_required
def ajouter_au_panier(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    panier, created = Panier.objects.get_or_create(client=request.user)
    ligne, created = LignePanier.objects.get_or_create(panier=panier, produit=produit)
    if not created:
        ligne.quantite += 1
        ligne.save()
    return redirect('voir_panier')

@magasin_login_required
def modifier_panier(request, pk):
    ligne = get_object_or_404(LignePanier, pk=pk, panier__client=request.user)
    action = request.POST.get('action')
    if action == 'plus':
        ligne.quantite += 1
        ligne.save()
    elif action == 'moins':
        if ligne.quantite > 1:
            ligne.quantite -= 1
            ligne.save()
        else:
            ligne.delete()
    return redirect('voir_panier')

@magasin_login_required
def supprimer_du_panier(request, pk):
    ligne = get_object_or_404(LignePanier, pk=pk, panier__client=request.user)
    ligne.delete()
    return redirect('voir_panier')

# --- Order Views ---
@magasin_login_required
def passer_commande(request):
    panier = get_object_or_404(Panier, client=request.user)
    if not panier.lignes.exists():
        messages.error(request, "Votre panier est vide.")
        return redirect('produit_list')
    
    sous_total = panier.get_total()
    reduction = Decimal(0)
    promo_code = request.session.get('promo_code')
    promo_obj = None

    if promo_code:
        promo_obj = CodePromo.objects.filter(code=promo_code).first()
        if promo_obj and promo_obj.est_valide():
            if promo_obj.type_reduction == 'pourcentage':
                reduction = (sous_total * promo_obj.valeur) / Decimal(100)
            else:
                reduction = promo_obj.valeur
            if reduction > sous_total:
                reduction = sous_total

    total_apres_reduction = sous_total - reduction

    if request.method == 'POST':
        commande = Commande.objects.create(
            client=request.user,
            total_avant_reduction=sous_total,
            reduction=reduction,
            total_apres_reduction=total_apres_reduction,
            total=total_apres_reduction,
            code_promo=promo_obj if promo_obj and promo_obj.est_valide() else None
        )
        if commande.code_promo:
            commande.code_promo.nombre_utilisations_actuel += 1
            commande.code_promo.save()
            
        for ligne in panier.lignes.all():
            LigneCommande.objects.create(
                commande=commande,
                produit=ligne.produit,
                quantite=ligne.quantite,
                prix_unitaire=ligne.produit.prix
            )
            ligne.produit.stock -= ligne.quantite
            ligne.produit.save()
        
        panier.lignes.all().delete()
        if 'promo_code' in request.session:
            del request.session['promo_code']

        messages.success(request, "Commande passée avec succès !")
        return redirect('historique_commandes')
    
    context = {
        'panier': panier,
        'sous_total': sous_total,
        'reduction': reduction,
        'promo': promo_obj,
        'total_apres_reduction': total_apres_reduction
    }
    return render(request, 'magasin/passer_commande.html', context)

@magasin_login_required
def annuler_commande(request, pk):
    commande = get_object_or_404(Commande, pk=pk, client=request.user)
    if request.method == 'POST' and commande.statut == 'en_attente':
        commande.statut = 'annulee'
        commande.save()
        for ligne in commande.lignes.all():
            ligne.produit.stock += ligne.quantite
            ligne.produit.save()
        messages.success(request, "Commande annulée avec succès.")
    else:
        messages.error(request, "Impossible d'annuler cette commande.")
    return redirect('historique_commandes')

@magasin_login_required
def telecharger_facture(request, pk):
    commande = get_object_or_404(Commande, pk=pk, client=request.user)
    if commande.statut == 'annulee':
        messages.error(request, "Impossible de télécharger la facture d'une commande annulée.")
        return redirect('historique_commandes')

    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    p.setFont("Helvetica-Bold", 24)
    p.drawCentredString(width/2, height - 60, "Magasin")
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, height - 120, f"Facture #COMMANDE-{commande.id}")
    p.setFont("Helvetica", 12)
    p.drawString(50, height - 140, f"Date: {commande.date_commande.strftime('%d/%m/%Y %H:%M')}")
    p.drawString(50, height - 160, f"Client: {commande.client.username}")
    p.drawString(50, height - 180, f"Email: {commande.client.email}")
    y = height - 230
    p.setFont("Helvetica-Bold", 12)
    p.drawString(50, y, "Produit")
    p.drawRightString(300, y, "Quantité")
    p.drawRightString(450, y, "Prix Unitaire")
    p.drawRightString(550, y, "Sous-total")
    p.line(50, y - 5, 550, y - 5)
    y -= 25
    p.setFont("Helvetica", 12)
    for ligne in commande.lignes.all():
        if y < 100:
            p.showPage()
            y = height - 100
        p.drawString(50, y, ligne.produit.libelle)
        p.drawRightString(300, y, str(ligne.quantite))
        p.drawRightString(450, y, f"{ligne.prix_unitaire:.3f} DT")
        p.drawRightString(550, y, f"{ligne.get_sous_total():.3f} DT")
        y -= 20
    p.line(50, y, 550, y)
    y -= 30
    p.setFont("Helvetica-Bold", 14)
    if commande.code_promo:
        p.setFont("Helvetica", 12)
        p.drawRightString(550, y, f"Sous-total: {commande.total_avant_reduction:.3f} DT")
        y -= 20
        if commande.code_promo.type_reduction == 'pourcentage':
            promo_text = f"Code promo applique: {commande.code_promo.code} (-{commande.code_promo.valeur}%)"
        else:
            promo_text = f"Code promo applique: {commande.code_promo.code} (-{commande.code_promo.valeur} DT)"
        p.drawString(300, y, promo_text)
        p.drawRightString(550, y, f"-{commande.reduction:.3f} DT")
        y -= 25
        p.setFont("Helvetica-Bold", 14)
    p.drawRightString(550, y, f"Total TTC: {commande.total:.3f} DT")
    p.setFont("Helvetica-Oblique", 10)
    p.drawCentredString(width/2, 50, "Merci pour votre achat !")
    p.showPage()
    p.save()
    buffer.seek(0)
    filename = f"Facture_Magasin_{commande.id}.pdf"
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response

class CommandeListView(MagasinRequiredMixin, ListView):
    model = Commande
    template_name = 'magasin/historique_commandes.html'
    context_object_name = 'commandes'
    login_url = '/magasin/connexion/'
    def get_queryset(self):
        return Commande.objects.filter(client=self.request.user).order_by('-date_commande')

class CommandeDetailView(MagasinRequiredMixin, DetailView):
    model = Commande
    template_name = 'magasin/commande_detail.html'
    context_object_name = 'commande'
    login_url = '/magasin/connexion/'
    def get_queryset(self):
        return Commande.objects.filter(client=self.request.user)

# --- Wishlist Views ---
@magasin_login_required
def voir_wishlist(request):
    wishlist = Wishlist.objects.filter(client=request.user)
    return render(request, 'magasin/wishlist.html', {'wishlist': wishlist})

@magasin_login_required
def toggle_wishlist(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    wishlist_item = Wishlist.objects.filter(client=request.user, produit=produit).first()
    
    if wishlist_item:
        wishlist_item.delete()
        # No message for toggle if it's from list/detail to keep it smooth
    else:
        Wishlist.objects.create(client=request.user, produit=produit)
        
    return redirect(request.META.get('HTTP_REFERER', 'produit_list'))

@magasin_login_required
def supprimer_de_wishlist(request, pk):
    item = get_object_or_404(Wishlist, pk=pk, client=request.user)
    item.delete()
    return redirect('voir_wishlist')

# --- Admin/Staff Views ---
class StaffRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff

class ManageProduitListView(MagasinRequiredMixin, StaffRequiredMixin, ListView):
    model = Produit
    template_name = 'magasin/admin_produits.html'
    context_object_name = 'produits'
    login_url = '/magasin/connexion/'

class ProduitCreateView(MagasinRequiredMixin, StaffRequiredMixin, CreateView):
    model = Produit
    form_class = ProduitForm
    template_name = 'magasin/produit_form.html'
    success_url = reverse_lazy('manage_produits')
    login_url = '/magasin/connexion/'

class ProduitUpdateView(MagasinRequiredMixin, StaffRequiredMixin, UpdateView):
    model = Produit
    form_class = ProduitForm
    template_name = 'magasin/produit_form.html'
    success_url = reverse_lazy('manage_produits')
    login_url = '/magasin/connexion/'

class ProduitDeleteView(MagasinRequiredMixin, StaffRequiredMixin, DeleteView):
    model = Produit
    template_name = 'magasin/produit_confirm_delete.html'
    success_url = reverse_lazy('manage_produits')
    login_url = '/magasin/connexion/'

@magasin_login_required
def profil(request):
    return render(request, 'magasin/profil.html', {'user': request.user})

class ManagePromoListView(MagasinRequiredMixin, StaffRequiredMixin, ListView):
    model = CodePromo
    template_name = 'magasin/admin_promos.html'
    context_object_name = 'promos'
    login_url = '/magasin/connexion/'

class PromoCreateView(MagasinRequiredMixin, StaffRequiredMixin, CreateView):
    model = CodePromo
    form_class = CodePromoForm
    template_name = 'magasin/promo_form.html'
    success_url = reverse_lazy('manage_promos')
    login_url = '/magasin/connexion/'

class PromoUpdateView(MagasinRequiredMixin, StaffRequiredMixin, UpdateView):
    model = CodePromo
    form_class = CodePromoForm
    template_name = 'magasin/promo_form.html'
    success_url = reverse_lazy('manage_promos')
    login_url = '/magasin/connexion/'

@magasin_login_required
def toggle_promo_status(request, pk):
    if not request.user.is_staff:
        return redirect('produit_list')
    promo = get_object_or_404(CodePromo, pk=pk)
    promo.actif = not promo.actif
    promo.save()
    return redirect('manage_promos')

class AdminDashboardView(MagasinRequiredMixin, StaffRequiredMixin, TemplateView):
    template_name = 'magasin/admin_dashboard.html'
    login_url = '/magasin/connexion/'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_revenus'] = Commande.objects.exclude(statut='annulee').aggregate(Sum('total'))['total__sum'] or Decimal(0)
        context['total_commandes'] = Commande.objects.count()
        context['total_produits'] = Produit.objects.count()
        context['promos_actives'] = CodePromo.objects.filter(actif=True).count()
        context['commandes_recentes'] = Commande.objects.order_by('-date_commande')[:5]
        context['produits_faible_stock'] = Produit.objects.filter(stock__lte=5)
        context['total_categories'] = Categorie.objects.count()
        context['total_fournisseurs'] = Fournisseur.objects.count()
        context['commandes_en_attente'] = Commande.objects.filter(statut='en_attente').count()
        context['total_livreurs'] = ProfilLivreur.objects.filter(actif=True).count()
        return context

# --- Fournisseur Views ---
class ManageFournisseurListView(MagasinRequiredMixin, StaffRequiredMixin, ListView):
    model = Fournisseur
    template_name = 'magasin/fournisseur_list.html'
    context_object_name = 'fournisseurs'
    login_url = '/magasin/connexion/'

class FournisseurCreateView(MagasinRequiredMixin, StaffRequiredMixin, CreateView):
    model = Fournisseur
    form_class = FournisseurForm
    template_name = 'magasin/fournisseur_form.html'
    success_url = reverse_lazy('manage_fournisseurs')
    login_url = '/magasin/connexion/'

class FournisseurUpdateView(MagasinRequiredMixin, StaffRequiredMixin, UpdateView):
    model = Fournisseur
    form_class = FournisseurForm
    template_name = 'magasin/fournisseur_form.html'
    success_url = reverse_lazy('manage_fournisseurs')
    login_url = '/magasin/connexion/'

class FournisseurDeleteView(MagasinRequiredMixin, StaffRequiredMixin, DeleteView):
    model = Fournisseur
    template_name = 'magasin/fournisseur_confirm_delete.html'
    success_url = reverse_lazy('manage_fournisseurs')
    login_url = '/magasin/connexion/'

# --- Categorie Views ---
class ManageCategorieListView(MagasinRequiredMixin, StaffRequiredMixin, ListView):
    model = Categorie
    template_name = 'magasin/categorie_list.html'
    context_object_name = 'categories'
    login_url = '/magasin/connexion/'
    
    def get_queryset(self):
        return Categorie.objects.annotate(nb_produits=Count('produit'))

class CategorieCreateView(MagasinRequiredMixin, StaffRequiredMixin, CreateView):
    model = Categorie
    form_class = CategorieForm
    template_name = 'magasin/categorie_form.html'
    success_url = reverse_lazy('manage_categories')
    login_url = '/magasin/connexion/'

class CategorieUpdateView(MagasinRequiredMixin, StaffRequiredMixin, UpdateView):
    model = Categorie
    form_class = CategorieForm
    template_name = 'magasin/categorie_form.html'
    success_url = reverse_lazy('manage_categories')
    login_url = '/magasin/connexion/'

class CategorieDeleteView(MagasinRequiredMixin, StaffRequiredMixin, DeleteView):
    model = Categorie
    template_name = 'magasin/categorie_confirm_delete.html'
    success_url = reverse_lazy('manage_categories')
    login_url = '/magasin/connexion/'
    
    def post(self, request, *args, **kwargs):
        categorie = self.get_object()
        if categorie.produit_set.exists():
            messages.error(request, "Impossible de supprimer cette catégorie car elle contient des produits.")
            return redirect('manage_categories')
        return super().post(request, *args, **kwargs)

@magasin_login_required
def search_by_image(request):
    if request.method == 'POST' and request.FILES.get('image'):
        image_file = request.FILES['image']
        
        # 1. Validate image
        if image_file.size > 5 * 1024 * 1024:
            messages.error(request, "L'image est trop volumineuse (max 5MB).")
            return redirect('search_by_image')
            
        # 2. Save temporary file to show in results
        fs = FileSystemStorage()
        filename = fs.save(f'temp_search_{request.user.id}_{image_file.name}', image_file)
        uploaded_file_url = fs.url(filename)
        uploaded_file_path = fs.path(filename)
        
        try:
            # 3. Convert to base64 for Ollama
            with open(uploaded_file_path, "rb") as img_file:
                image_base64 = base64.b64encode(img_file.read()).decode('utf-8')
            
            # 4. Get Categories for the AI to choose from
            categories = list(Categorie.objects.values_list('name', flat=True))
            cat_list_str = ", ".join(categories)
            
            # 5. Visual Intelligence Prompt
            # Moondream can sometimes return coordinates [x,y,w,h] if the prompt is too technical.
            # We use a more conversational and descriptive prompt to ensure a text response.
            prompt = (
                f"Analyze this image like a retail expert.\n"
                f"First, tell me which of these categories best fits the object: {cat_list_str}.\n"
                f"Then, describe the object's appearance (color, fabric, pattern) in detail.\n"
                f"Finally, list 5 keywords for a search engine.\n"
                f"Use this EXACT format:\n"
                f"CATEGORY: <category name>\n"
                f"DESCRIPTION: <your detailed description>\n"
                f"KEYWORDS: <keyword1, keyword2, ...>"
            )
            
            response = ollama.generate(
                model='moondream', 
                prompt=prompt,
                images=[image_base64]
            )
            
            ai_output = response['response'].strip()
            logger.info(f"AI Visual Analysis:\n{ai_output}")
            
            # 6. Parse AI Output with robustness
            ai_category = ""
            ai_attributes = ""
            ai_keywords = ""
            
            # Remove any weird coordinate lists if they appear
            import re
            ai_output = re.sub(r'\[[0-9\.,\s]+\]', '', ai_output)
            
            for line in ai_output.split('\n'):
                line = line.strip()
                if not line: continue
                
                if 'CATEGORY:' in line.upper():
                    ai_category = line.split(':', 1)[1].strip()
                elif 'DESCRIPTION:' in line.upper():
                    ai_attributes = line.split(':', 1)[1].strip()
                elif 'KEYWORDS:' in line.upper():
                    ai_keywords = line.split(':', 1)[1].strip()

            # Fallback if the AI ignored the format
            if not ai_attributes:
                ai_attributes = ai_output

            # 7. Translation & Term Extraction
            import re
            translation_map = {
                # Items
                'chair': 'chaise', 'table': 'table', 'couch': 'canapé', 'sofa': 'canapé',
                'bed': 'lit', 'blanket': 'couverture', 'quilt': 'plaid', 'throw': 'plaid',
                'fleece': 'polaire', 'comforter': 'couette', 'duvet': 'couette',
                'pillow': 'oreiller', 'cushion': 'coussin',
                'lamp': 'lampe', 'light': 'luminaire', 'curtain': 'rideau', 'rug': 'tapis',
                'carpet': 'tapis', 't-shirt': 't-shirt', 'shirt': 'chemise', 'pants': 'pantalon',
                'jeans': 'jean', 'dress': 'robe', 'jacket': 'veste', 'coat': 'manteau', 'shoes': 'chaussures',
                'tv': 'télévision', 'television': 'télévision', 'fridge': 'réfrigérateur',
                'refrigerator': 'réfrigérateur', 'oven': 'four', 'microwave': 'microonde',
                'washer': 'lave-linge', 'dishwasher': 'lave-vaisselle', 'vacuum': 'aspirateur',
                'phone': 'téléphone', 'laptop': 'ordinateur', 'watch': 'montre',
                'bottle': 'bouteille', 'cup': 'tasse', 'plate': 'assiette',
                'fruit': 'fruit', 'vegetable': 'légume', 'tomato': 'tomate',
                'banana': 'banane', 'apple': 'pomme', 'egg': 'oeuf', 'milk': 'lait',
                'cheese': 'fromage', 'bread': 'pain', 'coffee': 'café',
                # Colors
                'black': 'noir', 'white': 'blanc', 'grey': 'gris', 'gray': 'gris',
                'red': 'rouge', 'blue': 'bleu', 'green': 'vert', 'yellow': 'jaune',
                'brown': 'marron', 'orange': 'orange', 'purple': 'violet', 'pink': 'rose',
                'beige': 'beige', 'gold': 'or', 'silver': 'argent',
                # Materials/Styles
                'wood': 'bois', 'wooden': 'bois', 'metal': 'métal', 'metallic': 'métal',
                'plastic': 'plastique', 'glass': 'verre', 'leather': 'cuir',
                'fabric': 'tissu', 'cotton': 'coton', 'wool': 'laine', 'silk': 'soie',
                'modern': 'moderne', 'vintage': 'vintage', 'scandinavian': 'scandinave',
                'minimalist': 'minimaliste', 'floral': 'fleurs'
            }
            
            stop_words = {'this', 'that', 'with', 'from', 'each', 'such', 'both', 'some', 'than', 'they', 'have', 'been', 'image', 'photo', 'product', 'category', 'attributes', 'keywords'}
            
            all_words = re.findall(r'\w+', (ai_attributes + " " + ai_keywords).lower())
            search_terms = []
            for w in all_words:
                if w in translation_map:
                    search_terms.append(translation_map[w])
                if len(w) > 3 and w not in stop_words:
                    search_terms.append(w)
            
            search_terms = list(dict.fromkeys(search_terms)) # Unique
            
            # 8. Multi-Stage Query & Ranking
            # Stage 1: Broad search
            search_query = Q()
            for term in search_terms[:20]:
                search_query |= Q(libelle__icontains=term) | Q(description__icontains=term)
            
            # Bonus: Search by category name if AI detected it
            if ai_category:
                search_query |= Q(categorie__name__icontains=ai_category)

            raw_products = Produit.objects.filter(search_query).select_related('categorie').distinct()
            
            # Stage 2: Intelligence Ranking
            ranked_products = []
            for p in raw_products:
                score = 0
                
                # Category match (Highest Priority)
                if ai_category and p.categorie and ai_category.lower() in p.categorie.name.lower():
                    score += 50 
                
                # Title similarity (High Priority)
                p_text = f"{p.libelle} {p.description}".lower()
                for term in search_terms:
                    if term in p_text:
                        score += 5
                        if term in p.libelle.lower():
                            score += 10
                
                # Attribute matching (Visual Intelligence)
                # If the AI said 'gray fabric' and product description says 'gris coton', they match
                ranked_products.append((score, p))
            
            ranked_products.sort(key=lambda x: x[0], reverse=True)
            products = [item[1] for item in ranked_products if item[0] > 0][:15]

            context = {
                'ai_description': ai_attributes if ai_attributes else ai_output,
                'ai_category': ai_category,
                'products': products,
                'uploaded_image_url': uploaded_file_url,
                'wishlist_ids': Wishlist.objects.filter(client=request.user).values_list('produit_id', flat=True) if request.user.is_authenticated else []
            }
            
            return render(request, 'magasin/search_results.html', context)
            
        except Exception as e:
            logger.error(f"AI Search Error: {str(e)}")
            messages.error(request, f"Erreur lors de l'analyse AI : {str(e)}")
            return redirect('search_by_image')
        finally:
            pass
            
    return render(request, 'magasin/search_by_image.html')

class CategorieViewset(viewsets.ModelViewSet):
    queryset = Categorie.objects.all()
    serializer_class = CategorieSerializer

class ProduitViewset(viewsets.ModelViewSet):
    serializer_class = ProduitSerializer

    def get_queryset(self):
        queryset = Produit.objects.all()
        categorie_id = self.request.query_params.get('categorie_id')
        if categorie_id:
            queryset = queryset.filter(categorie__id=categorie_id)
        return queryset


# ─── Admin — Gestion des Commandes ────────────────────────────────────────────

def admin_required(view_func):
    """Decorator: staff only, else redirect to connexion."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            return redirect('connexion')
        return view_func(request, *args, **kwargs)
    return _wrapped


def livreur_required(view_func):
    """Decorator: livreur only (has a ProfilLivreur), else redirect."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('connexion')
        if not hasattr(request.user, 'profil_livreur'):
            messages.error(request, "Accès réservé aux livreurs.")
            return redirect('produit_list')
        return view_func(request, *args, **kwargs)
    return _wrapped


@admin_required
def admin_gerer_commandes(request):
    """Admin: list all commandes with filters."""
    commandes = Commande.objects.all().select_related('client', 'livreur').order_by('-date_commande')

    # Filters
    statut_filter = request.GET.get('statut', '')
    date_filter = request.GET.get('date', '')
    livreur_filter = request.GET.get('livreur', '')

    if statut_filter:
        commandes = commandes.filter(statut=statut_filter)
    if date_filter:
        commandes = commandes.filter(date_commande__date=date_filter)
    if livreur_filter:
        if livreur_filter == 'non_assigne':
            commandes = commandes.filter(livreur__isnull=True)
        else:
            commandes = commandes.filter(livreur__id=livreur_filter)

    livreurs = User.objects.filter(profil_livreur__isnull=False, profil_livreur__actif=True)
    context = {
        'commandes': commandes,
        'livreurs': livreurs,
        'statut_filter': statut_filter,
        'date_filter': date_filter,
        'livreur_filter': livreur_filter,
        'statut_choices': Commande.STATUT_CHOICES,
        'total_en_attente': Commande.objects.filter(statut='en_attente').count(),
        'total_en_livraison': Commande.objects.filter(statut='en_livraison').count(),
    }
    return render(request, 'magasin/admin_gerer_commandes.html', context)


@admin_required
def admin_commande_detail_manage(request, pk):
    """Admin: view + edit a commande (status, livreur, delivery date, notes)."""
    commande = get_object_or_404(Commande, pk=pk)
    if request.method == 'POST':
        form = CommandeGestionForm(request.POST, instance=commande)
        if form.is_valid():
            form.save()
            messages.success(request, f"Commande #{commande.id} mise à jour avec succès.")
            return redirect('admin_gerer_commandes')
    else:
        form = CommandeGestionForm(instance=commande)
    context = {
        'commande': commande,
        'form': form,
    }
    return render(request, 'magasin/admin_commande_detail.html', context)


# ─── Admin — Gestion des Livreurs ─────────────────────────────────────────────

@admin_required
def admin_gerer_livreurs(request):
    """Admin: list all livreurs."""
    livreurs = ProfilLivreur.objects.select_related('user').all()
    context = {
        'livreurs': livreurs,
    }
    return render(request, 'magasin/admin_gerer_livreurs.html', context)


@admin_required
def admin_livreur_create(request):
    """Admin: create a new livreur."""
    if request.method == 'POST':
        form = LivreurCreationForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            user = User.objects.create_user(
                username=d['username'],
                email=d.get('email', ''),
                password=d['password'],
            )
            ProfilLivreur.objects.create(
                user=user,
                telephone=d.get('telephone', ''),
                vehicule=d.get('vehicule', ''),
                zone_livraison=d.get('zone_livraison', ''),
                actif=d.get('actif', True),
            )
            messages.success(request, f"Livreur '{user.username}' créé avec succès.")
            return redirect('admin_gerer_livreurs')
    else:
        form = LivreurCreationForm()
    return render(request, 'magasin/livreur_form.html', {'form': form, 'action': 'Créer'})


@admin_required
def admin_livreur_update(request, pk):
    """Admin: update an existing livreur."""
    profil = get_object_or_404(ProfilLivreur, pk=pk)
    if request.method == 'POST':
        form = LivreurUpdateForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            profil.user.email = d.get('email', '')
            profil.user.save()
            profil.telephone = d.get('telephone', '')
            profil.vehicule = d.get('vehicule', '')
            profil.zone_livraison = d.get('zone_livraison', '')
            profil.actif = d.get('actif', True)
            profil.save()
            messages.success(request, f"Profil de '{profil.user.username}' mis à jour.")
            return redirect('admin_gerer_livreurs')
    else:
        initial = {
            'email': profil.user.email,
            'telephone': profil.telephone,
            'vehicule': profil.vehicule,
            'zone_livraison': profil.zone_livraison,
            'actif': profil.actif,
        }
        form = LivreurUpdateForm(initial=initial)
    return render(request, 'magasin/livreur_form.html', {
        'form': form,
        'action': 'Modifier',
        'livreur': profil,
    })


@admin_required
def admin_livreur_delete(request, pk):
    """Admin: delete a livreur (POST only)."""
    profil = get_object_or_404(ProfilLivreur, pk=pk)
    if request.method == 'POST':
        username = profil.user.username
        profil.user.delete()  # cascade deletes ProfilLivreur
        messages.success(request, f"Livreur '{username}' supprimé.")
    return redirect('admin_gerer_livreurs')


# ─── Livreur — Dashboard & Actions ────────────────────────────────────────────

@livreur_required
def livreur_dashboard(request):
    """Livreur: see their assigned commandes, filtered by date."""
    from datetime import date as date_today
    date_filtre = request.GET.get('date', str(date_today.today()))

    commandes = Commande.objects.filter(
        livreur=request.user,
        date_livraison_prevue=date_filtre,
    ).select_related('client').order_by('date_commande')

    context = {
        'commandes': commandes,
        'date_filtre': date_filtre,
        'profil': request.user.profil_livreur,
        'total_livrees': Commande.objects.filter(livreur=request.user, statut='livree').count(),
        'total_en_cours': Commande.objects.filter(livreur=request.user, statut='en_livraison').count(),
    }
    return render(request, 'magasin/livreur_dashboard.html', context)


@livreur_required
def livreur_marquer_livree(request, pk):
    """Livreur: mark an assigned commande as 'livree'."""
    commande = get_object_or_404(Commande, pk=pk, livreur=request.user)
    if request.method == 'POST':
        if commande.statut == 'en_livraison':
            commande.statut = 'livree'
            commande.save()
            messages.success(request, f"Commande #{commande.id} marquée comme livrée !")
        else:
            messages.error(request, "Cette commande ne peut pas être marquée comme livrée dans son état actuel.")
    return redirect('livreur_dashboard')