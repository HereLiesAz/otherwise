import unittest

from _common import *  # noqa: F401,F403
from otherwise import parse_concept_rows


def fail(text):
    with unittest.TestCase().assertRaises(ValueError) as cm:
        parse_concept_rows(text)
    return str(cm.exception)


class ConceptRowsTest(unittest.TestCase):
    def test_skips_comments_and_blank_lines_and_keeps_rows(self):
        rows = parse_concept_rows("# header\n\nt\tPROBLEM_TENSION\tsoftware\tqueue\nqueue\tMECHANISM_BRIDGE\t\t\n")
        self.assertEqual(["t\tPROBLEM_TENSION\tsoftware\tqueue", "queue\tMECHANISM_BRIDGE\t\t"], rows)

    def test_errors_name_the_line_and_the_problem(self):
        self.assertIn("line 1", fail("a\tPROBLEM_TENSION\tx"))
        self.assertIn("role must be one of", fail("a\tNOPE\tx\t"))
        self.assertIn('duplicate id "a"', fail("a\tDOMAIN_VEHICLE\tx\t\na\tDOMAIN_VEHICLE\ty\t"))
        self.assertIn('bridge "queue" has no MECHANISM_BRIDGE row', fail("a\tDOMAIN_VEHICLE\tx\tqueue"))

    def test_roles_not_used_by_row_files_are_rejected(self):
        self.assertIn("role must be one of", fail("a\tCONCEPT\tx\t"))


if __name__ == "__main__":
    unittest.main()
