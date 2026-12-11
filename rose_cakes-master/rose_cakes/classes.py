from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render

from .models import BakingClass, ClassEnquiry, ClassMedia
from .telegram_alerts import send_class_enquiry_alert


class EnquiryForm(forms.ModelForm):
    class Meta:
        model = ClassEnquiry
        fields = ['baking_class', 'name', 'phone', 'people', 'message']
        labels = {'baking_class': 'Which class?', 'phone': 'Phone / WhatsApp', 'people': 'How many people?',
                  'message': 'Anything we should know? (optional)'}
        widgets = {'message': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['baking_class'].queryset = BakingClass.objects.filter(is_published=True)
        self.fields['baking_class'].required = False
        self.fields['baking_class'].empty_label = 'Not sure yet / any class'
        self.fields['people'].min_value = 1
        self.fields['people'].widget.attrs.update(min=1, max=20)


def classes(request):
    if request.method == 'POST':
        form = EnquiryForm(request.POST)
        if form.is_valid():
            enquiry = form.save()
            transaction.on_commit(lambda: send_class_enquiry_alert(enquiry))
            messages.success(request, 'Thank you! We will call or WhatsApp you soon about the class.')
            return redirect('classes')
    else:
        initial = {}
        if request.GET.get('class', '').isdigit():
            initial['baking_class'] = int(request.GET['class'])
        form = EnquiryForm(initial=initial)
    return render(request, 'rose_cakes/classes.html', {
        'classes': BakingClass.objects.filter(is_published=True), 'form': form,
        'teacher_photo': ClassMedia.objects.filter(is_published=True, is_teacher_photo=True).first(),
        'gallery': ClassMedia.objects.filter(is_published=True, is_teacher_photo=False)})
