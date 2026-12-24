"""Custom cake requests: the customer sends photos of a design and asks 'can you make this?'."""
import io
import re
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from PIL import Image, ImageOps

from .capacity import check_day
from .login_guard import client_ip
from .models import CustomCakePhoto, CustomCakeRequest
from .zone import AREAS, check_pincode

MAX_PHOTOS = 3
MAX_PHOTO_MB = 8
MIN_DAYS_AHEAD = 3
PER_PHONE_PER_DAY = 3
PER_IP_PER_DAY = 6


class MultiImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultiImageField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault('widget', MultiImageInput(attrs={'accept': 'image/*', 'multiple': True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = [f for f in (data if isinstance(data, (list, tuple)) else [data]) if f]
        if not files:
            raise forms.ValidationError('Please add at least one photo of the cake you like.')
        if len(files) > MAX_PHOTOS:
            raise forms.ValidationError(f'Please send at most {MAX_PHOTOS} photos.')
        for f in files:
            if f.size > MAX_PHOTO_MB * 1024 * 1024:
                raise forms.ValidationError(f'Each photo must be under {MAX_PHOTO_MB} MB.')
        return [super(MultiImageField, self).clean(f, initial) for f in files]


class CustomCakeForm(forms.ModelForm):
    photos = MultiImageField(label=f'Photos of the cake you like (1 to {MAX_PHOTOS})')
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={'tabindex': '-1', 'autocomplete': 'off'}))

    class Meta:
        model = CustomCakeRequest
        fields = ['pincode', 'occasion', 'pickup_date', 'size', 'flavour', 'cake_message', 'budget', 'details', 'name', 'whatsapp']
        labels = {'occasion': 'Occasion', 'pickup_date': 'Pickup date', 'size': 'Size',
                  'flavour': 'Flavour (optional)', 'cake_message': 'Message on the cake (optional)',
                  'budget': 'Your budget in ₹ (optional)', 'details': 'Anything else? (optional)',
                  'name': 'Your name', 'whatsapp': 'WhatsApp number'}
        widgets = {'pincode': forms.TextInput(attrs={'inputmode': 'numeric', 'autocomplete': 'postal-code', 'placeholder': '682001'}),
                   'pickup_date': forms.DateInput(attrs={'type': 'date'}),
                   'details': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Colours, theme, changes to the photo…'}),
                   'flavour': forms.TextInput(attrs={'placeholder': 'Chocolate, butterscotch, vanilla…'}),
                   'whatsapp': forms.TextInput(attrs={'inputmode': 'tel', 'autocomplete': 'tel', 'placeholder': '98765 43210'}),
                   'budget': forms.NumberInput(attrs={'min': 0, 'step': 50})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.earliest = timezone.localdate() + timedelta(days=MIN_DAYS_AHEAD)
        self.fields['pincode'].required = True
        self.fields['pickup_date'].widget.attrs['min'] = self.earliest.isoformat()
        self.fields['occasion'].choices = [(k, v.split(' · ')[0]) for k, v in CustomCakeRequest.OCCASIONS]

    def clean_pickup_date(self):
        d = self.cleaned_data['pickup_date']
        if d < self.earliest:
            raise forms.ValidationError(
                f"Custom cakes need at least {MIN_DAYS_AHEAD} days. The earliest pickup is {self.earliest:%a %d %b}.")
        if d > timezone.localdate() + timedelta(days=180):
            raise forms.ValidationError('Please choose a date within the next 6 months.')
        full = check_day(d, 1, self.earliest)
        if full:
            raise forms.ValidationError(full)
        return d

    def clean_pincode(self):
        pin, error = check_pincode(self.cleaned_data['pincode'])
        if error:
            raise forms.ValidationError(error)
        return pin

    def clean_whatsapp(self):
        digits = re.sub(r'\D', '', self.cleaned_data['whatsapp'])
        if len(digits) < 10 or len(digits) > 13:
            raise forms.ValidationError('Please enter a valid WhatsApp number, like 98765 43210.')
        return self.cleaned_data['whatsapp'].strip()

    def clean_website(self):
        if self.cleaned_data.get('website'):
            raise forms.ValidationError('Please leave this empty.')
        return ''


def _shrink(upload):
    """Re-save as JPEG, max 1600px: smaller files and no hidden location data (EXIF)."""
    upload.seek(0)
    im = ImageOps.exif_transpose(Image.open(upload)).convert('RGB')
    im.thumbnail((1600, 1600))
    out = io.BytesIO()
    im.save(out, 'JPEG', quality=85, optimize=True)
    return ContentFile(out.getvalue(), name='photo.jpg')


def _too_many(request, phone):
    day = timezone.localdate().isoformat()
    digits = re.sub(r'\D', '', phone)[-10:]
    keys = [(f'custom-req:phone:{digits}:{day}', PER_PHONE_PER_DAY), (f'custom-req:ip:{client_ip(request)}:{day}', PER_IP_PER_DAY)]
    if any(cache.get(k, 0) >= limit for k, limit in keys):
        return True
    for k, _ in keys:
        if not cache.add(k, 1, 86400):
            cache.incr(k)
    return False


def custom_cake(request):
    if request.method == 'POST':
        form = CustomCakeForm(request.POST, request.FILES)
        if form.is_valid():
            if _too_many(request, form.cleaned_data['whatsapp']):
                messages.error(request, 'You have sent several requests today. Please message us on WhatsApp instead.')
                return redirect('custom_cake')
            with transaction.atomic():
                req = form.save()
                for f in form.cleaned_data['photos']:
                    CustomCakePhoto.objects.create(request=req, image=_shrink(f))
            from .telegram_custom import send_custom_request_alert
            transaction.on_commit(lambda: send_custom_request_alert(req))
            return render(request, 'rose_cakes/custom_cake_sent.html', {'req': req})
    else:
        form = CustomCakeForm()
    return render(request, 'rose_cakes/custom_cake.html', {'form': form, 'min_days': MIN_DAYS_AHEAD, 'max_photos': MAX_PHOTOS, 'areas': AREAS})
