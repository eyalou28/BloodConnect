from django.apps import AppConfig


class BibliothequeConfig(AppConfig):
    name = 'miniprojet'
    
    def ready(self):
        import miniprojet.signals 
