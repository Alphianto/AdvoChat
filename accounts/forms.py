from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser
 
class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=30, required=False)
    last_name  = forms.CharField(max_length=30, required=False)
    email      = forms.EmailField(required=True)
    phone      = forms.CharField(max_length=15, required=False)
 
    class Meta:
        model  = CustomUser
        fields = ['first_name', 'last_name', 'username', 'email', 'phone', 'password1', 'password2']