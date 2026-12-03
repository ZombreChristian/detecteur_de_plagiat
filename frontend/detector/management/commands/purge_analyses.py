from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from detector.models import Analysis


class Command(BaseCommand):
    help = (
        "Supprime les N vérifications (analyses) les plus anciennes. "
        "Sans --confirm, affiche seulement ce qui serait supprimé."
    )

    def add_arguments(self, parser):
        parser.add_argument("count", type=int, help="Nombre d'analyses les plus anciennes à supprimer.")
        parser.add_argument("--user", help="Limiter à un utilisateur (nom de connexion).")
        parser.add_argument("--confirm", action="store_true", help="Effectuer réellement la suppression.")

    def handle(self, *args, **options):
        count = options["count"]
        if count <= 0:
            raise CommandError("Le nombre doit être supérieur à 0.")

        analyses = Analysis.objects.all()
        if options["user"]:
            user = get_user_model().objects.filter(username=options["user"]).first()
            if user is None:
                raise CommandError(f"Utilisateur introuvable : {options['user']}")
            analyses = analyses.filter(user=user)

        total = analyses.count()
        oldest = list(analyses.order_by("created_at", "id").values_list("id", "created_at", "document_name")[:count])
        if not oldest:
            self.stdout.write("Aucune analyse à supprimer.")
            return

        first, last = oldest[0], oldest[-1]
        self.stdout.write(
            f"{total} analyse(s) au total. {len(oldest)} seront supprimées "
            f"(du {first[1]:%d/%m/%Y %H:%M} au {last[1]:%d/%m/%Y %H:%M}), "
            f"{total - len(oldest)} seront conservées."
        )

        if not options["confirm"]:
            self.stdout.write(self.style.WARNING(
                "Simulation uniquement : rien n'a été supprimé. Relancez avec --confirm pour supprimer."
            ))
            return

        deleted, _ = Analysis.objects.filter(id__in=[row[0] for row in oldest]).delete()
        self.stdout.write(self.style.SUCCESS(
            f"{deleted} analyse(s) supprimée(s). {Analysis.objects.filter(id__in=analyses.values('id')).count()} conservée(s)."
        ))
