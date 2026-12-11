from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from decimal import Decimal

from rose_cakes.models import Cake, CakeVariant, Category


class Command(BaseCommand):
    help = 'Create labelled samples only in the isolated DEBUG rebuild. Never overwrites existing products.'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or not getattr(settings, 'ISOLATED_REBUILD', False):
            raise CommandError('Demo fixtures require DEBUG and ISOLATED_REBUILD.')
        category, _ = Category.objects.get_or_create(name='Development samples', defaults={'description': 'Synthetic catalogue for local review only.'})
        for index, (name, flavour, price) in enumerate([
            ('Chocolate celebration', 'Chocolate', '450.00'),
            ('Vanilla & rose', 'Vanilla', '425.00'),
            ('Berry gathering', 'Berry', '495.00'),
        ], start=1):
            sku = f'DEMO-CAKE-{index}-HALF'
            if CakeVariant.objects.filter(sku=sku).exists():
                continue
            cake = Cake.objects.create(name=name, description='Development sample for previewing cake options and the cart. Not a real product or an offer for sale.',
                                       price=price, weight='0.50', category=category, featured=True, is_demo=True)
            CakeVariant.objects.create(cake=cake, sku=sku, weight='0.50', flavour=flavour, price=price)
            CakeVariant.objects.create(cake=cake, sku=f'DEMO-CAKE-{index}-FULL', weight='1.00', flavour=flavour, price=Decimal(price) * 2)
        self.stdout.write(self.style.SUCCESS('Sample catalogue ready. Existing products were left unchanged.'))
