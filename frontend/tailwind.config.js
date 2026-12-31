/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      colors: {
        studio: {
          bg: '#0c0d10',
          panel: '#12141a',
          elevated: '#181b22',
          border: '#252934',
          muted: '#8b91a1',
          accent: '#f59e0b',
        },
      },
    },
  },
  plugins: [],
}
