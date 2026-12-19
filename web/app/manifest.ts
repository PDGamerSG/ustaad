import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Ustaad",
    short_name: "Ustaad",
    description: "Voice repair copilot for mechanics",
    start_url: "/workshop",
    display: "standalone",
    background_color: "#edf3ef",
    theme_color: "#0d5446",
    icons: [{ src: "/icon.svg", sizes: "any", type: "image/svg+xml" }],
  };
}
