from __future__ import annotations
import os
import sys

import re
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


# Emoji byte range
EMOJI_RE = re.compile(
    r"(?:[\U0001F000-\U0001FAFF\u2600-\u27BF\u2190-\u21FF\u2B00-\u2BFF\u2900-\u297F]"
    r"|[\uFE0E\uFE0F\u200D])"
)


def is_emoji(s: str) -> bool:
    stripped = s.strip("\ufe0f\u200d")
    return bool(stripped) and all(EMOJI_RE.fullmatch(c) for c in stripped)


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
        w, h = data["dimensions"]["width"], data["dimensions"]["height"]
        sol = data["solution"]

        def value(cell):
            return cell.get("value") if isinstance(cell, dict) else cell

        def is_block(r, c):
            if not (0 <= r < h and 0 <= c < w):
                return True
            return value(sol[r][c]) in ("#", None, 0)

        def run_len(r, c, dr, dc, block_fn):
            n = 0
            while not block_fn(r, c):
                n += 1
                r, c = r + dr, c + dc
            return n

        def entries(block_fn):
            out, num = [], 1
            for r in range(h):
                for c in range(w):
                    if block_fn(r, c):
                        continue
                    across = block_fn(r, c - 1) and not block_fn(r, c + 1)
                    down = block_fn(r - 1, c) and not block_fn(r + 1, c)
                    if across or down:
                        if across:
                            out.append(
                                ("across", num, r, c, run_len(r, c, 0, 1, block_fn))
                            )
                        if down:
                            out.append(
                                ("down", num, r, c, run_len(r, c, 1, 0, block_fn))
                            )
                        num += 1
            return out

        texts = {"across": {}, "down": {}}
        for key, items in data["clues"].items():
            d = "across" if "across" in key.lower() else "down"
            for e in items:
                if isinstance(e, list):
                    texts[d][int(e[0])] = e[1]

        orig = {(d, r, c): num for d, num, r, c, _ in entries(is_block)}

        def mirror_block(r, c):
            return is_block(r, w - 1 - c)

        across, down = [], []
        for d, num, r, c, L in entries(mirror_block):
            if d == "across":
                src = orig[("across", r, w - 1 - (c + L - 1))]
                across.append([num, texts["across"][src]])
            else:
                src = orig[("down", r, w - 1 - c)]
                down.append([num, texts["down"][src]])

        def plain(cell):
            v = value(cell)
            return "#" if v in ("#", None, 0) else str(v)

        mirrored = [[plain(sol[r][w - 1 - c]) for c in range(w)] for r in range(h)]

        out = copy.deepcopy(data)
        out["kind"] = ["http://ipuz.org/crossword#1"]
        out["solution"] = mirrored
        starts = {(r, c): num for _d, num, r, c, _L in entries(mirror_block)}
        out["puzzle"] = [
            [
                num
                if (num := starts.get((r, c)))
                else ("#" if mirrored[r][c] == "#" else 0)
                for c in range(w)
            ]
            for r in range(h)
        ]
        out["clues"] = {"Across": across, "Down": down}  # no third element needed
        self.ipuz = out
