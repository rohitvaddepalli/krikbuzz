/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0B1014",
        surface: "#121A20",
        "surface-raised": "#1A252D",
        border: "#293640",
        "text-primary": "#F4F7F8",
        "text-secondary": "#A6B3BC",
        accent: "#B7F34A",
        "accent-strong": "#8FCB25",
        danger: "#FF626D",
        warning: "#F5BD55",
        info: "#70B8FF",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
      },
    },
  },
  plugins: [],
};
