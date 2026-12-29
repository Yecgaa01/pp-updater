import json
import sys
from pathlib import Path

import yaml


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def get_steam_ids(game):
    ids = []

    steam = game.get("steam")
    if isinstance(steam, dict):
        app_id = to_int(steam.get("id"))
        if app_id is not None:
            ids.append(app_id)

    steam_extra = game.get("steamExtra")
    if isinstance(steam_extra, list):
        for value in steam_extra:
            app_id = to_int(value)
            if app_id is not None:
                ids.append(app_id)

    return ids


def get_tags(value):
    if not isinstance(value, list):
        return []

    allowed = {"save", "config"}
    return sorted({str(tag) for tag in value if str(tag) in allowed})


def applies_to_windows(metadata):
    conditions = metadata.get("when")

    if not conditions:
        return True

    if not isinstance(conditions, list):
        return False

    for condition in conditions:
        if not isinstance(condition, dict):
            continue

        operating_system = condition.get("os")

        if operating_system is None or operating_system == "windows":
            return True

    return False


def convert_files(game):
    files = []

    manifest_files = game.get("files")
    if not isinstance(manifest_files, dict):
        return files

    for path, metadata in manifest_files.items():
        if not isinstance(metadata, dict):
            continue

        tags = get_tags(metadata.get("tags"))
        if not tags:
            continue

        if not applies_to_windows(metadata):
            continue

        files.append(
            {
                "path": str(path).replace("/", "\\"),
                "tags": tags,
            }
        )

    return files


def main():
    if len(sys.argv) != 3:
        print("Uso: python build_ls.py manifest.yaml LS.json")
        raise SystemExit(1)

    source_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])

    with source_path.open("r", encoding="utf-8") as file:
        manifest = yaml.safe_load(file) or {}

    if not isinstance(manifest, dict):
        raise SystemExit("O manifesto YAML não contém um objeto válido.")

    output = {}

    for game_name, game in manifest.items():
        if not isinstance(game, dict):
            continue

        files = convert_files(game)
        if not files:
            continue

        for app_id in get_steam_ids(game):
            key = str(app_id)

            entry = output.setdefault(
                key,
                {
                    "name": str(game_name),
                    "alias": game.get("alias"),
                    "files": [],
                },
            )

            existing = {
                (item["path"], tuple(item["tags"]))
                for item in entry["files"]
            }

            for item in files:
                marker = (item["path"], tuple(item["tags"]))

                if marker not in existing:
                    entry["files"].append(item)
                    existing.add(marker)

    ordered_output = {
        key: output[key]
        for key in sorted(output, key=lambda value: int(value))
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")

    with temporary_path.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(
            ordered_output,
            file,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        file.write("\n")

    temporary_path.replace(output_path)

    print(
        f"Gerado {output_path} com "
        f"{len(ordered_output)} AppIDs."
    )


if __name__ == "__main__":
    main()
