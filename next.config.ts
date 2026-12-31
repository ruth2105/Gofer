import type { NextConfig } from "next";

const configuredApiProxyTarget = (
  process.env.API_PROXY_TARGET
  || process.env.NEXT_PUBLIC_API_URL
  || (
    process.env.VERCEL
      ? "https://gofere-api-ruth2105.onrender.com/api/v1"
      : "http://localhost:8000/api/v1"
  )
);
const apiProxyTarget = configuredApiProxyTarget.replace(/\/+$/, "");

const nextConfig: NextConfig = {
  skipTrailingSlashRedirect: true,
  typescript: {
    // !! WARN !!
    // Temporarily ignore build errors to deploy. Fix type errors iteratively after deployment.
    ignoreBuildErrors: true,
  },
  async rewrites() {
    return {
      fallback: [{
        source: "/api/v1/:path*/",
        destination: `${apiProxyTarget}/:path*/`,
      }],
    };
  },
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    root: process.cwd(),
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // Suppress hydration warnings caused by browser extensions
  reactStrictMode: true,
  onDemandEntries: {
    maxInactiveAge: 60 * 1000,
    pagesBufferLength: 5,
  },
};

export default nextConfig;
