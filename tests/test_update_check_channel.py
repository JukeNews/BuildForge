"""Synthetic release comparison only: no network, browser or install."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

import update_check as updater


class UpdateChannelTests(unittest.TestCase):
    def test_shipped_rc_can_review_same_version_stable(self):
        self.assertEqual(updater.VERSION, "0.7.0")
        self.assertEqual(updater.SOURCE_PRERELEASE, "rc.1")
        self.assertTrue(updater.newer_stable("v0.7.0"))
        self.assertTrue(updater.newer_stable("v0.7.1"))
        self.assertFalse(updater.newer_stable("v0.6.99"))
        self.assertFalse(updater.newer_stable("v0.8.0-rc.1"))
        self.assertFalse(updater.newer_stable(None))

    def test_stable_build_does_not_offer_equal_or_older(self):
        with patch.object(updater, "SOURCE_PRERELEASE", ""):
            self.assertFalse(updater.newer_stable("v0.7.0"))
            self.assertFalse(updater.newer_stable("v0.6.9"))
            self.assertTrue(updater.newer_stable("v0.7.1"))

    def test_latest_stable_only(self):
        releases = [
            {"tag_name": "v0.8.0", "draft": True, "prerelease": False},
            {"tag_name": "v0.9.0-rc.1", "draft": False, "prerelease": True},
            {"tag_name": "v0.7.0", "draft": False, "prerelease": False},
            {"tag_name": "v0.6.99", "draft": False, "prerelease": False},
        ]
        self.assertEqual(updater.release_tag(releases), "v0.7.0")

    def test_check_only_does_not_open_browser(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, limit):
                return json.dumps([{"tag_name": "v0.7.0", "draft": False,
                                    "prerelease": False}]).encode()

        with patch.object(updater.urllib.request, "urlopen", return_value=Response()), \
                patch.object(updater.webbrowser, "open") as browse, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            updater.update_package(True)
        browse.assert_not_called()
        self.assertIn("v0.7.0 available", output.getvalue())


if __name__ == "__main__":
    unittest.main()
