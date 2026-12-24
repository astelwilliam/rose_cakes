import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('rose_cakes', '0019_pincode'),
    ]

    operations = [
        migrations.AddField(
            model_name='sitesettings',
            name='max_cakes_per_day',
            field=models.PositiveSmallIntegerField(
                default=3, help_text='The website stops taking orders for a pickup day when it has this many cakes.',
                validators=[django.core.validators.MinValueValidator(1)], verbose_name='Most cakes per day'),
        ),
    ]
