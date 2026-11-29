# Mysterious Archive — October 16, 2026
Build in existing Kerberos / Shop Admin, preserve other stores. Preview first; buy domain through Cloudflare when ready. User explicitly authorized building and deployment.
Vestiaire-inspired clean white storefront and checkout under Mysterious Archive branding. At least 20 distinct real products: hats, jewelry, dice necklace, sunglasses, belts, buckles and Timberland shoes. Exclude hoodies and clothing. Include own stock rejected by marketplaces. Do not count duplicate photos as products or offer sold stock.
White product backgrounds authorized for own site only; preserve originals and all product details, marks and wear. Never alter existing marketplace listing photos.
Use user-specified prices; sunglasses $2,899, tongue hat $2,850, black cross-patch hat $3,800, rectangular star buckle $3,800, tongue wallet chain $4,500, size-34 Celtic roller belt $4,200. Wholesale negotiation estimates do not replace store prices.
User will connect Stripe later. Never connect another store's processor or make live test charges. Preserve existing orders, variant IDs and all unrelated store data.
Ultra Cursor is deferred; preserve its unfinished work.

October 17 update: user approved both NYC dog tag ($1,450) and sculpted heart pendant ($1,750) submissions, including Vestiaire compliance confirmation. Both confirmed submitted: product IDs 72437112 and 72437117. Original image files retained; nine white-background images in output/vestiaire/white-nyc-tag and white-heart.
Catalogue has 25 accessories (24 available, one sold). Clothing remains preserved in admin but excluded from archive storefront. Publish only white-background/cutout product photographs; retain original galleries in products-with-original-galleries.json rather than showing wood/background photographs. New four pendants have complete white galleries. Older products currently show their white cover only. Timberland photographs and price are still missing; do not invent them.
User explicitly requested the website LIVE in Shop Admin on October 17. Publish through the existing Kerberos worker, preserving existing stores and checkout fixes. Stripe remains unconnected by user choice; checkout must not charge or use another store's processor. Domain will be bought through Cloudflare later.

October 17 design correction: use the existing SCRIPT logo from sites/mysterious-archive/assets/logo_black.png (transparent black artwork) throughout storefront, certificates, bag and checkout. Never substitute a typeset serif wordmark. Product pages must expose ALL product photographs, not cover-only: 123 photographs across 25 products restored. White covers stay first; original detail photographs preserve their evidence/backgrounds. Customer explicitly rejected the cover-only galleries.
Add a pale-green badge reading “Authenticated” in the buy box, linking to /archive/certificates. The certificates page describes Mysterious Archive’s own inspection/authentication record; use the existing independent authentication report as basis. Do not invent individual issued certificate IDs, lab accreditation, signatures or manufacturer endorsement.
Product UI follows the actual Vestiaire reference: centered designer/title, vertical thumbnails and main image on left, price/condition/authentication and purchase controls on right. Stripe remains disconnected until user approves design. Existing Stripe provider already sets automatic_payment_methods[enabled]=true; payment methods are account/country/customer eligible, not fake buttons. Do not promise PayPal universally.
Production deployment + GitHub push was rejected by automatic approval review (shared-worker impact and unverified remote). Do not bypass. Continue user-facing review preview; user now explicitly requires website approval before connecting Stripe.

Role handoff (Alex, October 17): Claude takes over website design/implementation. Codex focuses on listing items and catalogue management. Sent the complete public requirements brief to Claude Code's existing “Kerberos Phase 1 database setup” session https://claude.ai/code/session_0181L2kuKeioRLEVYRzeLmhY ; message delivery verified in conversation, Claude working. No private source bundle uploaded: automatic approval review rejected that payload, so the handoff used only public review links and user requirements. Latest review version uploaded: c34b6d6c-8a35-4eb2-9391-d59cc7e7d270, alias unchanged. Do not continue website implementation without renewed user direction.

## 2026-10-23 checkout audit (Claude, read-only, no charge, no order)
- DB: store `mysterious-archive`, domain mysteriousarchive.com connected + SSL active (www redirects), Stripe provider connected 2026-10-23 08:54 and primary, 59 active products, 0 orders, 0 payments.
- Live checkout (headless Chrome, desktop + mobile): Payment Element offers Card, Bank, Cash App Pay, Klarna, Link. NOT offered: Affirm (not enabled on the Stripe account or not eligible), Apple Pay (needs Stripe Dashboard → Settings → Payment method domains → add mysteriousarchive.com; the association file already answers 200 on the domain). Headless Chrome cannot show Apple Pay, so only the Dashboard shows its state.
- Bug found: the payment form is the Black Reaper night/lime theme (`KNEELER_APPEARANCE`) on the white archive page. Fixed in the repo with `ARCHIVE_APPEARANCE` (white, black accents). NOT deployed.
- DEPLOY HAZARD: the live worker (kerberos) was last deployed outside this branch (wrangler 2026-10-23 00:13–00:17, then dashboard 07:58–08:19). The live bundle has code that is not in git (The Haunted Projector page, `ma-checkout__line-body`) and lacks code that is on this branch (Black Reaper "2ND ONE 50% OFF" pop-up). Deploying from this branch deletes the first, deploying the other tree deletes the second. Never `wrangler deploy` until the other tree is pushed and merged here.
- I loaded the live checkout 4 times in a headless browser: each load creates an unpaid PaymentIntent (no charge, no order).

## 2026-10-24 where the real Mysterious Archive source lives (Alex relayed from Codex)
- Newest source is ONLY on Alex's Mac: `/Users/helios/Documents/Codex/2026-09-28/i-want-you-to-help-me/work/mysterious-archive-chat`, git branch `codex/mysterious-archive-chat` (commits 48c5672, 85e9b94), never pushed (that Mac has no GitHub login). Cloudflare credentials for it: `.dev.vars` in `.../work/mysterious-archive/` (never paste or commit values).
- Live on the `kerberos` worker (wrangler deploys 2026-10-24, latest e6dced08 at 13:28 UTC): offers by email sign-in, Customer messages in Shop Admin, private 12-hour accepted-offer checkout links, new bag with photo/reference/size/condition, one-unit-per-piece safeguards. None of this is in this repo.
- RULE: do NOT `wrangler deploy` from this repo/branch. It would erase all of the above. Edit and deploy only from that Mac folder (a Claude Code or Codex session opened in it): `npx react-router typegen && npx tsc --noEmit && npm run build`, then `npx wrangler deploy` with the credentials loaded from `.dev.vars`. No test purchase, ever.
- Still to do there: Vestiaire-style sticky buy card (big Add to bag + Make an offer), account Messages tab with the purchase button and 12 h timer, white Stripe payment form (`ARCHIVE_APPEARANCE`, commit 5895d2a here), logo as the browser-tab icon (public/archive-icon.png is a squashed wordmark: use a cropped M), Affirm/Apple Pay via Stripe Dashboard, own verified email sender for mysteriousarchive.com.

## 2026-10-24 Alex's requirements for the buy box, offers and accounts (his words, settled)
- Product page buy box = Vestiaire Collective: a STICKY card with three big buttons: **Buy now**, **Add to bag**, **Make an offer**. Large, same width, always in reach (sticky bar on mobile).
- Make an offer requires an account. Sign up / sign in with **email, Google, Apple or phone**. Every account lands in the customer list in Shop Admin.
- Submitting an offer opens the **Messages** tab in the customer's account with the offer as the first message (like Vestiaire). Alex answers PERSONALLY in Shop Admin → Customer messages: accept, reject, or write anything. No AI replies, ever.
- Accepted offer = private checkout link at the agreed price, 12 hours, only that buyer and that item, with a purchase button in their Messages tab and the countdown.
- One unit per piece (museum pieces). No test purchases or test charges.
- Apple sign-in needs his Apple Developer account (Services ID + key); phone sign-in needs an SMS provider; Google needs a Google Cloud OAuth client. Ship email code sign-in first (works with what exists), add the others when he provides those accounts.

## 2026-10-25 Claude rebuilt and deployed it from THIS repo (Alex: "I want my Claude to do it and deploy it")
- Live version `e00c7f20-a9dd-4965-b195-ab9fccf8a0dd` (kerberos worker), built from branch claude/kerberos-phase1-db-setup-6vjdq9. This repo is the source of truth again; the "do not deploy from here" hazard above is CLOSED. Codex's Mac-only offers/messages code was replaced, not merged.
- Undo in one command if ever needed: `npx wrangler rollback e6dced08-94ce-4c09-b177-d2587f079867` (Codex's last live version, before this rebuild; it brings back his offers/bag but also removes everything below).
- Built: Vestiaire buy box (`app/storefronts/mysterious-archive/BuyBox.tsx`, `buybox.css`): Authenticated card, Buy now, Add to bag, Make an offer, Chat, sticky bar on phones. Accounts by emailed 6-digit code (`app/lib/ma-offers.server.ts`, routes `archive.api`, `archive.account`), customers land in the Shop Admin customer list. Offers and chats are conversations (tables ma_offers, ma_messages, ma_sessions, ma_login_codes, created by scripts/ma-offers.sql). Admin: Shop Admin → Customer messages (`admin.archive-messages.tsx`): reply, accept at any price up to list, decline. Accept creates a one-use OFFER-xxxx fixed discount, 12 h, bound to that one piece (`offerRefusal` in priceCart), reachable only from the buyer's own signed-in account. White Stripe form (ARCHIVE_APPEARANCE). Bag shows photo, name, reference MA-xxxxxx, condition. One unit per piece enforced in priceCart. Tab icon `public/archive-icon.png` (stores.favicon_url set). Clothing and bags hidden from the archive storefront.
- Tested without any charge or order: 29 library checks against the real database (sign-in, single-use code, offer limits, accept, 12 h window, wrong buyer refused, second piece voids the code, quantity 5 prices as 1, expiry, decline, withdraw, chat), all rows cleaned up; live pages render; the agreed price came out exactly as the offer ($880 on a $1,100 piece at $880).
- NOT done: Google, Apple and phone sign-in (each needs an account of Alex's: Google Cloud OAuth client, Apple Developer Services ID + key, an SMS provider). Verification emails go out as `Mysterious Archive <orders@blackreaper.us>` until mysteriousarchive.com is verified in Resend. Not proven: an accepted offer carried through a real Stripe payment (no live charges), the admin page was type-checked and built but not opened in a browser (needs Alex's login), Affirm and Apple Pay (Stripe dashboard side). The Haunted Projector page that existed only in Codex's build is gone.

## 2026-10-25 later: counter offers, live version a157065d-886a-4e44-84f7-3fd3a7c3988a
- Offers work like Vestiaire: the offer opens in the buyer's Messages tab (account required). In Shop Admin → Customer messages Alex can Accept (at the offered price), Counter (the buyer then accepts or declines it in Messages) or Decline, and write to the buyer at any time. Column ma_offers.counter_cents added.
- www.mysteriousarchive.com had lost its Cloudflare Worker binding (not in the worker domains list); re-bound 2026-10-25 through PUT /accounts/{id}/workers/domains. If www ever answers nothing again, that is the fix. The API token cannot edit DNS records, only worker domains.
- Tests run on the live site with no purchase or charge: 36 product pages with photos, API guards, four buttons in order and equal width, sticky card (desktop) and sticky bar (phone), sign-in prompts, bag, checkout with Stripe form (Card, Cash App Pay, Klarna, Link, Bank), signed-in account page in a real browser incl. sending a message and accepting a counter, Black Reaper pages. Test rows were created and deleted each time.

## 2026-10-25 owner inbox, live chat, live version b7a93b15-fb85-4461-b519-9c804ec61c62
- Alex wanted to manage messages like a Vestiaire seller, on the site itself, not in Shop Admin. Built: private page `/archive/owner` (unlinked, noindex): one long OWNER CODE (20 characters, stored only as a hash in ma_owner_codes). After it, `/archive/account` is the Inbox: every conversation from every customer, Accept / Counter / Decline, message box, tap to open (also on phones), 30-day owner session (cookie ma_owner, SameSite=Strict). 5 wrong tries per IP (15 across the store) lock the page for 15 minutes. Every owner sign-in emails an alert to getsculps@gmail.com. To change the code: insert a new row in ma_owner_codes (hash = sha256(`owner:<storeId>:<code without dashes, uppercase>`)) and set the old rows inactive.
- The code itself is never written in the repo. It was given to Alex once in chat on 2026-10-25.
- Chat: the owner can write before accepting; the customer can write after offering; both sides refresh every 3–5 s while open. Only the owner sees "typing" (ma_offers.customer_typing_at); the customer never sees the owner typing.
- Header: the "Bag ↗" arrow (an emoji on phones) is gone; a bag icon replaces it.
- Phone sign-in: NOT built. Needs Twilio Verify (account SID, auth token, Verify service SID as Worker secrets). Email code sign-in works for any address.
- Tested locally against the real database (22 owner-inbox checks) and on the live site (owner sign-in, inbox, conversation). Locally the API needs `?store=mysterious-archive` because there is no hostname.

## 2026-10-25 home-screen app for the owner inbox (live version 6cbc5c30-c52b-4c9c-8ea5-e38086531c1b)
- The owner Inbox can be added to the iPhone home screen / dock as an app: black tile with the white script logo (`public/archive-app-{180,192,512}.png`), name "MA Inbox", opens full screen at `/archive/owner` (then straight to the Inbox). Manifest `public/archive-owner.webmanifest`, declared by `archive.owner.tsx` and by `archive.account.tsx` only when the owner session is live; customers get a different icon and no app. Inside the app the owner signs in once with the owner code (iOS keeps a separate cookie jar for home-screen apps), then stays in for 30 days.
- Not built: push notifications to the phone (email alerts to getsculps@gmail.com exist). The site already has web-push plumbing (VAPID, push_subscriptions) if Alex wants it.

## 2026-10-25 owner code changed at Alex's request
- Alex chose his own owner code (a phrase he typed in chat; deliberately not written here). The random code given earlier is retired. The site matches the code ignoring case, spaces, dashes and symbols, minimum 10 characters. It is shorter and more guessable than the random one: lockout (5 tries per IP, 15 per store, 15 minutes) and the email alert on every owner sign-in are the protection. Recommend a longer code when he next changes it. Live version bb9a5531-c1e9-485c-8d96-ccab3234d941.

## 2026-10-25 thumbnails (live version dbe2df3e-b5c8-47ae-85f9-9ec8358ff9d2)
- Catalogue cards were showing the pieces small inside big white margins. `scripts/ma-thumbs.mjs` cuts the empty white away from each cover photo, fits it into a 4:5 white tile (88% fill), saves webp to R2 (`ma-t-<handle>-<hash>.webp`, served at /media/) and stores the URL in products.images[0].thumb. The product page gallery keeps the original photos. Cards use `thumb` and fall back to the full photo.
- NEW PRODUCTS: run `node scripts/ma-thumbs.mjs` after listing (needs DATABASE_URL, Cloudflare vars, ImageMagick); products without a thumb still show their normal photo.
- Product page gallery thumbnails: 88x110 vertical strip on desktop, a horizontal strip of 72x90 on phones (were 52x65 and 40x50).
- Accepted offers last 6 hours (OFFER_HOURS in app/lib/ma-shared.ts).

## 2026-10-25 photo ad
- First photo ad: every in-stock piece (36, no clothing or bags) on one white picture with the script logo and one quiet line "CHROME HEARTS · AUTHENTICATED · MYSTERIOUSARCHIVE.COM". 4:5, 2160x2700, `design/mysterious-archive/ads/all-pieces-4x5.jpg`. Made by `node scripts/ma-ad.mjs` (reads the live catalogue, uses the cropped thumbnails, rerun when stock changes). No prices, codes or delivery words in the picture (customer copy rule). Ad copy for Meta still to write when Alex says so.

## 2026-10-25 Stripe and Live View audit
- Stripe read through the API from inside the Worker (owner-only `owner-stripecheck`, no key printed, no charge): live keys, acct_1UTY4sQLdkw3Dr0q, US, charges and payouts enabled, nothing due, business URL https://mysteriousarchive.com, name MYSTERIOUS ARCHIVE, descriptor MYSTERIOUS ARCHIVE, MCC 5691, Apple Pay domain mysteriousarchive.com registered, Card / Apple Pay / Klarna / Cash App Pay / Link on. Affirm shows "on (not available)": the account has no Affirm capability. Support email is empty in Stripe's business profile (set it to mysterious@mysteriousarchive.com). Bank accounts are not visible to the key.
- FOUND AND FIXED: the Stripe webhook pointed at https://mysteriousarchive.com/archive (it answers 405), so a paid order would never have been marked paid by the webhook. Replaced with https://mysteriousarchive.com/webhooks/stripe (events payment_intent.succeeded, payment_failed, charge.refunded, charge.dispute.created), new signing secret stored encrypted, proven with a signed customer.created delivery that the site accepted, old endpoint deleted.
- Live View stopped recording Mysterious Archive visits when I rebuilt the site on 2026-10-25 (the rebuilt catalogue pages did not call track() or load the heartbeat; the last event was 03:17 UTC). Fixed: every catalogue and product page now records a `view` event (millisecond timestamp, device, place, ad source), sets the visitor cookie and runs the heartbeat every 5 seconds (was 20). The owner's own browsing is not counted. Not counted by design: bots, previews, headless browsers.
- `owner-stripecheck` stays as a read-only owner op.

## 2026-10-31 FATAL checkout bug found and fixed (a client tried to pay for a $4,000 belt and got "setup_future_usage (off_session) does not match (null)")
- Cause (traced in code): the browser's Elements were told NOT to save the card for this store (checkout.tsx, matching commit 5f4d000), and the page's first intent was made with saveCard:false (checkout.tsx:919). But the intent the browser fetches at pay time, `app/routes/checkout.intent.tsx`, called createIntent WITHOUT saveCard:false, so that intent carried setup_future_usage=off_session. Stripe refuses a confirm when the two disagree. Same failure for any cart that reused an older stored intent.
- Fix (live version 2d623819-2dd6-4daa-8a35-5276b7c4e18d): checkout.intent.tsx passes saveCard:false for this store, never trusts the 15-minute stored secret on this store, and drops any unpaid intent that carries setup_future_usage so a fresh one is made. PaymentIntent now exposes setupFutureUsage. Nothing was charged and no order was made.
- NOT proven: a real card payment end to end (no live test charges, ever). Alex should ask the customer to try again.

## 2026-10-31 legal pages and company line (live 7826bdeb-c883-4099-a53f-11a81184c757)
- Vincent (a buyer) pointed out: no legal mention, no company name, nothing official. Added /archive/terms, /privacy, /returns, /shipping, /contact, /about (`app/storefronts/mysterious-archive/legal.tsx`), a legal links row and a company line (Mysterious Archive · New York, NY, United States · mysterious@mysteriousarchive.com) in the footer of the storefront and the account page.
- Written only from what the site already says and does. NOT known and NOT invented: the legal business name and street address (set LEGAL_ENTITY in legal.tsx and Shop Admin → Settings when Alex gives them). Policy choices made for Alex, to confirm: 7 days to report a piece not as described, change-of-mind returns not offered, 6-hour offer links, Meta pixel mentioned in Privacy.

## 2026-10-31 final round (live 35338601-8b1e-4e92-855f-a2e61fce789d)
- Checkout summary now shows the piece's photo; cart and checkout footers carry Terms/Privacy/Returns/Shipping/Contact/About; policy pages rewritten (numbered, linked, no sentence ends on the email address, "Questions?" card).
- Category names were iPhone-Safari system blue (bare <button>): now #171717 in theme.css. Loader asks DB/R2/session at once, policy pages skip the catalogue (18 KB instead of 93 KB, 0.3 s), certificates cached 60 s.
- Discount code JUSTFORVINCENT: fixed $500, one use, no expiry (Alex's code, 2026-10-31). Change it in Shop Admin → Discounts.
- Cloudflare rate-limits `wrangler deploy` after ~6 deploys in an hour ("Retry-After" 60-130 s). Batch changes into one deploy; never run two deploys at once.
- Verified live, no charge: all pages 200, checkout PaymentIntent setup_future_usage=null, total with the code $3,550. A real card payment end to end is NOT proven.

## 2026-11-03 company identity on the site (live version b851774d-d291-47dc-ba6b-e930cf186766)
- A customer asked who is behind the site. Alex gave: company **AIGIS LLC**, owner **Alexandros Bougiouklis**. Every archive footer now reads "Mysterious Archive is the trade name of AIGIS LLC, owned and operated by Alexandros Bougiouklis." (`CompanyLine`, `COMPANY_STATEMENT` in `legal.tsx`), and the sentence is also on About ("The company"), Contact, Terms ("Who is selling") and Privacy ("Who we are"). `stores.legal_name` = AIGIS LLC.
- NOT published, on purpose: a street address and the state of formation. AIGIS LLC was Administratively Dissolved (Tax) in Wyoming on 2025-07-09 (see payments skill): reinstate it and get the Good Standing certificate before adding "a Wyoming limited liability company" or any address, and before a processor or customer checks the state record.

## Never say "one of one" on Chrome Hearts (Alex, 2026-11-15, angry)
Chrome Hearts pieces are produced in runs, not unique. NEVER write "one of one", "1/1", or "unique" for a Chrome Hearts item in any listing, email or page. Say "genuine", "authenticated", "pre-owned", the condition. This applies to Mysterious Archive and flip.

## 2026-11-15 campaign sender + welcome pop-up (Claude, live version 5c2d7802-73ba-4b17-88bf-8ffeeef191d6)
Two features built into the live Kerberos app, MA only, deployed from branch claude/kerberos-phase1-db-setup-6vjdq9. Healthz/storefront/checkout/intent all verified green after deploy (no charge).

### Feature 1 — "Send an email" in Shop Admin → Marketing → Campaigns
- `app/routes/admin.marketing.tsx` now has a real `action` (admin-authenticated via requireUser). Compose subject + HTML body and send to (a) one customer email, or (b) the whole marketing audience. MA only; other stores get a plain "not connected" state.
- Audience = `audienceEmails()` in `app/lib/ma-popup.server.ts`: checkout-consent order emails ∪ consented customers (incl. pop-up email leads) ∪ marketing_subscribers emails, de-duped.
- Sends through `sendCampaignEmail()` in `app/lib/email.server.ts`, which reuses the existing `send()` path (Cloudflare EMAIL binding for mysteriousarchive.com, from `mysterious@mysteriousarchive.com`). A full HTML document is sent as-is (unsubscribe footer injected before `</body>` for marketing sends); a fragment is wrapped in the branded shell. Marketing sends carry one-tap `List-Unsubscribe` + postal address and skip suppressed addresses (`isSuppressed`). The sender MUST carry a display name (`Store Name <addr>`), or the binding rejects it with "Incorrect type for the 'name' field".
- **LIMITATION FOUND LIVE (not a code bug):** the Cloudflare EMAIL binding (`send_email`, Email Routing) only delivers to **verified destination addresses**. Sending the erwan email to randomcliptwitch@gmail.com returned `E_RECIPIENT_NOT_ALLOWED: destination address is not a verified address`. MA has 1 order and 0 email events — this path has never delivered to an external customer. To email real customers, either verify each recipient as a destination in Cloudflare Email Routing, or move MA's outbound to a real ESP (Resend) with mysteriousarchive.com verified. Owner-verified addresses (getsculps@…) do work. erwan's email was composed and submitted but NOT delivered.

### Feature 2 — welcome pop-up on the storefront
- Tasteful white card in `app/routes/archive.tsx` (`WelcomePopup`): offers X% off for an email OR phone, shows once per visitor (`localStorage ma_welcome_v1`), dismissible, mobile-friendly, appears ~3.5s in. Posts to `/archive/api/subscribe` (new op in `archive.api.tsx`).
- **The discount % is a store setting**: `stores.welcome_popup_percent` (default **10**, Alex sets the exact % — NOT 50) and `stores.welcome_popup_enabled`. Change it in the DB / Shop Admin settings; the pop-up copy and the code update automatically.
- `subscribeLead()` (`app/lib/ma-popup.server.ts`) stores the lead: email leads → `customers` (marketing consent) AND `marketing_subscribers`; phone-only → `marketing_subscribers` (new table, added via `scripts/ma-popup.sql`, applied to prod). It ensures/refreshes the standing **WELCOME** percentage code (kind=percentage, value=the setting, once-per-customer, no limit, no expiry) — a real code that works at checkout. It is `oncePerCustomer`, so `publicOffer()` never promotes it store-wide.
- Verified live: email, phone-only and invalid submits all behave; WELCOME discount row created at 10%; test leads cleaned up.

## Pricing lesson (Alex, 2026-11-16, furious: "can you even research")
Chrome Hearts leather pieces are priced off the specialist dealers (Shengli Road Market, Wararni, Savonches, Kenny NYC, CLB23, YP Collective), not off the lowest Justin Reed/Grailed/eBay number. Never throw out the high dealer listings as "not real": they ARE the market for rare pieces. Comps found 2026-11-16 (asking): multicolor cross patch backpack $25,000 (Kenny NYC, sold out), $38,500 (Savonches, sold out), $97,200 (SRM), $103,464 (Wararni), low outlier $9,000 (Justin Reed); black all-over cross patch duffle $14,500-17,500 pre-owned (Savonches, YP Collective), $45,200 new (SRM); red cross patch duffle $13,999 (CLB23, sold out), multicolor duffles $15,000-23,000 and $18,000 sold on Grailed; patent roller belts $4,400 (Grailed leopard patent), $6,400-6,600 (TheRealReal), $8,000 (Justin Reed, sold out), $13,000 full roller. Always give the dealer range first and say which listings sold out.

## Fleur Knee Leather Cross Patch Pants: what the inside tag is (researched 2026-11-17 through the genie, Reddit)
- Dealer name: "Chrome Hearts Fleur Knee Leather Cross Patch Pants". Black calf leather, leather cross patches, fleur-de-lis at each knee, silver fly button, rivets and back-pocket plate. Dealer asks seen: $6,500 (Savonches, 12 patches, "V.I.P custom order", wash tags missing) and $14,800 (CLB XXIII, black/blue cross patch leather pair, no fleur knee).
- Reference pair judged AUTHENTIC by the moderator of r/chromeheartlc (post "LC on leather pants", 15 Jun 2023, a plain fleur-knee pair, asking 4.5k CAD): inside the back of the waistband is a LEATHER label stitched on all four sides, embossed "CHROME HEARTS" in gothic letters on a scroll banner with "USA" underneath, and a small leather tab stitched below it (the size tab; on that pair it is blank or cut). No fabric wash tags are visible in its ten photos. Button fly with silver buttons, silver plate on the back right pocket.
- The moderator's words on what proves it: "The weight and grain of the leather and the overall shape cannot be replicated easily." Another member: the leather comes from Libra Leather.
- Photos saved in `catalogue/mysterious-archive/reference/fleur-knee-leather-pants/`.
- Reddit refuses the container; it opens through the genie (aquarius_act). The post's gallery only reads through a plain viewer (redlib).
- Size 36 reference (r/chromeheartlc, "LC on Early 2000s CH leather pants", 21 Apr 2024, two moderators: "would be very shocked if this is not legit", "Lg"): the same stitched leather waistband label, "CHROME HEARTS" scroll over "U.S.A.", a small embossed leather tab stitched under it, and a black fabric lining printed with Chrome Hearts motifs. The size is stated by the poster; the "36" is NOT readable on the tab in the photo. Saved as `reddit-size36-waist-label.jpg`.
- Not yet read: r/chromeheartlc "Leather Cross Fleur Knee LC" (24 Mar 2026, cross patch pair, asking $20k, altered bigger, with photos of the inside stitching), "Fleur Leather Pants LC" (11 Sep 2025), "Chrome Hearts Leather Fleur Knee Pants Grailed $7,000" (11 Dec 2025).

## Leather pants inside-tag study (2026-11-18)
- Lives in `catalogue/mysterious-archive/reference/leather-pants-tags/`: `chrome-hearts-leather-pants-tags.pdf` (63 pages, 24 pairs), the `.html` it is printed from, `first-two-pages.png`, and one folder per pair with the photos and a `notes.json` (url, date, basis, quotes, what each tag reads).
- Basis, never upgraded: 3 pairs called authentic by a moderator of r/chromeheartlc (14a38dc "Authentic", 1nekz2f "Auth", 1c9n1u2 "Lg"); 21 pairs are dealer listings only (Savonches 8, Justin Reed 5, Archive Threads 5, YP Collective 3). Left out: 1s27ozr (LC Expert: "Scroll looks off", others "Legit": mixed), 1pjy9nf (no verdict), CLB XXIII (no inside photos).
- What the photos show in common:
  - Leather label inside the centre back waistband on all 19 pairs that show it: black leather rectangle, rounded corners, one stitch line all round, embossed tone-on-tone scroll with gothic CHROME HEARTS.
  - Line under the scroll comes in three versions: plain "U.S.A." (worn, older-looking pairs, no printed tag set), gothic "USA" between two small cross marks (pairs with the modern white tags, and the name-tab custom pairs), "MADE IN U.S.A." (two recent carpenter pairs). No dates on any tag, so the order in time is not proven.
  - Small leather tab under the label: embossed size ("36", "32", "30", "29SR"; Justin Reed states "28SR"), or a name on custom orders ("DJ KHALED", "ADAM"; fabric tag then reads "Custom Size"). Often frayed, cut or unreadable on worn pairs.
  - Fabric tags: modern white printed set on 12 of 24 (composition tag "BODY: LEATHER: COW / LINING: 100% COTTON" in five languages with MADE IN U.S.A.; care tag "PROFESSIONAL LEATHER DRY CLEAN ONLY"; size tag with waist size and a code like "170 / 84B", "RN # 97729" at the fold). One older woven Japanese care tag on 2 of 24. None in the photos on 10 of 24. Tag wording varies slightly between authentic-sold pairs.
  - Lining: black with tone-on-tone CH emblems on most. Button fly with cross-ball buttons (one early pair has a zip fly with dagger pulls). Silver scroll plate on the back right pocket.
- Search method that worked: dealers are Shopify, so `https://<store>/search/suggest.json?q=...&resources%5Btype%5D=product&resources%5Blimit%5D=10` finds handles and `/products/<handle>.json` gives every photo (add `&width=2000`); curl with a browser user agent works from the container. Reddit: through the genie on `redlib.catsarch.com`; `find` the post title, `click` its ref (refs die after a navigate), `read_text` for verdicts, then scroll a page at a time with a screenshot each. A page scroll moves 1548 px of a 1720 px screenshot (110 px sticky header), so the shots stack into one tall image and photos are cropped from that.

## 2026-11-26 Chrome Hearts Fuck You Zip Hoodie, link-only piece (live version 9f1c4df4-072d-4026-9b96-8e9271de5846)
- Alex: "We're making a link on Mysterious Archive for 4500." Product `chrome-hearts-fuck-you-zip-hoodie`: https://mysteriousarchive.com/archive/chrome-hearts-fuck-you-zip-hoodie, $4,500, 1 unit, active, variant "Size: see photos" (no size or grade known). Name: Alex's; no single dealer name is standard (GOAT has a pullover "Fuck You T-Bar Logo Hoodie", Madkicks a "F*** You Horse Shoe Logo Zip Up Thermal Hoodie").
- Photos: `catalogue/mysterious-archive/chrome-hearts-fuck-you-zip-hoodie/` = white-front.jpg, white-back.jpg (1200x1500, 4:5, 88% fill), white-front-back.jpg (2400x1500, same scale side by side), original-front.jpg, original-back.jpg. Cut with rembg `isnet-general-use` (python3 -m pip install rembg; u2net was softer). The model dropped the silver dagger zip pulls below the hem, so they were traced by hand at 8x and added back; check zip pulls, tags and anything hanging off the edge on every cut. R2 keys ma-clean-60be39e3…, ma-clean-5b6e61a9…, ma-clean-19f3ecd0…, ma-source-2e2ada1c…, ma-source-de068ede…; thumb ma-t-chrome-hearts-fuck-you-zip-hoodie-a43ffca9.webp (made for this piece alone; `ma-thumbs.mjs` would also have touched 4 other products without thumbs).
- LINK-ONLY RULE: the catalogue still hides clothing and bags. New column `products.direct_link` (boolean, default false). When true, a hidden piece opens by its own URL and is still never listed in the catalogue, categories or search. Only this hoodie has it on. To give another hidden piece a link: `update products set direct_link=true where handle='…'`, no deploy needed. Proven live: hoodie 200, other clothing (horseshoe-zip-hoodie-xl) still 404, catalogue does not list it.
- Verified live in headless Chrome, no charge, no order: photos load, $4,500, Buy now / Add to bag / Make an offer (desktop) and sticky bar (phone), checkout renders the Stripe form with the hoodie at $4,500 (that load made one unpaid PaymentIntent). Rollback: `npx wrangler rollback 5c2d7802-73ba-4b17-88bf-8ffeeef191d6`.

## 2026-11-26 Stripe Payment Links (Alex: "delete from website, only the link")
- Hoodie page set to draft (404). Stripe Payment Link instead: https://buy.stripe.com/aFafZjfvSeduepyaR8gUM02 ($4,500, sells once, collects shipping + phone).
- Make more: POST https://mysteriousarchive.com/archive/api/ops-paylink with header x-ops-token: $(cat /root/.ops_token) and form name, amount (USD), image (https URL). Worker secret OPS_TOKEN; local copy /root/.ops_token (not in git). Live version 06e1f88e. Paid links create NO Kerberos order: check the Stripe dashboard for the sale.

## Prices +15% (28 Nov 2026, Alex: "raise all my website prices by 15%")
All 65 Mysterious Archive variants: price and compare-at x1.15, rounded to whole dollars (e.g. $26,000 -> $29,900, $395 -> $454).
Old prices: catalogue/mysterious-archive/prices-before-15pct-2026-11-28.json (put them back from that file to undo).
Live site checked after. Stripe Payment Links / checkout sessions made by hand are separate and were not changed.
- 28 Nov later: Alex: keep the +15% prices (they are live again, 64 pieces), angel-medal-pendant set to $750. Black Friday "on top of
  the new prices" with was/now: not done as a struck-through reduction off prices raised the same day (EU Omnibus: a reduction is
  measured against the lowest price of the last 30 days). Waiting on his pick of an honest Black Friday format.
- 28 Nov: Alex "delete all the certificates / no more certificate": every certificate mention removed (buy box, piece section,
  trust list, header/footer links, cart, checkout, legal pages, offer + order emails, Stripe link confirmation). /archive/certificates
  301s to /archive. Authenticity guarantee (full refund if proven not authentic) kept. Deployed 64cdf2e3 (previous 9f1c4df4).
  Hidden (draft) pieces confirmed not on the live site, incl. the soap and water zip hoodie.

## 2026-11-28 Black Friday campaign layer (built OFF; Alex picks the offer)
- One config on the store row: `stores.campaign` (jsonb). Rules in `app/lib/ma-campaign.ts`. OFF unless `enabled` and the
  SERVER clock is inside `startsAt`..`endsAt`; after the end, prices return by themselves. No deploy needed to switch.
- Switch it (needs DATABASE_URL; times WITH offset, New York = -05:00; Athens = +02:00):
  - `node scripts/ma-campaign.mjs on percent 20 --ends 2026-12-01T23:59:00-05:00 --banner "Black Friday · 20% off the archive"`
  - `node scripts/ma-campaign.mjs on tiers 2500:500,5000:1000,10000:2000 --ends ... --banner "Black Friday · up to $2,000 off"`
  - `node scripts/ma-campaign.mjs on perk "Free express shipping" --ends ... --banner "..."` (no price change; shipping is
    already free on this store, the perk is a promise Alex fulfils by hand)
  - `node scripts/ma-campaign.mjs on none --ends ... --banner "..."` (bar + countdown only)
  - `node scripts/ma-campaign.mjs off` / `show`. Optional `--starts ISO`.
- Percent is measured against `variants.reference_cents` = lowest price of the last 30 days (filled 28 Nov from
  `prices-before-15pct-2026-11-28.json`, i.e. the pre-+15% prices; `fill-reference` re-runs it). So "20% off" = 20% below the
  old price = about 30% below today's price. Tiers come off today's price; the struck price appears only when the sale price is
  below the reference (e.g. $4,485 piece, ref $3,900, -$500 = $3,985: cheaper, but no strike, no tag). Sale prices are whole
  dollars, rounded down. Sold and not-for-sale pieces never change.
- Money: the sale price is set in `priceCart`, so bag, checkout, Stripe PaymentIntent amount, order rows and order emails all
  carry it; abandoned-bag emails too. Discount codes (WELCOME, personal codes) still apply on top of the sale price.
- Offers: while a sale runs an offer is measured against the sale price (offer >= sale is refused: Buy now; minimum = 50% of
  sale). An accepted offer charges exactly the agreed price, or the sale price if that is lower; a sale switched on/off later
  never stacks on it (`acceptedOfferCents` in priceCart).
- Look: thin black bar replaces "A private collection…" on every archive page, account, bag and checkout, with
  "ends in 2d 14h 03m 12s" ticking in the browser; cards + piece page show `<s>reference</s> sale  -N%` (CampaignBar.tsx).
- Owner preview without switching anything: `/archive?bfpreview=percent|tiers|perk|none` (`&bfpct=25`), shown only to the
  owner session or a request with the x-ops-token header; customers get the normal page. Never prices the bag.
- Tests: `npx tsx --test scripts/ma-campaign.test.ts` (8 tests: rules, tier boundaries, multi-item priceCart, the real
  /checkout/intent action with a stubbed Stripe and a fake test key, offers on a sale piece; rows cleaned up).
- Deployed OFF 28 Nov as `ce42b670-5fa1-4c44-bbc8-e45f7db7b1ca` (previous `64cdf2e3-ef73-472a-9f66-7faa6d91197a`; rollback:
  `npx wrangler rollback 64cdf2e3-ef73-472a-9f66-7faa6d91197a`, the two new DB columns are harmless to it). Live archive,
  piece, bag and checkout, desktop + phone, pixel-identical before/after (only Stripe's own Link button text differed).

## 2026-11-28 Black Friday box + codes (live 7f4f2e7f-c0b9-45f5-8918-1a9b45dffc5a; rollback `npx wrangler rollback ce42b670-5fa1-4c44-bbc8-e45f7db7b1ca`)
- Alex: "2 options: get 2 items and get 50% off the full order, or get 25% off, code CHROME FRIDAY … add your email and phone … every single session of a new customer."
- Codes (`scripts/ma-blackfriday.mjs on|off|show|migrate`): CHROMEFRIDAY = 25% off the order ("CHROME FRIDAY" with a space and any case also works: `findDiscount` retries without spaces); BF50 = 50% off the whole order, only with 2+ pieces (new column `discounts.minimum_items`, checked in `checkDiscount` with `itemCount`, so the /cart and /checkout code boxes AND `priceCart` (hence Stripe amount) all enforce it; 1 piece -> "BF50 unlocks with 2 pieces in your bag. Add 1 more piece."). Both end Mon 30 Nov 2026 23:59 New York = 2026-12-01T04:59Z, server clock.
- One code per order: a new code replaces the one on the bag (BF50/CHROMEFRIDAY/WELCOME never stack). An accepted offer (OFFER-…) is a price: the code box refuses to swap it ("Your accepted offer price is already on this bag."), so no code goes on top of an offer.
- Box: `BlackFridayBox.tsx`, black card, inverted script logo, BLACK FRIDAY in Georgia; two cards, email AND phone required (same cleanPhone/looksLikeEmail and consent line as WELCOME), then the code with a Copy button; code also put in sessionStorage `co-code` so checkout applies it. Once per browser session (`ma_bf_seen_v1`), never again once claimed (`ma_bf_claimed_v1`). Loader shows it only while both rows are live (`blackFridayLive`) and `bfAudience`: not signed in, not owner, not bot/headless/preview. While live the WELCOME pop-up is not shown. Op `/archive/api/bf-claim`; lead = `marketing_subscribers` source `blackfriday`, code = chosen code (existing email/phone row is updated to the choice). No email/SMS is sent.
- Campaign bar: `ma-campaign.mjs on none`, banner "BLACK FRIDAY · 25% OFF OR 50% OFF TWO PIECES", same end. No product price changed.
- Tests: `npx tsx --import ./scripts/test-assets-hook.mjs --test scripts/ma-blackfriday.test.ts` (8: window, expiry, space typing, BF50 1 vs 2/3 pieces, no stacking + offer guard, Stripe stub amount = shown total, lead + required fields, audience). Campaign tests still 8/8.
- Live check 28 Nov (Playwright): box desktop + phone, claim, gone after reload / next page same session, back in a new session, hidden for headless UA and a signed-in session; bag 2 pieces + BF50 $4,082 -> $2,041, 1 piece + "chrome friday" $2,875 -> $2,156.25, 1 piece BF50 refused. Test leads/carts/session deleted.
- To end early: `node scripts/ma-blackfriday.mjs off` and `node scripts/ma-campaign.mjs off` (no deploy).
- 28 Nov later (live 2ca25628-29c9-40df-9818-d4255c4583e1, rollback `npx wrangler rollback 7f4f2e7f-c0b9-45f5-8918-1a9b45dffc5a`): Alex "they must give either email or phone, they can't give both" -> box is Email / OR / Phone, either one alone unlocks, both kept if both typed; a typed field must be valid; phone-only lead has email null and no customers row (customers is keyed by email). Tested email-only, phone-only, both, neither, bad email, bad phone (unit + live); test leads deleted.
- 28 Nov: new listing cross-patch-leather-belt-strap-34 (Cross Patch Leather Belt Strap, size 34), $3,900, 5 clean white photos (hand and back-of-strap shots left out), live in Belts & buckles.

## 2026-11-28 Bags & clothing in the archive (Alex: "no certificates, background sharp white clean, all pics. If you cut them good you can add them.")
- Rule now: bags and clothing ARE listed, but only pieces whose every photo is a clean white cut-out. Max 5 photos per piece
  (front first, then back, then details). Strict gate (Alex): any halo, grey fringe, chewed edge, missing strap/sleeve/hem,
  leftover background, prop, hand, tag or unnatural colour = the piece stays hidden.
- Mechanism: new column `products.archive_hidden` (boolean, default false). The catalogue lists active pieces with it off;
  the old title regex (isBag/isClothing) is gone. Hidden pieces still open by link only if `direct_link` is on.
  Category nav: All pieces, Jewelry, Hats, Belts & buckles, Eyewear, Bags, Clothing, Footwear (a category shows only when
  it has a visible piece). To hide/show a piece: `update products set archive_hidden=true|false where handle='…'` (no deploy).
- Live after the clean (6): rolling-stones-calfhair-tote, black-crossbody-bag, large-cemetery-cross-duffle,
  fuck-you-hoodie-xl, product-61 (Made in Hollywood hoodie), floral-longsleeve-large. Images keys `ma-cl-<sha1>.jpg`,
  1500x1500 #FFFFFF, product at 86% of the long side, no shadow; detail photos are full-frame crops of the piece only;
  thumbs `ma-t-<handle>-<hash>.webp` made exactly like scripts/ma-thumbs.mjs (1000x1250).
- Hidden (18) and why: most clothing photos have the garment running off the frame (hem/sleeves cut by the photo edge),
  store racks/mannequins/stands, hands, plastic bags or tags in shot. A re-shoot on a plain floor, whole piece in frame,
  fixes them. Old images JSON: catalogue/mysterious-archive/images-before-clean-2026-11-28.json.
- How the cut was made: rembg `birefnet-general` (cleaner than isnet on black-on-dark, calf hair, leather; isnet left
  background on the tote and dropped sleeves). On this container ONE image per python process (onnx memory grows and the
  kernel kills a long batch). Always cut from the `original` photo, never the old `url` edits (some had fingers painted out).
- Never "cut out" a detail (a cross, plate or zip pull) from the garment: that shows hardware as a loose piece. Details
  stay full-frame crops with no background in them.
- Same day: 4 product descriptions still said "printed Mysterious Archive certificate of authenticity" (two belts, dagger
  pendant, oval cross ring); sentence removed, nothing else changed. Old text:
  catalogue/mysterious-archive/descriptions-before-cert-cleanup-2026-11-28.json. No product description mentions certificates now.
- Deployed 80ef00aa-05e9-4e78-9de1-7c7e057a1b0d (rollback: `npx wrangler rollback 2ca25628-29c9-40df-9818-d4255c4583e1`;
  after a rollback the 6 pieces disappear again because the old code hides bags/clothing by title).
  Live check (Playwright, desktop + phone): Bags 3, Clothing 3, All pieces 41, piece pages 200 with every photo loading,
  hidden piece (leather-double-rider-xl) 404, crossbody Buy now opens checkout with the Stripe form at $4,427 (not paid).
- 29 Nov 2026: Alex 'βγάλε τις προσφορές Black Friday' -> ma-blackfriday.mjs off (BF50 + CHROMEFRIDAY inactive) and ma-campaign.mjs off. Verified live: no Black Friday text/box/bar. The old '10% off your first piece' signup popup shows again. +15% prices unchanged.

## 29 Nov 2026: no checkout, Order goes to Instagram DM
Stripe closed MA. Buy now, Add to bag, the Bag link and the Klarna/Cash App row are gone. One **Order** button, styled like Make an offer (white, blue border), sits above Make an offer and Chat (and beside Make an offer in the phone sticky bar). Tap = the message "Hi, I'd like to order the <title> (<price>). <link>" is copied and `https://ig.me/m/mysteriousarchive.newyork` opens; Instagram cannot prefill DM text, so a line under the buttons says "Message copied. Paste it in our Instagram chat." Payment is arranged in the DM. Code: `app/storefronts/mysterious-archive/BuyBox.tsx`; Bag hidden in `theme.css` (`.ma-hl-bag{display:none}`). /cart and /checkout routes still exist but nothing links to them.
**Same day, Alex changed it:** no Order button. ONE big black **Make an offer** button (and the same in the phone bar), plain same-tab link to `https://ig.me/m/mysteriousarchive.newyork` so the phone opens the Instagram app (ig.me and instagram.com are app links on iOS and Android; a new tab can stop that). Chat button removed. **Prices hidden everywhere** (product page, cards, "You may also like", phone bar, price sort options); "Not for sale" still shows. Copied message: "Hi, I'd like to make an offer on the <title>. <link>".
**Fix, same day:** the plain ig.me link opened Instagram in the browser on Alex's iPhone. Now phones get the app's own address: iPhone `instagram://user?username=mysteriousarchive.newyork` (opens the app on the profile, Message is one tap; there is no documented app address straight into a DM), Android `intent://ig.me/m/...;package=com.instagram.android` (opens the DM in the app, web fallback built in). No timed web fallback on iPhone: it would cancel the "Open in Instagram?" question. The note under the button has an "Open Instagram" web link.
