import os, sys, re, csv, shutil, zipfile, tempfile
import html, re
from pathlib import Path

# =============================
# Utils
# =============================

def normalize_space(s: str) -> str:
    """Normalize theo tiêu chí READoc: nhiều space -> 1 space"""
    return re.sub(r"\s+", " ", s or "").strip()

def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)

def list_pdfs(root: Path):
    return sorted([p for p in root.rglob("*.pdf")])

def resolve_input(in_path: Path) -> Path:
    """Nhận vào ZIP hoặc thư mục; trả về thư mục đã giải nén"""
    if in_path.is_dir():
        return in_path
    if in_path.suffix.lower() == ".zip" and in_path.exists():
        tmp = Path(tempfile.mkdtemp(prefix="tdm_in_"))
        with zipfile.ZipFile(in_path, "r") as z:
            z.extractall(tmp)
        return tmp
    raise ValueError(f"Input path invalid: {in_path}")

def find_questions_file(root: Path) -> Path:
    for name in ["question.csv", "training_question.csv"]:
        hit = next((p for p in root.rglob(name)), None)
        if hit is not None:
            return hit
    raise FileNotFoundError(f"Không tìm thấy question.csv trong {root}")

def read_questions(qcsv: Path):
    rows = []
    with open(qcsv, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        for r in reader:
            if not any(r): continue
            q, a, b, c, d = (r + ["", "", "", "", ""])[:5]
            rows.append({"q": q.strip(), "A": a.strip(), "B": b.strip(), "C": c.strip(), "D": d.strip()})
    return rows

# =============================
# Extraction stub
# =============================
from collections import Counter

# --- helpers ---
def _fix_common_ocr_errors(text: str) -> str:
    """Sửa các lỗi OCR phổ biến"""
    # IoT bị tách: "Io T", "Io\nT" -> "IoT"
    text = re.sub(r'Io\s*\n?\s*T\b', 'IoT', text)

    # Năm bị lỗi: "2GG3", "2 GG3", "2Gi6" -> estimate năm đúng
    text = re.sub(r'\b2\s*G[GiIl]\s*([0-9])\b', r'200\1', text)
    text = re.sub(r'\b2\s*[o0]\s*([0-9]{2})\b', r'20\1', text)
    text = re.sub(r'\b20[GiIl]([0-9])\b', r'201\1', text)  # 20Gi6 -> 2016

    # Các ký tự số bị nhầm: c6->có, n6->nó, d6->đó, s6->sót
    text = re.sub(r'\bc6\b', 'có', text)
    text = re.sub(r'\bn6\b', 'nó', text)
    text = re.sub(r'\bd6\b', 'đó', text)
    text = re.sub(r'\bs6\b', 'sót', text)

    # Các ký tự đặc biệt bị nhầm
    text = text.replace('ó', '6')  # "phần ó" -> "phần 6" (nếu context là số)

    # Gộp các reference bị tách: "2018)." thành "2018)."
    text = re.sub(r'(\d{4})\s*\)\s*\.', r'\1).', text)

    # Sửa dấu phẩy, chấm thừa: ".." -> "."
    text = re.sub(r'\.{2,}', '.', text)
    text = re.sub(r',{2,}', ',', text)

    # Fix từ bị dính: "phát triểndựa" -> "phát triển dựa"
    # Thêm space giữa chữ thường + chữ hoa
    text = re.sub(r'([a-zàáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ])([A-ZÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴĐ])', r'\1 \2', text)

    return text

def _unhyphenate(text: str) -> str:
    # nối từ bị gạch nối ở cuối dòng: "điệ- \nthoại" → "điện thoại"
    text = re.sub(r'(\w+)-\s*\n\s*(\w+)', r'\1\2', text)
    # Nối từ tiếng Việt bị tách không có gạch nối
    text = re.sub(r'(\w{2,})\s*\n\s*([a-zàáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]{2,})', r'\1\2', text)
    return text

def _kill_bars(text: str) -> str:
    # xóa dòng chỉ chứa | hoặc ||, và dọn " || " lẫn trong câu
    text = re.sub(r'^\s*\|{1,}\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'\s*\|{2,}\s*', ' ', text)  # inline double bars
    return text

def _clean_text_block(t: str) -> str:
    t = _unhyphenate(t)
    t = _kill_bars(t)
    t = _fix_common_ocr_errors(t)  # Fix OCR errors
    t = _merge_wrapped_lines(t)
    # gỡ các mã header phổ biến xuất hiện lặp lại
    t = re.sub(r'\bTD\d{3,}\b', '', t)
    t = re.sub(r'\bVIETTEL AI RACE\s+TD\d{3,}\b', '', t, flags=re.I)
    t = re.sub(r'\bVIETTEL\s+AI\s+RACE\b', '', t, flags=re.I)
    # Normalize space theo READoc
    t = normalize_space(t)
    return t

def _merge_wrapped_lines(text: str) -> str:
    # gộp các dòng ngắn thành đoạn văn, thông minh hơn
    text = text.replace('\r', '')
    lines = [l.strip() for l in text.split('\n')]
    out, buf = [], []

    for i, l in enumerate(lines):
        if not l:
            if buf:
                out.append(' '.join(buf))
                buf = []
            out.append('')
        elif re.match(r'^\s*[-•●]\s+', l):  # bullet giữ riêng dòng
            if buf:
                out.append(' '.join(buf))
                buf = []
            out.append(l)
        elif re.match(r'^\d+\.', l):  # numbered list
            if buf:
                out.append(' '.join(buf))
                buf = []
            out.append(l)
        elif re.match(r'^#+\s+', l):  # markdown heading
            if buf:
                out.append(' '.join(buf))
                buf = []
            out.append(l)
        else:
            # Nếu dòng trước kết thúc bằng dấu câu -> tách đoạn
            if buf and buf[-1] and buf[-1][-1] in '.!?:':
                # Check xem dòng tiếp có bắt đầu bằng chữ hoa không
                if l and l[0].isupper():
                    out.append(' '.join(buf))
                    buf = [l]
                else:
                    buf.append(l)
            else:
                buf.append(l)

    if buf:
        out.append(' '.join(buf))

    return '\n'.join(out)

def _detect_repeated_lines(pages_text: list, min_ratio: float = 0.3) -> set:
    """Phát hiện các dòng lặp lại trên nhiều trang (header/footer)"""
    line_counts = Counter()
    for page_text in pages_text:
        lines = set(l.strip() for l in page_text.split('\n') if l.strip())
        for line in lines:
            if len(line) > 5:  # chỉ xét dòng có độ dài hợp lý
                line_counts[line] += 1

    # Nếu xuất hiện trên >= min_ratio * số trang -> là header/footer
    threshold = max(2, int(len(pages_text) * min_ratio))
    repeated = {line for line, count in line_counts.items() if count >= threshold}
    return repeated

def _dedupe_paragraphs(paras: list, limit_keep: int = 20000) -> list:
    """Loại bỏ các đoạn văn trùng lặp, giữ lại đoạn đầu tiên"""
    seen = set()
    out = []
    for p in paras:
        # Normalize để so sánh
        key = normalize_space(p)[:limit_keep]
        if key and key not in seen:
            seen.add(key)
            out.append(p)
    return out

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except Exception:
    HAS_PYMUPDF = False
import pdfplumber
from markdownify import markdownify as md

def extract_pdf_to_md(pdf_path: Path, out_dir: Path):
    ensure_dir(out_dir)
    img_dir = out_dir / "images"
    ensure_dir(img_dir)
    md_path = out_dir / "main.md"

    content_paras = [f"# {pdf_path.stem}", ""]

    if HAS_PYMUPDF:
        doc = fitz.open(pdf_path)
        # 1) lấy text thô từng trang để phát hiện header/footer lặp
        raw_pages = []
        for page in doc:
            raw_pages.append(page.get_text("text"))
        repeated_lines = _detect_repeated_lines(raw_pages)

        img_count = 0
        for i, page in enumerate(doc):
            raw = page.get_text("text")
            # bỏ header/footer
            kept_lines = []
            for l in raw.split('\n'):
                ls = l.strip()
                if not ls:
                    kept_lines.append('')
                    continue
                if ls in repeated_lines:
                    continue
                kept_lines.append(ls)

            cleaned = _clean_text_block('\n'.join(kept_lines))
            if cleaned:
                content_paras.append(cleaned)

            # ảnh → placeholder theo format BTC: |<image_n>|
            for img in page.get_images(full=True):
                xref = img[0]
                base = doc.extract_image(xref)
                ext = base.get("ext", "png")
                img_count += 1
                name = f"image_{img_count}.{ext}"
                (img_dir / name).write_bytes(base["image"])
                content_paras.append(f"|<image_{img_count}>|")

    else:
        # Fallback: pdfplumber text + tables
        with pdfplumber.open(pdf_path) as pdf:
            raw_pages = [(p.extract_text() or "") for p in pdf.pages]
            repeated_lines = _detect_repeated_lines(raw_pages)

            img_count = 0
            for page in pdf.pages:
                raw = page.extract_text() or ""
                kept = []
                for l in raw.split('\n'):
                    ls = l.strip()
                    if not ls:
                        kept.append('')
                        continue
                    if ls in repeated_lines:
                        continue
                    kept.append(ls)
                text_clean = _clean_text_block('\n'.join(kept))
                if text_clean:
                    content_paras.append(text_clean)

                # tables - convert to HTML format theo yêu cầu BTC
                tables = page.extract_tables() or []
                for tb in tables:
                    if not tb or not any(tb):
                        continue
                    html_rows = ["<table>"]
                    for idx, row in enumerate(tb):
                        cells = [normalize_space(c or "") for c in row]
                        if idx == 0:
                            # Header row
                            html_rows.append("<tr>")
                            for cell in cells:
                                html_rows.append(f"<th>{cell}</th>")
                            html_rows.append("</tr>")
                        else:
                            # Data row
                            html_rows.append("<tr>")
                            for cell in cells:
                                html_rows.append(f"<td>{cell}</td>")
                            html_rows.append("</tr>")
                    html_rows.append("</table>")
                    content_paras.append("\n".join(html_rows))

                # Extract images from pdfplumber if available
                try:
                    if hasattr(page, 'images'):
                        for img in page.images:
                            img_count += 1
                            content_paras.append(f"|<image_{img_count}>|")
                except:
                    pass

    # Dedupe + nối
    content_paras = _dedupe_paragraphs([p for p in content_paras if p])
    md_text = "\n\n".join(content_paras)
    md_path.write_text(md_text, encoding="utf-8")
    normalize_markdown(md_path)
    return md_path


def normalize_markdown(md_path: Path):
    """Normalize theo tiêu chí READoc evaluation"""
    text = md_path.read_text(encoding="utf-8")

    # Fix OCR errors một lần nữa
    text = _fix_common_ocr_errors(text)

    # Bỏ ký hiệu phân tách lỗi
    text = text.replace("||", " ")

    # Normalize multiple spaces thành single space (READoc requirement)
    text = normalize_space(text)

    # Đảm bảo các đoạn văn tách biệt
    text = re.sub(r'\n{3,}', '\n\n', text)

    md_path.write_text(text.strip(), encoding="utf-8")


# =============================
# Index + retrieval stub
# =============================

class SimpleIndexer:
    def __init__(self):
        self.docs = []  # (doc_id, text)
    def add_md(self, doc_id: str, md_path: Path):
        text = md_path.read_text(encoding="utf-8")
        self.docs.append((doc_id, text))
    def search(self, query: str, topk: int = 5):
        q = (query or "").lower().strip()
        if not q:
            return [(0, did, txt) for did, txt in self.docs[:topk]]
        scored = []
        for doc_id, text in self.docs:
            t = text.lower()
            score = t.count(q)
            if score == 0:
                # backup: đếm trùng từ (rất rất là thô nhưng tránh 0 hếtt)
                words = [w for w in re.findall(r"\w+", q) if len(w) > 2]
                score = sum(t.count(w) for w in words)
            if score:
                scored.append((score, doc_id, text))
        if not scored and self.docs:
            # đảm bảo có ít nhất 1 doc
            scored = [(0, self.docs[0][0], self.docs[0][1])]
        scored.sort(reverse=True)
        return scored[:topk]

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from difflib import SequenceMatcher

def _clean_minimal(s: str) -> str:
    s = (s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s

def score_options(evidence_text: str, qrow: dict):

    opts = ["A","B","C","D"]
    ev = _clean_minimal(evidence_text)
    cand_map = {o: _clean_minimal(qrow.get(o, "")) for o in opts}
    cand_texts = [cand_map[o] for o in opts if cand_map[o]]

    # nếu mọi thứ đều rỗng → chọn A cho qua
    if not ev and not cand_texts:
        return ["A"]

    # Ensure corpus không rỗng
    corpus = [ev if ev else "x"]  # dummy token tránh empty
    if cand_texts:
        corpus += cand_texts
    else:
        return ["A"]

    try:
        # char-ngrams chống stopword, hợp ngôn ngữ lẫn kí tự
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5), min_df=1, max_features=30000)
        if not any(corpus) or all(len(t.strip()) == 0 for t in corpus):
            return ["A"]  # FIX BUG: trả về ["A"] thay vì [0]

        X = vec.fit_transform(corpus)
        sims = cosine_similarity(X[0:1], X[1:]).ravel()
        ranked = sorted(zip(sims, [o for o in opts if cand_map[o]]), reverse=True)
        picks = [o for _, o in ranked[:2]] or ["A"]
        return picks
    except Exception:
        # Fallback diff ratio, vẫn chọn top-2
        scores = []
        for o in opts:
            c = cand_map[o]
            if not c:
                continue
            ratio = SequenceMatcher(None, ev, c).ratio()
            scores.append((ratio, o))
        scores.sort(reverse=True)
        return [o for _, o in scores[:2]] or ["A"]

# =============================
# Build answer.md
# =============================

def start_task_extract(answer_md: Path):
    answer_md.write_text("### TASK EXTRACT\n", encoding="utf-8")

def append_pdf_block(answer_md: Path, pdf_name: str, md_path: Path):
    with answer_md.open("a", encoding="utf-8") as out:
        out.write(f"\n\n# ===== {pdf_name} =====\n\n")
        out.write(md_path.read_text(encoding="utf-8"))
        out.write("\n")

def append_task_qa(answer_md: Path, all_preds: list):
    with answer_md.open("a", encoding="utf-8") as out:
        out.write("\n### TASK QA\n")
        out.write(f"NUM_QUESTIONS: {len(all_preds)}\n")
        out.write("ANSWERS:\n")
        for picks in all_preds:
            out.write(f"- {','.join(picks)}\n")

# =============================
# Pipeline: Extraction + QA
# =============================

def run_extract(in_loc: Path, out_zip: Path):
    in_dir = resolve_input(in_loc)
    pdfs = list_pdfs(in_dir)
    out_root = Path("build_extract")
    if out_root.exists(): shutil.rmtree(out_root)
    out_root.mkdir()

    answer_md = out_root / "answer.md"
    start_task_extract(answer_md)

    for pdf in pdfs:
        sub = out_root / pdf.stem
        md_path = extract_pdf_to_md(pdf, sub)
        append_pdf_block(answer_md, pdf.name, md_path)

    # Tạo ZIP file với cấu trúc đúng format BTC
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(answer_md, arcname="answer.md")
        for pdf in pdfs:
            base = pdf.stem
            sub_dir = out_root / base
            if sub_dir.exists():
                # main.md
                main_md = sub_dir / "main.md"
                if main_md.exists():
                    z.write(main_md, arcname=f"{base}/main.md")
                # images folder
                img_dir = sub_dir / "images"
                if img_dir.exists():
                    for img_file in img_dir.iterdir():
                        if img_file.is_file():
                            z.write(img_file, arcname=f"{base}/images/{img_file.name}")

def run_qa(in_loc: Path, out_zip: Path):
    in_dir = resolve_input(in_loc)
    run_extract(in_dir, out_zip)  # rebuild extraction content

    out_root = Path("build_extract")
    answer_md = out_root / "answer.md"

    # Index các md
    idx = SimpleIndexer()
    for d in out_root.iterdir():
        if d.is_dir():
            mdp = d / "main.md"
            if mdp.exists():
                idx.add_md(d.name, mdp)

    qcsv = find_questions_file(in_dir)
    rows = read_questions(qcsv)

    preds = []
    for r in rows:
        hits = idx.search(r["q"], topk=5)
        evidence = r["q"] + "\n" + ("\n\n".join([h[2] for h in hits]) if hits else "")
        # cắt bớt để tránh TF-IDF ăn RAM
        if len(evidence) > 20000:
            evidence = evidence[:20000]
        picks = score_options(evidence, r)
        preds.append(picks)

    append_task_qa(answer_md, preds)

    # Tạo ZIP file với cấu trúc đúng format BTC
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(answer_md, arcname="answer.md")
        for d in out_root.iterdir():
            if d.is_dir():
                main_md = d / "main.md"
                if main_md.exists():
                    z.write(main_md, arcname=f"{d.name}/main.md")
                img_dir = d / "images"
                if img_dir.exists():
                    for img_file in img_dir.iterdir():
                        if img_file.is_file():
                            z.write(img_file, arcname=f"{d.name}/images/{img_file.name}")
        # Nộp kèm main.py như yêu cầu BTC
        z.write(Path(__file__), arcname="main.py")

# =============================
# Main
# =============================

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["extract","qa"], required=True)
    ap.add_argument("--in", dest="in_path", required=True)
    ap.add_argument("--out", dest="out_zip", required=True)
    args = ap.parse_args()

    in_path = Path(args.in_path)
    out_zip = Path(args.out_zip)

    if args.task == "extract":
        run_extract(in_path, out_zip)
    else:
        run_qa(in_path, out_zip)

if __name__ == "__main__":
    main()
