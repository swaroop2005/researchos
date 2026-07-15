"use client";

import { useEffect, useState } from "react";

type Page = { number: number; text: string };

function normalized(value: string) { return value.replace(/\s+/g, " ").trim().toLowerCase(); }

export function PdfTextReader({ url, quote }: { url: string; quote?: string }) {
  const [pages, setPages] = useState<Page[]>([]); const [error, setError] = useState<string | null>(null);
  useEffect(() => { let alive = true; const load = async () => { try { const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs"); pdfjs.GlobalWorkerOptions.workerSrc = `https://cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjs.version}/pdf.worker.min.mjs`; const document = await pdfjs.getDocument(url).promise; const loaded: Page[] = []; for (let index = 1; index <= document.numPages; index += 1) { const page = await document.getPage(index); const content = await page.getTextContent(); loaded.push({ number: index, text: content.items.map((item) => "str" in item ? item.str : "").join(" ") }); } if (alive) setPages(loaded); } catch { if (alive) setError("PDF text layer could not be loaded."); } }; void load(); return () => { alive = false; }; }, [url]);
  if (error) return <p className="pdf-error">{error}</p>;
  if (!pages.length) return <p className="pdf-loading">Loading PDF text layer…</p>;
  return <div className="pdf-text-layer">{pages.map((page) => <section className={quote && normalized(page.text).includes(normalized(quote)) ? "pdf-page has-highlight" : "pdf-page"} key={page.number}><small>PDF page {page.number}</small><p>{page.text}</p></section>)}</div>;
}
