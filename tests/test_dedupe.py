"""Offline tests for duplicate removal."""
import unittest

from scout.logic.dedupe import dedupe


def job(job_id, company, location, description="Build web services for our clients"):
    return {
        "id": job_id, "title": "Software Engineer", "company": company,
        "location": location, "description": description,
    }


class DedupeTests(unittest.TestCase):
    def test_same_ad_in_two_cities_counts_once(self):
        jobs = [job("1", "Acme", "Austin"), job("2", "Acme", "Dallas")]
        self.assertEqual(len(dedupe(jobs)), 1)

    def test_company_spellings_are_merged(self):
        jobs = [job("1", "ATTAINX", "Austin", "Java role"), job("2", "Attainx Inc.", "Dallas", "Go role")]
        self.assertEqual({p["company"] for p in dedupe(jobs)}, {"ATTAINX"})


if __name__ == "__main__":
    unittest.main()