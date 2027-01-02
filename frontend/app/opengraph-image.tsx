import { ImageResponse } from "next/og";

export const alt = "Wodouh — Medical Lab & Radiology Clarity Platform";
export const size = {
  width: 1200,
  height: 630,
};
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "56px 64px",
          background: "linear-gradient(135deg, #06131A 0%, #0B222D 58%, #071923 100%)",
          color: "#F8FAFC",
          fontFamily: "sans-serif",
          position: "relative",
        }}
      >
        {/* Top Row: Brand Mark + Live Status Pill */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "18px" }}>
            <div
              style={{
                width: "64px",
                height: "64px",
                borderRadius: "18px",
                background: "linear-gradient(135deg, #2DD4BF 0%, #0D9488 100%)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                color: "#041016",
                fontSize: "34px",
                fontWeight: 800,
              }}
            >
              W
            </div>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <span style={{ fontSize: "36px", fontWeight: 800, letterSpacing: "-0.02em", color: "#FFFFFF" }}>
                Wodouh
              </span>
              <span style={{ fontSize: "18px", color: "#99F6E4", fontWeight: 600 }}>
                Medical Lab & Radiology Clarity
              </span>
            </div>
          </div>

          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "10px",
              borderRadius: "999px",
              border: "1px solid rgba(52, 211, 153, 0.45)",
              background: "rgba(16, 185, 129, 0.14)",
              padding: "10px 22px",
              fontSize: "18px",
              fontWeight: 700,
              color: "#A7F3D0",
            }}
          >
            <span>ZERO-RETENTION · EGYPT PDPL SAFE</span>
          </div>
        </div>

        {/* Center Hero Headline */}
        <div style={{ display: "flex", flexDirection: "column", gap: "18px", maxWidth: "980px" }}>
          <div style={{ fontSize: "54px", fontWeight: 800, lineHeight: 1.15, color: "#FFFFFF" }}>
            Decode Any Medical Lab or Radiology Report in Seconds
          </div>
          <div style={{ fontSize: "24px", color: "#CBD5E1", lineHeight: 1.4 }}>
            Plain-language bilingual (AR / EN) explanations, 2-report trend comparison,
            chemotherapy red-flag tracker, and 28 verified Egypt oncology centers.
          </div>
        </div>

        {/* Bottom Pillars Bar */}
        <div style={{ display: "flex", gap: "18px", alignItems: "center" }}>
          {[
            "All Labs & Radiology",
            "2-Report Comparison",
            "Chemo Symptom Tracker",
            "35/35 AI Safety Audited",
          ].map((pillar) => (
            <div
              key={pillar}
              style={{
                display: "flex",
                alignItems: "center",
                borderRadius: "14px",
                border: "1px solid rgba(45, 212, 191, 0.3)",
                background: "rgba(11, 34, 45, 0.85)",
                padding: "12px 20px",
                fontSize: "18px",
                fontWeight: 700,
                color: "#67E8F9",
              }}
            >
              {pillar}
            </div>
          ))}
        </div>
      </div>
    ),
    {
      ...size,
    }
  );
}
