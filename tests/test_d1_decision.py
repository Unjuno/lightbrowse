import unittest

from lightbrowse.d1_verifiers import D1AudioFieldVerifier, D1GoalVerifier
from lightbrowse.d1_decision import D1AudioFieldVerifier as LegacyD1AudioFieldVerifier
from lightbrowse.d1_decision import D1GoalVerifier as LegacyD1GoalVerifier


class D1DecisionTests(unittest.TestCase):
    def test_legacy_verifier_imports_resolve_to_separate_module(self):
        self.assertIs(LegacyD1AudioFieldVerifier, D1AudioFieldVerifier)
        self.assertIs(LegacyD1GoalVerifier, D1GoalVerifier)
        self.assertEqual(D1GoalVerifier.__module__, "lightbrowse.d1_verifiers")
