/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1c1915",
        paper: "#f4efe4",
        navy: "#1b3348",
        brick: "#8f3d2c",
        pine: "#2f5d50",
        gold: "#b0893e",
        mist: "#e4ddd0",
      },
      fontFamily: {
        serif: ["Fraunces", "Georgia", "serif"],
        sans: ["Source Sans 3", "Segoe UI", "sans-serif"],
      },
      boxShadow: {
        card: "0 10px 30px rgba(27, 51, 72, 0.08)",
      },
    },
  },
  plugins: [],
};
