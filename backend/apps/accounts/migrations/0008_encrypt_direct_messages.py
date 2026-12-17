from django.db import migrations, models


def encrypt_existing(apps, schema_editor):
    DirectMessage = apps.get_model('accounts', 'DirectMessage')
    from apps.accounts.message_crypto import encrypt_message_text, is_encrypted

    for msg in DirectMessage.objects.exclude(text='').iterator():
        if is_encrypted(msg.text):
            continue
        msg.text = encrypt_message_text(msg.text)
        msg.save(update_fields=['text'])


def noop_reverse(apps, schema_editor):
    # On ne déchiffre pas en reverse (la clé pourrait avoir changé).
    pass


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0007_direct_messages'),
    ]

    operations = [
        migrations.AlterField(
            model_name='directmessage',
            name='text',
            field=models.TextField(blank=True, verbose_name='texte'),
        ),
        migrations.RunPython(encrypt_existing, noop_reverse),
    ]
