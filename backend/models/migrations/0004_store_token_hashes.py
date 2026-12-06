import hashlib

from django.db import migrations, models


def hash_existing_values(apps, schema_editor):
    """Replace stored plain codes and tokens with their SHA-256, so already issued ones keep working."""
    for model_name, field_name in (
        ('AuthorizationCode', 'code_hash'),
        ('AccessToken', 'token_hash'),
        ('RefreshToken', 'token_hash'),
    ):
        model = apps.get_model('core', model_name)
        for row in model.objects.only('pk', field_name).iterator():
            plain = getattr(row, field_name)
            digest = hashlib.sha256(plain.encode('utf-8')).hexdigest()
            model.objects.filter(pk=row.pk).update(**{field_name: digest})


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0003_ssouser_username_not_unique'),
    ]

    operations = [
        migrations.RenameField('authorizationcode', 'code', 'code_hash'),
        migrations.RenameField('accesstoken', 'token', 'token_hash'),
        migrations.RenameField('refreshtoken', 'token', 'token_hash'),
        migrations.RunPython(hash_existing_values, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='authorizationcode',
            name='code_hash',
            field=models.CharField(max_length=64, unique=True),
        ),
        migrations.AlterField(
            model_name='accesstoken',
            name='token_hash',
            field=models.CharField(max_length=64, unique=True),
        ),
        migrations.AlterField(
            model_name='refreshtoken',
            name='token_hash',
            field=models.CharField(max_length=64, unique=True),
        ),
    ]
