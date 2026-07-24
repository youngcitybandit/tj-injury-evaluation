import './globals.css'
import { Providers } from './providers'

export const metadata = {
  title: 'Backstop | Pitcher Fatigue & Injury Analysis',
  description: 'MLB pitcher fatigue scoring: per-pitch biomechanical breakdown detection against rolling pitch-type baselines',
}

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <head>
        <script dangerouslySetInnerHTML={{__html:'window.addEventListener("error",function(e){if(e.error instanceof DOMException&&e.error.name==="DataCloneError"&&e.message&&e.message.includes("PerformanceServerTiming")){e.stopImmediatePropagation();e.preventDefault()}},true);'}} />
      </head>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  )
}