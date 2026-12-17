export const TOOLS = {
  universal: { label: "Universal", guidance: "" },
  code: {
    label: "Claude Code or Cursor",
    guidance:
      "Make the smallest change that fixes each problem, then run the project's checks.",
  },
  builder: {
    label: "Lovable or Bolt",
    guidance:
      "Change only the section or component named in each problem. Leave every other page as it is.",
  },
} as const;

export type Tool = keyof typeof TOOLS;

export const COPIED_MS = 2000;

export function withGuidance(text: string, tool: Tool): string {
  const { guidance } = TOOLS[tool];
  return guidance ? `${guidance}\n\n${text}` : text;
}

/** Copy to the clipboard. False when the browser has no clipboard or refuses. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}
