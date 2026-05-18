from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse
from django.core.mail import send_mail
from .models import DemandeUrgente, Donneur, Notification, COMPATIBILITE_SANGUINE
from .tasks import alerter_donneurs_compatibles



@receiver(post_save, sender=DemandeUrgente)
def notifier_donneurs_compatibles(sender, instance, created, **kwargs):
    """
    Signal handler to automatically notify compatible donors when an urgent demand is created.
    This ensures notifications are sent regardless of how the demand was created.
    """
    if not created:
        return
    
    demande = instance
    
    # 1. Identify compatible donor groups using COMPATIBILITE_INVERSE
    COMPATIBILITE_INVERSE = {
        'O-':  ['O-'],
        'O+':  ['O-', 'O+'],
        'A-':  ['O-', 'A-'],
        'A+':  ['O-', 'O+', 'A-', 'A+'],
        'B-':  ['O-', 'B-'],
        'B+':  ['O-', 'O+', 'B-', 'B+'],
        'AB-': ['O-', 'A-', 'B-', 'AB-'],
        'AB+': ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+'],
    }
    
    groupes_donneurs = COMPATIBILITE_INVERSE.get(demande.groupe_sanguin, [])
    donneurs_a_notifier = Donneur.objects.filter(
        groupe_sanguin__in=groupes_donneurs,
        actif=True
    )
    
    # 2. Create notifications for eligible donors only
    notifications_a_creer = []
    for donneur_cible in donneurs_a_notifier:
        if donneur_cible.est_eligible():
            notifications_a_creer.append(
                Notification(
                    donneur=donneur_cible,
                    message=(
                        f"Nouvelle demande urgente de "
                        f"{demande.groupe_sanguin} — "
                        f"{demande.hopital.nom} a besoin de "
                        f"{demande.quantite} poche(s) "
                        f"avant le "
                        f"{demande.delai.strftime('%d/%m/%Y')}."
                    ),
                    lien=f"/miniprojet/demande/{demande.id}/repondre/"
                )
            )
    
    # Bulk create all notifications
    Notification.objects.bulk_create(notifications_a_creer)
    
    # 3. Trigger Celery Task for Emails
    alerter_donneurs_compatibles.delay(demande.id)

