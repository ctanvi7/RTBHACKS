"""Regression test generated in Shelled Omni; fixture import adapted to ElfWorks."""
import copy
import unittest

from backend.intelligence import analyze
from tests.test_intelligence import BRIEF, PLAN


def reverse_dicts(value):
    """Recursively reverse insertion order of every dictionary."""
    if isinstance(value, dict):
        return {
            key: reverse_dicts(value[key])
            for key in reversed(list(value))
        }
    if isinstance(value, list):
        return [reverse_dicts(item) for item in value]
    return value


class TestReportHashing(unittest.TestCase):
    def test_hashes_are_order_independent_but_content_sensitive(self):
        original = analyze(BRIEF, PLAN)

        reordered = analyze(
            reverse_dicts(copy.deepcopy(BRIEF)),
            reverse_dicts(copy.deepcopy(PLAN)),
        )

        self.assertEqual(original["input_digest"], reordered["input_digest"])
        self.assertEqual(original["report_digest"], reordered["report_digest"])

        changed_plan = copy.deepcopy(PLAN)
        changed_plan["tasks"][0]["objective"] += " (changed)"

        changed = analyze(BRIEF, changed_plan)

        self.assertNotEqual(original["input_digest"], changed["input_digest"])
        self.assertNotEqual(original["report_digest"], changed["report_digest"])
        self.assertEqual(original["findings"], changed["findings"])
