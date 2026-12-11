from django import forms
from rose_cakes.models import SiteSettings


class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ('site_name', 'address', 'phone', 'email', 'store_description',
                  'facebook_url', 'instagram_url', 'whatsapp_number')
