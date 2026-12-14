# Google style rules for `document-reviewer-reader`

The rules of the Google developer documentation style guide that
`document-reviewer-reader` applies where
[1.5](../docs/1.5-writing-documents.md) is silent, condensed from the pages
the reviewer uses most, so a review needs the network only for a rule this file
lacks. **1.5 wins wherever the two differ**: a rule that 1.5 overrules is
marked *1.5 differs* and is never applied as Google states it. How the reviewer
uses this file and the live guide is in its
[agent file](agents/document-reviewer-reader.md#read-first).

## Attribution

Adapted from the [Google developer documentation style guide](https://developers.google.com/style)
by Google, used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Condensed, reworded and selected; British spelling. Not endorsed by Google.

The pages were read on 2026-12-14. Each is under
`https://developers.google.com/style/<page>`, and the date is the page's "Last
updated" line:

| Page | Last updated |
| --- | --- |
| `highlights` | 2026-10-09 |
| `voice` | 2024-10-15 |
| `tense` | 2024-10-15 |
| `person` | 2025-04-10 |
| `tone` | 2026-05-27 |
| `clause-order`, `sentence-structure` (the same text) | 2024-10-15 |
| `abbreviations` | 2025-12-01 |
| `numbers` | 2026-04-17 |
| `link-text` | 2026-10-09 |
| `capitalization` | 2025-04-02 |
| `headings` | 2026-06-08 |
| `lists` | 2026-10-27 |
| `tables` | 2025-03-21 |
| `text-formatting` | 2026-01-20 |
| `code-in-text` | 2026-10-09 |
| `inclusive-documentation` | 2026-10-26 |
| `accessibility` | 2026-10-09 |
| `word-list` | 2026-11-19 |

## Active voice

Source: [voice](https://developers.google.com/style/voice)

- Make the doer the subject, so the reader sees who acts. Yes: "Send a query to
  the service. The server sends an acknowledgment." No: "The service is
  queried, and an acknowledgment is sent."
- Passive is fine to stress the object ("The file is saved."), to play down
  the actor ("Over 50 conflicts were found in the file.") or where the actor is
  irrelevant to the reader.

## Present tense

Source: [tense](https://developers.google.com/style/tense)

- Describe general behaviour in the present. Yes: "The server sends an
  acknowledgment." No: "The server will send an acknowledgment."
- *Will* is fine for an action that really happens later ("The file will be
  archived the next time the backup runs"), never for a feature after the next
  release.
- Avoid the hypothetical *would*. Yes: "If you send an unsubscribe message, the
  server removes you from the list."

## Second person and first person

Source: [person](https://developers.google.com/style/person)

- Address the reader as *you*, not *we*, *our* or *us*; use *user* only for the
  user of the software the reader is building. An instruction is imperative,
  with the *you* implied.
- Use the third person for what the software or an end user does.
- Name the reader once, early, and keep to that reader: 1.5 differs, see
  [1.5 *Roles by name*](../docs/1.5-writing-documents.md#roles-by-name), as
  several roles read one document.
- *We* for the organisation as author: 1.5 differs, see
  [1.5 *Avoid we*](../docs/1.5-writing-documents.md#avoid-we) and
  [*Roles by name*](../docs/1.5-writing-documents.md#roles-by-name).

## Tone

Sources: [tone](https://developers.google.com/style/tone) and
[highlights](https://developers.google.com/style/highlights)

- Be conversational, friendly and respectful, without slang or frivolity; the
  reader may be in a hurry, so information comes first.
- Avoid jargon, buzzwords, cliches, culture-specific references, internet
  slang (*tl;dr*, *ymmv*), exclamation marks and *let's*.
- Do not pre-announce, and cut filler such as *please note* and *at this
  time*.
- Avoid *simply*, *it's easy* and *quickly* in a procedure.
- Vary sentence openings, and avoid choppy or long-winded sentences.
- Contractions, which Google uses, and dashes: 1.5 differs, see
  [1.5 *Contractions*](../docs/1.5-writing-documents.md#contractions) and
  [*Dashes*](../docs/1.5-writing-documents.md#dashes).

## Clause order

Source: [clause-order](https://developers.google.com/style/clause-order)

- Put the circumstance, condition or goal before the instruction, so the reader
  can skip an instruction that does not apply. Yes: "To delete the entire
  document, click Delete." No: "Click Delete if you want to delete the entire
  document."
- Yes: "For more information, see …". No: "See … for more information."

## Abbreviations

Source: [abbreviations](https://developers.google.com/style/abbreviations)

- Use an abbreviation only where it saves the reader time, and not for a term
  outside the document's main topic.
- Spell out an unfamiliar abbreviation at first use, with the abbreviation in
  parentheses and both in italics, then use the abbreviation alone. Spelling
  out is unnecessary for ones such as API, URL, HTML, PDF and units.
- Lower-case the long form unless it is a proper noun: "data manipulation
  language (DML)".
- A single use needs no abbreviation. In a heading, abbreviate and spell out in
  the first paragraph after it.
- Do not use *i.e.* or *e.g.* (see *Word list*), internet slang or
  abbreviations as verbs ("use SSH to log in", not "ssh into"). Spell out
  symbols that stand for words: "10 times faster", not "10x faster".
- A short form spoken as a word (*app*, *demo*) is not an abbreviation and
  takes no full stop. No full stops in acronyms or initialisms.

## Numbers

Source: [numbers](https://developers.google.com/style/numbers)

- Spell out zero to nine and a number that starts a sentence; use numerals from
  10. Spell out ordinals ("first", not "1st").
- Numerals always for version numbers, technical quantities (6 queries per
  second), steps and chapters, prices, percentages (40%), measurements,
  decimals, negative numbers, ranges and dimensions (192x192).
- A number below 10 sharing a sentence with one above 9 takes a numeral: "15
  options but 6 of them".
- A number followed by a numeral is a word: "fifteen 100,000-byte files".
- Commas separate groups of three digits from four digits up (1,532,784); a
  full stop is the decimal point; a decimal below one has a leading zero
  (0.3).
- Prefer decimals to fractions (0.75). Ranges take a hyphen, no spaces:
  "2012-2016".
- Avoid Roman numerals, except for sub-steps.

## Link text

Source: [link-text](https://developers.google.com/style/link-text)

- Link selectively: define a term or give a couple of steps in place rather
  than send the reader away, and do not repeat a link to one destination on a
  page unless it is a section link, the page is very long or the page has
  several entry points.
- Link text is a short, unique phrase, or the exact page title, that makes
  sense out of context, with the important words first. Not "click here", "this
  document" or a bare URL.
- Introduce a separate cross-reference as "For more information, see …" or
  "For more information about …, see …"; *see*, not *on*.
- Where the text has an abbreviation in parentheses, put both in the link text.
- Say so where a link downloads a file, opens an email, jumps within the same
  page or opens a new tab. Do not force a new tab.
- Punctuation and quotation marks go outside the link text.
- A linked cross-reference takes no quotation marks. An unlinked reference to a
  section takes quotation marks: 1.5 differs, see
  [1.5 *Italics and capitals*](../docs/1.5-writing-documents.md#italics-and-capitals),
  where a cited heading is in italics.
- Number as link text: 1.5 differs, see
  [1.5 *Document numbers as link text*](../docs/1.5-writing-documents.md#document-numbers-as-link-text).

## Capitalisation

Source: [capitalization](https://developers.google.com/style/capitalization)

- Capitalise only where there is a reason. Do not rely on capitalisation to
  carry meaning, and avoid all capitals and camel case except in official
  names, code and abbreviations that are always capitalised.
- Titles, headings, captions, image labels, list items and table cells are in
  sentence case, with no full stop at the end of a title or heading. A
  reference to the heading of a document that follows the guide is in sentence
  case too; one that does not keeps its own capitals. 1.5 states
  the heading rule itself, with its exceptions: see
  [1.5 *Sentence case, and names as the system shows them*](../docs/1.5-writing-documents.md#sentence-case-and-names-as-the-system-shows-them).
- After a colon, start in lower case unless the text is a proper noun, a
  heading, a quotation or follows a label such as *Note*.
- A hyphenated word starting a heading or sentence capitalises only its first
  element.
- Do not name a casing style (*camel case*, *snake case*); describe it and give
  an example.

## Headings and titles

Source: [headings](https://developers.google.com/style/headings)

- A heading for a task starts with a bare infinitive ("Create an instance"); a
  heading for a concept is a noun phrase ("Migration to Google Cloud"). Avoid an
  *-ing* word first ("Transfer data sets", not "Transferring data sets"),
  except established nouns such as *Billing*. A heading that states its rule:
  1.5 differs, see
  [1.5 *Headings name their topic*](../docs/1.5-writing-documents.md#headings-name-their-topic).
- Mark a section only some readers need with an *Optional:* prefix.
- One level-1 heading per page, unique across the set; do not repeat the exact
  page title in a section heading.
- Do not skip levels, leave a heading empty (a heading directly followed by
  another with no text between) or use a heading for its look. A heading
  directly over its first subheading: 1.5 differs, see
  [1.5 *A heading over its first subheading*](../docs/1.5-writing-documents.md#a-heading-over-its-first-subheading).
- No numbers to show sequence, no links, and little punctuation or code in a
  heading; limit abbreviations. Numbers: 1.5 differs, see
  [1.5 *Numbered sections*](../docs/1.5-writing-documents.md#numbered-sections).
- Introduce a group of subsections with "the following sections", not "this
  section" or "these sections".

## Lists

Source: [lists](https://developers.google.com/style/lists)

- A numbered list is for a sequence; a bulleted list for items in no order,
  making clear whether each is required; a description list (or bulleted
  run-in headings) for terms with descriptions. Do not use a list for one item.
  Where the guide sets table against list, a table fits items with three or
  more related pieces of data.
- Introduce a list with a complete sentence, not a partial one that the items
  finish. It ends with a colon, or a full stop where other material follows.
  A list needs none if the heading before it gives the context. A lead-in the
  items finish: 1.5 differs, see
  [1.5 *Lists in lower case, with semicolons*](../docs/1.5-writing-documents.md#lists-in-lower-case-with-semicolons).
- Keep every item in the same grammatical form.
- Start each item with a capital letter. End it with a full stop, except an
  item of one word, with no verb, entirely in code font or entirely a link or
  title. Where punctuation would be inconsistent, rewrite the items in parallel
  form or punctuate them all. Lower case and semicolons: 1.5 differs, see
  [1.5 *Lists in lower case, with semicolons*](../docs/1.5-writing-documents.md#lists-in-lower-case-with-semicolons).
- Give an explanation to every item or to none; a description list does it for
  all. Run-in headings end with a full stop (the description starts with a
  capital) or a colon (the description starts in lower case); no dash.
- In a paragraph, avoid ending a list with *etc.* or *and so on*; introduce
  the list so it reads as not exhaustive. Google separates the items with a
  serial comma: 1.5 differs, see
  [1.5 *Serial comma*](../docs/1.5-writing-documents.md#serial-comma).
- A bold run-in label: see
  [1.5 *Bold run-in labels*](../docs/1.5-writing-documents.md#bold-run-in-labels),
  which sets its form.

## Tables

Source: [tables](https://developers.google.com/style/tables)

- Use a table for items of three or more related pieces of data; a list for
  single units; a description list for pairs. A single column becomes a list;
  never use a table for layout, code or a long one-dimensional list. Avoid a
  table inside a numbered procedure.
- Introduce a table with a complete sentence that says what it is for, and put
  it next to the text that refers to it ("the following table"). Never put a
  table in the middle of a sentence.
- Column headings are in sentence case, concise, without final punctuation;
  headings only in the first row and first column.
- Do not merge cells. Sort rows logically, or alphabetically. Split a long or
  complicated table.
- Never convey new information by an image or symbol alone.

## Text formatting

Source: [text-formatting](https://developers.google.com/style/text-formatting)

- Bold is for UI elements and run-in headings only. A bold lead sentence: 1.5
  differs, see
  [1.5 *Bold lead sentence*](../docs/1.5-writing-documents.md#bold-lead-sentence).
- Use italics sparingly: for a term being defined or introduced, a word used as
  a word, the title of a book or other full-length work, and emphasis if the
  words cannot carry it. Emphasis is never bold or underline. What 1.5 adds
  (cited headings, titles beside issue numbers, placeholders) is in
  [1.5 *Italics and capitals*](../docs/1.5-writing-documents.md#italics-and-capitals).
- Underline only link text.
- Put code, filenames, class and method names, status codes, console output and
  placeholders in code font; a code sample is a code block.
- Do not use an ampersand for *and*, in headings and navigation too, except in
  the name of a UI element.
- Quotation marks and punctuation: 1.5 differs, see
  [1.5 *Quotation marks*](../docs/1.5-writing-documents.md#quotation-marks).

## Code in text

Source: [code-in-text](https://developers.google.com/style/code-in-text)

- Code font shows that text is entered verbatim, where it begins and ends, and
  separates it from the sentence.
- It covers attribute names and values, class, method and function names,
  command output, command-line utility names, data types, database elements,
  element names (without angle brackets), environment variables, filenames,
  extensions and paths, folders, HTTP verbs and status codes, language
  keywords, package names, port numbers, placeholders, query parameters, text
  the reader enters and strings used in commands.
- It does not cover domain names, product, service and organisation names, or
  a URL the reader follows in a browser (best given as a link with descriptive
  text).
- Boolean values are in code font when named as values (`true`), not when the
  text speaks of a condition being true. A utility name is code font; the
  project or product of the same name is not.
- A method name omits its class unless that would be ambiguous. A status code
  is "an HTTP `404 Not Found` status code", not a *response code* or *error
  code*; a range is `2xx`.
- Do not inflect or use a code element as a verb or noun: "send a `POST`
  request", not "`POST` the data"; "the `settings.h` file's …", not
  "`settings.h`'s …".
- No quotation marks round code unless they belong to it. A UI element that
  needs code font takes bold too.

## Dates

Source: [highlights](https://developers.google.com/style/highlights)

- Use an unambiguous date format. The format is
  [1.5 *Dates*](../docs/1.5-writing-documents.md#dates).

## Accessibility and inclusive language

Sources: [accessibility](https://developers.google.com/style/accessibility)
and [inclusive-documentation](https://developers.google.com/style/inclusive-documentation)

- Name a UI element by its label, not by looks, colour or position ("Click
  Save", not "Click the bell icon"). Do not use colour or location alone to
  convey meaning.
- No directional words for a position in a document or the UI (*above*,
  *below*, *right-hand side*); say *earlier*, *preceding*, *later* or
  *following*.
- Link text means something out of context; refer to links with *see*.
- Keep sentences short (under 26 words), put the key point first and avoid
  double negatives ("You can continue without a path", not "A missing path
  does not prevent you from continuing").
- Define abbreviations at first use. Avoid all capitals and camel case where
  possible, and exclamation marks, question marks and semicolons, which
  some screen readers do not read. Semicolons ending list items: 1.5 differs,
  see
  [1.5 *Lists in lower case, with semicolons*](../docs/1.5-writing-documents.md#lists-in-lower-case-with-semicolons).
- Headings follow the hierarchy; every image has alt text (empty if purely
  decorative) and no new information is only in an image or in colour. Use text,
  not an image of text or code.
- A heading is not skipped or left empty; a table is introduced in the text
  before it and has no merged cells. A heading directly over its first
  subheading: 1.5 differs, see
  [1.5 *A heading over its first subheading*](../docs/1.5-writing-documents.md#a-heading-over-its-first-subheading).
- Never force line breaks inside a sentence. A Markdown source line wrapped at
  80 characters renders as one paragraph; where a newline renders as a break, as
  in an issue or pull request body, see
  [1.5 *Wrap prose at 80 characters*](../docs/1.5-writing-documents.md#wrap-prose-at-80-characters).
- Avoid unnecessarily gendered words (*person-hours*, not *man-hours*),
  figurative language and metaphors, ableist words (*crazy*, *insane*,
  *dumb*, *sanity check*, *cripple*), and socially charged terms
  (*blacklist*); write around an established term, naming it once in
  parentheses.
- Do not call people without disabilities *normal* or *healthy*, and avoid
  *suffering from* and *wheelchair-bound*. Choose between person-first
  (*people with disabilities*) and identity-first language by the community's
  own preference.
- Use precise, objective words: not *simple*, *easy*, *quick*, *careful*,
  *thorough* or *proper*, which assume the reader's experience.
- Choose examples with diverse names and places, and avoid US-only references.

## Word list

Source: [word-list](https://developers.google.com/style/word-list)

- **above, below**: do not use for a position in a document or the UI. For
  a document, use *earlier*, *preceding* (for *above*) or *later*, *following*
  (for *below*); for a range of versions, *later* and *earlier*.
- **earlier, later**: use for a range of version numbers: "version 2.2 or
  later", not "or higher" or "2.2+". Also fit a position in a document.
- **following**: needs no noun after it unless the noun adds clarity or
  accessibility ("in the following table"; "do the following:").
- **preceding**: has no entry of its own; the entries for *above* and *earlier*
  name it as the word for an earlier position in a document.
- **e.g., i.e.**: do not use. Write *for example* or *such as*, and *that is*.
  Many readers confuse them.
- **etc.**: avoid, with *and so on* and *and so forth*; write "problems such
  as instability or high latency" or "problems, including …". If used, keep
  the full stop.
- **please**: not in ordinary instructions and never *please note*. Use it only
  to ask permission or forgiveness, such as the reader's inconvenience.
- **simply, simple**: try deleting it; what is simple for you may not be for
  the reader. *Just* is the better word where one approach really is simpler.
- **easy, easily**: try deleting it, for the same reason.
- **just**: avoid, usually a filler that deletes without loss. Where the
  meaning needs it, use *only*, *instead* or *previously*.
- **currently**: avoid, since the present is implied and it hints that the
  product may change. Yes: "Windows is not supported."
- **will**: avoid, and *would* with it; see *Present tense*.
- **should**: generally avoid, as it is ambiguous by definition; the guide's
  page on word choice for recommendations and requirements has the
  alternatives. 1.5 also rules it out for facts: see
  [1.5 *Say what is, not what should be*](../docs/1.5-writing-documents.md#say-what-is-not-what-should-be).
- **may, might, can**: *can* for permission, ability, an optional action or a
  possible outcome; *might* for possibility or an uncertain outcome; *may* only
  for official policy or legal matters. A *may* that grants a permission: 1.5
  differs, see
  [1.5 *Say what is, not what should be*](../docs/1.5-writing-documents.md#say-what-is-not-what-should-be).
- **via**: do not use. Say what is meant.
- **utilize**: do not use for *use*; it is fine only for the amount of a
  resource in use ("CPU utilization").
- **once**: use *after* where *after* is meant.
- **since**: use *because* where *because* is meant, as *since* can mean time.
