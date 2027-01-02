import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "وضوح | Wodouh — فهم التحاليل والأشعات",
    short_name: "وضوح",
    description:
      "منصة طبية توعوية عربية لفهم جميع التحاليل والأشعات وتقارير الأورام ومتابعة جلسات الكيماوي بخصوصية تامة.",
    start_url: "/",
    display: "standalone",
    background_color: "#06131A",
    theme_color: "#06131A",
    dir: "rtl",
    lang: "ar",
    icons: [
      {
        src: "/icons/icon-192.png",
        sizes: "192x192",
        type: "image/png",
      },
      {
        src: "/icons/icon-512.png",
        sizes: "512x512",
        type: "image/png",
      },
      {
        src: "/icons/apple-touch-icon.png",
        sizes: "180x180",
        type: "image/png",
      },
    ],
  };
}
