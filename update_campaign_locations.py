import os
import sys
import django

# Setup django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'website2026.settings')
django.setup()

from miniprojet.models import Hopital, Campagne

print("Updating Campaign Locations...")

campagnes = Campagne.objects.all()

for c in campagnes:
    print(f"Campagne: {c.nom} (ID: {c.id}) at Hôpital: {c.hopital.nom}")
    # Hardcode some nice distinct locations for the campaigns so they are clearly separated from hospitals
    new_locations = {
        1: (34.7800, 10.7000), # Sfax - away from hospital
        2: (34.8000, 10.8000), # Sfax - away
        3: (34.7000, 10.6000), # Sfax - away
        4: (36.8500, 10.2000), # Tunis - away
        5: (36.5000, 10.8000), # Nabeul - away
        6: (34.6500, 10.6500)  # Sfax - away
    }
    
    if c.id in new_locations:
        c.location_latitude, c.location_longitude = new_locations[c.id]
        c.save()
        print(f"  -> Moved campaign to visibly distinct location: ({c.location_latitude}, {c.location_longitude})")


print("Done.")
