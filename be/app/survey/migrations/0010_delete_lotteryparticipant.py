# Generated manually after removing lottery participation from the active app.

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('survey', '0009_openendedresponse'),
    ]

    operations = [
        migrations.DeleteModel(
            name='LotteryParticipant',
        ),
    ]
