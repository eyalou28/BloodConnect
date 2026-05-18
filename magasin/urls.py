from django.urls import include, path
from . import views

urlpatterns = [
    # Products
    path('', views.ProduitListView.as_view(), name='produit_list'),
    path('produit/<int:pk>/', views.ProduitDetailView.as_view(), name='produit_detail'),
    path('produit/<int:pk>/avis/ajouter/', views.ajouter_avis, name='ajouter_avis'),
    path('produit/<int:pk>/avis/modifier/', views.modifier_avis, name='modifier_avis'),
    path('search/image/', views.search_by_image, name='search_by_image'),
    
    # Auth
    path('inscription/', views.inscription, name='inscription'),
    path('connexion/', views.connexion, name='connexion'),
    path('deconnexion/', views.deconnexion, name='deconnexion'),
    
    # Cart
    path('panier/', views.voir_panier, name='voir_panier'),
    path('panier/ajouter/<int:pk>/', views.ajouter_au_panier, name='ajouter_au_panier'),
    path('panier/modifier/<int:pk>/', views.modifier_panier, name='modifier_panier'),
    path('panier/supprimer/<int:pk>/', views.supprimer_du_panier, name='supprimer_du_panier'),
    path('panier/appliquer-promo/', views.appliquer_promo, name='appliquer_promo'),
    path('panier/supprimer-promo/', views.supprimer_promo, name='supprimer_promo'),
    
    # Orders
    path('commande/passer/', views.passer_commande, name='passer_commande'),
    path('commande/historique/', views.CommandeListView.as_view(), name='historique_commandes'),
    path('commande/<int:pk>/', views.CommandeDetailView.as_view(), name='commande_detail'),
    path('commande/<int:pk>/annuler/', views.annuler_commande, name='annuler_commande'),
    path('commande/<int:pk>/facture/', views.telecharger_facture, name='telecharger_facture'),
    
    # Wishlist
    path('wishlist/', views.voir_wishlist, name='voir_wishlist'),
    path('wishlist/toggle/<int:pk>/', views.toggle_wishlist, name='toggle_wishlist'),
    path('wishlist/supprimer/<int:pk>/', views.supprimer_de_wishlist, name='supprimer_de_wishlist'),
    
    # Profile
    path('profil/', views.profil, name='profil'),
    
    # Admin — General
    path('admin/dashboard/', views.AdminDashboardView.as_view(), name='admin_dashboard'),
    path('admin/produits/', views.ManageProduitListView.as_view(), name='manage_produits'),
    path('admin/produits/create/', views.ProduitCreateView.as_view(), name='produit_create'),
    path('admin/produits/<int:pk>/update/', views.ProduitUpdateView.as_view(), name='produit_update'),
    path('admin/produits/<int:pk>/delete/', views.ProduitDeleteView.as_view(), name='produit_delete'),
    
    # Admin — Promos
    path('admin/promos/', views.ManagePromoListView.as_view(), name='manage_promos'),
    path('admin/promos/create/', views.PromoCreateView.as_view(), name='promo_create'),
    path('admin/promos/<int:pk>/update/', views.PromoUpdateView.as_view(), name='promo_update'),
    path('admin/promos/<int:pk>/toggle/', views.toggle_promo_status, name='promo_toggle'),
    
    # Admin — Fournisseurs
    path('admin/fournisseurs/', views.ManageFournisseurListView.as_view(), name='manage_fournisseurs'),
    path('admin/fournisseurs/creer/', views.FournisseurCreateView.as_view(), name='fournisseur_create'),
    path('admin/fournisseurs/modifier/<int:pk>/', views.FournisseurUpdateView.as_view(), name='fournisseur_update'),
    path('admin/fournisseurs/supprimer/<int:pk>/', views.FournisseurDeleteView.as_view(), name='fournisseur_delete'),
    
    # Admin — Categories
    path('admin/categories/', views.ManageCategorieListView.as_view(), name='manage_categories'),
    path('admin/categories/creer/', views.CategorieCreateView.as_view(), name='categorie_create'),
    path('admin/categories/modifier/<int:pk>/', views.CategorieUpdateView.as_view(), name='categorie_update'),
    path('admin/categories/supprimer/<int:pk>/', views.CategorieDeleteView.as_view(), name='categorie_delete'),

    # Admin — Commandes Management
    path('admin/commandes/', views.admin_gerer_commandes, name='admin_gerer_commandes'),
    path('admin/commandes/<int:pk>/', views.admin_commande_detail_manage, name='admin_commande_detail_manage'),

    # Admin — Livreurs Management
    path('admin/livreurs/', views.admin_gerer_livreurs, name='admin_gerer_livreurs'),
    path('admin/livreurs/creer/', views.admin_livreur_create, name='admin_livreur_create'),
    path('admin/livreurs/<int:pk>/modifier/', views.admin_livreur_update, name='admin_livreur_update'),
    path('admin/livreurs/<int:pk>/supprimer/', views.admin_livreur_delete, name='admin_livreur_delete'),

    # Livreur
    path('livreur/dashboard/', views.livreur_dashboard, name='livreur_dashboard'),
    path('livreur/commande/<int:pk>/livree/', views.livreur_marquer_livree, name='livreur_marquer_livree'),

    path('api/', include('magasin.api_urls')),
]