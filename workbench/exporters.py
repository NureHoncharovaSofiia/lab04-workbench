import json
from urllib.parse import quote

LEVELS = {"low": "note", "medium": "warning", "high": "error"}


def markdown(state, filename):
    return f"# Рев’ю `{filename}`\n\n{state['report']}\n"


def sarif(review, filename):
    results = []
    for item in review["findings"]:
        results.append({
            "ruleId": "python-review", "level": LEVELS[item["severity"]],
            "message": {"text": f"{item['problem']} Рекомендація: {item['recommendation']}"},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": quote(filename)},
                                              "region": {"startLine": item["line"]}}}],
        })
    return json.dumps({
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "Lab04 Python Review",
                                     "rules": [{"id": "python-review"}]}}, "results": results}],
    }, ensure_ascii=False, indent=2) + "\n"
