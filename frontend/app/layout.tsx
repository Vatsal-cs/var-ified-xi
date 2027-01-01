// File: layout.tsx
// Path: var-ified-xi/frontend/app/layout.tsx

import type { Metadata } from "next";
import { preload } from "react-dom";
import "./fonts/fonts.css";
import "./globals.css";

// The six typefaces live in app/fonts, so a build never waits on Google Fonts:
//   --font-display   Big Shoulders: signage, labels and big figures, stadium boards
//   --font-headline  Bricolage Grotesque: headlines, a narrow grotesque with ink traps
//   --font-sans      Schibsted Grotesk: everything you read
//   --font-mono      Geist Mono: tabular figures for the small measurements
//   --font-kit       Barlow Semi Condensed: the shirt-number face
//   --font-chalk     Caveat: the coach's hand, chalked on the board
// These are fetched before the styles ask for them, so text doesn't jump.
const PRELOAD = [
  new URL("./fonts/schibsted-grotesk-latin.woff2", import.meta.url),
  new URL("./fonts/barlow-semi-condensed-700-latin.woff2", import.meta.url),
  new URL("./fonts/barlow-semi-condensed-600-latin.woff2", import.meta.url),
  new URL("./fonts/big-shoulders-latin.woff2", import.meta.url),
  new URL("./fonts/bricolage-grotesque-latin.woff2", import.meta.url),
  new URL("./fonts/geist-mono-latin.woff2", import.meta.url),
  new URL("./fonts/caveat-latin.woff2", import.meta.url),
].map((u) => u.pathname);

export const metadata: Metadata = {
  title: "VAR-ified XI — your FPL week, decided",
  description:
    "An FPL engine that predicts every player's points and solves for the best transfer to make this week — under the real rules. Reviewed weekly.",
};

// Runs before the first paint, so the page never flashes the wrong theme (the
// visitor's saved choice, otherwise their device's setting), and so blocks
// below the fold start with their animations held until they scroll into view
// (components/motion.tsx). If the app never hydrates, nothing stays held.
const THEME_SCRIPT = `(function(){var d=document.documentElement;try{var t=localStorage.getItem('vx-theme');if(t!=='light'&&t!=='dark'){t=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}d.dataset.theme=t}catch(e){d.dataset.theme='light'}d.classList.add('js-reveal');setTimeout(function(){if(!window.__vxReveal)d.classList.remove('js-reveal')},4000)})()`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  PRELOAD.forEach((href) => preload(href, { as: "font", type: "font/woff2", crossOrigin: "anonymous" }));
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="min-h-screen bg-base font-body text-ink-200 antialiased">{children}</body>
    </html>
  );
}
