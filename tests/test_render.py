"""Run: python3 -m pytest -q tests"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import render_publications as r

D = r.load_ontology()
SEL, OTH = r.render_selected(D), r.render_others(D)


def test_selected_order_and_parts():
    titles = re.findall(r"<h3>(.*?)</h3>", SEL, re.S)
    assert [re.sub("<.*?>", "", t)[:12] for t in titles] == ["DELTA: Langu", "SimulacraBen", "Are EEG Foun"]
    assert SEL.count('<article class="paper">') == SEL.count('class="finding"') == SEL.count("<img ") == 3
    assert SEL.count("<article") == SEL.count("</article>")


def test_title_links_to_first_archive():
    assert '<h3><a href="https://doi.org/10.1109/ICASSP55912.2026.11463836">DELTA' in SEL
    # no archive: fall back to the code repository
    assert '<h3><a href="https://github.com/fbdeme/eeg-fm-controlled-audit">Are EEG' in SEL


def test_others_years_descending_without_selected_or_images():
    assert re.findall(r'<h3 class="year">(\d+)</h3>', OTH) == ["2026", "2025", "2024", "2023"]
    assert "SimulacraBench" not in OTH and "<img" not in OTH
    assert OTH.count('<li class="entry">') == 9
    assert OTH.count("<ul") == OTH.count("</ul>")


def test_related_versions_stay_listed():
    assert "DELTA, workshop version" in SEL and "HaYoung Oh" in SEL
    for t in ("A JEPA Recipe", "Mimicking Human Emotions", "How Far Can LLMs"):
        assert t in OTH
    assert SEL.count('class="related"') == 1


def test_no_badges_and_plain_notes():
    assert "badge" not in SEL + OTH
    assert "<em>NeurIPS Workshop on Foundation Models for Temporal Systems</em>, 2026" in SEL
    assert "Grand Prize, oral and poster" in SEL and "Under review" in OTH and "Travel Award" in SEL


def test_optional_fields_are_omitted_when_missing():
    i = OTH.index("Emotion-Aware Proactive")
    assert 'class="finding"' not in OTH[i:OTH.index("</li>", i)]
    assert '<span lang="ko">텍스트' in OTH


def test_self_bold_and_escaping():
    assert "<strong>Mingyu Jeon</strong>" in SEL
    assert r.escape("<x>") == "&lt;x&gt;"


def test_update_html_fills_both_regions(tmp_path, monkeypatch):
    f = tmp_path / "i.html"
    f.write_text("a<!-- SELECTED:START -->old<!-- SELECTED:END -->b<!-- PUBLICATIONS:START -->old<!-- PUBLICATIONS:END -->c")
    monkeypatch.setattr(r, "HTML_FILE", f)
    assert r.update_html("SSS", "OOO")
    t = f.read_text()
    assert "SSS" in t and "OOO" in t and "old" not in t and t.startswith("a<!--") and t.endswith("-->c")
