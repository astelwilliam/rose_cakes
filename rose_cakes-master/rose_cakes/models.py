from django.core.exceptions import ValidationError
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.validators import MinValueValidator
from decimal import Decimal

class Category(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Cake(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))])
    image = models.ImageField(upload_to='cakes/', blank=True, null=True)
    featured = models.BooleanField(default=False)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=1.0, help_text="Weight in kg", validators=[MinValueValidator(Decimal('0.01'))])
    active = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False, editable=False)
    ingredients = models.TextField(blank=True)
    allergens = models.TextField(blank=True, help_text="Blank means not supplied, not allergen-free.")
    portions = models.CharField(max_length=100, blank=True)
    lead_time_hours = models.PositiveIntegerField(null=True, blank=True, help_text="Leave blank until confirmed by the store.")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class CakeVariant(models.Model):
    class EggOption(models.TextChoices):
        UNSPECIFIED = 'unspecified', 'Not specified'
        WITH_EGG = 'with_egg', 'Contains egg'
        EGGLESS = 'eggless', 'Eggless'

    cake = models.ForeignKey(Cake, related_name='variants', on_delete=models.CASCADE)
    sku = models.CharField(max_length=80, unique=True)
    weight = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    flavour = models.CharField(max_length=100, blank=True)
    egg_option = models.CharField(max_length=12, choices=EggOption.choices, default=EggOption.UNSPECIFIED)
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))])
    available = models.BooleanField(default=True)

    class Meta:
        ordering = ('weight', 'flavour', 'egg_option', 'pk')
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name='variant_price_nonnegative'),
            models.CheckConstraint(condition=models.Q(weight__gt=0), name='variant_weight_positive'),
            models.CheckConstraint(condition=models.Q(egg_option__in=['unspecified', 'with_egg', 'eggless']), name='variant_egg_option_valid'),
            models.UniqueConstraint(fields=['cake', 'weight', 'flavour', 'egg_option'], name='variant_options_unique'),
        ]

    def clean(self):
        super().clean()
        self.flavour = self.flavour.strip()
        self.sku = self.sku.strip()

    def __str__(self):
        flavour = self.flavour or 'Flavour not specified'
        return f'{self.cake.name} / {self.weight} kg / {flavour} / {self.get_egg_option_display()}'


def check_discount(obj, errors, lowest):
    """Same rules as the Telegram bot: ends after it starts, and at most 90% off."""
    if obj.valid_from and obj.valid_until:
        if obj.valid_until <= obj.valid_from:
            errors['valid_until'] = 'The end must be after the start.'
        elif obj._state.adding and obj.valid_until <= timezone.now():
            errors['valid_until'] = 'This date is already over.'
    if obj.discount_percentage is not None and not lowest <= obj.discount_percentage <= 90:
        errors['discount_percentage'] = f'Must be between {lowest} and 90.'


class SpecialOffer(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    discount_percentage = models.DecimalField(max_digits=5, decimal_places=2, help_text="Discount percentage (e.g., 10 for 10%)")
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Fixed discount amount (alternative to percentage)")
    minimum_order_value = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Minimum order value to apply offer")
    active = models.BooleanField(default=True)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    image = models.ImageField(upload_to='offers/', blank=True, null=True)
    cakes = models.ManyToManyField('Cake', blank=True, related_name='offers', help_text='Leave empty for all cakes.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title

    def clean(self):
        errors = {}
        check_discount(self, errors, 0)  # 0 is fine here: an offer can be a rupee amount instead
        if errors:
            raise ValidationError(errors)

    def is_valid(self):
        now = timezone.now()
        return self.active and self.valid_from <= now <= self.valid_until

    def get_discount_amount(self, order_total):
        if not self.is_valid() or order_total < self.minimum_order_value:
            return 0
        
        if self.discount_percentage > 0:
            return order_total * (self.discount_percentage / 100)
        elif self.discount_amount > 0:
            return min(self.discount_amount, order_total)
        return 0

class Coupon(models.Model):
    code = models.CharField(max_length=20, unique=True)
    discount_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    active = models.BooleanField(default=True)
    usage_limit = models.PositiveIntegerField(default=100)
    used_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.code

    def clean(self):
        # Checkout looks for capital letters, so a code saved in small letters would never work.
        self.code = ''.join((self.code or '').split()).upper()
        errors = {}
        check_discount(self, errors, 1)
        if self.usage_limit is not None and self.usage_limit < 1:
            errors['usage_limit'] = 'Must be at least 1.'
        if errors:
            raise ValidationError(errors)

class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending · കാത്തിരിക്കുന്നു'),
        ('confirmed', 'Confirmed · സ്ഥിരീകരിച്ചു'),
        ('processing', 'Preparing · തയ്യാറാക്കുന്നു'),
        ('ready_for_pickup', 'Ready for pickup · എടുക്കാൻ തയ്യാർ'),
        ('picked_up', 'Picked up · കൈപ്പറ്റി'),
        ('cancelled', 'Cancelled · റദ്ദാക്കി'),
    ]

    customer_name = models.CharField(max_length=100)
    customer_email = models.EmailField()
    whatsapp_number = models.CharField(max_length=20, blank=True, null=True)
    pincode = models.CharField(max_length=6, blank=True, default='')
    pickup_date = models.DateField(default=timezone.now)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True)
    special_offer = models.ForeignKey(SpecialOffer, on_delete=models.SET_NULL, null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tracking_number = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Order {self.id} - {self.customer_name}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    cake = models.ForeignKey(Cake, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    variant = models.ForeignKey(CakeVariant, null=True, blank=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=200, blank=True)
    variant_description = models.CharField(max_length=250, blank=True)
    cake_message = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"{self.quantity} x {self.cake.name}"

class SiteSettings(models.Model):
    site_name = models.CharField(max_length=100, default="Rose Cakes")
    logo = models.ImageField(upload_to='site/', blank=True, null=True, help_text="Upload site logo")
    hero_image = models.ImageField(upload_to='site/', blank=True, null=True, help_text="Main hero image for homepage")
    about_image_1 = models.ImageField(upload_to='site/', blank=True, null=True, help_text="About section image 1")
    about_image_2 = models.ImageField(upload_to='site/', blank=True, null=True, help_text="About section image 2")
    about_image_3 = models.ImageField(upload_to='site/', blank=True, null=True, help_text="About section image 3")
    about_image_4 = models.ImageField(upload_to='site/', blank=True, null=True, help_text="About section image 4")
    
    # Social Media Links
    instagram_url = models.URLField(blank=True, null=True, help_text="Instagram profile URL")
    facebook_url = models.URLField(blank=True, null=True, help_text="Facebook page URL")
    twitter_url = models.URLField(blank=True, null=True, help_text="Twitter profile URL")
    email = models.EmailField(blank=True, null=True, help_text="Contact email address")
    
    # Contact Information
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)

    # One baker, so a limit per pickup day (see capacity.py)
    max_cakes_per_day = models.PositiveSmallIntegerField('Most cakes per day', default=3, validators=[MinValueValidator(1)],
        help_text='The website stops taking orders for a pickup day when it has this many cakes.')

    # Store Description
    store_description = models.TextField(blank=True, null=True, help_text="Store description")

    # WhatsApp
    whatsapp_number = models.CharField(max_length=20, blank=True, null=True, help_text="WhatsApp number")

    # SEO and Meta
    meta_description = models.TextField(blank=True, null=True, help_text="Site meta description for SEO")
    meta_keywords = models.CharField(max_length=500, blank=True, null=True, help_text="Comma-separated keywords")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"

    def __str__(self):
        return self.site_name

    @classmethod
    def get_settings(cls):
        """Get the first (and typically only) site settings instance"""
        return cls.objects.first()


class Season(models.Model):
    """Seasonal theme (e.g. Christmas). The active one recolours the site and shows a homepage banner."""
    DECORATIONS = [('none', 'None'), ('snow', 'Falling snow'), ('stars', 'Stars')]
    name = models.CharField(max_length=60)
    start_date = models.DateField()
    end_date = models.DateField()
    is_enabled = models.BooleanField(default=True, help_text='Untick to switch this season off.')
    banner_title = models.CharField(max_length=120)
    banner_text = models.CharField(max_length=250, blank=True)
    button_text = models.CharField(max_length=40, blank=True, default='See the menu')
    button_link = models.CharField(max_length=200, blank=True, default='/catalog/')
    accent_color = models.CharField(max_length=7, default='#9b304d', help_text='Main colour, e.g. #1f5c3a')
    soft_color = models.CharField(max_length=7, default='#f5dfe4', help_text='Light tint used for highlights')
    background_color = models.CharField(max_length=7, default='#fff8f2')
    hero_image = models.ImageField(upload_to='seasons/', blank=True, null=True, help_text='Optional: replaces the homepage photo during this season')
    decoration = models.CharField(max_length=10, choices=DECORATIONS, default='none')

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return f"{self.name} ({self.start_date:%d %b} – {self.end_date:%d %b %Y})"

    @classmethod
    def current(cls):
        today = timezone.localdate()
        return cls.objects.filter(is_enabled=True, start_date__lte=today, end_date__gte=today).first()


class BakingClass(models.Model):
    title = models.CharField(max_length=120)
    summary = models.CharField(max_length=250, help_text='One line shown on the class list')
    description = models.TextField(blank=True)
    class_date = models.DateTimeField(blank=True, null=True, help_text='Leave empty if dates are not fixed yet')
    duration = models.CharField(max_length=60, blank=True, help_text='e.g. 3 hours')
    price = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)
    seats = models.PositiveIntegerField(blank=True, null=True)
    image = models.ImageField(upload_to='classes/', blank=True, null=True)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['class_date', '-created_at']
        verbose_name_plural = 'baking classes'

    def __str__(self):
        return self.title


class ClassEnquiry(models.Model):
    baking_class = models.ForeignKey(BakingClass, null=True, blank=True, on_delete=models.SET_NULL, related_name='enquiries')
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, help_text='Phone or WhatsApp')
    people = models.PositiveSmallIntegerField(default=1)
    message = models.TextField(blank=True, max_length=1000)
    handled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'class enquiries'

    def __str__(self):
        return f"{self.name} – {self.baking_class or 'General'}"


class ClassMedia(models.Model):
    """Photos and short videos shown on the baking classes page. Post new ones from admin."""
    file = models.FileField(upload_to='classes/media/', help_text='Photo (jpg/png/webp) or short video (mp4)')
    caption = models.CharField(max_length=150, blank=True)
    is_teacher_photo = models.BooleanField(default=False, help_text='Tick for the photo shown beside "Your teacher"')
    order = models.PositiveIntegerField(default=0, help_text='Smaller numbers show first')
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', '-created_at']
        verbose_name = 'class photo / video'
        verbose_name_plural = 'class photos & videos'

    def __str__(self):
        return self.caption or self.file.name

    @property
    def is_video(self):
        return self.file.name.lower().endswith(('.mp4', '.webm', '.mov'))


class Testimonial(models.Model):
    """Customer reviews shown on the homepage (e.g. copied from Google reviews)."""
    name = models.CharField(max_length=60, help_text='First name is enough')
    text = models.TextField(max_length=500)
    stars = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(1)])
    source = models.CharField(max_length=40, blank=True, default='Google review')
    order = models.PositiveIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.name}: {self.text[:40]}"


def _custom_photo_path(instance, filename):
    import uuid
    return f'custom/{uuid.uuid4().hex}.jpg'


class CustomCakeRequest(models.Model):
    """A customer's own design: they send photos and ask 'can you make this?'. The owner quotes on WhatsApp."""
    OCCASIONS = [
        ('birthday', 'Birthday · ജന്മദിനം'), ('wedding', 'Wedding / engagement · വിവാഹം'),
        ('baby', 'Baby shower / baptism · ബേബി ഷവർ / മാമോദീസ'), ('anniversary', 'Anniversary · വാർഷികം'),
        ('other', 'Other · മറ്റുള്ളവ'),
    ]
    SIZES = [
        ('0.5', '0.5 kg (4-6 people)'), ('1', '1 kg (8-10 people)'), ('1.5', '1.5 kg (12-15 people)'),
        ('2', '2 kg (16-20 people)'), ('more', 'More than 2 kg'), ('unsure', 'Not sure, please suggest'),
    ]
    STATUSES = [
        ('new', 'New · പുതിയത്'), ('quoted', 'Price sent · വില അയച്ചു'),
        ('declined', "Can't do · ചെയ്യാൻ കഴിയില്ല"), ('done', 'Done · കഴിഞ്ഞു'),
    ]
    name = models.CharField(max_length=100)
    whatsapp = models.CharField('WhatsApp number', max_length=20)
    pincode = models.CharField('Your pincode', max_length=6, blank=True, default='')
    occasion = models.CharField(max_length=20, choices=OCCASIONS, default='birthday')
    pickup_date = models.DateField()
    size = models.CharField(max_length=10, choices=SIZES, default='1')
    flavour = models.CharField(max_length=100, blank=True)
    cake_message = models.CharField('Message on the cake', max_length=100, blank=True)
    budget = models.PositiveIntegerField('Budget (₹)', null=True, blank=True)
    details = models.TextField('Anything else', blank=True, max_length=1000)
    # The customer's words in Malayalam, for the owner (filled in by telegram_custom.add_malayalam)
    details_ml = models.TextField(blank=True, default='', editable=False)
    flavour_ml = models.TextField(blank=True, default='', editable=False)
    status = models.CharField(max_length=10, choices=STATUSES, default='new')
    quoted_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    photos_deleted = models.BooleanField(default=False, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'custom cake request · കസ്റ്റം കേക്ക്'
        verbose_name_plural = 'custom cake requests · കസ്റ്റം കേക്കുകൾ'

    def __str__(self):
        return f"#{self.id} {self.name} · {self.get_occasion_display().split(' · ')[0]} · {self.pickup_date:%d %b}"


class CustomCakePhoto(models.Model):
    request = models.ForeignKey(CustomCakeRequest, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to=_custom_photo_path)

    def delete(self, *args, **kwargs):
        self.image.delete(save=False)
        return super().delete(*args, **kwargs)
