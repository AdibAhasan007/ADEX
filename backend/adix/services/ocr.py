import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List
from PIL import Image


def get_tesseract_binary() -> str | None:
    candidates = [
        "tesseract",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe"),
    ]
    for cand in candidates:
        if shutil.which(cand) or Path(cand).is_file():
            return cand
    return None


def preprocess_image_for_ocr(image_path: Path) -> Path:
    """Preprocesses image (grayscale & contrast threshold) to optimize OCR accuracy."""
    try:
        with Image.open(image_path) as img:
            gray = img.convert("L")
            # Apply binarization / thresholding
            table = [0 if i < 150 else 255 for i in range(256)]
            binary = gray.point(table, "1")
            preprocessed_path = image_path.parent / f"prep_{image_path.name}.png"
            binary.save(preprocessed_path)
            return preprocessed_path
    except Exception:
        return image_path


def run_tesseract_on_image(image_path: Path, lang: str = "eng+ben") -> Dict[str, Any]:
    tess_bin = get_tesseract_binary()
    if not tess_bin:
        raise RuntimeError("Tesseract OCR binary not found. Install from UB-Mannheim or winget install UB-Mannheim.TesseractOCR.")

    # Check available languages
    # If Bengali is requested and installed, use eng+ben
    with tempfile.TemporaryDirectory() as tmp_dir:
        output_base = Path(tmp_dir) / "ocr_output"
        cmd = [
            tess_bin,
            str(image_path.resolve()),
            str(output_base.resolve()),
            "-l",
            lang,
            "--psm",
            "3",  # Fully automatic page segmentation
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        output_txt_file = Path(f"{output_base}.txt")
        if output_txt_file.is_file():
            text = output_txt_file.read_text(encoding="utf-8", errors="replace").strip()
            words = len(text.split()) if text else 0
            return {
                "text": text,
                "word_count": words,
                "stderr": proc.stderr,
            }
        else:
            return {
                "text": "",
                "word_count": 0,
                "stderr": proc.stderr or "No text detected.",
            }


def extract_text_from_pdf_pages(pdf_path: Path, lang: str = "eng+ben") -> List[Dict[str, Any]]:
    """Extracts text from PDF. Uses pypdf if available, or renders/extracts embedded images for OCR."""
    pages_results: List[Dict[str, Any]] = []

    # First attempt pypdf text extraction (digital PDF)
    try:
        import pypdf

        reader = pypdf.PdfReader(str(pdf_path))
        for idx, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            # If digital text exists, record it
            if len(page_text.strip()) > 30:
                pages_results.append({
                    "page_number": idx + 1,
                    "text": page_text.strip(),
                    "word_count": len(page_text.split()),
                    "extraction_method": "pdf_text_layer",
                })
            else:
                # Scanned page - extract images and run OCR
                scanned_text = ""
                with tempfile.TemporaryDirectory() as img_tmp:
                    for img_idx, img_obj in enumerate(page.images):
                        img_file = Path(img_tmp) / f"page_{idx}_img_{img_idx}.png"
                        with open(img_file, "wb") as f:
                            f.write(img_obj.data)
                        prep_img = preprocess_image_for_ocr(img_file)
                        res = run_tesseract_on_image(prep_img, lang=lang)
                        if res["text"]:
                            scanned_text += res["text"] + "\n\n"
                pages_results.append({
                    "page_number": idx + 1,
                    "text": scanned_text.strip() or "[No text or image recognized on this page]",
                    "word_count": len(scanned_text.split()),
                    "extraction_method": "scanned_image_ocr",
                })
    except Exception as e:
        # Fallback if pypdf fails
        pages_results.append({
            "page_number": 1,
            "text": f"Error parsing PDF structure: {e}",
            "word_count": 0,
            "extraction_method": "error",
        })

    return pages_results


def perform_document_ocr(file_path: Path, lang: str = "eng+ben") -> Dict[str, Any]:
    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = file_path.suffix.lower()
    tess_bin = get_tesseract_binary()

    if ext == ".pdf":
        pages = extract_text_from_pdf_pages(file_path, lang=lang)
        combined = "\n\n--- Page Break ---\n\n".join(p["text"] for p in pages if p["text"])
        total_words = sum(p["word_count"] for p in pages)
        return {
            "success": True,
            "filename": file_path.name,
            "file_type": "pdf",
            "total_pages": len(pages),
            "total_words": total_words,
            "combined_text": combined,
            "pages": pages,
            "engine": f"Tesseract OCR ({tess_bin or 'Native Layer'})",
            "language": lang,
        }
    elif ext in [".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"]:
        prep_path = preprocess_image_for_ocr(file_path)
        res = run_tesseract_on_image(prep_path, lang=lang)
        return {
            "success": True,
            "filename": file_path.name,
            "file_type": "image",
            "total_pages": 1,
            "total_words": res["word_count"],
            "combined_text": res["text"],
            "pages": [{"page_number": 1, "text": res["text"], "word_count": res["word_count"]}],
            "engine": f"Tesseract OCR ({tess_bin})",
            "language": lang,
        }
    else:
        raise ValueError(f"Unsupported document format for OCR: {ext}. Supported: PDF, PNG, JPG, BMP, TIFF, WebP.")
