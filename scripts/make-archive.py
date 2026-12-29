#!/usr/bin/env python3
"""Checks eng-ita/eng-ita.tei and makes the archive that PageWords downloads.

    scripts/make-archive.py ~/Desktop/copies

It uploads nothing. It prints the name, the size and the SHA-256 for `list.json`, in JSON, and which edition of
FreeDict it is a fork of. Made twice from the same files,
the archive is the same to the last byte. With `--check` it only checks. Where `xmllint` is installed, as on a Mac, the
file is also checked against `freedict-P5.rng`.
"""
import argparse
import collections
import hashlib
import io
import json
import lzma
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ElementTree

SOURCE = pathlib.Path(__file__).resolve().parent.parent / "eng-ita"
FREEDICT = "https://download.freedict.org/dictionaries/eng-ita/{0}/freedict-eng-ita-{0}.src.tar.xz"
TEI = "{http://www.tei-c.org/ns/1.0}"
LANG = "{http://www.w3.org/XML/1998/namespace}lang"
ID = "{http://www.w3.org/XML/1998/namespace}id"
# What may be in each element. `TEIReader`, in the app, reads this and nothing else.
INSIDE = {
    "entry": {"form", "gramGrp", "usg", "sense"}, "form": {"orth", "pron"}, "gramGrp": {"pos"}, "sense": {"cit", "sense", "def"},
    "cit": {"quote", "lbl", "cit", "bibl"}, "orth": set(), "pron": set(), "pos": set(), "usg": set(), "quote": set(), "def": set(),
    "lbl": set(), "bibl": set(),
}
PARTS = {
    "n", "pn", "v", "adj", "adv", "preposition", "postposition", "conjunction", "determiner", "article", "numeral", "pronoun",
    "interjection", "particle", "phraseologicalUnit", "proverb", "prefix", "suffix", "symbol",
}
# The only ones that change: "went" is under "go", the verb.
WITH_FORMS = {"n", "v", "adj", "adv"}
LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}
MOST_EXAMPLES = 3
# In an expression these stand for something else: "on one's way" is "on my way".
ANY_WORD = {"one", "one's", "oneself", "someone", "someone's", "somebody", "somebody's", "something", "sb", "sth", "etc", "be"}


def problems(entry, forms):
    """What is wrong in an entry: each would be lost, or shown badly, without a word from the app."""
    for element in entry.iter():
        name = element.tag.removeprefix(TEI)
        if name not in INSIDE:
            yield f"<{name}> isn't known"
            continue
        for child in element:
            if child.tag.removeprefix(TEI) not in INSIDE[name]:
                yield f"<{child.tag.removeprefix(TEI)}> can't be in <{name}>"
        if not INSIDE[name] and name != "bibl" and not (element.text or "").strip():
            yield f"<{name}> is empty"
    word = entry.findtext(f"{TEI}form/{TEI}orth") or ""
    parts = [pos.text for pos in entry.iter(f"{TEI}pos")]
    if len(parts) > 1 or not PARTS.issuperset(parts):
        yield f"part of speech {parts}"
    yield from problems_of_forms(entry, word, parts)
    yield from problems_of_ratings(entry)
    senses = entry.findall(f"{TEI}sense")
    if not senses:
        yield "it has no meaning"
    for sense in senses:
        cits = sense.findall(f"{TEI}cit")
        if any((cit.get("type"), cit.get(LANG)) not in {("trans", "it"), ("example", None)} for cit in cits):
            yield '<cit> isn\'t type="trans" xml:lang="it", nor type="example"'
        if any(cit.get("type") == "example" for inner in sense.iter(f"{TEI}sense") if inner is not sense for cit in inner.iter(f"{TEI}cit")):
            yield "an example is in a <sense> inside another"
        quotes = [quote.text for cit in cits if cit.get("type") == "trans" for quote in cit.findall(f"{TEI}quote")]
        if not quotes:
            yield "a meaning has no translation"
        yield from (f"“{quote}” is there twice in a meaning" for quote, n in collections.Counter(quotes).items() if n > 1)
        examples = [cit for cit in cits if cit.get("type") == "example"]
        if len(examples) > MOST_EXAMPLES:
            yield f"a meaning has more than {MOST_EXAMPLES} examples"
        for example in examples:
            yield from (f"example “{example.findtext(f'{TEI}quote')}”: {problem}" for problem in problems_of_example(example, word, quotes, forms))
    texts = collections.Counter(cit.findtext(f"{TEI}quote") for cit in entry.iter(f"{TEI}cit") if cit.get("type") == "example")
    yield from (f"the example “{text}” is there twice" for text, n in texts.items() if n > 1)


def problems_of_forms(entry, word, parts):
    first, *others = entry.findall(f"{TEI}form") or [None]
    if first is None or first.get("type") or len(first.findall(f"{TEI}orth")) != 1:
        yield "it needs one <form> with one <orth>, before the others"
        return
    if others and not WITH_FORMS.issuperset(parts or [None]):
        yield f"a word that is {parts} has no other forms"
    seen = {word.lower()}
    for form in others:
        if form.get("type") != "inflected" or len(form) != 1 or form[0].tag != f"{TEI}orth":
            yield 'a <form> after the first must be type="inflected", with one <orth>'
            continue
        text = form[0].text or ""
        if not re.fullmatch(r"[a-z][a-z'-]*", text):
            yield f"the form “{text}” isn't one word in small letters"
        if text in seen:
            yield f"the form “{text}” is there twice, or is the word itself"
        seen.add(text)


def problems_of_ratings(entry):
    found = collections.defaultdict(list)
    for usage in entry.findall(f"{TEI}usg"):
        found[usage.get("type")].append(usage.text or "")
    if not {"level", "frequency"}.issuperset(found):
        yield f"<usg> of type {sorted(map(str, found))}"
    if any(len(values) > 1 for values in found.values()):
        yield "two <usg> of the same type"
    if not LEVELS.issuperset(found["level"]):
        yield f"level {found['level']}"
    if any(not re.fullmatch(r"0|[1-9]\d{0,2}", value) for value in found["frequency"]):
        yield f"frequency {found['frequency']}"


def problems_of_example(example, word, quotes, forms):
    kinds = [child.tag.removeprefix(TEI) for child in example]
    if kinds != ["lbl", "quote", "cit", "bibl"]:
        yield f"it must have <lbl>, <quote>, <cit> and <bibl>, in this order: {kinds}"
        return
    label, quote, translated, source = example
    if (translated.get("type"), translated.get(LANG)) != ("trans", "it") or [child.tag for child in translated] != [f"{TEI}quote"]:
        yield 'its translation must be one <quote> in <cit type="trans" xml:lang="it">'
    if label.text not in {piece for text in quotes for piece in pieces(text)}:
        yield f"“{label.text}” isn't a translation of its meaning"
    if not (source.get("corresp") == "#tatoeba" and re.fullmatch(r"\d+ \d+", source.text or "")
            or source.get("corresp") == "#pagewords" and not source.text):
        yield 'its <bibl> must be corresp="#tatoeba" with two numbers, or an empty one with corresp="#pagewords"'
    if not has(quote.text or "", word, forms):
        yield f"it doesn't have “{word}”"


def pieces(text):
    """The translations as the app shows them: what is in brackets goes, and a comma makes two."""
    text = re.sub(r"\([^)]*\)|\[[^]]*\]|\{[^}]*\}", "", text)
    return [" ".join(piece.strip(" .:\"“”„«»…").split()) for piece in re.split(r"[,;/]", text) if piece.strip()]


def has(sentence, word, forms):
    """Whether the words of an expression are there, in the same order and in any form. Others can be in between."""
    said = []
    for token in re.findall(r"[^\W_]+(?:['.-][^\W_]+)*", sentence.lower().replace("’", "'")):
        said.append({token, *token.split("-"), re.sub(r"(n't|'\w+)$", "", token)})
    at = 0
    for part in re.findall(r"[^\s]+", word.lower().replace("’", "'")):
        part = part.strip(".,!?")
        if part in ANY_WORD and " " in word:
            continue
        wanted = {part, *regular(part), *forms[part]}
        at = next((place + 1 for place in range(at, len(said)) if wanted & said[place]), None)
        if at is None:
            return False
    return True


def regular(word):
    """All that the usual endings can make of a word, even what nobody says: "goed"."""
    stems = {word, word + word[-1:]}
    if word.endswith("e"):
        stems.add(word[:-1])
    if word.endswith("ie"):
        stems.add(word[:-2] + "y")
    if word.endswith("y"):
        stems.add(word[:-1] + "i")
    if word.endswith("f") or word.endswith("fe"):
        stems.add(word.rstrip("e")[:-1] + "v")
    if word.endswith("c"):
        stems.add(word + "k")
    return {stem + ending for stem in stems for ending in ("s", "es", "ed", "d", "ing", "er", "est", "r", "st")}


def problems_of_all(root, entries):
    """What an entry alone doesn't say."""
    frequencies, cited = collections.defaultdict(set), set()
    owners = collections.Counter()
    for entry in entries:
        word, part = entry.findtext(f"{TEI}form/{TEI}orth"), entry.findtext(f".//{TEI}pos")
        rated = {usage.get("type"): usage.text for usage in entry.findall(f"{TEI}usg")}
        if part not in {"prefix", "suffix", "symbol"}:
            frequencies[word].add(rated.get("frequency"))
        elif rated:
            yield f"{word}: a {part} has no level and no frequency"
        cited |= {"cefrJ", "octanove"} if "level" in rated else set()
        cited |= {"wordNet"} if len(entry.findall(f"{TEI}form")) > 1 else set()
        cited |= {"wordfreq"} if "frequency" in rated else set()
        cited |= {(source.get("corresp") or "#").removeprefix("#") for source in entry.iter(f"{TEI}bibl")}
        owners.update((form.findtext(f"{TEI}orth"), word.lower(), part) for form in entry.findall(f"{TEI}form")[1:])
    yield from (f"{word}: its entries have different frequencies" for word, values in frequencies.items() if len(values) > 1)
    yield from (f"{word}: “{form}” is under two of its entries" for (form, word, _), n in owners.items() if n > 1)
    named = {source.get(ID) for source in root.findall(f"{TEI}teiHeader//{TEI}sourceDesc//{TEI}bibl")}
    yield from (f"<sourceDesc> doesn't say what “{name}” is" for name in sorted(cited - named))


def check_schema(tei):
    if not shutil.which("xmllint"):
        print("xmllint isn't installed: not checked against freedict-P5.rng", file=sys.stderr)
        return
    made = subprocess.run(["xmllint", "--noout", "--nonet", "--relaxng", SOURCE / "freedict-P5.rng", tei], capture_output=True, text=True)
    if made.returncode:
        raise SystemExit(made.stderr[-3000:])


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
    seen, found, forms = set(), [], collections.defaultdict(set)
    for entry in entries:
        first, *others = entry.findall(f"{TEI}form/{TEI}orth") or [None]
        if first is not None:
            forms[(first.text or "").lower()] |= {form.text for form in others}
    for entry in entries:
        word = entry.findtext(f"{TEI}form/{TEI}orth")
        found += [f"{word}: {problem}" for problem in problems(entry, forms)]
        # Not the examples: with others, the entry would still be the same.
        added = {inner for cit in entry.iter(f"{TEI}cit") if cit.get("type") == "example" for inner in cit.iter()}
        content = tuple((element.tag, (element.text or "").strip()) for element in entry.iter() if element not in added)
        if content in seen:
            found.append(f"{word}: the same entry is there twice")
        seen.add(content)
    found += problems_of_all(root, entries)
    if found:
        raise SystemExit("\n".join([*found[:50], f"{len(found)} problems in eng-ita.tei"]))
    return len(entries), edition[1]


def archive(tei):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for file in sorted(SOURCE.iterdir()):
            if not file.is_file() or file.name.startswith("."):
                continue
            data = (tei if file.name == "eng-ita.tei" else file).read_bytes()
            # No date and no owner: only what the files say changes the sum.
            info = tarfile.TarInfo(f"{SOURCE.name}/{file.name}")
            info.size, info.mode = len(data), 0o644
            tar.addfile(info, io.BytesIO(data))
    return lzma.compress(out.getvalue(), preset=6)


def main():
    global SOURCE
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=pathlib.Path, nargs="?")
    parser.add_argument("--check", action="store_true", help="make nothing")
    parser.add_argument("--tei", type=pathlib.Path, default=SOURCE / "eng-ita.tei", help="another file in place of the repository's")
    parser.add_argument("--source", type=pathlib.Path, help="where the schema and the licence are, if not beside this script")
    options = parser.parse_args()
    if options.source:
        SOURCE = options.source
        if options.tei == parser.get_default("tei"):
            options.tei = SOURCE / "eng-ita.tei"
    if not options.check and not options.folder:
        parser.error("say in which folder")
    entries, edition = check(options.tei.read_bytes())
    check_schema(options.tei)
    print(f"{entries} entries, all well written", file=sys.stderr)
    if options.check:
        return
    data = archive(options.tei)
    found = hashlib.sha256(data).hexdigest()
    options.folder.mkdir(parents=True, exist_ok=True)
    place = options.folder / f"{found[:12]}-pagewords-en-it.src.tar.xz"
    place.write_bytes(data)
    print(json.dumps({"name": place.name, "size": len(data), "checksum": found, "from": FREEDICT.format(edition)}, indent=1))


main()
