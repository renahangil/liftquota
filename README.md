![LiftQuota — Who should your campaign reach?](assets/brand/readme-banner.svg)

# LiftQuota

Compare audience selection strategies at the same reach quota.

LiftQuota is a causal machine learning project about campaign targeting. With the same number of people eligible for contact and the same contact quota, how do random selection, propensity scoring and uplift modeling compare?

The demo shows selected rows, overlap and observed visit rates by assignment arm in the Criteo v2.1 holdout. Causal policy value remains inconclusive. The synthetic scenario explores hypothetical costs and ROI.

Open the [LiftQuota app](https://liftquota.streamlit.app/) or follow the [online validation walkthrough (Português)](docs/roteiro-teste-online.md) for sample inputs and expected results.

Install the app dependencies with `python -m pip install -r requirements.txt` and launch with `python -m streamlit run streamlit_app.py`.

[View the interface design preview](assets/brand/streamlit-preview.svg) · [Visual identity and assets](assets/brand/README.md)

The packaged Parquet contains aggregate counts from the corrected Criteo Uplift Modeling Dataset v2.1 by Criteo AI Lab, distributed for noncommercial use. The dataset is credited to Diemert, Betlei, Renaudin and Amini (2018). [Dataset and attribution](https://ailab.criteo.com/criteo-uplift-prediction-dataset/) · [Data license (CC BY-NC-SA 4.0)](https://creativecommons.org/licenses/by-nc-sa/4.0/)

[Initial experiment contract](docs/experiment-contract.md) · [Release data and attribution](release/README.md) · [Offline data ingestion](docs/ingestion.md) · [Code license (GPL-3.0-only)](LICENSE)
