import tailwind from "@tailwindcss/vite";
export default {
  plugins: [tailwind()],
  base: "./",
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
};
