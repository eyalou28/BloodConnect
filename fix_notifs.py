from miniprojet.models import Donneur, DemandeUrgente, Notification, COMPATIBILITE_SANGUINE

dem = DemandeUrgente.objects.filter(groupe_sanguin='B-', statut='active').order_by('-id').first()
if dem:
    gr = dem.groupe_sanguin
    compatible_groups = [g for g, rules in COMPATIBILITE_SANGUINE.items() if gr in rules.get('peut_recevoir', [])]
    donneurs = Donneur.objects.filter(groupe_sanguin__in=compatible_groups, actif=True)

    for d in donneurs:
        eligible = d.est_eligible()
        if eligible:
            msg = f"L hopital {dem.hopital.nom} a besoin de sang {gr}. Vous etes eligible - repondez maintenant !"
        else:
            prochaine = d.prochaine_date()
            msg = f"L hopital {dem.hopital.nom} a besoin de sang {gr}. Votre groupe est compatible mais eligible le seulement {prochaine.strftime('%d/%m/%Y')}."

        notif = Notification.objects.create(
            user=d.user,
            titre="Besoin Urgent de Sang !",
            message=msg,
            lien=f"/demande/{dem.id}/repondre/"
        )
        print(f"Notification creee pour {d.user.username} (eligible={eligible}): {notif.id}")
