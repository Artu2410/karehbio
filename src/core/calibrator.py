"""Helpers for converting image measurements into physical units."""

from __future__ import annotations


class Calibrator:
    """Pixel-to-centimeter calibration using a known reference length."""

    def __init__(self, reference_pixels: float, reference_centimeters: float):
        if reference_pixels <= 0 or reference_centimeters <= 0:
            raise ValueError("Calibration values must be greater than zero")
        self.pixels_per_centimeter = reference_pixels / reference_centimeters

    def pixels_to_centimeters(self, pixels: float) -> float:
        return float(pixels) / self.pixels_per_centimeter
