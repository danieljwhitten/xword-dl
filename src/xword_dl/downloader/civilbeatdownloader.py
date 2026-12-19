import re

from datetime import datetime
from zoneinfo import ZoneInfo

from .amuselabsdownloader import AmuseLabsDownloader


class CivilBeatDownloader(AmuseLabsDownloader):
    command = "cb"
    outlet = "Honolulu Civil Beat"
    outlet_prefix = "Honolulu Civil Beat"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.picker_url = "https://app.amuselabs.com/app/date-picker?set=civilbeat"
        self.url_from_id = (
            "https://app.amuselabs.com/app/crossword?id={puzzle_id}&set=civilbeat"
        )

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

        puzzle.solution = re.sub(
            r"-", ".", puzzle.solution
        )  # has blanks as - instead of .
        puzzle.fill = re.sub(r"[^.]", "-", puzzle.solution)

        return puzzle
