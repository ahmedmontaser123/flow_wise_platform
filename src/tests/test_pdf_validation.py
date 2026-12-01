import os
import tempfile
import unittest

import fitz


class PdfValidationTests(unittest.TestCase):
    def test_valid_pdf_has_page(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temp:
            path = temp.name
        try:
            document = fitz.open()
            document.new_page()
            document.save(path)
            document.close()

            reopened = fitz.open(path)
            self.assertEqual(reopened.page_count, 1)
            reopened.close()
        finally:
            os.unlink(path)

    def test_empty_file_is_rejected_as_unreadable(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temp:
            temp.write(b"")
            path = temp.name
        try:
            with self.assertRaises(Exception):
                fitz.open(path)
        finally:
            os.unlink(path)

    def test_renamed_text_file_is_rejected_as_unreadable(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temp:
            temp.write(b"not a pdf")
            path = temp.name
        try:
            with self.assertRaises(Exception):
                fitz.open(path)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
