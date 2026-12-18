import unittest

from app.retrieval.keyword import KeywordIndex, tokenize


def make_chunk(chunk_id, heading_path, content):
    return {"chunk_id": chunk_id, "heading_path": heading_path, "content": content,
            "source": "notes.md"}


CHUNKS = [
    make_chunk("a", ["Hobbies", "Music"], "I practise the guitar every evening."),
    make_chunk("b", ["Work", "Goals"], "I want to become a team lead within two years."),
    make_chunk("c", ["Health"], "I run three times a week and sleep early."),
    make_chunk("d", ["Food"], "I cook pasta on Sunday."),
]


class TokenizeTests(unittest.TestCase):
    def test_lowercase_and_stop_words(self):
        self.assertEqual(tokenize("The Guitar, and the DRUMS!"), ["guitar", "drums"])

    def test_empty_text(self):
        self.assertEqual(tokenize(""), [])


class KeywordSearchTests(unittest.TestCase):
    def setUp(self):
        self.index = KeywordIndex(CHUNKS)

    def test_finds_matching_chunk(self):
        results = self.index.search(["guitar"])
        self.assertEqual([r.chunk["chunk_id"] for r in results], ["a"])
        self.assertEqual(results[0].rank, 1)
        self.assertGreater(results[0].score, 0)

    def test_heading_path_is_indexed(self):
        results = self.index.search(["hobbies"])
        self.assertEqual([r.chunk["chunk_id"] for r in results], ["a"])

    def test_synonym_queries_find_the_chunk(self):
        self.assertEqual(self.index.search(["career plans"]), [])
        results = self.index.search(["career plans", "goals", "lead"])
        self.assertEqual(results[0].chunk["chunk_id"], "b")

    def test_no_matching_words_returns_nothing(self):
        self.assertEqual(self.index.search(["quantum physics"]), [])

    def test_common_word_alone_is_not_enough(self):
        chunks = CHUNKS + [make_chunk("e", ["Team"], "I joined a reading group last year.")]
        index = KeywordIndex(chunks)
        # "blood" appears nowhere, so matching only "group" must not count
        self.assertEqual(index.search(["blood group", "blood type"]), [])

    def test_half_of_two_rare_words_is_not_enough(self):
        chunks = [make_chunk("x", ["Dataset"], "Photos of a damaged car."),
                  make_chunk("y", ["Design"], "High color contrast for readability."),
                  make_chunk("z", ["Food"], "I cook pasta.")]
        index = KeywordIndex(chunks)
        self.assertEqual(index.search(["car color", "car colour"]), [])

    def test_single_plain_query_stays_lenient(self):
        results = self.index.search(["guitar lessons"])
        self.assertEqual([r.chunk["chunk_id"] for r in results], ["a"])

    def test_several_queries_need_the_important_words(self):
        # a one-word query covers itself fully, so synonyms still find the chunk
        results = self.index.search(["guitar lessons", "guitar"])
        self.assertEqual([r.chunk["chunk_id"] for r in results], ["a"])
        self.assertEqual(self.index.search(["violin lessons", "piano lessons"]), [])

    def test_only_stop_words_returns_nothing(self):
        self.assertEqual(self.index.search(["what is the"]), [])

    def test_never_returns_non_matching_chunks(self):
        results = self.index.search(["pasta", "running"], top_k=10)
        self.assertEqual({r.chunk["chunk_id"] for r in results}, {"d"})

    def test_agreement_between_queries_ranks_higher(self):
        chunks = [
            make_chunk("x", [], "alpha beta"),
            make_chunk("y", [], "alpha"),
            make_chunk("z", [], "gamma delta"),
        ]
        results = KeywordIndex(chunks).search(["alpha", "beta"])
        self.assertEqual([r.chunk["chunk_id"] for r in results], ["x", "y"])

    def test_deterministic_order_with_ties(self):
        chunks = [make_chunk(str(i), [], "same words here") for i in range(4)]
        first = KeywordIndex(chunks).search(["words"])
        second = KeywordIndex(chunks).search(["words"])
        self.assertEqual([r.chunk["chunk_id"] for r in first], ["0", "1", "2", "3"])
        self.assertEqual([r.chunk["chunk_id"] for r in first],
                         [r.chunk["chunk_id"] for r in second])
        self.assertEqual([r.rank for r in first], [1, 2, 3, 4])

    def test_top_k_limits_results(self):
        results = self.index.search(["i"], top_k=1)
        self.assertEqual(results, [])
        results = self.index.search(["week", "sunday"], top_k=1)
        self.assertEqual(len(results), 1)

    def test_invalid_top_k(self):
        with self.assertRaises(ValueError):
            self.index.search(["guitar"], top_k=0)

    def test_empty_index(self):
        self.assertEqual(KeywordIndex([]).search(["anything"]), [])


if __name__ == "__main__":
    unittest.main()
