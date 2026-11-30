"""Tests for subtechnique placement in admin/autoimplement_trwm.py."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'admin'))
import autoimplement_trwm as mod


def issue_body(parent="_No response_", export_parent=""):
    export = {"techniques": {"DFT-temp-0001": {"name": "T", "parent_technique": export_parent}},
              "weaknesses": {}, "mitigations": {}}
    return (
        "### Submission type\n\nNew technique\n\n"
        "### Objective\n\nExtract data from specific formats\n\n"
        f"### Parent technique (optional)\n\n{parent}\n\n"
        "### TRWM Helper JSON export\n\n```json\n"
        f"{json.dumps(export, indent=2)}\n```\n\n"
        "### Additional notes\n\n_No response_\n"
    )


class TestParseParentTechnique(unittest.TestCase):

    def test_form_field(self):
        self.assertEqual(mod.parse_parent_technique_from_issue(issue_body("DFT-1205")),
                         ("DFT-1205", None))

    def test_no_parent(self):
        self.assertEqual(mod.parse_parent_technique_from_issue(issue_body()), (None, None))

    def test_export_fallback(self):
        body = issue_body(export_parent="DFT-1049")
        self.assertEqual(mod.parse_parent_technique_from_issue(body), ("DFT-1049", None))

    def test_export_temp_id_ignored(self):
        body = issue_body(export_parent="DFT-temp-0003")
        self.assertEqual(mod.parse_parent_technique_from_issue(body), (None, None))

    def test_invalid_form_value(self):
        parent, warning = mod.parse_parent_technique_from_issue(issue_body("the decode one"))
        self.assertIsNone(parent)
        self.assertIn("not a valid technique ID", warning)


def revision_thread(original_parent, revised_parent, comment_id=55):
    """An original issue body plus the revision comment and preview that names it."""
    export = {
        "techniques": {"DFT-temp-0001": {"name": "T", "parent_technique": revised_parent}},
        "weaknesses": {},
        "mitigations": {},
    }
    comment = {
        "id": comment_id,
        "body": (
            "### TRWM revision\n\n```json\n"
            f"{json.dumps(export, indent=2)}\n```\n"
        ),
    }
    preview = (
        "<!-- TRWM_PREVIEW -->\n"
        f"<!-- TRWM_SOURCE: comment {comment_id} revision 2 -->\n"
        "Your TRWM submission has been assigned IDs. "
        "Here are the updated JSON blocks:\n"
    )
    return issue_body(export_parent=original_parent), [comment], preview


class TestRevisedParentTechnique(unittest.TestCase):

    def test_revision_parent_overrides_original_export(self):
        body, comments, preview = revision_thread("DFT-1049", "DFT-1071")
        self.assertEqual(
            mod.parse_parent_technique_from_issue(body, comments, preview),
            ("DFT-1071", None))

    def test_form_field_beats_revision(self):
        body, comments, preview = revision_thread("DFT-1049", "DFT-1071")
        body = body.replace(
            "### Parent technique (optional)\n\n_No response_\n",
            "### Parent technique (optional)\n\nDFT-1205\n",
            1,
        )
        self.assertEqual(
            mod.parse_parent_technique_from_issue(body, comments, preview),
            ("DFT-1205", None))

    def test_revision_clears_parent(self):
        body, comments, preview = revision_thread("DFT-1049", "")
        self.assertEqual(
            mod.parse_parent_technique_from_issue(body, comments, preview),
            (None, None))

    def test_revision_temp_id_does_not_fall_back_to_original(self):
        body, comments, preview = revision_thread("DFT-1049", "DFT-temp-0003")
        self.assertEqual(
            mod.parse_parent_technique_from_issue(body, comments, preview),
            (None, None))

    def test_no_source_marker_uses_original_export(self):
        body, comments, _preview = revision_thread("DFT-1049", "DFT-1071")
        preview = "<!-- TRWM_PREVIEW -->\nThanks for your TRWM submission!\n"
        self.assertEqual(
            mod.parse_parent_technique_from_issue(body, comments, preview),
            ("DFT-1049", None))

    def test_missing_source_comment_warns_and_uses_original(self):
        body, comments, preview = revision_thread("DFT-1049", "DFT-1071", comment_id=55)
        preview = preview.replace("comment 55", "comment 99")
        parent, warning = mod.parse_parent_technique_from_issue(body, comments, preview)
        self.assertEqual(parent, "DFT-1049")
        self.assertIn("comment 99", warning)

    def test_invalid_form_value_ignores_revision(self):
        body, comments, preview = revision_thread("DFT-1049", "DFT-1071")
        body = body.replace(
            "### Parent technique (optional)\n\n_No response_\n",
            "### Parent technique (optional)\n\nthe decode one\n",
            1,
        )
        parent, warning = mod.parse_parent_technique_from_issue(body, comments, preview)
        self.assertIsNone(parent)
        self.assertIn("not a valid technique ID", warning)


class TestUpdateParentSubtechniques(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        os.makedirs(os.path.join(self.root, "data", "techniques"))
        self.parent = os.path.join(self.root, "data", "techniques", "DFT-1205.json")
        with open(self.parent, "w") as f:
            json.dump({"id": "DFT-1205", "subtechniques": []}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def test_adds_subtechnique(self):
        path, warning = mod.update_parent_subtechniques(self.root, "DFT-1205", "DFT-1206")
        self.assertEqual(path, self.parent)
        self.assertIsNone(warning)
        with open(self.parent) as f:
            self.assertEqual(json.load(f)["subtechniques"], ["DFT-1206"])

    def test_already_present(self):
        mod.update_parent_subtechniques(self.root, "DFT-1205", "DFT-1206")
        self.assertEqual(mod.update_parent_subtechniques(self.root, "DFT-1205", "DFT-1206"),
                         (None, None))

    def test_missing_parent(self):
        path, warning = mod.update_parent_subtechniques(self.root, "DFT-9999", "DFT-1206")
        self.assertIsNone(path)
        self.assertIn("not found", warning)


if __name__ == "__main__":
    unittest.main()
