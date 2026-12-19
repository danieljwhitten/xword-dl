import requests, copy

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .amuselabsdownloader import AmuseLabsDownloader
from ..util import (
    join_bylines,
    XWordDLException,
    IPuzzle,
)


class AAwsatDownloader(AmuseLabsDownloader):
    command = "aaa"
    outlet = "Asharq Al-Awsat"
    outlet_prefix = "Asharq Al-Awsat"
    url_set = "srmg-awsat-crossword"
    url_base = "https://cdn-eu1.amuselabs.com/pmm/"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.picker_url = f"{self.url_base}date-picker?set={self.url_set}"
        self.url_from_id = (
            f"{self.url_base}crossword?id={{puzzle_id}}&set={self.url_set}"
        )

    def find_by_date(
        self, dt
    ):  # allows `date=%Y-%m-%d` instead of `id=prefix_%Y%m%d`
        return f"{self.url_base}crossword?set={self.url_set}&date={dt:%Y-%m-%d}"

    def parse_xword(self, xw_data):
        puzzle = super().parse_xword(xw_data)
        # Time zone can throw off date processing, try to extract timestamp and time
        # zone from data, otherwise leave as-is
        try:
            self.date = datetime.fromtimestamp(
                xw_data["publishTime"] / 1000, tz=ZoneInfo(xw_data["publishTimeZone"])
            ).date()
        except (TypeError, ValueError):
            pass

        return puzzle

    def download(self, url: str):
        """Download, parse, and return a puzzle at a given URL."""
        solver_url = self.find_solver(url)
        xword_data = self.fetch_data(solver_url)
        puzzle = self.parse_xword(xword_data)
        rebus = puzzle.rebus()
        puzzle = IPuzzle(puzzle)  # No need to sanitize, ipuz is utf-8
        print(puzzle.ipuz)
        puzzle.ipuz = self.mirror_ipuz(puzzle.ipuz)
        return puzzle


    def mirror_ipuz(data: dict) -> dict:
        w = data["dimensions"]["width"]
        h = data["dimensions"]["height"]
        block_tok = str(data.get("block", "#"))
    
        def raw_value(cell):
            """Pull the letter/block out of any cell form ipuz allows."""
            if isinstance(cell, dict):
                return cell.get("value")
            if isinstance(cell, list):
                return raw_value(cell[0]) if cell else block_tok
            return cell
    
        def is_block(r, c):
            if not (0 <= r < h and 0 <= c < w):
                return True  # outside the grid counts as a block
            grid = data.get("solution") or data["puzzle"]
            v = raw_value(grid[r][c]) if c < len(grid[r]) else None
            return v is None or str(v) == block_tok
    
        def white(r, c):
            return not is_block(r, c)
    
        # 1. Standard left-to-right numbering on the ORIGINAL grid. This is the
        #    numbering the file's clue lists already use, so it must survive
        #    the mirror unchanged.
        numbers = {}  # (r, c) -> clue number
        n = 1
        for r in range(h):
            for c in range(w):
                if is_block(r, c):
                    continue
                starts_across = (c == 0 or is_block(r, c - 1)) and white(r, c + 1)
                starts_down = (r == 0 or is_block(r - 1, c)) and white(r + 1, c)
                if starts_across or starts_down:
                    numbers[(r, c)] = n
                    n += 1
    
        out = copy.deepcopy(data)
    
        # 2. Reverse every row, carrying each numbered cell's number to its
        #    new (mirrored) position via the ipuz "cell" property.
        for key in ("puzzle", "solution"):
            grid = out.get(key)
            if not isinstance(grid, list):
                continue
            new_grid = []
            for r in range(h):
                row = grid[r] if r < len(grid) else []
                new_row = []
                for c in range(w):
                    src = row[w - 1 - c] if w - 1 - c < len(row) else 0
                    num = numbers.get((r, w - 1 - c))
                    if num is not None:
                        if isinstance(src, dict):
                            src = {**src, "cell": num}
                        else:
                            src = {"cell": num, "value": src}
                    new_row.append(src)
                new_grid.append(new_row)
            out[key] = new_grid
    
        start_index = {num: r * w + (w - 1 - c) for (r, c), num in numbers.items()}
        clues = out.get("clues")
        if isinstance(clues, dict):
            for entries in clues.values():
                if not isinstance(entries, list):
                    continue
                for i, entry in enumerate(entries):
                    if (isinstance(entry, list) and len(entry) >= 3
                            and isinstance(entry[0], int)
                            and entry[0] in start_index):
                        entry[2] = start_index[entry[0]]
    
        return out
