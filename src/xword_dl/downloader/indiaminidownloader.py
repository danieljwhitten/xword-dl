import re
from datetime import datetime
from zoneinfo import ZoneInfo

from .amuselabsdownloader import AmuseLabsDownloader


class IndiaMiniDownloader(AmuseLabsDownloader):
    command = "im"
    outlet = "India Mini"
    outlet_prefix = "India Mini"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.picker_url = "https://puzzleme.amuselabs.com/pmm/date-picker?set=pm-content-crossword-india-mini"
        self.url_from_id = "https://puzzleme.amuselabs.com/pmm/crossword?id={puzzle_id}&set=pm-content-crossword-india-mini"

    def find_by_date(self, dt):
        url_formatted_date = dt.strftime("%Y%m%d")
        self.id = "al-crossword-mini-" + url_formatted_date

        return self.find_puzzle_url_from_id(self.id)

    def parse_xword(self, xw_data):
        puzzle = super().parse_xword(xw_data)

        # Try to correct for time zone issues by using most accurate timestamp from
        # puzzle data. If not present or not the right format, default date
        try:
            self.date = datetime.fromtimestamp(
                xw_data["publishTime"] / 1000, tz=ZoneInfo(xw_data["publishTimeZone"])
            ).date()
        except (TypeError, ValueError):
            self.date = self.date

        puzzle.solution = re.sub(
            r"-", ".", puzzle.solution
        )  # has blanks as - instead of .
        puzzle.fill = re.sub(r"[^.]", "-", puzzle.solution)

        return puzzle
