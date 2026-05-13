import { NextRequest, NextResponse } from 'next/server'

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl

  // Allow login page and API routes
  if (pathname === '/' || pathname === '/login' || pathname.startsWith('/api') || pathname.startsWith('/_next')) {
    return NextResponse.next()
  }

  // Desktop build — skip auth check (auth injected via JS cookie in QWebEngineView)
  if (process.env.NEXT_PUBLIC_DESKTOP_BUILD === '1') {
    return NextResponse.next()
  }

  // Check auth cookie
  const authCookie = request.cookies.get('war_room_auth')

  if (!authCookie || authCookie.value !== 'authenticated') {
    // Not authenticated — send to login page
    const loginUrl = new URL('/login', request.url)
    return NextResponse.redirect(loginUrl)
  }

  return NextResponse.next()
}

export const config = {
  matcher: [
    /*
     * Match all request paths except:
     * - _next/static (static files)
     * - _next/image (image optimization)
     * - favicon.ico
     */
    '/((?!_next/static|_next/image|favicon.ico).*)',
  ],
}
