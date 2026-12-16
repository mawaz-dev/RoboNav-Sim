"""Render actual belief updates and movement from the sensor audit trace."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from robonav.render import BG, FLOOR, GOAL, ROUGH, START, TRAIL, WALL, MAX_FRAMES

UNKNOWN = "#697582"


def _frame(trace, known, positions, record):
    rows = trace["map"]
    height, width = len(rows), len(rows[0])
    size = max(4, min(34, 620 // width, 370 // height))
    w, h = max(680, width * size + 48), height * size + 154
    image = Image.new("RGB", (w, h), BG)
    draw = ImageDraw.Draw(image)
    draw.text((24, 16), "ROBONAV-SIM | PARTIAL OBSERVABILITY",
              fill=TRAIL, font=ImageFont.load_default(size=17))
    draw.text((24, 44), f"Cardinal ray sensor · radius {trace['radius']}",
              fill="#e7edf4", font=ImageFont.load_default(size=22))
    ox, oy = (w - width * size) // 2, 79

    def center(cell):
        r, c = cell
        return ox + c * size + size // 2, oy + r * size + size // 2

    colors = {".": FLOOR, "#": WALL, "~": ROUGH, "S": START, "G": GOAL}
    for r in range(height):
        for c in range(width):
            x, y = ox + c * size, oy + r * size
            draw.rectangle((x, y, x + size - 1, y + size - 1),
                           fill=colors.get(known.get((r, c)), UNKNOWN), outline=BG)
    # The goal coordinate is supplied before exploration; unknown terrain
    # remains grey until observed, even if it contains the goal.
    gx, gy = center(trace["goal"])
    gr = max(1, size // 4)
    draw.ellipse((gx-gr, gy-gr, gx+gr, gy+gr), outline=GOAL, width=max(1, size//10))
    points = [center(cell) for cell in positions]
    if len(points) > 1:
        draw.line(points, fill=TRAIL, width=max(2, size // 5), joint="curve")
    x, y = points[-1]
    radius = max(2, size // 3)
    draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill="#f5ffff", outline=TRAIL)
    bottom = oy + height * size
    draw.text((24, bottom + 10),
              f"Tick {record['tick']} | Observed {record['known_cells']}/{trace['total_cells']} | Cost {record['cost_so_far']}",
              fill="#e7edf4", font=ImageFont.load_default(size=17))
    draw.text((24, bottom + 37), "Grey: unknown  Dark: wall  Brown: rough  Teal: travelled  Gold: goal",
              fill="#aabace", font=ImageFont.load_default(size=13))
    return image


def export_sensor(trace: dict, destination: str | Path):
    """Persist full audit data and bounded sampled belief-state frames."""
    output = Path(destination)
    output.mkdir(parents=True, exist_ok=False)
    records = trace["records"]
    count = min(MAX_FRAMES, len(records))
    indices = {round(i * (len(records)-1) / max(1, count-1)) for i in range(count)}
    known, positions, images = {}, [trace["start"]], []
    for i, record in enumerate(records):
        for entry in record["new_observations"]:
            known[tuple(entry["cell"])] = entry["tile"]
        if record["action"] == "move":
            positions.append(record["position"])
        if i in indices:
            images.append(_frame(trace, known, positions, record))
    images[-1].save(output / "sensor.png", optimize=True)
    images[0].save(output / "sensor.gif", save_all=True, append_images=images[1:],
                   duration=[260] * (len(images)-1) + [1200],
                   loop=0, optimize=True, disposal=2)
    (output / "sensor-trace.json").write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
