from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0004_phone_verification'),
    ]

    operations = [
        migrations.AlterField(
            model_name='phoneverificationchallenge',
            name='provider_message_sid',
            field=models.CharField(blank=True, max_length=128),
        ),
    ]
