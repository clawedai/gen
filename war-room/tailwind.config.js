/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './app/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          base: '#0F0F14',
          card: '#1A1A24',
          cardAlt: '#22222E',
          sidebar: '#0A0A10',
          hover: 'rgba(255,255,255,0.03)',
        },
        stage: {
          new: '#A855F7',
          working: '#C084FC',
          nurture: '#22D3EE',
          opportunity: '#3B82F6',
          negotiation: '#F59E0B',
          booked: '#10B981',
        },
        accent: {
          purple: '#A855F7',
          purpleDark: '#9333EA',
          cyan: '#22D3EE',
          green: '#10B981',
          red: '#EF4444',
          amber: '#F59E0B',
        },
        text: {
          muted: 'rgba(255,255,255,0.45)',
          dim: 'rgba(255,255,255,0.25)',
          primary: '#FFFFFF',
        },
        border: {
          subtle: 'rgba(255,255,255,0.06)',
          hover: 'rgba(255,255,255,0.1)',
        },
      },
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
      },
      boxShadow: {
        card: '0 0 0 1px rgba(255,255,255,0.06), 0 4px 24px rgba(0,0,0,0.4)',
        glow: (color) => `0 0 20px ${color}`,
      },
    },
  },
  plugins: [],
}
