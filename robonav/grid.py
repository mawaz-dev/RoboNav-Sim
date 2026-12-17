"""Validated, immutable rectangular grid and cardinal motion contract."""
from dataclasses import dataclass
from pathlib import Path

Cell = tuple[int, int]
MAX_DIMENSION = 128
MAX_BYTES = (MAX_DIMENSION + 2) * MAX_DIMENSION
COSTS = {".": 1, "~": 3, "S": 1, "G": 1}
TILES = frozenset((*COSTS, "#"))
DIRECTIONS = ((-1, 0), (0, 1), (1, 0), (0, -1))


class InvalidMap(ValueError):
    """Map violates the documented format or resource bounds."""


@dataclass(frozen=True)
class Grid:
    rows: tuple[str, ...]

    def __post_init__(self):
        if not isinstance(self.rows, tuple) or not self.rows or len(self.rows) > MAX_DIMENSION:
            raise InvalidMap("Expected 1–128 rows.")
        if any(not isinstance(row, str) for row in self.rows):
            raise InvalidMap("Rows must be strings.")
        width = len(self.rows[0])
        if not 1 <= width <= MAX_DIMENSION or any(len(row) != width for row in self.rows):
            raise InvalidMap("Expected a rectangular map within the size limit.")
        if any(set(row) - TILES for row in self.rows):
            raise InvalidMap("Unsupported map tile.")
        if sum(row.count("S") for row in self.rows) != 1 or sum(row.count("G") for row in self.rows) != 1:
            raise InvalidMap("Expected exactly one start and one goal.")

    @property
    def height(self):
        return len(self.rows)

    @property
    def width(self):
        return len(self.rows[0])

    @property
    def start(self):
        return self._find("S")

    @property
    def goal(self):
        return self._find("G")

    def _find(self, tile):
        return next((r, c) for r, row in enumerate(self.rows) for c, value in enumerate(row) if value == tile)

    def contains(self, cell: Cell) -> bool:
        if type(cell) is not tuple or len(cell) != 2 or any(type(v) is not int for v in cell):
            return False
        r, c = cell
        return 0 <= r < self.height and 0 <= c < self.width

    def passable(self, cell: Cell) -> bool:
        return self.contains(cell) and self.rows[cell[0]][cell[1]] != "#"

    def cost(self, cell: Cell) -> int:
        if not self.passable(cell):
            raise ValueError("Cell is blocked or out of bounds.")
        return COSTS[self.rows[cell[0]][cell[1]]]

    def neighbors(self, cell: Cell) -> tuple[Cell, ...]:
        if not self.passable(cell):
            raise ValueError("Cannot move from an invalid cell.")
        r, c = cell
        return tuple((r+dr,c+dc) for dr,dc in DIRECTIONS if self.passable((r+dr,c+dc)))

    def summary(self) -> dict:
        return {"height": self.height, "width": self.width, "start": list(self.start),
                "goal": list(self.goal), "blocked": sum(row.count("#") for row in self.rows),
                "higher_cost": sum(row.count("~") for row in self.rows)}


def parse_map(text: str) -> Grid:
    if not isinstance(text, str) or len(text) > MAX_BYTES:
        raise InvalidMap("Map exceeds the input budget.")
    # Permit LF and CRLF only; do not silently trim spaces or blank rows.
    normalized = text.replace("\r\n", "\n")
    if "\r" in normalized:
        raise InvalidMap("Unexpected line ending.")
    if normalized.endswith("\n"):
        normalized = normalized[:-1]
    return Grid(tuple(normalized.split("\n")))


def load_map(path: str | Path) -> Grid:
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise InvalidMap("Map exceeds the input budget.")
        return parse_map(raw.decode("ascii"))
    except (OSError, UnicodeError):
        raise InvalidMap("Map cannot be read as an ASCII map.") from None
