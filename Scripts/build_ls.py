  import json
  import sys
  from pathlib import Path

  import yaml


  def as_int(value):
      try:
          return int(value)
      except (TypeError, ValueError):
          return None


  def steam_ids(game):
      ids = []

      steam = game.get("steam") or {}
      main_id = as_int(steam.get("id"))
      if main_id is not None:
          ids.append(main_id)

      for value in game.get("steamExtra") or []:
          extra_id = as_int(value)
          if extra_id is not None:
              ids.append(extra_id)

      return ids


  def normalize_tags(value):
      if isinstance(value, list):
          return sorted({str(tag) for tag in value if str(tag) in {"save", "config"}})
      return []


  def convert_files(game):
      result = []

      for path, metadata in (game.get("files") or {}).items():
          if not isinstance(metadata, dict):
              continue

          tags = normalize_tags(metadata.get("tags"))
          if not tags:
              continue

          conditions = metadata.get("when") or []
          windows_or_unrestricted = False

          if not conditions:
              windows_or_unrestricted = True
          else:
              for condition in conditions:
                  if not isinstance(condition, dict):
                      continue
                  operating_system = condition.get("os")
                  if operating_system in (None, "windows"):
                      windows_or_unrestricted = True
                      break

          if not windows_or_unrestricted:
              continue

          result.append({
              "path": str(path).replace("/", "\\"),
              "tags": tags,
          })

      return result


  def main():
      if len(sys.argv) != 3:
          raise SystemExit("usage: build_ls.py manifest.yaml LS.json")

      source = Path(sys.argv[1])
      target = Path(sys.argv[2])

      with source.open("r", encoding="utf-8") as file:
          manifest = yaml.safe_load(file) or {}

      output = {}

      for name, game in manifest.items():
          if not isinstance(game, dict):
              continue

          files = convert_files(game)
          if not files:
              continue

          for app_id in steam_ids(game):
              key = str(app_id)
              entry = output.setdefault(key, {
                  "name": str(name),
                  "alias": game.get("alias"),
                  "files": [],
              })

              known = {
                  (item["path"], tuple(item["tags"]))
                  for item in entry["files"]
              }

              for item in files:
                  marker = (item["path"], tuple(item["tags"]))
                  if marker not in known:
                      entry["files"].append(item)
                      known.add(marker)

      ordered = {
          key: output[key]
          for key in sorted(output, key=lambda value: int(value))
      }

      temporary = target.with_suffix(target.suffix + ".tmp")
      with temporary.open("w", encoding="utf-8", newline="\n") as file:
          json.dump(ordered, file, ensure_ascii=False, separators=(",", ":"))
          file.write("\n")

      temporary.replace(target)

      print(f"Generated {target}: {len(ordered)} AppIDs")


  if __name__ == "__main__":
      main()
