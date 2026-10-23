import { useEffect, useRef, useState } from "react";

export function GlowSlider({
  value,
  disabled,
  save,
}: {
  value: number;
  disabled: boolean;
  save: (value: number) => Promise<boolean>;
}) {
  const [draft, setDraft] = useState(value);
  const committing = useRef(false);
  useEffect(() => setDraft(value), [value]);
  async function commit() {
    if (disabled || committing.current || draft === value) return;
    committing.current = true;
    try {
      if (!(await save(draft))) setDraft(value);
    } finally {
      committing.current = false;
    }
  }
  return (
    <input
      type="range"
      aria-label="Ring glow"
      min="0"
      max="1"
      step="0.05"
      value={draft}
      disabled={disabled}
      onChange={(e) => setDraft(Number(e.target.value))}
      onPointerUp={() => void commit()}
      onKeyUp={() => void commit()}
      onBlur={() => void commit()}
    />
  );
}
