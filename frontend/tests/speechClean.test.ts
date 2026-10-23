import { describe, expect, it } from "vitest";
import { cleanSpeechDuplicates } from "../src/utils/speechClean";

describe("cleanSpeechDuplicates", () => {
  it("returns empty string for empty input", () => {
    expect(cleanSpeechDuplicates("")).toBe("");
  });

  it("leaves single words and non-duplicate sentences intact", () => {
    expect(cleanSpeechDuplicates("hello")).toBe("hello");
    expect(cleanSpeechDuplicates("how are you doing today")).toBe("how are you doing today");
    expect(cleanSpeechDuplicates("আজকের আবহাওয়া কেমন")).toBe("আজকের আবহাওয়া কেমন");
  });

  it("removes duplicate adjacent single words", () => {
    expect(cleanSpeechDuplicates("hello hello")).toBe("hello");
    expect(cleanSpeechDuplicates("yes yes yes")).toBe("yes");
    expect(cleanSpeechDuplicates("are are you listening")).toBe("are you listening");
  });

  it("removes duplicate phrases", () => {
    expect(cleanSpeechDuplicates("are you listening are you listening")).toBe("are you listening");
    expect(cleanSpeechDuplicates("আমি কেমন আছি আমি কেমন আছি")).toBe("আমি কেমন আছি");
    expect(cleanSpeechDuplicates("what is the time what is the time")).toBe("what is the time");
  });

  it("removes nested duplicate stutters", () => {
    expect(cleanSpeechDuplicates("are you are you listening")).toBe("are you listening");
    expect(cleanSpeechDuplicates("ক কেমন আছো কেমন আছো")).toBe("ক কেমন আছো");
  });
});
