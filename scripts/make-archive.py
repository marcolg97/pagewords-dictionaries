#!/usr/bin/env python3
"""Checks eng-ita/eng-ita.tei and makes the archive that PageWords downloads.

    scripts/make-archive.py ~/Desktop/copies

It uploads nothing. It prints the name, the size and the SHA-256 for `list.json`, in JSON, and which edition of
FreeDict it is a fork of. Made twice from the same files,
the archive is the same to the last byte. With `--check` it only checks.
"""
import argparse
import collections
import hashlib
import io
import json
import lzma
import pathlib
import re
import sys
import tarfile
import xml.etree.ElementTree as ElementTree

SOURCE = pathlib.Path(__file__).resolve().parent.parent / "eng-ita"
FREEDICT = "https://download.freedict.org/dictionaries/eng-ita/{0}/freedict-eng-ita-{0}.src.tar.xz"
TEI = "{http://www.tei-c.org/ns/1.0}"
LANG = "{http://www.w3.org/XML/1998/namespace}lang"
# What may be in each element. `TEIReader`, in the app, reads this and nothing else.
INSIDE = {
    "entry": {"form", "gramGrp", "sense"}, "form": {"orth", "pron"}, "gramGrp": {"pos"}, "sense": {"cit", "sense", "def"},
    "cit": {"quote"}, "orth": set(), "pron": set(), "pos": set(), "quote": set(), "def": set(),
}
PARTS = {
    "n", "pn", "v", "adj", "adv", "preposition", "postposition", "conjunction", "determiner", "article", "numeral", "pronoun",
    "interjection", "particle", "phraseologicalUnit", "proverb", "prefix", "suffix", "symbol",
}


def problems(entry):
    """What is wrong in an entry: each would be lost, or shown badly, without a word from the app."""
    for element in entry.iter():
        name = element.tag.removeprefix(TEI)
        if name not in INSIDE:
            yield f"<{name}> isn't known"
            continue
        for child in element:
            if child.tag.removeprefix(TEI) not in INSIDE[name]:
                yield f"<{child.tag.removeprefix(TEI)}> can't be in <{name}>"
        if not INSIDE[name] and not (element.text or "").strip():
            yield f"<{name}> is empty"
        if name == "cit" and (element.get("type"), element.get(LANG)) != ("trans", "it"):
            yield '<cit> isn\'t type="trans" xml:lang="it"'
    if len(entry.findall(f"{TEI}form/{TEI}orth")) != 1:
        yield "it needs one <orth>"
    parts = [pos.text for pos in entry.iter(f"{TEI}pos")]
    if len(parts) > 1 or not PARTS.issuperset(parts):
        yield f"part of speech {parts}"
    senses = entry.findall(f"{TEI}sense")
    if not senses:
        yield "it has no meaning"
    for sense in senses:
        quotes = [quote.text for quote in sense.findall(f"{TEI}cit/{TEI}quote")]
        if not quotes:
            yield "a meaning has no translation"
        yield from (f"“{quote}” is there twice in a meaning" for quote, n in collections.Counter(quotes).items() if n > 1)


def check(data):
    """How many entries there are, and the edition of FreeDict they started from. Stops when something is wrong."""
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as error:
        raise SystemExit(f"eng-ita.tei isn't valid XML: {error}")
    edition = re.fullmatch(r"([\d.]+)\+pagewords\.\w+", root.findtext(f".//{TEI}edition") or "")
    if not edition:
        raise SystemExit("eng-ita.tei: <edition> must be FreeDict's, +pagewords. and a version")
    if root.find(f".//{TEI}availability//{TEI}ref") is None:
        raise SystemExit("eng-ita.tei: the licence isn't there")
    entries = root.findall(f"{TEI}text/{TEI}body/{TEI}entry")
    seen, found = set(), []
    for entry in entries:
        word = entry.findtext(f"{TEI}form/{TEI}orth")
        found += [f"{word}: {problem}" for problem in problems(entry)]
        content = tuple((element.tag, (element.text or "").strip()) for element in entry.iter())
        if content in seen:
            found.append(f"{word}: the same entry is there twice")
        seen.add(content)
    if found:
        raise SystemExit("\n".join([*found[:50], f"{len(found)} problems in eng-ita.tei"]))
    return len(entries), edition[1]


def archive():
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for file in sorted(SOURCE.iterdir()):
            if not file.is_file() or file.name.startswith("."):
                continue
            data = file.read_bytes()
            # No date and no owner: only what the files say changes the sum.
            info = tarfile.TarInfo(f"{SOURCE.name}/{file.name}")
            info.size, info.mode = len(data), 0o644
            tar.addfile(info, io.BytesIO(data))
    return lzma.compress(out.getvalue(), preset=6)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=pathlib.Path, nargs="?")
    parser.add_argument("--check", action="store_true", help="make nothing")
    options = parser.parse_args()
    if not options.check and not options.folder:
        parser.error("say in which folder")
    entries, edition = check((SOURCE / "eng-ita.tei").read_bytes())
    print(f"{entries} entries, all well written", file=sys.stderr)
    if options.check:
        return
    data = archive()
    found = hashlib.sha256(data).hexdigest()
    options.folder.mkdir(parents=True, exist_ok=True)
    place = options.folder / f"{found[:12]}-pagewords-en-it.src.tar.xz"
    place.write_bytes(data)
    print(json.dumps({"name": place.name, "size": len(data), "checksum": found, "from": FREEDICT.format(edition)}, indent=1))


main()
