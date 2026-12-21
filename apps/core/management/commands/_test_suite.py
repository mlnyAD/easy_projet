from __future__ import annotations

from django.core.management.commands.test import (
    Command as DjangoTestCommand,
)


class SuiteTestCommand(DjangoTestCommand):
    """
    Lance une partie fixe des tests du projet.

    Accepte les mêmes options que ``manage.py test`` (--failfast,
    --keepdb, --parallel, -v…). Des libellés passés en argument
    remplacent la sélection par défaut.
    """

    default_labels: tuple[str, ...] = ()

    def handle(self, *test_labels, **options):
        return super().handle(
            *(test_labels or self.default_labels),
            **options,
        )
