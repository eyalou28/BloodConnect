def notifications_context(request):
    """
    Context processor to add notification count to all templates.
    """
    if request.user.is_authenticated:
        try:
            donneur = request.user.donneur
            nb_notifs = donneur.notifications.filter(lue=False).count()
            return {'nb_notifs': nb_notifs}
        except:
            pass
    return {'nb_notifs': 0}
