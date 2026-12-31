import importlib.util
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def test_common_pile_strict_provenance_and_license():
    m = load("cp", "filter_common_pile.py")
    row = {"id":"x1", "text":"A sufficiently long educational paragraph."*15,
           "metadata":{"license":["MIT License"],"license_url":"https://opensource.org/license/mit/",
                       "url":"https://example.org/doc","dataset_id":"demo","language":["English"]}}
    rec, reason = m.inspect_row(row, {"MIT"})
    assert reason is None and rec["license"] == "MIT" and rec["source_url"].startswith("https://")
    bad = dict(row); bad["metadata"] = dict(row["metadata"], license=["Unknown License"])
    _, reason = m.inspect_row(bad, {"MIT"})
    assert reason == "license_not_allowlisted"

def test_common_pile_missing_source_rejected():
    m = load("cp", "filter_common_pile.py")
    row = {"text":"A sufficiently long paragraph."*20,
           "metadata":{"license":["MIT License"],"license_url":"https://opensource.org/license/mit/","dataset_id":"demo"}}
    _, reason = m.inspect_row(row, {"MIT"})
    assert reason == "missing_original_source_url"

def test_oasst_non_synthetic_human_reviewed_only():
    m = load("oa", "filter_oasst1_dialogue.py")
    row = {"text":"An answer with enough words to pass minimum text length.", "lang":"en", "deleted":False,
           "synthetic":False, "review_result":True, "review_count":2, "labels":{"spam":{"value":0},"pii":{"value":0}},
           "message_id":"m1", "message_tree_id":"t1", "role":"assistant"}
    rec, reason = m.inspect_row(row, {"en"})
    assert reason is None and rec["synthetic"] is False and rec["training_stage"].startswith("sft_")
    row["synthetic"] = True
    _, reason = m.inspect_row(row, {"en"})
    assert reason == "synthetic_or_unknown_origin"

def test_oasst_missing_synthetic_flag_rejected():
    m = load("oa", "filter_oasst1_dialogue.py")
    row = {"text":"An answer with enough words to pass minimum text length.", "lang":"en", "deleted":False,
           "review_result":True, "review_count":2, "labels":{"spam":{"value":0},"pii":{"value":0}}}
    _, reason = m.inspect_row(row, {"en"})
    assert reason == "synthetic_or_unknown_origin"
