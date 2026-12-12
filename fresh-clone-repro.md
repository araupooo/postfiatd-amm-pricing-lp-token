# Fresh-Clone Reproduction

```sh
git clone https://github.com/araupooo/postfiatd-amm-pricing-lp-token.git
cd postfiatd-amm-pricing-lp-token/scripts
sh run_all.sh --verify-digests
```

Requirements: `python3` (stdlib only), `git`, `sha256sum`, network
access to clone the pinned postfiatd commit shallow by SHA (or set
`POSTFIATD_SOURCE` to a clean checkout at
`0085a1ff885d6a446369cf73a4430f75af22be55`).

Expected: exit 0; committed digests verified before regeneration;
inventory regenerated from pinned git objects with empty diff;
165 harness cases pass with 165 distinct digests; tampered-log
and shrunk-manifest negative tests rejected; final line
`run_all: ALL HARNESSES PASSED`.
