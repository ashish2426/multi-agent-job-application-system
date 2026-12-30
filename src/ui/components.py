"""Interactive 3D and animated UI components for the Streamlit frontend."""

from __future__ import annotations

import html
import streamlit as st
import streamlit.components.v1 as components

from src.models.schemas import MatchResult, SourceCitation, ValidationResult


def render_hero_3d_banner(
    llm_label: str,
    search_label: str,
    total_apps: int,
    pii_masked: bool,
) -> None:
    """Render an interactive 3D canvas + mouse-reactive tilt hero header."""
    safe_llm = html.escape(llm_label)
    safe_search = html.escape(search_label)
    pii_badge = "PII Shield Active" if pii_masked else "PII Shield Off"

    hero_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8" />
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        background: transparent;
        padding: 4px 2px 10px 2px;
      }}
      .stage {{
        perspective: 1200px;
      }}
      .hero-card {{
        position: relative;
        overflow: hidden;
        border-radius: 22px;
        background: linear-gradient(135deg, #FFFFFF 0%, #FBF9F4 55%, #EFF5F1 100%);
        border: 1px solid rgba(24, 34, 30, 0.09);
        box-shadow: 0 18px 40px rgba(24, 34, 30, 0.08), 0 4px 12px rgba(24, 34, 30, 0.04);
        padding: 26px 30px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 24px;
        transform-style: preserve-3d;
        transition: transform 0.18s ease-out, box-shadow 0.25s ease;
      }}
      .hero-card:hover {{
        box-shadow: 0 24px 52px rgba(27, 107, 82, 0.13), 0 6px 16px rgba(24, 34, 30, 0.06);
      }}
      .hero-copy {{
        position: relative;
        z-index: 2;
        max-width: 68%;
        transform: translateZ(24px);
      }}
      .eyebrow {{
        display: inline-flex;
        align-items: center;
        gap: 8px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #1B6B52;
        background: #E5F1EC;
        border: 1px solid rgba(27, 107, 82, 0.18);
        padding: 5px 12px;
        border-radius: 999px;
        margin-bottom: 12px;
      }}
      .dot {{
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #1B6B52;
        animation: pulseDot 2.2s infinite;
      }}
      h1 {{
        font-family: 'Fraunces', Georgia, serif;
        font-size: 31px;
        line-height: 1.15;
        font-weight: 700;
        color: #18221E;
        margin-bottom: 8px;
        letter-spacing: -0.02em;
      }}
      p {{
        font-size: 14.5px;
        line-height: 1.55;
        color: #4D5B55;
        margin-bottom: 16px;
      }}
      .badges {{
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }}
      .badge {{
        font-size: 12px;
        font-weight: 600;
        padding: 6px 12px;
        border-radius: 10px;
        background: rgba(255, 255, 255, 0.88);
        border: 1px solid rgba(24, 34, 30, 0.09);
        color: #24332D;
        box-shadow: 0 3px 8px rgba(24, 34, 30, 0.04);
      }}
      .badge strong {{ color: #1B6B52; }}
      .badge-warm strong {{ color: #C96D3B; }}
      .canvas-wrap {{
        position: relative;
        width: 240px;
        height: 176px;
        flex-shrink: 0;
        border-radius: 18px;
        background: radial-gradient(circle at 50% 45%, rgba(27, 107, 82, 0.08), rgba(201, 109, 59, 0.05) 70%, transparent);
        border: 1px solid rgba(24, 34, 30, 0.06);
        transform: translateZ(36px);
        box-shadow: inset 0 1px 0 rgba(255,255,255,0.8), 0 10px 24px rgba(24,34,30,0.06);
      }}
      canvas {{
        width: 100%;
        height: 100%;
        display: block;
      }}
      .canvas-caption {{
        position: absolute;
        bottom: 8px;
        left: 0;
        right: 0;
        text-align: center;
        font-size: 11px;
        font-weight: 600;
        color: #52605A;
        letter-spacing: 0.02em;
        pointer-events: none;
      }}
      @keyframes pulseDot {{
        0%, 100% {{ transform: scale(1); opacity: 1; }}
        50% {{ transform: scale(1.45); opacity: 0.55; }}
      }}
      @media (max-width: 720px) {{
        .hero-card {{ flex-direction: column; align-items: flex-start; }}
        .hero-copy {{ max-width: 100%; }}
        .canvas-wrap {{ width: 100%; height: 150px; }}
      }}
    </style>
    </head>
    <body>
      <div class="stage">
        <div class="hero-card" id="heroCard">
          <div class="hero-copy">
            <div class="eyebrow"><span class="dot"></span> Human-Guided Career Studio</div>
            <h1>Multi-Agent Job Application System</h1>
            <p>
              Thoughtful role research, transparent skill matching, tailored writing, and strict claim verification
              orchestrated in one calm workspace—always reviewed by you before applying.
            </p>
            <div class="badges">
              <div class="badge">Research: <strong>{safe_search}</strong></div>
              <div class="badge">Agents: <strong>{safe_llm}</strong></div>
              <div class="badge badge-warm">Saved Apps: <strong>{total_apps}</strong></div>
              <div class="badge"><strong>{pii_badge}</strong></div>
            </div>
          </div>
          <div class="canvas-wrap">
            <canvas id="scene3d"></canvas>
            <div class="canvas-caption">Interactive 3D Agent Mesh</div>
          </div>
        </div>
      </div>

      <script>
        // Smooth mouse-driven 3D perspective tilt
        const card = document.getElementById('heroCard');
        card.addEventListener('mousemove', (e) => {{
          const rect = card.getBoundingClientRect();
          const x = (e.clientX - rect.left) / rect.width - 0.5;
          const y = (e.clientY - rect.top) / rect.height - 0.5;
          card.style.transform = `rotateX(${{-y * 5}}deg) rotateY(${{x * 6}}deg)`;
        }});
        card.addEventListener('mouseleave', () => {{
          card.style.transform = 'rotateX(0deg) rotateY(0deg)';
        }});

        // Self-contained 3D rotating octahedron + 4 orbiting agent nodes on HTML5 Canvas
        const canvas = document.getElementById('scene3d');
        const ctx = canvas.getContext('2d');
        function resize() {{
          const dpr = window.devicePixelRatio || 1;
          canvas.width = canvas.clientWidth * dpr;
          canvas.height = canvas.clientHeight * dpr;
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        }}
        resize();

        const vertices = [
          [0, -1.15, 0], [1.05, 0, 0], [0, 0, 1.05],
          [-1.05, 0, 0], [0, 0, -1.05], [0, 1.15, 0]
        ];
        const edges = [
          [0,1],[0,2],[0,3],[0,4],
          [5,1],[5,2],[5,3],[5,4],
          [1,2],[2,3],[3,4],[4,1]
        ];
        const agentNodes = [
          {{ label: 'R', color: '#1B6B52', phase: 0 }},
          {{ label: 'M', color: '#2E8B6E', phase: Math.PI / 2 }},
          {{ label: 'W', color: '#C96D3B', phase: Math.PI }},
          {{ label: 'V', color: '#18221E', phase: 3 * Math.PI / 2 }}
        ];

        let t = 0;
        let mouseOffset = 0;
        card.addEventListener('mousemove', (e) => {{
          const rect = card.getBoundingClientRect();
          mouseOffset = ((e.clientX - rect.left) / rect.width - 0.5) * 0.9;
        }});

        function project(pt, w, h) {{
          const scale = Math.min(w, h) * 0.34;
          const zDist = 3.4;
          const factor = zDist / (zDist - pt[2]);
          return [w / 2 + pt[0] * scale * factor, h / 2 - 4 + pt[1] * scale * factor, factor, pt[2]];
        }}

        function rotatePoint(p, ay, ax) {{
          let x = p[0] * Math.cos(ay) - p[2] * Math.sin(ay);
          let z = p[0] * Math.sin(ay) + p[2] * Math.cos(ay);
          let y = p[1] * Math.cos(ax) - z * Math.sin(ax);
          z = p[1] * Math.sin(ax) + z * Math.cos(ax);
          return [x, y, z];
        }}

        function draw() {{
          const w = canvas.clientWidth;
          const h = canvas.clientHeight;
          ctx.clearRect(0, 0, w, h);
          t += 0.012;
          const ay = t + mouseOffset;
          const ax = 0.38 + Math.sin(t * 0.7) * 0.14;

          const projected = vertices.map(v => project(rotatePoint(v, ay, ax), w, h));

          // Soft shadow ellipse below 3D polyhedron
          ctx.beginPath();
          ctx.ellipse(w / 2, h / 2 + 54, 42, 10, 0, 0, Math.PI * 2);
          ctx.fillStyle = 'rgba(24, 34, 30, 0.08)';
          ctx.fill();

          // Draw 3D wireframe edges with depth alpha
          edges.forEach(([i, j]) => {{
            const a = projected[i];
            const b = projected[j];
            const depth = (a[3] + b[3]) * 0.5;
            const alpha = Math.max(0.18, Math.min(0.85, 0.45 + depth * 0.35));
            ctx.beginPath();
            ctx.moveTo(a[0], a[1]);
            ctx.lineTo(b[0], b[1]);
            ctx.strokeStyle = `rgba(27, 107, 82, ${{alpha}})`;
            ctx.lineWidth = 1.6;
            ctx.stroke();
          }});

          // Draw orbiting 3D agent spheres sorted by z-depth
          const spheres = agentNodes.map(node => {{
            const ang = t * 1.15 + node.phase;
            const p = rotatePoint([Math.cos(ang) * 1.48, Math.sin(ang * 2) * 0.25, Math.sin(ang) * 1.48], 0.2, ax * 0.6);
            const pr = project(p, w, h);
            return {{ ...node, x: pr[0], y: pr[1], r: 8.5 * pr[2], z: pr[3] }};
          }}).sort((a, b) => a.z - b.z);

          spheres.forEach(s => {{
            ctx.beginPath();
            ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
            ctx.fillStyle = s.color;
            ctx.fill();
            ctx.strokeStyle = '#FFFFFF';
            ctx.lineWidth = 1.5;
            ctx.stroke();

            ctx.fillStyle = '#FFFFFF';
            ctx.font = '700 9px Plus Jakarta Sans, sans-serif';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(s.label, s.x, s.y + 0.5);
          }});

          requestAnimationFrame(draw);
        }}
        draw();
      </script>
    </body>
    </html>
    """
    components.html(hero_html, height=235, scrolling=False)


def render_animated_pipeline_flow(
    completed_steps: list[str],
    status: str = "Ready",
) -> None:
    """Render an animated 5-node 3D workflow tracker showing agent progress."""
    nodes = [
        ("prepare_privacy", "1. Privacy Shield", "Mask sensitive PII"),
        ("research_agent", "2. Research Agent", "Role & citations"),
        ("matcher_agent", "3. Matcher Agent", "Explainable scoring"),
        ("writer_agent", "4. Writer Agent", "Tailored drafts"),
        ("validator_agent", "5. Validator Agent", "Claim & citation audit"),
    ]
    completed_set = set(completed_steps)

    cards_html = []
    for idx, (step_id, title, subtitle) in enumerate(nodes):
        done = step_id in completed_set
        cls = "node done" if done else "node idle"
        badge = "Done" if done else "Ready"
        connector = '<div class="connector"></div>' if idx < len(nodes) - 1 else ""
        cards_html.append(
            f"""
            <div class="{cls}" style="animation-delay: {idx * 70}ms;">
              <div class="node-top">
                <span class="node-title">{html.escape(title)}</span>
                <span class="node-pill">{badge}</span>
              </div>
              <div class="node-sub">{html.escape(subtitle)}</div>
            </div>
            {connector}
            """
        )

    flow_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700&display=swap');
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{
        font-family: 'Plus Jakarta Sans', sans-serif;
        background: transparent;
        padding: 4px 2px;
      }}
      .flow-wrap {{
        display: flex;
        align-items: center;
        gap: 8px;
        perspective: 900px;
      }}
      .node {{
        flex: 1;
        background: #FFFFFF;
        border: 1px solid rgba(24, 34, 30, 0.09);
        border-radius: 14px;
        padding: 10px 12px;
        box-shadow: 0 6px 16px rgba(24, 34, 30, 0.05);
        transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.25s ease;
        animation: riseIn 0.4s ease both;
      }}
      .node:hover {{
        transform: translateY(-4px) rotateX(4deg);
        box-shadow: 0 14px 26px rgba(27, 107, 82, 0.14);
      }}
      .node.done {{
        background: linear-gradient(180deg, #FFFFFF 0%, #EDF6F2 100%);
        border-color: rgba(27, 107, 82, 0.32);
      }}
      .node-top {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
        margin-bottom: 4px;
      }}
      .node-title {{
        font-size: 12px;
        font-weight: 700;
        color: #18221E;
      }}
      .node-pill {{
        font-size: 10px;
        font-weight: 700;
        padding: 2px 7px;
        border-radius: 999px;
        background: #F1EFE9;
        color: #52605A;
      }}
      .node.done .node-pill {{
        background: #1B6B52;
        color: #FFFFFF;
      }}
      .node-sub {{
        font-size: 11px;
        color: #5B6963;
      }}
      .connector {{
        width: 16px;
        height: 2px;
        background: linear-gradient(90deg, rgba(27,107,82,0.2), rgba(27,107,82,0.65), rgba(27,107,82,0.2));
        background-size: 200% 100%;
        animation: flowLine 2s linear infinite;
        flex-shrink: 0;
      }}
      @keyframes flowLine {{
        0% {{ background-position: 0% 0%; }}
        100% {{ background-position: 200% 0%; }}
      }}
      @keyframes riseIn {{
        from {{ opacity: 0; transform: translateY(8px); }}
        to {{ opacity: 1; transform: translateY(0); }}
      }}
      @media (max-width: 780px) {{
        .flow-wrap {{ flex-direction: column; align-items: stretch; }}
        .connector {{ width: 2px; height: 12px; margin: 0 auto; }}
      }}
    </style>
    </head>
    <body>
      <div class="flow-wrap">{''.join(cards_html)}</div>
    </body>
    </html>
    """
    components.html(flow_html, height=84, scrolling=False)


def render_3d_score_card(match_result: MatchResult) -> None:
    """Render an interactive 3D compatibility gauge and animated breakdown bars."""
    score = float(match_result.compatibility_score)
    b = match_result.score_breakdown
    readiness = html.escape(match_result.readiness_level)
    summary = html.escape(match_result.summary)
    circumference = 2 * 3.14159 * 52
    dash_offset = circumference * (1 - max(0.0, min(100.0, score)) / 100.0)

    bars = [
        ("Required Skills (55%)", b.required_skills_score, "#1B6B52"),
        ("Preferred Skills (15%)", b.preferred_skills_score, "#2E8B6E"),
        ("Experience Alignment (15%)", b.experience_alignment_score, "#3F7D9A"),
        ("Domain Keyword Overlap (15%)", b.domain_keyword_score, "#C96D3B"),
    ]
    bars_html = "".join(
        f"""
        <div class="bar-row">
          <div class="bar-head">
            <span>{html.escape(label)}</span>
            <strong>{val:.1f}%</strong>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width: {val:.1f}%; background: {color};"></div>
          </div>
        </div>
        """
        for label, val, color in bars
    )

    card_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,700&family=Plus+Jakarta+Sans:wght@400;600;700&display=swap');
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ font-family: 'Plus Jakarta Sans', sans-serif; background: transparent; padding: 4px 2px; }}
      .card3d {{
        background: linear-gradient(135deg, #FFFFFF 0%, #FBF9F4 100%);
        border: 1px solid rgba(24, 34, 30, 0.09);
        border-radius: 20px;
        padding: 20px 24px;
        box-shadow: 0 14px 32px rgba(24, 34, 30, 0.07);
        display: flex;
        align-items: center;
        gap: 26px;
        transition: transform 0.18s ease-out, box-shadow 0.25s ease;
      }}
      .card3d:hover {{
        box-shadow: 0 20px 42px rgba(27, 107, 82, 0.12);
      }}
      .dial-wrap {{
        position: relative;
        width: 132px;
        height: 132px;
        flex-shrink: 0;
      }}
      .dial-text {{
        position: absolute;
        inset: 0;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
      }}
      .dial-num {{
        font-family: 'Fraunces', Georgia, serif;
        font-size: 27px;
        font-weight: 700;
        color: #18221E;
      }}
      .dial-label {{
        font-size: 11px;
        font-weight: 700;
        color: #1B6B52;
      }}
      .details {{ flex: 1; }}
      .summary {{
        font-size: 13.5px;
        color: #46544E;
        line-height: 1.5;
        margin-bottom: 12px;
      }}
      .bar-row {{ margin-bottom: 9px; }}
      .bar-head {{
        display: flex;
        justify-content: space-between;
        font-size: 12px;
        color: #2C3A34;
        margin-bottom: 4px;
      }}
      .bar-track {{
        height: 8px;
        border-radius: 999px;
        background: #EAE6DC;
        overflow: hidden;
      }}
      .bar-fill {{
        height: 100%;
        border-radius: 999px;
        animation: growBar 0.85s cubic-bezier(0.22, 1, 0.36, 1) both;
      }}
      @keyframes growBar {{
        from {{ width: 0%; }}
      }}
      circle.progress {{
        transition: stroke-dashoffset 1s cubic-bezier(0.22, 1, 0.36, 1);
      }}
    </style>
    </head>
    <body>
      <div class="card3d" id="scoreCard">
        <div class="dial-wrap">
          <svg width="132" height="132" viewBox="0 0 132 132">
            <circle cx="66" cy="66" r="52" fill="none" stroke="#EAE6DC" stroke-width="11" />
            <circle class="progress" cx="66" cy="66" r="52" fill="none" stroke="#1B6B52"
              stroke-width="11" stroke-linecap="round"
              stroke-dasharray="{circumference:.2f}"
              stroke-dashoffset="{dash_offset:.2f}"
              transform="rotate(-90 66 66)" />
          </svg>
          <div class="dial-text">
            <span class="dial-num">{score:.1f}%</span>
            <span class="dial-label">{readiness}</span>
          </div>
        </div>
        <div class="details">
          <div class="summary">{summary}</div>
          {bars_html}
        </div>
      </div>
      <script>
        const sc = document.getElementById('scoreCard');
        sc.addEventListener('mousemove', (e) => {{
          const r = sc.getBoundingClientRect();
          const x = (e.clientX - r.left) / r.width - 0.5;
          const y = (e.clientY - r.top) / r.height - 0.5;
          sc.style.transform = `perspective(900px) rotateX(${{-y * 4}}deg) rotateY(${{x * 5}}deg)`;
        }});
        sc.addEventListener('mouseleave', () => {{
          sc.style.transform = 'perspective(900px) rotateX(0deg) rotateY(0deg)';
        }});
      </script>
    </body>
    </html>
    """
    components.html(card_html, height=230, scrolling=False)


def render_skill_pills(matching: list[str], missing: list[str]) -> None:
    """Render natural pill tags for matched and missing skills."""
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Matched Skills**")
        if matching:
            pills = "".join(
                f'<span class="skill-pill skill-pill-match">{html.escape(s)}</span>'
                for s in matching
            )
            st.markdown(pills, unsafe_allow_html=True)
        else:
            st.caption("No direct required skill matches found.")
    with col2:
        st.markdown("**Missing Skills**")
        if missing:
            pills = "".join(
                f'<span class="skill-pill skill-pill-miss">{html.escape(s)}</span>'
                for s in missing
            )
            st.markdown(pills, unsafe_allow_html=True)
        else:
            st.caption("All identified required skills are covered.")


def render_citation_cards(citations: list[SourceCitation]) -> None:
    """Render clean editorial source citation cards."""
    if not citations:
        st.info("No source citations recorded.")
        return
    for idx, cite in enumerate(citations, start=1):
        title = html.escape(cite.title)
        url = html.escape(cite.url, quote=True)
        source_type = html.escape(cite.source_type)
        snippet = html.escape(cite.snippet) if cite.snippet else ""
        st.markdown(
            f"""
            <div class="citation-card">
              <div style="font-weight:700; font-size:0.93rem; margin-bottom:4px;">
                {idx}. <a href="{url}" target="_blank" rel="noopener noreferrer" style="color:#1B6B52; text-decoration:none;">{title}</a>
                <span style="font-size:0.74rem; color:#52605A; font-weight:600; margin-left:6px;">({source_type})</span>
              </div>
              <div style="font-size:0.84rem; color:#4D5B55; line-height:1.45;">{snippet}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_validation_summary_card(validation: ValidationResult) -> None:
    """Render a tactile verification card for Validator Agent results."""
    status_text = "Verified & Grounded" if validation.is_valid else "Needs Human Review"
    accent = "#1B6B52" if validation.is_valid else "#C96D3B"
    bg = "#EDF6F2" if validation.is_valid else "#FDF3EC"
    st.markdown(
        f"""
        <div class="editorial-card" style="border-left: 5px solid {accent}; background: linear-gradient(135deg, #FFFFFF 0%, {bg} 100%);">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
            <div>
              <div style="font-size:0.78rem; font-weight:700; text-transform:uppercase; letter-spacing:0.05em; color:{accent};">
                Validator Audit Verdict
              </div>
              <div style="font-size:1.25rem; font-weight:700; color:#18221E; margin-top:2px;">
                {status_text}
              </div>
            </div>
            <div style="text-align:right;">
              <div style="font-size:1.4rem; font-weight:700; color:{accent};">{validation.confidence_score:.1f}%</div>
              <div style="font-size:0.78rem; color:#52605A;">Confidence Score</div>
            </div>
          </div>
          <p style="margin-top:10px; margin-bottom:0; color:#46544E; font-size:0.92rem;">{html.escape(validation.summary)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
