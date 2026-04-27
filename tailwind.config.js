module.exports = {
  content: [
    './templates/**/*.html',
    './templates/_partials/**/*.html',
    './templates/legal/**/*.html',
    './templates/errors/**/*.html',
    './static/js/**/*.js'
  ],
  safelist: [
    'bg-paper',
    'bg-ink',
    'text-paper',
    'text-ink',
    'text-bleed',
    'border-ink',
    'border-bleed',
    'chrome-text',
    'chrome-panel',
    { pattern: /^(bg|text|border)-(paper|ink|bleed|bleed-offset|smudge|purple-deep|purple-mid|purple-glow)$/ },
    { pattern: /^font-(richEatin|bevel|mono)$/ },
  ],
  theme: {
    extend: {
      colors: {
        // Token names are kept stable across the rebrand so existing templates
        // don't need a global rename; values shifted to a Y2K palette.
        paper: '#0a0014',          // void / near-black violet (was cream)
        ink: '#e8e8f0',            // chrome silver foreground (was near-black)
        bleed: '#00ffff',          // cyan accent (was bright red)
        'bleed-offset': '#ff00cc', // hot magenta accent (was royal blue)
        smudge: '#9090a8',         // muted chrome (was warm taupe)
        'purple-deep': '#1a0033',
        'purple-mid': '#2d0050',
        'purple-glow': '#4a006e',
      },
      fontFamily: {
        // richEatin alias retained for backward compat — points at Audiowide now.
        richEatin: ['Audiowide', 'Eurostile', 'Impact', 'sans-serif'],
        bevel: ['Audiowide', 'Eurostile', 'Impact', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
        serif: ['"Times New Roman"', 'Times', 'Georgia', 'serif'],
      },
      backgroundImage: {
        // Hex grid + scanline overlays replace the halftone dot patterns.
        'scanlines': 'repeating-linear-gradient(0deg, rgba(255,255,255,0.05) 0px, rgba(255,255,255,0.05) 1px, transparent 1px, transparent 3px)',
        'gridlines': 'linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)',
        'page-gradient': 'linear-gradient(180deg, #1a0033 0%, #2d0050 50%, #0a0014 100%)',
      },
      backgroundSize: {
        'gridlines': '32px 32px',
      },
      keyframes: {
        glitch: {
          '0%,100%': { textShadow: '2px 0 0 var(--bleed), -2px 0 0 var(--bleed-offset)' },
          '25%':     { textShadow: '3px 1px 0 var(--bleed), -3px -1px 0 var(--bleed-offset)' },
          '50%':     { textShadow: '-2px 0 0 var(--bleed), 2px 0 0 var(--bleed-offset)' },
          '75%':     { textShadow: '1px -1px 0 var(--bleed), -1px 1px 0 var(--bleed-offset)' },
        },
        chromeShine: {
          '0%':   { backgroundPosition: '0% 50%' },
          '100%': { backgroundPosition: '200% 50%' },
        },
        scanlinePulse: {
          '0%,100%': { opacity: '0.5' },
          '50%':     { opacity: '0.8' },
        },
        marquee: {
          '0%':   { transform: 'translateX(0)' },
          '100%': { transform: 'translateX(-50%)' },
        },
        slam: {
          '0%':   { transform: 'rotate(-12deg) scale(2.4)', opacity: '0', filter: 'blur(4px)' },
          '60%':  { transform: 'rotate(4deg) scale(0.94)', opacity: '1', filter: 'blur(0)' },
          '100%': { transform: 'rotate(-4deg) scale(1)', opacity: '1', filter: 'blur(0)' },
        },
      },
      animation: {
        glitch: 'glitch 1.4s ease-in-out infinite',
        chromeShine: 'chromeShine 6s linear infinite',
        scanlinePulse: 'scanlinePulse 4s ease-in-out infinite',
        marquee: 'marquee 30s linear infinite',
        slam: 'slam 600ms cubic-bezier(0.22, 1, 0.36, 1) 1',
        // Backward-compat aliases — old templates use these names.
        misreg: 'glitch 1.4s ease-in-out infinite',
      },
    }
  },
  plugins: [],
}
