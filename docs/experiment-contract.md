# LiftQuota FAST POC

**Status:** proposed for Phase 1 approval.

The offline demo compares three ways to select whom to target under a fixed campaign quota. The decision is which eligible rows to assign to the campaign. The initial unit of analysis is one anonymized row in Criteo v2.1. Row independence and the treatment assignment mechanism in the released sample require validation before causal evaluation.

| Item | Initial contract |
| --- | --- |
| Population | One shared, held-out eligible cohort for all three policies. The policy can use only pre-treatment information. |
| Treatment | Assignment to campaign targeting (`treatment`). Actual ad exposure (`exposure`) is downstream of assignment. |
| Outcome | Binary `visit` as the primary outcome. Assess `conversion` separately if event support is adequate. |
| Policies | Seeded random selection, visit propensity estimated among treated rows, and estimated uplift in visit probability from assignment. |
| Quota | Proposed evaluation points are 5%, 10%, and 20% of eligible rows. At each point all policies target exactly the same number of rows, rounding down. Use a fixed reproducible tie-breaker and freeze the quotas before opening the final test. |
| Cost | Assume equal cost per contact across policies. Use a user-supplied cost per contact for budget scenarios, with no assumed currency amount or ROI in the comparison. |
| Metric | If identified, report incremental visits per 1,000 eligible rows versus assigning nobody, and differences versus random selection at the same quota, with uncertainty intervals. |

The Criteo source describes non-uniform subsampling. Any Criteo estimate applies to the supported benchmark population. Phase 3 will decide whether the evidence supports policy value estimation or only a comparison of rankings. Synthetic fixtures with known effects support pipeline verification. A real campaign requires a separately approved controlled pilot.

## Attribution and release

- Original LiftQuota source code is proposed for GPL-3.0-only. See the [full license](../LICENSE).
- The Criteo dataset terms are CC BY-NC-SA 4.0. Cite Diemert, Betlei, Renaudin, and Amini, *A Large Scale Benchmark for Uplift Modeling*, AdKDD and TargetAd Workshop, 2018. Review the terms and publishability of each derived aggregate before distribution. [Criteo dataset, terms, and erratum](https://ailab.criteo.com/criteo-uplift-prediction-dataset/)
- Streamlit is Apache-2.0. Preserve the licenses and notices of third-party dependencies in distributions where they apply. Review the actual dependency set as the runtime and training manifests are validated. [Streamlit license](https://github.com/streamlit/streamlit/blob/develop/LICENSE)
- The checked-in LiftQuota artwork and preview are documented in the [brand guide](../assets/brand/README.md). Usage rights for standalone redistribution of the artwork remain to be confirmed with the owner.
- The proposed demo stores data and models locally and uses zero Neon storage. The Streamlit release uses synthetic scenarios and aggregates approved for distribution.

## Documentation updates and product releases

README-only changes use the normal pull request and CI checks. Merging a README update to `main` does not require a version bump, a tag, or a GitHub Release. The `liftquota-ci` job validates the change and the integrated branch without publishing a release. Product releases require a separate, explicitly approved publication step. Streamlit Cloud follows `main` independently of GitHub Releases.
