from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from rose_cakes.models import SiteSettings
from django.core.exceptions import PermissionDenied
from .forms import SiteSettingsForm

@login_required
def dashboard(request):
    if not request.user.is_staff:
        raise PermissionDenied
    return render(request, 'store_admin_app/dashboard.html')

@login_required
def store_settings(request):
    if not request.user.is_staff:
        raise PermissionDenied
    settings_obj, created = SiteSettings.objects.get_or_create(pk=1)
    form = SiteSettingsForm(request.POST if request.method == 'POST' else None, instance=settings_obj)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Store settings updated successfully!')
        return redirect('store_admin_app:store_settings')
    return render(request, 'store_admin_app/store_settings.html', {'form': form}, status=400 if request.method == 'POST' else 200)
