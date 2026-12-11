from decimal import Decimal
from importlib import import_module

from django.contrib.auth.models import Permission, User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.forms import modelform_factory
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from .models import Cake, CakeVariant


class CatalogueModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cake = Cake.objects.create(name='Synthetic cake', description='Test only', price='450.00')

    def variant(self, **overrides):
        fields = dict(cake=self.cake, sku='TEST-500', weight='0.50', price='250.00')
        fields.update(overrides)
        return CakeVariant(**fields)

    def test_unknown_content_does_not_make_dietary_claims(self):
        obj = self.variant()
        obj.full_clean()
        obj.save()
        self.assertEqual(obj.egg_option, 'unspecified')
        self.assertEqual(obj.flavour, '')
        self.assertEqual(self.cake.allergens, '')
        self.assertIsNone(self.cake.lead_time_hours)

    def test_invalid_variant_values_rejected_by_forms_and_database(self):
        for fields in ({'price': '-0.01'}, {'weight': '0'}, {'egg_option': 'unknown'}):
            with self.subTest(fields=fields):
                with self.assertRaises(ValidationError):
                    self.variant(**fields).full_clean()
                with self.assertRaises(IntegrityError), transaction.atomic():
                    self.variant(**fields).save()

    def test_duplicate_sku_and_options_rejected(self):
        self.variant().save()
        for fields in ({'weight': '1.00'}, {'sku': 'OTHER-SKU'}):
            with self.subTest(fields=fields):
                with self.assertRaises(ValidationError):
                    self.variant(**fields).full_clean()
                with self.assertRaises(IntegrityError), transaction.atomic():
                    self.variant(**fields).save()

    def test_explicit_options_are_distinct(self):
        self.variant().save()
        self.variant(sku='TEST-EGGLESS', egg_option='eggless').save()
        self.variant(sku='TEST-CHOC', flavour='Chocolate').save()
        self.assertEqual(self.cake.variants.count(), 3)

    def test_staff_product_form_rejects_invalid_values(self):
        form_class = modelform_factory(Cake, fields=['name', 'description', 'price', 'weight', 'lead_time_hours'])
        form = form_class(data={'name': 'Test', 'description': 'Synthetic', 'price': '-1', 'weight': '0', 'lead_time_hours': '-1'})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {'price', 'weight', 'lead_time_hours'})

    def test_staff_variant_edit_requires_model_permission(self):
        obj = self.variant()
        obj.save()
        user = User.objects.create_user('catalogue-staff', is_staff=True)
        self.client.force_login(user)
        url = reverse('admin:rose_cakes_cakevariant_change', args=[obj.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        user.user_permissions.add(Permission.objects.get(codename='change_cakevariant'))
        self.assertContains(self.client.get(url), 'TEST-500')
        data = dict(cake=self.cake.pk, sku=obj.sku, weight='0.50', flavour='', egg_option='unspecified', price='275.50', available='on', _save='Save')
        self.assertEqual(self.client.post(url, data).status_code, 302)
        obj.refresh_from_db()
        self.assertEqual(obj.price, Decimal('275.50'))
        data['price'] = '-1'
        self.assertContains(self.client.post(url, data), 'Ensure this value is greater than or equal to 0.00')
        obj.refresh_from_db()
        self.assertEqual(obj.price, Decimal('275.50'))

    def test_customer_cannot_edit_variants(self):
        user = User.objects.create_user('catalogue-customer')
        self.client.force_login(user)
        url = reverse('admin:rose_cakes_cakevariant_add')
        self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(self.client.post(url, {}).status_code, 302)
        self.assertFalse(CakeVariant.objects.exists())

    def test_cake_admin_includes_variant_editor_and_content(self):
        user = User.objects.create_superuser('catalogue-admin', 'admin@example.test', 'test-only-password')
        self.client.force_login(user)
        response = self.client.get(reverse('admin:rose_cakes_cake_change', args=[self.cake.pk]))
        for field in ('variants-TOTAL_FORMS', 'ingredients', 'allergens', 'portions', 'lead_time_hours'):
            self.assertContains(response, f'name="{field}"')


class CatalogueMigrationTests(TransactionTestCase):
    old_target = [('rose_cakes', '0009_alter_order_status')]
    new_target = [('rose_cakes', '0012_storefront_order_snapshots')]

    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.old_target)
        self.old_apps = executor.loader.project_state(self.old_target).apps
        self.addCleanup(self.restore_schema)

    def restore_schema(self):
        # Repair only synthetic test records so cleanup also works after the rejection test.
        self.old_apps.get_model('rose_cakes', 'Cake').objects.filter(price__lt=0).update(price=1)
        executor = MigrationExecutor(connection)
        executor.migrate(self.new_target)

    def migrate(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.new_target)
        return executor.loader.project_state(self.new_target).apps

    def test_backfill_preserves_legacy_product_and_order_values(self):
        CakeOld = self.old_apps.get_model('rose_cakes', 'Cake')
        OrderOld = self.old_apps.get_model('rose_cakes', 'Order')
        ItemOld = self.old_apps.get_model('rose_cakes', 'OrderItem')
        cake = CakeOld.objects.create(name='Synthetic legacy', description='Migration fixture', price='399.90', weight='0.75', image='cakes/synthetic.jpg')
        order = OrderOld.objects.create(customer_name='Synthetic', customer_email='test@example.test', total_amount='700.00')
        item = ItemOld.objects.create(order=order, cake=cake, quantity=2, price='350.00')
        apps = self.migrate()
        variant = apps.get_model('rose_cakes', 'CakeVariant').objects.get(cake_id=cake.pk)
        self.assertEqual(variant.price, Decimal('399.90'))
        self.assertEqual(variant.weight, Decimal('0.75'))
        self.assertEqual(variant.egg_option, 'unspecified')
        self.assertEqual(variant.flavour, '')
        self.assertEqual(variant.sku, f'LEGACY-{cake.pk}')
        preserved = apps.get_model('rose_cakes', 'Cake').objects.get(pk=cake.pk)
        self.assertEqual(preserved.image.name, 'cakes/synthetic.jpg')
        self.assertEqual(preserved.price, Decimal('399.90'))
        self.assertEqual(apps.get_model('rose_cakes', 'Order').objects.get(pk=order.pk).total_amount, Decimal('700.00'))
        self.assertEqual(apps.get_model('rose_cakes', 'OrderItem').objects.get(pk=item.pk).price, Decimal('350.00'))
        migration = import_module('rose_cakes.migrations.0011_backfill_cake_variants')
        with connection.schema_editor() as editor:
            migration.backfill_variants(apps, editor)
        self.assertEqual(apps.get_model('rose_cakes', 'CakeVariant').objects.count(), 1)

    def test_invalid_legacy_data_stops_backfill_without_repricing(self):
        CakeOld = self.old_apps.get_model('rose_cakes', 'Cake')
        cake = CakeOld.objects.create(name='Invalid synthetic', description='Test', price='-1', weight='1.00')
        with self.assertRaisesMessage(RuntimeError, 'Variant backfill stopped'):
            self.migrate()
        cake.refresh_from_db()
        self.assertEqual(cake.price, Decimal('-1'))
        self.assertEqual(CakeVariant.objects.count(), 0)
