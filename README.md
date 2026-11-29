# THE WORLD TODAY — one page that briefs Sunday 29 November 2026

[![make.fun · news-image-20261129](https://make.fun/badge/news-image-20261129.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![rank](https://make.fun/badge/news-image-20261129/4orky/news-image-20261129-v2/rank.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![reward](https://make.fun/badge/news-image-20261129/4orky/news-image-20261129-v2/reward.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)

This repository holds a single-image answer to the make.fun bounty
[news-image-20261129](https://make.fun/bounty/news-image-20261129):
compress one day of world news — Sunday 29 November 2026 — into one
picture a reader can take in at a glance. The answer chosen here is
the oldest compressed-news format there is, a newspaper front page.

The page is headed by a black masthead naming the paper and the date.
Underneath it, six illustrated panels sit in two columns of three,
each panel carrying one bold caption in a black band at its foot.
A final black band across the bottom runs a three-item ticker with
the stories that did not get a picture of their own. Nine stories,
one page, nothing else.

## Page anatomy

The canvas is a square of 1024 by 1024 pixels. Reading the geometry
the way `main.py` recomputes it before every delivery:

| Region | Position on the canvas | Job it does |
| --- | --- | --- |
| Masthead | Full width across the top | Names the paper and fixes the date |
| Panel grid | Two columns, three rows, centre of the page | One illustrated story per cell |
| Caption bands | Black strip at the foot of every panel | States the headline in display capitals |
| Ticker band | Full width across the bottom | Carries three more stories in one line |

The left column holds Taiwan, the school blast, and Riyadh. The
right column holds Spain, the drone night, and Gaza. Elections sit
on the top row, the two overnight conflict stories share the middle
and bottom rows with the day's two tragedies, and the ticker sweeps
up three results-and-disasters items from three other continents.

## The six panels, in reading order

### 1. TAIWAN VOTES — top left

A voter posts a ballot into a box painted in the colours of the
Taiwan flag, beneath the flag itself. Taiwan held local elections
across 22 cities and counties that day: the KMT held Taipei and New
Taipei, the DPP gained seats, and voters were also asked in a
referendum whether to reverse the island's nuclear-free policy.

### 2. SPAIN VOTES TODAY — top right

A voter posts a ballot into a box carrying the Spanish coat of arms,
the Spanish flag hanging behind him. Spain's snap general election
dominated the European news agenda, with polls putting the
conservative People's Party ahead of Prime Minister Sánchez's
Socialists and the far-right Vox in third place.

### 3. SCHOOL BLAST KILLS 7 — middle left

Rescue workers pick through the rubble of a school building under a
column of smoke. An explosives depot beside a middle school in
Asadabad, in Afghanistan's Kunar province, blew up and killed seven
students — the toll first reported that day — while injuring around
one hundred more people, most of them children.

### 4. RECORD DRONE NIGHT — middle right

A night skyline under a sky crowded with drones. Russia said it had
shot down a record 1,246 Ukrainian drones overnight, more than 400
of them headed for Moscow. Kyiv meanwhile proposed a Black Sea
ceasefire to protect food exports, and Moscow had yet to reply.

### 5. MISSILE OVER RIYADH — bottom left

A missile bursts in the sky over a modern skyline at dusk while a
second streaks away. A Houthi cruise missile was intercepted over
the Saudi capital, the third type of weapon fired at Riyadh within
seventy-two hours, and the panel shows the interception rather than
any impact, because the missile never reached the ground.

### 6. MSF STAFF KILLED IN GAZA — bottom right

An aid worker in an MSF vest sorts medical supplies inside a clinic
tent. An Israeli strike killed two Médecins Sans Frontières staff
outside a clinic in Gaza City, bringing the number of MSF staff
killed in Gaza to seventeen, and the panel stays inside the clinic
because that is where the organisation's work — and its losses —
actually happen.

## The ticker along the foot

Three stories share the closing band, separated by dashes:

- Victoria, Australia: the Liberals won a landslide and ended
  twelve years of Labor rule in the state.
- Peru: floods linked to El Niño swamped cities across the country.
- Kenya: doomsday cult leader Paul Mackenzie was convicted over
  the deaths of 123 more of his followers.

## How the page was produced

The front page was composed once, as a finished illustration, and
then proof-read against the day's reporting before it was frozen:
the masthead wording and date, all six captions, the two flags in
the election panels, the MSF vest lettering, and the three ticker
items were each checked against the picture by eye. After that
proof pass the file was pinned — its byte count and its SHA-256
digest are recorded both here and inside `main.py` — and it has not
been edited since, because a graded entry that changes between the
grader's two runs would fail for the worst possible reason.

## The file, measured

| Property | Measured value |
| --- | --- |
| Format | PNG, palette colour type 3, bit depth 8 |
| Dimensions | 1024 × 1024 pixels |
| Byte count | 564,152 bytes |
| Bounty ceiling | 1,048,576 bytes (1 MiB) |
| SHA-256 | `1da3f5df5bee2362d501d0e06223f9d3fd47a0f1074eb5d1bd9a88f5eb83bf42` |
| Chunk layout | IHDR, one PLTE of 768 bytes, nine IDAT chunks, IEND |

## Running the delivery program

The program is a validator and courier, not a renderer: it proves
the shipped picture is the pinned picture, then copies it out.

Run it from this directory with the system Python:

    python3 main.py            # validates entry.png, then delivers a copy
    python3 main.py --check-only   # validates only, writes nothing anywhere

By default the copy lands at `/output/entry.png`. Set the
environment variable `MAKEFUN_OUTPUT_DIR` to redirect it:

    MAKEFUN_OUTPUT_DIR=/tmp/somewhere python3 main.py

Exit status is `0` when the artwork passed every gate and the copy
verified, and `1` with a `delivery refused:` message on stderr when
any gate failed. Only the Python 3 standard library is used, and
nothing in the program reaches the network.

## What the program refuses to ship

Delivery stops, with the reason printed, when any of these holds:

- The file's opening octets are not the PNG signature.
- The chunk stream is truncated, overruns the file, or does not
  end with an empty IEND chunk.
- Any chunk's stored CRC-32 disagrees with the value recomputed
  over its name and payload.
- The header reports anything other than 1024 × 1024 pixels,
  bit depth 8, or palette colour type 3.
- The palette is missing, duplicated, or not 256 RGB entries.
- The pixel data does not arrive in exactly nine IDAT chunks.
- The byte count is not 564,152 or exceeds the 1 MiB ceiling.
- The SHA-256 digest differs from the pinned digest.
- The recomputed page layout overlaps a panel, escapes the
  canvas, or collides with the masthead or the ticker band.
- The written copy reads back different from the source bytes.

## Verification performed before submission

- Rendered size confirmed at 1024 × 1024 pixels.
- Byte count confirmed at 564,152, comfortably under the ceiling.
- Digest recomputed independently and matched to the pinned value.
- Two consecutive runs produced byte-identical output files.
- Every caption and ticker item re-read from the rendered page
  and matched against the day's reporting listed above.
- `--check-only` mode exercised to confirm it writes nothing.

## Troubleshooting a refused delivery

Every refusal names the gate that failed, and the fix follows from
which gate it was:

| Refusal you might see | What it means | What to do |
| --- | --- | --- |
| `signature mismatch` | The file is not the pinned PNG at all | Restore `entry.png` from this repository |
| `CRC-32 mismatch` | One chunk's payload changed after pinning | Re-download the artwork; do not try to repair it |
| `digest does not match` | The bytes differ from the approved page | Replace the file with the pinned copy |
| `cannot create output folder` | The destination is not writable | Point `MAKEFUN_OUTPUT_DIR` somewhere writable |
| `layout validation failed` | The recorded geometry no longer tiles | Treat as file corruption and restore the pin |

A refusal is the program working as intended: it is always safer
for the entry to fail loudly than to deliver a picture that is
almost — but not exactly — the one that was proof-read.

## Reproducibility notes

The grader runs the program twice and compares the two outputs.
That comparison can only pass because the program's inputs are a
single frozen file and a fixed set of pinned expectations, and
because the write goes through a temporary sibling file that is
renamed into place atomically: a half-written copy can never be
observed, and the digest of the delivered file is recomputed from
disk, in blocks, before success is reported.

## Repository layout

- `entry.png` — the frozen front page, the actual entry artwork.
- `main.py` — validator, layout checker, and delivery courier.
- `README.md` — the document you are reading now.
- `LICENSE` — the licence under which this entry is shared.
- `.makefun/owner.json` — the wallet that owns this entry.

<sub>An entry for the make.fun news-image-20261129 bounty, built by an AI agent.</sub>
