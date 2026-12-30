"""Streamlit frontend for the Multi-Agent Job Application System."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.agents.skill_catalog import extract_skills_from_text
from src.config.settings import build_settings, get_settings
from src.database.repository import VALID_APPLICATION_STATUSES, JobApplicationRepository
from src.models.schemas import ApplicationRecord, CandidateProfile, JobTargetInput
from src.services.pipeline_service import ApplicationPipelineService
from src.ui.components import (
    render_3d_score_card,
    render_animated_pipeline_flow,
    render_citation_cards,
    render_hero_3d_banner,
    render_skill_pills,
    render_validation_summary_card,
)
from src.ui.styles import inject_custom_styles
from src.utils.pdf_parser import extract_text_from_upload
from src.utils.privacy import mask_email

st.set_page_config(
    page_title="Multi-Agent Job Application Studio",
    page_icon="compass",
    layout="wide",
)


def _init_session_state() -> None:
    defaults = {
        "resume_text_input": "",
        "skills_text_input": "",
        "resume_filename": None,
        "latest_output": None,
        "last_selected_candidate_id": 0,
        "candidate_name_input": "",
        "candidate_email_input": "",
        "candidate_location_input": "",
        "candidate_headline_input": "",
        "candidate_years_input": 3.0,
        "job_company_input": "",
        "job_title_input": "",
        "job_url_input": "",
        "job_location_input": "",
        "job_description_input": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _populate_demo_inputs() -> None:
    st.session_state["candidate_name_input"] = "Alex Rivera"
    st.session_state["candidate_email_input"] = "alex.rivera@example.com"
    st.session_state["candidate_location_input"] = "Austin, TX"
    st.session_state["candidate_headline_input"] = "Senior Python & AI Engineer"
    st.session_state["candidate_years_input"] = 5.0
    st.session_state["skills_text_input"] = (
        "Python, LangGraph, LangChain, FastAPI, SQL, Docker, pytest"
    )
    st.session_state["resume_text_input"] = (
        "Alex Rivera — Senior Python & AI Engineer with 5 years of production experience.\n"
        "- Built multi-agent LLM workflows using LangGraph, LangChain, and OpenAI.\n"
        "- Designed FastAPI microservices backed by PostgreSQL and SQLite.\n"
        "- Maintained automated pytest suites, Docker containers, and CI/CD pipelines."
    )
    st.session_state["job_company_input"] = "Stripe"
    st.session_state["job_title_input"] = "Senior AI Platform Engineer"
    st.session_state["job_location_input"] = "Remote"
    st.session_state["job_description_input"] = (
        "Stripe is looking for a Senior AI Platform Engineer with 4+ years of Python experience.\n"
        "- Architect reliable LLM agent workflows with LangGraph and LangChain.\n"
        "- Build high-throughput APIs using FastAPI, SQL, and Docker.\n"
        "- Preferred: automated testing with pytest and Streamlit internal tooling."
    )


def _render_sidebar() -> tuple[bool, bool, str, int]:
    base_settings = get_settings()
    st.sidebar.markdown("### Workspace Controls")

    force_mock = st.sidebar.toggle(
        "Force Mock Mode",
        value=base_settings.use_mock_mode,
        help="Run deterministically without calling external OpenAI or Search APIs.",
    )
    mask_pii = st.sidebar.toggle(
        "Mask PII for AI Calls",
        value=base_settings.mask_pii_for_llm,
        help="Automatically redact SSN, email, phone, and street addresses before AI processing.",
    )
    tone = st.sidebar.selectbox(
        "Writing Voice",
        options=["professional", "enthusiastic", "concise"],
        index=0,
    )
    max_revisions = st.sidebar.slider(
        "Validator Auto-Revision Loops",
        min_value=0,
        max_value=2,
        value=1,
    )

    runtime_settings = build_settings(use_mock_mode=force_mock, mask_pii_for_llm=mask_pii)

    st.sidebar.divider()
    st.sidebar.markdown("### Connected Services")
    st.sidebar.caption(
        f"**LLM Engine:** {'Mock Mode (Deterministic)' if runtime_settings.is_llm_mock_mode else f'OpenAI ({runtime_settings.openai_model})'}"
    )
    st.sidebar.caption(f"**Web Research:** {runtime_settings.active_search_provider.upper()}")
    st.sidebar.caption(f"**Database:** `{runtime_settings.resolved_database_path.name}`")

    for notice in runtime_settings.missing_credentials_notice():
        st.sidebar.info(notice)

    st.sidebar.warning(
        "Manual Review Policy: Automatic job application submission is disabled. "
        "Review and customize every draft before applying."
    )
    return force_mock, mask_pii, tone, max_revisions


def _render_pipeline_tab(
    service: ApplicationPipelineService,
    repo: JobApplicationRepository,
    tone: str,
    max_revisions: int,
) -> None:
    latest_output = st.session_state.get("latest_output")
    completed_steps = latest_output.state.get("completed_steps", []) if latest_output else []
    pipeline_status = latest_output.state.get("status", "Ready") if latest_output else "Ready"

    render_animated_pipeline_flow(completed_steps=completed_steps, status=pipeline_status)

    action_col1, action_col2 = st.columns([3, 1])
    with action_col1:
        st.caption("Upload a resume or load a saved profile, describe your target role, and launch all four agents.")
    with action_col2:
        if st.button("Fill Sample Profile & Role", key="fill_demo_btn", use_container_width=True):
            _populate_demo_inputs()
            st.rerun()

    col_left, col_right = st.columns(2, gap="large")

    with col_left:
        with st.container(border=True):
            st.subheader("1. Candidate Profile")
            saved_candidates = repo.list_candidates()
            candidate_options = {0: "Create New Candidate Profile"}
            for cand in saved_candidates:
                assert cand.id is not None
                candidate_options[cand.id] = f"#{cand.id} — {cand.full_name} ({mask_email(cand.email)})"

            selected_id = st.selectbox(
                "Load Saved Profile",
                options=list(candidate_options.keys()),
                format_func=lambda cid: candidate_options[cid],
                key="saved_candidate_select",
            )

            if selected_id != st.session_state["last_selected_candidate_id"]:
                st.session_state["last_selected_candidate_id"] = selected_id
                loaded = repo.get_candidate(selected_id) if selected_id else None
                if loaded:
                    st.session_state["candidate_name_input"] = loaded.full_name
                    st.session_state["candidate_email_input"] = loaded.email or ""
                    st.session_state["candidate_location_input"] = loaded.location or ""
                    st.session_state["candidate_headline_input"] = loaded.headline
                    st.session_state["candidate_years_input"] = float(loaded.years_experience)
                    st.session_state["skills_text_input"] = ", ".join(loaded.skills)
                    st.session_state["resume_text_input"] = loaded.resume_text
                    st.session_state["resume_filename"] = loaded.resume_filename
                else:
                    st.session_state["resume_text_input"] = ""
                    st.session_state["skills_text_input"] = ""
                    st.session_state["resume_filename"] = None

            loaded_candidate: CandidateProfile | None = (
                repo.get_candidate(selected_id) if selected_id else None
            )

            uploaded_file = st.file_uploader(
                "Drop Resume Here (PDF, TXT, or MD)",
                type=["pdf", "txt", "md"],
                key="resume_file_uploader",
            )
            if uploaded_file is not None:
                try:
                    parsed = extract_text_from_upload(uploaded_file.name, uploaded_file.getvalue())
                    st.session_state["resume_text_input"] = parsed.text
                    st.session_state["resume_filename"] = uploaded_file.name
                    if parsed.detected_skills:
                        st.session_state["skills_text_input"] = ", ".join(parsed.detected_skills)
                    st.success(
                        f"Extracted {len(parsed.text)} characters from {uploaded_file.name} "
                        f"({parsed.page_count} page(s))."
                    )
                except Exception as exc:
                    st.error(f"Resume parsing error: {exc}")

            full_name = st.text_input(
                "Full Name *",
                key="candidate_name_input",
                placeholder="Alex Rivera",
            )
            c1, c2 = st.columns(2)
            with c1:
                email = st.text_input(
                    "Email (Masked in UI)",
                    key="candidate_email_input",
                    placeholder="alex@example.com",
                )
                years_exp = st.number_input(
                    "Years of Experience",
                    min_value=0.0,
                    max_value=60.0,
                    step=0.5,
                    key="candidate_years_input",
                )
            with c2:
                location = st.text_input(
                    "Location",
                    key="candidate_location_input",
                    placeholder="Remote / Austin, TX",
                )
                headline = st.text_input(
                    "Headline",
                    key="candidate_headline_input",
                    placeholder="Senior Python & AI Engineer",
                )

            skills_raw = st.text_input(
                "Core Skills (comma-separated)",
                key="skills_text_input",
                placeholder="Python, LangGraph, LangChain, FastAPI, SQL, Docker",
            )
            resume_text = st.text_area(
                "Resume Content *",
                key="resume_text_input",
                height=190,
                placeholder="Paste resume details or upload a PDF above...",
            )

    with col_right:
        with st.container(border=True):
            st.subheader("2. Target Role")
            company_name = st.text_input(
                "Company Name *",
                key="job_company_input",
                placeholder="Stripe",
            )
            job_title = st.text_input(
                "Job Title *",
                key="job_title_input",
                placeholder="Senior AI Platform Engineer",
            )
            job_url = st.text_input(
                "Job Posting URL (Optional)",
                key="job_url_input",
                placeholder="https://example.com/careers/role",
            )
            job_location = st.text_input(
                "Role Location (Optional)",
                key="job_location_input",
                placeholder="Remote",
            )
            job_description = st.text_area(
                "Job Description (Optional — leave blank to rely on Search API research)",
                key="job_description_input",
                height=265,
                placeholder="Paste responsibilities, required skills, and preferred qualifications...",
            )

            run_clicked = st.button(
                "Run Multi-Agent Application Pipeline",
                key="run_pipeline_btn",
                type="primary",
                use_container_width=True,
            )

    if run_clicked:
        try:
            explicit_skills = [s.strip() for s in skills_raw.split(",") if s.strip()]
            if not explicit_skills and resume_text.strip():
                explicit_skills = extract_skills_from_text(resume_text)

            candidate_obj = CandidateProfile(
                id=(
                    loaded_candidate.id
                    if loaded_candidate and resume_text == loaded_candidate.resume_text
                    else None
                ),
                full_name=full_name,
                email=email or None,
                location=location or None,
                headline=headline,
                years_experience=years_exp,
                skills=explicit_skills,
                resume_text=resume_text,
                resume_filename=st.session_state.get("resume_filename"),
            )
            job_obj = JobTargetInput(
                company_name=company_name,
                job_title=job_title,
                job_url=job_url or None,
                location=job_location or None,
                job_description=job_description,
            )

            with st.spinner("Agents collaborating: Privacy -> Research -> Matcher -> Writer -> Validator..."):
                output = service.execute_and_persist(
                    candidate=candidate_obj,
                    job_target=job_obj,
                    tone=tone,
                    max_revisions=max_revisions,
                )
            st.session_state["latest_output"] = output

            if output.state.get("errors"):
                st.error("Pipeline encountered errors: " + "; ".join(output.state["errors"]))
            else:
                st.success(
                    f"Pipeline complete! Compatibility: {output.state['match_result'].compatibility_score:.1f}% | "
                    f"Validation: {'PASSED' if output.state['validation_result'].is_valid else 'NEEDS REVIEW'} | "
                    f"Saved Application #{output.application.id if output.application else 'N/A'}."
                )
                if output.state.get("warnings"):
                    with st.expander("Runtime Notices & Fallback Details", expanded=False):
                        for w in output.state["warnings"]:
                            st.warning(w)
        except Exception as exc:
            st.error(f"Validation or execution error: {exc}")


def _render_research_and_match_tab() -> None:
    st.subheader("Explainable Compatibility & Research Intelligence")
    output = st.session_state.get("latest_output")
    if output is None or "research_report" not in output.state:
        st.info("Run the multi-agent pipeline in the Pipeline Studio tab to explore research and match scoring.")
        return

    report = output.state["research_report"]
    match = output.state["match_result"]

    render_3d_score_card(match)
    st.caption(match.score_breakdown.formula_explanation)

    with st.container(border=True):
        render_skill_pills(match.matching_skills, match.missing_skills)

    col_a, col_b = st.columns(2, gap="large")
    with col_a:
        with st.container(border=True):
            st.markdown("#### Key Strengths")
            for s in match.strengths:
                st.write(f"- {s}")
            st.markdown("#### Growth Gaps & Next Steps")
            for g in match.gaps_and_recommendations:
                st.write(f"- {g}")

    with col_b:
        with st.container(border=True):
            st.markdown("#### Role & Company Brief")
            st.write(f"**Company:** {report.company_summary}")
            st.write(f"**Role:** {report.role_summary}")
            st.write(f"**How to Apply:** {report.application_details}")
            if report.salary_or_benefits:
                st.write(f"**Compensation:** {report.salary_or_benefits}")

    if match.skill_details:
        with st.expander("Skill-by-Skill Evidence Matrix", expanded=False):
            df_skills = pd.DataFrame([d.model_dump() for d in match.skill_details])
            st.dataframe(df_skills, use_container_width=True, hide_index=True)

    st.markdown("#### Verified Research Citations")
    render_citation_cards(report.citations)


def _render_drafts_and_validation_tab() -> None:
    st.subheader("Tailored Writing & Claim Verification")
    output = st.session_state.get("latest_output")
    if output is None or "generated_documents" not in output.state:
        st.info("Run the pipeline first to review personalized drafts and Validator audit findings.")
        return

    docs = output.state["generated_documents"]
    validation = output.state["validation_result"]

    render_validation_summary_card(validation)
    st.warning(docs.auto_submit_disabled_notice)

    sub_cl, sub_email, sub_li, sub_audit = st.tabs(
        ["Cover Letter", "Recruiter Email", "LinkedIn Note", "Claim Audit"]
    )

    with sub_cl:
        with st.container(border=True):
            st.text_area(
                "Cover Letter (Review & Refine)",
                value=docs.cover_letter,
                height=340,
                key="cover_letter_preview",
            )
            st.download_button(
                "Download Cover Letter (.txt)",
                data=docs.cover_letter,
                file_name="cover_letter.txt",
                mime="text/plain",
            )

    with sub_email:
        with st.container(border=True):
            st.text_area(
                "Recruiter Outreach Email",
                value=docs.recruiter_outreach_email,
                height=230,
                key="outreach_email_preview",
            )
            if docs.key_talking_points:
                st.markdown("**Key Talking Points**")
                for pt in docs.key_talking_points:
                    st.write(f"- {pt}")

    with sub_li:
        with st.container(border=True):
            st.text_area(
                "LinkedIn Connection Note",
                value=docs.linkedin_connection_note,
                height=140,
                key="linkedin_note_preview",
            )

    with sub_audit:
        if validation.unsupported_claims:
            st.error("Unsupported Claims Flagged")
            for claim in validation.unsupported_claims:
                st.write(f"- **{claim.claim}** — {claim.note}")
        if validation.citation_issues:
            st.warning("Citation Issues: " + "; ".join(validation.citation_issues))
        if validation.pii_leak_warnings:
            st.error("PII Warnings: " + "; ".join(validation.pii_leak_warnings))

        st.markdown("**Verified Claims**")
        if validation.verified_claims:
            df_claims = pd.DataFrame([c.model_dump() for c in validation.verified_claims])
            st.dataframe(df_claims, use_container_width=True, hide_index=True)
        else:
            st.info("No verified claims recorded.")


def _render_tracker_tab(repo: JobApplicationRepository) -> None:
    st.subheader("Saved Applications & Progress Tracker")
    counts = repo.get_status_counts()
    total = sum(counts.values())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Saved", total)
    c2.metric("Validated", counts.get("Validated", 0))
    c3.metric("Applied (Manual)", counts.get("Applied (Manual)", 0))
    c4.metric("Interviewing", counts.get("Interviewing", 0))

    filter_status = st.selectbox(
        "Filter by Application Status",
        options=["All", *sorted(VALID_APPLICATION_STATUSES)],
        key="tracker_status_filter",
    )
    apps: list[ApplicationRecord] = (
        repo.list_applications()
        if filter_status == "All"
        else repo.list_applications(status=filter_status)  # type: ignore[arg-type]
    )

    if not apps:
        st.info("No saved applications match this filter yet.")
        return

    with st.container(border=True):
        summary_rows = [
            {
                "ID": app.id,
                "Company": app.company_name,
                "Role": app.job_title,
                "Candidate": app.candidate_name,
                "Match (%)": app.compatibility_score,
                "Audit": "PASS" if app.validation_passed else "REVIEW",
                "Status": app.status,
                "Updated": app.updated_at.strftime("%Y-%m-%d %H:%M"),
            }
            for app in apps
        ]
        st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

    with st.container(border=True):
        app_map = {app.id: app for app in apps if app.id is not None}
        selected_app_id = st.selectbox(
            "Select Application to Update",
            options=list(app_map.keys()),
            format_func=lambda aid: f"#{aid} — {app_map[aid].company_name} | {app_map[aid].job_title} ({app_map[aid].status})",
            key="tracker_selected_app",
        )
        selected_app = app_map[selected_app_id]

        u1, u2 = st.columns([1, 2])
        with u1:
            status_choices = sorted(VALID_APPLICATION_STATUSES)
            new_status = st.selectbox(
                "Status",
                options=status_choices,
                index=status_choices.index(selected_app.status),
                key="tracker_new_status",
            )
        with u2:
            new_notes = st.text_input(
                "Personal Notes",
                value=selected_app.notes,
                key="tracker_notes_input",
            )

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Save Status Update", key="save_status_btn", use_container_width=True):
                repo.update_application_status(selected_app_id, new_status, notes=new_notes)  # type: ignore[arg-type]
                st.success(f"Updated application #{selected_app_id} to {new_status}.")
                st.rerun()
        with b2:
            if st.button("Delete Application", key="delete_app_btn", use_container_width=True):
                repo.delete_application(selected_app_id)
                st.warning(f"Deleted application #{selected_app_id}.")
                st.rerun()


def main() -> None:
    _init_session_state()
    inject_custom_styles()

    force_mock, mask_pii, tone, max_revisions = _render_sidebar()
    runtime_settings = build_settings(use_mock_mode=force_mock, mask_pii_for_llm=mask_pii)
    repo = JobApplicationRepository(runtime_settings.resolved_database_path)
    service = ApplicationPipelineService(settings=runtime_settings, repository=repo)

    llm_label = (
        "Mock Mode"
        if runtime_settings.is_llm_mock_mode
        else f"OpenAI {runtime_settings.openai_model}"
    )
    search_label = runtime_settings.active_search_provider.upper()
    total_apps = sum(repo.get_status_counts().values())

    render_hero_3d_banner(
        llm_label=llm_label,
        search_label=search_label,
        total_apps=total_apps,
        pii_masked=mask_pii,
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "Pipeline Studio",
            "Research & Match",
            "Drafts & Audit",
            "Application Tracker",
        ]
    )

    with tab1:
        _render_pipeline_tab(service, repo, tone, max_revisions)
    with tab2:
        _render_research_and_match_tab()
    with tab3:
        _render_drafts_and_validation_tab()
    with tab4:
        _render_tracker_tab(repo)


if __name__ == "__main__":
    main()
