# Curated discipline files (`disciplines/<slug>.yml`)

One YAML file per discipline. Only flagship or major meetings are listed, and every
edition is checked against an official page (its `source`). Unknown facts are written
as `TBD` or left out, never guessed.

```yaml
discipline:
  slug: physics                      # url segment, lowercase ascii
  name: 物理与天文                    # Chinese name shown on the page
  name_en: Physics & Astronomy       # English name shown on the page
  subs:                              # sub-field code -> label in both languages (4-8 codes)
    GEN: {zh: "综合", en: "General"}
    HEP: {zh: "粒子与核物理", en: "Particle & Nuclear Physics"}
    ASTRO: {zh: "天文与天体物理", en: "Astronomy & Astrophysics"}
    AMO: {zh: "原子分子与光学", en: "Atomic, Molecular & Optical Physics"}

series:
  - title: APS Global Physics Summit # short name as commonly written
    description: American Physical Society Global Physics Summit (joint March Meeting and April Meeting)
                                     # ^ full official name
    title_zh: 美国物理学会全球物理峰会（三月会议与四月会议合办）  # common Chinese name (translate if none)
    sub: GEN                         # one of the codes above
    tier: 1                          # 1 = flagship of the discipline or a major field
                                     #     (largest / most prestigious general meeting)
                                     # 2 = important specialised meeting
    society: American Physical Society
    link: https://summit.aps.org/    # series homepage
    confs:
      - year: 2027
        id: aps-summit-2027          # <series-slug>-<year>, unique within the file
        link: https://www.aps.org/events/2027/summit    # edition page if it exists, else series homepage
        date: April 11-16, 2027      # English month names: "June 29-July 1, 2027", or "TBD"
        place: Georgia World Congress Center, Atlanta, Georgia, USA
                                     # ^ "[Venue, ]City, [State, ]Country", or "TBD" / "Online"
        source: https://www.aps.org/events/2027/summit  # page where the date and place were confirmed
```

An edition with deadlines (from `engineering.yml`):

```yaml
      - year: 2027
        id: vlsi-symposium-2027
        link: https://www.vlsisymposium.org/
        date: June 20-24, 2027
        place: Rihga Royal Hotel Kyoto, Kyoto, Japan
        timezone: Asia/Tokyo         # IANA zone the deadlines are given in (required with a timeline)
        timeline:                    # only deadlines that are officially announced
          - deadline: '2027-01-25 23:59:59'
            comment: Paper submission    # optional
        source: https://www.vlsisymposium.org/assets/pdf/VLSI2027_1stCFP.pdf
```

Rules
- Editions: list this year's edition and every later one up to two years ahead (in 2026: up to
  2028) as soon as it is officially announced. A meeting held every two or more years lists only
  the years in which it takes place, and its next edition even when that is further ahead (the
  next ICM, in 2030, is listed with `date: TBD`).
- Timeline keys: `abstract_deadline` for an abstract or proposal (shown as 摘要 / Abstract) and
  `deadline` for a full paper (shown as 全文 / Paper). Write times as `'YYYY-MM-DD HH:MM:SS'`
  local to `timezone`; a date given with no time means `'23:59:59'`.
- When two official pages give different closing times, or one can be read two ways ("12:00
  midnight" on a date: its start or its end), list the earlier one and say so in `comment`. When
  only the date is announced and the organiser closed at an earlier hour last time, list that hour
  and say so. Someone who trusts the page must never be late.
- List abstract and paper deadlines. List a proposal deadline only when proposals are the main way
  to take part (APA, ISA); a call for symposium or workshop proposals alone would read as the
  abstract deadline on the page.
- A deadline published without a time zone is left out until the organiser states one (say so in a
  YAML comment), unless another official page of the same meeting gives the time zone of all its
  deadlines (ESA: "all deadlines are 5:00 PM Eastern"). A deadline in each submitter's own local
  time ("11:59 PM in your local time zone") is left out too, since the page shows one moment to
  everyone.
- If the next city is not yet announced but the meeting will certainly happen, use `place: TBD`.
- A meeting held in several cities at the same time lists them separated by `;`
  (`place: Munich, Germany; London, UK`).
- Skip anything that is already a computer-science conference in ccfddl/ccf-deadlines
  (e.g. ICRA, IROS, ICASSP, DAC, INFOCOM, ICC, GLOBECOM, ISMB, RECOMB, HICSS).
- Skip invitation-only meetings and predatory or commercial "conference series".
- Quote YAML strings that contain ': ' or start with special characters, and the `subs`
  labels (an English label with a comma breaks the `{zh, en}` form otherwise).
- Write labels plainly: the name of the field, no adjectives.
- If the build reports a place it cannot locate, add it to `scripts/geo_overrides.yml`
  with coordinates from an official or map source.
- After checking an edition on its official pages, write `checked: YYYY-MM-DD` on it, whether or
  not anything changed; for a series whose next edition is not announced yet, write it on the
  series, next to `title`. `scripts/check_stale.py` then leaves it alone for 30 days (2 days when
  a deadline is less than a week away or past), so the `data-update` issue lists only what is due
  for a check.
  The site does not show this field.
