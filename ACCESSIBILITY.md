# LiftQuota accessibility

The benchmark and synthetic scenario have labeled controls and visible instructions. The benchmark tables provide the values shown in the chart. Keyboard navigation and visible focus on the language selector were checked in the preview and the published app. Assistive technology testing is planned for the next release. [Online validation walkthrough](docs/roteiro-teste-online.md)

## Priorities for the next release

| Area | Planned improvement | How to verify |
| --- | --- | --- |
| Keyboard and focus | Review focus order across the language, view, quota, and simulator controls. Keep focus visible after state changes. | Navigate both views with Tab and Shift+Tab. Change the language and quota with the keyboard. Check that controls remain unobscured and focus stays in a predictable place. |
| Language and accessible names | Expose the selected language to screen readers where the platform supports it. Review benchmark and simulator labels, units, and instructions in English, Brazilian Portuguese, and Spanish. | Change languages with a screen reader active. Verify pronunciation, quota formatting, simulator units, and retention of selections. Record built-in controls that retain the platform language. |
| Results and status messages | Make changes to quota, results, and data source perceptible, especially when the app falls back to Parquet or the total cost is zero. | Change the quota, simulate a database outage in the preview, and set the cost to zero. Check that the relevant message is announced or appears in the reading order near the affected control or result. |
| Tables and charts | Review headers, group names, units, and consistency between tables and the chart. Use labels that distinguish control and treatment. | Read one visit rate and one overlap value with a screen reader using only the tables. Check the numerator, denominator, and percentage against the published walkthrough. |
| Contrast and zoom | Measure contrast for text, controls, focus indicators, and essential chart elements in light and dark themes. Review the layout at narrow widths and with zoom. | Test at 200% zoom and at a viewport width of 320 CSS pixels. Check that text and controls remain legible. If a table requires horizontal scrolling, confirm its columns are reachable without scrolling the entire page horizontally. |

## Planned validation

- Run the benchmark and simulator scenarios with keyboard-only navigation and with NVDA on Windows in Firefox and Chrome. Add VoiceOver testing in Safari when an environment is available.
- Repeat language, navigation, and results checks in the Streamlit Cloud preview and after deployment. Record the browser, assistive technology, language, scenario, observed outcome, and platform limitations.
- Use WCAG 2.2 Level AA to prioritize fixes and document the results of each user journey. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

## Reporting an accessibility barrier

Include the language, browser, device or assistive technology, the step where the issue occurred, and what you observed. For the benchmark, include the selected quota. For the simulator, include the inputs you used. [LiftQuota issues](https://github.com/renahangil/liftquota/issues)
