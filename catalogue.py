"""Build a static M4 catalogue from a local, trusted list of game images."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import unicodedata
import zlib


def image_type(data, size=None):
    size = len(data) if size is None else size
    if not 256 <= size < 0x1000000 or len(data) < 256:
        raise ValueError("image outside the launcher size range")
    if data.startswith(b"RIFF") and data[8:14] == b"AMS!cb":
        if int.from_bytes(data[4:8], "little") + 8 == size:
            return "CPR"
    if data.startswith(b"MV - SNA"):
        kib = int.from_bytes(data[107:109], "little")
        if kib in (64, 128) and size == 256 + 1024 * kib:
            return "SNA"
    if len(data) >= 256 and 1 <= data[48] <= 102 and data[49] in (1, 2):
        tracks = data[48] * data[49]
        if data.startswith(b"MV - CPC") and data[50] == 0:
            if data[51] and size == 256 * (1 + tracks * data[51]):
                return "DSK"
        if data.startswith(b"EXTENDED CPC DSK"):
            blocks = sum(data[52:52 + tracks])
            if blocks and size == 256 * (1 + blocks):
                return "DSK"
    raise ValueError("unsupported or incomplete image")


def field(value, width):
    if not value or not re.fullmatch(r"[ -~]+", value) or len(value) > width:
        raise ValueError(f"expected 1 to {width} printable ASCII characters")
    return value.encode("ascii").ljust(width)


def read_csv(manifest):
    entries = {}
    with manifest.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        if rows.fieldnames != ["id", "title", "file", "description"]:
            raise ValueError("expected id,title,file,description")
        for row in rows:
            try:
                if None in row or None in row.values():
                    raise ValueError("expected four fields")
                ident = row["id"].strip()
                if not re.fullmatch("[A-Z0-9]{1,6}", ident) or ident in entries:
                    raise ValueError("use a unique ID of 1 to 6 uppercase letters or digits")
                path = manifest.parent / row["file"]
                with path.open("rb") as stream:
                    media = image_type(stream.read(256), path.stat().st_size)
                if path.suffix.upper() != "." + media:
                    raise ValueError(f"expected a .{media} filename")
                title = field(row["title"].strip(), 64)
                notes = row["description"].strip()
                if re.search(r"(?<![a-z0-9])uncracked(?![a-z0-9])", notes, re.I):
                    raise ValueError("M4FE filters out entries marked uncracked")
                desc = field(f"Gaming related stuff > {media} > {notes}", 164)
                entries[ident] = (field(ident, 6) + title + desc, path)
            except (ValueError, OSError) as exc:
                raise ValueError(f"{manifest} line {rows.line_num}: {exc}") from exc
    return entries


def game_id(relative):
    value = zlib.crc32(unicodedata.normalize("NFC", relative).encode())
    result = ""
    for _ in range(6):
        value, digit = divmod(value, 36)
        result = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[digit] + result
    return result


def game_title(name, ident):
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    name = re.sub(r"[^!-~]|[_`]", " ", name)
    return " ".join(name.split())[:64].strip() or "Game " + ident


def scan(root, output):
    entries = {}
    def fail(error):
        raise error
    for folder, dirs, names in os.walk(root, onerror=fail):
        base = Path(folder)
        dirs[:] = [d for d in dirs if not d.startswith(".") and not (base / d).is_symlink()
                   and (base / d).resolve() == base / d and (base / d).resolve() != output]
        for name in names:
            path = base / name
            ext = path.suffix.upper()
            if name.startswith(".") or ext not in (".CPR", ".DSK", ".SNA"):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            size = path.stat().st_size
            try:
                with path.open("rb") as stream:
                    media = image_type(stream.read(256), size)
                if ext != "." + media:
                    raise ValueError(f"header indicates {media}")
            except ValueError as exc:
                print(f"Skipped {relative} ({exc})")
                continue
            ident = game_id(relative)
            if ident in entries:
                raise ValueError(f"ID collision between {path} and {entries[ident][1]}. Rename one image.")
            title = game_title(path.stem, ident)
            desc = f"Gaming related stuff > {media} > {(size + 1023) // 1024} KiB"
            entries[ident] = (field(ident, 6) + field(title, 64) + field(desc, 164), path)
    return dict(sorted(entries.items(), key=lambda item: (item[1][0][6:70].upper(), item[0])))


def inventory(folder):
    """Record generated names and sizes to avoid removing unrelated files."""
    result = {}
    for item in folder.iterdir():
        if item.is_symlink():
            raise ValueError(f"unexpected link in catalogue: {item}")
        if item.name == "files" and item.is_dir():
            for image in item.iterdir():
                if image.is_symlink() or not image.is_file() or not re.fullmatch("[A-Z0-9]{1,6}", image.name):
                    raise ValueError(f"unexpected file in catalogue: {image}")
                result["files/" + image.name] = image.stat().st_size
        elif item.is_file() and re.fullmatch(r"index[0-9]*[.]m4", item.name):
            result[item.name] = item.stat().st_size
        elif item.name != ".m4catalogue":
            raise ValueError(f"unexpected file in catalogue: {item}")
    return result


def build(manifest, output):
    manifest = manifest.resolve()
    if output.is_symlink():
        raise ValueError("use a real output directory")
    output = output.resolve()
    if output == manifest or output in manifest.parents:
        raise ValueError("the output cannot contain the source")
    entries = scan(manifest, output) if manifest.is_dir() else read_csv(manifest)
    if not entries:
        raise ValueError("no compatible images found")
    marker = ".m4catalogue"
    if output.exists():
        if not (output / marker).is_file():
            raise ValueError("choose a new output folder or one generated by this tool")
        if inventory(output) != json.loads((output / marker).read_text()):
            raise ValueError("generated output changed manually, choose a new folder")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".m4-build-") as tmp:
        stage = Path(tmp) / "new"
        (stage / "files").mkdir(parents=True)
        indexes = []
        for i, (ident, (record, path)) in enumerate(entries.items()):
            if i % 32 == 0:
                indexes.append(bytearray(b"*02*" + b" " * 234))
            indexes[-1].extend(record)
            shutil.copyfile(path, stage / "files" / ident)
        for page, data in enumerate(indexes, 1):
            (stage / ("index.m4" if page == 1 else f"index{page}.m4")).write_bytes(data)
        (stage / marker).write_text(json.dumps(inventory(stage), sort_keys=True))
        # Keep the previous build outside temporary cleanup until publication succeeds.
        if output.exists():
            backup = Path(tmp + "-previous")
            if not (output / marker).is_file() or inventory(output) != json.loads((output / marker).read_text()):
                raise ValueError("output changed during build")
            output.rename(backup)
            try:
                stage.rename(output)
            except OSError:
                if not output.exists():
                    backup.rename(output)
                raise
            shutil.rmtree(backup)
        else:
            stage.rename(output)
    print(f"Games {len(entries)} | Indexes {len(indexes)} | {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, nargs="?", default=Path.cwd(),
                        help="directory to scan recursively, or CSV manifest")
    parser.add_argument("output", type=Path, nargs="?", help="generated directory (default: ./m4-site)")
    args = parser.parse_args()
    try:
        build(args.manifest, args.output or Path.cwd() / "m4-site")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
