from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("detector", "0004_base_documentaire_unique"),
    ]

    operations = [
        migrations.AddField(
            model_name="studydocument",
            name="structure",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="studydocument",
            name="document_kind",
            field=models.CharField(blank=True, db_index=True, max_length=20),
        ),
        migrations.AddField(
            model_name="studydocument",
            name="document_kind_details",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
