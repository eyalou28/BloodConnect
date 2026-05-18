from rest_framework import routers
from .views import CategorieViewset, ProduitViewset

router = routers.DefaultRouter()
router.register('categorie', CategorieViewset, basename='categorie')
router.register('produit', ProduitViewset, basename='produit')

urlpatterns = router.urls