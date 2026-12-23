const BROWSERS: Record<string, string> = {
  chromium: "Chromium",
  firefox: "Firefox",
  webkit: "WebKit",
};

export const isBrowser = (name: string) => name in BROWSERS;

export const browserName = (name: string) => BROWSERS[name] ?? name;

/** The home page's path is just "/", which doesn't say what it is. */
export const pageName = (path: string) => (path === "/" ? "Home page" : path);
