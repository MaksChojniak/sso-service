/**
 * Return the `next` query parameter as a same-origin path to continue to after sign-in,
 * or null when it is missing or points to another origin.
 *
 * The value is resolved with the same URL parser the browser uses to navigate, so tricks
 * such as `/\t/evil.com` (the tab is stripped, leaving `//evil.com`) cannot reach another site.
 */
export function safeNextPath(next: string | null): string | null {
  if (!next) {
    return null
  }

  let url: URL
  try {
    url = new URL(next, window.location.origin)
  } catch {
    return null
  }

  if (url.origin !== window.location.origin) {
    return null
  }
  return `${url.pathname}${url.search}${url.hash}`
}
