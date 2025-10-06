# TechDocMiner

Giải pháp trích xuất và trả lời câu hỏi từ tài liệu PDF kỹ thuật cho Viettel AI Race 2025.

**Tác giả:** Trịnh Hoàng Tú

## Tổng quan

Hệ thống thực hiện 2 nhiệm vụ chính:
- **Task 1 (Extraction):** Trích xuất nội dung từ PDF sang Markdown với image placeholders và HTML tables
- **Task 2 (QA):** Trả lời câu hỏi trắc nghiệm đa đáp án dựa trên nội dung đã trích xuất

## Cấu trúc dự án

```
TechDocMiner/
├── main.py              # Source code chính
├── requirements.txt     # Dependencies
├── training_input.zip   # Training data
├── public_test_input.zip
└── README.md
```

## Cài đặt

```bash
pip install -r requirements.txt
```

**Lưu ý:** PyMuPDF (`pymupdf==1.24.9`) được ưu tiên sử dụng. Nếu cài không được, hệ thống sẽ fallback sang `pdfplumber`.

## Sử dụng

### Task 1: Trích xuất dữ liệu

```bash
python main.py --task extract --in training_input.zip --out training_output.zip
```

### Task 2: Trích xuất + Trả lời câu hỏi

```bash
python main.py --task qa --in training_input.zip --out training_output.zip
```

### Public Test

```bash
python main.py --task qa --in public_test_input.zip --out public_test_output.zip
```

## Output Format

File `answer.md` trong ZIP output có cấu trúc:

```markdown
### TASK EXTRACT

# ===== Document.pdf =====

# Document
[Nội dung với |<image_n>| placeholders]

<table>
<tr><th>Header</th></tr>
<tr><td>Data</td></tr>
</table>

### TASK QA
NUM_QUESTIONS: 10
ANSWERS:
- A,B
- C
- A,D
```

Mỗi thư mục PDF có:
- `main.md` - nội dung trích xuất
- `images/` - hình ảnh từ PDF

## Tính năng

### Extraction
- ✅ Tự động loại bỏ header/footer lặp lại
- ✅ Sửa lỗi OCR phổ biến (IoT, năm, ký tự số)
- ✅ Gộp dòng ngắt thông minh
- ✅ Normalize space theo chuẩn READoc
- ✅ Image placeholder: `|<image_n>|`
- ✅ HTML tables

### QA
- ✅ TF-IDF với char n-grams (3-5)
- ✅ Cosine similarity matching
- ✅ Hỗ trợ đa đáp án

## Phương pháp

### Text Extraction
- **PyMuPDF:** Text và image extraction chính
- **pdfplumber:** Fallback + table extraction

### OCR Error Correction
- `c6` → `có`, `n6` → `nó`, `d6` → `đó`
- `Io T` → `IoT`
- `2GG3` → `2003`, `2Gi6` → `2016`
- Gộp từ bị dính: `phát triểndựa` → `phát triển dựa`

### Question Answering
- Simple keyword-based indexing
- TF-IDF vectorization với char n-grams
- Top-2 answers selection dựa trên cosine similarity

## Dependencies

```
pymupdf==1.24.9
pdfplumber>=0.11
scikit-learn>=1.5
markdownify>=0.12
```

Xem đầy đủ trong `requirements.txt`.

## Giới hạn

- Chưa sử dụng LLM/embedding models để tăng độ chính xác QA
- OCR error fixing dựa trên rules đơn giản
- Retrieval chưa tối ưu cho câu hỏi phức tạp

## License

Dự án phát triển cho Viettel AI Race 2025.

---

**Contact:** Trịnh Hoàng Tú

