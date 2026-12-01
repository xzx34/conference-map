# Curated discipline files (`disciplines/<slug>.yml`)

One YAML file per discipline. Only flagship or major meetings are listed, and every
edition is checked against an official page (its `source`). Unknown facts are left
out. They are never guessed.

```yaml
discipline:
  slug: physics                      # url segment, lowercase ascii
  name: 物理与天文                    # Chinese name shown on the page
  name_en: Physics & Astronomy
  blurb: 物理学与天文学各分支规模最大、最具影响力的年会与系列大会。   # <= 40 Chinese chars
  subs:                              # sub-field code -> Chinese label (4-8 codes)
    CM: 凝聚态与材料物理
    HEP: 粒子、核与引力
    ASTRO: 天文与天体物理
    AMO: 原子分子与光学

series:
  - title: APS March Meeting         # short name as commonly written
    description: American Physical Society March Meeting   # full official name
    title_zh: 美国物理学会三月会议     # common Chinese name (translate if none)
    sub: CM                          # one of the codes above
    tier: 1                          # 1 = flagship of the discipline or a major field
                                     #     (largest / most prestigious general meeting)
                                     # 2 = important specialised meeting
    society: American Physical Society
    link: https://www.aps.org/events/march-meeting    # series homepage
    confs:
      - year: 2027
        id: aps-march-2027           # <series-slug>-<year>, unique
        link: https://...            # edition page if it exists, else series homepage
        date: March 14-19, 2027      # English month names: "June 29-July 1, 2027", "TBD"
        place: Denver, Colorado, USA # "[Venue, ]City, [State, ]Country", or "TBD" / "Online"
        timezone: America/New_York   # IANA zone of the deadline time (only if a deadline is given)
        timeline:                    # only deadlines that are officially announced
          - abstract_deadline: '2026-10-23 23:59:59'
            comment: Abstract submission   # optional
        source: https://...          # page where the date and place were confirmed
```

Rules
- Editions: include the 2026 edition and the 2027 edition. Include 2028 only if it is officially announced.
  Biennial or triennial meetings include only the years in which they actually take place.
- Only the timeline keys `abstract_deadline` (abstract or paper submission) and `deadline`
  (full-paper submission) are used. Times are local to `timezone`. A date given with no time
  means '23:59:59'.
- If the 2027 city is not yet announced but the meeting will certainly happen, use `place: TBD`.
- Skip anything that is already a computer-science conference in ccfddl/ccf-deadlines
  (e.g. ICRA, IROS, ICASSP, DAC, INFOCOM, ICC, GLOBECOM, ISMB, RECOMB).
- Skip invitation-only meetings and predatory or commercial "conference series".
- Quote YAML strings that contain ': ' or start with special characters.
