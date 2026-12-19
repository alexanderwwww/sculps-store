# Mysterious Archive: Black Friday / Cyber Monday, 28 Nov 2026

Five honest options for the weekend after today's +15% price rise, ranked best first. All times are Athens time.

## 0. The facts this is built on (read from the live database, read-only, 28 Nov 2026)

- 58 active pieces, $513 to $29,900. Five are over $20,000 (leather blazer $29,900, double rider $25,300, dice necklace $22,425, Rolling Stones tote $21,275, large cemetery duffle $21,275). Most pieces cost between $1,000 and $15,000.
- The old prices (before +15%) are in `catalogue/mysterious-archive/prices-before-15pct-2026-11-28.json`. Old price = new price / 1.15. On a $1,000 piece the old price is $869.57, on a $5,000 piece $4,347.83, and on a $20,000 piece $17,391.30.
- **Shipping is already free on every order** (`stores.ship_always_free = true`). "Free shipping" can't be sold as a Black Friday perk, because it isn't new. An express, insured upgrade would be new.
- **Returns are already open-ended.** The policy says "Every customer is welcome to a refund", with no time limit. "Extended returns" can't be advertised, because nothing is being extended. This was on the list to consider, and it is dropped for that reason.
- There is 1 order (state `new`) and no paid order on the site. There is no Meta pixel.
- Campaign email only reaches *verified* addresses through the Cloudflare binding (see the mysterious-archive skill, 2026-11-15). **So the weekend can't be emailed to the customer list** until outbound mail moves to Resend or the addresses are verified. Whatever is picked here only reaches people who come to the site or DM.
- The offer system already exists: minimum offer 50% of list, and an accepted offer becomes a one-use OFFER code with a 6 h link. The BuyBox does not show compare-at (was) prices today, so any was/now option needs a build.
- Payments: Card, Apple Pay, Klarna, Cash App Pay and Link are on in Stripe. Affirm is not available on the account. PayPal is not live yet.

## 1. The legal rule, in one paragraph

Under the EU Omnibus rule (Price Indication Directive Art. 6a, Commission Notice 2021/C 526/02), any announced price reduction has to be measured against the **lowest price charged in the previous 30 days**. The Dutch regulator ACM's 2025 guideline spells out that this covers a **% off ("30% off")**, a **value reduction ("50 euros off")**, a **"was" price**, and general deals such as **"20% off everything"**. The FTC's Guides Against Deceptive Pricing (16 CFR 233.1) set the same test in the US: the reference price must be one the item was openly offered at "for a reasonably substantial period of time", and not one that "was not maintained for a reasonable length of time". The new prices have been live for less than one day, so **the reference for this weekend is the OLD price**.

What follows:

- Any % or $ off has to land **below the old price** to be a reduction at all. A 15% "discount" off the new price is a reduction of zero, and calling it one is deceptive.
- **Things that are not a price reduction stay outside the rule:** an express shipping upgrade, a gift, financing, and individually negotiated offer prices. The general rule against misleading claims (UCPD / FTC Act §5) still applies to all of them, so they have to be true and new.
- A real reduction has to show the old price as the "was" price. Every buyer will then see that the piece was cheaper yesterday.

## 2. What the top resellers did (2025, the last full season with sources)

| Reseller | Black Friday / Cyber Monday 2025 | Source |
|---|---|---|
| **Fashionphile** | 10% off *select styles*, code BF2025. Early access 19 Nov for PurseBop readers, public 20–30 Nov. Cyber Monday 10% with code MONDAY. | PurseBop, PurseBlog |
| **Rebag** | "Biggest sale of the year": 20% off with SAVE20 | Grazia US, PurseBlog |
| **Vestiaire Collective** | Sellers opt in to an automatic % cut, but **only on items under €5,000 / $5,500**. Pricier items are left unchanged. | Vestiaire seller FAQ (FR) |
| **What Goes Around Comes Around** | "Up to 30% off sitewide for a limited time" with early access. Prices behind "Reveal price". Affirm/Klarna shown. Warns that one-of-a-kind pieces sold during the sale do not come back. | WGACA blog, 21 Nov 2025 |
| **Farfetch** | Extra 20% on items *already on sale* only. 2026: applied automatically over €125, 17 Nov to 1 Dec. | blackerfriday, Farfetch T&Cs, Discoup |
| **SSENSE** | Up to 50–60% off season stock (mostly new, not resale). | blackerfriday, Narcity |
| **1stDibs** | "Up to 60% off" Cyber Week, seller opt-in only | Dwell, Domino, 1stDibs terms |
| **The RealReal** | No 2025 Black Friday code found. Ongoing $25 off a first order. In 2021 it reported Black Friday as its biggest GMV day ever, +49% over the four days, with AOV around $514. | DealNews, The Fashion Law |
| **Grailed** | No platform sale found. Grailed's own advice to sellers is to drop prices / use tags over Cyber Weekend. | Grailed (2020 post) |
| **Bezel** (luxury watches, comparable ticket) | CEO: avoids blanket %-off messaging to protect value. Holiday sale section plus concierge chat. Cyber Monday was its best day ever, about 3x the previous year. | Modern Retail, 3 Dec 2025 |

**What the pattern shows for high-ticket pre-owned:**

1. Discounts are small (10–20%), on *select* pieces, and the top end is usually left out. Vestiaire leaves out everything over $5,500.
2. Early access and a defined window (about 10 days) are used as a privilege, not as a markdown.
3. Pay-over-time is shown everywhere. Adobe: Cyber Monday 2025 set a record of $14.25B online, with more than $1B through BNPL, the first time BNPL passed $1B in a day.
4. Watch-tier resale (Bezel) wins with service (concierge, instant answers) rather than % off.

**Evidence on what moves high-ticket conversion** (mostly vendor-published, so the size is uncertain):

- Jomashop, after adding Affirm monthly payments: AOV +200%, conversion +7% (Retail TouchPoints).
- Klarna merchants report AOV +45% when shoppers pay in four instalments (CNBC).
- Fine-jewellery sellers: conversion +5–6% (Digital Commerce 360).
- Easy returns: a meta-analysis of 21 papers (Janakiraman et al., *Journal of Retailing* 2016) finds that lenient policies raise purchases more than returns. The store already has this, so it should be **said loudly** rather than "extended".

## 3. The five options (ranked best first)

Every cost below is what Alex gives up per sale compared with selling at today's price with no Black Friday.

### Option 1 (best): Instant offers weekend

- **Offer:** Fri 28 Nov to Mon 30 Nov, ending Tue 1 Dec 06:59 Athens (Mon 23:59 New York). Any signed-in offer **at or above the piece's 30-day price** (the old price, which is 87% of today's price) is **accepted on the spot**. The buyer gets the usual one-use OFFER link at once. Offers below that go to Alex as normal (accept, counter or decline). No % is published.
- **On the site:** a thin black bar reading "BLACK FRIDAY WEEKEND · OFFERS ANSWERED INSTANTLY · ENDS MONDAY MIDNIGHT (NY)" with a live countdown. The Make an offer button gets a small badge, "Instant answer this weekend". In Messages, the accepted reply is a system line ("Offer accepted"). No AI-written text.
- **Cost vs no Black Friday (maximum, only when the buyer offers exactly the floor):** $1,000 piece → $130. $5,000 piece → $652. $20,000 piece → $2,609. When nobody offers, the cost is $0. Pieces sold at the asking price cost $0.
- **Likely effect:** this is the strongest fit. The buyers here already negotiate (Vestiaire/Grailed/Depop culture), and the weekend adds urgency with no published markdown. Bezel's best-ever Cyber Monday came from service, not %.
- **Risk:** legal risk is low, as long as no % or "up to X% off" is published (that would become an announced reduction). It changes the rule that "Alex answers every offer personally", so it needs his OK. Two buyers could auto-win the same piece; the existing one-unit guard decides who pays first.
- **Build:** about 3–4 h. In `createOffer`, if the offer is at or above the stored old price and the time is inside the window, call `acceptOffer`. Add the bar and the badge. Then test end to end with no charge.

### Option 2: Black Friday privileges, no price change

- **Offer:** every order placed this weekend ships **express, insured and signed-for, worldwide, at no charge** (new, because shipping today is free standard). It also comes with a **gift box and a handwritten card** (Alex chooses the gift; no Chrome Hearts claims). The "refund for everyone" policy is stated in the bar.
- **On the site:** a bar reading "BLACK FRIDAY WEEKEND · FREE EXPRESS INSURED DELIVERY WORLDWIDE · GIFT-BOXED · ENDS MONDAY" with a countdown. A line in the buy box: "Express insured delivery + gift box, this weekend".
- **Cost (estimates; ask the carrier for a quote):** FedEx declared value is $1.65 per $100 over $300 (2026 schedule). That is $17 on $1,000, $83 on $5,000 and $330 on $20,000. Add the express upgrade, about $50–150 depending on country, and a gift of about $40. All in, roughly **$110–210 on $1,000, $170–270 on $5,000, $420–520 on $20,000**. FedEx caps declared value on jewellery, so jewellery may need third-party insurance. Check before promising "insured".
- **Likely effect:** moderate. It keeps the +15% fully intact. Gifting season makes the gift box and express delivery real reasons to buy now, but it is weaker as a "deal" signal.
- **Risk:** legal risk is very low. The only risk is promising a delivery speed or insurance that the carrier won't honour.
- **Build:** about 1–2 h. Bar, buy-box line and checkout note. No price or code changes.

### Option 3: Own it now, pay over time, plus early Cyber Monday access for account holders

- **Offer:** Klarna messaging on every product page, with "Pay in 4, interest-free" up to $2,000 and "monthly payments up to $10,000, subject to approval" (Stripe's US Klarna limits). Signed-in customers get the Cyber Monday privileges (Option 1 or 2) from **Sun 29 Nov 18:00 New York (Mon 30 Nov 01:00 Athens)**, before everyone else.
- **On the site:** under the price, "or 4 interest-free payments of $X with Klarna" (Stripe Payment Method Messaging). The bar reads "CYBER MONDAY OPENS EARLY FOR ACCOUNT HOLDERS · SIGN IN". **Never write "0%" on monthly financing**: Klarna sets that rate, and it is not always 0%.
- **Cost:** the extra fee only applies when the buyer picks Klarna. Stripe Klarna is 5.99% + 30¢ against about 2.9% + 30¢ for a card, so roughly +3.1%: **$31 on $1,000, $155 on $5,000. The $20,000 piece is not eligible** (over $10,000).
- **Likely effect:** a real lift on pieces up to $10,000, where most of the catalogue sits. Jomashop/Affirm AOV +200% and conversion +7%; Klarna AOV +45%; Adobe Cyber Monday BNPL over $1B. It does nothing for the top five pieces. PayPal Pay Later (Pay in 4 up to $1,500, Pay Monthly up to $10,000) is added when PayPal goes live.
- **Risk:** low. The wording has to match Klarna's terms exactly.
- **Build:** about 2–3 h. Messaging element, bar, and a signed-in check for the early window.

### Option 4: A real 10% off, measured from the 30-day price, on pieces up to $5,500

- **Offer:** 10% below the old price on every piece whose old price is $5,500 or less (the Vestiaire cap; 39 of the 58 active pieces, some of them clothing that the catalogue hides). Fri to Mon. Pieces above that are not included.
- **On the site:** the price shows as "~~$870~~ $783 · −10%", with the permanent line "Was = our lowest price in the last 30 days". The bar reads "BLACK FRIDAY · 10% OFF PIECES UNDER $5,500 · ENDS MONDAY" with a countdown, and the cards get a "Black Friday −10%" badge.
- **Cost vs no Black Friday:** $1,000 piece → sells at $783, a cost of **$217**. $5,000 piece → $3,913, a cost of **$1,087**. $20,000 piece → not included ($0; if it were included, $4,348). That is 21.7% of today's price, because the 15% rise is given back first.
- **Likely effect:** the clearest "deal" signal, matching Fashionphile (10%) and Rebag (20%). But every buyer sees that the piece cost less yesterday, which weakens the new prices after the weekend.
- **Risk:** low legally, as long as the was-price is exactly the old price and the 30-day line is shown. The commercial risk is high: it costs about 22% of price on each sale.
- **Build:** about 3–4 h. Set compare-at to the old price and price to 90% of old for the eligible variants, then restore them on Tue 1 Dec 07:00 Athens. The BuyBox and cards have to learn to show was/now (they don't today).

### Option 5: Tiered $ off, measured from the 30-day price (bundles fall here too)

- **Offer:** $150 off pieces from $1,000, $600 off from $4,000, $2,500 off from $15,000. Each amount is **taken off the old price**, never off today's. A belt and a buckle in one order count as one piece for the tier. That is the only honest form of the bundle; a "set price" compared with today's prices raised the same day would be misleading.
- **On the site:** "~~$4,348~~ $3,748 · Black Friday −$600", with the 30-day line and a tier table in the bar ("$150 · $600 · $2,500 OFF · ENDS MONDAY").
- **Cost vs no Black Friday:** $1,000 → $870 − $150 = $720, a cost of **$280**. $5,000 → $4,348 − $600 = $3,748, a cost of **$1,252**. $20,000 → $17,391 − $2,500 = $14,891, a cost of **$5,109**.
- **Likely effect:** big round dollar numbers read well on expensive pieces, but this is the most expensive option per sale and the hardest to explain.
- **Risk:** legal risk is low if every amount is taken from the old price. Advertising "$600 off" from today's price would be a fake reduction (the real reduction on a $5,000 piece would only be $52). The commercial risk is the highest of the five.
- **Build:** about 4–5 h. Per-variant prices for each tier, a was/now display, and a restore job afterwards.

## 4. Pick

**Option 1, stacked with Option 2.** Neither announces a price reduction. Together they keep the +15% intact, are legal in the US and the EU, and fit how pre-owned Chrome Hearts buyers already buy. The worst case per sale is yesterday's price plus about $100–500 for delivery and the gift.

## Sources

- Fashionphile 2025: [PurseBop early Black Friday](https://www.pursebop.com/black-friday-starts-early-hermes-and-chanel-highlights-to-shop-today-at-fashionphile/), [PurseBlog](https://www.purseblog.com/bag-deals/black-friday-at-fashionphile-starts-now/)
- Rebag 2025: [Grazia US](https://graziamagazine.com/us/articles/best-luxury-black-friday-sales-2025-fashion-beauty/), [PurseBlog round-up](https://www.purseblog.com/bag-deals/the-best-2025-black-friday-deals-all-in-one-place/)
- Vestiaire seller Black Friday (cap €5,000/$5,500): [Vestiaire FAQ (FR)](https://faq.vestiairecollective.com/hc/fr/articles/40886040960145-Vendeur-Black-Friday-comment-%C3%A7a-fonctionne)
- WGACA 2025: [WGACA blog](https://www.whatgoesaroundnyc.com/en-bo/blog-blackfridaydesignerdealsearlyaccess.html)
- Farfetch: [blackerfriday](https://www.blackerfriday.com/?p=839), [Farfetch promotion terms](https://www.farfetch.com/pl/promotion-terms-and-conditions), [Discoup 2026](https://www.discoup.com/it/news-farfetch-abbassa-di-un-altro-20-il-prezzo-di-7-articoli-in-saldo-su-10-oltre-i-125eu-di-spesa.html)
- SSENSE: [blackerfriday](https://www.blackerfriday.com/ssense), [Narcity](https://www.narcity.com/the-ssense-cyber-monday-sale-is-so-good-you-can-get-up-50-off-everything-right-now)
- 1stDibs: [Dwell](https://www.dwell.com/article/best-home-design-cyber-monday-sales-0fe3174d), [Domino](https://domino.com/style-shopping/black-friday-editor-picks), [1stDibs terms](https://www.1stdibs.com/shop/terms-and-conditions)
- The RealReal: [The Fashion Law (2021 results)](https://thefashionlaw.com/?p=61892), [DealNews](https://www.dealnews.com/features/the-realreal/promo-codes/)
- Grailed: [Grailed fees](https://support.grailed.com/hc/en-us/articles/30282580172045-What-are-the-fees)
- Bezel / holiday resale: [Modern Retail, 3 Dec 2025](https://www.modernretail.co/operations/luxury-resale-is-angling-to-be-the-big-winner-of-this-years-secondhand-gift-boom/)
- Adobe Cyber Monday 2025: [Adobe](https://news.adobe.com/news/2025/12/adobe-cyber-monday-hits-record)
- BNPL lift: [Retail TouchPoints / Jomashop](https://www.retailtouchpoints.com/features/retail-success-stories/luxury-e-tailer-boosts-aov-200-with-monthly-payment-option), [CNBC](https://www.cnbc.com/2021/09/25/why-retailers-are-embracing-buy-now-pay-later-financing-services.html), [Digital Commerce 360](https://www.digitalcommerce360.com/?p=1016932)
- Returns meta-analysis: [Journal of Retailing 2016 (EconPapers)](https://econpapers.repec.org/RePEc:eee:jouret:v:92:y:2016:i:2:p:226-235)
- EU 30-day rule: [ACM 2025 guidelines (PDF)](https://www.acm.nl/system/files/documents/guidelines-regarding-price-indications-and-comparisons.pdf), [Commission, Price Indication Directive](https://commission.europa.eu/law/law-topic/consumer-protection-law/unfair-commercial-practices-and-price-indication/price-indication-directive_ro), [Baker McKenzie on CJEU ruling](https://insightplus.bakermckenzie.com/bm/international-commercial-trade/european-union-the-cjeu-confirms-that-a-price-reduction-must-be-calculated-based-on-the-lowest-price-in-the-last-30-days)
- US: [16 CFR 233.1 (Cornell LII)](https://www.law.cornell.edu/cfr/text/16/233.1)
- Klarna via Stripe (limits, fee): [Stripe Klarna docs](https://docs.stripe.com/payments/klarna), [Stripe BNPL](https://docs.stripe.com/payments/buy-now-pay-later), [Stripe pricing](https://stripe.com/pricing)
- PayPal Pay Later limits: [PayPal Pay Monthly](https://paypal.com/paymonthly), [PayPal Pay in 4](https://www.paypal.com/us/for-you/pay-in-4)
- FedEx declared value 2026: [FedEx surcharge changes 2026 (PDF)](https://www.fedex.com/content/dam/fedex/us-united-states/services/surcharge_and_fee_changes_2026.pdf)

Not verified: the Commission Notice's own text on whether individually negotiated offers fall outside Art. 6a (EUR-Lex would not load from here). Option 1 is kept safe by never publishing a %.
