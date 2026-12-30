# Selecting instruments across regions · Selección por regiones

[All 332 scores and sensitivity checks](comparison.csv) · [Reviewed groups](topics.json)

The first 50 rows represent sustained reader interest across 49 Wikipedia language editions in 2024 and 2025. These are **topic rankings**. A reader might be a musician, student, listener or curious visitor. The data cannot estimate the number of players or instruments sold. The geographical sample below checks the reach of the evidence. It has no weight in the score.

Las primeras 50 filas representan interés de lectura en 49 ediciones de Wikipedia durante 2024 y 2025. El resultado ordena temas. No estima la cantidad de músicos ni las ventas. Una comprobación geográfica independiente muestra los límites de la cobertura. La celesta y la flauta de Pan ocupan los lugares 51 y 52. Ambas entran entre las 50 al retirar alguna edición. Se conservan como ejemplos adicionales.

## Reproduce the calculation

Run `python select_instruments.py` with Python 3.10 or later. It verifies [input hashes](inputs.sha256), checks the stored monthly series and regenerates the complete CSV in memory. It exits with an error if a single byte differs. Use `--write` only to approve a new report after a review. No downloads or packages are needed.

1. We took the union of Wikidata items with a [MusicBrainz instrument ID](https://www.wikidata.org/wiki/Property:P1330), [Hornbostel–Sachs number](https://www.wikidata.org/wiki/Property:P1762) or [MIMO instrument ID](https://www.wikidata.org/wiki/Property:P3763), an English label and at least 15 sitelinks across Wikimedia. Nine reviewed additions below that threshold cover regional instruments or variants. `topics.json` records all 470 items, their identifiers, the link count and the review decision. It is a snapshot, so future changes to Wikidata do not change the comparison.
2. We excluded 27 topics outside the playable collection, 26 umbrella categories and 13 named products. Of the remaining 404 items, 72 share a representative with another topic. Size, tuning and local names alone do not buy another place. For example, bowed strings with a fretless fingerboard, bridge and soundpost count once across the violin family. A bridge driving a wooden box and a string exciting a magnetic pickup have separate entries. A hand-clashed cymbal can operate independently of a drum kit. Review the `group` field to challenge any choice. The `alternative` field tests broader groupings, including a whole kit.
3. The [monthly input](monthly.json.gz) has 7,336 rows of `[item, edition, title, views]`. Each array has 24 values starting in January 2024. We queried [per-article counts](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/concepts/page-views.html) for `all-access/user`. The agent filter reduces automated traffic. Titles can move, receive redirects or cover more than one sense. Missing months stay null. 6,792 series are complete and 197 have no observations. The 134,936,517 recorded views include repeat visits.
4. For each article, limit each observed month to four times that article's median for the interval, with a floor of one on the limit. Sum those capped values. For each edition and group, take the **maximum** across variants, so that several articles for different sizes cannot stack. Divide each value by the total for the edition. Average these shares with weights proportional to the square root of those totals. This moderates both the advantage of a very large edition and the influence of a very small one.
5. Multiply by 10,000 and keep six decimals. Within a tenth of a point after rounding, use the collection priority flag, then the unrounded order at six decimals, then the item ID. No regional quota changes a score. `representative` is an assembly name. The first 50 rows are the selection. Celesta and pan flute are separate comparison cases.

## What changes the answer?

| Recalculation | Original 50 retained |
| --- | ---: |
| 2024 alone | 50 |
| 2025 alone | 49 |
| Excluding English | 49 |
| Broader mechanism groups | 49 |
| Raw edition totals as weights | 41 |
| Equal edition weights | 42 |

Each year uses its own median. Across 49 runs leaving one edition out, 44 instruments always stay in the top 50. The union contains 52. The difference between the last few ranks is small relative to those choices. An edition is a language community and can include readers in many countries. A threshold on sitelinks can underrepresent local naming traditions. The most-read page in a family may describe a broad class, especially for guitar, organ, zither or bell. Physical models represent specific examples of these families.

## Geographic checks

[Sample](sample.jsonl) preserves only the presence of eligible topics and the source digests from Wikimedia's [country, project and page releases](https://analytics.wikimedia.org/published/datasets/country_project_page/00_README.html). For each second Wednesday and fourth Saturday in 2025, read `YYYY-MM-DD.tsv` from [the daily archive](https://analytics.wikimedia.org/published/datasets/country_project_page/). Hash the lines with LF endings. Keep Wikipedia rows with an eligible Wikidata item in field six and a positive published count in field seven. Deduplicate across editions by economy code, day and group.

The 24 dates cover 8,554,159 Wikipedia rows before topic filtering. 36 economy codes have at least one eligible item. Of these, 32 have a selected item. We observed 49 selected groups at least once, 47 on multiple days in the same place, and 43 in two or more places. Dombra did not appear in this sample. Only one selected group was visible in the African subset. The publisher applies privacy noise and different release thresholds by location. Missing data cannot imply absence of interest. `codes_seen_twice` requires two distinct dates in the same place. Regional buckets are defined in the script.

Independent surveys put the leading families in context. Their questions, periods and populations differ, so we did not pool the percentages.

- In [Mexico's 2010 national survey, p. 50](https://www.cultura.gob.mx/recursos/banners/ENCUESTA_NACIONAL.pdf#page=50), 52% of respondents who reported knowing an instrument named guitar and 18% named flute.
- [ABRSM's UK study, p. 31](https://www.abrsm.org/sites/default/files/2025-04/Making%20Music%202025%20-%20Extending%20our%20Ambition%20for%20Music%20Education%20in%20the%20UK.pdf#page=31) reports piano first among current instruments in its sample of people who have played.
- [Japan's 2024 Cross Marketing survey](https://www.cross-m.co.jp/report/trend-eye/20240821music) of adults aged 20–69 places piano including digital instruments ahead of harmonica and acoustic or classical guitar for past experience.
- [YouGov's US survey](https://yougov.com/en-us/articles/43512-young-americans-increasingly-exposed-music) illustrates differences by age across piano and guitar.

## Data rights and refresh

[Wikimedia analytics](https://analytics.wikimedia.org/) and [Wikidata structured data](https://www.wikidata.org/wiki/Wikidata:Licensing) are available under [CC0](../../licences/CC0-1.0.txt). The editorial decisions and calculation are original. The survey links give context only.

To audit a monthly observation, URL-encode the stored article title as one path segment and issue a GET request with an identifying user agent under the [access policy](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/access-policy.html).

```text
https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{edition}.wikipedia.org/all-access/user/{title}/monthly/2024010100/2025123100
```

For a new release, revisit the group decisions, edition coverage and source licences. Preserve the current snapshot for comparison. Do not silently substitute new titles into the old score.
