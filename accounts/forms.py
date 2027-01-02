import re

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.password_validation import validate_password

from .models import User
from artisans.models import Artisan
from products.models import Category


INDIAN_STATES = [
    ("", "Select"),
    ("Andhra Pradesh", "Andhra Pradesh"),
    ("Arunachal Pradesh", "Arunachal Pradesh"),
    ("Assam", "Assam"),
    ("Bihar", "Bihar"),
    ("Chhattisgarh", "Chhattisgarh"),
    ("Goa", "Goa"),
    ("Gujarat", "Gujarat"),
    ("Haryana", "Haryana"),
    ("Himachal Pradesh", "Himachal Pradesh"),
    ("Jharkhand", "Jharkhand"),
    ("Karnataka", "Karnataka"),
    ("Kerala", "Kerala"),
    ("Madhya Pradesh", "Madhya Pradesh"),
    ("Maharashtra", "Maharashtra"),
    ("Manipur", "Manipur"),
    ("Meghalaya", "Meghalaya"),
    ("Mizoram", "Mizoram"),
    ("Nagaland", "Nagaland"),
    ("Odisha", "Odisha"),
    ("Punjab", "Punjab"),
    ("Rajasthan", "Rajasthan"),
    ("Sikkim", "Sikkim"),
    ("Tamil Nadu", "Tamil Nadu"),
    ("Telangana", "Telangana"),
    ("Tripura", "Tripura"),
    ("Uttar Pradesh", "Uttar Pradesh"),
    ("Uttarakhand", "Uttarakhand"),
    ("West Bengal", "West Bengal"),
    ("Andaman and Nicobar Islands", "Andaman and Nicobar Islands"),
    ("Chandigarh", "Chandigarh"),
    ("Dadra and Nagar Haveli and Daman and Diu", "Dadra and Nagar Haveli and Daman and Diu"),
    ("Delhi", "Delhi"),
    ("Jammu & Kashmir", "Jammu & Kashmir"),
    ("Ladakh", "Ladakh"),
    ("Lakshadweep", "Lakshadweep"),
    ("Puducherry", "Puducherry"),
]

DEFAULT_SHOP_CATEGORIES = [
    "Basketry & Bamboo Crafts",
    "Glass Crafts",
    "Handmade Clothing",
    "Handmade Gifts",
    "Home Decor",
    "Jewellery",
    "Leather Crafts",
    "Metalcraft",
    "Natural & Organic Crafts",
    "Paintings & Artwork",
    "Paper Crafts",
    "Pottery & Ceramics",
    "Textiles & Fabrics",
    "Traditional & Folk Crafts",
    "Woodcraft",
]


def _generate_unique_username(email):
    """Create a unique, valid Django username derived from an email address."""
    local_part = email.split("@", 1)[0]
    base = re.sub(r"[^a-zA-Z0-9._-]", "", local_part).strip("._-") or "user"
    base = base[:120]
    username = base
    suffix = 1
    while User.objects.filter(username__iexact=username).exists():
        suffix += 1
        username = f"{base}{suffix}"
    return username


class EmailLoginForm(forms.Form):
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "placeholder": "Enter your email",
                "autocomplete": "email",
                "autofocus": True,
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Enter your password",
                "autocomplete": "current-password",
            }
        ),
    )
    remember_me = forms.BooleanField(
        required=False,
        label="Remember me",
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        email = (cleaned_data.get("email") or "").strip()
        password = cleaned_data.get("password")

        if email and password is not None:
            matched_users = User.objects.filter(email__iexact=email)
            authenticated_user = None
            for candidate in matched_users:
                user = authenticate(
                    self.request,
                    username=candidate.username,
                    password=password,
                )
                if user is not None:
                    authenticated_user = user
                    break

            if authenticated_user is None:
                raise forms.ValidationError(
                    "Invalid email or password. Please try again."
                )

            if not authenticated_user.is_active:
                raise forms.ValidationError("This account is inactive.")

            self.user_cache = authenticated_user

        return cleaned_data

    def get_user(self):
        return self.user_cache


class CustomerRegistrationForm(forms.Form):

    name = forms.CharField(
        label="Name",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Enter your name",
                "autocomplete": "name",
                "autofocus": True,
            }
        ),
    )
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "placeholder": "Enter your email",
                "autocomplete": "email",
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Enter your password",
                "autocomplete": "new-password",
            }
        ),
    )
    confirm_password = forms.CharField(
        label="Confirm Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Confirm your password",
                "autocomplete": "new-password",
            }
        ),
    )
    agree_terms = forms.BooleanField(
        required=True,
        error_messages={"required": "Please agree to the Terms & Conditions."},
    )

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        name = (cleaned_data.get("name") or "").strip()
        email = (cleaned_data.get("email") or "").strip()

        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Passwords do not match.")

        if password:
            parts = name.split(None, 1)
            temp_user = User(
                username=email.split("@", 1)[0] if email else "",
                first_name=parts[0] if parts else "",
                last_name=parts[1] if len(parts) > 1 else "",
                email=email,
            )
            try:
                validate_password(password, user=temp_user)
            except forms.ValidationError as exc:
                self.add_error("password", exc)

        return cleaned_data

    def save(self, commit=True):
        name = self.cleaned_data["name"].strip()
        email = self.cleaned_data["email"].strip().lower()
        parts = name.split(None, 1)
        first_name = parts[0] if parts else ""
        last_name = parts[1] if len(parts) > 1 else ""

        user = User(
            username=_generate_unique_username(email),
            first_name=first_name,
            last_name=last_name,
            email=email,
            role=User.Role.CUSTOMER,
        )
        user.set_password(self.cleaned_data["password"])

        if commit:
            user.save()

        return user


class ArtisanRegistrationForm(forms.Form):

    # Step 1: Personal Information
    full_name = forms.CharField(
        label="Full Name",
        max_length=150,
    )
    email = forms.EmailField(
        label="Email",
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(),
    )
    confirm_password = forms.CharField(
        label="Confirm Password",
        strip=False,
        widget=forms.PasswordInput(),
    )

    # Step 2: Shop Information
    shop_name = forms.CharField(
        label="Shop Name",
        max_length=150,
    )
    shop_description = forms.CharField(
        label="Shop description",
        max_length=2000,
        widget=forms.Textarea(),
    )
    shop_category = forms.ChoiceField(
        label="Shop Category",
        choices=[],
    )
    profile_image = forms.ImageField(
        label="Profile picture",
        required=True,
        error_messages={"required": "Please upload a profile picture."},
    )

    # Step 3: Contact Information
    phone = forms.CharField(
        label="Phone",
        max_length=30,
    )
    street = forms.CharField(
        label="Street",
        max_length=255,
    )
    city = forms.CharField(
        label="City",
        max_length=100,
    )
    state = forms.ChoiceField(
        label="State/province",
        choices=INDIAN_STATES,
    )
    country = forms.CharField(
        label="Country",
        max_length=100,
        initial="India",
    )
    postal_code = forms.CharField(
        label="ZIP / Postal code",
        max_length=20,
    )

    # Step 4: Terms
    agree_terms = forms.BooleanField(
        required=True,
        error_messages={
            "required": "Please agree to the Terms and Conditions and Privacy Policy."
        },
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        seen = set()
        choices = [("", "Select category")]
        try:
            db_names = list(
                Category.objects.order_by("name").values_list("name", flat=True)
            )
        except Exception:
            db_names = []
        source_names = db_names if db_names else DEFAULT_SHOP_CATEGORIES
        for name in source_names:
            key = name.strip().lower()
            if name and key not in seen:
                seen.add(key)
                choices.append((name, name))
        self.fields["shop_category"].choices = choices

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_profile_image(self):
        image = self.cleaned_data.get("profile_image")
        if image and image.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Image size must be 10MB or smaller.")
        return image

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        full_name = (cleaned_data.get("full_name") or "").strip()
        email = (cleaned_data.get("email") or "").strip()

        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Passwords do not match.")

        if password:
            parts = full_name.split(None, 1)
            temp_user = User(
                username=email.split("@", 1)[0] if email else "",
                first_name=parts[0] if parts else "",
                last_name=parts[1] if len(parts) > 1 else "",
                email=email,
            )
            try:
                validate_password(password, user=temp_user)
            except forms.ValidationError as exc:
                self.add_error("password", exc)

        return cleaned_data

    def save(self, commit=True):
        full_name = self.cleaned_data["full_name"].strip()
        email = self.cleaned_data["email"].strip().lower()
        parts = full_name.split(None, 1)
        first_name = parts[0] if parts else ""
        last_name = parts[1] if len(parts) > 1 else ""

        city = self.cleaned_data["city"].strip()
        country = self.cleaned_data["country"].strip()
        country_suffix = "IN" if country.lower() == "india" else country
        location = f"{city}, {country_suffix}" if country_suffix else city

        raw_shop_name = self.cleaned_data["shop_name"].strip()
        if not raw_shop_name or raw_shop_name.lower() == full_name.lower():
            final_shop_name = f"{full_name}'s Studio"
        else:
            final_shop_name = raw_shop_name

        user = User(
            username=_generate_unique_username(email),
            first_name=first_name,
            last_name=last_name,
            email=email,
            role=User.Role.ARTISAN,
        )
        user.set_password(self.cleaned_data["password"])

        if commit:
            user.save()
            Artisan.objects.create(
                user=user,
                shop_name=final_shop_name,
                location=location,
                phone_number=self.cleaned_data["phone"].strip(),
                street=self.cleaned_data["street"].strip(),
                city=city,
                state=self.cleaned_data["state"].strip(),
                country=country,
                postal_code=self.cleaned_data["postal_code"].strip(),
                specialization=self.cleaned_data["shop_category"].strip(),
                biography=self.cleaned_data["shop_description"].strip(),
                experience=0,
                profile_image=self.cleaned_data.get("profile_image"),
            )

        return user
