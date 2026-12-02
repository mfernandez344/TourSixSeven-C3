from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Reserva


class LoginForm(AuthenticationForm):
    """Formulario de autenticación estilizado para clientes de la agencia."""

    username = forms.CharField(
        label='Usuario',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control form-control-lg',
                'placeholder': 'Ingresa tu nombre de usuario',
                'autocomplete': 'username',
            }
        ),
    )
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control form-control-lg',
                'placeholder': 'Ingresa tu contraseña',
                'autocomplete': 'current-password',
            }
        ),
    )


class ReservaForm(forms.ModelForm):
    """Formulario con validación de servidor para reservar cupos en una experiencia."""

    class Meta:
        model = Reserva
        fields = ['cantidad_participantes']
        labels = {
            'cantidad_participantes': 'Cantidad de participantes',
        }
        widgets = {
            'cantidad_participantes': forms.NumberInput(
                attrs={
                    'class': 'form-control form-control-lg',
                    'min': 1,
                    'step': 1,
                    'value': 1,
                }
            ),
        }

    def __init__(self, *args, experiencia=None, **kwargs):
        self.experiencia = experiencia
        super().__init__(*args, **kwargs)
        if self.experiencia is not None:
            cupos = self.experiencia.cupos_disponibles
            if cupos > 0:
                self.fields['cantidad_participantes'].widget.attrs['max'] = cupos

    def clean_cantidad_participantes(self):
        cantidad = self.cleaned_data.get('cantidad_participantes')
        if cantidad is None or cantidad < 1:
            raise forms.ValidationError(
                'La cantidad de participantes debe ser al menos 1.'
            )
        if self.experiencia is not None and cantidad > self.experiencia.cupos_disponibles:
            raise forms.ValidationError(
                f'Solo quedan {self.experiencia.cupos_disponibles} cupos disponibles para esta experiencia.'
            )
        return cantidad
