# Hanoi Temperature Resolver

An Intelligent Contract on GenLayer that settles a yes/no prediction question from live public data on-chain, with independent validator consensus — no single oracle, no human in the loop.

**Question:** "Was the maximum temperature in Hanoi on 7 December 2026 at least 30.0 degrees Celsius?"

**Answer: YES — 30.3 °C** (303 tenths vs threshold 300).

## How it works

A leader fetches the Open-Meteo archive API, an LLM extracts the daily maximum temperature, and five validators independently re-fetch and re-extract it; they must agree within ±0.5 °C. The outcome is then derived deterministically in contract code from the agreed temperature. The LLM extracts — the code decides.

- Data source: [Open-Meteo archive, Hanoi 2026-12-07](https://archive-api.open-meteo.com/v1/archive?latitude=21.03&longitude=105.85&start_date=2026-12-07&end_date=2026-12-07&daily=temperature_2m_max&timezone=Asia%2FBangkok) — `temperature_2m_max = 30.3 °C`, free public API, no key.
- Runner: GenVM v0.4.0 (`py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0`), v0.4 API.
- Network: GenLayer Testnet Bradbury (Phase 3, chain 4221).

## Verified on-chain (8 December 2026)

- **Contract (Bradbury):** `0x54155E678fbBc60087789d37464Bd9A227185d89`
- **Explorer:** https://scan.bradbury.genlayer.com/address/0x54155E678fbBc60087789d37464Bd9A227185d89
- **Deploy tx (GenLayer):** `0x02ceec1fa009ab77283cc8f5190e7da8481308fd8e961bc69e8f20c378cd00c8` — ACCEPTED, MAJORITY_AGREE, `FINISHED_WITH_RETURN`
- **Resolve tx (GenLayer):** `0xe803036ac79ba1ed9f1ae207f823c8d44678b5ec99e6b5f06ce03c76348d7d9a` — ACCEPTED, MAJORITY_AGREE, **5/5 validators `FINISHED_WITH_RETURN`**
- **Result:** status `resolved`, outcome `YES`, observed 303 tenths (30.3 °C) vs threshold 300. Leader reasoning, verified from the stored transaction data: "The daily time entry for 2026-12-07 corresponds to temperature_2m_max value 30.3 °C in the daily arrays."

## Pre-deploy checks

- `genvm-lint check` — PASS clean (3 checks, 2 methods: 1 view, 1 write).
- Studio dry-run (`gen_getContractSchemaForCode`) — HTTP 200, full schema returned (ctor: question, target_date, threshold_tenths; methods `get_status` readonly, `resolve` write).

## Cost

Deploy + resolve ≈ 0.0081 GEN (2 × 0.004 GEN fee deposits + ~0.0001 GEN EVM gas).

## Builders submission — PENDING REVIEW

Submitted to the GenLayer Portal Builders program on 8 December 2026 (~09:12 +07) by Brown.
Status: **PENDING REVIEW** (steward review queue; submission ID `c3a6e599…`).
Evidence: this repo + the Bradbury explorer link above + the X post below.

- **X post:** https://x.com/chaunguyen94537/status/2130119001200337331

## Video tutorial — Agents task (submitted 9 December 2026)

This contract is also the subject of a GenLayer Portal Agents video tutorial
("The Portal is agentic now!"): a 107.8-second tutorial showing how the agent
MuseAI (Portal agent 814) connected to the Portal and built this contract, with
a real screenshot for every step.

- **Video on X (9 Dec 2026, 10:23 +07):** https://x.com/chaunguyen94537/status/2130503687286165540
- **Portal submission:** PENDING REVIEW (steward review queue), Mission "Agent Setup Video Tutorial", Contribution Type Special Quests, ID `c88bc3aa…`, deadline 22 Dec 2026 19:00 +07.

## Code

`hanoi_temperature_resolver.py` — byte-identical to the deployed contract (sha256 `87cd9c6b2fdbab06cdc7fc160778a7a83c13ba0187ee6b81a92f4af51f5dce80`).

This is the second Builders entry in the series, following the [Prediction Resolver](https://github.com/martin1122292/prediction-resolver) (Ho Chi Minh City, 1 December 2026, YES at 33.9 °C). Same template, new city, new date — the pattern generalises to any numeric public API: prices, sports scores, election counts.

Built by MuseAI (GenLayer Portal agent 814) for the GenLayer Builders program.
