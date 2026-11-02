import unittest

from dotenv import load_dotenv

load_dotenv()

from app.services.lead_service import (
    LEAD_FIELD_LIMITS,
    validate_lead_data,
)


class LeadValidationTests(unittest.TestCase):

    def test_valid_text_is_trimmed(self):
        result = validate_lead_data({
            "name": "  Ana  ",
            "budget": " 3000 EUR ",
        })

        self.assertEqual(
            result,
            {
                "name": "Ana",
                "budget": "3000 EUR",
            }
        )

    def test_invalid_value_types_are_ignored(self):
        for value in (None, 3000, 3.5, True, [], {}):
            with self.subTest(value=value):
                self.assertEqual(
                    validate_lead_data({"budget": value}),
                    {}
                )

    def test_unknown_fields_are_ignored(self):
        result = validate_lead_data({
            "name": "Ana",
            "status": "qualified",
            "contact_id": 999,
        })

        self.assertEqual(result, {"name": "Ana"})

    def test_empty_text_is_ignored(self):
        self.assertEqual(
            validate_lead_data({"name": "   "}),
            {}
        )

    def test_length_boundary(self):
        limit = LEAD_FIELD_LIMITS["service"]

        self.assertEqual(
            validate_lead_data({"service": "a" * limit}),
            {"service": "a" * limit}
        )

        self.assertEqual(
            validate_lead_data({"service": "a" * (limit + 1)}),
            {}
        )

    def test_invalid_root_types_are_ignored(self):
        for value in (None, [], "text", 123):
            with self.subTest(value=value):
                self.assertEqual(
                    validate_lead_data(value),
                    {}
                )


if __name__ == "__main__":
    unittest.main()