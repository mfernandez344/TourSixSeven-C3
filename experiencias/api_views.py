from rest_framework import permissions, viewsets
from rest_framework.renderers import JSONRenderer

from .models import Experiencia
from .serializers import ExperienciaPublicaSerializer


class ExperienciaPublicaViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Endpoint público de solo lectura (únicamente GET) para experiencias publicadas.
    """

    serializer_class = ExperienciaPublicaSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    renderer_classes = [JSONRenderer]
    http_method_names = ['get']

    def get_queryset(self):
        queryset = (
            Experiencia.objects.filter(publicada=True)
            .prefetch_related('categorias')
            .order_by('fecha', 'nombre')
        )
        categoria = self.request.query_params.get('categoria')
        if categoria:
            categoria = categoria.strip()
            if categoria.isdigit():
                queryset = queryset.filter(categorias__id=int(categoria))
            else:
                queryset = queryset.filter(categorias__nombre__iexact=categoria)
            queryset = queryset.distinct()
        return queryset

    def head(self, request, *args, **kwargs):
        return self.http_method_not_allowed(request, *args, **kwargs)

    def options(self, request, *args, **kwargs):
        return self.http_method_not_allowed(request, *args, **kwargs)
