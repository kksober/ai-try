from PIL import Image

COLOR_NAMES = [
    ("black", (0, 0, 0)),
    ("white", (255, 255, 255)),
    ("gray", (128, 128, 128)),
    ("red", (220, 20, 60)),
    ("orange", (255, 140, 0)),
    ("yellow", (255, 215, 0)),
    ("green", (34, 139, 34)),
    ("blue", (30, 144, 255)),
    ("purple", (138, 43, 226)),
    ("brown", (139, 69, 19)),
    ("beige", (245, 245, 220)),
    ("pink", (255, 105, 180)),
]


def _nearest_color_name(rgb):
    r, g, b = rgb
    best = None
    best_d = 1e9
    for name, (cr, cg, cb) in COLOR_NAMES:
        d = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        if d < best_d:
            best_d = d
            best = name
    return best


def dominant_color_name(image_path: str) -> str:
    img = Image.open(image_path).convert("RGB")
    img = img.resize((64, 64))
    img = img.quantize(colors=5).convert("RGB")
    colors = img.getcolors(64 * 64) or []
    if not colors:
        return "unknown"
    colors.sort(reverse=True, key=lambda x: x[0])
    dominant = colors[0][1]
    return _nearest_color_name(dominant)


def basic_image_info(image_path: str) -> dict:
    img = Image.open(image_path)
    w, h = img.size
    ratio = w / h if h else 1
    if ratio < 0.9:
        orientation = "portrait"
    elif ratio > 1.1:
        orientation = "landscape"
    else:
        orientation = "square"

    # 简单判断人物是否可能全身：高度较大时更可能
    if h >= 1000 and ratio < 1:
        body_hint = "full-body"
    else:
        body_hint = "half-body"

    return {
        "width": w,
        "height": h,
        "orientation": orientation,
        "body_hint": body_hint,
    }
