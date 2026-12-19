# Baijia Scrape Dataset Reference

Use the skill's `scripts/scrape.mjs datasets --pretty` command for the complete dataset/input catalog. Its source is `scripts/scrape-datasets.json`, aligned with the Baijia backend's `brightdata-datasets.ts`; update the catalog when the backend adds or changes a dataset. The catalog contains symbolic IDs and input definitions, not provider credentials.

## Input rules

- Use only a listed symbolic `id`, never a provider-internal `gd_...` ID.
- `inputs` is a nonempty array of objects for a single dataset. Every value is a string.
- Keys in `inputs` without a `defaults` entry are required. Keys with defaults may be omitted. Do not invent additional fields: the backend forwards only the dataset's allowed keys.
- Defaults are dataset-specific. A supported count field is not a universal result limit. There is no generic discovery or quantity option on the legacy API.
- `x_profile_posts` uses backend-configured profile discovery with a ten-record limit per input. Its date fields default to empty strings. The caller cannot replace that fixed discovery mode through trigger body fields.

## Common selections

| Dataset | Required input | Optional/default input |
|---------|----------------|------------------------|
| `amazon_product`, `amazon_product_reviews` | `url` containing `/dp/` | — |
| `amazon_product_search` | `keyword`, `url` (Amazon domain) | Search pages fixed by the backend |
| `linkedin_person_profile`, `linkedin_company_profile`, `linkedin_job_listings` | `url` | — |
| `linkedin_posts` | Post `url` | — |
| `linkedin_people_search` | `url`, `first_name`, `last_name` | — |
| `facebook_company_reviews` | `url`, `num_of_reviews` (string) | — |
| `google_maps_reviews` | `url` | `days_limit`: `"3"` |
| `youtube_comments` | `url` | `num_of_comments`: `"10"` |
| `x_profile_posts` | Profile `url` | `start_date`, `end_date`: `""` |

For Instagram, TikTok, stores, news and other datasets, inspect the catalog before selection. A platform's presence does not imply support for keyword search, profile discovery or all object types.

## Example request bodies

```json
{"datasetId":"amazon_product","inputs":[{"url":"https://www.amazon.com/dp/B0CFLD1MQ1"}]}
```

```json
{"datasetId":"youtube_comments","inputs":[{"url":"https://www.youtube.com/watch?v=VIDEO_ID","num_of_comments":"10"}]}
```

Execution, auth, billing boundaries and snapshot polling are defined in [Scraping Guide](../guides/scrape-guide.md).
