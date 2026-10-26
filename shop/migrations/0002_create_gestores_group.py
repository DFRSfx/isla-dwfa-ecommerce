from django.db import migrations

GESTORES = "gestores"


def create_gestores(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.get_or_create(name=GESTORES)


def delete_gestores(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name=GESTORES).delete()


class Migration(migrations.Migration):
    """Migração de dados: o grupo existe em todos os ambientes, CI incluído."""

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("shop", "0001_initial_domain"),
    ]

    operations = [
        migrations.RunPython(create_gestores, delete_gestores),
    ]
