import { NextResponse, type NextRequest } from "next/server";

/**
 * Route protection, enforced on the server before any page is sent.
 *
 *  - /borrower/* and /investor/* need a valid session with the matching role.
 *  - /login and /register* send an already logged-in user to their dashboard.
 *
 * The session is checked by asking the API (GET /api/auth/me) with the visitor's
 * cookie, so the decision always reflects the database: revoked or expired
 * sessions and wrong roles are caught here. The API enforces the same rules
 * again on every data request; this layer only decides which page to show.
 */
const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";
const COOKIE = "setora_session";

type Role = "BORROWER" | "INVESTOR";

async function currentRole(request: NextRequest): Promise<Role | null> {
  const token = request.cookies.get(COOKIE)?.value;
  if (!token) return null;
  try {
    const response = await fetch(`${BACKEND}/api/auth/me`, {
      headers: { cookie: `${COOKIE}=${token}` },
      cache: "no-store",
    });
    if (!response.ok) return null;
    const user = (await response.json()) as { role: Role };
    return user.role;
  } catch {
    return null; // API unreachable: treat as signed out rather than guessing
  }
}

const dashboard = (role: Role) => (role === "BORROWER" ? "/borrower/dashboard" : "/investor/dashboard");

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const area: Role | null = pathname.startsWith("/borrower")
    ? "BORROWER"
    : pathname.startsWith("/investor")
      ? "INVESTOR"
      : null;
  const role = await currentRole(request);

  if (area) {
    if (!role) {
      const login = new URL("/login", request.url);
      login.searchParams.set("next", pathname);
      const response = NextResponse.redirect(login);
      response.cookies.delete(COOKIE); // drop a stale cookie, if there was one
      return response;
    }
    if (role !== area) return NextResponse.redirect(new URL(dashboard(role), request.url));
    const response = NextResponse.next();
    // Never let the browser show a cached protected page after logout (back button).
    response.headers.set("Cache-Control", "no-store, must-revalidate");
    return response;
  }

  // /login and /register*
  if (role) return NextResponse.redirect(new URL(dashboard(role), request.url));
  return NextResponse.next();
}

export const config = {
  matcher: ["/borrower/:path*", "/investor/:path*", "/login", "/register/:path*"],
};
