import unittest

from portal import parse_login_form, validate_action


class PortalTests(unittest.TestCase):
    def test_extracts_hidden_values_and_validates_action(self):
        html = '<form action="/"><input type="hidden" name="magic" value="x"><input type="hidden" name="4Tredir" value="https://agnigarh.iitg.ac.in:1442/login?"></form>'
        action, fields = parse_login_form(html, "https://agnigarh.iitg.ac.in:1442/login?")
        self.assertEqual(action, "https://agnigarh.iitg.ac.in:1442/")
        self.assertEqual(fields["magic"], "x")

    def test_rejects_external_form_action(self):
        with self.assertRaises(ValueError):
            validate_action("https://agnigarh.iitg.ac.in:1442/login", "https://example.com/")

    def test_requires_tokens(self):
        with self.assertRaises(ValueError):
            parse_login_form('<form action="/"><input type="hidden" name="magic" value=""></form>',
                             "https://agnigarh.iitg.ac.in:1442/login")


if __name__ == "__main__":
    unittest.main()
