import streamlit as st
import time
import datetime
import tempfile
import os
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()


def check_api_keys():
    openai_key = os.getenv("OPENAI_API_KEY")
    groq_key = os.getenv("GROQ_API_KEY")
    return openai_key is not None or groq_key is not None


# Constants
APP_VERSION = "v2.0.0-Enhanced"

# Grant templates (kept for future Standard mode; not used in this repo flow)
GRANT_TEMPLATES = {
    "Research Grant": {
        "description": "Academic or scientific research funding application",
        "sections": ["Executive Summary", "Research Background", "Methodology", "Expected Outcomes", "Budget", "Timeline"],
        "prompt": "A research grant for academic or scientific investigation",
    },
    "Non-Profit Program": {
        "description": "Funding for non-profit organization programs",
        "sections": ["Organization Overview", "Program Description", "Community Impact", "Sustainability Plan", "Budget", "Evaluation Metrics"],
        "prompt": "A non-profit program grant focused on community impact",
    },
    "Educational Initiative": {
        "description": "Funding for educational programs or institutions",
        "sections": ["Project Summary", "Educational Objectives", "Implementation Plan", "Target Population", "Budget", "Assessment Plan"],
        "prompt": "An educational initiative grant for learning programs",
    },
    "Technology Innovation": {
        "description": "Funding for technological innovation or product development",
        "sections": ["Innovation Overview", "Market Analysis", "Technical Approach", "Commercialization Plan", "Budget", "Team Qualifications"],
        "prompt": "A technology innovation grant for developing new solutions",
    },
    "Healthcare Project": {
        "description": "Funding for healthcare-related projects",
        "sections": ["Project Summary", "Healthcare Need", "Implementation Strategy", "Expected Health Outcomes", "Budget", "Evaluation Plan"],
        "prompt": "A healthcare project grant addressing medical needs",
    },
    "Custom": {
        "description": "Create a custom grant proposal structure",
        "sections": [],
        "prompt": "",
    },
}


def main():
    st.set_page_config(
        page_title="Enhanced Grant Writing Assistant",
        page_icon="📝",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.title("📝 Enhanced AI Grant Writing Assistant")
    st.subheader("Multi-Mode Grant Proposal Generation with Advanced Features")

    # Check for API keys (used only for optional agents)
    has_api_keys = check_api_keys()

    # Sidebar
    with st.sidebar:
        st.image(
            "https://img.icons8.com/fluency/96/000000/document-writer.png", width=80)
        st.title("Grant Assistant")

        # API Key Status
        if has_api_keys:
            st.success("✅ API Keys Configured")
        else:
            st.error("❌ No API Keys Found")
            st.info(
                "Add OPENAI_API_KEY or GROQ_API_KEY to your .env file if you want LLM rationales")

        # Mode selection
        app_mode = st.radio(
            "Mode", ["Grant Finder", "Features Demo", "Setup Guide"])

    # ---- Grant Finder Mode ----
    if app_mode == "Grant Finder":
        import pandas as pd
        from pathlib import Path as _Path
        from utils.grant_finder import (
            load_local_grants,
            Answers,
            ExternalOptions,
            combine_and_rank,
            search_external,
        )
        from agents.provider import get_llm

        st.write("### 🔍 Grant Finder (External/Agents)")
        st.write("Search a local dataset and optionally Grants.gov; prioritize by your org type and funding needs. LLMs are optional.")

        # Toggles
        colt1, colt2, colt3 = st.columns(3)
        with colt1:
            use_external = st.checkbox(
                "Use External Sources (Grants.gov)", value=True)
        with colt2:
            use_agents = st.checkbox(
                "Use Agents (LLM Rationales)", value=False)
        with colt3:
            provider = st.selectbox("LLM Provider", options=[
                                    "auto", "openai", "groq"], index=0)

        # Paths
        data_path = _Path("data/grants_dataset.json")
        local_exists = data_path.exists()
        if not local_exists and not use_external:
            st.error(
                "No local dataset found and external sources disabled. Enable external or add data/grants_dataset.json")
            return
        else:
            local_grants = load_local_grants(data_path) if local_exists else []
            # Build choice lists from dataset
            all_focus = sorted(
                {f for g in local_grants for f in g.focus_areas})
            all_geos = sorted(
                {geo for g in local_grants for geo in g.geographies} | {"US-National"})
            all_orgs = sorted({o for g in local_grants for o in g.org_types} | {
                              "Nonprofit", "For-profit", "Academic", "Individual"})

            with st.form("grant_finder_form"):
                colA, colB = st.columns(2)
                with colA:
                    org = st.selectbox(
                        "Organization Type",
                        options=all_orgs,
                        index=(all_orgs.index("Nonprofit")
                               if "Nonprofit" in all_orgs else 0),
                    )
                    fmin = st.number_input(
                        "Funding Min (USD)", value=50000, min_value=0, step=5000)
                    fmax = st.number_input(
                        "Funding Max (USD)", value=150000, min_value=1000, step=5000)
                    within = st.slider(
                        "Deadline within (days)", min_value=0, max_value=365, value=90)
                    topn = st.slider(
                        "Top N results", min_value=1, max_value=25, value=10)
                with colB:
                    focus = st.multiselect(
                        "Focus Areas", options=all_focus, default=all_focus[:2] if all_focus else [])
                    geos = st.multiselect(
                        "Geographies", options=all_geos, default=["US-National"])
                    kw_inc = st.text_input(
                        "Include keywords (space-separated)", value="")
                    kw_exc = st.text_input(
                        "Exclude keywords (space-separated)", value="")
                    agencies = st.text_input(
                        "Agencies include (comma-separated)", value="")
                    statuses = st.multiselect("Statuses", options=["posted", "forecasted"], default=[
                                              "posted"]) if use_external else []
                    posted_days = st.number_input(
                        "Posted within days", value=90, min_value=0) if use_external else 0
                    model = st.text_input(
                        "Model (optional)", value="") if use_agents else ""

                submitted = st.form_submit_button("Search and Prioritize")

            if submitted:
                if fmax <= fmin:
                    st.warning("Funding max should be greater than min.")
                else:
                    ans = Answers(
                        org_type=str(org),
                        funding_min=int(fmin),
                        funding_max=int(fmax),
                        focus_areas=[str(x) for x in list(focus)],
                        geographies=[str(x) for x in list(geos)],
                        deadline_within_days=int(within),
                    )

                    ext_opts = ExternalOptions(
                        use_external=bool(use_external),
                        keywords_include=[k for k in kw_inc.split() if k],
                        keywords_exclude=[k for k in kw_exc.split() if k],
                        agencies_include=[a.strip() for a in agencies.split(
                            ",") if a.strip()] or None,
                        statuses=list(statuses) if use_external else None,
                        posted_within_days=int(
                            posted_days) if use_external else None,
                        amount_min=int(fmin),
                        amount_max=int(fmax),
                    )

                    # External search
                    external = search_external(
                        ans, ext_opts) if use_external else []

                    # Combine & rank
                    ranked = combine_and_rank(
                        local_grants, external, ans, top_n=int(topn))

                    # Optional LLM rationales
                    if use_agents:
                        llm = get_llm(provider=provider, model=(model or None))
                        if llm is not None:
                            for r in ranked:
                                title = r.get("title", "")
                                ask = f"In one short sentence, explain why this opportunity could fit: '{title}'. Keep under 20 words."
                                try:
                                    out = llm.invoke(ask)
                                    r["Rationale"] = getattr(
                                        out, "content", str(out))[:200]
                                except Exception:
                                    r["Rationale"] = None
                        else:
                            for r in ranked:
                                r["Rationale"] = None

                    if not ranked:
                        st.info("No matching grants found.")
                    else:
                        # Prepare DataFrame
                        df = pd.DataFrame(
                            [
                                {
                                    "Title": r["title"],
                                    "Source": r["source"],
                                    "Amount Range": f"${r['amount_min']:,} - ${r['amount_max']:,}" if r["amount_min"] and r["amount_max"] else "N/A",
                                    "Deadline": r["deadline"] or "N/A",
                                    "Geographies": ", ".join(r["geographies"]),
                                    "Org Types": ", ".join(r["org_types"]),
                                    "Focus Areas": ", ".join(r["focus_areas"]),
                                    "Score": r["score"],
                                    **({"Rationale": r.get("Rationale")} if use_agents else {}),
                                    "Link": r["link"],
                                }
                                for r in ranked
                            ]
                        )
                        st.success(
                            f"Found {len(df)} grants. Showing top {len(df)} by score.")
                        st.dataframe(df, use_container_width=True)

                        # Download CSV
                        csv = df.to_csv(index=False).encode("utf-8")
                        st.download_button(
                            "Download CSV", csv, file_name="grant_matches.csv", mime="text/csv")

    # ---- Features Demo Mode ----
    elif app_mode == "Features Demo":
        st.write("### 🚀 Enhanced Features Overview")
        st.write("This demonstrates what the full enhanced version includes:")

        # Feature comparison
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("🧙‍♂️ Wizard Mode")
            st.write("**Step-by-step guided process:**")
            st.write("1. 📋 Project Information")
            st.write("2. 🏢 Organization Details")
            st.write("3. 🎯 Goals & Objectives")
            st.write("4. 💰 Budget & Timeline")
            st.write("5. ✨ Generate & Review")

            st.subheader("📊 Analytics Dashboard")
            st.write("**Track your proposals:**")
            st.write("- 📈 Word count trends over time")
            st.write("- 🍩 Section distribution analysis")
            st.write("- 📚 Complete proposal history")
            st.write("- 🔍 Interactive charts & metrics")

        with col2:
            st.subheader("💾 Persistent Storage")
            st.write("**Never lose your work:**")
            st.write("- 🔄 Auto-save functionality")
            st.write("- 📁 Draft management system")
            st.write("- 💾 Backup & restore")
            st.write("- 📤 Export/import all data")

            st.subheader("🧠 Enhanced AI")
            st.write("**Advanced AI integration:**")
            st.write("- 🔄 Multiple AI providers (OpenAI, Groq)")
            st.write("- 🔀 Dynamic model switching")
            st.write("- ⏱️ Real-time progress tracking")
            st.write("- ⚠️ Better error handling")

        # Show sample data visualization
        try:
            import pandas as pd
            import plotly.express as px

            st.subheader("📊 Sample Analytics")
            sample_data = pd.DataFrame(
                {
                    "Date": ["2025-07-20", "2025-07-22", "2025-07-24", "2025-07-26"],
                    "Proposal": ["Research Grant", "Non-Profit Program", "Tech Innovation", "Healthcare Project"],
                    "Word Count": [2500, 3200, 2800, 3500],
                }
            )

            fig = px.line(
                sample_data,
                x="Date",
                y="Word Count",
                hover_data=["Proposal"],
                markers=True,
                title="Word Count Trends Over Time",
            )
            st.plotly_chart(fig, use_container_width=True)

            # Pie chart for sections
            sections_data = pd.DataFrame(
                {
                    "Section": ["Executive Summary", "Problem Statement", "Methodology", "Budget", "Timeline"],
                    "Words": [300, 800, 1200, 400, 300],
                }
            )

            fig2 = px.pie(sections_data, values="Words", names="Section",
                          title="Latest Proposal Section Distribution")
            st.plotly_chart(fig2, use_container_width=True)

        except ImportError:
            st.info(
                "💡 Install plotly and pandas to see sample visualizations: pip install plotly pandas")

    # ---- Setup Guide ----
    else:
        st.write("### 🛠️ Setup Guide")

        st.subheader("1. 🔑 API Key Configuration")
        st.write("Add your API keys to the .env file in your project directory:")

        # Show current .env status
        env_path = ".env"
        if os.path.exists(env_path):
            st.success("✅ .env file found")
        else:
            st.warning("⚠️ No .env file found")

        st.code(
            """
# Create or edit .env file in your project directory
OPENAI_API_KEY=sk-your_openai_api_key_here
# OR
GROQ_API_KEY=gsk_your_groq_api_key_here

# You can use either provider or both
        """
        )

        st.subheader("2. 📦 Dependencies")
        st.write("Install required packages:")
        st.code("pip install -r requirements.txt")

        # Show what's installed
        try:
            import streamlit as st_check  # noqa: F401
            st.success("✅ Streamlit installed")
        except ImportError:
            st.error("❌ Streamlit not installed")

        try:
            import plotly  # noqa: F401
            import pandas  # noqa: F401
            st.success("✅ Enhanced features packages available")
        except ImportError:
            st.warning("⚠️ Enhanced features packages not installed")

        st.subheader("3. 🚀 Usage")
        st.code("streamlit run enhanced_grant_app_working.py")

        st.subheader("4. 📊 Comparison")
        comparison_data = {
            "Feature": ["Basic Generation", "Templates", "PDF Upload", "Export Options", "UI Design", "Error Handling"],
            "Original App": ["✓", "✓", "✓", "Word/PDF", "Basic", "Basic"],
            "Enhanced Demo": ["✓", "✓ (5 types)", "✓", "Word/PDF + Metadata", "Modern", "Improved"],
            "Full Enhanced": ["✓", "✓ (5 types)", "✓", "Word/PDF + Analytics", "Multi-mode", "Advanced"],
        }

        import pandas as pd
        df = pd.DataFrame(comparison_data)
        st.table(df)

        st.subheader("5. 🔮 Future Features")
        st.write("**Coming in future versions:**")
        st.write("- 🔄 Real-time collaboration")
        st.write("- 🌐 Grant database integration")
        st.write("- 📱 Mobile companion app")
        st.write("- 🤖 Custom AI training")


if __name__ == "__main__":
    main()
