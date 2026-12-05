from math import pi, sqrt
import unittest

import numpy as np

from src import shape_descriptors as shape
from src import skeleton_descriptors as medial
from src.feature_extraction import extract_features, standardize, transform_hu


class ShapeTests(unittest.TestCase):
    def test_area_with_hole_and_padding(self):
        mask = np.ones((3, 3), dtype=bool)
        mask[1, 1] = False
        self.assertAlmostEqual(shape.normalized_area(np.pad(mask, 7)), 8 / 9)

    def test_perimeter_includes_holes(self):
        mask = np.ones((3, 3), dtype=bool)
        mask[1, 1] = False
        self.assertEqual(shape.perimeter(mask), 16)
        self.assertAlmostEqual(shape.normalized_perimeter(mask), 16 / sqrt(8))

    def test_square_circularity(self):
        self.assertAlmostEqual(shape.circularity(np.ones((5, 5))), pi / 4)

    def test_hu_values_and_invariance(self):
        square_hu = shape.hu_moments(np.ones((3, 3)))
        np.testing.assert_allclose(square_hu, [4 / 27, 0, 0, 0, 0, 0, 0], atol=1e-15)
        mask = np.array([[1, 1, 1, 0], [1, 1, 0, 0], [1, 0, 0, 0]])
        np.testing.assert_allclose(
            shape.hu_moments(np.pad(np.rot90(mask), ((3, 1), (2, 4)))),
            shape.hu_moments(mask), atol=1e-14,
        )


class SkeletonTests(unittest.TestCase):
    def test_diagonal_length_and_endpoints(self):
        graph = medial.build_graph(np.eye(4, dtype=bool))
        self.assertAlmostEqual(medial.total_length(graph), 3 * sqrt(2))
        self.assertEqual(medial.endpoint_count(graph), 2)
        self.assertEqual(medial.junction_count(graph), 0)
        self.assertAlmostEqual(medial.mean_branch_length(graph), 3 * sqrt(2))

    def test_adjacent_junction_pixels_count_as_one(self):
        mask = np.array([[0, 1, 0, 0], [1, 1, 1, 1], [0, 0, 1, 0]])
        graph = medial.build_graph(mask)
        self.assertEqual(len(graph.junctions), 2)
        self.assertEqual(medial.junction_count(graph), 1)
        self.assertEqual(medial.endpoint_count(graph), 4)
        self.assertEqual(medial.total_length(graph), 5)
        self.assertEqual(medial.mean_branch_length(graph), 1)

    def test_closed_cycle(self):
        mask = np.ones((3, 3), dtype=bool)
        mask[1, 1] = False
        graph = medial.build_graph(mask)
        self.assertEqual(medial.endpoint_count(graph), 0)
        self.assertEqual(medial.junction_count(graph), 0)
        self.assertEqual(medial.mean_branch_length(graph), 8)

    def test_isolated_pixel_has_no_branch(self):
        graph = medial.build_graph(medial.skeletonize(np.ones((1, 1))))
        self.assertEqual(len(graph.neighbors), 1)
        self.assertEqual(medial.total_length(graph), 0)
        self.assertEqual(medial.mean_branch_length(graph), 0)


class FeatureTests(unittest.TestCase):
    def test_empty_and_nonfinite_masks(self):
        empty = np.zeros((5, 5))
        for descriptor in (shape.normalized_area, shape.normalized_perimeter, shape.circularity):
            self.assertEqual(descriptor(empty), 0)
        np.testing.assert_array_equal(shape.hu_moments(empty), np.zeros(7))
        shape_values, skeleton_values = extract_features(empty)
        np.testing.assert_array_equal(shape_values, np.zeros(10))
        np.testing.assert_array_equal(skeleton_values, np.zeros(4))
        for value in (np.nan, np.inf):
            with self.assertRaises(ValueError):
                extract_features(np.array([[value]]))

    def test_hu_transform_and_constant_column(self):
        raw = np.array([[1., 2., 3., 0., 1e-16, -1e-16]])
        mapped = transform_hu(raw)
        np.testing.assert_allclose(mapped[0, 3:], [0, np.log10(2), -np.log10(2)])
        np.testing.assert_array_equal(raw[0, :3], mapped[0, :3])
        standardized, center, scale = standardize(np.array([[2., 1.], [2., 5.]]))
        np.testing.assert_array_equal(center, [2, 3])
        np.testing.assert_array_equal(scale, [1, 2])
        np.testing.assert_array_equal(standardized, [[0, -1], [0, 1]])
