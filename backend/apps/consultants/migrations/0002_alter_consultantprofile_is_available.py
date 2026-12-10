from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('consultants', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='consultantprofile',
            name='is_available',
            field=models.BooleanField(default=False),
        ),
    ]
