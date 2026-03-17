import io
import math
from datetime import date
from typing import Dict, List, Tuple

import pandas as pd
import streamlit as st


st.set_page_config(page_title="FMEA Exercise Builder", layout="wide")


# ============================================================
# Constants / configuration
# ============================================================
SEVERITY_GUIDE = {
    1: "Negligible: no noticeable impact on function or user.",
    2: "Minor: small degradation, workaround available.",
    3: "Moderate: noticeable performance loss / rework likely.",
    4: "High: major function loss, customer issue, strong quality impact.",
    5: "Critical: safety, regulatory, severe mission/function loss.",
}

OCCURRENCE_GUIDE = {
    1: "Rare",
    2: "Low",
    3: "Medium",
    4: "High / frequent",
}

DETECTABILITY_GUIDE = {
    1: "Easy to detect before release",
    2: "Partially detectable",
    3: "Difficult to detect before failure / escape likely",
}

CAUSE_CATEGORY_KEYWORDS = {
    "geometry": ["geometry", "stiffness", "deflection", "support", "alignment", "tolerance", "stack", "clearance"],
    "material": ["material", "wear", "fatigue", "corrosion", "aging", "creep", "crack", "surface"],
    "process": ["assembly", "process", "variation", "operator", "fixture", "tool", "torque", "manufacturing"],
    "environment": ["temperature", "humidity", "vibration", "dust", "shock", "transport", "environment"],
    "controls": ["software", "firmware", "sensor", "calibration", "logic", "diagnostic", "control"],
    "misuse": ["misuse", "user", "incorrect", "loading", "handling"],
}

ACTION_LIBRARY = {
    "geometry": [
        "Redesign geometry to improve stiffness / support path",
        "Define critical parameter and acceptance limit",
        "Review GD&T and tolerance stack-up",
        "Increase design margin on critical interfaces",
        "Run structural, modal, and integration validation",
    ],
    "material": [
        "Change material or surface treatment",
        "Increase wear / fatigue / corrosion resistance",
        "Run life and environmental validation",
        "Review chemical and thermal compatibility",
        "Add preventive inspection for wear-out mechanisms",
    ],
    "process": [
        "Define process critical parameters",
        "Improve fixture / tooling / poka-yoke",
        "Add in-process inspection or SPC",
        "Revise work instructions and operator training",
        "Run capability study and process validation",
    ],
    "environment": [
        "Increase robustness to vibration / shock / humidity / temperature",
        "Add environmental protection or damping",
        "Run transport, vibration, and environmental tests",
        "Review worst-case usage environment assumptions",
        "Define critical installation / operating conditions",
    ],
    "controls": [
        "Add software / firmware protection logic",
        "Add diagnostics, alarms, or fault detection",
        "Add calibration or self-check routine",
        "Run SW/FW integration and misuse validation",
        "Review sensor coverage and detection thresholds",
    ],
    "misuse": [
        "Add poka-yoke or misuse-resistant design feature",
        "Improve labeling, instructions, and UX cues",
        "Run usability and abuse-case validation",
        "Add interlock / lockout for unsafe operation",
        "Define safe operating procedure and user checks",
    ],
    "generic": [
        "Redesign weak point or simplify architecture",
        "Define critical parameter and monitoring method",
        "Run reliability, life, margin, and integration tests",
        "Add inspection / validation coverage",
        "Review safety, regulatory, usability, SW/FW interactions",
    ],
}

TEST_LIBRARY = {
    "geometry": ["Design review", "Tolerance stack-up review", "Dimensional audit", "Structural / modal analysis", "Integration test"],
    "material": ["Material compatibility review", "Life test", "Wear test", "Environmental test", "Corrosion / chemical validation"],
    "process": ["Process audit", "Capability study (Cp/Cpk)", "GR&R", "Assembly validation run", "End-of-line check"],
    "environment": ["Transport / shock test", "Vibration test", "Temperature / humidity test", "Margin test", "Installation robustness check"],
    "controls": ["SW/FW integration test", "Diagnostic coverage review", "Calibration verification", "Fault injection", "Functional test"],
    "misuse": ["Usability review", "Abuse-case test", "Safety validation", "Human factors check", "Warning / labeling verification"],
    "generic": ["Reliability test", "Life test", "Margin test", "Integration test", "Safety / regulatory review"],
}

TEMPLATES_DFMEA = [
    {
        "mode_suffix": "not performed",
        "effect": "Loss of intended function / degraded system performance",
        "severity": 4,
        "cause": "Insufficient design margin or weak support/interface concept",
        "occurrence": 2,
        "controls": "Design review / concept verification",
        "detectability": 2,
    },
    {
        "mode_suffix": "degraded over time",
        "effect": "Performance drift, intermittent behavior, reduced quality",
        "severity": 3,
        "cause": "Wear, fatigue, relaxation, or material aging",
        "occurrence": 3,
        "controls": "Prototype checks / limited validation coverage",
        "detectability": 2,
    },
    {
        "mode_suffix": "out of tolerance",
        "effect": "Assembly issue, variability, poor quality, field issue",
        "severity": 4,
        "cause": "Tolerance stack-up or uncontrolled critical parameter",
        "occurrence": 2,
        "controls": "Drawing review / dimensional check",
        "detectability": 3,
    },
]

TEMPLATES_PFMEA = [
    {
        "mode_suffix": "not achieved in process",
        "effect": "Defect escapes to next station or customer",
        "severity": 4,
        "cause": "Process variation, poor fixture, or operator error",
        "occurrence": 3,
        "controls": "Work instruction / basic inspection",
        "detectability": 2,
    },
    {
        "mode_suffix": "inconsistent build to build",
        "effect": "Variable quality, scrap, or rework",
        "severity": 3,
        "cause": "Tooling instability or weak process control",
        "occurrence": 3,
        "controls": "Sampling inspection / operator check",
        "detectability": 2,
    },
    {
        "mode_suffix": "assembly defect introduced",
        "effect": "Latent reliability issue / field failure",
        "severity": 5,
        "cause": "Incorrect sequence, missing torque/control, or missing verification",
        "occurrence": 2,
        "controls": "Visual inspection",
        "detectability": 3,
    },
]

DEFAULT_PROJECT = {
    "user_name": "",
    "product_name": "",
    "product_description": "",
    "subsystem": "",
    "fmea_type": "Design FMEA",
    "main_functions": "",
    "parts_list": "",
    "requirements": "",
}


# ============================================================
# Session state helpers
# ============================================================
def init_state() -> None:
    if "project" not in st.session_state:
        st.session_state.project = DEFAULT_PROJECT.copy()
    if "parts_df" not in st.session_state:
        st.session_state.parts_df = pd.DataFrame(
            [{"Part Name": "", "Unit Cost": 0.0, "Default Qty Replaced": 1, "Notes": ""}]
        )
    if "pdiagram" not in st.session_state:
        st.session_state.pdiagram = {
            "system": "",
            "ideal_function": "",
            "inputs": [],
            "control_factors": [],
            "noise_factors": [],
            "desired_outputs": [],
            "undesired_outputs": [],
        }
    if "uploaded_files_info" not in st.session_state:
        st.session_state.uploaded_files_info = []
    if "fmea_df" not in st.session_state:
        st.session_state.fmea_df = pd.DataFrame()


# ============================================================
# Utility functions
# ============================================================
def parse_lines(text: str) -> List[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def list_to_multiline(items: List[str]) -> str:
    return "\n".join(items)


def safe_float(value, default=0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def safe_int(value, default=0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(value)
    except Exception:
        return default


def get_part_cost_map(parts_df: pd.DataFrame) -> Dict[str, float]:
    mapping = {}
    if parts_df is None or parts_df.empty:
        return mapping
    for _, row in parts_df.iterrows():
        name = str(row.get("Part Name", "")).strip()
        if name:
            mapping[name] = safe_float(row.get("Unit Cost", 0.0), 0.0)
    return mapping


def infer_category(text: str) -> str:
    lower = text.lower()
    for category, keywords in CAUSE_CATEGORY_KEYWORDS.items():
        if any(k in lower for k in keywords):
            return category
    return "generic"


def choose_actions(category: str, n: int = 3) -> List[str]:
    actions = ACTION_LIBRARY.get(category, ACTION_LIBRARY["generic"])
    return actions[:n]


def choose_tests(category: str, n: int = 5) -> List[str]:
    tests = TEST_LIBRARY.get(category, TEST_LIBRARY["generic"])
    return tests[:n]


def infer_critical_parameter(function_name: str, cause_text: str) -> str:
    text = f"{function_name} {cause_text}".lower()
    if any(k in text for k in ["tolerance", "alignment", "stack", "clearance"]):
        return "Critical dimension / alignment tolerance"
    if any(k in text for k in ["wear", "fatigue", "aging", "material"]):
        return "Life / wear resistance parameter"
    if any(k in text for k in ["temperature", "humidity", "vibration", "shock"]):
        return "Environmental robustness limit"
    if any(k in text for k in ["software", "firmware", "sensor", "logic", "calibration"]):
        return "Detection threshold / control parameter"
    if any(k in text for k in ["process", "assembly", "fixture", "torque"]):
        return "Process critical parameter"
    return "Functional performance parameter"


def suggest_detection_method(current_controls: str, category: str) -> str:
    if category == "process":
        return "In-process inspection / audit / EOL check"
    if category == "controls":
        return "Functional diagnostic / SW-FW check"
    if category == "geometry":
        return "Dimensional check / integration verification"
    if category == "material":
        return "Life / wear / reliability validation"
    if category == "environment":
        return "Environmental / transport / vibration testing"
    if category == "misuse":
        return "Usability / safety validation"
    return current_controls or "Design review / validation"


def estimate_cost(affected_parts: str, parts_df: pd.DataFrame) -> float:
    cost_map = get_part_cost_map(parts_df)
    total = 0.0
    for item in [x.strip() for x in str(affected_parts).split(",") if x.strip()]:
        total += cost_map.get(item, 0.0)
    return round(total, 2)


def infer_affected_parts(function_name: str, parts: List[str], index: int) -> str:
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return ", ".join(parts)
    start = index % len(parts)
    selection = [parts[start], parts[(start + 1) % len(parts)]]
    return ", ".join(dict.fromkeys(selection))


def calc_rpn(s: int, o: int, d: int) -> int:
    return safe_int(s, 0) * safe_int(o, 0) * safe_int(d, 0)


def calc_priority(rpn: float, cost: float) -> float:
    return round(float(rpn) * float(cost), 2)


def build_default_pdiagram(project: Dict) -> Dict:
    functions = parse_lines(project.get("main_functions", ""))
    parts = parse_lines(project.get("parts_list", ""))
    requirements = parse_lines(project.get("requirements", ""))

    system = project.get("product_name", "") or "System under analysis"
    ideal_function = "; ".join(functions[:3]) if functions else "Perform intended functions robustly"

    inputs = []
    if functions:
        inputs.extend([f"Functional demand: {fn}" for fn in functions[:4]])
    if parts:
        inputs.append(f"Key parts/components: {', '.join(parts[:4])}")
    if requirements:
        inputs.append(f"Main requirement: {requirements[0]}")

    control_factors = [
        "Geometry and architecture",
        "Critical dimensions / tolerances",
        "Material selection",
        "Assembly / process controls",
        "Detection and verification coverage",
    ]

    noise_factors = [
        "Tolerance variation",
        "Wear / aging",
        "Environmental conditions",
        "User misuse or abnormal operation",
        "Transport / installation variation",
    ]

    desired_outputs = requirements[:4] if requirements else [
        "Function achieved within specification",
        "Stable performance over life",
        "Safe and robust operation",
    ]

    undesired_outputs = [
        "Loss of function",
        "Degraded quality / reliability",
        "Field failure / customer issue",
    ]

    return {
        "system": system,
        "ideal_function": ideal_function,
        "inputs": inputs,
        "control_factors": control_factors,
        "noise_factors": noise_factors,
        "desired_outputs": desired_outputs,
        "undesired_outputs": undesired_outputs,
    }


def multiline_editor(label: str, key: str, value: List[str], help_text: str = "") -> List[str]:
    text = st.text_area(label, value=list_to_multiline(value), key=key, help=help_text, height=120)
    return parse_lines(text)


def build_fmea_rows(project: Dict, pdiagram: Dict, parts_df: pd.DataFrame) -> pd.DataFrame:
    functions = parse_lines(project.get("main_functions", ""))
    parts = [p for p in parse_lines(project.get("parts_list", "")) if p]
    fmea_type = project.get("fmea_type", "Design FMEA")
    templates = TEMPLATES_DFMEA if fmea_type == "Design FMEA" else TEMPLATES_PFMEA

    undesired_outputs = pdiagram.get("undesired_outputs", [])
    noise_factors = pdiagram.get("noise_factors", [])
    control_factors = pdiagram.get("control_factors", [])

    rows = []
    row_idx = 0

    for fn in functions:
        for i, template in enumerate(templates):
            failure_mode = f"{fn} {template['mode_suffix']}"
            effect = template["effect"]
            if undesired_outputs:
                effect = f"{effect}; undesired output: {undesired_outputs[i % len(undesired_outputs)]}"

            cause = template["cause"]
            if noise_factors:
                cause = f"{cause}; influenced by {noise_factors[i % len(noise_factors)]}"

            current_controls = template["controls"]
            if control_factors:
                current_controls = f"{current_controls}; current lever: {control_factors[i % len(control_factors)]}"

            category = infer_category(cause)
            actions = choose_actions(category, 3)
            tests = choose_tests(category, 5)
            affected_parts = infer_affected_parts(fn, parts, row_idx)
            replacement_cost = estimate_cost(affected_parts, parts_df)
            severity = template["severity"]
            occurrence = template["occurrence"]
            detectability = template["detectability"]
            rpn = calc_rpn(severity, occurrence, detectability)
            priority = calc_priority(rpn, replacement_cost)
            critical_parameter = infer_critical_parameter(fn, cause)
            detection_method = suggest_detection_method(current_controls, category)

            rows.append(
                {
                    "Function": fn,
                    "Requirement / Intended Output": pdiagram.get("ideal_function", ""),
                    "Failure Mode": failure_mode,
                    "Failure Effect": effect,
                    "Severity": severity,
                    "Failure Cause": cause,
                    "Cause Category": category.title(),
                    "Occurrence": occurrence,
                    "Current Controls": current_controls,
                    "Detection Method": detection_method,
                    "Detectability": detectability,
                    "RPN": rpn,
                    "Affected Parts": affected_parts,
                    "Replacement Cost": replacement_cost,
                    "Priority": priority,
                    "Recommended Action 1": actions[0],
                    "Recommended Action 2": actions[1],
                    "Recommended Action 3": actions[2],
                    "Recommended Tests / Checks": "; ".join(tests),
                    "Critical Parameter": critical_parameter,
                    "Owner": "",
                    "Due Date": "",
                    "Status": "Open",
                    "Validation Evidence": "",
                    "Residual Severity": severity,
                    "Residual Occurrence": max(1, occurrence - 1),
                    "Residual Detectability": max(1, detectability - 1),
                    "Residual RPN": calc_rpn(severity, max(1, occurrence - 1), max(1, detectability - 1)),
                }
            )
            row_idx += 1

    return pd.DataFrame(rows)


def recalculate_fmea(df: pd.DataFrame, parts_df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()

    df = df.copy()
    for col in ["Severity", "Occurrence", "Detectability", "Residual Severity", "Residual Occurrence", "Residual Detectability"]:
        if col in df.columns:
            df[col] = df[col].apply(lambda x: safe_int(x, 1))

    # If replacement cost missing, infer from parts
    if "Replacement Cost" in df.columns and "Affected Parts" in df.columns:
        df["Replacement Cost"] = df.apply(
            lambda row: safe_float(row["Replacement Cost"], estimate_cost(row["Affected Parts"], parts_df)), axis=1
        )

    df["RPN"] = df.apply(lambda row: calc_rpn(row["Severity"], row["Occurrence"], row["Detectability"]), axis=1)
    df["Priority"] = df.apply(lambda row: calc_priority(row["RPN"], safe_float(row["Replacement Cost"], 0.0)), axis=1)
    df["Residual RPN"] = df.apply(
        lambda row: calc_rpn(row.get("Residual Severity", row["Severity"]), row.get("Residual Occurrence", row["Occurrence"]), row.get("Residual Detectability", row["Detectability"])),
        axis=1,
    )
    return df


def to_excel_bytes(df: pd.DataFrame) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="FMEA")
    return output.getvalue()


def render_guidance() -> None:
    with st.expander("Rating guidance: Severity / Occurrence / Detectability"):
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**Severity (1–5)**")
            for k, v in SEVERITY_GUIDE.items():
                st.write(f"{k}: {v}")
        with c2:
            st.markdown("**Occurrence (1–4)**")
            for k, v in OCCURRENCE_GUIDE.items():
                st.write(f"{k}: {v}")
        with c3:
            st.markdown("**Detectability (1–3)**")
            for k, v in DETECTABILITY_GUIDE.items():
                st.write(f"{k}: {v}")


# ============================================================
# UI
# ============================================================
init_state()

st.title("FMEA Exercise Builder")
st.caption("Project setup → Upload references → P-Diagram → Parts & costs → FMEA → Actions → Dashboard → Export")
render_guidance()


tab_setup, tab_upload, tab_pdiagram, tab_costs, tab_fmea, tab_actions, tab_dashboard, tab_export = st.tabs(
    [
        "1. Project Setup",
        "2. Upload References",
        "3. P-Diagram",
        "4. Parts & Costs",
        "5. FMEA Draft",
        "6. Recommended Actions",
        "7. Risk Dashboard",
        "8. Export",
    ]
)


# ============================================================
# Tab 1 - Project setup
# ============================================================
with tab_setup:
    st.subheader("Project Information")
    col1, col2 = st.columns(2)

    with col1:
        st.session_state.project["user_name"] = st.text_input("User Name", value=st.session_state.project["user_name"])
        st.session_state.project["product_name"] = st.text_input("Product / Prototype Name", value=st.session_state.project["product_name"])
        st.session_state.project["fmea_type"] = st.selectbox(
            "FMEA Type",
            ["Design FMEA", "Manufacturing Process FMEA"],
            index=0 if st.session_state.project["fmea_type"] == "Design FMEA" else 1,
        )

    with col2:
        st.session_state.project["subsystem"] = st.text_input("Subsystem / Scope", value=st.session_state.project["subsystem"])
        st.session_state.project["product_description"] = st.text_area(
            "Product Description", value=st.session_state.project["product_description"], height=110
        )

    st.session_state.project["main_functions"] = st.text_area(
        "Main Functions (one per line)", value=st.session_state.project["main_functions"], height=130
    )
    st.session_state.project["parts_list"] = st.text_area(
        "Main Parts / Components (one per line)", value=st.session_state.project["parts_list"], height=130
    )
    st.session_state.project["requirements"] = st.text_area(
        "Main Specs / Requirements (one per line)", value=st.session_state.project["requirements"], height=130
    )

    c1, c2 = st.columns([1, 1])
    with c1:
        if st.button("Generate default P-Diagram from project info"):
            st.session_state.pdiagram = build_default_pdiagram(st.session_state.project)
            st.success("Default P-Diagram generated. Review and edit it in the P-Diagram tab.")
    with c2:
        if st.button("Reset project form"):
            st.session_state.project = DEFAULT_PROJECT.copy()
            st.session_state.fmea_df = pd.DataFrame()
            st.info("Project form reset.")


# ============================================================
# Tab 2 - Upload references
# ============================================================
with tab_upload:
    st.subheader("Reference Files")
    uploaded_files = st.file_uploader(
        "Upload previous FMEAs, risk lists, CADs, BOMs, PDFs, images, or reports",
        accept_multiple_files=True,
        type=["xlsx", "csv", "pdf", "docx", "png", "jpg", "jpeg", "txt"],
    )

    file_info = []
    if uploaded_files:
        for f in uploaded_files:
            file_info.append({"File Name": f.name, "Type": f.type, "Size (KB)": round(f.size / 1024, 2)})
        st.session_state.uploaded_files_info = file_info

    if st.session_state.uploaded_files_info:
        st.dataframe(pd.DataFrame(st.session_state.uploaded_files_info), use_container_width=True)
    else:
        st.info("No files uploaded yet.")

    st.markdown("**Tip**: First version stores the uploaded files as project references. You can later extend the app to parse Excel/CSV/PDF content.")


# ============================================================
# Tab 3 - P-Diagram
# ============================================================
with tab_pdiagram:
    st.subheader("P-Diagram Builder")

    if not st.session_state.pdiagram["system"] and st.session_state.project["product_name"]:
        st.session_state.pdiagram = build_default_pdiagram(st.session_state.project)

    st.session_state.pdiagram["system"] = st.text_input(
        "System / Item", value=st.session_state.pdiagram.get("system", "")
    )
    st.session_state.pdiagram["ideal_function"] = st.text_area(
        "Ideal Function", value=st.session_state.pdiagram.get("ideal_function", ""), height=100
    )

    c1, c2 = st.columns(2)
    with c1:
        st.session_state.pdiagram["inputs"] = multiline_editor(
            "Inputs / Signals / Energy", "pdiag_inputs", st.session_state.pdiagram.get("inputs", [])
        )
        st.session_state.pdiagram["control_factors"] = multiline_editor(
            "Control Factors", "pdiag_controls", st.session_state.pdiagram.get("control_factors", [])
        )
    with c2:
        st.session_state.pdiagram["noise_factors"] = multiline_editor(
            "Noise Factors", "pdiag_noise", st.session_state.pdiagram.get("noise_factors", [])
        )
        st.session_state.pdiagram["desired_outputs"] = multiline_editor(
            "Desired Outputs", "pdiag_desired", st.session_state.pdiagram.get("desired_outputs", [])
        )

    st.session_state.pdiagram["undesired_outputs"] = multiline_editor(
        "Undesired Outputs / Error States", "pdiag_undesired", st.session_state.pdiagram.get("undesired_outputs", [])
    )

    if st.button("Refresh P-Diagram from project info"):
        st.session_state.pdiagram = build_default_pdiagram(st.session_state.project)
        st.success("P-Diagram refreshed from project information.")

    with st.expander("Structured P-Diagram preview"):
        st.json(st.session_state.pdiagram)


# ============================================================
# Tab 4 - Parts & costs
# ============================================================
with tab_costs:
    st.subheader("Parts and Cost Table")
    parts_from_project = parse_lines(st.session_state.project.get("parts_list", ""))

    if parts_from_project:
        existing_parts = [str(x).strip() for x in st.session_state.parts_df.get("Part Name", []) if str(x).strip()]
        missing_parts = [p for p in parts_from_project if p not in existing_parts]
        if missing_parts:
            add_rows = pd.DataFrame(
                [{"Part Name": p, "Unit Cost": 0.0, "Default Qty Replaced": 1, "Notes": ""} for p in missing_parts]
            )
            st.session_state.parts_df = pd.concat([st.session_state.parts_df, add_rows], ignore_index=True)

    st.session_state.parts_df = st.data_editor(
        st.session_state.parts_df,
        num_rows="dynamic",
        use_container_width=True,
        key="parts_editor",
    )

    cost_map = get_part_cost_map(st.session_state.parts_df)
    total_defined = sum(v for v in cost_map.values())
    c1, c2 = st.columns(2)
    c1.metric("Parts with defined cost", len([v for v in cost_map.values() if v > 0]))
    c2.metric("Sum of listed unit costs", f"{total_defined:,.2f}")


# ============================================================
# Tab 5 - FMEA draft
# ============================================================
with tab_fmea:
    st.subheader("Generate and Edit FMEA")

    c1, c2 = st.columns([1, 1])
    with c1:
        if st.button("Generate FMEA from project + P-Diagram", type="primary"):
            st.session_state.fmea_df = build_fmea_rows(
                st.session_state.project, st.session_state.pdiagram, st.session_state.parts_df
            )
            st.success("FMEA draft generated.")
    with c2:
        if st.button("Clear FMEA table"):
            st.session_state.fmea_df = pd.DataFrame()
            st.info("FMEA table cleared.")

    if not st.session_state.fmea_df.empty:
        editable_df = st.data_editor(
            st.session_state.fmea_df,
            num_rows="dynamic",
            use_container_width=True,
            key="fmea_editor",
        )
        editable_df = recalculate_fmea(editable_df, st.session_state.parts_df)
        st.session_state.fmea_df = editable_df

        st.markdown("**Sorted by Priority**")
        st.dataframe(editable_df.sort_values(by="Priority", ascending=False), use_container_width=True)
    else:
        st.info("No FMEA generated yet.")


# ============================================================
# Tab 6 - Recommended actions
# ============================================================
with tab_actions:
    st.subheader("Recommended Actions and Validation Plan")

    if not st.session_state.fmea_df.empty:
        action_view = st.session_state.fmea_df[
            [
                "Function",
                "Failure Mode",
                "Cause Category",
                "Recommended Action 1",
                "Recommended Action 2",
                "Recommended Action 3",
                "Recommended Tests / Checks",
                "Critical Parameter",
                "Owner",
                "Due Date",
                "Status",
            ]
        ].copy()

        st.dataframe(action_view, use_container_width=True)

        st.markdown("### Action categories embedded in the app")
        st.markdown(
            """
- Redesign / architecture improvement
- Critical parameter definition
- Material / technology changes
- Reliability / life / margin testing
- Integration / usability / safety / regulatory checks
- Manufacturing controls / inspection / training
- SW / FW diagnostics and protection
            """
        )
    else:
        st.info("Generate the FMEA first to see recommended actions.")


# ============================================================
# Tab 7 - Dashboard
# ============================================================
with tab_dashboard:
    st.subheader("Risk Dashboard")

    if not st.session_state.fmea_df.empty:
        df = recalculate_fmea(st.session_state.fmea_df, st.session_state.parts_df)

        left, right = st.columns([1, 2])
        with left:
            functions = ["All"] + sorted(df["Function"].dropna().unique().tolist())
            selected_function = st.selectbox("Filter by Function", functions)
            min_sev = st.slider("Minimum Severity", 1, 5, 1)
            min_rpn = st.slider("Minimum RPN", 1, int(max(1, df["RPN"].max())), 1)
            min_priority = st.slider("Minimum Priority", 0.0, float(max(1.0, df["Priority"].max())), 0.0)

        filtered = df.copy()
        if selected_function != "All":
            filtered = filtered[filtered["Function"] == selected_function]
        filtered = filtered[
            (filtered["Severity"] >= min_sev)
            & (filtered["RPN"] >= min_rpn)
            & (filtered["Priority"] >= min_priority)
        ]

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Rows", len(filtered))
        k2.metric("Max RPN", int(filtered["RPN"].max()) if not filtered.empty else 0)
        k3.metric("Max Priority", f"{float(filtered['Priority'].max()):,.2f}" if not filtered.empty else "0.00")
        k4.metric("High Severity Rows (4-5)", int((filtered["Severity"] >= 4).sum()) if not filtered.empty else 0)

        if not filtered.empty:
            st.markdown("### Top Priority Failure Modes")
            top_priority = filtered.sort_values(by="Priority", ascending=False).head(10)
            st.bar_chart(top_priority.set_index("Failure Mode")[["Priority"]])

            st.markdown("### Top RPN Failure Modes")
            top_rpn = filtered.sort_values(by="RPN", ascending=False).head(10)
            st.bar_chart(top_rpn.set_index("Failure Mode")[["RPN"]])

            st.markdown("### Cost vs RPN")
            scatter_df = filtered[["Failure Mode", "Replacement Cost", "RPN", "Priority"]].copy()
            st.dataframe(scatter_df.sort_values(by="Priority", ascending=False), use_container_width=True)

            st.markdown("### Filtered Risk Table")
            st.dataframe(filtered.sort_values(by="Priority", ascending=False), use_container_width=True)
        else:
            st.warning("No rows match the selected filters.")
    else:
        st.info("Generate the FMEA first to populate the dashboard.")


# ============================================================
# Tab 8 - Export
# ============================================================
with tab_export:
    st.subheader("Export Results")

    if not st.session_state.fmea_df.empty:
        export_df = recalculate_fmea(st.session_state.fmea_df, st.session_state.parts_df)
        csv_bytes = export_df.to_csv(index=False).encode("utf-8")
        xlsx_bytes = to_excel_bytes(export_df)

        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "Download FMEA as CSV",
                data=csv_bytes,
                file_name="fmea_output.csv",
                mime="text/csv",
            )
        with c2:
            st.download_button(
                "Download FMEA as Excel",
                data=xlsx_bytes,
                file_name="fmea_output.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

        st.markdown("### Management summary")
        top5 = export_df.sort_values(by="Priority", ascending=False).head(5)[
            ["Function", "Failure Mode", "Severity", "RPN", "Replacement Cost", "Priority"]
        ]
        st.dataframe(top5, use_container_width=True)
    else:
        st.info("Nothing to export yet.")


st.sidebar.title("Quick Actions")
if st.sidebar.button("Generate default P-Diagram"):
    st.session_state.pdiagram = build_default_pdiagram(st.session_state.project)
    st.sidebar.success("P-Diagram generated")

if st.sidebar.button("Generate FMEA"):
    st.session_state.fmea_df = build_fmea_rows(st.session_state.project, st.session_state.pdiagram, st.session_state.parts_df)
    st.sidebar.success("FMEA generated")

st.sidebar.markdown("---")
st.sidebar.markdown("**Built-in improvements**")
st.sidebar.markdown(
    """
1. Scoring guidance  
2. Filters  
3. Recalculation logic  
4. Charts  
5. Function-specific templates  
6. P-Diagram step  
7. Critical parameter column  
8. Detection method field  
9. Owner / due date / status  
10. Validation evidence  
11. Residual risk  
12. CSV / Excel export
    """
)
