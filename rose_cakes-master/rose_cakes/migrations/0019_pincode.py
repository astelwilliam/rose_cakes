from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('rose_cakes', '0018_custom_cake_requests'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='pincode',
            field=models.CharField(blank=True, default='', max_length=6),
        ),
        migrations.AddField(
            model_name='customcakerequest',
            name='pincode',
            field=models.CharField(blank=True, default='', max_length=6, verbose_name='Your pincode'),
        ),
    ]
