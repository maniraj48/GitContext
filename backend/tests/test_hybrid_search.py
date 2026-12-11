import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.chunker import Chunk  # noqa: E402
from app.services.embeddings import HashingEmbedder  # noqa: E402
from app.services.hybrid_search import BM25, rrf_fuse  # noqa: E402


def make_chunk(path, symbol, text):
    return Chunk(text=text, path=path, symbol=symbol, chunk_type="function",
                 language="python", start_line=1, end_line=5, repo_id=1)


CHUNKS = [
    make_chunk("auth.py", "login", "def login(username, password): verify credentials"),
    make_chunk("billing.py", "charge_card", "def charge_card(amount): process payment"),
    make_chunk("auth.py", "logout", "def logout(session): clear session token"),
]


class TestHybridSearch(unittest.TestCase):
    def test_bm25_finds_exact_identifier(self):
        hits = BM25(CHUNKS).search("charge_card", limit=3)
        self.assertEqual(hits[0][0].symbol, "charge_card")

    def test_bm25_ranks_login_first(self):
        hits = BM25(CHUNKS).search("where is login handled", limit=3)
        self.assertEqual(hits[0][0].symbol, "login")

    def test_rrf_rewards_chunks_in_both_rankings(self):
        ranking_a = [(CHUNKS[0], 0.9), (CHUNKS[1], 0.5)]
        ranking_b = [(CHUNKS[0], 3.0), (CHUNKS[2], 1.0)]
        fused = rrf_fuse([ranking_a, ranking_b])
        self.assertEqual(fused[0].chunk.symbol, "login")

    def test_hashing_embedder_is_normalized_and_deterministic(self):
        embedder = HashingEmbedder(dim=64)
        v1 = embedder.embed(["login handler"])[0]
        v2 = embedder.embed(["login handler"])[0]
        self.assertEqual(v1, v2)
        self.assertAlmostEqual(sum(x * x for x in v1), 1.0, places=5)


if __name__ == "__main__":
    unittest.main()
