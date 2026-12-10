import type { NextConfig } from "next";

// The browser talks only to the Next server; /api is proxied to the local FastAPI process.
const API = process.env.ARCHOSAUR_API ?? "http://127.0.0.1:8010";

const config: NextConfig = {
  reactStrictMode: true,
  // separate build folder for the e2e production build, so it never clashes with `next dev`
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};

export default config;
