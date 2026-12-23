import type { ReactNode } from "react";

const BROWSERS: Record<string, string> = {
  chromium: "Chromium",
  firefox: "Firefox",
  webkit: "WebKit",
};

/** Turns a run's error, such as "/about in firefox: Timeout 30000ms exceeded", into what wasn't
 * tested and what to do about it. */
function explain(error: string): { name: string; advice: ReactNode } {
  const [where, ...rest] = error.split(": ");
  const reason = rest.join(": ");
  if (where in BROWSERS) {
    const missing = reason.includes("Executable doesn't exist");
    return {
      name: BROWSERS[where],
      advice: missing ? (
        <>
          It isn't installed on this computer. Run{" "}
          <code>uv run playwright install {where}</code> in the project folder,
          then test again.
        </>
      ) : (
        `The browser ${reason}. The other browsers' results still count.`
      ),
    };
  }
  const name = where.replace(
    / in (\w+)$/,
    (_, browser: string) => ` in ${BROWSERS[browser] ?? browser}`,
  );
  if (reason.includes("ran out of steps"))
    return {
      name,
      advice:
        "The AI didn't finish checking this page. The automatic checks still count. Test it again to get the AI's view.",
    };
  const cause = /timeout/i.test(reason)
    ? "It took too long to respond"
    : `The test stopped partway (${reason})`;
  return {
    name,
    advice: `${cause}, so its results may be incomplete. Check that the page opens, then test it again.`,
  };
}

/** What the run couldn't finish testing. The title names each one, so it's seen while closed. */
export function Problems({ errors }: Readonly<{ errors: string[] }>) {
  if (errors.length === 0) return null;
  const problems = errors.map(explain);
  return (
    <details className="fold problems">
      <summary>
        Not fully tested: {problems.map((p) => p.name).join(", ")}
      </summary>
      {problems.map(({ name, advice }, i) => (
        <p key={i}>
          <strong>{name}</strong>: {advice}
        </p>
      ))}
    </details>
  );
}
