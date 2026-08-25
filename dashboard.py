"""Interactive Streamlit dashboard for the clinical-trial analysis."""
import sqlite3
from pathlib import Path
import streamlit as st
from load_data import DATABASE

st.set_page_config(page_title="Loblaw Bio | Immune Cell Analysis", layout="wide")
st.title("Loblaw Bio — Immune Cell Analysis")
if not Path(DATABASE).exists():
    st.error("Database not found. Run `make pipeline` first."); st.stop()
with sqlite3.connect(DATABASE) as conn:
    cur=conn.execute("SELECT * FROM sample_population_summary")
    data=[dict(zip([d[0] for d in cur.description],r)) for r in cur.fetchall()]
values=lambda key: sorted({r[key] for r in data if r[key] is not None})
st.sidebar.header("Filters")
indications=st.sidebar.multiselect("Indication",values("indication"),default=["melanoma"])
treatments=st.sidebar.multiselect("Treatment",values("treatment"),default=["miraclib"])
types=st.sidebar.multiselect("Sample type",values("sample_type"),default=["PBMC"])
filtered=[r for r in data if r['indication'] in indications and r['treatment'] in treatments and r['sample_type'] in types]
st.subheader("Cell-population frequencies")
st.caption(f"{len({r['sample'] for r in filtered}):,} samples currently selected")
st.image(str(Path(__file__).parent / "outputs" / "responder_vs_nonresponder_boxplot.svg"), caption="Required melanoma PBMC miraclib responder comparison")
st.subheader("Per-sample summary")
st.dataframe([{k:r[k] for k in ('sample','total_count','population','count','percentage','project','subject','response')} for r in filtered],use_container_width=True,hide_index=True)
baseline=[r for r in data if r['indication'].lower()=='melanoma' and r['treatment']=='miraclib' and r['sample_type']=='PBMC' and r['time_from_treatment_start']==0]
unique={r['sample']:r for r in baseline}; baseline=list(unique.values())
st.subheader("Baseline melanoma PBMC samples treated with miraclib")
c1,c2,c3=st.columns(3); c1.metric("Baseline samples",len(baseline)); c2.metric("Responding subjects",len({r['subject'] for r in baseline if r['response']=='yes'})); c3.metric("Non-responding subjects",len({r['subject'] for r in baseline if r['response']=='no'}))
st.dataframe([{k:r[k] for k in ('sample','project','subject','response','gender')} for r in baseline],use_container_width=True,hide_index=True)
