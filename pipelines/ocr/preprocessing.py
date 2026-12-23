"""Modular image preprocessing pipeline with inverse coordinate mapping."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps


@dataclass
class PreprocessResult:
    image: Image.Image
    original_width: int
    original_height: int
    processed_width: int
    processed_height: int
    scale_x: float = 1.0
    scale_y: float = 1.0
    deskew_angle_deg: float = 0.0
    inverse_matrix: np.ndarray | None = None
    coordinate_mappable: bool = True
    profile: str = "standard"
    applied_steps: list[str] = field(default_factory=list)

    def to_metadata(self) -> dict[str, Any]:
        return {
            "profile": self.profile,
            "original_width": self.original_width,
            "original_height": self.original_height,
            "processed_width": self.processed_width,
            "processed_height": self.processed_height,
            "scale_x": round(self.scale_x, 6),
            "scale_y": round(self.scale_y, 6),
            "deskew_angle_deg": round(self.deskew_angle_deg, 4),
            "coordinate_mappable": self.coordinate_mappable,
            "applied_steps": list(self.applied_steps),
        }

    def map_box_to_original(self, x: int, y: int, w: int, h: int) -> tuple[int, int, int, int] | None:
        """Map a processed-image pixel bounding box back to original image pixel coordinates."""
        if not self.coordinate_mappable:
            return None
        corners = np.array(
            [
                [x, y, 1.0],
                [x + w, y, 1.0],
                [x + w, y + h, 1.0],
                [x, y + h, 1.0],
            ],
            dtype=np.float64,
        )
        if self.inverse_matrix is not None:
            orig_pts = corners @ self.inverse_matrix.T
            xs = orig_pts[:, 0]
            ys = orig_pts[:, 1]
        else:
            xs = corners[:, 0] / max(self.scale_x, 1e-6)
            ys = corners[:, 1] / max(self.scale_y, 1e-6)

        ox0 = max(0, min(self.original_width, math.floor(float(xs.min()))))
        oy0 = max(0, min(self.original_height, math.floor(float(ys.min()))))
        ox1 = max(0, min(self.original_width, math.ceil(float(xs.max()))))
        oy1 = max(0, min(self.original_height, math.ceil(float(ys.max()))))
        return ox0, oy0, max(0, ox1 - ox0), max(0, oy1 - oy0)


def _estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate small skew angle (<= 10 degrees) safely using foreground minAreaRect."""
    try:
        inv = cv2.bitwise_not(gray)
        _, thresh = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        coords = np.column_stack(np.where(thresh > 0))
        if coords.shape[0] < 500:
            return 0.0
        # Subsample for speed on large images
        if coords.shape[0] > 20000:
            step = coords.shape[0] // 20000
            coords = coords[::step]
        rect = cv2.minAreaRect(coords[:, ::-1].astype(np.float32))
        angle = float(rect[-1])
        if angle < -45.0:
            angle = 90.0 + angle
        elif angle > 45.0:
            angle = angle - 90.0
        # Reject extreme angles that indicate portrait/layout noise rather than skew
        if abs(angle) < 0.3 or abs(angle) > 10.0:
            return 0.0
        return angle
    except (cv2.error, ValueError):
        return 0.0


def preprocess_image(
    pil_image: Image.Image,
    *,
    profile: str = "standard",
    max_dimension_px: int = 4200,
) -> PreprocessResult:
    """
    Apply configurable, non-destructive preprocessing to a PIL image.
    Profiles:
      - 'minimal': EXIF transpose + safe RGB/grayscale conversion only.
      - 'standard': EXIF transpose + upscale small scans + grayscale + gentle denoise + CLAHE.
      - 'scanned_enhanced': EXIF transpose + scale + grayscale + denoise + deskew + adaptive threshold.
    """
    if profile not in {"minimal", "standard", "scanned_enhanced"}:
        raise ValueError(f"Unsupported preprocessing profile: {profile}")

    steps: list[str] = []
    # Apply EXIF orientation so stored pixel coords match visual orientation
    img = ImageOps.exif_transpose(pil_image)
    if img is not pil_image:
        steps.append("exif_transpose")
    orig_w, orig_h = img.size

    if profile == "minimal":
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
            steps.append("convert_rgb")
        return PreprocessResult(
            image=img,
            original_width=orig_w,
            original_height=orig_h,
            processed_width=img.size[0],
            processed_height=img.size[1],
            profile=profile,
            applied_steps=steps or ["original_preserved"],
        )

    # Convert to numpy grayscale
    rgb = np.array(img.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    steps.append("grayscale")

    # Gentle scaling: upscale small images (<1000px wide) slightly; clamp huge images
    h, w = gray.shape[:2]
    scale = 1.0
    if max(w, h) > max_dimension_px:
        scale = max_dimension_px / float(max(w, h))
        steps.append(f"downscale_{scale:.3f}")
    elif w < 1000 and max(w, h) * 1.5 <= max_dimension_px:
        scale = 1.5
        steps.append("upscale_1.500")

    if abs(scale - 1.0) > 1e-4:
        new_w = max(1, round(w * scale))
        new_h = max(1, round(h * scale))
        interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        gray = cv2.resize(gray, (new_w, new_h), interpolation=interp)
        scale_x = new_w / float(orig_w)
        scale_y = new_h / float(orig_h)
    else:
        scale_x = 1.0
        scale_y = 1.0

    # Gentle denoising
    gray = cv2.fastNlMeansDenoising(gray, None, h=6, templateWindowSize=7, searchWindowSize=21)
    steps.append("denoise_nlmeans")

    deskew_angle = 0.0
    inv_matrix: np.ndarray | None = None

    if profile == "standard":
        clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
        gray = clahe.apply(gray)
        steps.append("clahe_contrast")
    elif profile == "scanned_enhanced":
        # Estimate skew before binarization
        skew = _estimate_skew_angle(gray)
        if abs(skew) >= 0.3:
            ph, pw = gray.shape[:2]
            center = (pw / 2.0, ph / 2.0)
            rot_m = cv2.getRotationMatrix2D(center, skew, 1.0)
            gray = cv2.warpAffine(
                gray,
                rot_m,
                (pw, ph),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=255,
            )
            deskew_angle = skew
            steps.append(f"deskew_{skew:.2f}deg")
            # Build combined original->processed affine, then invert
            scale_m = np.array([[scale_x, 0.0, 0.0], [0.0, scale_y, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
            rot_h = np.vstack([rot_m, [0.0, 0.0, 1.0]])
            fwd = rot_h @ scale_m
            inv_full = np.linalg.inv(fwd)
            inv_matrix = inv_full[:2, :]

        gray = cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            11,
        )
        steps.append("adaptive_threshold")

    out_img = Image.fromarray(gray)
    return PreprocessResult(
        image=out_img,
        original_width=orig_w,
        original_height=orig_h,
        processed_width=out_img.size[0],
        processed_height=out_img.size[1],
        scale_x=scale_x,
        scale_y=scale_y,
        deskew_angle_deg=deskew_angle,
        inverse_matrix=inv_matrix,
        coordinate_mappable=True,
        profile=profile,
        applied_steps=steps,
    )
