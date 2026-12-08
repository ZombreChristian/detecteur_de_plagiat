from django.conf import settings
from django.db import models


class StudyDocument(models.Model):
    TYPE_CHOICES = [("DOCUMENT", "Document"), ("TDR", "TDR"), ("RAPPORT", "Rapport d'étude")]

    title = models.CharField(max_length=500)
    object = models.TextField(blank=True)
    geographic_scope = models.CharField(max_length=255, blank=True)
    sector = models.CharField(max_length=255, blank=True)
    expected_results = models.TextField(blank=True)
    commissioning_entity = models.CharField(max_length=255, blank=True)
    year = models.PositiveIntegerField(null=True, blank=True)
    budget = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=100, blank=True)
    document_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    file_path = models.CharField(max_length=1000, blank=True)

    # Données préparées pour la détection. Elles sont remplies uniquement
    # pour les documents de référence indexés dans le corpus.
    is_reference = models.BooleanField(default=False, db_index=True)
    extracted_text = models.TextField(blank=True)
    cleaned_text = models.TextField(blank=True)
    embedding = models.JSONField(default=list, blank=True)
    embedding_model = models.CharField(max_length=255, blank=True)
    content_hash = models.CharField(max_length=64, blank=True, db_index=True)
    # Taille + date de modification du fichier source : évite de relire
    # (et de réextraire) un PDF inchangé à chaque démarrage.
    source_signature = models.CharField(max_length=100, blank=True)
    # Structure du document (blocs typés, pages, qualité d'extraction/OCR) et
    # nature détectée (TDR, RAPPORT_FINAL, AUTRE) avec les signaux observés.
    structure = models.JSONField(default=dict, blank=True)
    document_kind = models.CharField(max_length=20, blank=True, db_index=True)
    document_kind_details = models.JSONField(default=dict, blank=True)
    indexed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        permissions = (
            ("can_verify_tdr", "Vérifier un TDR / détecter un doublon"),
            ("can_analyze_report", "Analyser un rapport / détecter le plagiat"),
            ("can_view_history", "Consulter l'historique des analyses"),
            ("can_export_results", "Exporter les résultats PDF / Excel"),
            ("can_manage_registry", "Gérer le registre des études"),
            ("can_manage_users", "Gérer les utilisateurs, rôles et permissions"),
            ("can_manage_settings", "Gérer les paramètres de l'application"),
        )

    def __str__(self):
        return self.title


class WhitelistedPassage(models.Model):
    text = models.TextField(unique=True)
    reason = models.CharField(max_length=500, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Analysis(models.Model):
    MODE_CHOICES = [("plagiarism", "Plagiat"), ("duplicate", "Doublon")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    document = models.ForeignKey(StudyDocument, null=True, blank=True, on_delete=models.SET_NULL)
    document_name = models.CharField(max_length=255)
    mode = models.CharField(max_length=20, choices=MODE_CHOICES)
    decision = models.CharField(max_length=100, blank=True)
    hybrid_score = models.FloatField(null=True, blank=True)
    semantic_score = models.FloatField(null=True, blank=True)
    tfidf_score = models.FloatField(null=True, blank=True)
    novelty_score = models.FloatField(null=True, blank=True)
    result_json = models.JSONField(default=dict)
    status = models.CharField(max_length=30, default="success")
    error_message = models.TextField(blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
