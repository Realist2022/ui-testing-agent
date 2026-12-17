import { useEffect, useRef, useState } from "react";
import { COPIED_MS, copyText } from "./clipboard";

export function CopyButton({
  label,
  getText,
  onFallback,
  disabled = false,
}: Readonly<{
  label: string;
  getText: () => Promise<string>;
  onFallback: (text: string) => void;
  disabled?: boolean;
}>) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => {
      setCopied(false);
    }, COPIED_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [copied]);

  async function copy() {
    const text = await getText();
    if (await copyText(text)) setCopied(true);
    else onFallback(text);
  }

  return (
    <button
      type="button"
      className="quiet"
      disabled={disabled}
      onClick={() => void copy()}
    >
      {copied ? "Copied" : label}
    </button>
  );
}

/** Shown when copying fails: the text, selected, to copy by hand. */
export function ManualCopy({
  text,
  onClose,
}: Readonly<{ text: string; onClose: () => void }>) {
  const area = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    area.current?.select();
  }, [text]);

  return (
    <div className="manual-copy" role="dialog" aria-label="Copy the prompt">
      <p>Copying didn't work here. Press Ctrl+C (Cmd+C on a Mac) to copy it.</p>
      <textarea ref={area} readOnly value={text} rows={12} />
      <button type="button" className="primary" onClick={onClose}>
        Close
      </button>
    </div>
  );
}
