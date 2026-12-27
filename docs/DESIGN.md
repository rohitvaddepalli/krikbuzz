# Krikbuzz Live — Product UI / UX Design Specification

**Version:** 1.0  
**Design direction:** Premium live-cricket companion  
**Primary experience:** Mobile-first live match centre  
**Audience:** Cricket fans following a match in real time

## 1. Design goals

Krikbuzz Live should make the current state of a cricket match understandable within a few seconds. The scoreboard and latest delivery are the visual priority. Predictions, fan chat and AI assistance should be easy to reach without competing with the score.

Design for:
1. **Live clarity:** score, wickets, overs, run rate and match state are immediately visible.
2. **Fast scanning:** use strong hierarchy, concise labels and consistent cricket notation.
3. **Low-friction interaction:** fans can predict, chat and ask questions with minimal navigation.
4. **Trust:** distinguish verified match facts from AI-generated commentary or estimates.
5. **Resilience:** show connection and stale-data states instead of silently presenting outdated information.
6. **Mobile first:** the core experience must work on narrow screens before desktop enhancements are added.

## 2. Visual direction

### Brand personality

- Energetic, focused and modern.
- Sports editorial rather than casino or fantasy-betting visual language.
- Dark interface to reduce glare during long live-match sessions.
- Bright accent color reserved for live status and important actions.
- Clear neutral surfaces for data-heavy content.

### Color tokens

| Token | Suggested value | Use |
|---|---|---|
| `--bg` | `#0B1014` | Main page background |
| `--surface` | `#121A20` | Cards and primary panels |
| `--surface-raised` | `#1A252D` | Popovers, selected panels |
| `--border` | `#293640` | Dividers and card outlines |
| `--text-primary` | `#F4F7F8` | Main text |
| `--text-secondary` | `#A6B3BC` | Supporting text |
| `--accent` | `#B7F34A` | Live indicator and primary action |
| `--accent-strong` | `#8FCB25` | Hover/pressed accent |
| `--danger` | `#FF626D` | Wicket, error and destructive states |
| `--warning` | `#F5BD55` | Caution and pending states |
| `--info` | `#70B8FF` | Informational labels |

Check contrast for every foreground/background pairing. Do not use color as the only way to communicate a wicket, error, selected prediction or connection state; pair it with text or an icon.

### Typography

Use **Inter** or a similar highly legible sans-serif:
- Page title: 24–28 px desktop, 22–24 px mobile, semibold.
- Match score: 36–48 px, bold, tabular numerals.
- Section title: 16–18 px, semibold.
- Body: 14–16 px.
- Metadata: 12–13 px, never too low contrast.
- Score and over figures should use tabular numerals to avoid shifting during updates.

Use one font family and a small, consistent type scale. Avoid decorative display fonts for live statistics.

### Shape, spacing and elevation

- 8 px base spacing scale.
- Card radius: 12–16 px.
- Buttons and inputs: 10–12 px radius.
- Borders are subtle; reserve shadows for overlays and floating panels.
- Use compact spacing inside scorecards but generous separation between major sections.
- Avoid excessive gradients, glass effects and constant animation.

## 3. Information architecture

Primary navigation:
- **Live** — match centre and live feed.
- **Matches** — current and recent matches.
- **Leaderboard** — prediction standings.
- **Profile** — account and preferences.

Within a match centre, use a compact tab/navigation row:
- Overview
- Scorecard
- Predictions
- Chat

The Ask the Match assistant should be available as a persistent but unobtrusive action, such as a floating button on mobile and a side panel on wide screens.

## 4. Main live match screen

### Desktop layout

```text
┌─────────────────────────────────────────────────────────────────────┐
│ KRikbuzz Live     Live   Matches   Leaderboard           Profile    │
├─────────────────────────────────────────────────────────────────────┤
│ INTERNATIONAL • MATCH TITLE                         LIVE ●           │
│                                                                     │
│  TEAM A                 156/4             TEAM B                     │
│  18.2 overs             CRR 8.50          Target 191                 │
│  Batter 1  42* (25)     Required RR 7.50   Bowler  2/28               │
│  Batter 2  18* (11)     Need 35 from 28    Partnership 41 (22)      │
├───────────────────────────────────────────────┬─────────────────────┤
│ OVER / BALL FEED                              │ ASK THE MATCH        │
│ 18.1  1 run                                    │ Ask about the chase  │
│ 18.2  FOUR                                     │ [Type a question]   │
│ Commentary / delivery details                 │ [Ask]               │
│                                               ├─────────────────────┤
│ PREDICT THIS OVER                             │ MATCH SNAPSHOT      │
│ [0–5]       [6–10]       [11+]                │ Required rate, etc. │
├───────────────────────────────────────────────┴─────────────────────┤
│ FAN CHAT                                                             │
│ messages...                                      [Write a message]   │
└─────────────────────────────────────────────────────────────────────┘
```

The diagram is a layout guide, not a requirement to reproduce exact pixel positions. Keep the main score and ball feed dominant. Side panels may collapse below the feed at medium widths.

### Mobile layout

```text
┌──────────────────────────────┐
│ KRikbuzz Live       LIVE ●   │
├──────────────────────────────┤
│ TEAM A             156/4     │
│ 18.2 overs       CRR 8.50    │
│                              │
│ TEAM B             Target 191│
│ Need 35 from 28              │
│ Required RR 7.50             │
├──────────────────────────────┤
│ Overview  Scorecard  Predict │
├──────────────────────────────┤
│ CURRENT OVER                 │
│ 18.1  1    18.2  4            │
├──────────────────────────────┤
│ BALL-BY-BALL                 │
│ 18.2  FOUR                   │
│ Commentary text...           │
│ 18.1  1 run                  │
├──────────────────────────────┤
│ PREDICT THIS OVER            │
│ [0–5] [6–10] [11+]           │
├──────────────────────────────┤
│ FAN CHAT                     │
│ messages...                  │
│ [Message...]          [Send] │
├──────────────────────────────┤
│ Ask the Match                │
└──────────────────────────────┘
```

On mobile, stack content vertically. Do not force a desktop two-column layout into a narrow viewport. Keep the main score visible near the top and make secondary modules collapsible if page length becomes excessive.

## 5. Core components

### 5.1 Match header

Display:
- competition / match label;
- team names and optional crests;
- innings and match status;
- live badge only while the match is actually live;
- scheduled or completed state where applicable.

Do not show a fake LIVE indicator when the simulator is paused or the feed is stale. Show “Reconnecting” or “Last updated …” when appropriate.

### 5.2 Scoreboard card

Primary fields:
- batting team score and wickets;
- overs in cricket notation;
- current run rate;
- target and runs required (when chasing);
- balls remaining;
- required run rate (when chasing);
- current batters and bowler when available.

Use a large score number and smaller supporting metrics. Use tabular numerals. Make wicket information explicit as `4 wickets` or `156/4`, not only a red color treatment.

### 5.3 Current-over strip

Show each delivery as a compact token:
- runs;
- `W` for wicket;
- `Wd` for wide;
- `Nb` for no-ball;
- other extras as defined by the API.

The strip is a visual summary. The full delivery feed remains the source for detailed information. Make tokens understandable with accessible labels or tooltips.

### 5.4 Ball-by-ball feed

Each item should show:
- over and delivery notation;
- result label;
- batter runs and extras where relevant;
- wicket details if applicable;
- commentary when available.

Newest delivery should be easy to locate. Use a restrained highlight for a newly received event; avoid large flashes or disruptive auto-scrolling. If the user has scrolled up, do not force the feed back to the bottom.

### 5.5 Prediction panel

Show:
- target over;
- three buckets: `0–5`, `6–10`, `11+`;
- selected state;
- lock status and deadline;
- submission confirmation;
- result and points after settlement.

Once the over starts, disable the choices and explain why. If a prediction has already been submitted, show the saved choice rather than allowing a second selection.

### 5.6 Leaderboard

Show rank, display name, points and movement if movement data is available. Visually distinguish the current user without hiding other rows. On mobile, use a compact list rather than a wide table.

### 5.7 Fan chat

- Message list with readable line length.
- Clear author and timestamp.
- Composer fixed near the bottom of the chat panel, but never covering content.
- Sending, rate-limited, blocked and failed states.
- Show a concise explanation when a message is rejected by moderation.
- Avoid rendering untrusted user content as HTML.

### 5.8 Ask the Match

- Label it clearly as AI assistance.
- Offer example prompts such as “How many runs are needed?” and “Who is batting?”
- Show a loading state while the answer is generated.
- Keep answers short, grounded in stored match data and attributable to current match state.
- When the answer is not supported by available data, say so rather than guessing.
- Never visually present generated commentary as an official score or verified statistic.

## 6. Interaction behavior

| Interaction | Expected behavior |
|---|---|
| New ball arrives | Update score and feed from the server event; use a subtle highlight |
| WebSocket disconnects | Show reconnecting state; preserve current content and last sequence |
| Event gap detected | Fetch missing balls through REST, apply in order, then resume live |
| Prediction selected | Show selected state; submit once; display confirmation |
| Prediction window closes | Disable controls and show “Prediction locked” |
| Chat send | Disable duplicate submission while pending; show moderation/rate-limit response |
| Ask the Match | Show progress, answer or a recoverable error |
| Match history unavailable | Show a useful empty state and retry action |

## 7. Responsive breakpoints

Use CSS breakpoints as implementation starting points, not device detection:

| Range | Layout |
|---|---|
| `< 640 px` | Single column, compact header, stacked modules |
| `640–1023 px` | Single main column with optional compact secondary panels |
| `>= 1024 px` | Main feed plus secondary sidebar |
| `>= 1280 px` | Wider content container; maintain readable line lengths |

Avoid horizontal scrolling for the main page. Tables such as detailed scorecards may use a contained horizontal scroll region when absolutely necessary.

## 8. Accessibility requirements

- Use semantic landmarks: header, nav, main, section and footer.
- All controls must work with keyboard input.
- Provide visible focus indicators.
- Use accessible labels for icon-only buttons.
- Maintain readable contrast and scalable text.
- Announce important live updates through a restrained `aria-live` region; do not announce every decorative animation or every feed item in a way that overwhelms screen-reader users.
- Respect `prefers-reduced-motion`.
- Do not rely on color alone for wickets, errors, selection or connection state.
- Use proper heading order and descriptive button text.

## 9. Loading, empty and error states

Design these states before polishing the happy path:

- **Initial load:** skeleton scoreboard and feed placeholders.
- **No match:** explain that no match is currently available and provide navigation to matches.
- **No balls yet:** show match status and waiting message.
- **Disconnected:** persistent but non-blocking reconnect banner.
- **Stale feed:** show last successful update time.
- **API error:** concise explanation and retry action.
- **AI unavailable:** keep the match centre functional and offer a retry for AI-only features.
- **Chat blocked:** explain that the message did not pass moderation without echoing harmful content unnecessarily.
- **Prediction closed:** show the lock reason and, if available, the settled result.

## 10. Motion and feedback

Use motion only to communicate state:
- short score-change emphasis;
- subtle new-ball highlight;
- small success feedback after a prediction is saved;
- loading indicator for AI requests;
- smooth but restrained panel transitions.

Avoid continuously pulsing elements, animated backgrounds, confetti on routine events or large layout shifts. Respect reduced-motion preferences.

## 11. Frontend component structure

Suggested structure:

```text
src/
  app/
    App.tsx
    router.tsx
    providers.tsx
  components/
    layout/
      AppHeader.tsx
      BottomNavigation.tsx
      PageContainer.tsx
    match/
      MatchHeader.tsx
      ScoreboardCard.tsx
      MatchMetrics.tsx
      CurrentOverStrip.tsx
      BallFeed.tsx
      BallFeedItem.tsx
      ScorecardTable.tsx
    predictions/
      PredictionPanel.tsx
      PredictionBucketButton.tsx
      Leaderboard.tsx
    chat/
      FanChatPanel.tsx
      ChatMessage.tsx
      ChatComposer.tsx
    assistant/
      AskMatchPanel.tsx
      AssistantAnswer.tsx
    feedback/
      ConnectionStatus.tsx
      ErrorState.tsx
      EmptyState.tsx
      LoadingSkeleton.tsx
  features/
    auth/
    matches/
    predictions/
    chat/
    ask-match/
  hooks/
    useMatchSocket.ts
    useMatchSnapshot.ts
  lib/
    api-client.ts
    query-client.ts
    websocket.ts
    format-cricket.ts
  styles/
    globals.css
```

Keep reusable presentation components separate from feature-level data fetching. The WebSocket hook should own connection lifecycle and sequence recovery; individual display components should receive typed state through props.

## 12. Design acceptance checklist

- [ ] A fan can identify the teams, score, wickets and overs within a few seconds.
- [ ] The live status reflects actual connection and match state.
- [ ] New deliveries appear in order without duplicate entries.
- [ ] The mobile screen works at 360 px width without page-level horizontal scrolling.
- [ ] Prediction choices have clear selected, submitted and locked states.
- [ ] Chat has pending, rejected, rate-limited and failed states.
- [ ] Ask the Match is visibly AI-generated and handles unavailable/unknown data.
- [ ] Keyboard focus is visible and all primary actions are operable without a pointer.
- [ ] Reduced-motion preference is respected.
- [ ] Loading, empty and error states are implemented, not left as blank screens.

## 13. Design references

- [React documentation](https://react.dev/)
- [Tailwind CSS documentation](https://tailwindcss.com/docs)
- [shadcn/ui documentation](https://ui.shadcn.com/docs)
- [Radix UI accessibility primitives](https://www.radix-ui.com/primitives)
- [Lucide icon library](https://lucide.dev/)
- [WCAG 2.2 guidelines](https://www.w3.org/TR/WCAG22/)
