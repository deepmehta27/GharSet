import { type NextRequest, NextResponse } from "next/server";

/**
 * Tells the browser which scripts may run. Every page load gets a new random code, and only
 * scripts that carry it are allowed. A script that someone sneaks into the page is refused.
 */
export function scriptRules(code: string, dev: boolean): string {
  return [
    "default-src 'self'",
    // Next.js needs eval while developing, never on the real site.
    `script-src 'self' 'nonce-${code}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ""}`,
    `style-src 'self' ${dev ? "'unsafe-inline'" : `'nonce-${code}'`}`,
    // Animations set styles on single elements. A style can't run code.
    "style-src-attr 'unsafe-inline'",
    "img-src 'self' blob: data:",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

export function proxy(request: NextRequest) {
  const rules = scriptRules(crypto.randomUUID(), process.env.NODE_ENV === "development");
  // Next.js reads the code from the request and puts it on its own scripts.
  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", rules);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", rules);
  return response;
}

export const config = { matcher: "/((?!api/|_next/static/).*)" };
