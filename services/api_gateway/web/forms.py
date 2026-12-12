from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

# (value, name, what it means for the person asking)
DEPTH_OPTIONS = (
    ('quick', 'Quick', 'A fast overview from a few sources.'),
    ('standard', 'Standard', 'Balanced coverage for most questions.'),
    ('deep', 'Deep', 'The widest search. Takes the longest.'),
)


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email')

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email


class ResearchForm(forms.Form):
    query = forms.CharField(
        label='Your question',
        max_length=1000,
        widget=forms.Textarea(attrs={
            'rows': 3,
            'placeholder': 'For example: How do heat pumps perform in cold climates?',
            'autofocus': True,
        }),
        error_messages={'required': 'Type a question to research.'},
    )
    depth = forms.ChoiceField(
        choices=[(value, name) for value, name, _ in DEPTH_OPTIONS],
        initial='standard',
    )

    def clean_query(self):
        query = self.cleaned_data['query'].strip()
        if not query:
            raise forms.ValidationError('Type a question to research.')
        return query
