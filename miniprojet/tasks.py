from celery import shared_task
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from .models import DemandeUrgente, Donneur

@shared_task
def alerter_donneurs_compatibles(demande_id):
    try:
        demande = DemandeUrgente.objects.get(id=demande_id)
    except DemandeUrgente.DoesNotExist:
        return f"DemandeUrgente {demande_id} introuvable."

    groupe_requis = demande.groupe_sanguin
    hopital_nom = demande.hopital.nom

    donneurs_alertes = 0
    donneurs_cibles = []

    # Parcourir tous les donneurs actifs
    for donneur in Donneur.objects.filter(actif=True):
        # 1. Vérifier la compatibilité du groupe sanguin
        # Le groupe du donneur doit pouvoir donner au groupe requis
        # Donc le groupe requis doit faire partie des groupes compatibles du donneur
        if groupe_requis in donneur.groupes_compatibles():
            # 2. Vérifier l'éligibilité (56 jours H, 84 jours F)
            if donneur.est_eligible():
                donneurs_cibles.append(donneur)

    # 3. Envoyer les emails
    for donneur in donneurs_cibles:
        context = {
            'prenom': donneur.user.first_name or donneur.user.username,
            'groupe_sanguin': groupe_requis,
            'hopital': hopital_nom,
            'quantite': demande.quantite,
            'deadline': demande.delai,
        }
        message_html = render_to_string('emails/alerte_don_urgent.html', context)
        
        # En mode Eager + Console, l'email sera affiché dans la console
        send_mail(
            subject=f"[BloodConnect] Don urgent requis — Groupe {groupe_requis}",
            message="", # Le texte brut peut être vide si on a html_message
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[donneur.user.email],
            html_message=message_html,
            fail_silently=False,
        )
        donneurs_alertes += 1

    return f"{donneurs_alertes} donneurs alertés pour la demande {demande_id}."
