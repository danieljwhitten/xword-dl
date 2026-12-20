import re
from datetime import datetime
from zoneinfo import ZoneInfo

from .amuselabsdownloader import AmuseLabsDownloader


class AdvanceLocalDownloader(AmuseLabsDownloader):
    url_base = "https://cdn-us.amuselabs.com/pmm/"
    url_set = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.picker_url = f"{self.url_base}date-picker?set={self.url_set}"
        self.url_from_id = (
            f"{self.url_base}crossword?id={{puzzle_id}}&set={self.url_set}"
        )

    def find_by_date(self, dt):  # allows `date=%Y-%m-%d` instead of `id=prefix_%Y%m%d`
        return f"{self.url_base}crossword?set={self.url_set}&date={dt:%Y-%m-%d}"

    def parse_xword(self, xw_data):
        puzzle = super().parse_xword(xw_data)
        puzzle.solution = re.sub(
            r"-", ".", puzzle.solution
        )  # Sometimes blanks are - instead of .
        puzzle.fill = re.sub(r"[^.]", "-", puzzle.solution)

        # Time zone can throw off date processing, try to extract timestamp and time
        # zone from data, otherwise leave as-is
        try:
            self.date = datetime.fromtimestamp(
                xw_data["publishTime"] / 1000, tz=ZoneInfo(xw_data["publishTimeZone"])
            ).date()
        except (TypeError, ValueError):
            pass

        return puzzle


class AdvanceLocalLargeDownloader(AdvanceLocalDownloader):
    command = "all"
    outlet = "Advance Local Large"
    outlet_prefix = "Advance"
    url_set = "advancelocalmedia-or-large-xword"


class AdvanceLocalMidiDownloader(AdvanceLocalDownloader):
    command = "ald"
    outlet = "Advance Local Midi"
    outlet_prefix = "Advance Midi"
    url_set = "advancelocalmedia-or-midi-xword"


class AdvanceLocalMiniDownloader(AdvanceLocalDownloader):
    command = "alm"
    outlet = "Advance Local Mini"
    outlet_prefix = "Advance Mini"
    url_set = "advancelocalmedia-or-mini-xword"
