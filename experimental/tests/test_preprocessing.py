from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from src.preprocessing import preprocess_image


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset" / "Formes"


class PreprocessingTests(unittest.TestCase):
    def test_polarity_threshold_hole_and_thin_detail(self):
        source = np.zeros((12, 15), dtype=np.uint8)
        source[4:9, 4:9] = 255
        source[5:8, 5:8] = 0
        source[4, 9:12] = 128
        source[4, 12] = 127
        source[2, 3] = 255
        expected = (source >= 128).astype(np.uint8) * 255
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "shape.png"
            for inverted in (False, True):
                with self.subTest(inverted=inverted):
                    Image.fromarray(255 - source if inverted else source).save(path)
                    result = preprocess_image(path, margin=2)
                    self.assertEqual(result.background_is_light, inverted)
                    self.assertEqual(result.bounds, (3, 2, 12, 9))
                    self.assertEqual(result.component_areas, (19, 1))
                    np.testing.assert_array_equal(result.binary, expected)
                    np.testing.assert_array_equal(
                        result.mask, np.pad(expected[2:9, 3:12], 2)
                    )

    def test_uniform_image_reports_missing_silhouette(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "blank.png"
            Image.new("L", (10, 10), color=255).save(path)
            with self.assertRaisesRegex(ValueError, "No silhouette"):
                preprocess_image(path)

    def test_every_dataset_image_preserves_thresholded_pixels(self):
        paths = sorted(DATASET.glob("*.jpg"))
        self.assertEqual(len(paths), 180)
        multiple_components = {}
        border_contacts = 0
        for path in paths:
            with self.subTest(image=path.name):
                result = preprocess_image(path)
                with Image.open(path) as original:
                    expected = np.where(np.asarray(original.convert("L")) >= 128, 255, 0)
                self.assertFalse(result.background_is_light)
                np.testing.assert_array_equal(result.binary, expected)
                left, top, right, bottom = result.bounds
                height, width = expected.shape
                border_contacts += int(left == 0 or top == 0 or right == width or bottom == height)
                self.assertEqual(result.mask.shape, (bottom - top + 16, right - left + 16))
                restored = np.zeros_like(expected)
                restored[top:bottom, left:right] = result.mask[8:-8, 8:-8]
                np.testing.assert_array_equal(restored, expected)
                self.assertEqual(np.count_nonzero(result.mask), np.count_nonzero(expected))
                self.assertTrue(np.isin(result.mask, [0, 255]).all())
                if len(result.component_areas) > 1:
                    multiple_components[path.name] = result.component_areas
        self.assertEqual(border_contacts, 48)
        self.assertEqual(multiple_components, {
            "bat-4.jpg": (92686, 20),
            "bat-18.jpg": (89171, 20),
            "bat-19.jpg": (89171, 20),
            "chopper-17.jpg": (14048, 1),
        })


if __name__ == "__main__":
    unittest.main()
