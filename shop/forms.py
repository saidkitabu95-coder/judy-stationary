from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import ContactMessage, NewsletterSubscriber, Order, Review


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = [
            'full_name',
            'email',
            'phone',
            'address',
            'city',
            'postal_code',
            'country',
            'payment_method',
            'notes',
        ]
        widgets = {
            'full_name': forms.TextInput(attrs={'placeholder': 'Amina Hassan'}),
            'email': forms.EmailInput(attrs={'placeholder': 'amina@example.co.tz'}),
            'phone': forms.TextInput(attrs={'placeholder': '+255 777 123 456'}),
            'address': forms.TextInput(attrs={'placeholder': 'Kenyatta Road, Plot 14, Stone Town'}),
            'city': forms.TextInput(attrs={'placeholder': 'Zanzibar City'}),
            'postal_code': forms.TextInput(attrs={'placeholder': '71101'}),
            'country': forms.TextInput(attrs={'placeholder': 'Tanzania'}),
            'payment_method': forms.RadioSelect(),
            'notes': forms.Textarea(
                attrs={
                    'rows': 3,
                    'placeholder': 'Gift note, Zanzibar landmark, or delivery time preference (optional)',
                }
            ),
        }


class ReviewForm(forms.ModelForm):
    RATING_CHOICES = [(i, f'{i} Stars') for i in range(5, 0, -1)]
    rating = forms.ChoiceField(choices=RATING_CHOICES, widget=forms.Select())

    class Meta:
        model = Review
        fields = ['author_name', 'rating', 'comment']
        widgets = {
            'author_name': forms.TextInput(attrs={'placeholder': 'Your name'}),
            'comment': forms.Textarea(
                attrs={
                    'rows': 3,
                    'placeholder': 'Share how the paper feels, pen smoothness, or how you use it...',
                }
            ),
        }


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'subject', 'message']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'Your full name'}),
            'email': forms.EmailInput(attrs={'placeholder': 'you@example.co.tz'}),
            'subject': forms.TextInput(attrs={'placeholder': 'Wholesale, order question, or custom gift set'}),
            'message': forms.Textarea(attrs={'rows': 5, 'placeholder': 'Write us a note...'}),
        }


class NewsletterForm(forms.ModelForm):
    class Meta:
        model = NewsletterSubscriber
        fields = ['email']
        widgets = {
            'email': forms.EmailInput(attrs={'placeholder': 'Your email address'}),
        }


class SignupForm(UserCreationForm):
    first_name = forms.CharField(max_length=50, required=True)
    last_name = forms.CharField(max_length=50, required=False)
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password1', 'password2']

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email'].lower()
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        if commit:
            user.save()
        return user


class StyledLoginForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={'placeholder': 'Username'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'placeholder': 'Password'}))
