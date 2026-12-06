# URL feature specification

**Purpose:** candidate lexical/structural fields for the required XGBoost path. This is a design proposal; compute features only from the submitted string and parsed components. Do not fetch DNS, HTTP, page content, certificates, redirects or external reputation. Features are weak signals, not verdicts.

## Implemented v2 normalization

The current candidate schema (`url_features_v2`) removes one leading `www.` from host-derived counts and treats a lone root slash (`/`) as an empty path for length/count features. Thus `https://example.com`, `https://www.example.com/`, and `https://example.com/` have the same vector. This avoids treating common host/path spelling variations as strong phishing signals. The legacy v1 extractor remains available only to keep the existing v1 artifact's inference behavior consistent. The v2 model is still experimental; see [Stage 11 report](stage-11-report.md).

Stage 14 also produced subset-feature `url_features_v3` experiments: `path_neutral` drops path length, path segment count, and suspicious-keyword flags; `format_neutral` additionally drops HTTP/HTTPS scheme flags. These are isolated candidates, not the default model. See [Stage 14 report](stage-14-report.md).

## Candidate features

| Feature | Measurement/extraction | Possible value | Limits |
|---|---|---|---|
| `url_length` | Character count after documented input normalization | Unusually long strings can conceal destinations | Legitimate tracking URLs may be long; attackers can shorten |
| `hostname_length` | Parsed hostname character count | Long hosts can be deceptive | Long legitimate subdomains exist |
| `registered_domain_length` | Registrable domain label length using a pinned public-suffix data version | Detects odd domain spellings | Requires suffix data; IDN/punycode and new suffixes complicate results |
| `subdomain_count` | Count hostname labels preceding registrable domain | Excessive nesting may disguise brand | Common enterprise/CDN hosts can have many labels |
| `dot_count` | Count literal dots in hostname and separately in full URL | Structure signal | Dots in paths/query should not be conflated with hostname dots |
| `hyphen_count` | Count hyphens in hostname and full string separately | Hyphenated brand-like names can be suspicious | Many benign names contain hyphens |
| `digit_count` | Count decimal digits, with host/path/query subcounts | Numeric or obfuscated hosts may be unusual | Tracking IDs and product URLs contain digits |
| `special_char_counts` | Separate counts for `@`, `%`, `_`, `=`, `&`, `?`, `#`, `:` and non-ASCII characters | User-info, encoding and complex syntax cues | Common in valid URLs; preserve component context |
| `ip_literal_present` | Parse hostname as IPv4/IPv6 literal | IP-hosted credential pages can be suspect | Some valid services use IPs; parser must handle IPv6 brackets |
| `https_scheme` | Boolean scheme equals `https` | Describes transport scheme | HTTPS is not proof of trust; missing HTTPS is not proof of phishing |
| `scheme_class` | Enum for http/https/other/missing/invalid | Distinguishes malformed and unsupported input | Validate and reject unsupported schemes at API boundary |
| `percent_encoding_count` | Count valid `%HH` sequences, invalid escapes separately | Obfuscation signal | Encoding is normal in paths/query; avoid decoding before preserving counts |
| `suspicious_keyword_flags` | Case-insensitive token/substring flags from a reviewed vocabulary (e.g. login/verify/update/payment/account) | Common lure wording in URL | Highly brittle; localized and benign contexts; version list and avoid brand assumptions |
| `path_length`, `path_segment_count` | Parsed path character count and non-empty slash-separated segment count | Deep paths can accompany lures | Many legitimate apps have nested paths |
| `file_extension_class` | Parsed final path suffix, if any; allow-list/unknown categories | Executable-like or atypical ending may be notable | Extension is not reliable; query strings must not contaminate path parsing |
| `query_present`, `query_length`, `query_parameter_count` | Parsed query component statistics without retaining values | Long tracking/login parameters may be unusual | Query strings are common and may contain private tokens; never log/store them |
| `fragment_present`, `fragment_length` | Parsed fragment statistics | May contain client-side routing or hiding cues | Fragments are common and not sent to servers |
| `userinfo_present` | Detect userinfo portion before `@` in authority | URL parser confusion risk | Rare but valid; safe rendering needed |
| `port_present`, `nondefault_port` | Parse explicit port; compare against scheme default | Unusual ports can be a signal | Developers and legitimate services use alternate ports |
| `idn_or_punycode_present` | Detect non-ASCII labels or `xn--` labels after safe parsing | Homograph review cue | Multilingual legitimate domains are common |
| `shortener_pattern_flag` | Match exact known shortener host list bundled and versioned with model | Identifies links that hide destination | List drifts; do not resolve links; shortener alone does not prove harm |

## Pipeline contract

1. Accept only an absolute `http` or `https` URL with a hostname; reject control characters and parser ambiguity. Never navigate to it.
2. Preserve the submitted string only in transient request memory; normalize a documented comparison form for deduplication during research, not silently for prediction.
3. Parse using one standard URL parser and one pinned public-suffix list version. Record IDNA handling and normalization rules.
4. Emit an ordered, versioned feature vector (`url_features_v1`) with fixed types, missing-value policy and deterministic values. Training, evaluation and FastAPI inference must import this same implementation.
5. Exclude every field that requires a webpage fetch or reputation lookup unless the project later approves a separate safe enrichment design.
6. Test edge cases: IPv4/IPv6, userinfo, mixed-case schemes, Unicode/punycode, malformed escapes, empty query, fragments, ports, trailing dot and parser failures.

## Data parity warning

PhiUSIIL includes page-derived and statistical features. The team must map each source column to URL-only availability and exclude unavailable features before fitting; dataset preprocessing must not leave a feature in training that inference cannot calculate. Older UCI Phishing Websites includes site- and certificate-related fields too. These sets are benchmarks, not evidence that the proposed lexical extractor has already been validated.
