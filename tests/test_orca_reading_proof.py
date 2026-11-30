"""Proof parser counterchecks; these are not screenreader execution evidence."""
import unittest
from orca_reading_proof import completed_document_proof


def context(text, begin, end, current=None, title='Article'):
    return ("SAY ALL PROGRESS CALLBACK: Completed SAY ALL: [document text: '"
            + title + "' (0x123)]  '" + text + "' ("
            + f'{begin}-{end}, current: {end if current is None else current})\n')


class ReadingProofTests(unittest.TestCase):
    def test_full_ranges_and_logger_indentation(self):
        text = "Title\n\nBody θ🙂\n"
        log = context('Title\n                  \n', 0, 7) + context('Body θ🙂\n', 7, len(text))
        proof = completed_document_proof(log, text, 'Article')
        self.assertTrue(proof['complete'])
        self.assertEqual(proof['missing_characters'], 0)

    def test_final_offset_does_not_prove_middle(self):
        proof = completed_document_proof(context('end', 11, 14), 'begin gap! end', 'Article')
        self.assertFalse(proof['complete'])
        self.assertGreater(proof['missing_characters'], 0)

    def test_wrong_text_wrong_document_and_unfinished_synthesis(self):
        for log in (context('XYZ', 0, 3), context('abc', 0, 3, title='Other'),
                    context('abc', 0, 3, current=2), context('abc', 0, 4)):
            with self.subTest(log=log):
                self.assertFalse(completed_document_proof(log, 'abc', 'Article')['complete'])

    def test_duplicates_do_not_fill_gap(self):
        log = context('abc', 0, 3) * 2
        proof = completed_document_proof(log, 'abc def', 'Article')
        self.assertFalse(proof['complete'])
        self.assertEqual(proof['completed_characters'], 3)

    def test_whitespace_before_punctuation_is_normalized_only(self):
        native = 'Text . Next : θ ; done !'
        proof = completed_document_proof(context('Text. Next: θ; done!', 0, len(native)), native, 'Article')
        self.assertTrue(proof['complete'])
        for native, spoken in [('ab cd.', 'abcd.'), ('Text.', 'Text'), ('a,b', 'ab')]:
            with self.subTest(native=native, spoken=spoken):
                self.assertFalse(completed_document_proof(context(spoken, 0, len(native)), native, 'Article')['complete'])


if __name__ == '__main__':
    unittest.main()
