from django.db import migrations, models


class Migration(migrations.Migration):
    """Base documentaire unique : les documents ne sont plus séparés en TDR / rapports."""

    dependencies = [
        ("detector", "0003_reference_index"),
    ]

    operations = [
        migrations.AlterField(
            model_name="studydocument",
            name="document_type",
            field=models.CharField(
                choices=[("DOCUMENT", "Document"), ("TDR", "TDR"), ("RAPPORT", "Rapport d'étude")],
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="studydocument",
            name="source_signature",
            field=models.CharField(blank=True, max_length=100),
        ),
    ]
