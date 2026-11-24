/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          orange: "#9C4A1E",
          accent: "#9C4A1E",
          "accent-hover": "#7E3B17",
          brick: "#9C4A1E",
          cream: "#EBDCC3",
          surface: "#FBF3E6",
          ink: "#2E1C12",
          muted: "#50382A",
          line: "#DCC3A0",
          field: "#8B5A36",
          table: "#F3E3CA",
          wood: "#B9773A",
          gold: "#E0A84A",
          success: "#236B52",
          error: "#A43220",
          "orange-light": "#F1D6C0",
          "brick-light": "#7E3B17",
        },
      },
      fontFamily: {
        sans: ["DM Sans Variable", "system-ui", "sans-serif"],
        display: ["Bricolage Grotesque Variable", "system-ui", "sans-serif"],
        accent: ["Fraunces", "Georgia", "serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(46, 28, 18, 0.06), 0 6px 16px rgba(46, 28, 18, 0.06)",
        elevated: "0 6px 20px rgba(46, 28, 18, 0.10)",
      },
    },
  },
  plugins: [],
};
