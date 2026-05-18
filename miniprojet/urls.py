from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='bloodconnect_home'),
    path('login/', views.login_view, name='bloodconnect_login'),
    path('logout/', views.logout_view, name='bloodconnect_logout'),
    path('register/donneur/', views.register_donneur, name='register_donneur'),
    path('register/hopital/', views.register_hopital, name='register_hopital'),
    path('don/ajouter/', views.ajouter_don, name='ajouter_don'),
    path('donneur/dashboard/', views.donneur_dashboard, name='donneur_dashboard'),
    path('hopital/dashboard/', views.hopital_dashboard, name='hopital_dashboard'),
    path('hopital/demande/ajouter/', views.ajouter_demande, name='ajouter_demande'),
    path('hopital/valider/<int:reponse_id>/', views.valider_reponse, name='valider_reponse'),
    path('demande/<int:demande_id>/repondre/', views.repondre_demande, name='repondre_demande'),
    path('campagnes/', views.liste_campagnes, name='liste_campagnes'),
    path('campagne/ajouter/', views.ajouter_campagne, name='ajouter_campagne'),
    path('campagne/<int:campagne_id>/inscrire/', views.inscrire_campagne, name='inscrire_campagne'),
    path('campagne/<int:campagne_id>/modifier-lieu/', views.modifier_campagne_lieu, name='modifier_campagne_lieu'),
    path('admin-stats/', views.admin_stats, name='admin_stats'),
    path('compatibilite/', views.compatibilite, name='compatibilite'),
    path('classement/', views.classement_donneurs, name='classement_donneurs'),
    path('ou-donner/', views.ou_donner, name='ou_donner'),
    path('profil/modifier/', views.modifier_profil, name='modifier_profil'),
    path('donneur/disponibilite/', views.toggle_disponibilite, name='toggle_disponibilite'),
    path('hopital/demande/<int:demande_id>/modifier/', views.modifier_demande, name='modifier_demande'),
    path('hopital/demande/<int:demande_id>/cloturer/', views.cloturer_demande, name='cloturer_demande'),
    path('admin/export-csv/', views.export_donneurs_csv, name='export_donneurs_csv'),
    path('admin/valider-hopital/<int:hopital_id>/', views.valider_hopital, name='valider_hopital'),
    path('admin/hospitals/', views.admin_liste_hopitaux, name='admin_liste_hopitaux'),
    path('admin/hospitals/edit/<int:hopital_id>/', views.admin_modifier_hopital, name='admin_modifier_hopital'),
    path('campagne/inscription/<int:inscription_id>/presence/', views.marquer_presence, name='marquer_presence'),
    
    # Notifications
    path('notifications/', views.mes_notifications, name='mes_notifications'),
    path('notifications/count/', views.notifications_unread_count, name='notif_count'),
    path('notifications/list/', views.notifications_list, name='notif_list'),
    path('notifications/lu/<int:notif_id>/', views.marquer_lu, name='notif_lu'),
    
    # APIs for Map
    path('api/hopitaux/', views.api_hopitaux, name='api_hopitaux'),
    path('api/campagnes/actives/', views.api_campagnes_actives, name='api_campagnes_actives'),
]
