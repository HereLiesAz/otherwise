import unittest

from _common import *  # noqa: F401,F403
from otherwise import ConceptNode, PromptContext, StructuralGap, SynthesisMode as M, synthesis_prompt

DEFINITIONS = "threshold\tA state change that happens only once a level is crossed.\nbuffering\tA reserve that absorbs variation."
LEXICON = "# header\nthreshold\ts\tlimen|threshold|doorway\tc\toverleap|exceed\nbuffering\ts\tbuffer|reservoir\t\t"
NORMS = "threshold\t3.9\nlimen\t1.2\ndoorway\t3.1\nexceed\t4.2\noverleap\t1.0"
IDIOMS = ("# header\nbuy time\tto delay; stall\tthreshold:0.55|buffering:0.50\nweak one\t\tthreshold:0.30\n"
          "run out\tto exhaust\tbuffering:0.45\nno meaning\t\tthreshold:0.41")
GAP = StructuralGap(ConceptNode("a"), ConceptNode("b"), 1.0, 0.0, ["threshold", "buffering"], None, True)


class PromptContextTest(unittest.TestCase):
    def test_without_context_the_prompt_is_unchanged(self):
        plain = synthesis_prompt(GAP, M.PROBLEM_SOLVING)
        self.assertEqual(plain, synthesis_prompt(GAP, M.PROBLEM_SOLVING, "chiasmus", None))
        self.assertEqual(plain, synthesis_prompt(GAP, M.PROBLEM_SOLVING, "chiasmus", PromptContext()))
        self.assertTrue(plain.endswith("Shared mechanisms: threshold; buffering"))

    def test_meanings_lead_the_context(self):
        text = synthesis_prompt(GAP, M.PROBLEM_SOLVING, context=PromptContext(DEFINITIONS, LEXICON, NORMS))
        self.assertIn("Mechanism meanings:\n- threshold: A state change", text)
        self.assertIn("- buffering: A reserve", text)

    def test_text_modes_add_lexical_material_most_familiar_first(self):
        text = synthesis_prompt(GAP, M.CREATIVE_WRITING, context=PromptContext(DEFINITIONS, LEXICON, NORMS))
        self.assertIn("- threshold: threshold, doorway, limen; verbs: exceed, overleap", text)
        self.assertIn("- buffering: buffer, reservoir", text)

    def test_without_norms_words_keep_their_original_order(self):
        text = PromptContext("", LEXICON, "").blocks(["threshold"], M.PROBLEM_SOLVING)
        self.assertIn("- threshold: limen, threshold, doorway; verbs: overleap, exceed", text)

    def test_blocks_describe_at_most_four_mechanisms(self):
        many = [f"m{i}" for i in range(1, 7)]
        out = PromptContext("\n".join(f"{m}\tmeaning {m}" for m in many)).blocks(many, M.PROBLEM_SOLVING)
        self.assertIn("m4", out)
        self.assertNotIn("m5", out)
        self.assertEqual("", PromptContext(DEFINITIONS).blocks(["unknown"], M.PROBLEM_SOLVING))

    def test_idioms_reach_only_the_writing_modes_above_the_cosine_cutoff_best_first(self):
        ctx = PromptContext(idioms=IDIOMS)
        creative = ctx.blocks(["threshold", "buffering"], M.CREATIVE_WRITING)
        self.assertIn('- threshold: "buy time" (to delay); "no meaning"', creative)
        self.assertIn('- buffering: "buy time" (to delay); "run out" (to exhaust)', creative)
        self.assertNotIn("weak one", creative)
        self.assertIn("cosine >= 0.4", creative)
        self.assertIn("Idioms", ctx.blocks(["threshold"], M.RHETORICAL_REFRAME))
        self.assertEqual("", ctx.blocks(["threshold"], M.PROBLEM_SOLVING))

    def test_cutoff_is_configurable_and_missing_idioms_add_nothing(self):
        self.assertNotIn("no meaning", PromptContext(idioms=IDIOMS, idiom_min_cosine=0.5).blocks(["threshold"], M.CREATIVE_WRITING))
        self.assertEqual("", PromptContext().blocks(["threshold"], M.CREATIVE_WRITING))


if __name__ == "__main__":
    unittest.main()
