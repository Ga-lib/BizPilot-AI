import { NextResponse, type NextRequest } from 'next/server';
import { SESSION_COOKIE } from './lib/session';

// This only picks the right page. The API checks the session on every request.
export function middleware(request: NextRequest) {
  const signedIn = Boolean(request.cookies.get(SESSION_COOKIE)?.value);
  const isLogin = request.nextUrl.pathname.startsWith('/login');
  if (signedIn !== isLogin) return NextResponse.next();
  const destination = request.nextUrl.clone();
  destination.pathname = signedIn ? '/' : '/login';
  destination.search = '';
  return NextResponse.redirect(destination);
}

export const config = {
  matcher: [
    '/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)',
  ],
};
