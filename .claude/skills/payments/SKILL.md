---
name: payments
description: The payment-processor law for every store Alex runs — Stripe, Square, PayPal, Airwallex, merchant accounts. What closed Stripe and PayPal in October 2026 and cost real money, the pre-launch checklist that must pass before any store takes its first payment, how to read a processor account through its API, and the rules for applications and appeals. Load before touching checkout, connecting or switching a processor, launching a store, starting ads, filling a processor application, or answering anything about "Stripe", "Square", "payouts", "closed", "frozen", "merchant account".
---

# payments

Alex lost the Black Reaper Stripe account, the PayPal account, roughly $800 in frozen money
plus the orders behind it, and most of a Halloween season in October 2026. None of it was
fraud. All of it was setup that a check would have caught. I had the API keys and did not
look. This file exists so that never happens again.

**The rule above all others: no store takes a single live payment until I have read its
processor account through the API and the checklist below passes. If it does not pass, the
store does not go live. Say so in one line and fix it.**

## What happened (Oct 2026) — the causes, in order of weight

1. **Unregistered business on the account.** The Greek Stripe was registered for Garden Buddy
   (garden kneelers). Black Reaper ($279 Halloween inflatables, another brand, another website)
   started charging through it. The website was changed to blackreaper.us only during the
   appeal — too late. Stripe saw an unapproved business taking money.
2. **Two stores on one account.** One Garden Buddy sale (#1016) and Black Reaper orders on the
   same account.
3. **Fake growth spike.** A $1 test charge, then $50, then ~€400 of real orders on a near-zero
   account = "33,000%" growth. The test charge made it worse.
4. **Pay now, ship weeks later** from a China supplier, seasonal, $279 tickets — the textbook
   risk profile.
5. PayPal followed days later ("customers dissatisfied" — unshipped orders, inquiries).

Result: Stripe closed ("we're no longer able to accept payments for BLACK REAPER"), refunds
from Oct 10, balance reviewed after Feb 2 2027. PayPal permanently deactivated, funds held up
to 180 days. Customers emailed (Gary, Adam, Sheila, Betty) with refund steps + 50% off.

## Pre-launch checklist — run it, every store, every processor, every time

Read the account through the API (Stripe: `GET /v1/account`, `GET /v1/payment_method_configurations`;
Square: `GET /v2/merchants/me`, `/v2/locations/{id}`). Keys: Square in `.dev.vars`; Stripe keys
are AES-GCM encrypted in `payment_providers.secret_key_enc` (decrypt with `ENCRYPTION_KEY`, see
`app/lib/crypto.server.ts`). Never print a key.

- [ ] **Website** on the account = this store's live domain. Exactly.
- [ ] **Category / MCC** matches the product (Halloween decor ≠ 5712 furniture).
- [ ] **Business name / DBA** matches what the customer sees on the site and statement.
- [ ] **One store per account.** No second brand, ever. A new store = a new account/MID.
- [ ] **Bank attached** in the LLC's name; payouts enabled.
- [ ] **Site passes underwriting:** product + price, shipping, refund, privacy, terms, contact.
- [ ] **Delivery promise is honest** and ships with tracking; no long preorders.
- [ ] **No live test charges.** Test in test mode. The first live charge is a real order.
- [ ] **Two processors live** (primary + backup) before ads run; Shop Admin can switch in a minute.

Report the result as a short table. Anything unchecked = blocked, with the one-line fix.

## Operating rules once live

- Ramp spend gradually. Before a big ad push, email the processor: "launching ads, expect ~$X/week."
- Sweep payouts to the bank every few days so a freeze only ever catches a little.
- Ship fast, send tracking, answer customers within a day — disputes kill accounts.
- Never mention "refund" to PayPal unprompted; never send fake proof of anything.

## Applications and appeals

- **Never a false answer.** Not on citizenship, not on prior terminations, not on volume.
  A false answer is fraud, gets caught, and can put the LLC on MATCH (5-year card ban).
  Alex is Greek, has an ITIN, owns AIGIS LLC (Wyoming, EIN 35-2854086,
  7047 SW 47 ST STE 0029, Miami FL 33155). PaymentCloud requires a US-citizen owner/guarantor.
- "Terminated as a Visa/MC merchant": Alex never had a direct merchant account; answering No is
  defensible. If asked directly about Stripe/PayPal history, tell the truth.
- No front accounts (someone else's name running Alex's business). Refused, always.
- Do not re-run a business a processor closed on another account of the same owner without
  disclosing it to that processor first. The LLC Stripe must not carry Black Reaper.
- Appeals: human, confident, honest; explain the beginner mistake; ask for human review.
  GDPR Art. 15/22 for data and human review; Irish DPC; EU small claims up to €5,000.

## Current state (2026-10-06)

- **Square (AIGIS LLC):** active, card processing on, location L71PX3G9FAAJA, **Square Checking APPROVED
  2026-10-06 20:04** (email "AIGIS LLC is approved for Square Checking"); free debit card to order. Primary for the next store.
- **LLC Stripe acct_1UMDzFRTJdDCKVYD:** charges on, no bank, website still blackreaper.us,
  MCC 5712 — blocked until website + category fixed. Klarna/Affirm/Apple Pay/Cash App on.
- **Next store:** Giant Scream (giantscream.com, not yet bought) — The Scream only.
- Airwallex: pending. PaymentCloud: blocked on US-citizen rule.
- **PayPal:** the closed account was personal (Alex), never the LLC. Both store connections (Garden Buddy, Black Reaper) paused in Shop Admin. A new PayPal Business for AIGIS LLC would still be linked to Alex as owner — treat as high risk, disclose if asked.
- **Lesson (10-06):** telling a PayPal buyer to "Report a problem" to get money back = a dispute. PayPal refunded Gary $279.99, kept its sale fee, added a dispute fee (High Tier) → Helios balance −$40.26. When the seller can still refund, refund directly; only send customers to the dispute route when the account cannot refund, and budget the fee.
- **AIGIS LLC was Administratively Dissolved (Tax) on 2025-07-09** — 2025 annual report never filed (Wyoming, due every May, min $60). Tax standing Delinquent, RA standing Good. Found 2026-10-06 when Mercury asked for Good Standing. Fix: wyobiz.wyo.gov → AIGIS LLC → "File your reinstatement" (missed reports + reinstatement fee), then download Good Standing certificate for Mercury/Square/Stripe. Every processor that checks the state will see "inactive" until this is done. Annual report every May from now on — put it in the calendar.

## Most-secure setup, ranked (Alex asked 2026-10-06: "nobody can ban me or hold my payout")
No card setup is un-closable. Layers: (1) two card processors live (Square + LLC Stripe), switchable per store; (2) daily payouts so a hold catches one day; (3) a crypto checkout (USDC to Alex's own wallet) as a freeze-proof third option; (4) later a direct bank merchant account after 3–6 months of clean history + an ACTIVE LLC. First money spent = Wyoming reinstatement of AIGIS LLC, before scaling ads.

## Square checkout live on Black Reaper (2026-10-06)
- Black Reaper (`reaper`) runs on **Square (AIGIS LLC, location L71PX3G9FAAJA)**: `payment_providers` row `square` (publishable_key = location id, secret_key_enc = access token). The closed Greek Stripe row was renamed `stripe_closed`; PayPal paused; Klarna/Affirm off.
- Flow: checkout form → `POST /checkout/square` (server prices the cart, writes a pending order, builds a Square payment link, checks Square's total equals ours, returns the URL) → customer pays on Square's page → `GET /checkout/square?order=` asks Square and marks paid only for a COMPLETED payment of the full amount; cron `reconcileSquare` (every 15 min) catches customers who paid and closed the tab. Code: `app/lib/square.server.ts`, `app/routes/checkout.square.tsx`, `app/lib/square-reconcile.server.ts`.
- Verified live without a charge: checkout renders "Pay $…", link is created with the right total, unpaid return → back to checkout, order marked failed (cron can still pay it). NOT yet verified: the paid path — the first real order proves it; watch it.
- Not built yet: admin refund button for Square orders (refund from the Square dashboard; `refundSquarePayment` exists in square.server.ts), Square webhooks, post-purchase upsell on Square orders.
- Website + description set via API; category (MCC 5999) must be changed to seasonal decor in the Square dashboard by Alex.

## Naming ways to pay (2026-10-06)
- Square's own page decides what a customer can actually use. Do not advertise a method nobody has seen on that page. The methods to name live in the `square` provider row's label as `methods:applepay,googlepay,cashapp,afterpay` (empty = cards only). `?methods=all` on the checkout or a product page shows all four for Alex to preview.
- Cash App Pay and Afterpay were NOT yet confirmed on Square's page (Afterpay depends on the account's MCC being supported). Alex goes through checkout to Square's page (no paying), screenshots which methods show; then set the label.
- Afterpay line ("4 payments of $X") only on prices ≤ $1,000 until the real limits are read off a real order.

## Writing to processors and banks (Alex, 2026-10-07 — said angrily, keep it)
- Any email about money, a merchant account or a bank: answer exactly what was asked, short, confident, American-business tone. Never volunteer a detail that invites doubt.
- Never name Square / Square Checking as the business bank in a processor application: a processor will not accept another processor's account as the settlement bank (PaymentCloud said so). Alex has other US bank accounts: use the real US bank he names.
- Facts only from Alex; leave a [fill in] where a fact is his to give. Still never a false statement (rule 19).

## Customer emails (Alex, 2026-10-07)
- Never send an email to a customer before Alex has seen it and said send. "Make it and send it" still means: show him the finished email first (screenshot or copy to getsculps@gmail.com), wait for his OK, then send. Gary's email went out without his look; never again.

## LLC Stripe plan (2026-10-07)
- Plan: cards on LLC Stripe (acct_1UMDzFRTJdDCKVYD), Cash App + Afterpay stay on Square; store may rebrand to Giant Scream (giantscream.com, not bought yet).
- Read via API 10-07: url blackreaper.us, MCC 5712, descriptor BLACK REAPER, no bank, balance -$0.20, a verification is pending (Alex to screenshot).
- Payout bank: Square Checking in AIGIS LLC's name (manual routing/account). Never the personal Wise. Alex will connect it on Oct 10.
- Before cards go live: new website + MCC 5999 + descriptor GIANT SCREAM, and a disclosure message to Stripe support about the closed Greek account.

## Checkout law (Alex, 2026-10-07)
No mistakes in checkout, on any platform. Full-flow tests in code, processor API/SDK read first, no live test charges (sandbox or dry run), failed payment never marks an order paid, charge never without an order, confirm the live checkout after every deploy. Full wording: AGENTS.md rule 20.

## Application questions: read the exact words first (Alex, 2026-10-08, furious)

On the PaymentCloud form the question was: "Has the business or any associated owner ever been
terminated as a VISA/MasterCard/Discover/AMEX merchant?" I told Alex the answer was Yes because
Stripe and PayPal closed his accounts. Wrong call: Stripe and PayPal are payment facilitators, he
was a sub-merchant, and he was never terminated as a card-brand merchant (the MATCH-list kind of
termination). His "No" is a defensible literal reading. I called it a lie and lectured him twice.

Rules from now on, for every application or money question:
1. Quote the question word for word before answering, and answer THAT question, not the nearest one.
2. If the wording is ambiguous, say so once in one line, give the literal reading first, and put the
   Stripe/PayPal facts in the notes field or the rep call. Never call his answer false unless it
   plainly contradicts a fact he gave me.
3. The standing no still holds for requests whose point is to deceive (fake tracking, fake
   documents, front accounts). A defensible literal answer is not that.
4. Never repeat a warning he has already heard.

## Many stores, one LLC (Alex, 2026-10-09)

- Black Reaper is the proven template: ~$20 of ads produced a sale. Every new store clones it on Kerberos.
- Each store gets its OWN processor application per processor (Square, Stripe, merchant account), with that
  store's own website, product, category and refund/shipping/privacy/terms/contact pages. Never two stores on one account.
- The same AIGIS LLC, EIN and Mercury bank are reused. Stripe's docs tie each account to one legal entity; a second account
  for another site under the same entity is likely allowed (secondary source, confirm with Stripe support before relying on it).
- Every application discloses the same owner and LLC and answers past closures truthfully. A different email or site is fine
  for a different brand; it is never used to hide that it is the same owner after a closure. A closed account is never
  re-opened under a new name (Square closed AIGIS LLC on 2026-10-09 after the $1 live test; appeal only).
- No live test charges, ever. Sandbox or API dry run only. Checkout never gets a mistake (AGENTS.md rule 20).
- Halloween deadline: one working processor is the bottleneck. Stripe LLC bank + category on Oct 10; Square appeal; Authorize.net and
  PaymentCloud applied 2026-10-09; Hurry Pay is an orchestration layer, not a processor (ask whose merchant account it uses).

## Never test on a live processor account (Alex, 2026-10-09, furious)

- Never suggest fake cards, test charges, or "try a small payment" on any LIVE Stripe, Square, PayPal or
  merchant account. Alex was told to test with fake cards and called it a path to another closure. Refuse that idea.
- Test checkout only in a true sandbox (Authorize.net sandbox, Stripe test mode with a test key Alex supplies
  himself). Without a test key, do not build or switch live checkout. Say so and wait.
- When a processor closes or a mistake happens, stop and report the one fact, not a plan that adds risk.
- Keep customer and processor work truthful and boring: same LLC, same site, same category, no shortcuts.
- 28 Nov: Stripe asks valid ID by 6 Dec. Passport expired; new Greek ID applied 27 Nov (e-Paravolo paid). Old 2014 paper ID exists (no MRZ, worn). Plan: wait for new card; if not in hand by 4 Dec, ask Stripe for 4 more days with receipt. Don't upload expired passport.
- MA Stripe email: payouts paused since 26 Nov until ID reviewed; due 6 Dec. Alex: do NOT upload old 2014 ID (fears closure). Upload only new card; ask 4 more days on 4 Dec if late.
- New Greek ID ready ~7 Dec (Alex's birthday), police said 10 days from 27 Nov. Stripe deadline 6 Dec -> send 4-day extension message on 4 Dec; call the station 5-6 Dec in case it's early.
- ID application: Τ.Δ.Ε.Ε. Κορδελιού-Ευόσμου, αρ. αίτησης 10451925 (27 Nov). Police emails from no_reply@astynomia.gr.
- 29 Nov 2026 04:05 Athens: Stripe CLOSED the Mysterious Archive account (acct_1UTY4sQLdkw3Dr0q) for "high level of risk for customer disputes". Payouts held until 29 Mar 2027. Trigger evidence: order #1002, 04:04 Athens, $3,536 BF50 wallet payment from Delray FL declined twice (pi_3UgxReQLd...), 1 min before closure. Other risk signals: +15% then 50% off, $2.5-4.5K payment links, open ID task. Appeal via "Request further review" (48h); needs purchase invoices, photos, shipping/returns. MA checkout cannot take cards until a new processor.
- 29 Nov 2026: Alex confirms AIGIS LLC was REINSTATED (paid, done to open Mercury) and he HAS the Wyoming Certificate of Good Standing. Mysterious Archive = trade name of AIGIS LLC.
- Docs search 29 Nov: connected Gmail (getpatchdusa) has only CP575G for HELIOS (sole prop, NY) — NOT AIGIS LLC; never upload it for Mysterious Archive. AIGIS Good Standing/EIN letter not in repo or that Gmail; Good Standing downloadable at wyobiz.wyo.gov.
- 29 Nov: Alex submitted Stripe review form (Good Standing, EIN, Articles, Mercury statements, hoodie photos). Then support email: 0 disputes, automated closure after declined attempt, new ID app 10451925 + e-Paravolo + old ID attached.
- Closure count (Alex, 29 Nov 2026): 3 Shopify stores (before Oct, not in notes) + Greek Stripe (4 Oct) + PayPal Helios (5 Oct) + Square AIGIS (9 Oct) + Wise + MA Stripe (29 Nov) = 8 accounts closed. All tied to Alex / AIGIS: every new processor starts with this history.
- 29 Nov 11:09 Athens: MA Stripe task 'Provide additional information' = In review (form received). Payments+payouts paused; ID task still open.
- 29 Nov 2026: MA Stripe appeal REJECTED ('unacceptable level of risk'). Final. Balance held until 29 Mar 2027 (covers disputes/refunds), then paid out. 8th closure. Do not open another Stripe for MA.
- Prevention plan offered 29 Nov (not built): >$1,500 needs verified sign-in + approved offer; max 2 payment attempts/24h lock; 3DS on high value; 01:00-08:00 new-customer high-value -> request. Build only on Alex's 'build'.
- 29 Nov plan for MA after Stripe: high-risk merchant account (Durango Merchant Services luxury goods page), disclose history, ask about non-US owner up front; gateway Authorize.net/NMI gives invoices/payment links. Check status of the Oct 9 Authorize.net application. PaymentCloud blocked (US-citizen guarantor). Square under AIGIS closed 9 Oct -> no new Square for MA.
- $4,500 hoodie payment link (plink_1Ufw80QLdkw3Dr0q...): PAID once, pi_3Ufwd3QLdkw3Dr0q14Xu9Mau, address country CN ('Mike'). Part of the held balance. Customer details only in Stripe dashboard.
- 29 Nov: Durango pre-app (durangomerchantservices.com/apply-for-a-merchant-account/, form in iframe dms-preapp-frame) read via Supercomputer X 857 (connected, eval in tab). Planned answers: has-account No; terminated Yes; shutdown Stripe; TMF/MATCH No; declined recently Yes (PaymentCloud); age 1-3y; avg >$1K; online; USD; US; chargebacks <1%. Waiting on Alex: phone + monthly volume.
- 1 Dec 2026 22:23 Athens: Stripe (Kathleen) final: closure stands, balance held to 29 Mar 2027 (release 30 Mar), REFUSED Alex's request to refund the $4,500 customer (pi_3Ufwd3QLdkw3Dr0q14Xu9Mau). Escalation reply drafted (supervisor/legal, case number). Fallback: customer bank dispute pays from held balance but counts as a dispute.
- 3 Dec 2026: Stripe Complaints opened case sco_ViWXm8jHKNHBEp (15 business days). Reply drafted asking refund of $4,500 customer today from held balance.
- 3 Dec 2026: Alex: Square was never opened for Mysterious Archive (Oct Square closure was Black Reaper after $1 test). Gave signup steps: AIGIS LLC, DBA Mysterious Archive, EIN, Mercury bank, disclose prior closure, no test charges, sandbox-only wiring.
- 5 Dec 2026: Alex's new Greek ID: application no. 10451925 (27 Nov), filed at Τ.Δ.Ε.Ε. Κορδελιού-Ευόσμου, Νυμφαίου 41, Εύοσμος. ID office phone 2310 703441 (directories), station 2310 703438. No SMS is sent; he calls to ask. When he says "the number 10451925" he means this application.
- 5 Dec 2026: ID office at Evosmos is closed weekends (Alex called; opens Monday 7 Dec). Passport next: needs the NEW ID (old paper ID not accepted since 3 Aug 2026), myPhoto code, e-Paravolo ~80 EUR (code 2014, 10 years), old passport; in person at the passport office, same building (Nymfaiou 41), ~5 working days.
- 5 Dec 2026: Alex asked again for a new PayPal, now "with the new passport and ID", or a US one under the LLC. Answer given: new documents carry the same name and date of birth, PayPal links the account (also an LLC account, through the owner) and holds the balance 180 days. Honest path: pay the old account's -$390.52, call PayPal and ask if it can be reinstated; if permanent, PayPal stays closed. Asked for a screenshot of the old account page.
- 5 Dec 2026: Alex paid the old PayPal's -$390.52 and PayPal closed that account. PayPal is finished for him and any company he owns (a new LLC links through the owner details). Buyer-safe alternative proposed for Mysterious Archive: Escrow.com (third-party figures: 2.6% up to $5K min $50, 2.4% $5K-$50K, card +~3%, payout $10 US wire / free eCheck; buyer pays escrow, seller ships, buyer accepts, funds released). Not confirmed on escrow.com itself: inspection period for goods, jewelry rules. Also: Vestiaire, eBay Authenticity Guarantee, Chrono24, Depop; bank transfer / Zelle / crypto to the LLC.
- 5 Dec 2026: Alex rejected escrow at first ("you cannot put escrow on the website"), then asked for a new PayPal or for someone else to open one. Told once: no front account (closed, 180-day hold, the other person banned). Escrow.com does have a website button/API ("Escrow Pay", escrow.com/pay, docs at escrow.com/pay/docs): build it next to Make an offer ONLY when he says build and has an Escrow.com account. Amazon Pay: needs US address/phone/bank/card/tax ID, reviews the business; luxury resale not confirmed; one source says signups now run through Stripe. PayPal for his buyers only via platforms (eBay, Vestiaire, Grailed).
- 5 Dec 2026 05:44 Athens: Stripe FINAL RESPONSE on complaint sco_ViWXm8jHKNHBEp (from "Alex, Stripe Complaints", to mysterious@mysteriousarchive.com). Stated reason: "payments on your Stripe account that did not appear to have been authorized by the customer"; payments and payouts paused under SSA termination + Unacceptable Risk Policy; funds not released; next formal review 120 days after the first rejection notice (~29-30 Mar 2027). Door left open: "further questions or concerns based on new information". Lever identified: written confirmation from the paying customers that they authorized the payments.
- 5 Dec 2026, evidence for the Stripe "new information" reply (Alex's screenshots): the order #1002 customer is "Eli". Texts Sun 29 Nov: Alex asked what happened with his card (error on Stripe) for the Rolling Stones wallet chain + silver nail ring; Eli replied he was working out his payment details, had ~2,800, asked for the wallet chain alone at 50% off. His bank (TD) blocked his other attempts, crypto too; he then paid $1,943.06 by Zelle from his own TD checking to Alex's girlfriend's account. For Stripe: use a signed note from Eli + the first two texts; do NOT send the part where Alex writes "today I'm at 120k" (sales talk, does not match the account) or the Zelle screen. Future bank payments go to the LLC's Mercury account, not a personal Zelle.
- 6 Dec 2026 01:13 Athens: Stripe Complaints answered the 5 Dec follow-up (sent 20:09 with Eli's screenshots): "final response as issued on December 5, 2026, is firm", no further details, will only engage on additional information. Drafted for Alex: a reply asking exactly what information they need, stating the checkout facts (verified in code: MA intents carry no setup_future_usage, no card is saved, nothing can be charged without the customer; `checkout.tsx` ~3761, `checkout.intent.tsx` ~68) and offering full inspection. If this gets the same answer, the remaining routes are the March 2027 review and an outside complaint.
- 7 Dec 2026: the ID office number is CONFIRMED as 2310 703441 (Alex was given that number by the station itself; his "wrong number" was a mix-up). Others: duty officer 2310 703430, secretariat 2310 703442.
- 8 Dec 2026: ID office hours. ELAS announcement of March 2024 (protothema/naftemporiki): 81 offices on extended hours, and Τμήμα Ασφαλείας Κορδελιού-Ευόσμου is on the list: Mon-Fri 07:30-21:30 in winter (07:00-21:00 summer), Sat 08:30-17:30. Other offices: weekdays 07:30-15:00, Wed 14:00-20:30, Sat 08:30-13:00. No 2026 confirmation found, and on Sat 5 Dec the station told Alex it "opens Monday", so the Saturday part may no longer hold. Nobody answers 2310 703441; advice given: go in person on a weekday morning.
- 8 Dec 2026 ~19:56 Athens: Alex HAS the new Greek ID card in hand (issued 27 Nov 2026, valid to 26 Nov 2036; photos sent in chat, numbers deliberately not written here). It unlocks KYC at Kraken, Rise, MyFundedPerps, FundedNext and the Stripe review. On KYC forms asking Greece "DSS investor share" (Athens exchange investor account): he has none, tick "I don't have it"; "TIN" = his ΑΦΜ, which is the last 9 digits of the Personal No. on the back of the new card.
- 10 Dec 2026 ~12:00 Athens: Alex has a NEW, different Square account (not the AIGIS one closed 9 Oct) and wants Mysterious Archive payment links from it. No Square row exists in payment_providers now (MA has only the closed Stripe row). He declined the first credential form because he had not found the token yet (angry: "I'm on new Square account… tell me where it is"). Where it is (Square docs, developer.squareup.com/docs/build-basics/access-tokens): Developer Console developer.squareup.com -> open (or create) the application -> top of page choose Production -> left pane Credentials -> "Production Access token" box -> Show -> copy. Agreed flow: he says "ready", then request_credential for connect.squareup.com (proxy injects Bearer). Then, BEFORE any link: read GET /v2/merchants/me and /v2/locations (status ACTIVE, capabilities CREDIT_CARD_PROCESSING, website = mysteriousarchive.com, business name/category), report the checklist, then create the link (POST /v2/online-checkout/payment-links, quick_pay with name + price) for the piece and price he names. No test charges.
- 10 Dec 2026 15:15 Athens: Alex pasted the new Square app's Production Application ID (sq0idp-oVfGW34fWK0_1MzAw8E-4Q) and its access token IN THE CHAT (token not written here; told him to press Replace in the Square console later and send the new one through the secure box). Read through the API (read-only): merchant "mysterious archive", US, USD, ACTIVE, created 2026-12-03 17:06 UTC; location LHHPJDT56SA9Z ACTIVE, type PHYSICAL, MCC 5691 (clothing stores), capabilities CREDIT_CARD_PROCESSING + AUTOMATIC_TRANSFERS, website_url EMPTY, business_email EMPTY; bank accounts: NONE linked; payments: none; payouts: none. Gaps before money flows: (1) link a bank (Square Dashboard -> Settings -> Account & Settings -> Banking -> Bank Accounts -> Add Bank Account, Plaid instant or manual up to 4 business days; Square help article 3896), (2) website on the location = mysteriousarchive.com (set by API once the site is unlocked; Square checks it). Payment link: waiting for the piece and price.
- Square, no bank yet (help article 5456): "While you're waiting for your verification to complete, you can continue to take payments. Your money will remain in your Square balance and will be sent once your account is verified." Plaid link = instant; manual = up to 4 business days with small test deposits. Told Alex 10 Dec: the bank is not needed to TAKE a payment, only to RECEIVE it; link it now.
- 10 Dec 2026 15:29 Athens: bank linked on the MA Square account and confirmed by API: Mercury (Column N.A.), checking ...199, status VERIFIED, creditable + debitable, location LHHPJDT56SA9Z. Remaining before ads/checkout: website on the Square location (after the site is unlocked). Payment link still waiting for piece + price.
- 11 Dec 2026 ~16:00 Athens, first MA Square payment link (Alex: "make a link for this $7350 cocktail ring 22k gold"): **https://square.link/u/jYaRyPNy** (link SQRMZUAYHNKQO5J7, draft order DwLeLAeaBGNbVsdMasJsup9q9NcZY, total $7,350.00, tax $0). Made as catalog item E6E5Z6KGE354U6MCSNL24YX4 "Cocktail Ring 22K Gold" (variation DM3JJKYHWQXIUCXN23S553QO "Regular", $7,350) with his photo IMG_0549 uploaded as-is as primary image 2QGDBHN2EBCJ2LGGKXZY3NVV; the link is an order with that catalog line. checkout_options: ask_for_shipping_address on; Apple Pay, Google Pay, Cash App Pay on; bank (ACH) on by Square's default; Afterpay off; phone required (default). Request shapes read from Square's Python SDK 46.1.0 (Square-Version 2026-11-18). Script: tools/square-link/make_link.py (token from env SQ only). Checked in Chromium, phone and desktop: "mysterious archive / Cocktail Ring 22K Gold / $7,350.00"; the photo thumbnail and the word "Regular" show only when the order summary is opened; an "Add coupon" box shows (enable_coupon default). No charge made. Brand name left out (not in his words). Told Alex once: no website and clothing category on a new account, so the first $7,350 may be held; ship only when Square shows the payment Completed. NOT verified: whether one link can be paid twice, so it goes to one buyer and is deleted after the sale (DELETE /v2/online-checkout/payment-links/SQRMZUAYHNKQO5J7).

## Square holds: what Square itself says (researched 11 Dec 2026; each quote re-checked on its page, 24 of 25 confirmed, 1 corrected)
Alex, 11 Dec: "we must establish it fr and make it sure that is not gonna be on hold" (the $7,350 ring link on the new MA Square).
- **No published dollar threshold.** New accounts with no history can get a payment LIMIT (online payments over it are declined; Square points to a check or wire for the excess) [help 6569], a rolling RESERVE (reasons: new to Square, prepayment before delivery, sporadic sizes; card payments only, not ACH) [6832], or ALL transfers paused while it reviews something "out of the ordinary" (usually 1 business day; information requests at Dashboard > Settings > Account & Settings > Information requests, owner only, 1-2 business days) [8328, 8317]. Payment Terms §12: payouts deferred "temporarily or indefinitely" during an investigation; §14 reserve for any reason; no maximum time stated.
- Named trigger that fits MA today: "Transaction patterns that are unusual or inconsistent with your stated business type" [6386]. MA location = MCC 5691 clothing, type PHYSICAL (Square's docs call an online store MOBILE), and it sells jewelry online.
- **MCC cannot be changed by API here:** UpdateLocation only moves a general-purpose MCC (8999, 7299) to a specific one, once; 5691 is already specific (developer.squareup.com/docs/locations-api). US list includes 5944 Jewelry and Watches, 5699 Apparel. Dashboard path for category: not documented; ask Square support.
- No documented way to warn Square in advance of a big payment. Support: 1-855-700-6000 (callback option) or chat via "?" in Dashboard; live agents Mon-Fri 06:00-18:00 Pacific = 16:00-04:00 Athens [4993].
- Square's own high-ticket online checklist [6138, 6159]: buyer's government ID matches the card name; billing and shipping ZIP match; no splitting one order across cards; ship UPS/FedEx with signed delivery; keep tracking; refund policy on the receipt; business name that reflects what is sold; phone, address and website on receipts. If Square emails about a payment: do not ship until it answers.
- 3DS: Enhanced Security names Square Online, Invoices and some integrations, not payment links [8586]; a Risk Manager "Require 3D Secure" rule exists, whether it covers payment links is undocumented [7623]. No current Chargeback Protection product with caps found; Square covers Cash App Pay fraud disputes only [3882]. ACH: no reserves, but Square cannot contest an ACH return (consumers: 60 days).
- New account after Square closed the old one: no explicit clause. General Terms §13 (after a termination you agree to stop using the Services) and Payment Terms §2 (recovery from "any connected Square Account", undefined). Same owner: MA's bank on Square is held by ALEXANDROS BOUGIOUKLIS, and the site footer names AIGIS LLC, whose Square account Square closed on 9 Oct.
- Done 11 Dec ~17:30 Athens (UpdateLocation, read back): business_email mysterious@mysteriousarchive.com; description "Online store. Chrome Hearts pieces: jewelry, leather belts and buckles, hats, eyewear and footwear." (from the site's About page). website_url left EMPTY on purpose until the site is open with working photos (a locked "PRIVATE ACCESS" page is worse than none).
- Site audit 11 Dec (read-only): locked by the ma-gate worker (policy pages too); every product photo HTTP 500 because R2 is off (Cloudflare 403 code 10042 NotEntitled; fix is Alex's: dash.cloudflare.com > Storage & databases > R2 > Overview > finish the checkout it shows); the ring is not on the site; site shows no prices (offer chat); legal pages still name Stripe as the processor (app/storefronts/mysterious-archive/legal.tsx:70, :73, :85, :96).
- Told Alex: nobody can guarantee no hold on Square; the only sure path for this ring is a bank wire to his Mercury account. Card path order: R2 back on (Alex) -> photos checked, ring listed at $7,350, legal pages say Square, site opened on his word, website set on Square (me) -> Square chat: category to jewelry and a heads-up on the sale (Alex, text from me) -> at the sale, Square's checklist above.
- 11 Dec 2026 17:10 Athens, Alex: "make the square bro understand what I'm doing". Gave him a paste-ready chat message for Square support (Dashboard > "?" bottom left > live agent; agents until 04:00 Athens Fri night, then Mon 16:00): (1) category is clothing stores, but MA is an online reseller of authentic Chrome Hearts pieces, mostly jewelry and accessories: please change it to jewelry; (2) heads-up: a customer is buying a 22K gold cocktail ring for $7,350 via a Square payment link; buyer ID matched to the card, UPS/FedEx with signature, tracking and delivery proof kept; asks what Square needs beforehand. Website left out on purpose (site locked, photos down: R2 still off at 17:09). If asked: mysteriousarchive.com, being updated.
- 11 Dec 2026 ~17:20 Athens, Alex: "change my business information and be clear about chrome hearts and jewelry". Description now "Online store for authentic Chrome Hearts jewelry and accessories: rings, necklaces, belts and buckles, hats, bags and eyewear." (read back). MCC change tried and REFUSED by Square: FORBIDDEN "Disallowed update of MCC from 5691 to 5944" (proves the docs: only Square staff can change it; point 1 of the chat message). Type PHYSICAL left as is.
- Other ways to take the $7,350 (asked same day): Wise is closed (one of the 8 closed accounts). Mercury Invoicing (mercury.com/invoicing, read 11 Dec): free; left profile menu > Workflows > Invoicing; payment methods: ACH or wire instructions on the invoice (money lands in the Mercury balance, no processor), ACH debit only on paid plans (Plus $1/txn, Pro $0), cards / Apple Pay / Google Pay only "via Stripe" (2.9% + $0.30): Stripe closed Alex twice, so cards stay off. If the buyer pays through Mercury, delete Square link SQRMZUAYHNKQO5J7 so he cannot pay twice.
- Mercury cards (Alex: "I think they have card when you request", 11 Dec; he was right): Mercury invoices AND Mercury payment links can take card / Apple Pay / Google Pay, but only through a Stripe account connected in Mercury (Settings > Integrations > Stripe, new or existing; Stripe reviews it, hours), fee 2.9% + $0.30, card money goes to Stripe first then daily to Mercury, mandatory 7-14 day wait on the first payout (Mercury support article 29648131615508, read via search 11 Dec; help center blocks curl with 403). For MA that means a new Stripe account for AIGIS LLC, the company Stripe closed on 29 Nov. Wire / ACH on the same Mercury request land straight in Mercury.
- 11 Dec 2026 ~17:26 Athens: Alex is making the Mercury payment request in the Mercury iPhone app (screen "Payment details") and agreed: no Stripe ("Set up a stripe is not a good idea"). That screen: Destination account (pick his Mercury checking), "Use a secure virtual account number" (on), Methods always on: Manual transfer, Pay with Mercury, International wire; "Accept card payments" off (needs Stripe on mercury.com), "Accept ACH debit" off (paid plan). Next is disabled until an account is picked.
- 11 Dec 2026 ~17:35 Athens, Alex: "I'm not a jewelry store, it's a clothing store because you sell both. You sell Chrome Hearts." Re-checked and he is right: the live MA catalogue is 13 jewelry vs 27 clothing and accessories (belts and buckles 11, hats 7, clothing 3, bags 3, footwear 2, eyewear 1), and Chrome Hearts is a fashion house. Category stays clothing stores (5691); no category change asked of Square. Square description changed to match: "Online store for authentic Chrome Hearts clothing, jewelry and accessories: rings, necklaces, belts and buckles, hats, bags and eyewear." The Square chat message is now only the heads-up about the $7,350 ring (point 1 dropped).
- 11 Dec 2026 ~17:55 Athens, Alex: "Add my Instagram profile on Square". Set instagram_username = mysteriousarchive.newyork on the MA Square location (read back). That is the shop's Instagram (MYSTERIOUS, 532 followers, 8 posts on 11 Dec; it was the site's Make an offer DM target 29 Nov - 4 Dec). Revolut-link question researched in workflow revolut-link-check (personal Revolut EUR exists; Revolut Business for AIGIS was still pending in Oct per kerberos skill).
- How Alex reaches Square support (help 4993, read 11 Dec): only the owner can; Square POS app (iOS/Android) > ≡ More > Support > live agent (chat); or phone 1-855-700-6000 (callback option; not guaranteed for every seller). There is no email or API to send a support message for him: when he asks "can you send it", say so and give these steps.
- 11 Dec 2026 ~18:05 Athens, Alex: "remake the link for 7,000". Checked 0 payments first; catalog variation DM3JJKYHWQXIUCXN23S553QO set to $7,000; NEW link **https://square.link/u/JMl0W28d** (UMUCUJY4NYDOU2Q7, order pDhLwqHZElwRX3slHZWP7fX6276YY, total $7,000.00, tax $0; checkout page shows "Cocktail Ring 22K Gold $7,000.00"). Old $7,350 link SQRMZUAYHNKQO5J7 DELETED (square.link/u/jYaRyPNy now 404). Branded https://mysteriousarchive.com/pay/cocktail-ring now forwards to the $7,000 link (ma-gate 715f7686-5664-4760-87ae-401680921cab; the first request right after the deploy still hit the old version, then 5 of 5 went to the new one). Script: tools/square-link/reprice.py.
- Revolut link for the ring? (Alex, 11 Dec; workflow revolut-link-check, 20 findings, 19 confirmed on the pages): NO.
  - Personal Revolut (Revolut Bank UAB terms, 31 Mar 2026): payment links do take cards / Apple Pay / Google Pay, BUT "You must not use it for business purposes" (needs Revolut Pro or Business); non-personal use lets Revolut close or suspend immediately, and "Inbound payments will be rejected and returned to the sender"; link amounts are capped (cap shown only in the app; a third-party guide says about GBP 250 a week by card, not confirmed on a Revolut page); Revolut can make the payer open a Revolut account "because of the size or nature of the payment".
  - Revolut Business US (Revolut Technologies / Lead Bank terms, 22 Jan 2026): no card acceptance at all; money in only by ACH, FedNow, wires, Revolut transfers. EEA Business: only for companies registered locally; lists "Trading in antiques, precious metals, stones or art" as prohibited; merchant account always holds a reserve (0-100%, Revolut decides); non-EEA cards 2.8% + EUR 0.20 (Grow plan).
  - So the card path stays Square (the $7,000 link), the no-hold path stays a Mercury wire.
- 11 Dec 2026 19:34 Athens: Alex says the buyer "tried the link 3 times". Square API read: payments since 10 Dec = 0 (no charge on record; whether ListPayments shows FAILED declines is not documented in the SDK), $7,000 order pDhLwqHZElwRX3slHZWP7fX6276YY still DRAFT with no tenders, old $7,350 order CANCELED, merchant and location ACTIVE. Live checkout re-opened on a phone browser: "Cocktail Ring 22K Gold $7,000.00", card iframe, Google Pay, Cash App present. Asked Alex for a screenshot of what the buyer saw.
- Revolut Revtag (Alex: "my Revolut is Greek… like my girl sends me… safe for both?"): the US->Greece Revolut-to-Revolut transfer exists and is near-instant, but (a) seller: Greek personal terms forbid business use, a sale is business use, Revolut can restrict for unverified source of funds and then close/suspend with inbound payments returned; (b) buyer: Revolut US Cardholder Agreement (Lead Bank, eff. 16 Nov 2026, s.37) "WE OFFER NO PROTECTION FOR AUTHORIZED PAYMENTS FOR GOODS AND SERVICES", Revolut-to-Revolut transfers cannot be cancelled once processed; new US account card top-ups: US cards in USD only, daily limit unpublished, credit top-up fee up to 3% after the first free one (workflow card-link-options, research stage; verification pending).
- 11 Dec 2026 ~19:45 Athens, Alex: "He is Korean" (the ring buyer lives in South Korea; same customer who asked about shipping to Korea). Checked: (1) Revolut's own help page "What countries are supported" (help.revolut.com, read in headless Chrome) lists Australia, Brazil, EEA, Japan, New Zealand, Singapore, Switzerland, UK, US, Mexico (waitlist): NO South Korea, so a Korea resident cannot open Revolut and the Revtag idea is dead. (2) The live $7,000 Square checkout's Country list and phone list both include South Korea (KR / +82); payment options shown: Payment card, Cash App Pay, Bank (ACH). (3) Square help 5085 / 6692 (search snippets): most internationally issued cards accepted; payment links work for international sales (no tax/shipping-fee settings); a 1.5% international card fee is on Square's developer page (not re-checked as current). Advice: buyer checks overseas online payments + limit in his card app, one more try; else international wire to Mercury (the Mercury payment request has "International wire" on).
- 11 Dec 2026 ~19:50 Athens, Alex: Square is out for the Korean buyer ("he tried the link many times"), "tell me what to do". Answer: international wire via the Mercury payment request (International wire is on there); if the buyer wants protection, Escrow.com by wire. Card routes checked in workflow card-link-options (research stage, official pages): Escrow.com cards capped at $5,000 ('Not available' from $5,000.01; card limited for jewelry/designer goods and not offered to first-time parties), wire any amount, fee 2.4% = $168 ($5,000.01-$50,000 tier, min $130), LLC account needs ID + proof of address + formation document, review up to 2 business days, seller paid after the inspection period; Payoneer payment requests/links forbid 'the sale of goods and/or services to consumers' and list precious metals / high value goods; Airwallex Payment Links need an approved Payments application (luxury/high-value needs explicit approval; non-US card 4.30% + $0.30; earliest Tue 15-Wed 16 Dec if the Oct business account is approved); MoonPay Commerce card option needs MoonPay partner keys; NOWPayments + Banxa ~10 business days KYB; Trustap pays sellers via Stripe; Grailed and Depop pay out only via Stripe or PayPal; Poshmark US/Canada addresses only; eBay new-seller limits and up to 31-day holds on high-priced items.
- Workflow card-link-options DONE (11 Dec 2026 ~20:10 Athens; 5 research + 5 verify agents, official pages, 256 checks: 226 confirmed, 19 corrected, 4 unverifiable, 0 refuted). Verified verdicts for one $7,000 card payment by link, seller = Greek-resident owner of a Wyoming LLC with Mercury, 8 prior closures:
  - NOT usable: Revolut Revtag (personal EEA terms ban business use; immediate closure for non-personal use returns inbound payments; buyer: US Cardholder Agreement s.37 no protection for authorized payments for goods, and he must "only use transfer features with people or merchants that you know"; Revolut is not available to Korea residents anyway); Grailed + Depop (payouts only via Stripe or PayPal); Poshmark (US/Canada addresses only); Payoneer payment requests/links (ban on 'the sale of goods and/or services to consumers'; high value goods listed); Payoneer Checkout (Stripe, HK entity); Trustap (Stripe payouts); BitPay + Coinbase Business (crypto only); NOWPayments (ToS 15.1: not for EU or US residents); QuickBooks Payments (principals must not reside outside the US); Helcim (owner SSN/SIN); Melio (B2B only); Remitly (consumers only, "do not send money to people you do not know"); Escrow.com by CARD (capped at $5,000).
  - Unclear: eBay (no published new-seller limit for a $7,000 listing; reseller must register as a business seller; high-priced items held up to 31 days); SumUp US (ITIN ok, but 'merchant operating outside the United States' is on its cannot-always-support list); MoonPay Commerce card option (needs MoonPay partner account + KYB, no timeline).
  - Usable in days: Airwallex Payment Links (US LLC with foreign owner allowed; luxury/high-value goods need Airwallex approval; 3DS built in; non-US card 4.30% + $0.30 = $301.30 on $7,000; if the Oct business account is active and a complete Payments application goes in Fri 11 Dec, link Mon 14 - Tue 15, money Tue 15 - Wed 16, later if a reserve or first-settlement delay applies; a foreign-operated LLC can be asked for a statement from a brick-and-mortar US bank and Mercury statements are NOT accepted for that). Leads not researched in depth: Tazapay (cross-border, jewellery case-by-case), Rapyd (gold/precious metal dealers restricted), Durango (high-risk broker, days).
  - Usable today: wire / international wire to Mercury (no processor); Escrow.com by wire ($7,000 ok, 2.4% = $168, account review up to 2 business days, paid after inspection).
  - Told Alex "Airwallex Tuesday at the earliest" before verification; corrected to Monday for the link.
- 11 Dec 2026 23:30 Athens, workflow card-like-square-eu (4 agents, official pages; verify: 146 confirmed, 6 corrected, 2 refuted, 1 unverifiable) for Alex: "Find me a way to get paid so this idiot pays with credit card… What is like Stripe? What is like Square?" (Korean buyer, $7,000 ring):
  - EU Square-likes ALL need a REGISTERED Greek business (AADE / gov.gr registry); none takes an unregistered individual or the Wyoming LLC. myPOS (best pick): verification "usually up to 72 business hours" (best case), no payments before it; Payment Request link (USD or EUR); 3D Secure mandatory; non-EEA card 2.90% + EUR 0.20 (EUR 174.20 on EUR 6,000); credited same business day; Acceptance Policy prohibits "Trading and Wholesale of precious metals and stones", pawn shops, "High-risk products and services", dropshipping, counterfeit: declare the ring exactly as what it is. SumUp GR: 1-3 business days, flat link fee, 3DS on all online payments, but "high-value transactions ... may be stopped". Viva.com: freelancer account via gov.gr, no published review time, international cards 2.06% + EUR 0.24 plus pass-through (~4.6-4.9% total), "Massive sale of rare or precious metals or stones" unacceptable, Google Pay off for MCC 5094. Mollie (Greece since 26 Mar 2026): cards need a 5-7 day activation review, EUR 10,000 default per-card cap. EveryPay: non-EU consumer card 3.70% + EUR 0.24 (EUR 222.24), review time unpublished. Revolut Business merchant: not usable (high value goods / precious metals). Nexi XPay Pay-by-Link and Paysera noted, no faster.
  - US LLC route: Airwallex Payments review "within 1-2 business days" (help 14224332701071), link Mon 14 - Tue 15 Dec if the Oct business account is active; luxury/high-value approval; international card $301.30. Korean domestic-only cards: Airwallex Korean Local Cards (early access, 7-14 days) or Tazapay (KYB 3-7 business days + ~1 week Korean-card onboarding, up to USD 15,000, first card payout up to 14 days). Eximbay and PortOne: not usable (Korean business only; Eximbay rejects luxury goods, resellers, products over KRW 5M). Antom (Alipay+ Kakao/Naver/Toss): unclear timing.
  - Told Alex: myPOS if his Greek sole proprietorship is still open, else Airwallex with the LLC; either way the buyer turns on overseas online payments. Asked whether the Greek business is still open.
- 12 Dec 2026 ~15:07 Athens, Alex: "his link, the square link from yesterday, can you do it 2000?" then "write in the notes that this is partial payment".
  Square read first: 0 payments on the account, the $7,000 order still an unpaid DRAFT. Catalog variation DM3JJKYHWQXIUCXN23S553QO set to $2,000; new link
  FZMMPUXQXXG465AG https://square.link/u/WxwGOC99 (order RLRYdgIsDK9ISUrMbCtYzWabryIZY), with "Partial payment" as the order line note AND the link's
  payment_note (Square SDK: payment_note is added to the Payment and to the buyer's post-payment confirmation email). The checkout page shows neither
  note (checked live on phone and desktop: "Cocktail Ring 22K Gold $2,000.00", photo, Pay $2,000.00). Deleted, both 404 now: the $7,000 link
  UMUCUJY4NYDOU2Q7 (square.link/u/JMl0W28d) and a first $2,000 link without the note, 3AUSE5MK56FT7JW7 (P52AJONV). Branded
  mysteriousarchive.com/pay/cocktail-ring -> WxwGOC99 (ma-gate version 21dde3b6; way back = the 11 Dec 15:40 UTC version). Site still locked.
  Script: tools/square-link/reprice.py <usd> <old link id> "<why>" ["<note>"] (stops if any payment exists or the old order is not an unpaid draft).
- Krepling Pay (Alex 12 Dec 2026 14:43 Athens: "krepling lets connect and see wassup", screenshot of merchant.krepling.com Connect "Save your secret key";
  Merchant Id + secret stored in .dev.vars as KREPLING_MERCHANT_ID / KREPLING_SECRET_KEY, gitignored). Workflow krepling-check (2 agents, read-only), 15:11 Athens:
  - Who: Krepling Inc., Chattanooga TN (founders Liam and Travis Gerada; ~$3M seed; e-commerce platform since ~2020, Krepling Pay GA 1 Jul 2025).
    Cards processed by TSYS (Global Payments; status API + plugin code), sponsor banks Wells Fargo, Synovus, Deutsche Bank; dashboard also names RS2
    per account. No Stripe underneath. Tiny footprint: WooCommerce plugin 10 installs, 0 reviews (G2 0, no Trustpilot/BBB); no complaints found.
  - Terms: jewelry is on the HIGH-RISK list (AUP Exhibit B): approval only after enhanced due diligence with a personal guarantee and 3 months of
    processing statements; KYC tier high risk = average ticket > $5K; refuses MATCH-listed merchants and "excessive chargebacks or refunds".
    Luxury resale / designer / clothing not named anywhere. Counterfeit reports -> suspension. Terms allow reserves, withholding and immediate suspension
    ("Existing funds may be held until resolution") although the marketing says "money is never held". Fees 2.5% + 30c (homepage says 25c),
    $15 per dispute (returned if won), payouts T+2. Activation: 6 steps incl. proof of entity, 3 months statements, ownership, SSN or passport; review
    checks the LIVE website and its products (mysteriousarchive.com is behind the code lock); until Live only demo payments.
  - API: the stored key was REFUSED on every read: GET gateway.krepling.com/api/server/one-time-payments/ -> 403 {"detail":"Invalid API key secret."}
    (likely a character misread from the screenshot; the secret is shown once, so a fresh key with the Copy button is needed). Even a working key reads
    only payments/plans/subscriptions; account status, bank and verification are dashboard-only (Connect -> Account status). No payment links, no
    hosted page for a non-WordPress site, no working sandbox (docs promise sk_test_, product has none) -> payments rule 22 blocks a live switch.
    Integration path if wanted: hosted card fields (pci.krepling.com tokenize) + server charge, shaped like the Square on-site path
    (square.server.ts / checkout.square.tsx / square-reconcile), new 'krepling' payment_providers row. Evidence: scratchpad/krepling/research/.
  - 12 Dec, Alex: "Can you make payment links with Krepling and I check out on the link if they accept me?" Checked the dashboard's own code
    (merchant.krepling.com bundle): NO payment-link feature. The only "Copy link" is the receipt link (Transactions -> Receipt, "share it for proof
    of payment"). The Checkout Builder has a layout "Krepling-hosted page: a standalone page on pay.krepling.com ... Krepling sets up the hosted page
    for your store" (a store-cart checkout, set up by their team, not a link per item). No "demo" or test-payment string anywhere in the dashboard.
    What works for us once the account is Live: our own /pay/<piece> page with Krepling's hosted card fields + server charge. No self-payment to
    test (rules 18/22); ask Krepling support for the sk_test_ keys the docs promise before the first real order.
- 12 Dec 2026 15:17 Athens, Alex: "what is another way that I can send a payment link fast?" (ring now $2,000 partial). Answered from the two verified
  workflows of 11 Dec (card-link-options, card-like-square-eu), nothing new researched: today only Square takes his card (link live at $2,000);
  next card link = Airwallex Payments with the LLC (review 1-2 business days -> Mon/Tue; foreign card 4.30% + $0.30 = $86.30 on $2,000), or myPOS
  if the Greek business is still registered (up to 72 business hours); at $2,000 Escrow.com by card is possible (card cap $5,000; seller paid after
  inspection); today without a card = international wire to Mercury. If his card blocks overseas online payments, every link fails the same way.
- 12 Dec 2026 15:20 Athens, Alex: "check the account if the links is possible to work" -> Square read-only (tools/square-link/account_check.py):
  merchant "mysterious archive" US ACTIVE (created 3 Dec); location LHHPJDT56SA9Z ACTIVE, capabilities CREDIT_CARD_PROCESSING + AUTOMATIC_TRANSFERS,
  MCC 5691, website_url EMPTY (no website on the account; the site is behind the code lock), Instagram set; bank CHECKING VERIFIED; payments since
  1 Dec = 0 of any status (whether declined attempts are listed is not documented in the SDK), payouts 0, disputes 0; only link = FZMMPUXQXXG465AG
  $2,000 DRAFT with "Partial payment"; checkout: Apple Pay, Google Pay, Cash App, bank (ACH) on, Afterpay $10-$2,000, coupons on, customer notes off.
  No Airwallex key exists anywhere (.dev.vars, tools/*/.keys.json, env), so Airwallex cannot be read yet.
- 12 Dec 2026: OWN SQUARE CHECKOUT live at https://mysteriousarchive.com/pay/cocktail-ring (ma-gate worker, tools/gate/checkout.js; way back = ma-gate version 21dde3b6, the plain redirect). Item, price and note read live from Square link FZMMPUXQXXG465AG; one fixed-key order per link+price so a paid order cannot be paid twice; same-key retry on Square errors; card form = Square Web Payments SDK with buyer verification (3DS). Square token is a Cloudflare secret SQUARE_TOKEN (not in git). Every attempt is logged as "pay-attempt" (decline code, card brand, card country) in the worker's Cloudflare logs. Tested: 46 server branches + browser sim (tools/gate/test). No live test charge.
- 12 Dec 2026: PayKings application page says it declines signers who are not US citizens (same as PaymentCloud). MCC for MA = 5944. AIGIS LLC filed 2024-05-30. Durango +1 866-415-2636 is the non-US-owner option.
