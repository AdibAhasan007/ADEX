/** Extract text locally; filenames are never substitutes for document contents. */
export async function extractPdfText(file: File): Promise<string> {
  const [pdfjs, worker, bytes] = await Promise.all([
    import("pdfjs-dist"),
    import("pdfjs-dist/build/pdf.worker.min.mjs?url"),
    new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as ArrayBuffer);
      reader.onerror = () => reject(new Error("Could not read this PDF."));
      reader.onabort = () => reject(new Error("PDF reading was interrupted."));
      reader.readAsArrayBuffer(file);
    }),
  ]);
  pdfjs.GlobalWorkerOptions.workerSrc = worker.default;
  const loading = pdfjs.getDocument({
    data: new Uint8Array(bytes),
    useSystemFonts: true,
    cMapUrl: "/pdfjs/cmaps/",
    cMapPacked: true,
    standardFontDataUrl: "/pdfjs/standard_fonts/",
    wasmUrl: "/pdfjs/wasm/",
  });
  try {
    const document = await loading.promise;
    if (document.numPages > 200)
      throw new Error("Choose a PDF with at most 200 pages for local analysis.");
    const pages: string[] = [];
    let length = 0;
    for (let number = 1; number <= document.numPages; number++) {
      const page = await document.getPage(number);
      try {
        const content = await page.getTextContent();
        const text = content.items.map((item) =>
          "str" in item ? `${item.str}${item.hasEOL ? "\n" : " "}` : "",
        ).join("").trim();
        length += text.length;
        if (length > 120000)
          throw new Error("This PDF is too long for local analysis. Select a shorter document.");
        pages.push(text);
      } finally {
        page.cleanup();
      }
    }
    const text = pages.join("\n\n").trim();
    if (!text) throw new Error("No readable text was found in this PDF. Use OCR Extraction for scanned pages.");
    return text;
  } finally {
    await loading.destroy();
  }
}
