import numpy as np
import cv2
from PIL import Image

INPUT_SIZE = (128, 256)
INK_TARGET = 100
CANVAS_SIZE = (730, 1460)
CROP_MODES = ("bbox", "none", "center")
EXTRACT_MARGIN = 0.145


def load_gray(source):
    if isinstance(source, np.ndarray):
        return source
    return np.array(Image.open(source).convert("L"))


def remove_background(img):
    threshold, _ = cv2.threshold(img, 0, 255,
                                 cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    result = img.copy()
    result[img > threshold] = 255
    return result, threshold


def crop_to_signature(img, reference=None):
    if reference is None:
        reference = img
    mask = reference < 255
    if not mask.any():
        return img
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    return img[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]


def normalize_ink(img, target=INK_TARGET):
    mask = img < 255
    if not mask.any():
        return img
    darkness = 255.0 - img.astype(np.float32)
    current = np.median(darkness[mask])
    darkness = darkness * ((255.0 - target) / current)
    result = 255.0 - darkness
    return np.clip(result, 0, 255).astype(np.uint8)


def place_by_center_of_mass(img, canvas_size=CANVAS_SIZE):
    canvas_h, canvas_w = canvas_size
    h, w = img.shape
    if h > canvas_h or w > canvas_w:
        raise ValueError(f"podpis {h}x{w} nie mieści się na tle {canvas_h}x{canvas_w}")
    darkness = 255.0 - img.astype(np.float64)
    total = darkness.sum()
    if total == 0:
        cy, cx = h / 2, w / 2
    else:
        cy = (darkness.sum(axis=1) * np.arange(h)).sum() / total
        cx = (darkness.sum(axis=0) * np.arange(w)).sum() / total
    top = min(max(round(canvas_h / 2 - cy), 0), canvas_h - h)
    left = min(max(round(canvas_w / 2 - cx), 0), canvas_w - w)
    canvas = np.full((canvas_h, canvas_w), 255, dtype=np.uint8)
    canvas[top:top + h, left:left + w] = img
    return canvas


def fit_to_size(img, size=INPUT_SIZE):
    target_h, target_w = size
    h, w = img.shape
    scale = min(target_h / h, target_w / w)
    new_h = max(1, round(h * scale))
    new_w = max(1, round(w * scale))
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    resized = cv2.resize(img, (new_w, new_h), interpolation=interpolation)
    canvas = np.full((target_h, target_w), 255, dtype=np.uint8)
    top = (target_h - new_h) // 2
    left = (target_w - new_w) // 2
    canvas[top:top + new_h, left:left + new_w] = resized
    return canvas


def preprocess(path, size=INPUT_SIZE, background=True, ink=True, crop="none"):
    if ink and not background:
        raise ValueError("wyrównanie atramentu wymaga usunięcia tła")
    if crop not in CROP_MODES:
        raise ValueError(f"crop musi być jednym z {CROP_MODES}")
    original = load_gray(path)
    clean, _ = remove_background(original)
    img = clean if background else original
    if crop != "none":
        img = crop_to_signature(img, reference=clean)
    if ink:
        img = normalize_ink(img)
    if crop == "center":
        img = place_by_center_of_mass(img)
    return fit_to_size(img, size)


def is_straight(mask, tolerance=3.0):
    ys, xs = np.nonzero(mask)
    points = np.column_stack([xs, ys]).astype(np.float32)
    vx, vy, x0, y0 = cv2.fitLine(points, cv2.DIST_L2, 0, 0.01, 0.01).ravel()
    distances = np.abs((points[:, 0] - x0) * vy - (points[:, 1] - y0) * vx)
    return np.percentile(distances, 95) <= tolerance


def extract_signature(img, margin=EXTRACT_MARGIN):
    _, ink = cv2.threshold(img, 0, 255,
                           cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = ink.shape
    lines = np.zeros_like(ink)
    for grow, size in (((9, 1), (int(w * 0.6), 1)), ((1, 9), (1, int(h * 0.9)))):
        thick = cv2.dilate(ink, np.ones(grow, np.uint8))
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, size)
        lines |= cv2.morphologyEx(thick, cv2.MORPH_OPEN, kernel)
    lines = (cv2.dilate(lines, np.ones((5, 5), np.uint8)) > 0) & (ink > 0)
    rest = (ink > 0) & ~lines
    above, below = np.zeros_like(rest), np.zeros_like(rest)
    for k in range(1, 16):
        above |= np.roll(rest, k, axis=0)
        below |= np.roll(rest, -k, axis=0)
    ink = ((rest | (lines & above & below)) * 255).astype(np.uint8)

    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    areas = stats[1:, cv2.CC_STAT_AREA]
    if not len(areas) or areas.sum() < 20:
        return None
    total = areas.sum()
    candidates, big = [], []
    for i in range(1, n):
        x, y, bw, bh, area = stats[i]
        touches = x == 0 or y == 0 or x + bw == w or y + bh == h
        thin = max(bw, bh) >= 6 * min(bw, bh) and min(bw, bh) < 0.05 * max(h, w)
        line = (bw >= 0.5 * w and bh <= 0.08 * h) or (bh >= 0.9 * h and bw <= 0.08 * w)
        line = line or (max(bw, bh) >= 0.25 * w and is_straight(labels == i))
        large = area >= 0.03 * total
        if area < 4 or line or (touches and not large) or (thin and not large):
            continue
        candidates.append(i)
        if large and not thin:
            big.append(i)
    if not big:
        big = [i for i in candidates if stats[i, cv2.CC_STAT_AREA] >= 0.03 * total]
    if not big:
        return None
    x0, y0 = stats[big, 0].min(), stats[big, 1].min()
    x1 = (stats[big, 0] + stats[big, 2]).max()
    y1 = (stats[big, 1] + stats[big, 3]).max()
    reach = 0.05 * np.hypot(h, w)
    keep = []
    for i in candidates:
        x, y, bw, bh, _ = stats[i]
        dx = max(x0 - (x + bw), x - x1, 0)
        dy = max(y0 - (y + bh), y - y1, 0)
        thin = max(bw, bh) >= 6 * min(bw, bh)
        if i in big or (max(dx, dy) <= reach and not (thin and max(dx, dy) > 0)):
            keep.append(i)

    mask = np.isin(labels, keep)
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    top, bottom, left, right = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    pad_y = round((bottom - top) * margin)
    pad_x = round((right - left) * margin)
    mask = cv2.dilate(mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    clean = np.where(mask, img, 255).astype(np.uint8)
    crop = clean[top:bottom, left:right]
    return cv2.copyMakeBorder(crop, pad_y, pad_y, pad_x, pad_x,
                              cv2.BORDER_CONSTANT, value=255)
