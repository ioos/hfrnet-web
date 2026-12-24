# Totals dataset discovery

These read-only endpoints reuse the API's configured S3 client and totals file
lookup. They require no catalog database or MCP runtime. Use `/docs` or
`/openapi.json` for request and response schemas.

## Supported selectors

`GET /datasets/options` returns supported product prefixes, resolutions, region
codes and candidate bounding boxes, aliases, and request limits. It does not
claim that every supported combination has files.

Product strings combine a prefix and resolution, for example `h_6km`:

| Prefix | Product | Selection period |
| --- | --- | --- |
| `h` | Hourly totals | UTC hour |
| `a` | 25-hour average totals | UTC hour |
| `ma` (`am` alias) | Monthly average totals | UTC calendar month |
| `ya` (`ay` alias) | Annual average totals | UTC calendar year |

Resolutions are `500m`, `1km`, `2km`, and `6km`. Responses canonicalize `am` to
`ma` and `ay` to `ya`.

## Search available files

`GET /datasets` requires `prod` (default `a_6km`) and exactly one time selection:

- `time`: Select the product period containing this instant.
- `start_time` and `end_time`: Select every product period touched by the
  inclusive range. A range can cover at most 744 periods.
- `latest=true`: Find the newest period with at least one matching regional
  file. `lookback_periods` includes the current period and defaults to 168; its
  maximum is 744. An exhausted search returns an empty JSON result.

Times accept ISO 8601 strings with an explicit timezone or Unix seconds. They
are converted to UTC. Naive datetimes are rejected. A monthly range from
January 31 to March 1 selects January, February, and March. Time selection uses
product periods, not intersection with a 25-hour averaging window.

For geography, choose either repeated `regions` codes or a repeated four-value
`bbox` in `[west,south,east,north]` order. Region codes are case insensitive. A
box with `west > east` crosses the date line. Omitting geography searches all
configured regions. Geographic selection uses configured regional boxes, not
per-file footprints or a guarantee of nonmissing observations.

```bash
curl --get 'http://localhost:5000/datasets' \
  --data-urlencode 'prod=h_6km' \
  --data-urlencode 'regions=USWC' \
  --data-urlencode 'time=2026-10-29T05:00:00Z'

curl --get 'http://localhost:5000/datasets' \
  --data-urlencode 'prod=ma_6km' \
  --data-urlencode 'regions=USWC' \
  --data-urlencode 'start_time=2026-01-31T00:00:00Z' \
  --data-urlencode 'end_time=2026-03-01T00:00:00Z'

curl --get 'http://localhost:5000/datasets' \
  --data-urlencode 'prod=h_6km' \
  --data-urlencode 'latest=true' \
  --data-urlencode 'lookback_periods=48' \
  --data-urlencode 'bbox=-125' --data-urlencode 'bbox=35' \
  --data-urlencode 'bbox=-120' --data-urlencode 'bbox=40'
```

The response contains `product`, selected `regions`, `datasets`, `returned`, and
`next_cursor`. `limit` defaults to 100 and is at most 500. If `next_cursor` is
nonnull, repeat the same search with `cursor` set to its value. Results are
ordered by object key. Pagination is not an archive snapshot: newly arriving
revisions can change later results.

Each dataset record includes:

- `dataset_id`: URL-safe identifier for the exact object key in this deployment.
- `product`, `resolution`, `region`, `filename`, and `object_key`.
- `nominal_time`: UTC hour/month/year used for selection.
- `observation_start`, `observation_end`, and `creation_time`: Parsed from the
  filename's `s`, `e`, and `c` fields. `time_source=filename` explicitly marks
  these as filename declarations, not verified NetCDF time coverage.
- `candidate_bbox` and `spatial_coverage_source=configured_region`.
- `access`: S3 link plus an optional HTTPS link, each with protocol,
  `application/x-netcdf` media type, and `authentication=deployment_dependent`.
  Links do not contain credentials or signatures. No anonymous access is
  promised. Set `HFRNET_DATA_HTTPS_BASE_URL` only when object keys are actually
  served under that HTTPS root.

The existing filename revision policy selects the lexicographically greatest
matching filename per product, region, and period. Missing periods are omitted;
an empty search returns 200 with `datasets=[]`. File discovery does not download
NetCDF objects. Listings retain their existing five-minute cache policy, while
latest lookup also retains empty listings for the duration of one request.

## Open a NetCDF file

Use an access link from the dataset record to open the original file with a
NetCDF reader. Configure the reader with the credentials required by the
data bucket or HTTPS service.

## Errors and limits

| HTTP status | Meaning |
| --- | --- |
| 422 | Invalid selector or cursor |
| 502 | Object storage is unavailable |
| 503 | Dataset storage or HTTPS-link configuration is missing/invalid |
| 504 | Discovery exceeded 30 seconds |

The existing `/latest` route also uses bounded lookup with `lookback_periods`
between 1 and 744 (default 168). Its existing response shape and `any`/`all`
behavior are retained; `all` still omits the configured excluded regions. It
returns 204 when no files are found in the search window. New `/datasets`
searches use explicit configured regions without that exclusion.
