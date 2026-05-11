"""
Infer frontend framework from discovery result and optional phase 1 signals.
"""

from __future__ import annotations

import re


class FrameworkInference:
    def infer(self, result, phase1_signals: dict | None = None) -> dict:
        phase1_signals = phase1_signals or {}
        pages = ((result.metadata or {}).get("seed_page_snapshot") and [result.metadata.get("seed_page_snapshot")]) or []
        classified_requests = (result.network_capture or {}).get("requests", []) or []
        clickables = result.clickables or []
        rendering_signals = result.rendering_signals or []

        evidence = []
        score_map = {"React": 0.0, "Next.js": 0.0, "Vue": 0.0, "Angular": 0.0, "Svelte": 0.0, "Astro": 0.0, "Vite": 0.0}

        phase1_frontend = ((phase1_signals or {}).get("frontend") or {})
        if phase1_frontend.get("framework"):
            framework = phase1_frontend["framework"]
            normalized = "React" if framework == "Create React App" else framework
            if normalized in score_map:
                score_map[normalized] = max(score_map.get(normalized, 0.0), 0.65)
            evidence.extend(phase1_frontend.get("evidence", []))

        requests_text = " ".join((request.get("url") or "").lower() for request in classified_requests)
        dom_text = " ".join((((page.get("dom", {}) or {}).get("body_text_excerpt") or "") + " " + ((page.get("final_url") or "") or "")).lower() for page in pages[:2])
        click_text = " ".join((item.get("text") or "").lower() for item in clickables[:50])
        signal_text = " ".join(rendering_signals).lower()
        combined = " ".join([requests_text, dom_text, click_text, signal_text])

        if re.search(r"/static/js/main\.[^ ]*\.js", combined) or "/static/css/main." in combined:
            score_map["React"] += 0.45
            evidence.append("CRA-like static main bundle detected")
        if any(token in combined for token in ("data-reactroot", "__react_devtools_global_hook__", "rendered_dom_length", "clickables_visible")):
            score_map["React"] += 0.2
            evidence.append("React-like root or runtime signals detected")
        if "/_next/static/" in combined or "__next_data__" in combined or "next-route-announcer" in combined:
            score_map["Next.js"] += 0.7
            evidence.append("Next.js runtime assets or markers detected")
        if any(token in combined for token in ("/assets/index-", "/@vite/client", "vite")):
            score_map["Vite"] += 0.45
            evidence.append("Vite-style module assets detected")
        if any(token in combined for token in ("data-v-", "__vue__", "__vue_devtools_global_hook__")):
            score_map["Vue"] += 0.65
            evidence.append("Vue markers detected")
        if any(token in combined for token in ("ng-version", "_ngcontent", "polyfills.", "runtime.", "<app-root")):
            score_map["Angular"] += 0.4
            evidence.append("Angular-style runtime markers detected")
        if "__svelte" in combined or "svelte-" in combined:
            score_map["Svelte"] += 0.65
            evidence.append("Svelte markers detected")
        if "_astro/" in combined or "astro-island" in combined:
            score_map["Astro"] += 0.65
            evidence.append("Astro markers detected")

        best = max(score_map, key=score_map.get)
        score = score_map[best]
        if best == "Vite" and score >= 0.45 and score_map["React"] >= 0.45:
            best = "React"
            score = min(0.75, score_map["React"] + 0.1)
            evidence.append("SPA runtime plus Vite assets suggest React + Vite")

        value = best if score >= 0.4 else "Unknown"
        unique_evidence = []
        seen = set()
        for item in evidence:
            if item not in seen:
                seen.add(item)
                unique_evidence.append(item)

        return {
            "value": value,
            "confidence": round(min(score, 0.92), 2) if value != "Unknown" else 0.0,
            "evidence": unique_evidence[:6],
            "type": "hypothesis",
        }

