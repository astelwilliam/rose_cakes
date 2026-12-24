from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('rose_cakes', '0020_max_cakes_per_day'),
    ]

    operations = [
        migrations.AddField(
            model_name='customcakerequest',
            name='details_ml',
            field=models.TextField(blank=True, default='', editable=False),
        ),
        migrations.AddField(
            model_name='customcakerequest',
            name='flavour_ml',
            field=models.TextField(blank=True, default='', editable=False),
        ),
    ]
