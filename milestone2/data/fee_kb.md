# Fee knowledge base (Groww)

Facts restated from Groww's official pricing and help pages, checked on 24 Dec 2026.
The fee explainer is generated ONLY from the card that matches the fee users are confused about.

@fee dp_charges
name: DP (depository participant) charges
checked: 2026-12-24
source: https://groww.in/pricing
source: https://groww.in/help/stocks,-f&o,-ipo-&-mtf/searchable/when-are-dp-charges-levied
facts:
- DP charges apply when shares are debited from your demat account, which happens when you sell shares you hold (delivery). They are charged per sell transaction.
- There is no DP charge when you buy shares, and no DP charge on intraday trades.
- The charge has two parts: a depository fee of ₹3.5 (₹3.25 for women) and a Groww fee of ₹16.5.
- Groww's ₹16.5 part is ₹0 when the sell value is under ₹100; the depository part still applies.
- 18% GST is added on top of the DP charge.
- DP charges are separate from brokerage, so a delivery sell shows both on the contract note.
@end

@fee brokerage
name: Brokerage and the other charges deducted on a stock trade
checked: 2026-12-24
source: https://groww.in/pricing
source: https://groww.in/help/stocks,-f&o,-ipo-&-mtf/discoverable/what-are-the-different-charges-mentioned-in-the-report
facts:
- Brokerage is only one part of what is deducted on a trade: Groww charges ₹20 or 0.1% of the order value per executed order, whichever is lower, with a minimum of ₹5.
- When you sell shares from your holdings (delivery), a separate DP charge applies per sell transaction: a depository fee of ₹3.5 (₹3.25 for women) plus Groww's ₹16.5, which is ₹0 if the sell value is under ₹100.
- Government and exchange charges are added on top: STT (0.1% on delivery buy and sell; 0.025% on intraday sell), stamp duty on buy, exchange transaction charges and the SEBI turnover fee.
- 18% GST applies to brokerage, DP charges, exchange transaction charges and SEBI fees.
- Because of these items, the total deducted on a trade is usually more than the brokerage alone, especially on small orders.
- Every charge for a trade is listed line by line in the contract note Groww provides for that trade.
@end

@fee statutory_charges
name: Statutory and regulatory charges (STT, stamp duty, exchange and SEBI fees, GST)
checked: 2026-12-24
source: https://groww.in/pricing
source: https://groww.in/help/stocks,-f&o,-ipo-&-mtf/discoverable/what-are-the-different-charges-mentioned-in-the-report
facts:
- Besides Groww's brokerage, every trade carries charges set by the government, exchanges and SEBI; Groww collects them and passes them on.
- Securities Transaction Tax (STT) is 0.1% on delivery buy and sell, and 0.025% on intraday sell only.
- Stamp duty is 0.015% on delivery buy and 0.003% on intraday buy.
- Exchange transaction charges are 0.00307% on NSE and 0.00375% on BSE, and the SEBI turnover charge is 0.0001%, on both buy and sell.
- 18% GST applies to brokerage, DP charges, exchange transaction charges and SEBI fees.
- These charges are shown line by line in the contract note for each trade.
@end

@fee mtf_interest
name: MTF (margin trading facility) interest and brokerage
checked: 2026-12-24
source: https://groww.in/pricing
source: https://groww.in/pricing/stocks
facts:
- With MTF, Groww funds part of your stock purchase, and you pay interest on the funded amount.
- The MTF interest rate is 14.95% per annum on the funded amount.
- MTF brokerage is 0.1% of the order value per order.
- Converting an intraday position to MTF is also charged 0.1% of the order value per order.
- Pledge and unpledge orders are charged ₹20 per ISIN.
- Regular statutory charges and GST apply in addition.
@end

@fee auto_square_off
name: Auto square-off charge
checked: 2026-12-24
source: https://groww.in/pricing
source: https://groww.in/pricing/stocks
facts:
- If an intraday position is still open near market close, the system squares it off automatically.
- Groww charges ₹50 per position for an auto square-off.
- 18% GST is added on the auto square-off charge.
- Closing an intraday position yourself before the square-off time avoids this charge.
- Normal brokerage and statutory charges still apply to the trade itself.
@end

@fee upi_mandate
name: Brokerage on orders placed using UPI mandate balance
checked: 2026-12-24
source: https://groww.in/pricing
source: https://groww.in/pricing/stocks
facts:
- Groww's pricing page lists a separate brokerage for equity orders placed using UPI mandate balance.
- That brokerage is 1% of the order value, with no maximum cap.
- This is different from the standard brokerage of ₹20 or 0.1% per executed order, whichever is lower (minimum ₹5).
- 18% GST and statutory charges apply in addition.
@end

@fee exit_load
name: Mutual fund exit load
checked: 2026-12-24
source: https://www.amfiindia.com/uploads/AMFI_Understanding_Mutual_Funds_IAP_Booklet_Final_Website_version_860a5b77aa.pdf
source: https://www.mutualfundssahihai.com/en/glossary?page=1
facts:
- An exit load is a fee deducted from the NAV when you redeem mutual fund units within a period set by the scheme.
- It is set by the fund house (AMC) for each scheme and disclosed in the scheme documents; it is not a Groww platform fee.
- Example: with a NAV of ₹100 and a 1% exit load, the redemption price is ₹99 per unit.
- Exit loads are meant to discourage very early redemptions; most schemes other than liquid funds charge one within a stated period.
- Units redeemed after the exit-load period do not attract it.
@end
