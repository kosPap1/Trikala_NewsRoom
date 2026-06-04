from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
for path in [ROOT, ROOT / "src"]:
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)


def main() -> None:
    parser = argparse.ArgumentParser(description="Trikala News runner")
    parser.add_argument("command", choices=["pipeline", "process-existing", "api"], help="Command to run")
    parser.add_argument("--host", default="127.0.0.1", help="API host")
    parser.add_argument("--port", default=8000, type=int, help="API port")
    parser.add_argument("--skip-scraper", action="store_true", help="Use existing data/raw/articles_raw.csv")
    args = parser.parse_args()

    if args.command in {"pipeline", "process-existing"}:
        from src.main import main as pipeline_main

        pipeline_main(skip_scraper=args.skip_scraper or args.command == "process-existing")
        return

    if args.command == "api":
        import uvicorn

        uvicorn.run("src.api_server:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
