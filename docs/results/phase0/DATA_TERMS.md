# Data terms: what we may use and publish

**Checked:** 2026-11-29 · **Sources:** [OpenF1 docs](https://openf1.org/docs), [OpenF1 homepage FAQ and footer](https://openf1.org), [FastF1 auth docs](https://docs.fastf1.dev/api_reference/accounts_auth.html)

## OpenF1 (main source)

| Question | Answer | Evidence |
|---|---|---|
| Free? | Yes, for historical data from 2023. No account or key | Docs: historical data is free and needs no authentication |
| Rate limit | 3 requests per second, 30 per minute | Homepage pricing and FAQ |
| Licence | **CC BY-NC-SA 4.0** | Site footer |
| Commercial use | **No.** For education, personal projects, research and non-commercial fan use | FAQ and footer |
| Credit | Not required, but appreciated | FAQ |
| Official? | No. Unofficial and not associated with Formula 1 | Docs and footer |
| Redistribution | Not stated explicitly. The CC BY-NC-SA licence applies | Footer |

## What this means for Hammer Time

1. **Our code** stays MIT.
2. **Data we publish** on the website (exported JSON, charts) is derived from OpenF1, so it is published under **CC BY-NC-SA 4.0**, with a credit line. The site must not run ads or charge money.
3. **We never publish raw dumps.** We publish only small derived files the site needs, for example one race's replay positions.
4. **No F1 logos or trademarks.** Team colours and driver codes are used only as facts.
5. **Every page and chart says:** "Data: OpenF1 (CC BY-NC-SA 4.0). Unofficial, not associated with Formula 1."

## FastF1 (not used now)

Since late 2026, the F1 timing archive needs an F1TV Access/Pro/Premium login. We tested this: HTTP 401 on the official endpoint, and 404 on FastF1's mirror. FastF1 can be added later behind `sources/` if you get F1TV and sign in yourself. See [ADR 0006](../../adr/0006-openf1-main-source.md).

**Not legal advice.** If this ever becomes commercial, contact OpenF1 about licensing first.
