from app.config import FILE_PATH
from .event import Event
import json

class Storage:
    @staticmethod
    def load_events(file:str = FILE_PATH) -> list:
        with open(file, 'r', encoding="utf-8") as infile:
            return json.load(infile)

    @staticmethod
    def save_events(events: list[dict],
                    file:str = FILE_PATH) -> None:
        with open(file, 'w', encoding="utf-8") as outfile:
            json.dump([event for event in events], outfile, indent=4, ensure_ascii=False)

    @staticmethod
    def export_to_txt(date: str,
                      file_path: str) -> None:
        def str_to_write(event: dict) -> str:
            return f"{event["date"][8:10]}.{event["date"][5:7]}.{event['date'][:4]} - {event["title"]} в {event["time"]}. Приоритет: {event["priority"]}"
        
        events = Storage.load_events()
        
        month_events = [e for e in events if e['date'][:7] == date[:7]]
        month_events.sort(key=lambda e: (e["date"], e["time"]))

        year = date[:4]
        month = date[5:7]
        filename = f"{file_path}schedule_{year}_{month}.txt"

        with open(filename, 'w', encoding="utf-8") as outfile:
            for event in events:
                if event["date"][:7] == date[:7]:
                    outfile.write(str_to_write(event) + "\n")
