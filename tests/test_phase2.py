from contextlib import redirect_stderr
from io import StringIO
import unittest
from main import arguments


class FittingSettingsTests(unittest.TestCase):
    def test_defaults_and_opt_out(self):
        args = arguments(["--doctor"])
        self.assertTrue(args.auto_shape and args.auto_fit and args.qa_crops)
        self.assertTrue(args.style_specific_fit and args.prefer_native_default_shape)
        self.assertEqual(args.shape_candidate_limit, 3)
        self.assertLess(args.min_scale, 1)
        self.assertGreater(args.shout_max_scale, args.normal_max_scale)
        args = arguments(
            ["--doctor", "--no-auto-shape", "--no-auto-fit", "--no-qa-crops"]
        )
        self.assertFalse(args.auto_shape or args.auto_fit or args.qa_crops)

    def test_reject_unbounded_search(self):
        for key, value in [
            ("--min-scale", "0"),
            ("--shout-max-scale", "nan"),
            ("--normal-max-scale", "99"),
            ("--shape-candidate-limit", "4"),
        ]:
            with (
                self.subTest(key=key),
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit),
            ):
                arguments(["--doctor", key, value])
