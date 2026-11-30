# Competitor analysis and SWOT: Tulpar

1. [Competitor analysis](#competitor-analysis)
2. [SWOT analysis](#swot-analysis-tulpar)

## Competitor analysis

Sources were checked on 30.11.2026. Only facts found in the linked sources are used.

| Competitor | What they do well | Weak points (for a client or partner) | How Tulpar is different |
|---|---|---|---|
| **Kviku** (Russia, fintech / MFO) | Fully online loans and POS instalments; signs the contract electronically, no office or courier. Since 2019 one of the partners for buying on credit on **Ozon** (purchases from 3 500 to 250 000 RUB, contract signed online) [1][2][3]. | Works in Russia, not in Kazakhstan; identity check is a form + online identification + SMS code [3], not a face liveness check. | Built for KZ (KZT, IIN, Kaspi QR, Kazakh language); face match + liveness before every application; the same core can be embedded into a marketplace checkout, like Kviku on Ozon. |
| **Kaspi Red+ / Kaspi instalments** (Kaspi.kz, Kazakhstan) | Huge network: Kaspi Red+ is interest-free instalment buying, opened in the app in about 1 minute, limit 50 000–500 000 KZT, accepted at more than 130 000 partners by Kaspi QR [4][5]. | Closed ecosystem: a shop must be a Kaspi partner; the product is only for purchases inside Kaspi; not available as a system another MFO can use. | Tulpar is an open IS for an MFO or a shop: own approval rules, own admin panel, several payment methods (card, PayPal, Kaspi QR, WeChat Pay demo). |
| **Solva** (MFO OnlineKazFinance JSC, Kazakhstan) | Licensed KZ MFO (ARDFM licence No. 02.21.0004.M), online microloans to a card via app and site, decision in minutes; app login by PIN, face or fingerprint [6][7]. | Focus on larger loans (app lists 200 000–4 000 000 KZT, 6 months–5 years) and SME clients; in 2026 it is moving to a bank licence and secured loans [7][8]. | Tulpar targets small fast loans; liveness check on the web (no app install); support tickets and personal data changes go through an auditable admin process. |

### Market idea (from the team)

Kviku shows that a lender can live **inside a marketplace checkout**. Tulpar's core (face check, approval rules,
schedule, payments) is a set of REST APIs, so it can be adapted for online marketplaces or local KZ shops:
a buyer takes a small loan while paying for an order and confirms identity by face, without visiting an office.

### Sources

1. Kommersant, 15.02.2019, "Kviku поможет гражданам совершать покупки в кредит на Ozon": https://www.kommersant.ru/doc/3887707
2. Retail.ru, 30.01.2019, "Ozon запустил онлайн-кредитование": https://www.retail.ru/news/ozon-zapustil-onlayn-kreditovanie/
3. Kviku official site and news: https://kviku.ru/ , https://kviku.ru/news/more/391
4. Kaspi Guide, "What is Kaspi Red+": https://guide.kaspi.kz/client/kz/red/conditions/general/q16127
5. Kaspi Guide for partners, Kaspi Red+ limits: https://guide.kaspi.kz/partner/kz/red/sales/q1160
6. Solva official site: https://solva.kz/
7. Solva.kz app, App Store (KZ): https://apps.apple.com/kz/app/id1597473863
8. Finteqstan, 21.10.2026, "Solva changes lending model ahead of banking license": https://finteqstan.com/en/news/mfo-solva-menyaet-model-kreditovaniya-pered-polucheniem-bankovskoy-litsenzii

## SWOT analysis: Tulpar

| **Strengths** | **Weaknesses** |
|---|---|
| • Face match + liveness (random head turns) before every loan application and for password reset: a printed photo or a still video does not pass.<br>• Full loan cycle in one system: application, auto/manual approval, schedule, payments, penalty, early payoff.<br>• 4 interface languages (RU / KZ / EN / 中文).<br>• Admin panel with search by name / ID / IIN / phone / e-mail, statistics, support queue, client card edit with history.<br>• Security basics: JWT, roles, rate limits, audit log, no secrets in Git.<br>• 462 automated tests. | • Prototype: SQLite, one server, no real payment gateway (PayPal, Kaspi QR and WeChat Pay are demos).<br>• No real credit bureau or government ID (eGov) check; scoring is simple rules.<br>• Liveness is head-turn based, not certified; it needs a webcam and good light.<br>• Small team, frontend is being redesigned during End-term. |
| **Opportunities** | **Threats** |
| • Embedded lending in marketplaces and local KZ shops (like Kviku on Ozon).<br>• Growing online payments in KZ (Kaspi QR) and Chinese tourists / traders (WeChat Pay, 中文 interface).<br>• Integration with eGov / credit bureau APIs and real payment providers.<br>• Telegram bot as a cheap channel for reminders and support. | • Strong incumbents: Kaspi.kz ecosystem, licensed MFOs like Solva.<br>• Strict regulation of MFOs and personal / biometric data (licence from the financial regulator, data protection law).<br>• Deepfakes and more advanced spoofing attacks against face checks.<br>• Leak of biometric data would be very damaging (we store only face vectors, but they are still personal data). |
