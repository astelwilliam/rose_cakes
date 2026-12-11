from django.db import migrations


def backfill_variants(apps, schema_editor):
    Cake = apps.get_model('rose_cakes', 'Cake')
    Variant = apps.get_model('rose_cakes', 'CakeVariant')
    alias = schema_editor.connection.alias
    cakes = Cake.objects.using(alias)
    if cakes.filter(price__lt=0).exists() or cakes.filter(weight__lte=0).exists():
        raise RuntimeError('Variant backfill stopped: legacy cakes have invalid prices or weights. Correct them explicitly before retrying.')
    for cake in cakes.iterator():
        Variant.objects.using(alias).get_or_create(
            sku=f'LEGACY-{cake.pk}',
            defaults={
                'cake_id': cake.pk,
                'weight': cake.weight,
                'price': cake.price,
                'flavour': '',
                'egg_option': 'unspecified',
                'available': cake.active,
            },
        )


class Migration(migrations.Migration):
    dependencies = [('rose_cakes', '0010_catalogue_variants')]
    operations = [migrations.RunPython(backfill_variants, migrations.RunPython.noop)]
