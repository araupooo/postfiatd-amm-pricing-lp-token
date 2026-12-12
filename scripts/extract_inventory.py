#!/usr/bin/env python3
"""Extract AMM pricing / LP-token inventory from pinned postfiatd.

Reads only the pinned input files (extracted from git objects by
run_all.sh, or a clean checkout at the pinned commit) and emits
amm-inventory.md + scripts/outputs/inventories.json. Core constants
are asserted against the values measured at the pinned commit;
anchors are extracted and pinned by the committed-output diff in
run_all.sh, so source drift fails loudly.
SPDX-License-Identifier: MIT
"""
import argparse
import json
import re
import sys
from pathlib import Path

PIN = "0085a1ff885d6a446369cf73a4430f75af22be55"
INPUT_FILES = [
    "include/xrpl/protocol/AMMCore.h",
    "src/libxrpl/protocol/AMMCore.cpp",
    "src/xrpld/app/misc/AMMUtils.h",
    "src/xrpld/app/misc/AMMHelpers.h",
    "src/xrpld/app/misc/detail/AMMUtils.cpp",
    "src/xrpld/app/misc/detail/AMMHelpers.cpp",
    "src/xrpld/app/tx/detail/AMMCreate.cpp",
    "src/xrpld/app/tx/detail/AMMDeposit.cpp",
    "src/xrpld/app/tx/detail/AMMWithdraw.cpp",
    "src/xrpld/app/tx/detail/AMMVote.cpp",
    "src/xrpld/app/tx/detail/AMMBid.cpp",
    "src/xrpld/app/tx/detail/AMMDelete.cpp",
    "src/xrpld/app/tx/detail/AMMClawback.cpp",
    "src/xrpld/rpc/handlers/AMMInfo.cpp",
    "src/xrpld/rpc/detail/Handler.cpp",
    "include/xrpl/protocol/detail/transactions.macro",
    "include/xrpl/protocol/detail/ledger_entries.macro",
    "include/xrpl/protocol/detail/features.macro",
    "include/xrpl/protocol/TxFlags.h",
    "include/xrpl/protocol/TER.h",
    "src/libxrpl/protocol/TER.cpp",
    "src/test/app/AMMCalc_test.cpp",
    "include/xrpl/protocol/digest.h",
    "include/xrpl/basics/Number.h",
    "src/libxrpl/protocol/UintTypes.cpp",
]

ANCHORS = [
    ("TRADING_FEE_THRESHOLD", "include/xrpl/protocol/AMMCore.h", r"TRADING_FEE_THRESHOLD = 1000"),
    ("TOTAL_TIME_SLOT_SECS", "include/xrpl/protocol/AMMCore.h", r"TOTAL_TIME_SLOT_SECS = 24 \* 3600"),
    ("AUCTION_SLOT_TIME_INTERVALS", "include/xrpl/protocol/AMMCore.h", r"AUCTION_SLOT_TIME_INTERVALS = 20"),
    ("AUCTION_SLOT_MAX_AUTH_ACCOUNTS", "include/xrpl/protocol/AMMCore.h", r"AUCTION_SLOT_MAX_AUTH_ACCOUNTS = 4"),
    ("AUCTION_SLOT_FEE_SCALE_FACTOR", "include/xrpl/protocol/AMMCore.h", r"AUCTION_SLOT_FEE_SCALE_FACTOR = 100000"),
    ("AUCTION_SLOT_DISCOUNTED_FEE_FRACTION", "include/xrpl/protocol/AMMCore.h", r"AUCTION_SLOT_DISCOUNTED_FEE_FRACTION = 10"),
    ("AUCTION_SLOT_MIN_FEE_FRACTION", "include/xrpl/protocol/AMMCore.h", r"AUCTION_SLOT_MIN_FEE_FRACTION = 25"),
    ("VOTE_MAX_SLOTS", "include/xrpl/protocol/AMMCore.h", r"VOTE_MAX_SLOTS = 8"),
    ("VOTE_WEIGHT_SCALE_FACTOR", "include/xrpl/protocol/AMMCore.h", r"VOTE_WEIGHT_SCALE_FACTOR = 100000"),
    ("getFee impl", "include/xrpl/protocol/AMMCore.h", r"Number\{tfee\} / AUCTION_SLOT_FEE_SCALE_FACTOR"),
    ("feeMult impl", "include/xrpl/protocol/AMMCore.h", r"return 1 - getFee\(tfee\);"),
    ("feeMultHalf impl", "include/xrpl/protocol/AMMCore.h", r"return 1 - getFee\(tfee\) / 2;"),
    ("ammLPTCurrency impl", "src/libxrpl/protocol/AMMCore.cpp", r"^ammLPTCurrency\(Currency"),
    ("LPT currency code 0x03", "src/libxrpl/protocol/AMMCore.cpp", r"AMMCurrencyCode = 0x03"),
    ("invalidAMMAsset impl", "src/libxrpl/protocol/AMMCore.cpp", r"^invalidAMMAsset\("),
    ("ammAuctionTimeSlot impl", "src/libxrpl/protocol/AMMCore.cpp", r"^ammAuctionTimeSlot\("),
    ("ammEnabled impl", "src/libxrpl/protocol/AMMCore.cpp", r"rules\.enabled\(featureAMM\) && rules\.enabled\(fixUniversalNumber\)"),
    ("ammLPTokens impl", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"^ammLPTokens\("),
    ("invariant comment", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"AMM invariant: sqrt\(asset1 \* asset2\)"),
    ("lpTokensOut impl", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"^lpTokensOut\("),
    ("lpTokensOut code sign", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"root2\(f2 \* f2 \+ r / f1\) - f2"),
    ("lpTokensOut comment sign", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"sqrt\(f2\*\*2 - b/\(B\*f1\)\)"),
    ("ammAssetIn impl", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"^ammAssetIn\("),
    ("lpTokensIn impl", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"^lpTokensIn\("),
    ("ammAssetOut impl", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"^ammAssetOut\("),
    ("adjustLPTokens impl", "src/xrpld/app/misc/detail/AMMHelpers.cpp", r"^adjustLPTokens\("),
    ("getTradingFee impl", "src/xrpld/app/misc/detail/AMMUtils.cpp", r"^getTradingFee\("),
    ("initializeFeeAuctionVote impl", "src/xrpld/app/misc/detail/AMMUtils.cpp", r"^initializeFeeAuctionVote\("),
    ("creator auction free comment", "src/xrpld/app/misc/detail/AMMUtils.cpp", r"AMM creator gets the auction slot for free"),
    ("deleteAMMAccount impl", "src/xrpld/app/misc/detail/AMMUtils.cpp", r"^deleteAMMAccount\("),
    ("AMMCreate fee bound", "src/xrpld/app/tx/detail/AMMCreate.cpp", r"sfTradingFee\] > TRADING_FEE_THRESHOLD"),
    ("AMMCreate lpTokens", "src/xrpld/app/tx/detail/AMMCreate.cpp", r"ammLPTokens\(amount, amount2, lptIss\)"),
    ("AMMDeposit equalDepositLimit", "src/xrpld/app/tx/detail/AMMDeposit.cpp", r"^AMMDeposit::equalDepositLimit\("),
    ("AMMVote fee bound", "src/xrpld/app/tx/detail/AMMVote.cpp", r"sfTradingFee\] > TRADING_FEE_THRESHOLD"),
    ("AMMVote weighted fee", "src/xrpld/app/tx/detail/AMMVote.cpp", r"static_cast<std::int64_t>\(num / den\)"),
    ("AMMBid auth bound", "src/xrpld/app/tx/detail/AMMBid.cpp", r"authAccounts\.size\(\) > AUCTION_SLOT_MAX_AUTH_ACCOUNTS"),
    ("AMMBid minSlotPrice", "src/xrpld/app/tx/detail/AMMBid.cpp", r"lptAMMBalance \* tradingFee / AUCTION_SLOT_MIN_FEE_FRACTION"),
    ("AMMBid slot0 price", "src/xrpld/app/tx/detail/AMMBid.cpp", r"pricePurchased \* p1_05 \+ minSlotPrice"),
    ("AMMBid decay price", "src/xrpld/app/tx/detail/AMMBid.cpp", r"power\(fractionUsed, 60\)"),
    ("AMMBid refund", "src/xrpld/app/tx/detail/AMMBid.cpp", r"auto const refund = fractionRemaining \* pricePurchased;"),
    ("AMMDelete not-empty", "src/xrpld/app/tx/detail/AMMDelete.cpp", r"return tecAMM_NOT_EMPTY;"),
    ("amm_info RPC handler", "src/xrpld/rpc/detail/Handler.cpp", r'\{"amm_info", byRef\(&doAMMInfo\)'),
    ("sha512Half definition", "include/xrpl/protocol/digest.h", r"first 256 bits of the"),
    ("Number rounding nearest-even", "include/xrpl/basics/Number.h", r"round to nearest, even on tie"),
    ("currency isoCodeOffset", "src/libxrpl/protocol/UintTypes.cpp", r"isoCodeOffset = 12"),
    ("doAMMInfo impl", "src/xrpld/rpc/handlers/AMMInfo.cpp", r"^doAMMInfo\("),
]

EXPECTED_CONSTANTS = {
    "TRADING_FEE_THRESHOLD": 1000,
    "AUCTION_SLOT_TIME_INTERVALS": 20,
    "AUCTION_SLOT_MAX_AUTH_ACCOUNTS": 4,
    "AUCTION_SLOT_FEE_SCALE_FACTOR": 100000,
    "AUCTION_SLOT_DISCOUNTED_FEE_FRACTION": 10,
    "AUCTION_SLOT_MIN_FEE_FRACTION": 25,
    "VOTE_MAX_SLOTS": 8,
    "VOTE_WEIGHT_SCALE_FACTOR": 100000,
}


def fail(msg):
    print(f"extract_inventory: FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    src, out = Path(args.source), Path(args.out)
    texts = {}
    for rel in INPUT_FILES:
        p = src / rel
        if not p.is_file():
            fail(f"missing pinned input {rel}")
        texts[rel] = p.read_text(errors="replace")

    # Constants from AMMCore.h
    core = texts["include/xrpl/protocol/AMMCore.h"]
    constants = {}
    for name in EXPECTED_CONSTANTS:
        m = re.search(rf"{name} = (\d+);", core)
        if not m:
            fail(f"constant {name} not found")
        constants[name] = int(m.group(1))
        if constants[name] != EXPECTED_CONSTANTS[name]:
            fail(f"constant {name}={constants[name]} != expected {EXPECTED_CONSTANTS[name]}")
    m = re.search(r"TOTAL_TIME_SLOT_SECS = 24 \* 3600;", core)
    if not m:
        fail("TOTAL_TIME_SLOT_SECS expression not found")
    constants["TOTAL_TIME_SLOT_SECS"] = 24 * 3600
    constants["AUCTION_SLOT_INTERVAL_DURATION"] = constants["TOTAL_TIME_SLOT_SECS"] // constants["AUCTION_SLOT_TIME_INTERVALS"]
    if constants["AUCTION_SLOT_INTERVAL_DURATION"] != 4320:
        fail("interval duration != 4320")

    # Transaction types from transactions.macro
    txmacro = texts["include/xrpl/protocol/detail/transactions.macro"]
    txs = []
    for m in re.finditer(
        r"TRANSACTION\((ttAMM_\w+), (\d+), (\w+),\s*\n\s*Delegation::\w+,\s*\n\s*(\w+),\s*\n\s*([\w |]+),\s*\n\s*\(\{(.*?)\}\)\)",
        txmacro, re.S):
        fields = re.findall(r"\{(sf\w+),\s+(soe\w+)", m.group(6))
        txs.append({
            "tt": m.group(1), "code": int(m.group(2)), "name": m.group(3),
            "feature": m.group(4), "privileges": m.group(5).strip(),
            "fields": [{"field": f, "requirement": r} for f, r in fields],
            "line": txmacro[:m.start()].count("\n") + 1,
        })
    if [t["name"] for t in txs] != ["AMMClawback", "AMMCreate", "AMMDeposit",
                                     "AMMWithdraw", "AMMVote", "AMMBid", "AMMDelete"]:
        fail(f"unexpected AMM tx set: {[t['name'] for t in txs]}")

    # Ledger entry ltAMM
    lemacro = texts["include/xrpl/protocol/detail/ledger_entries.macro"]
    m = re.search(r"LEDGER_ENTRY\(ltAMM, (0x[0-9a-fA-F]+), AMM, amm, \(\{(.*?)\}\)\)", lemacro, re.S)
    if not m:
        fail("ltAMM ledger entry not found")
    lt_fields = [{"field": f, "requirement": r}
                 for f, r in re.findall(r"\{(sf\w+),\s+(soe\w+)", m.group(2))]
    ledger_entry = {"type": "ltAMM", "code": m.group(1), "fields": lt_fields,
                    "line": lemacro[:m.start()].count("\n") + 1}
    if len(lt_fields) != 10:
        fail(f"ltAMM field count {len(lt_fields)} != 10")

    # Features
    feat = texts["include/xrpl/protocol/detail/features.macro"]
    features = []
    for i, ln in enumerate(feat.splitlines(), 1):
        fm = re.match(r"XRPL_(FEATURE|FIX)\s*\((\w*AMM\w*),\s*Supported::(\w+), VoteBehavior::(\w+)\)", ln)
        if fm:
            features.append({"kind": fm.group(1), "name": fm.group(2),
                             "supported": fm.group(3), "vote": fm.group(4), "line": i})
    if len(features) != 7:
        fail(f"AMM feature rows {len(features)} != 7: {features}")

    # Tx flags
    flags_text = texts["include/xrpl/protocol/TxFlags.h"]
    flags = []
    for i, ln in enumerate(flags_text.splitlines(), 1):
        fm = re.match(r"constexpr std::uint32_t (tf\w+)\s+= (0x[0-9a-fA-F]+);", ln)
        if fm and fm.group(1) in ("tfLPToken", "tfWithdrawAll", "tfOneAssetWithdrawAll",
                                  "tfSingleAsset", "tfTwoAsset", "tfOneAssetLPToken",
                                  "tfLimitLPToken", "tfTwoAssetIfEmpty"):
            flags.append({"flag": fm.group(1), "value": fm.group(2), "line": i})
    expected_flags = {"tfLPToken", "tfWithdrawAll", "tfOneAssetWithdrawAll",
                      "tfSingleAsset", "tfTwoAsset", "tfOneAssetLPToken",
                      "tfLimitLPToken", "tfTwoAssetIfEmpty"}
    if {f["flag"] for f in flags} != expected_flags:
        fail(f"AMM flag set {[f['flag'] for f in flags]} != expected")

    # TER codes
    ter_h = texts["include/xrpl/protocol/TER.h"]
    ter_cpp = texts["src/libxrpl/protocol/TER.cpp"]
    ters = []
    for name in ["temBAD_AMM_TOKENS", "terNO_AMM", "tecAMM_BALANCE", "tecAMM_FAILED",
                 "tecAMM_INVALID_TOKENS", "tecAMM_EMPTY", "tecAMM_NOT_EMPTY", "tecAMM_ACCOUNT"]:
        hm = re.search(rf"^[ \t]*{name}(?: = (\d+))?,", ter_h, re.M)
        cm = re.search(rf'MAKE_ERROR\({name},\s*"([^"]+)"\)', ter_cpp)
        if not hm or not cm:
            fail(f"TER {name} not fully found")
        ters.append({"code_name": name, "numeric": int(hm.group(1)) if hm.group(1) else None,
                     "text": cm.group(1),
                     "header_line": ter_h[:hm.start()].count("\n") + 1})

    # RPC registration (role extracted, not assumed)
    handler = texts["src/xrpld/rpc/detail/Handler.cpp"]
    rm = re.search(r'\{"amm_info", byRef\(&doAMMInfo\), Role::(\w+),', handler)
    if not rm:
        fail("amm_info RPC registration not found")
    rpc_entry = {"method": "amm_info", "role": rm.group(1),
                 "file": "src/xrpld/rpc/detail/Handler.cpp",
                 "line": handler[:rm.start()].count("\n") + 1}
    if rpc_entry["role"] != "USER":
        fail(f"amm_info role {rpc_entry['role']} != USER")

    # Anchors
    anchors = []
    for label, rel, pat in ANCHORS:
        rx = re.compile(pat, re.M)
        mm = rx.search(texts[rel])
        if not mm:
            fail(f"anchor not found: {label} in {rel}")
        anchors.append({"label": label, "file": rel,
                        "line": texts[rel][:mm.start()].count("\n") + 1})

    inv = {
        "pinned_commit": PIN,
        "input_files": INPUT_FILES,
        "constants": constants,
        "transactions": txs,
        "ledger_entry": ledger_entry,
        "features": features,
        "tx_flags": flags,
        "result_codes": ters,
        "rpc": [rpc_entry],
        "anchors": anchors,
    }

    lines = []
    lines.append("# AMM inventory (script-extracted)")
    lines.append("")
    lines.append(f"Pinned postfiatd commit: `{PIN}`. Generated by "
                 "`scripts/extract_inventory.py` from pinned git objects; "
                 "regenerated in CI with empty diff.")
    lines.append("")
    lines.append("## Constants (`include/xrpl/protocol/AMMCore.h`)")
    lines.append("")
    lines.append("| Constant | Value |")
    lines.append("|---|---:|")
    for k in sorted(constants):
        lines.append(f"| {k} | {constants[k]} |")
    lines.append("")
    lines.append("## Transaction types (`transactions.macro`)")
    lines.append("")
    lines.append("| Code | Name | tt | Feature gate | Privileges | Fields | Macro line |")
    lines.append("|---:|---|---|---|---|---|---:|")
    for t in txs:
        flds = ", ".join(f"{f['field']} ({f['requirement']})" for f in t["fields"])
        lines.append(f"| {t['code']} | {t['name']} | {t['tt']} | {t['feature']} | "
                     f"{t['privileges'].replace(chr(124), chr(92)+chr(124))} | {flds} | {t['line']} |")
    lines.append("")
    lines.append("## Ledger entry ltAMM (`ledger_entries.macro`)")
    lines.append("")
    lines.append(f"Type code `{ledger_entry['code']}`, macro line {ledger_entry['line']}.")
    lines.append("")
    lines.append("| Field | Requirement |")
    lines.append("|---|---|")
    for f in lt_fields:
        lines.append(f"| {f['field']} | {f['requirement']} |")
    lines.append("")
    lines.append("## Amendment / feature rows (`features.macro`)")
    lines.append("")
    lines.append("| Kind | Name | Supported | Vote behavior | Line |")
    lines.append("|---|---|---|---|---:|")
    for f in features:
        lines.append(f"| {f['kind']} | {f['name']} | {f['supported']} | {f['vote']} | {f['line']} |")
    lines.append("")
    lines.append("## Deposit/withdraw tx flags (`TxFlags.h`)")
    lines.append("")
    lines.append("| Flag | Value | Line |")
    lines.append("|---|---|---:|")
    for f in flags:
        lines.append(f"| {f['flag']} | {f['value']} | {f['line']} |")
    lines.append("")
    lines.append("## AMM result codes (`TER.h` / `TER.cpp`)")
    lines.append("")
    lines.append("| Code | Numeric | Text | TER.h line |")
    lines.append("|---|---:|---|---:|")
    for t in ters:
        lines.append(f"| {t['code_name']} | {t['numeric'] if t['numeric'] is not None else ''} | "
                     f"{t['text']} | {t['header_line']} |")
    lines.append("")
    lines.append("## RPC")
    lines.append("")
    lines.append("| Method | Role | Registration |")
    lines.append("|---|---|---|")
    lines.append(f"| amm_info | {rpc_entry['role']} | "
                 f"src/xrpld/rpc/detail/Handler.cpp:{rpc_entry['line']} |")
    lines.append("")
    lines.append("## Source anchors")
    lines.append("")
    lines.append("| Label | File | Line |")
    lines.append("|---|---|---:|")
    for a in anchors:
        lines.append(f"| {a['label']} | {a['file']} | {a['line']} |")
    lines.append("")

    out.mkdir(parents=True, exist_ok=True)
    (out / "amm-inventory.md").write_text("\n".join(lines))
    outputs = out / "scripts" / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    (outputs / "inventories.json").write_text(json.dumps(inv, indent=2, sort_keys=True) + "\n")

    print(f"extract_inventory: pinned commit {PIN}")
    print(f"extract_inventory: input files {len(INPUT_FILES)}")
    print(f"extract_inventory: constants {len(constants)} asserted")
    for k in sorted(constants):
        print(f"extract_inventory: constant {k}={constants[k]}")
    print(f"extract_inventory: AMM transactions {len(txs)} "
          f"codes {[t['code'] for t in txs]}")
    print(f"extract_inventory: ltAMM fields {len(lt_fields)} code {ledger_entry['code']}")
    print(f"extract_inventory: AMM feature rows {len(features)}")
    print(f"extract_inventory: tx flags {len(flags)}")
    print(f"extract_inventory: result codes {len(ters)}")
    print(f"extract_inventory: anchors {len(anchors)} resolved")
    print("extract_inventory: ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
