"""Offline tests for the Python calculations."""
import unittest

from scout.logic.confidence import salary_confidence
from scout.logic.demand import demand_stats, hiring_outlook
from scout.logic.salary import salary_stats
from scout.logic.skills import skill_stats


def pay(amount, predicted=False, company=""):
    return {
        "salary_min": amount, "salary_max": amount,
        "salary_is_predicted": predicted, "company": company,
    }


class LogicTests(unittest.TestCase):
    def test_hourly_and_annual_are_merged(self):
        stats = salary_stats([pay(50), pay(120_000)], "us")
        self.assertEqual(stats["median"], 112_000)

    def test_monthly_is_annualised(self):
        self.assertEqual(salary_stats([pay(50_000)], "in")["median"], 600_000)

    def test_no_real_salary(self):
        stats = salary_stats([pay(None), pay(900_000, predicted=True)], "in")
        self.assertEqual((stats["n"], stats["median"], stats["disclosed_pct"]), (0, None, 0))

    def test_one_employer_repeating_a_figure_counts_once(self):
        stats = salary_stats([pay(170_000, company="A")] * 10 + [pay(100_000, company="B")], "us")
        self.assertEqual((stats["n"], stats["median"]), (2, 135_000))

    def test_skill_variants_count_once(self):
        stats = skill_stats([["Postgres", "PostgreSQL"], ["JS"]])
        self.assertEqual(stats["top"][1], {"skill": "PostgreSQL", "count": 1, "pct": 50})

    def test_no_postings(self):
        self.assertEqual(hiring_outlook(demand_stats([]))["label"], "Hard to fill")

    def test_broadened_search_is_never_high(self):
        self.assertEqual(salary_confidence(40, 50, broadened=True), "Medium")


if __name__ == "__main__":
    unittest.main()