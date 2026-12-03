"""Shared viewport behavior for Streamlit page transitions."""

import json

import streamlit as st


_VIEW_KEY = "_scamlens_current_view"

_RESET_SCROLL_SCRIPT = """
<script>
(() => {
  const reset = () => {
    let main = document.getElementById("stMain");
    if (!main) {
      try {
        main = window.parent.document.getElementById("stMain");
      } catch (_) {
        main = null;
      }
    }
    if (main) main.scrollTop = 0;
    if (main) main.scrollTo(0, 0);
    const root = document.scrollingElement;
    if (root) root.scrollTop = 0;
    document.documentElement.scrollTop = 0;
    document.body.scrollTop = 0;
    window.scrollTo(0, 0);
  };
  reset();
  requestAnimationFrame(() => requestAnimationFrame(reset));
  // Streamlit restores the main scroll position after its rerun commits.
  // Watch that short rerender window and reset after late DOM updates too.
  const main = document.getElementById("stMain");
  const observer = main ? new MutationObserver(reset) : null;
  if (observer) {
    observer.observe(main, { childList: true, subtree: true });
    setTimeout(() => observer.disconnect(), 1500);
  }
  // Scroll restoration can happen without changing the DOM. Keep the incoming
  // view at the top while Streamlit completes its rerun and restores the UI.
  const interval = setInterval(reset, 40);
  setTimeout(() => clearInterval(interval), 1800);
  setTimeout(reset, 80);
  setTimeout(reset, 240);
  setTimeout(reset, 600);
  setTimeout(reset, 1200);
})();
</script>
"""


def reset_scroll_for_view_change(view_key: str) -> bool:
    """Return the main viewport to the top only when the rendered view changes."""
    previous_view = st.session_state.get(_VIEW_KEY)
    st.session_state[_VIEW_KEY] = view_key
    if previous_view == view_key:
        return False

    # Streamlit may deduplicate identical HTML deltas across reruns. Including
    # the changed view key makes each transition a distinct script payload.
    script = _RESET_SCROLL_SCRIPT.replace(
        "(() => {", f"(() => {{\n  const transitionKey = {json.dumps(view_key)};"
    )
    st.html(script, unsafe_allow_javascript=True)
    return True
