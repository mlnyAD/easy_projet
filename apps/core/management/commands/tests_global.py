from ._test_suite import SuiteTestCommand


class Command(SuiteTestCommand):
    help = (
        "Lance tous les tests du projet : framework, common et "
        "applications."
    )

    default_labels = ("framework", "common", "apps")
