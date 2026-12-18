from django.urls import path
from django.templatetags.static import static
from django.views.generic import RedirectView
from . import views, storefront, classes, seo, custom, hosting

urlpatterns = [
    path('', storefront.homepage, name='homepage'),
    path('hooks/telegram/', hosting.telegram_webhook, name='telegram_webhook'),
    path('hooks/daily/', hosting.daily_task, name='daily_task'),
    path('healthz/', hosting.ping, name='ping'),
    path('robots.txt', seo.robots_txt, name='robots'),
    path('sitemap.xml', seo.sitemap_xml, name='sitemap'),
    path('favicon.ico', RedirectView.as_view(url=static('images/rose-icon.svg'), permanent=True)),
    path('catalog/', storefront.catalog, name='catalog'),
    path('cake/<int:cake_id>/', storefront.cake_detail, name='cake_detail'),
    path('add-to-cart/<int:cake_id>/', storefront.add_to_cart, name='add_to_cart'),
    path('buy-now/<int:cake_id>/', storefront.buy_now, name='buy_now'),
    path('remove-from-cart/<int:cake_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/', storefront.cart, name='cart'),
    path('cart/<str:key>/update/', storefront.update_cart, name='update_cart'),
    path('cart/<str:key>/remove/', storefront.remove_cart_item, name='remove_cart_item'),
    path('classes/', classes.classes, name='classes'),
    path('custom-cake/', custom.custom_cake, name='custom_cake'),
    path('checkout/', views.checkout, name='checkout'),
    path('order-confirmation/<int:order_id>/', views.order_confirmation, name='order_confirmation'),
    path('order-history/', views.order_history, name='order_history'),
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('search/', storefront.catalog, name='search'),
    path('search-suggestions/', views.search_suggestions, name='search_suggestions'),
    path('search-results/', views.search_results, name='search_results'),
    path('apply-coupon/', storefront.apply_coupon, name='apply_coupon'),
    path('privacy-policy/', views.privacy_policy, name='privacy_policy'),
    path('terms-conditions/', views.terms_conditions, name='terms_conditions'),
]
