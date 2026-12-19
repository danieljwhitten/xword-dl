from datetime import datetime
from zoneinfo import ZoneInfo
from .amuselabsdownloader import AmuseLabsDownloader


class NewYorkMagazineDownloader(AmuseLabsDownloader):
    command = "nym"
    outlet = "New York Magazine"
    outlet_prefix = "New York Magazine"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.picker_url = (
            "https://cdn3.amuselabs.com/nymag/date-picker?set=nymag-nym weekly"
        )
        self.url_from_id = "https://cdn3.amuselabs.com/nymag/crossword?id={puzzle_id}&set=nymag-nym weekly"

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
