import csv
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count
from django.contrib.auth.models import User
from .models import Donneur, Hopital, DemandeUrgente, Don, ReponseAppel, Campagne, Inscription, DonneurBadge, Badge, Notification, COMPATIBILITE_SANGUINE
from datetime import date, timedelta, datetime
from django.utils import timezone
from django.core.mail import send_mail


def home(request):
    if request.user.is_authenticated:
        # Check if hospital
        if hasattr(request.user, 'hopital'):
            return redirect('hopital_dashboard')
        # Check if donor
        if hasattr(request.user, 'donneur'):
            return redirect('donneur_dashboard')
        return render(request, 'miniprojet/home.html')
    return render(request, 'miniprojet/home.html')

@login_required
def modifier_profil(request):
    # Match the logic used in dashboards (hasattr)
    if request.user.is_superuser:
        if request.method == 'POST':
            user = request.user
            user.email = request.POST.get('email', '')
            user.first_name = request.POST.get('first_name', '')
            user.last_name = request.POST.get('last_name', '')
            user.save()
            messages.success(request, "Profil administrateur mis à jour.")
            return redirect('admin_stats')
        return render(request, 'miniprojet/modifier_profil_admin.html')

    if hasattr(request.user, 'hopital'):
        hopital = request.user.hopital
        if request.method == 'POST':
            user = request.user
            user.email = request.POST.get('email', '')
            user.save()
            
            hopital.nom = request.POST.get('nom', '')
            hopital.adresse = request.POST.get('adresse', '')
            hopital.ville = request.POST.get('ville', '')
            hopital.latitude = request.POST.get('latitude') or None
            hopital.longitude = request.POST.get('longitude') or None
            hopital.save()
            
            messages.success(request, "Profil mis à jour avec succès!")
            return redirect('hopital_dashboard')
            
        return render(request, 'miniprojet/modifier_profil_hopital.html', {'hopital': hopital})

    elif hasattr(request.user, 'donneur'):
        donneur = request.user.donneur
        if request.method == 'POST':
            user = request.user
            user.email = request.POST.get('email', '')
            user.first_name = request.POST.get('first_name', '')
            user.last_name = request.POST.get('last_name', '')
            user.save()
            
            donneur.ville = request.POST.get('ville', '')
            donneur.groupe_sanguin = request.POST.get('groupe_sanguin', '')
            donneur.save()
            
            messages.success(request, "Profil mis à jour avec succès!")
            return redirect('donneur_dashboard')
            
        return render(request, 'miniprojet/modifier_profil.html', {'donneur': donneur})
    
    # User is neither donor nor hospital
    messages.error(request, f"Utilisateur '{request.user.username}' : aucun profil trouvé.")
    return redirect('bloodconnect_home')

@login_required
def toggle_disponibilite(request):
    donneur = get_object_or_404(Donneur, user=request.user)
    donneur.actif = not donneur.actif
    donneur.save()
    if not donneur.actif:
        messages.warning(request, "Compte désactivé. Vous ne recevrez plus de demandes urgentes.")
    else:
        messages.success(request, "Compte réactivé avec succès.")
    return redirect('donneur_dashboard')

@login_required
def donneur_dashboard(request):
    if not hasattr(request.user, 'donneur'):
        return redirect('bloodconnect_home')
        
    donneur = request.user.donneur
    
    # Requirement 1 & 5: Eligibility
    eligible = donneur.est_eligible()
    prochaine_date = donneur.prochaine_date()

    # Requirement 2: Donation History
    historique = Don.objects.filter(
        donneur=donneur
    ).select_related('hopital').order_by('-date_don')

    # Requirement 3: Compatible Urgent Requests
    groupes_compatibles = donneur.groupes_compatibles()
    demandes_compatibles = DemandeUrgente.objects.filter(
        statut='active',
        groupe_sanguin__in=groupes_compatibles
    ).select_related('hopital').order_by('delai')

    if not donneur.actif:
        demandes_compatibles = DemandeUrgente.objects.none()

    # Gamification & Others
    vies_sauvees = historique.filter(valide=True).count() * 3
    inscriptions_futures = Inscription.objects.filter(
        donneur=donneur, 
        campagne__date__gte=date.today()
    ).order_by('campagne__date')
    mes_engagements = ReponseAppel.objects.filter(
        donneur=donneur, 
        statut='en_attente'
    ).order_by('-date_reponse')
    
    badge_actuel = (
        DonneurBadge.objects
        .filter(donneur=donneur)
        .select_related('badge')
        .order_by('-badge__niveau')
        .first()
    )
    
    total_dons = donneur.don_set.filter(valide=True).count()
    PALIERS = [1, 5, 10, 20]
    prochain_palier = next((p for p in PALIERS if p > total_dons), None)
    dons_manquants = (prochain_palier - total_dons) if prochain_palier else 0

    inscriptions_campagnes = Inscription.objects.filter(
        donneur=donneur
    ).select_related('campagne', 'campagne__hopital').order_by('campagne__date')

    # Notifications non lues
    notifications_non_lues = Notification.objects.filter(
        donneur=donneur,
        lue=False
    ).order_by('-date_creation')[:10]
    nb_notifs = notifications_non_lues.count()

    context = {
        'donneur': donneur,
        'eligible': eligible,
        'prochaine_date': prochaine_date,
        'historique': historique,
        'demandes_compatibles': demandes_compatibles,
        'today': date.today(),
        'vies_sauvees': vies_sauvees,
        'inscriptions_futures': inscriptions_futures,
        'inscriptions_campagnes': inscriptions_campagnes,
        'mes_engagements': mes_engagements,
        'badge_actuel': badge_actuel,
        'total_dons': total_dons,
        'prochain_palier': prochain_palier,
        'dons_manquants': dons_manquants,
        'notifications_non_lues': notifications_non_lues,
        'nb_notifs': nb_notifs,
    }
    return render(request, 'miniprojet/donneur_dashboard.html', context)

def login_view(request):
    next_url = request.GET.get('next', '')
    
    # Force logout if authenticated user wants to switch to admin
    if request.user.is_authenticated and '/admin-stats/' in next_url:
        if not request.user.is_superuser:
            logout(request)
            return redirect(f"{reverse('bloodconnect_login')}?next={next_url}")

    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            messages.success(request, "Bienvenue !")
            
            # Post-login redirect logic
            next_param = request.POST.get('next') or request.GET.get('next')
            if next_param:
                return redirect(next_param)
            
            if user.is_superuser:
                return redirect('admin_stats')
            if hasattr(user, 'hopital'):
                return redirect('hopital_dashboard')
            if hasattr(user, 'donneur'):
                return redirect('donneur_dashboard')
            return redirect('bloodconnect_home')
        else:
            return render(request, 'miniprojet/login.html', {'error': 'Identifiants incorrects!', 'next': next_url})
            
    return render(request, 'miniprojet/login.html', {'next': next_url})

def logout_view(request):
    logout(request)
    messages.info(request, "Vous êtes déconnecté.")
    return redirect('bloodconnect_login')

def register_donneur(request):
    if request.method == 'POST':
        try:
            username = request.POST['username']
            password = request.POST['password']
            email = request.POST['email']
            groupe_sanguin = request.POST['groupe_sanguin']
            sexe = request.POST['sexe']
            date_naissance_str = request.POST['date_naissance']
            ville = request.POST['ville']
            
            if User.objects.filter(username=username).exists():
                return render(request, 'miniprojet/register_donneur.html', 
                             {'error': "Ce nom d'utilisateur existe déjà!"})
            
            # Parse the date string (format: YYYY-MM-DD from HTML date input)
            date_naissance = datetime.strptime(date_naissance_str, '%Y-%m-%d').date()
            
            user = User.objects.create_user(username=username, password=password, email=email)
            user.first_name = request.POST.get('first_name', '')
            user.last_name = request.POST.get('last_name', '')
            user.save()
            
            Donneur.objects.create(user=user, groupe_sanguin=groupe_sanguin,
                                   sexe=sexe, date_naissance=date_naissance, ville=ville)
            login(request, user)
            messages.success(request, "Compte créé avec succès.")
            return redirect('bloodconnect_home')
        except Exception as e:
            messages.error(request, f"Erreur lors de l'inscription: {str(e)}")
            return render(request, 'miniprojet/register_donneur.html', 
                         {'error': f"Erreur lors de la création du compte: {str(e)}"})
    return render(request, 'miniprojet/register_donneur.html')

def register_hopital(request):
    if request.method == 'POST':
        try:
            username = request.POST['username']
            password = request.POST['password']
            email = request.POST['email']
            nom = request.POST['nom']
            adresse = request.POST['adresse']
            ville = request.POST['ville']
            agrement = request.POST['agrement']
            
            if User.objects.filter(username=username).exists():
                return render(request, 'miniprojet/register_hopital.html',
                             {'error': "Ce nom d'utilisateur existe déjà!"})
            
            user = User.objects.create_user(username=username, password=password, email=email)
            Hopital.objects.create(user=user, nom=nom, adresse=adresse, ville=ville, agrement=agrement)
            login(request, user)
            messages.success(request, "Compte créé. En attente de validation par l'administrateur.")
            return redirect('bloodconnect_home')
        except Exception as e:
            messages.error(request, f"Erreur lors de l'inscription: {str(e)}")
            return render(request, 'miniprojet/register_hopital.html',
                         {'error': f"Erreur lors de la création du compte: {str(e)}"})
    return render(request, 'miniprojet/register_hopital.html')

@login_required
def ajouter_don(request):
    if not hasattr(request.user, 'donneur'):
        return redirect('bloodconnect_home')
    donneur = request.user.donneur

    if not donneur.est_eligible():
        messages.error(request, "Vous n'êtes pas encore éligible au don.")
        return redirect('donneur_dashboard')

    if request.method == 'POST':
        date_don_str = request.POST['date_don']
        hopital_id = request.POST['hopital']
        notes = request.POST.get('notes', '')
        hopital = Hopital.objects.get(id=hopital_id)
        
        # Parse the date string (format: YYYY-MM-DD from HTML date input)
        date_don = datetime.strptime(date_don_str, '%Y-%m-%d').date()
        
        Don.objects.create(
            donneur=donneur,
            hopital=hopital,
            date_don=date_don,
            valide=True
        )
        donneur.attribuer_badges()
        messages.success(request, "Don enregistré avec succès.")
        return redirect('donneur_dashboard')

    hopitaux = Hopital.objects.filter(valide=True)
    return render(request, 'miniprojet/ajouter_don.html', {
        'hopitaux': hopitaux,
        'today': date.today()
    })


@login_required
def hopital_dashboard(request):
    if not hasattr(request.user, 'hopital'):
        return redirect('bloodconnect_home')
    hopital = request.user.hopital
    
    demandes_actives = DemandeUrgente.objects.filter(hopital=hopital, statut='active').order_by('-id')
    demandes_cloturees = DemandeUrgente.objects.filter(hopital=hopital, statut='cloturee').order_by('-id')
    reponses_en_attente = ReponseAppel.objects.filter(demande__hopital=hopital, statut='en_attente').order_by('-date_reponse')

    mes_campagnes = Campagne.objects.filter(hopital=hopital).order_by('-date')

    context = {
        'hopital': hopital,
        'demandes_actives': demandes_actives,
        'demandes_cloturees': demandes_cloturees,
        'reponses_en_attente': reponses_en_attente,
        'mes_campagnes': mes_campagnes,
    }
    return render(request, 'miniprojet/hopital_dashboard.html', context)

@login_required
def valider_reponse(request, reponse_id):
    if not hasattr(request.user, 'hopital'):
        return redirect('bloodconnect_home')
    
    try:
        reponse = ReponseAppel.objects.get(id=reponse_id, demande__hopital=request.user.hopital)
        if reponse.statut == 'en_attente':
            reponse.statut = 'confirme'
            reponse.save()
            
            # Create a validated donation record
            Don.objects.create(donneur=reponse.donneur, hopital=request.user.hopital, date_don=date.today(), valide=True)
            
            # Attribuer les badges
            reponse.donneur.attribuer_badges()
            
            # Decrease quantity
            demande = reponse.demande
            demande.quantite -= 1
            if demande.quantite <= 0:
                demande.statut = 'cloturee'
            demande.save()
    except ReponseAppel.DoesNotExist:
        pass
        
    messages.success(request, "Réponse validée. Don enregistré pour le donneur.")
    return redirect('hopital_dashboard')

@login_required
def cloturer_demande(request, demande_id):
    hopital = get_object_or_404(Hopital, user=request.user)
    demande = get_object_or_404(DemandeUrgente, id=demande_id, hopital=hopital)
    if request.method == 'POST':
        demande.statut = 'cloturee'
        demande.save()
        messages.success(request, "Demande clôturée avec succès.")
    return redirect('hopital_dashboard')


@login_required
def ajouter_demande(request):
    if not hasattr(request.user, 'hopital'):
        return redirect('bloodconnect_home')
    
    if request.method == 'POST':
        gr = request.POST['groupe_sanguin']
        qt = request.POST['quantite']
        dl = request.POST['delai']
        ds = request.POST['description']
        
        # Parse the date string (format: YYYY-MM-DD from HTML date input)
        delai_date = datetime.strptime(dl, '%Y-%m-%d').date()
        
        demande = DemandeUrgente.objects.create(
            hopital=request.user.hopital,
            groupe_sanguin=gr,
            quantite=qt,
            delai=delai_date,
            description=ds
        )
        
        # Count compatible donors for feedback message
        # (Notifications are automatically sent via signals)
        compatible_groups = []
        for g, rules in COMPATIBILITE_SANGUINE.items():
            if gr in rules['peut_recevoir']:
                compatible_groups.append(g)
        
        hopital_ville = request.user.hopital.ville.strip()
        donneurs = Donneur.objects.filter(
            groupe_sanguin__in=compatible_groups,
            ville__iexact=hopital_ville,
            actif=True
        )
        notification_count = donneurs.count()
        
        messages.success(request, f"Demande publiée ! {notification_count} donneurs compatibles ont été notifiés.")
        return redirect('hopital_dashboard')
    
    return render(request, 'miniprojet/ajouter_demande.html')


@login_required
def repondre_demande(request, demande_id):
    if not hasattr(request.user, 'donneur'):
        return redirect('bloodconnect_home')
    donneur = request.user.donneur

    demande = DemandeUrgente.objects.get(id=demande_id)
    
    deja_repondu = ReponseAppel.objects.filter(donneur=donneur, demande=demande).exists()

    if deja_repondu:
        return render(request, 'miniprojet/repondre_demande.html', {
            'demande': demande,
            'deja_repondu': True
        })

    if not donneur.est_eligible():
        messages.error(request,
            f"Vous ne pouvez pas donner avant le "
            f"{donneur.prochaine_date().strftime('%d/%m/%Y')}.")
        return redirect('donneur_dashboard')

    if demande.groupe_sanguin not in donneur.groupes_compatibles():
        messages.error(request, "Votre groupe sanguin n'est pas compatible avec cette demande.")
        return redirect('donneur_dashboard')

    if request.method == 'POST':
        ReponseAppel.objects.create(donneur=donneur, demande=demande)
        messages.success(request, "Votre réponse a été enregistrée. L'hôpital vous contactera.")
        return redirect('donneur_dashboard')

    return render(request, 'miniprojet/repondre_demande.html', {
        'demande': demande,
        'eligible': True,
        'deja_repondu': False
    })



def liste_campagnes(request):
    campagnes = Campagne.objects.all().order_by('date')
    context = {'campagnes': campagnes}
    return render(request, 'miniprojet/liste_campagnes.html', context)

@login_required
def ajouter_campagne(request):
    try:
        hopital = Hopital.objects.get(user=request.user)
    except Hopital.DoesNotExist:
        return redirect('bloodconnect_home')

    if request.method == 'POST':
        nom = request.POST['nom']
        date_str = request.POST['date']
        lieu = request.POST['lieu']
        groupes_cibles = request.POST['groupes_cibles']
        capacite_totale = request.POST['capacite_totale']
        
        # New fields
        lat = request.POST.get('location_latitude')
        lng = request.POST.get('location_longitude')
        camp_date_str = request.POST.get('campaign_date')
        open_time_str = request.POST.get('opening_time')
        close_time_str = request.POST.get('closing_time')
        
        # Parse dates and times
        date_campagne = datetime.strptime(date_str, '%Y-%m-%d').date()
        campaign_date = datetime.strptime(camp_date_str, '%Y-%m-%d').date() if camp_date_str else date_campagne
        
        Campagne.objects.create(
            hopital=hopital,
            nom=nom,
            date=date_campagne,
            lieu=lieu,
            groupes_cibles=groupes_cibles,
            capacite_totale=capacite_totale,
            location_latitude=lat or None,
            location_longitude=lng or None,
            campaign_date=campaign_date,
            opening_time=open_time_str or None,
            closing_time=close_time_str or None
        )
        messages.success(request, "Campagne créée.")
        return redirect('hopital_dashboard')
    return render(request, 'miniprojet/ajouter_campagne.html')

@login_required
def inscrire_campagne(request, campagne_id):
    campagne = get_object_or_404(Campagne, id=campagne_id)
    donneur = get_object_or_404(Donneur, user=request.user)

    # Generate 15-minute slots between opening_time and closing_time
    # Fallback: 08:00 → 17:00 if not set
    from datetime import time as dtime
    open_h, open_m = (campagne.opening_time.hour, campagne.opening_time.minute) if campagne.opening_time else (8, 0)
    close_h, close_m = (campagne.closing_time.hour, campagne.closing_time.minute) if campagne.closing_time else (17, 0)

    SLOTS = []
    current = dtime(open_h, open_m)
    close  = dtime(close_h, close_m)
    while True:
        # compute end = current + 15 min
        total_minutes = current.hour * 60 + current.minute + 15
        if total_minutes > close_h * 60 + close_m:
            break
        end = dtime(total_minutes // 60, total_minutes % 60)
        SLOTS.append(f"{current.strftime('%H:%M')}-{end.strftime('%H:%M')}")
        current = end

    if request.method == 'POST':
        creneau = request.POST.get('creneau_horaire')

        if creneau not in SLOTS:
            messages.error(request, "Créneau invalide.")
            return redirect('inscrire_campagne', campagne_id=campagne.id)

        # Check if this donor is already enrolled in this campaign
        if Inscription.objects.filter(campagne=campagne, donneur=donneur).exists():
            messages.warning(request, "Vous êtes déjà inscrit à cette campagne.")
            return redirect('liste_campagnes')

        # ── CONSTRAINT: only 1 donor per 15-min slot ──────────────────
        if Inscription.objects.filter(campagne=campagne, creneau_horaire=creneau).exists():
            messages.error(request, "Ce créneau est déjà réservé par un autre donneur. Veuillez choisir un autre créneau.")
            return redirect('inscrire_campagne', campagne_id=campagne.id)
        # ──────────────────────────────────────────────────────────────

        Inscription.objects.create(campagne=campagne, donneur=donneur, creneau_horaire=creneau)
        messages.success(request, f"Inscription confirmée pour le créneau {creneau} (15 min).")
        return redirect('donneur_dashboard')

    # GET: build slot info — a slot is "full" if any donor has taken it
    taken_slots = set(
        Inscription.objects.filter(campagne=campagne).values_list('creneau_horaire', flat=True)
    )
    slots_info = [
        {'slot': s, 'taken': 1 if s in taken_slots else 0, 'full': s in taken_slots}
        for s in SLOTS
    ]

    already_enrolled = Inscription.objects.filter(campagne=campagne, donneur=donneur).exists()

    context = {
        'campagne': campagne,
        'slots_info': slots_info,
        'already_enrolled': already_enrolled,
        'slot_duration': 15,
    }
    return render(request, 'miniprojet/inscrire_campagne.html', context)

def admin_stats(request):
    # Only admin can access this page
    if not request.user.is_superuser:
        messages.error(request, "Accès refusé. Cette page est réservée aux administrateurs.")
        return redirect('bloodconnect_home')

    # General statistics
    total_donneurs = Donneur.objects.count()
    donneurs_liste = Donneur.objects.all().order_by('user__username')
    total_hopitaux = Hopital.objects.count()
    total_dons = Don.objects.count()
    total_demandes = DemandeUrgente.objects.count()
    demandes_actives = DemandeUrgente.objects.filter(statut='active').count()
    total_campagnes = Campagne.objects.count()
    hopitaux_en_attente = Hopital.objects.filter(valide=False).count()
    hopitaux_liste = Hopital.objects.filter(valide=False)
    
    # Donations by blood type
    groupes = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
    dons_par_groupe = {}
    for g in groupes:
        dons_par_groupe[g] = Donneur.objects.filter(groupe_sanguin=g).count()

    # Active demands by blood type
    demandes_par_groupe = {}
    for g in groupes:
        demandes_par_groupe[g] = DemandeUrgente.objects.filter(
            groupe_sanguin=g, statut='active'
        ).count()
            
    # Active demands by city
    demandes_par_ville = (
        DemandeUrgente.objects
        .filter(statut='active')
        .values('hopital__ville')
        .annotate(total=Count('id'))
        .order_by('-total')
    )

    import json
    hopitaux_geo = []
    for h in Hopital.objects.filter(latitude__isnull=False):
        urgences = DemandeUrgente.objects.filter(hopital=h, statut='active').count()
        hopitaux_geo.append({
            'nom': h.nom,
            'ville': h.ville,
            'adresse': h.adresse,
            'lat': h.latitude,
            'lng': h.longitude,
            'valide': h.valide,
            'urgences': urgences,
        })

    context = {
        'total_donneurs': total_donneurs,
        'total_hopitaux': total_hopitaux,
        'total_dons': total_dons,
        'total_demandes': total_demandes,
        'demandes_actives': demandes_actives,
        'total_campagnes': total_campagnes,
        'hopitaux_en_attente': hopitaux_en_attente,
        'dons_par_groupe': dons_par_groupe,
        'demandes_par_groupe': demandes_par_groupe,
        'demandes_par_ville': demandes_par_ville,
        'hopitaux_liste': hopitaux_liste,
        'donneurs_liste': donneurs_liste,
        'hopitaux_geo_json': json.dumps(hopitaux_geo),
    }
    return render(request, 'miniprojet/admin_stats.html', context)


def compatibilite (request):
    # Blood type compatibility table
    compatibilite_data = {
        'A+':  {'peut_donner': ['A+', 'AB+'], 
                'peut_recevoir': ['A+', 'A-', 'O+', 'O-']},
        'A-':  {'peut_donner': ['A+', 'A-', 'AB+', 'AB-'], 
                'peut_recevoir': ['A-', 'O-']},
        'B+':  {'peut_donner': ['B+', 'AB+'], 
                'peut_recevoir': ['B+', 'B-', 'O+', 'O-']},
        'B-':  {'peut_donner': ['B+', 'B-', 'AB+', 'AB-'], 
                'peut_recevoir': ['B-', 'O-']},
        'AB+': {'peut_donner': ['AB+'], 
                'peut_recevoir': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']},
        'AB-': {'peut_donner': ['AB+', 'AB-'], 
                'peut_recevoir': ['A-', 'B-', 'AB-', 'O-']},
        'O+':  {'peut_donner': ['A+', 'B+', 'AB+', 'O+'], 
                'peut_recevoir': ['O+', 'O-']},
        'O-':  {'peut_donner': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 
                'peut_recevoir': ['O-']},
    }

    groupe_selectionne = request.GET.get('groupe', None)
    resultat = None
    if groupe_selectionne and groupe_selectionne in compatibilite_data:
        resultat = compatibilite_data[groupe_selectionne]

    context = {
        'groupes': list(compatibilite_data.keys()),
        'groupe_selectionne': groupe_selectionne,
        'resultat': resultat,
    }
    return render(request, 'miniprojet/compatibilite.html', context)

def classement_donneurs(request):
    donneurs = Donneur.objects.all()
    donneurs_badges = []
    for d in donneurs:
        dons = d.don_set.filter(valide=True).count()
        if dons > 0:
            badges = d.mes_badges.all().order_by('-date_obtention') 
            meilleur_badge = badges.first().badge if badges.exists() else None
            donneurs_badges.append({
                'donneur': d,
                'dons': dons,
                'badges': badges,
                'meilleur_badge': meilleur_badge
            })
    # Sort by number of donations descending
    donneurs_badges.sort(key=lambda x: x['dons'], reverse=True)
    
    top_donneurs = donneurs_badges[:20]
    
    return render(request, 'miniprojet/classement.html', {'top_donneurs': top_donneurs})

def ou_donner(request):
    from miniprojet.models import COMPATIBILITE_SANGUINE
    from datetime import date
    
    groupes = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
    
    # Pre-select based on logged in donor
    donneur = None
    if request.user.is_authenticated and hasattr(request.user, 'donneur'):
        donneur = request.user.donneur
        groupe_selectionne = request.GET.get('groupe', donneur.groupe_sanguin)
    else:
        groupe_selectionne = request.GET.get('groupe', None)

    demandes = []
    campagnes = []
    
    import json

    if groupe_selectionne and groupe_selectionne in COMPATIBILITE_SANGUINE:
        peut_donner = COMPATIBILITE_SANGUINE[groupe_selectionne]['peut_donner']
        
        # 1. Active Demands matching "peut_donner"
        demandes = DemandeUrgente.objects.filter(
            statut='active',
            groupe_sanguin__in=peut_donner
        ).select_related('hopital').order_by('delai')
        
        # 2. Campaigns
        campagnes_futures = Campagne.objects.filter(date__gte=date.today()).order_by('date')
        for c in campagnes_futures:
            if not c.groupes_cibles or 'tous' in c.groupes_cibles.lower():
                campagnes.append(c)
            else:
                for g in peut_donner:
                    if g in c.groupes_cibles:
                        campagnes.append(c)
                        break

    # Build GeoJSON markers for ALL validated hospitals with coordinates
    hopitaux_geo = []
    for h in Hopital.objects.filter(valide=True, latitude__isnull=False):
        # Check if this hospital has an active demand for the selected blood group
        has_urgence = False
        urgence_groupe = ''
        if groupe_selectionne:
            peut_donner_list = COMPATIBILITE_SANGUINE.get(groupe_selectionne, {}).get('peut_donner', [])
            dem = DemandeUrgente.objects.filter(hopital=h, statut='active', groupe_sanguin__in=peut_donner_list).first()
            if dem:
                has_urgence = True
                urgence_groupe = dem.groupe_sanguin

        hopitaux_geo.append({
            'nom': h.nom,
            'ville': h.ville,
            'adresse': h.adresse,
            'lat': h.latitude,
            'lng': h.longitude,
            'has_urgence': has_urgence,
            'urgence_groupe': urgence_groupe,
        })

    context = {
        'groupes': groupes,
        'groupe_selectionne': groupe_selectionne,
        'demandes': demandes,
        'campagnes': campagnes,
        'hopitaux_geo_json': json.dumps(hopitaux_geo),
    }
    return render(request, 'miniprojet/ou_donner.html', context)

@login_required
def modifier_demande(request, demande_id):
    hopital = get_object_or_404(Hopital, user=request.user)
    demande = get_object_or_404(DemandeUrgente, id=demande_id, hopital=hopital)
    
    if request.method == 'POST':
        demande.groupe_sanguin = request.POST.get('groupe_sanguin')
        demande.quantite = int(request.POST.get('quantite'))
        demande.delai = request.POST.get('delai')
        demande.description = request.POST.get('description')
        demande.save()
        messages.success(request, "Demande mise à jour.")
        return redirect('hopital_dashboard')
        
    GROUPES = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
    return render(request, 'miniprojet/modifier_demande.html', {
        'demande': demande,
        'groupes_sang': GROUPES
    })

@login_required
def export_donneurs_csv(request):
    if not request.user.is_superuser:
        messages.error(request, "Accès refusé.")
        return redirect('bloodconnect_home')
        
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="donneurs.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Nom d\'utilisateur', 'Email', 'Prénom', 'Nom', 'Groupe sanguin', 
                     'Sexe', 'Date de naissance', 'Ville', 'Actif', 'Total dons validés'])
    
    donneurs = Donneur.objects.select_related('user').all()
    
    for donneur in donneurs:
        writer.writerow([
            donneur.user.username,
            donneur.user.email,
            donneur.user.first_name,
            donneur.user.last_name,
            donneur.groupe_sanguin,
            donneur.sexe,
            donneur.date_naissance,
            donneur.ville,
            donneur.actif,
            donneur.don_set.filter(valide=True).count()
        ])
    
    return response
@login_required
def marquer_presence(request, inscription_id):
   hopital = get_object_or_404(Hopital, user=request.user)
   inscription = get_object_or_404(Inscription, id=inscription_id, campagne__hopital=hopital)

   if inscription.present:
     messages.warning(request, "Présence déjà enregistrée.")
     return redirect('hopital_dashboard')

   if not inscription.donneur.est_eligible():
       prochaine = inscription.donneur.prochaine_date()
       messages.error(request,
           f"{inscription.donneur.user.get_full_name()} "
           f"n'est pas éligible au don avant le "
           f"{prochaine.strftime('%d/%m/%Y')}. "
           f"Don non enregistré.")
       return redirect('hopital_dashboard')

   inscription.present = True
   inscription.save()

   Don.objects.create(
       donneur=inscription.donneur,
       hopital=hopital,
       date_don=date.today(),
       valide=True,
       notes="Don lors de la campagne : " + inscription.campagne.nom
   )
   inscription.donneur.attribuer_badges()
   messages.success(request, "Présence enregistrée et don validé.")
   return redirect('hopital_dashboard')

@login_required
def valider_hopital(request, hopital_id):
    if not request.user.is_superuser:
        messages.error(request, "Accès refusé.")
        return redirect('bloodconnect_home')
        
    hopital = get_object_or_404(Hopital, id=hopital_id)
    hopital.valide = True
    hopital.save()
    
    messages.success(request, f"L'hôpital '{hopital.nom}' a été validé avec succès.")
    return redirect('admin_stats')

@login_required
def notifications_unread_count(request):
    try:
        donneur = request.user.donneur
        count = Notification.objects.filter(donneur=donneur, lue=False).count()
    except Donneur.DoesNotExist:
        count = 0
    return JsonResponse({'unread_count': count})

@login_required
def notifications_list(request):
    try:
        donneur = request.user.donneur
        notifs = Notification.objects.filter(donneur=donneur)[:10]
    except Donneur.DoesNotExist:
        notifs = []
    data = []
    for n in notifs:
        data.append({
            'id': n.id,
            'message': n.message,
            'lien': n.lien,
            'date': n.date_creation.strftime("%d/%m %H:%M"),
            'lue': n.lue
        })
    return JsonResponse({'notifications': data})

@login_required
def marquer_lu(request, notif_id):
    try:
        donneur = request.user.donneur
        notif = get_object_or_404(Notification, id=notif_id, donneur=donneur)
    except Donneur.DoesNotExist:
        messages.error(request, "Accès refusé.")
        return redirect('bloodconnect_home')
    notif.lue = True
    notif.save()
    return JsonResponse({'status': 'ok'})

@login_required
def mes_notifications(request):
    try:
        donneur = request.user.donneur
    except Donneur.DoesNotExist:
        messages.error(request, "Accès refusé.")
        return redirect('bloodconnect_home')
    
    notifications = Notification.objects.filter(
        donneur=donneur
    ).order_by('-date_creation')
    
    # Mark all as read when visiting the page
    Notification.objects.filter(
        donneur=donneur, lue=False
    ).update(lue=True)
    
    return render(request, 'miniprojet/notifications.html', {
        'notifications': notifications
    })

@login_required
def modifier_campagne_lieu(request, campagne_id):
    try:
        hopital = Hopital.objects.get(user=request.user)
    except Hopital.DoesNotExist:
        return redirect('bloodconnect_home')

    campagne = get_object_or_404(Campagne, id=campagne_id, hopital=hopital)

    if request.method == 'POST':
        # Update fields
        campagne.campaign_date = request.POST.get('campaign_date')
        campagne.opening_time = request.POST.get('opening_time')
        campagne.closing_time = request.POST.get('closing_time')
        campagne.location_latitude = request.POST.get('location_latitude')
        campagne.location_longitude = request.POST.get('location_longitude')
        
        # Also sync 'date' field if it was used before
        if campagne.campaign_date:
            campagne.date = datetime.strptime(campagne.campaign_date, '%Y-%m-%d').date()
            
        campagne.save()
        messages.success(request, f"Détails de localisation et horaires mis à jour pour {campagne.nom}!")
        return redirect('hopital_dashboard')

    return render(request, 'miniprojet/modifier_campagne_lieu.html', {
        'campagne': campagne,
        'today': date.today()
    })

def api_hopitaux(request):
    hopitaux = Hopital.objects.filter(valide=True, latitude__isnull=False, longitude__isnull=False)
    data = []
    for h in hopitaux:
        data.append({
            'id': h.id,
            'nom': h.nom,
            'adresse': h.adresse,
            'ville': h.ville,
            'lat': h.latitude,
            'lng': h.longitude,
            'type': 'hospital'
        })
    return JsonResponse({'hopitaux': data})

def api_campagnes_actives(request):
    from django.db.models import Q
    now = timezone.localtime(timezone.now())
    today = now.date()
    
    campagnes = Campagne.objects.filter(
        (Q(campaign_date__gte=today) | Q(campaign_date__isnull=True, date__gte=today)),
        location_latitude__isnull=False,
        location_longitude__isnull=False
    ).order_by('campaign_date', 'date')
    
    data = []
    for c in campagnes:
        c_date = c.campaign_date or c.date
        data.append({
            'id': c.id,
            'nom': c.nom,
            'lieu': c.lieu,
            'lat': c.location_latitude,
            'lng': c.location_longitude,
            'date': c_date.strftime("%d/%m/%Y") if c_date else "",
            'opening_time': c.opening_time.strftime("%H:%M") if c.opening_time else "",
            'closing_time': c.closing_time.strftime("%H:%M") if c.closing_time else "",
            'type': 'campaign'
        })
    return JsonResponse({'campagnes': data})

@staff_member_required
def admin_liste_hopitaux(request):
    hopitaux = Hopital.objects.all().order_by('nom')
    return render(request, 'miniprojet/admin_liste_hopitaux.html', {
        'hopitaux': hopitaux
    })

@staff_member_required
def admin_modifier_hopital(request, hopital_id):
    hopital = get_object_or_404(Hopital, id=hopital_id)
    if request.method == 'POST':
        hopital.nom = request.POST.get('nom')
        hopital.adresse = request.POST.get('adresse')
        hopital.ville = request.POST.get('ville')
        hopital.agrement = request.POST.get('agrement')
        hopital.latitude = request.POST.get('latitude') or None
        hopital.longitude = request.POST.get('longitude') or None
        
        # User fields
        user = hopital.user
        user.email = request.POST.get('email')
        user.save()
        
        hopital.save()
        messages.success(request, f"Hôpital {hopital.nom} mis à jour.")
        return redirect('admin_liste_hopitaux')
        
    return render(request, 'miniprojet/admin_modifier_hopital.html', {
        'hopital': hopital
    })
