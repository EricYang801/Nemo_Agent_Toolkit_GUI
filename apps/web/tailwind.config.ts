import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
    "./store/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        surface: "#181b1a",
        panel: "#202524",
        muted: "#8f9a94",
        line: "#313735",
        accent: "#21b47d",
        accentWarm: "#ff9b54",
        accentCool: "#4dd4c0",
        danger: "#f26d6d",
        warning: "#ffc45b",
      },
      boxShadow: {
        panel: "0 10px 30px rgba(0, 0, 0, 0.2)",
      },
    },
  },
  plugins: [],
};

export default config;
