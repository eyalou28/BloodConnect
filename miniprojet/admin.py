from django.contrib import admin
from .models import Donneur, Hopital, DemandeUrgente, Don, Campagne, Inscription, ReponseAppel, Badge, DonneurBadge, Notification

admin.site.register(Donneur)
admin.site.register(Hopital)
admin.site.register(DemandeUrgente)
admin.site.register(Don)
admin.site.register(Campagne)
admin.site.register(Inscription)
admin.site.register(ReponseAppel)
admin.site.register(Badge)
admin.site.register(DonneurBadge)
admin.site.register(Notification)