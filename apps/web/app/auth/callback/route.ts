import { createServerClient } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';

export async function GET(request: NextRequest) {
  const code = request.nextUrl.searchParams.get('code');
  const destination = request.nextUrl.clone();
  destination.pathname = '/';
  destination.search = '';

  if (!code) {
    destination.pathname = '/login';
    destination.searchParams.set('error', 'missing_code');
    return NextResponse.redirect(destination);
  }

  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) {
    destination.pathname = '/login';
    destination.searchParams.set('setup', 'supabase');
    return NextResponse.redirect(destination);
  }

  const response = NextResponse.redirect(destination);
  const supabase = createServerClient(url, key, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll: (cookiesToSet, headers) => {
        cookiesToSet.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
        Object.entries(headers).forEach(([name, value]) => response.headers.set(name, value));
      },
    },
  });

  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) {
    const failed = request.nextUrl.clone();
    failed.pathname = '/login';
    failed.search = '';
    failed.searchParams.set('error', 'confirmation_failed');
    return NextResponse.redirect(failed);
  }

  return response;
}
