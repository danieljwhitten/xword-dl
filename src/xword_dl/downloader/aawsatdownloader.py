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
        puzzle.mirror_ipuz()
        return puzzle
