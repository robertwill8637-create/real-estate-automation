# Launch Control Drip Automations

Two drip sequences for seller leads, built for Launch Control's Drip Automation feature.

| Sequence | Who it's for | Length | Tone |
|----------|-------------|--------|------|
| [Short-Term Drip](short-term-drip.md) | Leads who responded/engaged but went quiet in the last ~30 days | 6 touches over ~5 weeks | Warm, helpful, light follow-up |
| [Long-Term Drip](long-term-drip.md) | Cold leads, "not right now" leads, dead deals worth keeping | 12 touches over ~12 months | Detached, zero pressure, "we're here when you're ready" |

## How to set these up in Launch Control

1. Go to **Drip Automation** and create two separate drips: `Short-Term Follow Up` and `Long-Term Nurture`.
2. Copy each day's message into the corresponding drip step. Each touch below has 2–3 variants — Launch Control rotates variants automatically, which helps deliverability. Use all of them.
3. Merge fields used: `{FirstName}` and `{PropertyAddress}`. If your custom fields are named differently, swap them in before saving.
4. Assign leads to the short-term drip when a conversation stalls. Move them to the long-term drip after the short-term drip finishes with no response, or immediately if they say "not interested right now," "call me in a few months," etc.
5. **Remove leads from all drips the moment they reply.** A drip message landing mid-conversation looks like a bot and kills trust. Launch Control pauses drips on response by default — leave that on.

## Deliverability rules (worth following strictly)

- Avoid `$`, "cash", "offer", "money", "buy your house" in the **first few long-term touches** — carriers filter these hard on cold-ish numbers. The templates below are written with this in mind; the salesier words only show up once the lead is warmer.
- No links, no ALL CAPS, no exclamation-point stacking.
- Keep messages under ~300 characters (2 SMS segments) — most below are 1 segment.
- Send between 9am and 7pm in the lead's time zone.
- Honor opt-outs immediately (Launch Control handles STOP automatically — don't manually re-add opted-out numbers).

## When they reply "how much?"

Don't answer with a number over text if you can avoid it. Suggested reply:

> Good question — it really depends on condition and what you're hoping for. Do you have 5 minutes for a quick call today or tomorrow? No obligation either way.
