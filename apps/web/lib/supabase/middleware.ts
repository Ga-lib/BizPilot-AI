import { createServerClient } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';

export async function updateSession(request: NextRequest) {
  let response = NextResponse.next({ request });
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

  if (!url || !key) {
    // Keep public pages reachable during initial setup, but do not silently
    // pretend authentication is configured.
    if (request.nextUrl.pathname.startsWith('/login')) return response;
    const destination = request.nextUrl.clone();
    destination.pathname = '/login';
    destination.searchParams.set('setup', 'supabase');
    return NextResponse.redirect(destination);
  }

  const supabase = createServerClient(url, key, {
    cookies: {
      getAll() {
        return request.cookies.getAll();
      },
      setAll(cookiesToSet, headers) {
        cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        cookiesToSet.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
        Object.entries(headers).forEach(([name, value]) => response.headers.set(name, value));
      },
    },
  });

  const { data } = await supabase.auth.getClaims();
  const claims = data?.claims;
  const isLogin = request.nextUrl.pathname.startsWith('/login');
  const isAuthCallback = request.nextUrl.pathname.startsWith('/auth');

  if (!claims && !isLogin && !isAuthCallback) {
    const destination = request.nextUrl.clone();
    destination.pathname = '/login';
    destination.search = '';
    return NextResponse.redirect(destination);
  }

  if (claims && isLogin) {
    const destination = request.nextUrl.clone();
    destination.pathname = '/';
    destination.search = '';
    return NextResponse.redirect(destination);
  }

  return response;
}
