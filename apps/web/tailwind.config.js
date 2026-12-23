/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: "#102A43",
        "navy-light": "#1B3B5A",
        forest: "#146C54",
        tealbrand: "#0F766E",
        canvas: "#F7F9F8",
        ink: "#172B3A",
        muted: "#64748B",
      },
      fontFamily: {
        sans: ["Inter", "Manrope", "Segoe UI", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
