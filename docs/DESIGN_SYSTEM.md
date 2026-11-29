# EvoCiv design system

## Design intent

A precise scientific workstation with a distinctive architectural campus.
Avoid decorative sci-fi dashboards, oversized marketing headings, arbitrary
glows, and a separate card for every data point. Research evidence should be
more prominent than ornament.

References consulted:
- Apple Human Interface Guidelines: https://developer.apple.com/design/human-interface-guidelines/designing-for-macos/
- Apple layout: https://developer.apple.com/design/human-interface-guidelines/layout
- Apple toolbars: https://developer.apple.com/design/human-interface-guidelines/toolbars
- Linear design refresh: https://linear.app/now/behind-the-latest-design-refresh
- Raycast interaction design: https://www.raycast.com/blog/a-fresh-look-and-feel

These are design references, not copied assets or endorsements.

## Foundation

The SwiftUI EvoDesign tokens specify near-neutral graphite canvas, sidebar,
surface and elevated surface; soft periwinkle is the primary action accent.
Reserve saturated district colors for the campus and semantic green/orange for
recorded status. Native system typography, compact navigation, clear
separation between labels and values, tabular numerals for metrics, and
small-radius surfaces form the common visual language. The original geometric
EvoMark appears in the application and generated macOS icon.

## Interaction

- Group navigation into Workspace, Research and Network, with Settings separate.
- Cmd+K opens quick navigation; Return opens the first matching page.
- Cmd+N opens experiment controls (does not start a job).
- Cmd+R refreshes local evidence.
- Select an architectural district to reveal the assigned research identity
  and actions. The map illustrates roles, never fictitious activity.
- The experiment studio places protocol selection beside configuration when
  space permits. The evidence browser adds a searchable report list beside
  details. Both fall back to vertical layout on narrower windows.
- Model-generated text, scientific results, and imported unverified evidence
  remain distinct. No research protocol or checkpoint promotion gate changes.

## Physical Mac acceptance checks (not replaced by CI)

Check the actual app at 1000x680 and 1360x880 or larger. Confirm no clipped
campus labels, sensible vertical fallback, readable charts and long IDs,
usable scroll views, selected/hover/focus states, keyboard search and
navigation, setup flow, citizen profiles, local workspace changes, and
legible failure/empty states. Test VoiceOver and increased contrast, and
confirm the application icon in Finder and Dock. Capture screenshots of
Civilization, Research, Benchmarks, and model console to guide final visual
review. macOS CI establishes compilation and installed-runtime contracts,
not pixel-level visual quality or accessibility conformance.
