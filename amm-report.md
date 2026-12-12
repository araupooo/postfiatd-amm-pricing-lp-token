# Postfiatd AMM Pricing and LP-Token Assessment

Pinned source: postfiatd commit
`0085a1ff885d6a446369cf73a4430f75af22be55`. All line numbers were
verified with `grep -n` on a local checkout of that commit.
Permalinks use
`https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/<path>#L<line>`.
Inventory: `amm-inventory.md` (script-extracted, regenerated in
CI with empty diff). Model: `scripts/amm_harness.py`, 165 cases,
0 failures, 165 distinct per-case SHA-256 digests.

## Surface

Seven AMM transaction types exist in the pinned tree:
AMMClawback (31, gated by `featureAMMClawback`), AMMCreate (35),
AMMDeposit (36), AMMWithdraw (37), AMMVote (38), AMMBid (39),
AMMDelete (40), the latter six gated by `featureAMM` in
`transactions.macro` and additionally by `ammEnabled()` =
`featureAMM && fixUniversalNumber` in each `checkExtraFeatures`.
AMMClawback has no `checkExtraFeatures`, so it is not subject to
the `fixUniversalNumber` half of that gate. The `ltAMM` ledger
entry (type `0x0079`) carries 10 fields; `sfTradingFee` is
`soeDEFAULT` and `sfVoteSlots`/`sfAuctionSlot` are optional, so a
zero fee and absent slots are representable states. One RPC,
`amm_info` (USER role), exposes pool state. Seven AMM
feature/fix rows exist, including `fixAMMv1_3` (rounding) and
`fixAMMClawbackRounding` (the only AMM fix with
`VoteBehavior::DefaultNo`).

## Claims

- **C1. Fee units.** `getFee(tfee) = tfee / 100000`; the valid
  range is 0..1000 (`TRADING_FEE_THRESHOLD`), i.e. 0%..1%. One
  unit is 0.001% = 0.1 basis points, despite `feeMult` /
  `feeMultHalf` doc comments calling `tfee` "basis points".
  `AMMCore.h` L31, L96-L121. Harness: fee_conversion,
  fee_units, fee_bound_reject.
- **C2. Initial LP issuance.** `ammLPTokens = sqrt(asset1 *
  asset2)` under the stated invariant
  `sqrt(asset1*asset2) >= LPTokenBalance`; with `fixAMMv1_3`
  the root rounds downward. `AMMHelpers.cpp` L25-L36.
  Harness: initial_lp_tokens, fixammv13_rounding.
- **C3. Two-asset deposit is proportional and limiting-side.**
  `a = (t/T)*A`, `b = (t/T)*B`; `equalDepositLimit` issues
  tokens for the smaller of the two requested fractions and
  deposits only the corresponding amounts. `AMMDeposit.cpp`
  equalDepositLimit (anchor in inventory). Harness:
  two_asset_deposit, two_asset_deposit_limit.
- **C4. Single-asset deposit (Eq. 3 code).**
  `f1 = 1-fee`, `f2 = (1-fee/2)/f1`, `r = b/B`,
  `c = sqrt(f2^2 + r/f1) - f2`, `t = T*(r-c)/(1+c)`.
  `lpTokensOut`, `AMMHelpers.cpp` L45-L66. Fee strictly reduces
  tokens out vs the zero-fee case. Harness:
  single_asset_deposit.
- **C5. Eq. 3 comment sign error.** The comment at
  `AMMHelpers.cpp` L39-L41 writes `sqrt(f2**2 - b/(B*f1))`;
  the code at L54 adds. The comment radicand is negative once
  `r > f1*f2^2`, so the comment formula is not merely
  imprecise, it is undefined for large deposits, while the
  code radicand is always positive. Harness:
  eq3_comment_vs_code_sign.
- **C6. Deposit inverse.** `ammAssetIn` (Eq. 4) solves Eq. 3
  for the deposit via the quadratic in `AMMHelpers.cpp`
  L80-L105; harness round-trips recover the original deposit
  to <1e-30 relative error at 50-digit precision. Harness:
  single_asset_deposit.
- **C7. Single-asset withdraw (Eq. 7/8).**
  `lpTokensIn`: `c = fr*fee + 2 - fee`,
  `t = T*(c - sqrt(c^2 - 4*fr))/2` (L112-L132);
  `ammAssetOut` is its algebraic inverse (L145-L164). For 0 < withdraw < balance, a positive fee
  strictly increases tokens required vs zero fee (at the
  formula endpoint withdraw = balance both require the
  full LP supply). Harness:
  single_asset_withdraw.
- **C8. Deposit/withdraw asymmetry.** For the same pool, amount
  and nonzero fee, withdrawing one asset costs more LP tokens
  than depositing the same amount of that asset issues
  (fee is charged on both legs' economics). Harness:
  deposit_withdraw_asymmetry.
- **C9. Invariant preservation.** After modelled single-asset
  deposit/withdraw, `sqrt(newA*newB) >= new LPTokenBalance`
  holds in every case; in ideal arithmetic zero-fee
  operations attain equality when the starting invariant
  is equal, positive fees on interior operations
  (0 < amount < balance) leave the pool strictly above
  it; full-balance withdrawal reaches equality at zero. Harness: invariant_after_deposit,
  invariant_after_withdraw.
- **C10. Vote fee denominator is voters only.**
  `fee = roundNearestEven(sum(fee_i * lp_i) / sum(lp_i))`
  (Number-to-int64 conversion rounds to nearest, even on
  tie: `Number.h` L327) over current
  vote-slot entries with nonzero LP balance (AMMVote.cpp
  L203); non-voting LP supply does not dilute. A sole voter
  with 1 LP token against 1e9 total sets the fee alone in the
  model, matching the code path. Nearest-even rounding means a weighted
  average of 1.5 becomes fee 2 and 2.5 becomes fee 2; a
  resulting 0 removes
  `sfTradingFee` (and discounted fee) rather than storing 0.
  Harness: vote_weighted_fee.
- **C11. Vote slots.** At most 8 (`VOTE_MAX_SLOTS`); a new
  voter replaces the smallest holder only if strictly more LP,
  or equal LP with strictly higher fee; otherwise the vote is
  a no-op refresh ("insufficient tokens to override other
  votes", AMMVote.cpp L191). Stored weight is
  `roundNearestEven(lp * 100000 / totalLP)` (e.g. lp=1,
  total=6 gives 16667, not 16666). Harness: vote_weight,
  vote_slot_replacement.
- **C12. Creator seeding.** `initializeFeeAuctionVote`
  (AMMUtils.cpp L340-L384) gives the creator the sole vote
  slot at weight 100000 and the auction slot free: price 0,
  expiration parentClose + 86400s. Harness:
  auction_creator_free (predicate; citation-backed).
- **C13. Discounted fee truncation.** Discounted fee =
  `tfee / 10` integer division everywhere it is set
  (AMMUtils.cpp initialize, AMMVote.cpp L210, AMMBid.cpp
  L205-L206). Fees 1..9 discount to 0 — slot holder and up to 4
  authorized accounts trade fee-free — and fee 19 discounts
  to 1, not 1.9. `getTradingFee` (AMMUtils.cpp L179-L208)
  returns the discounted fee only while unexpired and only
  for slot owner/auth accounts. Harness: fee_conversion
  (discounted column), discounted_fee_truncation.
- **C14. Auction minimum price.** `minSlotPrice =
  LPTokenBalance * getFee(tfee) / 25` (AMMBid.cpp L209-L210).
  At zero trading fee the minimum price is 0, so an expired
  slot can be taken for 0 LP tokens (the discounted fee is
  also 0, so the slot confers no fee benefit in that state).
  Harness: auction_min_slot_price.
- **C15. Takeover price and refund.** Slot index is
  `elapsed / 4320` over 20 intervals of the 24h slot
  (`ammAuctionTimeSlot`, AMMCore.cpp L108-L127). Takeover
  price: slot 0 `1.05*pricePurchased + minSlotPrice`; later
  slots `1.05*pricePurchased*(1 - fractionUsed^60) +
  minSlotPrice` (AMMBid.cpp L327-L332), where
  `fractionUsed = (slot+1)/20`. Refund to the previous owner
  is linear: `(1 - fractionUsed) * pricePurchased` (L343);
  the remainder of the payment is burned (LPTokenBalance
  reduced). In the tailing slot (19) `validOwner` is false
  (L219-L222), so a new bidder pays only `minSlotPrice` and
  the previous owner receives no refund. Harness:
  auction_time_slot, auction_takeover.
- **C16. Bid bounds.** Preclaim validation rejects either
  supplied bound above the bidder's LP holdings or at/above
  pool LP supply, and `sfBidMin > sfBidMax`, with
  `tecAMM_INVALID_TOKENS` (AMMBid.cpp L131-L165). Payment
  selection: `sfBidMin` raises the payment to at least the
  minimum; `sfBidMax` rejects (`tecAMM_FAILED`) if the
  computed price exceeds it; payment above the bidder's LP
  balance is `tecAMM_INVALID_TOKENS`. At most 4 auth
  accounts (`AUCTION_SLOT_MAX_AUTH_ACCOUNTS`). Harness:
  auction_bid_bounds, auction_bid_bound_validation,
  auction_auth_accounts_bound.
- **C17. LP-token currency.** `ammLPTCurrency` =
  `0x03 || first 19 bytes of sha512Half(min(cur1,cur2),
  max(cur1,cur2))` (AMMCore.cpp L43-L54; sha512Half is the
  first 256 bits of SHA-512, digest.h). Order-independent by
  construction. Harness: lpt_currency.
- **C18. Validation predicates.** Identical pair or asset
  outside the pair -> `temBAD_AMM_TOKENS`; bad currency ->
  `temBAD_CURRENCY`; XRP with nonzero issuer ->
  `temBAD_ISSUER`; negative amount, or zero amount when
  `validZero` is false -> `temBAD_AMOUNT` (AMMCore.cpp
  invalidAMMAsset/invalidAMMAmount). AMMDelete requires
  `LPTokenBalance == 0` else `tecAMM_NOT_EMPTY`
  (AMMDelete.cpp). Harness: invalid_amm_predicate
  (predicate transcription; citation-backed).

## Findings worth attention

1. **Eq. 3 comment sign error (C5)** — documentation-level, but
   anyone reimplementing from the comment gets NaN for large
   single-asset deposits.
2. **Voters-only fee denominator (C10)** — fee governance
   weight is relative to participating voters, not supply;
   combined with 8 slots and replacement rules, small
   participating minorities can move the fee to either bound.
3. **Discount truncation to zero (C13)** — pools voting a fee
   under 10 units (0.01%) give the auction slot a literal
   zero fee, a 100% discount rather than the nominal 90%.
4. **Free creator slot + sole vote (C12)** and **tailing-slot
   no-refund takeover (C15)** are deliberate-looking but
   economically material edges.
5. **fixAMMv1_3 helper-output rounding directions are
   pool-favouring as intended**: tokens out down, deposit
   required up, tokens in up, withdraw out down, initial
   issuance down (`AMMHelpers.cpp` L25-L164), with further
   downward adjustment and correction paths later in the
   file. This describes intended helper directions, not a
   demonstrated end-to-end guarantee; pre-fix paths use the
   default Number rounding (nearest-even) in these helpers.
   Modelled as predicates, not bit-exact STAmount values.

## Model vs measurement

Measured from pinned source: all constants, tx/ledger/feature/
flag/result-code tables, anchors (extractor, asserted values,
CI empty-diff regeneration). Modelled: formula arithmetic at
50-digit Decimal precision and the predicate transcriptions.
Not modelled: C++ `Number` rounding, STAmount quantization,
trustline/reserve/freeze checks, clawback amount computation,
path-engine offer generation (AMMLiquidity/AMMOffer), and
ledger application. Citation-only claims are labelled in
`claim-evidence-index.md`.

## Open questions

- Whether the Eq. 3 comment sign error exists upstream or is
  local to this tree cannot be determined from the pinned
  source alone.
- `fixAMMClawbackRounding` is `DefaultNo` while every other
  AMM fix is `DefaultYes`; the pinned tree does not state why.
- Auction-slot economics at zero fee (C14) appear degenerate
  but harmless because the discounted fee is also zero.
