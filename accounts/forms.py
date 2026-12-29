from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User
from artisans.models import Artisan


class CustomerRegistrationForm(UserCreationForm):

    email = forms.EmailField(required=True)

    class Meta:
        model = User

        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "password1",
            "password2",
        ]

    def save(self, commit=True):

        user = super().save(commit=False)

        user.email = self.cleaned_data["email"]
        user.role = User.Role.CUSTOMER

        if commit:
            user.save()

        return user


class ArtisanRegistrationForm(UserCreationForm):

    email = forms.EmailField(required=True)

    location = forms.CharField(max_length=150)

    specialization = forms.CharField(max_length=150)

    biography = forms.CharField(widget=forms.Textarea)

    experience = forms.IntegerField(min_value=0)

    profile_image = forms.ImageField(required=False)

    class Meta:
        model = User

        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "password1",
            "password2",
        ]

    def save(self, commit=True):

        user = super().save(commit=False)

        user.email = self.cleaned_data["email"]
        user.role = User.Role.ARTISAN

        if commit:
            user.save()

            Artisan.objects.create(
                user=user,
                location=self.cleaned_data["location"],
                specialization=self.cleaned_data["specialization"],
                biography=self.cleaned_data["biography"],
                experience=self.cleaned_data["experience"],
                profile_image=self.cleaned_data.get("profile_image"),
            )

        return user
