"""Screen capture and OCR analysis"""

import numpy as np
import pytesseract
from PIL import ImageGrab


class ScreenAnalyzer:
    def __init__(self):
        pass

    def capture_screenshot(self):
        return ImageGrab.grab()

    def capture_region(self, x, y, width, height):
        bbox = (x, y, x + width, y + height)
        return ImageGrab.grab(bbox)

    def extract_text(self, image):
        try:
            return pytesseract.image_to_string(image)
        except Exception:
            return ""

    def find_elements(self, image):
        try:
            data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
            elements = []
            n_boxes = len(data.get("text", []))

            for i in range(n_boxes):
                text = (data["text"][i] or "").strip()
                if not text:
                    continue

                x = int(data["left"][i])
                y = int(data["top"][i])
                w = int(data["width"][i])
                h = int(data["height"][i])
                conf = data["conf"][i]

                elements.append(
                    {
                        "text": text,
                        "x": x + w // 2,
                        "y": y + h // 2,
                        "width": w,
                        "height": h,
                        "confidence": conf,
                    }
                )

            return elements
        except Exception:
            return []

    def find_text_location(self, image, search_text):
        elements = self.find_elements(image)
        st = str(search_text).lower()
        for element in elements:
            if st in str(element.get("text", "")).lower():
                return element.get("x"), element.get("y")
        return None

    def to_grayscale(self, image):
        arr = np.array(image)
        if arr.ndim == 2:
            return image
        gray = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]).astype(
            np.uint8
        )
        from PIL import Image

        return Image.fromarray(gray)
