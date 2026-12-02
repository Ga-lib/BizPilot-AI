import './globals.css';
import type { Metadata } from 'next';
export const metadata: Metadata = { title: 'BizPilot AI | Business Intelligence', description: 'Evidence-first business intelligence for SaaS teams.' };
export default function RootLayout({ children }: Readonly<{children: React.ReactNode}>) { return <html lang='en'><body>{children}</body></html>; }
