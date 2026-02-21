import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'TSE — Tactical Sketch Engine',
  description: 'Convert football footage into clean, minimalist tactical-style animation.',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" data-theme="dark">
      <body>{children}</body>
    </html>
  )
}
