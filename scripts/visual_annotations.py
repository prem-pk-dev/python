"""Render review markers on a copy of synchronized viewport evidence."""
from io import BytesIO
from PIL import Image, ImageDraw

def annotate_viewport(raw, candidates, viewport_width, viewport_height):
    if viewport_width <= 0 or viewport_height <= 0:
        raise ValueError("Invalid viewport dimensions")
    with Image.open(BytesIO(raw)) as source:
        image = source.convert("RGB")
    draw = ImageDraw.Draw(image)
    sx, sy = image.width / viewport_width, image.height / viewport_height
    markers = []
    for item in candidates[:30]:
        b = item["bounds"]
        x1 = max(0, round(b["x"] * sx))
        y1 = max(0, round(b["y"] * sy))
        x2 = min(image.width - 1, round((b["x"] + b["width"]) * sx))
        y2 = min(image.height - 1, round((b["y"] + b["height"]) * sy))
        if x2 <= x1 or y2 <= y1:
            continue
        number = len(markers) + 1
        draw.rectangle((x1, y1, x2, y2), outline="#e53935", width=3)
        label = str(number)
        box = draw.textbbox((0, 0), label)
        w, h = box[2] - box[0] + 8, box[3] - box[1] + 8
        lx, ly = max(0, min(x1, image.width-w)), max(0, min(y1, image.height-h))
        draw.rectangle((lx, ly, lx+w, ly+h), fill="#b71c1c")
        draw.text((lx+4, ly+4-box[1]), label, fill="white")
        markers.append({"number": number, "kind": item["kind"],
                        "pixel_bounds": [x1,y1,x2,y2], "status": "NEEDS_REVIEW"})
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue(), markers
