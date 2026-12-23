"""Build the flat lesson catalog and per-lesson PDFs from curriculum/gaza-topics.

Usage: python3 -I build_lessons.py <curriculum_dir> [--no-pdfs]

Reads   <curriculum_dir>/gaza-topics/**/*.json   (one per grade/track/subject)
Writes  <curriculum_dir>/gaza-lessons.json       (one row per lesson, stable ids)
        <curriculum_dir>/gaza-lessons/<id>.pdf    (only that lesson's pages)

Ids: book  g<grade>-<subject>[-<track>]   (track only when a grade has several books for one subject)
     lesson <book>-u<unit#>-l<lesson#>   (positions in the topic file, 1-based; units with no lessons: <book>-u<unit#>)
Requires Ghostscript (gs). Existing lesson PDFs are kept; delete them to re-cut.
"""
import glob
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

TRACKS = {"علمي": "science", "العلوم الإنسانية": "humanities", "ريادة الأعمال": "entrepreneurship",
          "صناعي": "industrial", "الصناعي": "industrial", "شرعي": "sharia",
          "صناعي - الرسم الصناعي": "industrial-drawing", "صناعي - علم الصناعة": "industrial-science",
          "زراعي": "agriculture", "اقتصاد منزلي": "home-economics"}

SUBJECTS = {  # Arabic name on moe.edu.ps -> (slug, English name)
    "الإنتاج النباتي+ التصنيع الغذائي": ("plant-production", "Plant Production & Food Processing"),
    "التربية الإسلامية": ("islamic-ed", "Islamic Education"),
    "التربية المسيحية": ("christian-ed", "Christian Education"),
    "التربية الوطنية": ("national-ed", "National & Life Education"),
    "التصميم الجرافيكي": ("graphic-design", "Graphic Design"),
    "الثقافة العلمية": ("scientific-culture", "Scientific Culture"),
    "الحديث الشريف وعلومه": ("hadith", "Hadith & its Sciences"),
    "الدراسات التاريخية": ("history", "History"),
    "الدراسات الجغرافية": ("geography", "Geography"),
    "الرسم المهني": ("vocational-drawing", "Vocational Drawing"),
    "الرياضيات": ("math", "Mathematics"),
    "الطاقة المتجددة": ("renewable-energy", "Renewable Energy"),
    "طاقة متجددة": ("renewable-energy", "Renewable Energy"),
    "العلوم الحياتية": ("biology", "Biology"),
    "العلوم والحياة": ("science", "Science & Life"),
    "الفقه الإسلامي": ("fiqh", "Islamic Jurisprudence"),
    "الفيزياء": ("physics", "Physics"),
    "القرآن الكريم وعلومه": ("quran", "Quran & its Sciences"),
    "الكترونيات صناعية": ("industrial-electronics", "Industrial Electronics"),
    "الكيمياء": ("chemistry", "Chemistry"),
    "اللغة الإنجليزية": ("english", "English"),
    "اللغة الانجليزية": ("english", "English"),
    "اللغة العربية": ("arabic", "Arabic"),
    "لغتنا الجميلة": ("arabic", "Arabic"),
    "اللغة العربية / المسار المهني": ("arabic-vocational", "Arabic (Vocational)"),
    "اللغة العربية- الأدب والبلاغة": ("arabic-literature", "Arabic: Literature & Rhetoric"),
    "اللغة العربية- المطالعة والقواعد والعروض والتعبير": ("arabic-reading", "Arabic: Reading, Grammar & Composition"),
    "النجارة والديكور": ("carpentry", "Carpentry & Decoration"),
    "انتاج حيواني": ("animal-production", "Animal Production"),
    "تصميم صفحات الويب": ("web", "Web Design"),
    "تطبيقات الويب": ("web", "Web Design"),
    "تطبيقات الهواتف": ("mobile-apps", "Mobile Apps"),
    "تطبيقات الهواتف الذكية": ("mobile-apps", "Mobile Apps"),
    "تكنولوجيا المعلومات": ("it", "Information Technology"),
    "رياضيات مهني": ("math-vocational", "Mathematics (Vocational)"),
    "صيانة حاسوب": ("computer-maintenance", "Computer Maintenance"),
    "علوم مهنية خاصة ازياء وملابس": ("fashion", "Fashion & Clothing"),
    "علوم مهنية خاصة تجميل": ("beauty", "Beauty"),
    "كهرباء استعمال": ("electrical-installation", "Electrical Installation"),
    "كهرباء سيارات": ("auto-electrics", "Auto Electrics"),
    "مباحث التخصص": ("specialization-scope", "Specialization Subjects (scope sheet)"),
    "ميكانيك سيارات": ("auto-mechanics", "Auto Mechanics"),
}

LESSON_FIELDS = ("summary_ar", "summary_en", "key_ideas_ar", "key_ideas_en", "keywords_ar", "keywords_en",
                 "summary_low_confidence")


def load_books(topics_dir):
    """Group topic files that share one PDF into books: {pdf: {"doc": first topic doc, "offers": [(track, subject)]}}."""
    books = {}
    for path in sorted(glob.glob(os.path.join(topics_dir, "**", "*.json"), recursive=True)):
        doc = json.load(open(path, encoding="utf-8"))
        if "units" not in doc:  # index.json
            continue
        key = min([doc["pdf"]] + doc["same_book_as"])
        books.setdefault(key, {"offers": []})["offers"].append(doc)
    rank = list(dict.fromkeys(TRACKS.values()))  # name shared books after science, then humanities, ...
    for b in books.values():
        b["doc"] = min(b["offers"], key=lambda o: rank.index(TRACKS[o["track"]]) if o["track"] else -1)
    return books


def book_ids(books):
    by_subject = {}
    for key, b in books.items():
        d = b["doc"]
        by_subject.setdefault((d["grade"], SUBJECTS[d["subject"]][0]), []).append(key)
    ids = {}
    for (grade, slug), keys in by_subject.items():
        for key in keys:
            track = books[key]["doc"]["track"]
            ids[key] = f"g{grade}-{slug}" + (f"-{TRACKS[track]}" if len(keys) > 1 else "")
    assert len(set(ids.values())) == len(ids), "book id collision"
    return ids


def lesson_rows(book_id, book):
    d = book["doc"]
    base = {"book_id": book_id, "grade": d["grade"],
            "tracks": sorted({TRACKS[o["track"]] for o in book["offers"] if o["track"]}),
            "subject": d["subject"], "subject_en": SUBJECTS[d["subject"]][1], "language": d["language"],
            "pdf": d["pdf"], "source_url": d["source_url"]}
    for ui, u in enumerate(d["units"], 1):
        unit = {"unit_number": u["number"], "unit_title": u["title"], "unit_title_en": u["title_en"]}
        lessons = u["lessons"] or [dict(u, number=None)]  # unit without lessons is itself the pickable topic
        for li, l in enumerate(lessons, 1):
            yield {"id": f"{book_id}-u{ui}" + (f"-l{li}" if u["lessons"] else ""), **base, **unit,
                   "lesson_number": l["number"], "title": l["title"], "title_en": l["title_en"],
                   "start_page": l["start_page"], "end_page": l["end_page"],
                   **{k: l.get(k) for k in LESSON_FIELDS}}


def split_pdf(job):
    """Cut one lesson's pages with Ghostscript; /ebook downsamples images (~150 dpi) for weak connections."""
    pdf, r, out = job
    tmp = out + ".part"
    subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/ebook",
                    f"-dFirstPage={r['start_page']}", f"-dLastPage={r['end_page']}", f"-sOutputFile={tmp}", pdf],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.replace(tmp, out)


def main(cur, pdfs=True):
    books = load_books(os.path.join(cur, "gaza-topics"))
    ids = book_ids(books)
    out_dir = os.path.join(cur, "gaza-lessons")
    os.makedirs(out_dir, exist_ok=True)
    catalog, jobs = [], []
    for key in sorted(books, key=lambda k: ids[k]):
        rows = list(lesson_rows(ids[key], books[key]))
        for r in rows:
            r["lesson_pdf"] = f"gaza-lessons/{r['id']}.pdf" if r["start_page"] else None
            out = os.path.join(cur, r["lesson_pdf"]) if r["lesson_pdf"] else None
            if pdfs and out and not os.path.exists(out):
                jobs.append((os.path.join(cur, r["pdf"]), r, out))
        catalog.extend(rows)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        list(pool.map(split_pdf, jobs))
    catalog.sort(key=lambda r: (r["grade"], r["book_id"]))
    assert len({r["id"] for r in catalog}) == len(catalog), "lesson id collision"
    json.dump(catalog, open(os.path.join(cur, "gaza-lessons.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(ids)} books, {len(catalog)} lessons, {sum(1 for r in catalog if r['lesson_pdf'])} with PDFs")


if __name__ == "__main__":
    main(sys.argv[1], pdfs="--no-pdfs" not in sys.argv)
