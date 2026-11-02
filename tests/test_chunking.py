import unittest

from app.rag.chunking import chunk_text


class ChunkingTests(unittest.TestCase):

    def test_empty_text(self):
        self.assertEqual(chunk_text(""), [])
        self.assertEqual(chunk_text(" \n\t "), [])

    def test_short_text_stays_in_one_chunk(self):
        self.assertEqual(
            chunk_text("  Short document.  "),
            ["Short document."]
        )

    def test_invalid_settings(self):
        cases = [
            (0, 0),
            (-1, 0),
            (100, -1),
            (100, 100),
            (100, 101),
        ]

        for chunk_size, overlap in cases:
            with self.subTest(
                chunk_size=chunk_size,
                overlap=overlap
            ):
                with self.assertRaises(ValueError):
                    chunk_text(
                        "Test content",
                        chunk_size=chunk_size,
                        overlap=overlap
                    )

    def test_paragraph_boundary(self):
        first = "First paragraph about chatbot services."
        second = "Second paragraph about support hours."

        chunks = chunk_text(
            first + "\n\n" + second,
            chunk_size=60,
            overlap=0
        )

        self.assertEqual(chunks, [first, second])

    def test_words_are_preserved_with_overlap(self):
        words = [f"word{index:03d}" for index in range(80)]

        chunks = chunk_text(
            " ".join(words),
            chunk_size=80,
            overlap=20
        )

        extracted_words = [
            word
            for chunk in chunks
            for word in chunk.split()
        ]

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 80 for chunk in chunks))
        self.assertEqual(set(extracted_words), set(words))
        self.assertEqual(chunks[0].split()[0], words[0])
        self.assertEqual(chunks[-1].split()[-1], words[-1])

    def test_long_unbroken_text(self):
        text = "x" * 250

        chunks = chunk_text(
            text,
            chunk_size=80,
            overlap=0
        )

        self.assertTrue(all(len(chunk) <= 80 for chunk in chunks))
        self.assertEqual("".join(chunks), text)


if __name__ == "__main__":
    unittest.main()