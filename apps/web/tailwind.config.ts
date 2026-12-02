import type { Config } from 'tailwindcss';
const config: Config = { content: ['./app/**/*.{js,ts,jsx,tsx,mdx}'], theme: { extend: { colors: { brand: '#176b55', canvas: '#f5f7f4' } } }, plugins: [] };
export default config;
