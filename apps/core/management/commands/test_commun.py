from ._test_suite import SuiteTestCommand


class Command(SuiteTestCommand):
    help = "Lance les tests communs (package common)."

    default_labels = ("common",)
