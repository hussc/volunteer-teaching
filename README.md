# Volunteer Teaching: Gaza curriculum data

Data for a website that connects volunteer teachers with students in humanitarian areas, starting with Gaza.
A student picks the lesson they didn't understand. A teacher sees that lesson and the full textbook before
the session.

This repo maps every textbook the Palestinian Ministry of Education publishes for Gaza
(<https://www.moe.edu.ps/gaza/subjects>), grades 1–12 and every grade 11–12 track, down to single lessons.

| | |
|---|---|
| Grade/track/subject combinations | 138 |
| Distinct books (some are shared across tracks) | 107 |
| Lessons | 2,356 |
| Lessons with their own PDF | 2,275 |

## What's here

```
curriculum/
  gaza-lessons.json          flat lesson catalog: one row per lesson, stable ids (load this into the site)
  gaza-topics/               one JSON per grade/track/subject, nested units → lessons
    index.json               list of those files with unit/lesson counts
    <grade or track>/<NN subject>.json
  gaza/                      original PDFs (git-ignored) + manifest.tsv (section, subject, source URL per file)
  gaza-lessons/              (git-ignored) one small PDF per lesson
scripts/
  fetch_gaza_curriculum.py   downloads every PDF from the ministry site into curriculum/gaza/
  build_lessons.py           builds gaza-lessons.json and cuts the per-lesson PDFs
```

### `curriculum/gaza-lessons.json`

One row per lesson. A book used by several tracks appears once, with all its tracks in `tracks`.

```json
{
  "id": "g5-math-u1-l3",
  "book_id": "g5-math",
  "grade": 5,
  "tracks": [],
  "subject": "الرياضيات",
  "subject_en": "Mathematics",
  "language": "ar",
  "pdf": "gaza/الصف الخامس/03 الرياضيات.pdf",
  "source_url": "https://moe.edu.ps/m/4072",
  "unit_number": null, "unit_title": null, "unit_title_en": null,
  "lesson_number": 3,
  "title": "العامل المشترك الأكبر",
  "title_en": "Greatest common factor",
  "start_page": 9, "end_page": 10,
  "summary_ar": "إيجاد العامل المشترك الأكبر (ع.م.أ) لعددين بسرد العوامل أو بالتحليل.",
  "summary_en": "Finding the greatest common factor (GCF) of two numbers by listing factors or by factorisation.",
  "key_ideas_ar": ["..."], "key_ideas_en": ["Common factors", "Finding the GCF", "Word problems"],
  "keywords_ar": ["العامل المشترك الأكبر", "ع.م.أ"], "keywords_en": ["greatest common factor", "GCF", "HCF"],
  "summary_low_confidence": false,
  "lesson_pdf": "gaza-lessons/g5-math-u1-l3.pdf"
}
```

- `start_page` / `end_page` are PDF page indexes (1-based), not the numbers printed in the book. Open the full
  book at a lesson with `<pdf>#page=<start_page>`.
- `pdf` and `lesson_pdf` are paths relative to `curriculum/`. Those files are not in git (see below).
  `source_url` is the ministry's link to the full book.
- `lesson_pdf` is `null` for 81 lessons whose pages are missing from the ministry's files.
- Summaries, key ideas and keywords are in Arabic and English for every lesson, including the English-language
  books (students may search in Arabic).

### IDs

- Book: `g<grade>-<subject>`, plus `-<track>` only when tracks in the same grade use different books,
  e.g. `g11-math-science`, `g11-math-humanities`.
- Lesson: `<book>-u<unit>-l<lesson>`, using the unit's and lesson's position in the book (1-based).
  Units with no named lessons (grades 4 and 7 English) are a single entry: `<book>-u<unit>`.
- Tracks: `science`, `humanities`, `entrepreneurship`, `industrial`, `sharia`, `industrial-drawing`,
  `industrial-science`, `agriculture`, `home-economics`.

**IDs come from positions.** If a lesson is added to or removed from a topic file, the IDs after it in that
book shift. Freeze them before the site stores any student requests that point at lessons.

### `curriculum/gaza-topics/`

The same lessons, nested as `units → lessons`, one file per grade/track/subject, plus book-level details:
`book_title`, `year`, `page_count`, `same_book_as` and `notes` (missing pages, odd structure and so on).
These files are the source `build_lessons.py` reads, so edit titles or summaries here, then rebuild the
catalog. Use `subject_en` from the catalog: in these files it is free text.

## Rebuilding the PDFs

The PDFs aren't in git. They total about 3 GB and are the ministry's copyrighted material (see below).
To get them locally (needs `curl`, Python 3 and Ghostscript, `brew install ghostscript`):

```sh
python3 -I scripts/fetch_gaza_curriculum.py curriculum/gaza   # ~2.2 GB, a few minutes
python3 -I scripts/build_lessons.py curriculum                # cuts curriculum/gaza-lessons/*.pdf, ~3 min
```

`build_lessons.py` also rewrites `gaza-lessons.json`. Use `--no-pdfs` to rebuild only the catalog. Lesson PDFs
are reduced to about 150 dpi (typically about 170 KB each) for students on weak connections. Existing ones are
kept, so delete them to cut them again.

## How the data was made, and how far to trust it

1. `fetch_gaza_curriculum.py` scraped the subjects page and downloaded every PDF (2024 "learning packages",
   الرزم التعليمية, plus some full vocational textbooks).
2. AI agents read each book's table of contents and headings to build units and lessons. They matched each
   lesson to its PDF pages and cleaned the Arabic extraction artefacts. A check found the lesson title on its
   start page for 91% of lessons. Most misses are in books whose text layer is garbled, where titles were fixed
   by hand.
3. AI agents wrote the summaries from the opening text of each lesson. 135 are flagged
   `summary_low_confidence`: their text was unreadable or missing, so they were written from the title and unit.

**Have an Arabic-speaking teacher review a sample before launch**, starting with:

- Grade 12 Sharia (Fiqh, Hadith, Quran): the text layer is garbled, so titles were rebuilt by hand.
- Grade 12 Entrepreneurship `g12-chemistry-entrepreneurship` (a one-page exam syllabus) and
  `g12-specialization-scope` (a scope sheet with no lesson titles): neither is a textbook.
- Incomplete PDFs, where some lessons have no pages: Grade 12 Industrial Science (Graphic Design, Renewable
  Energy, Web Applications, Car Mechanics), Grade 12 Agriculture (plant production and food processing),
  Grade 12 Home Economics (fashion and clothing), and Grade 12 Sharia Quran.

## Copyright

The textbooks belong to the Palestinian Ministry of Education and are marked "جميع حقوق الطبع محفوظة" (all
rights reserved). This repo holds only derived metadata (structure, page ranges and summaries written for this
project) and links to the ministry's own files. Before hosting copies of the PDFs publicly, get the ministry's
permission or confirm their terms allow it.
