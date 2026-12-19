import { useEffect, useState } from "react";
import { countdown, type CampaignBarView, type CampaignPrice } from "~/lib/ma-campaign";

/**
 * The thin black campaign bar (Vestiaire Collective Black Friday look): short
 * uppercase tracked text and a live "ends in 2d 14h 03m 12s" counting down in
 * the browser from the server's end time. Styles are inline so the same bar
 * sits on the archive, the account, the bag and the checkout unchanged.
 * Renders nothing when no campaign is live, and hides itself at zero.
 */
export function CampaignBar({ bar }: { bar: CampaignBarView | null }) {
  const end = bar ? Date.parse(bar.endsAt) : NaN;
  // The first paint (server) has no clock to agree on; the countdown appears once the browser ticks.
  const [left, setLeft] = useState<number | null>(null);
  useEffect(() => {
    if (!Number.isFinite(end)) return;
    const tick = () => setLeft(end - Date.now());
    tick();
    const t = setInterval(tick, 1000);
    return () => clearInterval(t);
  }, [end]);
  if (!bar || !Number.isFinite(end) || (left != null && left <= 0)) return null;
  return (
    <div
      className="ma-bf-bar"
      role="region"
      aria-label="Campaign"
      style={{
        background: "#000",
        color: "#fff",
        textAlign: "center",
        padding: "10px 16px",
        fontFamily: "Arial,Helvetica,sans-serif",
        fontSize: 11,
        lineHeight: 1.4,
        letterSpacing: ".14em",
        textTransform: "uppercase",
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        columnGap: 14,
        rowGap: 2,
      }}
    >
      <span style={{ fontWeight: 700 }}>{bar.banner}</span>
      <span style={{ fontVariantNumeric: "tabular-nums", opacity: 0.85, textTransform: "none", letterSpacing: ".08em", minWidth: "15ch" }}>
        {left != null ? `ends in ${countdown(left)}` : " "}
      </span>
    </div>
  );
}

const fmt = (cents: number, currency: string) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency, maximumFractionDigits: 0 }).format(cents / 100);

/** Card / product-page price: the 30-day reference struck through next to the sale price, and the small tag. */
export function CampaignPriceView({ deal, currency, big = false }: { deal: CampaignPrice; currency: string; big?: boolean }) {
  if (deal.referenceCents == null || deal.referenceCents <= deal.saleCents) return <>{fmt(deal.saleCents, currency)}</>;
  return (
    <span className="ma-bf-price" style={{ display: "inline-flex", alignItems: "baseline", flexWrap: "wrap", gap: big ? 10 : 6 }}>
      <s style={{ color: "#8a8a8a", fontWeight: 400 }} aria-label={`Lowest price of the last 30 days ${fmt(deal.referenceCents, currency)}`}>
        {fmt(deal.referenceCents, currency)}
      </s>
      <span>{fmt(deal.saleCents, currency)}</span>
      {deal.tag ? (
        <span
          style={{
            alignSelf: "center",
            background: "#000",
            color: "#fff",
            fontSize: big ? 11 : 10,
            fontWeight: 700,
            letterSpacing: ".06em",
            padding: big ? "3px 7px" : "2px 5px",
            lineHeight: 1.3,
          }}
        >
          {deal.tag}
        </span>
      ) : null}
    </span>
  );
}
