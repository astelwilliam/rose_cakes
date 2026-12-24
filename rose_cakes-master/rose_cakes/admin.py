from django.contrib import admin
from .models import Cake, CakeVariant, Order, OrderItem, Category, Coupon, SpecialOffer, SiteSettings
from .notifications import notify_user_order_status
from .telegram_alerts import send_admin_status_alert

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'created_at')
    search_fields = ('name', 'description')

class CakeVariantInline(admin.TabularInline):
    model = CakeVariant
    extra = 0


@admin.register(Cake)
class CakeAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'active', 'featured', 'category', 'created_at')
    list_filter = ('active', 'featured', 'category', 'created_at')
    search_fields = ('name', 'description')
    inlines = [CakeVariantInline]


@admin.register(CakeVariant)
class CakeVariantAdmin(admin.ModelAdmin):
    list_display = ('sku', 'cake', 'weight', 'flavour', 'egg_option', 'price', 'available')
    list_filter = ('available', 'egg_option', 'cake__category')
    search_fields = ('sku', 'cake__name', 'flavour')
    list_select_related = ('cake',)

@admin.register(SpecialOffer)
class SpecialOfferAdmin(admin.ModelAdmin):
    list_display = ('title', 'discount_percentage', 'discount_amount', 'minimum_order_value', 'active', 'valid_from', 'valid_until')
    list_filter = ('active', 'valid_from', 'valid_until')
    search_fields = ('title', 'description')
    list_editable = ('active', 'discount_percentage', 'discount_amount', 'minimum_order_value')
    filter_horizontal = ('cakes',)

@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_percentage', 'active', 'valid_from', 'valid_until', 'used_count')
    list_filter = ('active', 'valid_from', 'valid_until')
    search_fields = ('code',)
    readonly_fields = ('used_count',)  # the website counts this

    def get_form(self, request, obj=None, **kwargs):
        kwargs['help_texts'] = {
            'code': 'Saved in capital letters. Customers can type it in small letters.',
            'discount_percentage': 'From 1 to 90.',
            'usage_limit': 'How many orders can use this coupon in total, all customers together. After that it stops.'}
        return super().get_form(request, obj, **kwargs)

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer_name', 'whatsapp_number', 'pickup_date', 'total_amount', 'status', 'created_at')
    change_list_template = 'admin/rose_cakes/order/change_list.html'

    def changelist_view(self, request, extra_context=None):
        from django.utils import timezone
        today = timezone.localdate()
        live = Order.objects.exclude(status__in=['cancelled', 'picked_up'])
        extra_context = extra_context or {}
        extra_context['order_summary'] = [
            ('New today · ഇന്നത്തെ പുതിയവ', Order.objects.filter(created_at__date=today).count()),
            ('Waiting for answer · മറുപടി കാത്തിരിക്കുന്നവ', live.filter(status='pending').count()),
            ('To bake · ഉണ്ടാക്കേണ്ടവ', live.filter(status__in=['confirmed', 'processing']).count()),
            ('Ready for pickup · എടുക്കാൻ തയ്യാർ', live.filter(status='ready_for_pickup').count()),
            ('Picked up this month · ഈ മാസം കൈപ്പറ്റിയവ', Order.objects.filter(status='picked_up', updated_at__date__gte=today.replace(day=1)).count()),
        ]
        return super().changelist_view(request, extra_context)
    list_filter = ('status', 'created_at', 'user')
    search_fields = ('customer_name', 'customer_email', 'tracking_number')
    readonly_fields = ('tracking_number', 'created_at', 'updated_at')
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    actions = ('mark_confirmed', 'mark_preparing', 'mark_ready_for_pickup', 'mark_picked_up', 'mark_cancelled')

    class OrderItemInline(admin.TabularInline):
        model = OrderItem
        extra = 0
        fields = ('cake', 'quantity', 'price')
        readonly_fields = ()

    inlines = [OrderItemInline]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and 'status' in form.changed_data:
            send_admin_status_alert(obj, request.user.get_username())

    def _bulk_update_status(self, request, queryset, new_status, label):
        updated = 0
        for order in queryset:
            if order.status != new_status:
                order.status = new_status
                order.save(update_fields=['status', 'updated_at'])
                try:
                    notify_user_order_status(order)
                except Exception:
                    pass
                send_admin_status_alert(order, request.user.get_username())
                updated += 1
        self.message_user(request, f"{updated} order(s) → {label} · {updated} ഓർഡർ മാറ്റി.")

    def mark_confirmed(self, request, queryset):
        self._bulk_update_status(request, queryset, 'confirmed', 'confirmed')
    mark_confirmed.short_description = '✅ Confirmed · സ്ഥിരീകരിച്ചു'

    def mark_preparing(self, request, queryset):
        self._bulk_update_status(request, queryset, 'processing', 'Preparing')
    mark_preparing.short_description = '👩‍🍳 Preparing · തയ്യാറാക്കുന്നു'

    def mark_ready_for_pickup(self, request, queryset):
        self._bulk_update_status(request, queryset, 'ready_for_pickup', 'Ready for Pickup')
    mark_ready_for_pickup.short_description = '🎂 Ready for pickup · എടുക്കാൻ തയ്യാർ'

    def mark_picked_up(self, request, queryset):
        self._bulk_update_status(request, queryset, 'picked_up', 'Picked Up')
    mark_picked_up.short_description = '📦 Picked up · കൈപ്പറ്റി'

    def mark_cancelled(self, request, queryset):
        self._bulk_update_status(request, queryset, 'cancelled', 'Cancelled')
    mark_cancelled.short_description = '❌ Cancelled · റദ്ദാക്കി'

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'cake', 'quantity', 'price')
    list_filter = ('order__status',)

@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ('site_name', 'email', 'phone', 'created_at')
    search_fields = ('site_name', 'email')
    fieldsets = (
        ('Basic Information', {
            'fields': ('site_name', 'logo', 'hero_image', 'max_cakes_per_day')
        }),
        ('About Section Images', {
            'fields': ('about_image_1', 'about_image_2', 'about_image_3', 'about_image_4')
        }),
        ('Social Media Links', {
            'fields': ('instagram_url', 'facebook_url', 'twitter_url', 'email')
        }),
        ('Contact Information', {
            'fields': ('phone', 'address')
        }),
        ('SEO Settings', {
            'fields': ('meta_description', 'meta_keywords'),
            'classes': ('collapse',)
        }),
    )

    def has_add_permission(self, request):
        # Allow only one SiteSettings instance
        if SiteSettings.objects.exists():
            return False
        return super().has_add_permission(request)


from .models import Season, BakingClass, ClassEnquiry  # noqa: E402


@admin.register(Season)
class SeasonAdmin(admin.ModelAdmin):
    list_display = ('name', 'start_date', 'end_date', 'is_enabled', 'decoration')
    list_editable = ('is_enabled',)


class ClassEnquiryInline(admin.TabularInline):
    model = ClassEnquiry
    extra = 0
    fields = ('name', 'phone', 'people', 'message', 'handled', 'created_at')
    readonly_fields = ('created_at',)


@admin.register(BakingClass)
class BakingClassAdmin(admin.ModelAdmin):
    list_display = ('title', 'class_date', 'price', 'seats', 'is_published')
    list_editable = ('is_published',)
    inlines = [ClassEnquiryInline]


@admin.register(ClassEnquiry)
class ClassEnquiryAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'baking_class', 'people', 'created_at', 'handled')
    list_filter = ('handled', 'baking_class')
    list_editable = ('handled',)


from .models import ClassMedia  # noqa: E402


@admin.register(ClassMedia)
class ClassMediaAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'order', 'is_teacher_photo', 'is_published', 'created_at')
    list_editable = ('order', 'is_teacher_photo', 'is_published')


from .models import Testimonial  # noqa: E402


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ('name', 'stars', 'source', 'order', 'is_published')
    list_editable = ('order', 'is_published')


from django.utils.html import format_html  # noqa: E402
from .models import CustomCakeRequest, CustomCakePhoto  # noqa: E402


class CustomCakePhotoInline(admin.TabularInline):
    model = CustomCakePhoto
    extra = 0
    fields = ('preview',)
    readonly_fields = ('preview',)
    can_delete = False

    def preview(self, obj):
        return format_html('<a href="{0}" target="_blank"><img src="{0}" style="max-height:180px;border-radius:6px"></a>', obj.image.url) if obj.image else '-'
    preview.short_description = 'Photo · ഫോട്ടോ'

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(CustomCakeRequest)
class CustomCakeRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'whatsapp', 'occasion', 'pickup_date', 'size', 'status', 'quoted_price', 'created_at')
    list_filter = ('status', 'occasion')
    search_fields = ('name', 'whatsapp', 'details')
    readonly_fields = ('created_at', 'photos_deleted')
    inlines = [CustomCakePhotoInline]
