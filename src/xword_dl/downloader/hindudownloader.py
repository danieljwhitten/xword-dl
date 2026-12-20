import re
from datetime import datetime
from zoneinfo import ZoneInfo
from .amuselabsdownloader import AmuseLabsDownloader


class HinduDownloader(AmuseLabsDownloader):
    url_base = "https://cdn3.amuselabs.com/hindu/"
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
        )  # Some have blanks as - instead of .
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


class HinduMiniDownloader(HinduDownloader):
    command = "thm"
    outlet = "The Hindu Mini"
    outlet_prefix = "Hindu Mini"
    url_set = "thehindu-mini-crossword"


class HinduCrypticDownloader(HinduDownloader):
    command = "thc"
    outlet = "The Hindu Sunday Cryptic"
    outlet_prefix = "Hindu Cryptic"
    url_set = "hindu-cryptic-sunday"
