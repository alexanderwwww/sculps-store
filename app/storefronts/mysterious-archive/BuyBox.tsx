/**
 * The product buy box, built like Vestiaire Collective's: an authentication
 * card, then one black Make an offer button. The button opens the chat on the
 * page itself (ChatPanel): the customer writes, leaves a phone number, and we
 * text them. A sticky bar keeps Make an offer in reach on phones. Prices stay
 * hidden on the site.
 */
import { useCallback, useState } from "react";
import ChatPanel from "./ChatPanel";

type Item = {
  variantId: string;
  title: string;
  image: string | null;
  priceCents: number;
  available: number;
  notForSale: boolean;
  currency: string;
};

type Props = {
  item: Item;
  query: string;
  viewerEmail: string | null;
  certImage?: string | null;
  certPdf?: string | null;
};

const ShieldIcon = () => (
  <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 3 5 6v5.5c0 4.2 2.8 7.6 7 9.5 4.2-1.9 7-5.3 7-9.5V6z" />
    <path d="m9 12 2.2 2.2L15.5 10" />
  </svg>
);

export default function BuyBox({ item, query }: Props) {
  const [chat, setChat] = useState(false);
  const close = useCallback(() => setChat(false), []);
  const off = item.available < 1 || item.notForSale;

  return (
    <>
      <div className="ma-bb-auth">
        <div className="ma-bb-auth-top">
          <span className="ma-bb-shield"><ShieldIcon /></span>
          <strong>Authenticated</strong>
        </div>
        <p>Inspected and authenticated by Mysterious Archive.</p>
      </div>

      <div className="ma-bb-actions">
        {off ? (
          <button type="button" className="ma-bb-btn ma-bb-buy ma-bb-big" disabled>{item.notForSale ? "Not for sale" : "Sold"}</button>
        ) : (
          <button type="button" className="ma-bb-btn ma-bb-buy ma-bb-big" onClick={() => setChat(true)}>Make an offer</button>
        )}
      </div>

      {!off && (
        <div className="ma-bb-sticky" role="region" aria-label="Make an offer">
          <button type="button" className="ma-bb-btn ma-bb-buy" onClick={() => setChat(true)}>Make an offer</button>
        </div>
      )}

      {chat && <ChatPanel piece={{ variantId: item.variantId, title: item.title, image: item.image }} query={query} onClose={close} />}
    </>
  );
}
