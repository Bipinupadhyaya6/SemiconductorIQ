// Local preview only. Keep the dashboard's normal Vite configuration untouched.
const target = "http://127.0.0.1:8018";
export default {
  server: {
    host: "127.0.0.1", port: 5175, strictPort: true,
    proxy: Object.fromEntries(["/api/v1/", "/health", "/monitor", "/review", "/docs", "/openapi.json"]
      .map(key => [key, {target, changeOrigin: false}]))
  }
};
