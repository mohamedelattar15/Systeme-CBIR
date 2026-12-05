from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from src.evaluation import query_metrics
from src.feature_extraction import HU_SCALE
from src.retrieval import ImageIndex, distances


class RetrievalTests(unittest.TestCase):
    def test_distances(self):
        query = np.array([1, 2])
        vectors = np.array([[4, 6], [1, 2], [1, -1]])
        np.testing.assert_array_equal(distances(query, vectors, "euclidean"), [5, 0, 3])
        np.testing.assert_array_equal(distances(query, vectors, "manhattan"), [7, 0, 3])
        with self.assertRaises(ValueError):
            distances(query, vectors, "unknown")

    def test_ranking_exclusion_tie_break_and_balanced_fusion(self):
        with TemporaryDirectory() as directory:
            dataset = Path(directory)
            archive = dataset / "index.npz"
            np.savez(
                archive, filenames=["query.jpg", "b.jpg", "a.jpg", "c.jpg"],
                A=[[0, 0, 0, 0], [1, 1, 1, 1], [1, 1, 1, 1], [0, 0, 0, 0]],
                B=[[0], [0], [0], [2]],
                shape_mean=np.zeros(4), shape_scale=np.ones(4),
                skeleton_mean=np.zeros(1), skeleton_scale=np.ones(1), hu_scale=HU_SCALE,
            )
            index = ImageIndex(archive, dataset)
            self.assertEqual([match.filename for match in index.search("query.jpg", "A")],
                             ["c.jpg", "a.jpg", "b.jpg"])
            for metric in ("euclidean", "manhattan"):
                results = index.search(dataset / "query.jpg", "C", metric, k=2)
                self.assertEqual([match.filename for match in results], ["a.jpg", "b.jpg"])
                self.assertEqual([match.distance for match in results], [.5, .5])
            self.assertEqual(index.search("query.jpg", "C", k=1, alpha=1)[0].filename, "c.jpg")

    def test_external_same_basename_is_scaled_and_remains_a_candidate(self):
        index = ImageIndex()
        name = "apple-1.jpg"
        with TemporaryDirectory() as directory:
            query = Path(directory) / name
            copyfile(index.dataset / name, query)
            shape, skeleton, excluded = index.query_vectors(query)
            self.assertIsNone(excluded)
            np.testing.assert_allclose(shape, index.shape[index.rows[name]], atol=1e-12)
            np.testing.assert_allclose(skeleton, index.skeleton[index.rows[name]], atol=1e-12)
            match = index.search(query, "C", k=1)[0]
            self.assertEqual(match.filename, name)
            self.assertAlmostEqual(match.distance, 0)


class EvaluationTests(unittest.TestCase):
    def test_query_metrics_include_relevant_images_beyond_cutoff_in_ap(self):
        precision, recall, f1, ap = query_metrics([True, False, True, False, True], 3, 3)
        self.assertAlmostEqual(precision, 2 / 3)
        self.assertAlmostEqual(recall, 2 / 3)
        self.assertAlmostEqual(f1, 2 / 3)
        self.assertAlmostEqual(ap, (1 + 2 / 3 + 3 / 5) / 3)

    def test_no_hits_in_top_k(self):
        self.assertEqual(query_metrics([False, True], 1, 1), (0, 0, 0, .5))

    def test_singletons_and_incomplete_rankings_are_rejected(self):
        with self.assertRaises(ValueError):
            query_metrics([False], 0, 1)
        with self.assertRaises(ValueError):
            query_metrics([True], 2, 1)
