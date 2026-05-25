# Generated manually for the final open-ended survey response.

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('survey', '0008_attributes_topic'),
    ]

    operations = [
        migrations.CreateModel(
            name='OpenEndedResponse',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('question', models.CharField(max_length=1024)),
                ('answer', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('surveyer', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='survey.surveyer')),
            ],
        ),
    ]
