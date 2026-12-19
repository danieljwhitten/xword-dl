from __future__ import annotations
import os
import sys

import json
import dateparser
import emoji
import unidecode as _unidecode
import yaml
import copy
from puz import Puzzle
from unidecode import unidecode
from typing import Any

from html2text import html2text


# The unidecode module converts Unicode strings to plain ASCII. The puz format,
# however, can accept latin-1, which is a larger subset. By adding cached
# replacement values for these characters to unidecode, we prevent it from
# changing them.
_unidecode.Cache[0] = [chr(c) if c > 127 else "" for c in range(256)]

CONFIG_PATH = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
CONFIG_PATH = os.path.join(CONFIG_PATH, "xword-dl/xword-dl.yaml")

if not os.path.exists(CONFIG_PATH):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    open(CONFIG_PATH, "a").close()


class XWordDLException(Exception):
    pass


def save_puzzle(puzzle: Puzzle, filename: str):
    filename = (
        filename[:-4] + ".ipuz" if type(puzzle) is IPuzzle else filename
    )  # give it the right extension
    if not os.path.exists(filename):
        puzzle.save(filename)
        msg = (
            "Puzzle downloaded and saved as {}.".format(filename)
            if sys.stdout.isatty()
            else filename
        )
        print(msg)
    else:
        print(
            "Not saving: a file named {} already exists.".format(filename),
            file=sys.stderr,
        )


def join_bylines(byline_list: list[str], and_word="&"):
    return (
        ", ".join(byline_list[:-1]) + f", {and_word} " + byline_list[-1]
        if len(byline_list) > 2
        else f" {and_word} ".join(byline_list)
    )


def remove_invalid_chars_from_filename(filename: str):
    invalid_chars = r'<>:"/\|?*'

    for char in invalid_chars:
        filename = filename.replace(char, "")

    return filename


def cleanup(field: str, preserve_html=False):
    if preserve_html:
        field = unidecode(emoji.demojize(field)).strip()
    else:
        field = unidecode(emoji.demojize(html2text(field, bodywidth=0))).strip()
    return field


def sanitize_for_puzfile(puzzle: Puzzle, preserve_html=False) -> Puzzle:
    puzzle.title = cleanup(puzzle.title, preserve_html)
    puzzle.author = cleanup(puzzle.author, preserve_html)
    puzzle.copyright = cleanup(puzzle.copyright, preserve_html)

    puzzle.notes = cleanup(puzzle.notes, preserve_html)

    puzzle.clues = [cleanup(clue, preserve_html) for clue in puzzle.clues]

    return puzzle


def parse_date(entered_date: str):
    return dateparser.parse(entered_date, settings={"PREFER_DATES_FROM": "past"})


def parse_date_or_exit(entered_date: str):
    guessed_dt = parse_date(entered_date)

    if not guessed_dt:
        raise XWordDLException(
            'Unable to determine a date from "{}".'.format(entered_date)
        )

    return guessed_dt


def update_config_file(heading: str, new_values_dict: dict):
    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f) or {}

    if heading not in config:
        config[heading] = {}

    config[heading].update(new_values_dict)

    with open(CONFIG_PATH, "w") as f:
        yaml.dump(config, f)


def read_config_values(heading: str):
    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f) or {}

    # config file keys and command line flags use '-', python uses '_', so we
    # replace '-' with '_' for the settings object
    raw_subsettings = config.get(heading) or {}
    subsettings = {k.replace("-", "_"): raw_subsettings[k] for k in raw_subsettings}

    return subsettings


"""An extended puzpy class that carries an ipuz v2 iteration"""


class IPuzzle(Puzzle):
    def __init__(self, puz):
        super().__init__()
        self._adopt_state(puz)
        self.ipuz: dict[str, Any] = self._puz_to_ipuz(puz)

    def _adopt_state(self, src: Puzzle) -> None:
        """Copy serializable puzzle state from src, resetting helpers."""
        self.preamble = src.preamble
        self.postscript = src.postscript
        self.title = src.title
        self.author = src.author
        self.copyright = src.copyright
        self.width = src.width
        self.height = src.height
        self.version = src.version
        self.fileversion = src.fileversion
        self.encoding = src.encoding
        self.unk1 = src.unk1
        self.unk2 = src.unk2
        self.scrambled_cksum = src.scrambled_cksum
        self.fill = src.fill
        self.solution = src.solution
        self.clues = list(src.clues)
        self.notes = src.notes
        self.extensions = dict(src.extensions)
        self._extensions_order = list(src._extensions_order)
        self.puzzletype = src.puzzletype
        self.solution_state = src.solution_state
        self.helpers = {}

    """Convert a puzpy Puzzle to an ipuz v2 crossword dict"""

    def _puz_to_ipuz(self, p: Puzzle):
        W, H = p.width, p.height
        numbering = p.clue_numbering()

        rebus_cells = {}
        r = p.rebus()
        if r.has_rebus():
            for i in r.get_rebus_squares():
                sol = r.get_rebus_solution(i)
                if sol is not None:
                    rebus_cells[i] = sol

        solution = []
        for i in range(H):
            row = []
            for j in range(W):
                idx = i * W + j
                if idx in rebus_cells:
                    row.append(rebus_cells[idx])
                else:
                    ch = p.solution[idx]
                    if ch == ".":
                        row.append("#")
                    elif ch in ("?", "-"):
                        row.append(None)
                    else:
                        row.append(ch)
            solution.append(row)

        numbered = {}
        for direction in (numbering.across, numbering.down):
            for entry in direction:
                numbered.setdefault(entry["cell"], entry["num"])

        puzzle = [
            [
                "#" if solution[i][j] == "#" else numbered.get(i * W + j)
                for j in range(W)
            ]
            for i in range(H)
        ]

        clues = {
            "Across": [[e["num"], e["clue"], e["cell"]] for e in numbering.across],
            "Down": [[e["num"], e["clue"], e["cell"]] for e in numbering.down],
        }

        ipuz = {
            "version": "http://ipuz.org/v2",
            "kind": ["http://ipuz.org/crossword"],
            "dimensions": {"width": W, "height": H},
            "puzzle": puzzle,
            "solution": solution,
            "clues": clues,
        }

        for key, attr in (
            ("title", "title"),
            ("author", "author"),
            ("copyright", "copyright"),
            ("notes", "notes"),
        ):
            value = getattr(p, attr, None)
            if value:
                ipuz[key] = value

        return ipuz

    def save(self, filename: str) -> None:
        if filename.endswith(".puz"):
            filename = filename[:-4] + ".ipuz"  # give it the right extension
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(self.ipuz, f, ensure_ascii=False, indent=2)

    def tobytes(self) -> bytes:
        return json.dumps(self.ipuz, ensure_ascii=False, indent=2).encode("utf-8")

    def mirror_ipuz(self):
        data = self.ipuz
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
    
        # 3. The third element of each clue tuple is the entry's start index in
        #    the flat grid. Re-point it at the mirrored position so it stays
        #    meaningful (harmless to skip if your renderer ignores it).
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
    
        self.ipuz = out 
