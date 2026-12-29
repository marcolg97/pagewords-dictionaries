# PageWords dictionaries

The files that the PageWords app downloads to make its dictionaries. They are in the release `dictionaries`.

## English into Italian

`eng-ita/eng-ita.tei` is the whole dictionary, and the only file to change. It is a fork of [FreeDict's](https://freedict.org) `eng-ita` 2026.12.07, which is made by [WikDict](https://www.wikdict.com) from [Wiktionary](https://www.wiktionary.org). It has more words and more meanings. Many were written with the help of an AI: a mistake can be reported in the issues.

It is in TEI, a kind of XML. An entry is a word with one part of speech:

```xml
<entry><form><orth>wild</orth></form><gramGrp><pos>adj</pos></gramGrp><sense><cit type="trans" xml:lang="it"><quote>tempestoso</quote></cit><sense><def>of the weather</def></sense></sense></entry>
```

`orth` is the word, `pos` the part of speech, each `quote` a translation, `def` what it means in English.

After a change, this says whether the file is well written:

```sh
scripts/make-archive.py --check
```

With a folder in place of `--check` it also makes the archive for the app, and prints its name, size and checksum. It uploads nothing. Before a release, change what follows `+pagewords.` in `<edition>`.

### A new edition of FreeDict

The first commit with `eng-ita/` in it is FreeDict's own, not changed in any way. What is new is the difference between that file and the one of the new edition; what is useful is then copied here by hand. The other files of `eng-ita/` are FreeDict's: the schema, the licence.

## Licence

The dictionary is under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), as FreeDict's is: © Wiktionary contributors, Karl Bartel (WikDict) and FreeDict. Nothing in it is copied from a dictionary that isn't free. The entries of PageWords are checked against free sources: Wiktionary (CC BY-SA 4.0), Open English WordNet (CC BY 4.0), MultiWordNet (CC BY 3.0) and ItalWordNet (ODC-By). The other files of the release are copies, each under its own licence.

`SOURCES.md` says where each file comes from, its licence and what is changed.
