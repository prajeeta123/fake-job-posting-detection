"""Reusable ScamLens AI presentation components."""

import html

import streamlit as st

from frontend.i18n import t


def metric_card(label, value, detail=None, icon="analytics", tone="blue"):
    icon_mark = {"warning": "!", "verified_user": "✓", "memory": "●", "query_stats": "↗", "analytics": "◌"}.get(icon, "•")
    detail_markup = f'<div class="sl-metric-detail">{html.escape(t(str(detail)))}</div>' if detail else ""
    st.html(
        f"""
        <section class="sl-metric {html.escape(tone)}">
          <div class="sl-metric-top"><span>{html.escape(t(str(label)))}</span>
            <span class="sl-metric-icon">{icon_mark}</span></div>
          <div class="sl-metric-value">{html.escape(t(str(value)))}</div>
          {detail_markup}
        </section>
        """
    )


def status_badge(label, tone="blue"):
    st.html(f'<span class="sl-badge {html.escape(tone)}">{html.escape(t(str(label)))}</span>')


def empty_state(title, text, icon=":material/analytics:"):
    mark = "◌" if icon.startswith(":material/") else icon
    st.html(
        f'<div class="sl-empty"><div class="sl-empty-icon">{mark}</div>'
        f'<strong>{html.escape(t(title))}</strong><div>{html.escape(t(text))}</div></div>'
    )


def result_card(probability, predicted_fraud, mode, threshold, timestamp=None):
    tone = "fraud" if predicted_fraud else "safe"
    title = t("Potentially fraudulent" if predicted_fraud else "Likely legitimate")
    icon = "!" if predicted_fraud else "✓"
    st.html(
        f"""
        <section class="sl-result {tone}">
          <div class="sl-result-head"><span class="sl-result-icon">{icon}</span>
            <div><div class="sl-result-kicker">{t("Model assessment")}</div>
            <div class="sl-result-title">{title}</div></div>
            <div class="sl-result-score"><span>{t("Fraud probability")}</span><strong>{probability:.1%}</strong></div>
          </div>
          <div class="sl-result-track"><span style="width:{probability:.1%}"></span></div>
          <div class="sl-result-meta">{html.escape(t(mode))} · {t("Threshold")} {threshold:.3f}
            {f' · {html.escape(timestamp)}' if timestamp else ''}</div>
        </section>
        """
    )
    st.caption(t("Machine-learning predictions are estimates and are not proof of fraud or legitimacy."))


def warning_card(text):
    st.html(f'<div class="sl-warning"><span>!</span>{html.escape(t(text))}</div>')


def safety_card():
    with st.container(border=True):
        st.markdown(t("**Safety checklist**"))
        st.markdown(
            t("- Verify the employer through its official website or a trusted contact.\n"
            "- Never pay application, registration, training, equipment, or security fees.\n"
            "- Do not share passwords, OTPs, bank details, or identity documents prematurely.\n"
            "- Treat model output and rule-based indicators as review signals, not proof.")
        )


def render_donut(counts, role="candidate"):
    total = sum(counts.values())
    if total == 0:
        empty_state("No analysis data yet", "Your prediction distribution will appear here after the first analysis.")
        return
    labels = list(counts)
    values = [counts[label] for label in labels]
    from frontend.ui import ROLE_THEMES

    role_theme = ROLE_THEMES.get(role, ROLE_THEMES["candidate"])
    palette = {
        "Potentially fraudulent": "#F43F5E",
        "Likely legitimate": "#10B981",
    }
    st.echarts_chart(
        {
            "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
            "legend": {"bottom": 0, "textStyle": {"color": "#A1AAB8"}},
            "series": [{"type": "pie", "radius": ["58%", "82%"], "center": ["50%", "45%"],
                "avoidLabelOverlap": True,
                "itemStyle": {"borderColor": "#121722", "borderWidth": 3},
                "label": {"show": True, "color": "#F1F5F9", "formatter": "{d}%"},
                "data": [{"name": t(label), "value": value, "itemStyle": {"color": palette.get(label, role_theme["secondary"] if i else role_theme["primary"])}}
                         for i, (label, value) in enumerate(zip(labels, values))]}],
        },
        height=240,
        alt="Distribution of session analysis predictions",
    )
