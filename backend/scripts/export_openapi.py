"""Write the API's OpenAPI document to a file, for the frontend's generated types.

Run from backend/ (the frontend's `npm run generate-api` does this):
    python -m scripts.export_openapi ../frontend/src/api-generated/openapi.json

Needs no data, model or running server: the lifespan doesn't run.
"""

import argparse
import json
from pathlib import Path

from app.main import app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
