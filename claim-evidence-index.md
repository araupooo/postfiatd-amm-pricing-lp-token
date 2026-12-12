# Claim-Evidence Index

Pinned postfiatd commit `0085a1ff885d6a446369cf73a4430f75af22be55`. Harness cases are in
`scripts/outputs/amm_harness.log` (165 cases, 0 failures,
165 distinct digests). Inventory rows are in `amm-inventory.md`
and `scripts/outputs/inventories.json`.

| Claim | Statement | Harness evidence | Pinned source |
|---|---|---|---|
| C1 | Fee units 0..1000 = 0%..1%, 1 unit = 0.1bp | fee_conversion, fee_units, fee_bound_reject | [include/xrpl/protocol/AMMCore.h#L31](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/include/xrpl/protocol/AMMCore.h#L31) |
| C2 | Initial LP = sqrt(asset1*asset2), invariant | initial_lp_tokens, fixammv13_rounding | [src/xrpld/app/misc/detail/AMMHelpers.cpp#L25](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMHelpers.cpp#L25) |
| C3 | Two-asset proportional, limiting side | two_asset_deposit, two_asset_deposit_limit | [src/xrpld/app/tx/detail/AMMDeposit.cpp#L721](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/tx/detail/AMMDeposit.cpp#L721) |
| C4 | Single-asset deposit Eq.3 code formula | single_asset_deposit | [src/xrpld/app/misc/detail/AMMHelpers.cpp#L45](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMHelpers.cpp#L45) |
| C5 | Eq.3 comment sign error | eq3_comment_vs_code_sign | [src/xrpld/app/misc/detail/AMMHelpers.cpp#L39](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMHelpers.cpp#L39) |
| C6 | ammAssetIn inverse round-trip | single_asset_deposit | [src/xrpld/app/misc/detail/AMMHelpers.cpp#L80](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMHelpers.cpp#L80) |
| C7 | Single-asset withdraw Eq.7/8 | single_asset_withdraw | [src/xrpld/app/misc/detail/AMMHelpers.cpp#L112](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMHelpers.cpp#L112) |
| C8 | Deposit/withdraw asymmetry | deposit_withdraw_asymmetry | [src/xrpld/app/misc/detail/AMMHelpers.cpp#L45](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMHelpers.cpp#L45) |
| C9 | Invariant after deposit/withdraw | invariant_after_deposit, invariant_after_withdraw | [src/xrpld/app/misc/detail/AMMHelpers.cpp#L30](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMHelpers.cpp#L30) |
| C10 | Vote fee voters-only denominator, nearest-even rounding | vote_weighted_fee | [src/xrpld/app/tx/detail/AMMVote.cpp#L203](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/tx/detail/AMMVote.cpp#L203) |
| C11 | 8 vote slots, replacement rule, weight scale | vote_weight, vote_slot_replacement | [src/xrpld/app/tx/detail/AMMVote.cpp#L173](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/tx/detail/AMMVote.cpp#L173) |
| C12 | Creator free auction slot + sole vote (citation-only predicate) | auction_creator_free | [src/xrpld/app/misc/detail/AMMUtils.cpp#L340](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMUtils.cpp#L340) |
| C13 | Discounted fee integer division, <10 -> 0 | fee_conversion, discounted_fee_truncation | [src/xrpld/app/misc/detail/AMMUtils.cpp#L179](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/misc/detail/AMMUtils.cpp#L179) |
| C14 | Auction min price = T*fee/25, zero at zero fee | auction_min_slot_price | [src/xrpld/app/tx/detail/AMMBid.cpp#L209](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/tx/detail/AMMBid.cpp#L209) |
| C15 | Takeover price decay, linear refund, tailing slot | auction_time_slot, auction_takeover | [src/xrpld/app/tx/detail/AMMBid.cpp#L327](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/tx/detail/AMMBid.cpp#L327) |
| C16 | Bid min/max bounds, max 4 auth accounts | auction_bid_bounds, auction_bid_bound_validation, auction_auth_accounts_bound | [src/xrpld/app/tx/detail/AMMBid.cpp#L70](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/xrpld/app/tx/detail/AMMBid.cpp#L70) |
| C17 | LP currency 0x03 || sha512Half(min,max)[:19] | lpt_currency | [src/libxrpl/protocol/AMMCore.cpp#L43](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/libxrpl/protocol/AMMCore.cpp#L43) |
| C18 | Validation predicates (citation-only transcription) | invalid_amm_predicate | [src/libxrpl/protocol/AMMCore.cpp#L66](https://github.com/postfiatorg/postfiatd/blob/0085a1ff885d6a446369cf73a4430f75af22be55/src/libxrpl/protocol/AMMCore.cpp#L66) |

Surface claims (7 tx types, ltAMM 10 fields, 7 feature rows,
8 flags, 8 result codes, amm_info RPC) are extractor-asserted
and pinned by the CI empty-diff regeneration of
`amm-inventory.md`; see its tables. Claims C12 and C18 rest on
source reading transcribed as predicates and are labelled
citation-only in `amm-report.md`.
