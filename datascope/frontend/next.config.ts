import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  // Imágenes optimizadas con next/image
  images: {
    remotePatterns: [
      {
        protocol: "http",
        hostname: "localhost",
        port: "9000",
        pathname: "/datascope/**",
      },
    ],
  },
};

export default nextConfig;
