import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type {
  PDFDocumentLoadingTask,
  PDFDocumentProxy,
  RenderTask,
} from "pdfjs-dist";

export function PdfPreview({ file }: { file: File }) {
  const [document, setDocument] = useState<PDFDocumentProxy | null>(null);
  const [page, setPage] = useState(1);
  const [rendering, setRendering] = useState(true);
  const [error, setError] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    let disposed = false;
    let loading: PDFDocumentLoadingTask | undefined;
    async function load() {
      try {
        if (typeof Worker === "undefined")
          throw new Error("PDF preview requires browser worker support.");
        const [pdfjs, worker] = await Promise.all([
          import("pdfjs-dist"),
          import("pdfjs-dist/build/pdf.worker.min.mjs?url"),
        ]);
        if (disposed) return;
        pdfjs.GlobalWorkerOptions.workerSrc = worker.default;
        const bytes = await file.arrayBuffer();
        if (disposed) return;
        loading = pdfjs.getDocument({
          data: new Uint8Array(bytes),
          useSystemFonts: true,
          cMapUrl: "/pdfjs/cmaps/",
          cMapPacked: true,
          standardFontDataUrl: "/pdfjs/standard_fonts/",
          wasmUrl: "/pdfjs/wasm/",
        });
        const value = await loading.promise;
        if (!disposed) setDocument(value);
      } catch {
        if (!disposed)
          setError(
            "Could not render this PDF. It may be damaged, encrypted or unsupported.",
          );
      }
    }
    void load();
    return () => {
      disposed = true;
      void loading?.destroy();
    };
  }, [file]);
  useEffect(() => {
    if (!document) return;
    let disposed = false;
    let task: RenderTask | undefined;
    setRendering(true);
    async function draw() {
      try {
        const pdfPage = await document!.getPage(page);
        if (disposed || !canvas.current) return;
        const natural = pdfPage.getViewport({ scale: 1 });
        // Bound the bitmap even for a PDF with an unusually large page box.
        const scale = Math.min(
          1.5,
          1600 / natural.width,
          2200 / natural.height,
        );
        const viewport = pdfPage.getViewport({ scale });
        canvas.current.width = viewport.width;
        canvas.current.height = viewport.height;
        task = pdfPage.render({ canvas: canvas.current, viewport });
        await task.promise;
        if (!disposed) setRendering(false);
      } catch {
        if (!disposed) setError("Could not render this PDF page.");
      }
    }
    void draw();
    return () => {
      disposed = true;
      task?.cancel();
    };
  }, [document, page]);
  return (
    <section
      className="pdf-preview"
      title={`Preview of ${file.name}`}
      aria-label={`Preview of ${file.name}`}
    >
      <div className="pdf-toolbar">
        <button
          className="icon-button"
          aria-label="Previous PDF page"
          disabled={!document || page <= 1 || rendering}
          onClick={() => setPage((value) => value - 1)}
        >
          <ChevronLeft size={17} />
        </button>
        <span>
          {document ? `Page ${page} of ${document.numPages}` : "PDF preview"}
        </span>
        <button
          className="icon-button"
          aria-label="Next PDF page"
          disabled={!document || page >= document.numPages || rendering}
          onClick={() => setPage((value) => value + 1)}
        >
          <ChevronRight size={17} />
        </button>
      </div>
      {error ? (
        <p className="inline-error" role="status">
          {error}
        </p>
      ) : (
        <div className="pdf-sheet">
          {rendering && (
            <p className="muted small" role="status">
              Rendering PDF…
            </p>
          )}
          <canvas
            ref={canvas}
            role="img"
            aria-label={`PDF page ${page}`}
            hidden={rendering}
          />
        </div>
      )}
    </section>
  );
}
