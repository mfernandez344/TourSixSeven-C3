from rest_framework.routers import SimpleRouter

from .api_views import ExperienciaPublicaViewSet

router = SimpleRouter()
router.register(r'experiencias', ExperienciaPublicaViewSet, basename='api-experiencia')

urlpatterns = router.urls
