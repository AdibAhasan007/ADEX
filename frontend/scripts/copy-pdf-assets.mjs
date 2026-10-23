import { cpSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
mkdirSync(new URL('../public/pdfjs/', import.meta.url), { recursive: true });
cpSync(
  new URL("../node_modules/pdfjs-dist/LICENSE", import.meta.url),
  new URL("../public/pdfjs/LICENSE", import.meta.url),
);
for (const directory of ["cmaps", "standard_fonts", "wasm"]) {
  const source = fileURLToPath(
    new URL(`../node_modules/pdfjs-dist/${directory}`, import.meta.url),
  );
  const target = fileURLToPath(
    new URL(`../public/pdfjs/${directory}`, import.meta.url),
  );
  mkdirSync(target, { recursive: true });
  cpSync(source, target, { recursive: true });
}
