"""Regression checks for resetting scroll only when users change views."""

import unittest
from unittest.mock import patch

from frontend.layout import reset_scroll_for_view_change


class PageScrollResetTests(unittest.TestCase):
    def test_view_change_resets_scroll_once(self):
        state = {}
        with (
            patch("frontend.layout.st.session_state", state),
            patch("frontend.layout.st.html") as render_html,
        ):
            self.assertTrue(reset_scroll_for_view_change("candidate:Dashboard"))
            render_html.assert_called_once()
            self.assertEqual(state["_scamlens_current_view"], "candidate:Dashboard")

            self.assertFalse(reset_scroll_for_view_change("candidate:Dashboard"))
            render_html.assert_called_once()

            self.assertTrue(reset_scroll_for_view_change("candidate:Analyze Job"))
            self.assertEqual(render_html.call_count, 2)
            self.assertIn("window.scrollTo(0, 0)", render_html.call_args.args[0])
            self.assertIn('document.getElementById("stMain")', render_html.call_args.args[0])
            self.assertIn("new MutationObserver(reset)", render_html.call_args.args[0])
            self.assertIn("observer.observe(main, { childList: true, subtree: true })", render_html.call_args.args[0])
            self.assertIn("window.parent.document.getElementById(\"stMain\")", render_html.call_args.args[0])
            self.assertIn("setInterval(reset, 40)", render_html.call_args.args[0])
            self.assertIn("setTimeout(reset, 240)", render_html.call_args.args[0])
            self.assertIn("clearInterval(interval)", render_html.call_args.args[0])
            self.assertIn('"candidate:Analyze Job"', render_html.call_args.args[0])
            self.assertNotEqual(render_html.call_args_list[0].args[0], render_html.call_args_list[1].args[0])
            self.assertTrue(render_html.call_args.kwargs["unsafe_allow_javascript"])


if __name__ == "__main__":
    unittest.main()
