import unittest
from query_secondary import query


class SecondaryQueryTests(unittest.TestCase):
    def test_field_budget_and_evidence(self):
        rows = [
            {"term": "wave", "field_rates": "science:physics=0.2|creative:music=0.1",
             "qualifying_domain_df_over_size": "physics:2/10|music:2/20"},
            {"term": "pulse", "field_rates": "science:physics=0.3",
             "qualifying_domain_df_over_size": "physics:3/10"},
        ]
        result = query(rows, ["WAVE", "pulse"], 1)
        self.assertEqual(result["science:physics"][0]["term"], "pulse")
        self.assertEqual(result["creative:music"][0]["domain_evidence"], "physics:2/10|music:2/20")
        self.assertEqual(len(result["science:physics"]), 1)
        self.assertEqual(query(rows, ["missing"]), {})


if __name__ == "__main__":
    unittest.main()
