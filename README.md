# PageWords dictionaries

The files that the PageWords app downloads to make its dictionaries. They are in the release `dictionaries`.

## English into Italian

`eng-ita/eng-ita.tei` is the whole dictionary, and the only file to change. It is a fork of [FreeDict's](https://freedict.org) `eng-ita` 2026.12.07, which is made by [WikDict](https://www.wikdict.com) from [Wiktionary](https://www.wiktionary.org). It has more words and more meanings. Many were written with the help of an AI: a mistake can be reported in the issues.

It is in TEI, a kind of XML. An entry is a word with one part of speech:

```xml
<entry><form><orth>wild</orth></form><gramGrp><pos>adj</pos></gramGrp><sense><cit type="trans" xml:lang="it"><quote>tempestoso</quote></cit><sense><def>of the weather</def></sense></sense></entry>
```

`orth` is the word, `pos` the part of speech, each `quote` a translation, `def` what it means in English.

An entry can also have other forms of the word, its level, how common it is, and examples:

```xml
<entry><form><orth>genius</orth></form><form type="inflected"><orth>genii</orth></form><gramGrp><pos>n</pos></gramGrp><usg type="level">B2</usg><usg type="frequency">436</usg><sense><cit type="trans" xml:lang="it"><quote>genio</quote></cit><sense><def>very clever person</def></sense><cit type="example"><lbl>genio</lbl><quote>He thought that he was a genius.</quote><cit type="trans" xml:lang="it"><quote>Pensava di essere un genio.</quote></cit><bibl corresp="#tatoeba">298548 3874067</bibl></cit></sense></entry>
```

- `form type="inflected"` is a form with no entry of its own. Only those that the usual endings don't explain are there: "went", not "walked". A form is under every word it can come from.
- `usg type="level"` goes from A1 to C2, for that part of speech. Without it, the word isn't in the lists.
- `usg type="frequency"` is wordfreq's Zipf scale by 100, all forms together: from 500 a word is very common, under 300 it is rare. 0 means that wordfreq doesn't have it. Without it, nothing can be said.
- `cit type="example"` is in the meaning it shows. `lbl` is the translation it is about, one of those of that meaning. `bibl` says whose it is: `#tatoeba` with the numbers of the two sentences, or `#pagewords`, with nothing in it, for those written for this dictionary.

After a change, this says whether the file is well written:

```sh
scripts/make-archive.py --check
```

With a folder in place of `--check` it also makes the archive for the app, and prints its name, size and checksum. It uploads nothing. Before a release, change what follows `+pagewords.` in `<edition>`. It is the start of the SHA-256 of the file with FreeDict's edition alone:

```sh
sed 's/+pagewords\.[0-9a-z]*//' eng-ita/eng-ita.tei | shasum -a 256 | cut -c1-8
```

To publish it, write its name, size and checksum in `release/list-2.json` and its name in `release/SOURCES-2.md`. When the list changes on `main`, GitHub makes the archive again, checks that it is the same, and uploads it to the release, the list last. `list.json`, in the release, is for older versions of the app: it doesn't change.

### A new edition of FreeDict

The first commit with `eng-ita/` in it is FreeDict's own, not changed in any way. What is new is the difference between that file and the one of the new edition; what is useful is then copied here by hand. The other files of `eng-ita/` are FreeDict's: the schema, the licence.

## Licence

The dictionary is under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), as FreeDict's is: © Wiktionary contributors, Karl Bartel (WikDict) and FreeDict. Nothing in it is copied from a dictionary that isn't free. The entries of PageWords are checked against free sources: Wiktionary (CC BY-SA 4.0), Open English WordNet (CC BY 4.0), MultiWordNet (CC BY 3.0) and ItalWordNet (ODC-By). The other files of the release are copies, each under its own licence.

Some of what is in the entries comes from others. The header of the file names them too:

- Levels from A1 to B2: The CEFR-J Wordlist Version 1.5. Compiled by Yukio Tono, Tokyo University of Foreign Studies. [From Open Language Profiles](https://github.com/openlanguageprofiles/olp-en-cefrj). It is free for any use that names it.
- Levels C1 and C2: Octanove Vocabulary Profile C1/C2 1.0, Octanove Labs ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)), from the same place.
- Frequencies: [wordfreq](https://github.com/rspeer/wordfreq) 3.2, Robyn Speer (CC BY-SA 4.0). The forms of a word are added together.
- Irregular forms: [Open English WordNet](https://en-word.net) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), with others added here.
- Examples and their translations: [Tatoeba](https://tatoeba.org) ([CC BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/)), not changed. Sentence N is at `https://tatoeba.org/sentences/show/N`. Those who wrote them are listed in the header of the file.

`SOURCES.md` says where each file comes from, its licence and what is changed.
