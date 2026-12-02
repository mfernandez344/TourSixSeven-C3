from rest_framework import serializers

from .models import Categoria, Experiencia


class CategoriaSerializer(serializers.ModelSerializer):
    """Serializador público de categorías turísticas."""

    class Meta:
        model = Categoria
        fields = ['id', 'nombre', 'descripcion']


class ExperienciaPublicaSerializer(serializers.ModelSerializer):
    """Serializador de solo lectura con campos estrictamente públicos."""

    imagen = serializers.CharField(source='url_imagen', read_only=True)
    cupos_disponibles = serializers.IntegerField(read_only=True)
    categorias = CategoriaSerializer(many=True, read_only=True)

    class Meta:
        model = Experiencia
        fields = [
            'id',
            'nombre',
            'descripcion',
            'ubicacion',
            'latitud',
            'longitud',
            'imagen',
            'fecha',
            'duracion',
            'precio_por_persona',
            'capacidad_maxima',
            'cupos_disponibles',
            'categorias',
        ]
