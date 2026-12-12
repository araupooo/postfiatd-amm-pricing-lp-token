# Postfiatd AMM Pricing and LP-Token Pack

[![CI](https://github.com/araupooo/postfiatd-amm-pricing-lp-token/actions/workflows/ci.yml/badge.svg)](https://github.com/araupooo/postfiatd-amm-pricing-lp-token/actions/workflows/ci.yml)

Source-referenced assessment of postfiatd automated market maker
(AMM) pricing, LP-token issuance/redemption, trading-fee voting,
and the auction slot, pinned to postfiatd commit
`0085a1ff885d6a446369cf73a4430f75af22be55`, with a
script-extracted inventory and a deterministic model of the
extracted formulas.

**Measured totals.** 25 pinned input files, 46 source anchors,
7 AMM transaction types (codes 31, 35-40), 10 `ltAMM` ledger-entry
fields, 7 AMM feature/fix rows, 8 deposit/withdraw tx flags,
8 AMM result codes. Harness: 165 deterministic cases, 0 failures,
covering fee conversion, initial LP issuance, two-asset and
single-asset deposit/withdraw (with inverse round-trips),
deposit/withdraw asymmetry, vote-weighted fees, auction-slot
pricing/refunds, LP-token currency derivation, and rounding
directions. Every case prints a full SHA-256 over
case-id + case-name + inputs + result; all 165 digests are
distinct, asserted in the harness.

**Headline.** The Equation 3 comment in `AMMHelpers.cpp` states
`sqrt(f2**2 - b/(B*f1))` while the code computes
`root2(f2*f2 + r/f1) - f2` — the comment's sign is wrong and its
radicand goes negative for large deposits. The trading fee is
voter-weighted over voting LPs only (a sole tiny voter sets the
fee), rounded nearest-even, and the discounted auction fee is
integer division by 10, so any fee below 10 units discounts to
zero. The pool creator receives the auction slot free (price 0)
and the sole initial vote slot. See `amm-report.md`.

## Contents

- `amm-report.md` — assessment, claims C1-C18, findings,
  model vs measurement, open questions.
- `amm-inventory.md` — generated inventory (constants, tx types,
  ledger entry, features, flags, result codes, RPC, anchors).
- `claim-evidence-index.md` — every claim mapped to a runnable
  check or pinned source permalink.
- `PERMALINKS.md` — pinned source permalinks and pack-file links.
- `fresh-clone-repro.md` — clean-checkout reproduction.
- `scripts/extract_inventory.py` — inventory extractor (stdlib only).
- `scripts/amm_harness.py` — AMM pricing/LP-token model + cases.
- `scripts/run_all.sh` — suite driver with digest verification and
  tamper negative tests.
- `scripts/outputs/` — unedited logs, `inventories.json`, `SHA256SUMS`.
- `.github/workflows/ci.yml` — assess + pages jobs.

## Reproduce

```sh
cd scripts
sh run_all.sh --verify-digests
```

Expected: exit 0, final line `run_all: ALL HARNESSES PASSED`.
Committed deterministic outputs are verified against `SHA256SUMS`
before any regeneration; the pinned postfiatd commit is cloned
shallow by SHA (or taken from `$POSTFIATD_SOURCE`), the inventory
is regenerated from the pinned git objects and must diff empty
against the committed file, and tampered outputs are proven to
fail verification.

## Boundary

The harness models formulas extracted from the pinned source with
50-digit Decimal arithmetic; it does not reproduce C++ `Number`
rounding bit-for-bit or STAmount quantization. `fixAMMv1_3`
rounding directions are modelled as predicates. Claims that rest
on source reading alone are labelled citation-only in
`claim-evidence-index.md`.
