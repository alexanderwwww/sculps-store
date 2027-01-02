---
name: crypto-card
description: Alex's plan (26 Dec 2026) to build a Phantom-style crypto wallet plus the exact glowing colour-screen card from the bat.not.bad / "Print World" reel, with tap to pay. Load before any work on the wallet app, the card, card partners or the Shenzhen device.
---
# crypto card (Alex, 26 Dec 2026: "I want exactly the video one. Set up the plan how to build it")

## The video
Card-shaped device, colour screen, swipe up to choose coin (PRT, SOL, ETH, BTC), balance + chart per coin, edge glows in the coin's colour, "Print World" / XP branding. Most likely a render. Nothing on the market does all of it.

## The key fact that makes it buildable
A 0.76 mm ISO bank card cannot hold a colour screen, battery and lights. A payment DEVICE can: smart rings, watches and key fobs tap to pay through a certified secure element + a token from Visa/Mastercard (VTS/MDES). So the video card is built as a 2-3 mm card-shaped payment device, not an ISO bank card.

## Stack
1. Wallet app (no licence): keys on the phone, Solana/ETH/BTC via rented nodes (Helius, Alchemy), swaps via Jupiter / 0x / LI.FI with our fee (Phantom ~0.85%), buy-with-card via MoonPay/Transak. Card UI in the app = the video look.
2. Card program partner (their licence, our brand): Rain, Baanx (MetaMask Card), Reap, Immersve, Bridge. Users pass KYC in our app, get a virtual card + Apple Pay. Company = AIGIS LLC.
3. Device payment enablement (wearable route): Digiseq, Fidesmo, Tappy-type platforms: certified secure element + token provisioning + Visa/MC device certification.
4. Shenzhen ODM builds the device: flexible AMOLED, thin LiPo + wireless charging, BLE chip (nRF52/54 class), touch strip for swipe, light-guide RGB edge, glass/metal body, the secure element from step 3.

## Order
A wallet app + in-app card look (no licence) -> B partner virtual card + Apple Pay -> C enablement partner signed -> D Shenzhen prototype -> E certifications (FCC/CE + payment device) -> F small batch.
Figures (typical industry quotes, verify per supplier): prototype tens of thousands of $, tooling + certification low six figures, first batch 1-5K units, 9-15 months for the device. App + virtual card first, in weeks.

## Not allowed / truths
- A random Alibaba factory cannot make it pay: the chip must come through the enablement/card partner.
- Never hold users' keys (custody = licences).
