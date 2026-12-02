"""Reproduce the five EVM scenarios in report section 4.9; standard library only."""
from pathlib import Path
import json

def calculate(model):
    items = model["items"]
    bac = sum(item["budget"] for item in items)
    assert bac == model["analysis_BAC"]
    pv = sum(item["budget"] * item["planned_fraction"] for item in items)
    base_ev = sum(item["budget"] * item["completed_fraction_base"] for item in items)
    base_ac = sum(item["actual_cost_base"] for item in items)
    four_budget = sum(item["budget"] for item in items[:4])
    training_budget = items[4]["budget"]
    results = []
    for case in model["cases"]:
        ev = four_budget + training_budget * case["training_completed_fraction"]
        ac = case["actual_four_items"] + case["actual_training"]
        cpi = ev / ac
        eac = bac / cpi
        results.append({"case": case["id"], "label": case["label"], "PV": pv,
                        "EV": ev, "AC": ac, "CV": ev-ac, "SV": ev-pv,
                        "CPI": cpi, "SPI": ev/pv, "EAC": eac,
                        "VAC": bac-eac, "contingency_after_estimate_overrun":
                        model["contingency"]-max(0, eac-bac)})
    base = next(row for row in results if row["case"] == "B")
    assert abs(base["EV"]-base_ev) < 1e-8 and abs(base["AC"]-base_ac) < 1e-8
    return {"report_date": model["report_date"], "currency": model["currency"],
            "analysis_BAC": bac, "source_cost_baseline": model["source_cost_baseline"],
            "status": model["status"], "limitations": model["limitations"], "results": results}

def main():
    folder = Path(__file__).resolve().parent
    model = json.loads((folder/"evm_inputs.json").read_text("utf-8"))
    output = calculate(model)
    (folder/"evm_results.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), "utf-8")
    print("Scenario   PV       EV       AC       CPI      SPI      EAC (EC$)")
    for r in output["results"]:
        print(f'{r["case"]:8} {r["PV"]:8.0f} {r["EV"]:8.0f} {r["AC"]:8.0f} '
              f'{r["CPI"]:8.4f} {r["SPI"]:8.4f} {r["EAC"]:12.2f}')
    print("Hypothetical scenarios, not actual APUA results.")

if __name__ == "__main__":
    main()
