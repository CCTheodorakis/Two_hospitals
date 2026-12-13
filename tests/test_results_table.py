import sqlite3
import unittest
from pathlib import Path


class ResultsTableTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.con.row_factory = sqlite3.Row
        self.con.executescript("""
            CREATE TABLE condition_occurrence (
                person_id INTEGER,
                condition_concept_id INTEGER,
                condition_start_date TEXT,
                condition_type_concept_id INTEGER,
                condition_source_value TEXT
            );
            CREATE TABLE observation (
                person_id INTEGER,
                observation_concept_id INTEGER,
                observation_date TEXT,
                observation_type_concept_id INTEGER,
                observation_source_value TEXT
            );
            CREATE TABLE concept_ancestor (
                ancestor_concept_id INTEGER,
                descendant_concept_id INTEGER
            );
            INSERT INTO condition_occurrence VALUES (1, 201826, '2024-06-01', 1, 'diabetes');
            INSERT INTO concept_ancestor VALUES (201826, 201826);
        """)

    def tearDown(self):
        self.con.close()

    def test_missing_copd_concept_is_not_reported_as_zero(self):
        query = (Path(__file__).resolve().parents[1] / "analysis" / "results_table.sql")
        results = {
            row["condition_name"]: row
            for row in self.con.execute(query.read_text(encoding="utf-8"))
        }

        self.assertEqual(results["Type 2 diabetes"]["a_cases"], 1)
        self.assertEqual(results["Type 2 diabetes"]["result_status"], "measurable")
        self.assertIsNone(results["COPD"]["a_cases"])
        self.assertIsNone(results["COPD"]["pool_pct"])
        self.assertTrue(results["COPD"]["result_status"].startswith("not measurable"))

    def test_sensitivity_query_does_not_report_copd_as_zero(self):
        query = Path(__file__).resolve().parents[1] / "analysis" / "sensitivity.sql"
        results = list(self.con.execute(query.read_text(encoding="utf-8")))
        copd = [row for row in results if row["condition_name"] == "COPD"]

        self.assertEqual(len(copd), 4)
        for row in copd:
            self.assertTrue(row["result_status"].startswith("not measurable"))
            self.assertIsNone(row["pool_cases"])
            self.assertIsNone(row["pool_pct"])

    def test_window_decomposition_does_not_report_copd_as_zero(self):
        query = Path(__file__).resolve().parents[1] / "analysis" / "decompose.sql"
        first_query = query.read_text(encoding="utf-8").split(";")[0]
        results = {
            row["condition_name"]: row
            for row in self.con.execute(first_query)
            if row["win"] == "2024_2025"
        }

        self.assertTrue(results["COPD"]["result_status"].startswith("not measurable"))
        self.assertIsNone(results["COPD"]["n_cases"])
        self.assertIsNone(results["COPD"]["pct"])

    def test_mapping_comparison_holds_the_denominator_constant(self):
        self.con.executemany(
            "INSERT INTO condition_occurrence VALUES (?,?,?,?,?)",
            [
                (1000000000000001, 201826, "2024-06-01", 1, "type 2 diabetes mellitus"),
                (1000000000000002, 201826, "2024-06-01", 1, "t2dm, diet controlled"),
            ],
        )
        query = Path(__file__).resolve().parents[1] / "analysis" / "mapping_comparison.sql"
        result = self.con.execute(query.read_text(encoding="utf-8")).fetchone()

        self.assertEqual(result["exact_only_cases"], 2)
        self.assertEqual(result["exact_plus_broader_cases"], 3)
        self.assertEqual(result["pool_denom"], 3)
        self.assertEqual(result["additional_patients"], 1)


if __name__ == "__main__":
    unittest.main()
