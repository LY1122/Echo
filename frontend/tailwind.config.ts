import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./app/**/*.{ts,tsx}', './components/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#faf7f2',
        ink: '#2b241d',
        muted: '#7a6f63',
        accent: '#c98c5b',
        soft: '#efe7dc',
      },
      fontFamily: {
        sans: ['ui-sans-serif', 'system-ui', '-apple-system', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'sans-serif'],
        serif: ['ui-serif', 'Georgia', '"Songti SC"', 'serif'],
      },
    },
  },
  plugins: [],
};

export default config;
