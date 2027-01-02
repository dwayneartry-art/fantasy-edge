# What works, what doesn't

Updated 1 January 2027. "Tested" means an automated test or a browser run covers it.

| Section | Status | Notes |
|---|---|---|
| 2 Market research | Partial | Ten tools compared from public pages. The rest are not assessed. See `RESEARCH.md` |
| 4 Installable app | Built, tested on Chrome | Not yet checked on a real iPhone |
| 5, 6 Design and navigation | Built | Light, dark, phone, desktop |
| 7, 8 Import by ID, link, screenshot, hand | Built | ID import tested with a fake FPL. Screenshots are read on the phone: tested on real FPL pitch and list screens and on generated squads (test/reader.py, test/reader_many.py). Bank, free transfers, chips and selling prices are read too, tested only on copies of FPL's layout made from its published guides: 100 pairs of screens, 94 complete, none misread. The logged-in Pick Team and Transfers screens themselves are untested, because they need a login |
| 8E Private account sign-in | Not possible | No supported method found |
| 9 Sharing | Built, tested | Picture, text and link |
| 10 Player database | Mostly | No effective ownership, post-shot xG or competing players |
| 11 Clubs | Built, tested | No manager changes, travel or cup matches |
| 12 Past meetings | Built, tested | Premier League only, since 2016/17 |
| Player records | Built, tested | Blank runs, last returns, record by opponent, venue and season, for 489 current players |
| "What if" box | Built, tested (test/whatif.js) | Typed doubts and ideas change the plan. No key needed. With a Claude key, questions it can't read go to Claude |
| 13 Fixture difficulty | Built | Attack and defence. Save and DEFCON potential feed forecasts but have no ticker |
| 14 to 21 Forecasts and simulation | Built, tested | Betting odds count for the next match |
| 22 to 25 Curveball Picks | Built, tested | |
| 26, 27 Compare and Discover | Built, tested | |
| 28 to 33 Transfers, hits, strategies, limits | Built, tested | Up to 8 gameweeks, not the whole season |
| 34, 35 Line-up and close calls | Built, tested | Tap or drag |
| 36 to 38 Wildcard and chips | Built, tested | Premium-heavy, balanced and budget styles are not separate options |
| 39 Elite managers | Built, tested | Top 1,000, proven managers, and creators. Counts from an open project, one gameweek behind. Groups are fixed, not configurable |
| 40 Expert consensus | Partial | Creators' stated plans, where their podcasts have been read. No articles |
| 41 to 43 Coach | Built. Typed questions work without a key (test/ask.js). With a key, tested with a fake Claude | 16 tools |
| 44 Preferences | Built | Does not learn from past decisions |
| 45 90-Minute Club | Built | |
| 46 Floor and ceiling | Built | In player profiles and rankings |
| 47 to 50 Swings, regression, roles, audit | Built | Roles are inferred from match data |
| 51 Rotation | Built | |
| 52 Prices | Built, tested | Checked about twice an hour and after each nightly change. FPL's own meter for what is next. No push alerts |
| 53 Deadline alerts | Partial | Shown on Home. No push notifications |
| 54 Mini-leagues | Built | Any public classic league by ID, up to its top 50, with live totals, places gained and who captains whom. Up to 20 rivals with win chances |
| Team import by FPL ID | Built | Squad, captain, bench, chips, bank, free transfers and purchase prices. Updates itself after each deadline. Transfers made since the deadline are private, so they're confirmed by hand |
| Live match days | Built | Points, running bonus, automatic subs, projected finish, top 1,000 comparison. Scoring matches the simulator on 1,200 random cases. Live overall rank is not available |
| Reminders | Partial | Calendar subscription with alerts. Push notifications need a server |
| Team rating, watchlist, player search, undo | Built | Rating: 50 is the most-owned squad, 100 the best affordable one by our forecast |
| 55 to 57 Locked advice and review | Built, tested | First real review comes after GW19 |
| 58 Model tests | Built | One full season for tuning, half a season for testing |
| 59 to 61 Sources and freshness | Built | |
| 66 to 68 Security and privacy | Built, tested | Export and delete included |
| 71 Acceptance A to P | Passing | 34 tests. I, K, O and P check the code and data, not a live outage |

## Next, in order

1. Check the installed app on a real iPhone and import a real team ID.
2. Review GW19 advice against results, and fix the clean-sheet bias if it lasts.
3. Cup and European matches, to catch rotation.
4. Mini-league import.
5. Deadline notifications, which need a small database.
6. Season rollover for 2027/28.
