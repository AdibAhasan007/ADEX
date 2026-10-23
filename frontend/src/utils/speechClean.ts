/**
 * Speech Recognition Deduplication and Sanitization Utility
 * Eliminates repeating words, duplicate phrase loops, and consecutive stutter tokens
 * produced by browser speech recognition engines (e.g. webkitSpeechRecognition).
 */

export function cleanSpeechDuplicates(text: string): string {
  if (!text) return "";
  const words = text.trim().split(/\s+/);
  if (words.length <= 1) return text.trim();

  // Progressively remove repeating consecutive N-grams (from longest phrase down to single repeated words)
  let changed = true;
  let iterations = 0;
  while (changed && iterations < 15) {
    changed = false;
    iterations++;
    const maxN = Math.floor(words.length / 2);
    for (let n = maxN; n >= 1; n--) {
      for (let i = 0; i <= words.length - 2 * n; i++) {
        const a = words.slice(i, i + n).map((w) => w.toLowerCase()).join(" ");
        const b = words.slice(i + n, i + 2 * n).map((w) => w.toLowerCase()).join(" ");
        if (a === b) {
          words.splice(i + n, n);
          changed = true;
          break;
        }
      }
      if (changed) break;
    }
  }

  return words.join(" ");
}
