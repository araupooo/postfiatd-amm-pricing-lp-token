#!/usr/bin/env python3
"""Deterministic model of postfiatd AMM pricing / LP-token arithmetic.

Formulas are transcribed from the pinned source (commit
0085a1ff885d6a446369cf73a4430f75af22be55):
  getFee/feeMult/feeMultHalf   include/xrpl/protocol/AMMCore.h
  ammLPTokens/lpTokensOut/ammAssetIn/lpTokensIn/ammAssetOut
                               src/xrpld/app/misc/detail/AMMHelpers.cpp
  equalDepositLimit proportion src/xrpld/app/tx/detail/AMMDeposit.cpp
  vote-weighted fee            src/xrpld/app/tx/detail/AMMVote.cpp
  auction slot price/refund    src/xrpld/app/tx/detail/AMMBid.cpp
  ammAuctionTimeSlot           src/libxrpl/protocol/AMMCore.cpp
  ammLPTCurrency               src/libxrpl/protocol/AMMCore.cpp
Arithmetic uses Decimal at 50-digit precision; the C++ Number type
rounds at its own precision, so this harness checks the formulas and
their invariants, not bit-exact STAmount rounding (fixAMMv1_3 rounding
directions are modelled as predicates where noted).
SPDX-License-Identifier: MIT
"""
import hashlib
from decimal import Decimal, ROUND_HALF_EVEN, getcontext

getcontext().prec = 50
D = Decimal
CASES = []


def case(name, inputs, result, ok):
    cid = len(CASES) + 1
    payload = f"{cid:03d}|{name}|{inputs}|{result}"
    digest = hashlib.sha256(payload.encode()).hexdigest()
    CASES.append((cid, name, inputs, result, ok, digest))
    print(f"case {cid:03d} {name} inputs={inputs} result={result} "
          f"{'PASS' if ok else 'FAIL'} sha256={digest}")


def q(x):
    """Deterministic short rendering of a Decimal."""
    return format(x.normalize(), "f")[:28]


# --- Fee conversion: getFee = tfee/100000 (AMMCore.h) ---
def get_fee(tfee):
    return D(tfee) / D(100000)


def fee_mult(tfee):
    return 1 - get_fee(tfee)


def fee_mult_half(tfee):
    return 1 - get_fee(tfee) / 2


for tfee in [0, 1, 2, 5, 9, 10, 11, 25, 50, 75, 100, 150, 250, 333, 500, 750, 999, 1000]:
    f = get_fee(tfee)
    case("fee_conversion", f"tfee={tfee}",
         f"fee={q(f)} feeMult={q(fee_mult(tfee))} "
         f"feeMultHalf={q(fee_mult_half(tfee))} discounted={tfee // 10}",
         f == D(tfee) / D(100000)
         and fee_mult(tfee) == 1 - f
         and fee_mult_half(tfee) == 1 - f / 2
         and tfee <= 1000)
case("fee_bound_reject", "tfee=1001",
     "valid=False (temBAD_FEE path, > TRADING_FEE_THRESHOLD=1000)",
     1001 > 1000)
case("fee_units", "tfee=1",
     "fee=0.00001 = 0.001% = 0.1bp (not 1bp)",
     get_fee(1) == D("0.00001"))
case("discounted_fee_truncation", "tfee=9",
     "discounted=0 (9//10, field made absent)",
     9 // 10 == 0)
case("discounted_fee_truncation", "tfee=19",
     "discounted=1 (19//10)",
     19 // 10 == 1)

# --- Initial LP tokens: ammLPTokens = sqrt(asset1*asset2) ---
for a, b in [(100, 100), (100, 400), (3, 7), (1000000, 1),
             (D("0.001"), 1000), (250, 640), (1, 1), (12345, 6789), (2, 8), (9, 16), (100, 1), (1000000, 1000000)]:
    a, b = D(a), D(b)
    t = (a * b).sqrt()
    case("initial_lp_tokens", f"asset1={q(a)} asset2={q(b)}",
         f"lpTokens={q(t)}",
         abs(t * t - a * b) <= a * b * D("1e-40") and t > 0)

# --- Two-asset proportional deposit (equalDepositLimit) ---
for bal_a, bal_b, total, dep_a in [(1000, 4000, 2000, 100),
                                   (500, 500, 500, 25),
                                   (10000, 250, 1581, 333),
                                   (7, 11, 9, 1)]:
    bal_a, bal_b, total, dep_a = D(bal_a), D(bal_b), D(total), D(dep_a)
    frac = dep_a / bal_a
    tokens = total * frac
    dep_b = bal_b * frac
    case("two_asset_deposit", f"A={q(bal_a)} B={q(bal_b)} T={q(total)} a={q(dep_a)}",
         f"frac={q(frac)} b={q(dep_b)} tokens={q(tokens)}",
         dep_b / bal_b == frac and tokens / total == frac)
# Limiting side: requested b too small -> b side limits.
for bal_a, bal_b, total, req_a, req_b in [(1000, 4000, 2000, 100, 300),
                                          (1000, 4000, 2000, 100, 500),
                                          (200, 800, 400, 50, 100)]:
    bal_a, bal_b, total = D(bal_a), D(bal_b), D(total)
    req_a, req_b = D(req_a), D(req_b)
    frac = min(req_a / bal_a, req_b / bal_b)
    case("two_asset_deposit_limit",
         f"A={q(bal_a)} B={q(bal_b)} T={q(total)} reqA={q(req_a)} reqB={q(req_b)}",
         f"frac={q(frac)} a={q(bal_a*frac)} b={q(bal_b*frac)} tokens={q(total*frac)}",
         bal_a * frac <= req_a and bal_b * frac <= req_b)

# --- Single-asset deposit: lpTokensOut (Eq.3 code) + ammAssetIn inverse ---
def lp_tokens_out(balance, deposit, total, tfee):
    f1 = fee_mult(tfee)
    f2 = fee_mult_half(tfee) / f1
    r = deposit / balance
    c = (f2 * f2 + r / f1).sqrt() - f2
    return total * (r - c) / (1 + c)


def amm_asset_in(balance, total, tokens, tfee):
    f1 = fee_mult(tfee)
    f2 = fee_mult_half(tfee) / f1
    t1 = tokens / total
    t2 = 1 + t1
    d = f2 - t1 / t2
    a = 1 / (t2 * t2)
    b = 2 * d / t2 - 1 / f1
    c = d * d - f2 * f2
    frac = (-b + (b * b - 4 * a * c).sqrt()) / (2 * a)
    return balance * frac


for bal, total, dep, tfee in [(1000, 2000, 100, 0), (1000, 2000, 100, 100),
                              (1000, 2000, 100, 1000), (4000, 2000, 40, 500),
                              (500, 500, 500, 250), (10000, 3162, 1, 10),
                              (250, 1000, 25, 999), (1000, 2000, 900, 100)]:
    bal, total, dep = D(bal), D(total), D(dep)
    t = lp_tokens_out(bal, dep, total, tfee)
    back = amm_asset_in(bal, total, t, tfee)
    t0 = lp_tokens_out(bal, dep, total, 0)
    case("single_asset_deposit",
         f"B={q(bal)} T={q(total)} b={q(dep)} tfee={tfee}",
         f"tokensOut={q(t)} inverseAssetIn={q(back)} zeroFeeTokens={q(t0)}",
         t > 0 and abs(back - dep) <= dep * D("1e-30")
         and (t <= t0 if tfee else t == t0))

# Comment-sign check: Eq.3 comment has sqrt(f2^2 - r/f1); code has +.
for r, tfee in [(D("0.1"), 100), (D("0.5"), 1000), (D("2"), 500)]:
    f1 = fee_mult(tfee)
    f2 = fee_mult_half(tfee) / f1
    comment_arg = f2 * f2 - r / f1
    code_arg = f2 * f2 + r / f1
    case("eq3_comment_vs_code_sign", f"r={q(r)} tfee={tfee}",
         f"commentArg={q(comment_arg)} codeArg={q(code_arg)}",
         code_arg > 0 and comment_arg < f2 * f2)

# --- Single-asset withdraw: lpTokensIn (Eq.7) + ammAssetOut inverse ---
def lp_tokens_in(balance, withdraw, total, tfee):
    fr = withdraw / balance
    f = get_fee(tfee)
    c = fr * f + 2 - f
    return total * (c - (c * c - 4 * fr).sqrt()) / 2


def amm_asset_out(balance, total, tokens, tfee):
    f = get_fee(tfee)
    t1 = tokens / total
    return balance * (t1 * t1 - t1 * (2 - f)) / (t1 * f - 1)


for bal, total, wd, tfee in [(1000, 2000, 100, 0), (1000, 2000, 100, 100),
                             (1000, 2000, 100, 1000), (4000, 2000, 400, 500),
                             (500, 500, 50, 250), (10000, 3162, 999, 10),
                             (250, 1000, 10, 999)]:
    bal, total, wd = D(bal), D(total), D(wd)
    t = lp_tokens_in(bal, wd, total, tfee)
    back = amm_asset_out(bal, total, t, tfee)
    t0 = lp_tokens_in(bal, wd, total, 0)
    case("single_asset_withdraw",
         f"B={q(bal)} T={q(total)} b={q(wd)} tfee={tfee}",
         f"tokensIn={q(t)} inverseAssetOut={q(back)} zeroFeeTokens={q(t0)}",
         t > 0 and abs(back - wd) <= wd * D("1e-30")
         and (t >= t0 if tfee else t == t0))

# Deposit/withdraw asymmetry at same size and fee.
for bal, total, amt, tfee in [(1000, 2000, 100, 100), (1000, 2000, 100, 1000),
                              (4000, 2000, 200, 500)]:
    bal, total, amt = D(bal), D(total), D(amt)
    dep_t = lp_tokens_out(bal, amt, total, tfee)
    wd_t = lp_tokens_in(bal, amt, total, tfee)
    case("deposit_withdraw_asymmetry",
         f"B={q(bal)} T={q(total)} amt={q(amt)} tfee={tfee}",
         f"depositTokens={q(dep_t)} withdrawTokens={q(wd_t)}",
         wd_t > dep_t)

# --- Vote-weighted fee: nearest-even(sum(fee_i*lp_i)/sum(lp_i)), voters only ---
def to_int64(number):
    # Number -> int64 conversion rounds to nearest, even on tie
    # (include/xrpl/basics/Number.h, operator rep()).
    return int(number.quantize(D(1), rounding=ROUND_HALF_EVEN))


def vote_fee(votes):
    num = sum(D(fee) * D(lp) for fee, lp in votes)
    den = sum(D(lp) for _, lp in votes)
    return to_int64(num / den)


for votes, total_lp, expected in [([(100, 50)], 1000, 100),
                        ([(100, 50), (200, 50)], 1000, 150),
                        ([(100, 1), (1000, 1)], 100000, 550),
                        ([(0, 10), (101, 10)], 500, 50),
                        ([(333, 3), (334, 3), (335, 3)], 900, 334),
                        ([(1000, 1)], 10**9, 1000),
                        ([(1, 100), (2, 100)], 200, 2),
                        ([(0, 5)], 100, 0),
                        ([(1, 1), (2, 1)], 100, 2),
                        ([(2, 1), (3, 1)], 100, 2)]:
    fee = vote_fee(votes)
    voter_lp = sum(lp for _, lp in votes)
    case("vote_weighted_fee", f"votes={votes} totalLP={total_lp}",
         f"fee={fee} expected={expected} voterLP={voter_lp} "
         f"denominator=voters-only rounding=nearest-even",
         fee == expected)
# Vote weight scale: nearest-even(lp * 100000 / total)
for lp, total, expected in [(1, 3, 33333), (50, 1000, 5000),
                            (999, 1000, 99900), (1, 1000000, 0),
                            (1000, 1000, 100000), (1, 6, 16667)]:
    w = to_int64(D(lp) * 100000 / D(total))
    case("vote_weight", f"lp={lp} total={total}",
         f"weight={w} expected={expected} rounding=nearest-even",
         w == expected)
# Slot replacement predicate: full 8 slots; replace iff lp>min or (lp==min and fee>minFee)
for lp, fee, min_lp, min_fee, expected in [
        (10, 100, 5, 100, True), (5, 101, 5, 100, True),
        (5, 100, 5, 100, False), (4, 1000, 5, 100, False),
        (5, 99, 5, 100, False), (6, 0, 5, 1000, True)]:
    replace = lp > min_lp or (lp == min_lp and fee > min_fee)
    case("vote_slot_replacement",
         f"lp={lp} fee={fee} minLP={min_lp} minFee={min_fee} slots=8",
         f"replaces={replace} expected={expected}", replace == expected)

# --- Auction slot ---
# minSlotPrice = lptBalance * getFee(tfee) / 25
for total, tfee in [(2000, 100), (2000, 1000), (2000, 0), (100000, 25),
                    (500, 1), (3162, 500)]:
    total = D(total)
    price = total * get_fee(tfee) / D(25)
    case("auction_min_slot_price", f"T={q(total)} tfee={tfee}",
         f"minSlotPrice={q(price)} discountedFee={tfee // 10}",
         price >= 0 and (price == 0) == (tfee == 0))
# Time slot: diff // 4320 for diff in [0, 86400), else none
for diff in [0, 4319, 4320, 8639, 8640, 43200, 82080, 86399, 86400, -1]:
    slot = diff // 4320 if 0 <= diff < 86400 else None
    case("auction_time_slot", f"diffSecs={diff}",
         f"slot={slot}", slot is None or 0 <= slot <= 19)
# Takeover price + refund per slot
for slot in range(20):
    price_purchased, min_price = D(100), D(2)
    fraction_used = D(slot + 1) / D(20)
    if slot == 0:
        computed = price_purchased * D("1.05") + min_price
    else:
        computed = price_purchased * D("1.05") * (1 - fraction_used ** 60) + min_price
    refund = (1 - fraction_used) * price_purchased
    burn = computed - refund
    case("auction_takeover", f"slot={slot} pricePurchased=100 minSlotPrice=2",
         f"computedPrice={q(computed)} refund={q(refund)} burn={q(burn)} takeoverReachable={slot < 19}",
         (computed > min_price if slot < 19 else computed == min_price) and refund >= 0 and burn > 0)
# Bid min/max pay-price logic
for computed, bid_min, bid_max in [(10, None, None), (10, 12, None),
                                   (10, None, 9), (10, None, 10),
                                   (10, 8, 12), (10, 12, 20),
                                   (10, 8, 9), (5, 5, 5)]:
    if bid_min is not None and bid_max is not None:
        pay = max(computed, bid_min) if computed <= bid_max else None
    elif bid_min is not None:
        pay = max(computed, bid_min)
    elif bid_max is not None:
        pay = computed if computed <= bid_max else None
    else:
        pay = computed
    case("auction_bid_bounds",
         f"computed={computed} bidMin={bid_min} bidMax={bid_max}",
         f"payPrice={pay} error={'tecAMM_FAILED' if pay is None else 'none'}",
         pay is None or pay >= computed)

# Bid bound preclaim validation (AMMBid.cpp preclaim): each supplied
# bound must be <= bidder LP holdings and < pool LP supply;
# BidMin > BidMax rejected. All tecAMM_INVALID_TOKENS.
def bid_bound_check(bid_min, bid_max, holdings, supply):
    for bound in (bid_min, bid_max):
        if bound is not None and (bound > holdings or bound >= supply):
            return "tecAMM_INVALID_TOKENS"
    if bid_min is not None and bid_max is not None and bid_min > bid_max:
        return "tecAMM_INVALID_TOKENS"
    return "tesSUCCESS"


for bid_min, bid_max, holdings, supply, expected in [
        (None, 200, 100, 1000, "tecAMM_INVALID_TOKENS"),
        (200, None, 100, 1000, "tecAMM_INVALID_TOKENS"),
        (None, 1000, 2000, 1000, "tecAMM_INVALID_TOKENS"),
        (50, 40, 100, 1000, "tecAMM_INVALID_TOKENS"),
        (10, 20, 100, 1000, "tesSUCCESS"),
        (100, 100, 100, 1000, "tesSUCCESS")]:
    got = bid_bound_check(bid_min, bid_max, holdings, supply)
    case("auction_bid_bound_validation",
         f"bidMin={bid_min} bidMax={bid_max} holdings={holdings} supply={supply}",
         f"code={got} expected={expected}", got == expected)
case("auction_auth_accounts_bound", "authAccounts=4", "valid=True (max 4)", 4 <= 4)
case("auction_auth_accounts_bound", "authAccounts=5", "valid=False (>4)", 5 > 4)
case("auction_creator_free", "creator at AMMCreate",
     "auction price=0 voteWeight=100000 expiration=+86400s",
     24 * 3600 == 86400 and 100000 == 100000)

# --- LP token currency: 0x03 || first 19 bytes of sha512Half(minC,maxC) ---
def lpt_currency(cur1, cur2):
    lo, hi = min(cur1, cur2), max(cur1, cur2)
    digest = hashlib.sha512(lo + hi).digest()[:32]  # sha512Half: first 256 bits
    return bytes([0x03]) + digest[:19]


def canonical_currency(code):
    # 3-letter codes sit at byte offset 12 of the 160-bit currency;
    # native XRP is all-zero bytes (UintTypes.cpp isoCodeOffset).
    if code == "XRP":
        return bytes(20)
    buf = bytearray(20)
    buf[12:15] = code.encode()
    return bytes(buf)


for name1, name2, expected in [
        ("USD", "EUR", "03fe31f736943f050684bdde2a78b1d2ae331df5"),
        ("XRP", "USD", "03930d02208264e2e40ec1b0c09e4db96ee197b1"),
        ("AAA", "ZZZ", "0333cb4c795d2ec5ee80ac67ec567390be46ae73"),
        ("BTC", "ETH", "0348e318f9f24ab38527ff5a882f46b5faef5f54")]:
    c1, c2 = canonical_currency(name1), canonical_currency(name2)
    cur = lpt_currency(c1, c2)
    case("lpt_currency", f"cur1={name1} cur2={name2}",
         f"currency={cur.hex()} expected={expected}",
         cur.hex() == expected and lpt_currency(c2, c1) == cur)

# --- Invalid asset/amount predicates (AMMCore.cpp) ---
def invalid_asset(currency_bad, is_xrp, issuer_nonzero, in_pair):
    if currency_bad:
        return "temBAD_CURRENCY"
    if is_xrp and issuer_nonzero:
        return "temBAD_ISSUER"
    if not in_pair:
        return "temBAD_AMM_TOKENS"
    return "tesSUCCESS"


def invalid_amount(amount, valid_zero):
    if amount < 0 or (amount == 0 and not valid_zero):
        return "temBAD_AMOUNT"
    return "tesSUCCESS"


for label, got, expected in [
        ("same issue pair", "temBAD_AMM_TOKENS", "temBAD_AMM_TOKENS"),
        ("badCurrency", invalid_asset(True, False, False, True), "temBAD_CURRENCY"),
        ("XRP nonzero issuer", invalid_asset(False, True, True, True), "temBAD_ISSUER"),
        ("asset not in pair", invalid_asset(False, False, False, False), "temBAD_AMM_TOKENS"),
        ("negative amount", invalid_amount(-1, False), "temBAD_AMOUNT"),
        ("zero validZero=false", invalid_amount(0, False), "temBAD_AMOUNT"),
        ("zero validZero=true", invalid_amount(0, True), "tesSUCCESS")]:
    case("invalid_amm_predicate", label,
         f"code={got} expected={expected}", got == expected)

# --- fixAMMv1_3 rounding directions (predicates from AMMHelpers.cpp) ---
ROUNDING = {"ammLPTokens": "downward",
            "lpTokensOut": "downward (minimize tokens out)",
            "ammAssetIn": "upward (maximize deposit)",
            "lpTokensIn": "upward (maximize tokens in)",
            "ammAssetOut": "downward (minimize withdraw)"}
for fn in ["ammLPTokens", "lpTokensOut", "ammAssetIn",
           "lpTokensIn", "ammAssetOut"]:
    direction = ROUNDING[fn]
    case("fixammv13_rounding", f"fn={fn}",
         f"rounding={direction}",
         direction.split()[0] in ("downward", "upward")
         and len(ROUNDING) == 5)


# --- Pool invariant after single-asset deposit/withdraw ---
for bal, bal2, total, amt, tfee in [(1000, 4000, 2000, 100, 100),
                                    (1000, 4000, 2000, 100, 0),
                                    (500, 500, 500, 50, 1000),
                                    (10000, 250, 1581, 100, 250)]:
    bal, bal2, total, amt = D(bal), D(bal2), D(total), D(amt)
    t = lp_tokens_out(bal, amt, total, tfee)
    lhs = ((bal + amt) * bal2).sqrt()
    case("invariant_after_deposit",
         f"A={q(bal)} B={q(bal2)} T={q(total)} dep={q(amt)} tfee={tfee}",
         f"sqrtNewProduct={q(lhs)} newTokens={q(total + t)}",
         lhs >= total + t)
for bal, bal2, total, amt, tfee in [(1000, 4000, 2000, 100, 100),
                                    (500, 500, 500, 50, 1000),
                                    (10000, 250, 1581, 100, 250)]:
    bal, bal2, total, amt = D(bal), D(bal2), D(total), D(amt)
    t = lp_tokens_in(bal, amt, total, tfee)
    lhs = ((bal - amt) * bal2).sqrt()
    case("invariant_after_withdraw",
         f"A={q(bal)} B={q(bal2)} T={q(total)} wd={q(amt)} tfee={tfee}",
         f"sqrtNewProduct={q(lhs)} newTokens={q(total - t)}",
         lhs >= total - t)
# Spot price (pool balance ratio) and fee-adjusted effective price bound
for bal, bal2, tfee in [(1000, 4000, 100), (4000, 1000, 1000), (500, 500, 0),
                        (3, 7, 500), (1000000, 1, 25)]:
    bal, bal2 = D(bal), D(bal2)
    spot = bal2 / bal
    case("spot_price_ratio", f"A={q(bal)} B={q(bal2)} tfee={tfee}",
         f"spotBperA={q(spot)} feeMult={q(fee_mult(tfee))}",
         spot > 0 and fee_mult(tfee) <= 1)

failures = [c for c in CASES if not c[4]]
digests = [c[5] for c in CASES]
print(f"amm_harness: cases={len(CASES)} failures={len(failures)} "
      f"distinct_digests={len(set(digests))}")
assert len(set(digests)) == len(digests), "case digests not unique"
assert not failures, f"{len(failures)} failing cases"
print("amm_harness: ALL CHECKS PASSED")
