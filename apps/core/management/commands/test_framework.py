from ._test_suite import SuiteTestCommand


class Command(SuiteTestCommand):
    help = "Lance les tests du framework."

    default_labels = ("framework",)
