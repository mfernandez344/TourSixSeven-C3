from django.contrib import admin

from .models import Categoria, Experiencia, Reserva


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'descripcion')
    search_fields = ('nombre',)


@admin.register(Experiencia)
class ExperienciaAdmin(admin.ModelAdmin):
    list_display = (
        'nombre',
        'ubicacion',
        'fecha',
        'precio_por_persona',
        'capacidad_maxima',
        'cupos_disponibles_admin',
        'publicada',
    )
    list_filter = ('publicada', 'categorias', 'fecha')
    search_fields = ('nombre', 'ubicacion')
    filter_horizontal = ('categorias',)
    list_editable = ('publicada',)

    @admin.display(description='Cupos disponibles')
    def cupos_disponibles_admin(self, obj):
        return obj.cupos_disponibles


@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'cliente',
        'experiencia',
        'cantidad_participantes',
        'costo_total',
        'estado',
        'fecha_reserva',
    )
    list_filter = ('estado', 'fecha_reserva', 'experiencia')
    search_fields = ('cliente__username', 'cliente__email', 'experiencia__nombre')
    readonly_fields = ('costo_total', 'fecha_reserva', 'fecha_cancelacion')
