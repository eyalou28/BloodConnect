from django.db import models
from django.contrib.auth.models import User
from datetime import date, timedelta

COMPATIBILITE_SANGUINE = {
    'A+':  {'peut_donner': ['A+', 'AB+'], 'peut_recevoir': ['A+', 'A-', 'O+', 'O-']},
    'A-':  {'peut_donner': ['A+', 'A-', 'AB+', 'AB-'], 'peut_recevoir': ['A-', 'O-']},
    'B+':  {'peut_donner': ['B+', 'AB+'], 'peut_recevoir': ['B+', 'B-', 'O+', 'O-']},
    'B-':  {'peut_donner': ['B+', 'B-', 'AB+', 'AB-'], 'peut_recevoir': ['B-', 'O-']},
    'AB+': {'peut_donner': ['AB+'], 'peut_recevoir': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']},
    'AB-': {'peut_donner': ['AB+', 'AB-'], 'peut_recevoir': ['A-', 'B-', 'AB-', 'O-']},
    'O+':  {'peut_donner': ['A+', 'B+', 'AB+', 'O+'], 'peut_recevoir': ['O+', 'O-']},
    'O-':  {'peut_donner': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'peut_recevoir': ['O-']},
}

class Donneur(models.Model):
    GROUPE_SANGUIN = [
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
        ('O+', 'O+'), ('O-', 'O-'),
    ]
    SEXE = [('M', 'Homme'), ('F', 'Femme')]

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    groupe_sanguin = models.CharField(max_length=3, choices=GROUPE_SANGUIN)
    sexe = models.CharField(max_length=1, choices=SEXE)
    date_naissance = models.DateField()
    ville = models.CharField(max_length=100)
    actif = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.username} - {self.groupe_sanguin}"

    def est_eligible(self):
        from datetime import date, timedelta
        last_don = self.don_set.order_by('-date_don').first()
        if not last_don:
            return True
        jours = 56 if self.sexe == 'M' else 84
        next_date = last_don.date_don + timedelta(days=jours)
        return date.today() >= next_date

    def prochaine_date(self):
        from datetime import timedelta
        last_don = self.don_set.order_by('-date_don').first()
        if not last_don:
            return None
        jours = 56 if self.sexe == 'M' else 84
        return last_don.date_don + timedelta(days=jours)

    def groupes_compatibles(self):
        COMPATIBILITE = {
            'O-':  ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+'],
            'O+':  ['O+', 'A+', 'B+', 'AB+'],
            'A-':  ['A-', 'A+', 'AB-', 'AB+'],
            'A+':  ['A+', 'AB+'],
            'B-':  ['B-', 'B+', 'AB-', 'AB+'],
            'B+':  ['B+', 'AB+'],
            'AB-': ['AB-', 'AB+'],
            'AB+': ['AB+'],
        }
        return COMPATIBILITE.get(self.groupe_sanguin, [])

    def attribuer_badges(self):
        """
        Awards badges based on total validated donations.
        Removes badges the donor no longer qualifies for.
        Should be called any time a Don is created or deleted.
        """
        total = self.don_set.filter(valide=True).count()

        BADGE_RULES = [
            (20, 'Légende de la Vie'),
            (10, 'Héros Sang pour Sang'),
            (5,  'Goutte d\'Argent'),
            (1,  'Goutte de Bronze'),
        ]

        for seuil, nom in BADGE_RULES:
            try:
                badge = Badge.objects.get(nom=nom)
            except Badge.DoesNotExist:
                continue

            if total >= seuil:
                DonneurBadge.objects.get_or_create(donneur=self, badge=badge)
            else:
                DonneurBadge.objects.filter(donneur=self, badge=badge).delete()


class Badge(models.Model):
    nom = models.CharField(max_length=100)
    description = models.TextField()
    icon = models.CharField(max_length=50, default="⭐")
    couleur = models.CharField(max_length=20, default="primary")
    niveau = models.IntegerField(default=0)  # Hierarchy level (1=Bronze, 2=Silver, etc.)
    
    def __str__(self):
        return self.nom

class DonneurBadge(models.Model):
    donneur = models.ForeignKey(Donneur, on_delete=models.CASCADE, related_name='mes_badges')
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE)
    date_obtention = models.DateField(auto_now_add=True)

    class Meta:
        unique_together = ('donneur', 'badge')

    def __str__(self):
        return f"{self.donneur} - {self.badge}"


class Hopital(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    nom = models.CharField(max_length=200)
    adresse = models.CharField(max_length=200)
    ville = models.CharField(max_length=100)
    agrement = models.CharField(max_length=100)
    valide = models.BooleanField(default=False)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return self.nom


class DemandeUrgente(models.Model):
    STATUT = [
        ('active', 'Active'),
        ('cloturee', 'Clôturée'),
    ]
    GROUPE_SANGUIN = [
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
        ('O+', 'O+'), ('O-', 'O-'),
    ]
    hopital = models.ForeignKey(Hopital, on_delete=models.CASCADE)
    groupe_sanguin = models.CharField(max_length=3, choices=GROUPE_SANGUIN)
    quantite = models.IntegerField()
    delai = models.DateField()
    statut = models.CharField(max_length=10, choices=STATUT, default='active')
    description = models.TextField()

    def __str__(self):
        return f"{self.groupe_sanguin} - {self.hopital.nom}"


class Don(models.Model):
    donneur = models.ForeignKey(Donneur, on_delete=models.CASCADE)
    hopital = models.ForeignKey(Hopital, on_delete=models.CASCADE)
    date_don = models.DateField()
    notes = models.TextField(blank=True)
    valide = models.BooleanField(default=False)

    def __str__(self):
        return f"Don de {self.donneur} - {self.date_don}"


class Campagne(models.Model):
    hopital = models.ForeignKey(Hopital, on_delete=models.CASCADE)
    nom = models.CharField(max_length=200)
    date = models.DateField()  # Keeping for compatibility
    lieu = models.CharField(max_length=200)
    groupes_cibles = models.CharField(max_length=100)
    capacite_totale = models.IntegerField()
    location_latitude = models.FloatField(null=True, blank=True)
    location_longitude = models.FloatField(null=True, blank=True)
    campaign_date = models.DateField(null=True, blank=True)
    opening_time = models.TimeField(null=True, blank=True)
    closing_time = models.TimeField(null=True, blank=True)

    def __str__(self):
        return self.nom


class Inscription(models.Model):
    campagne = models.ForeignKey(Campagne, on_delete=models.CASCADE)
    donneur = models.ForeignKey(Donneur, on_delete=models.CASCADE)
    creneau_horaire = models.CharField(max_length=20)
    date_inscription = models.DateTimeField(auto_now_add=True)
    present = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.donneur} - {self.campagne}"


class ReponseAppel(models.Model):
    STATUT = [
        ('en_attente', 'En attente'),
        ('confirme', 'Confirmé'),
        ('annule', 'Annulé'),
    ]
    demande = models.ForeignKey(DemandeUrgente, on_delete=models.CASCADE)
    donneur = models.ForeignKey(Donneur, on_delete=models.CASCADE)
    date_reponse = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=10, choices=STATUT, default='en_attente')

    def __str__(self):
        return f"{self.donneur} → {self.demande}"


class Notification(models.Model):
    donneur = models.ForeignKey(
        Donneur,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    message = models.TextField()
    lue = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)
    lien = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-date_creation']

    def __str__(self):
        return f"Notif pour {self.donneur.user.username}: {self.message[:50]}"