"""Synthetic payer coverage policies.

Everything here is made up for this project. It is modeled on the general shape of
commercial payer prior-authorization policies (service code, whether prior auth is
required, covered diagnoses, medical-necessity criteria), not copied from any payer.
"""

POLICIES = [
    {
        "id": "POL-IMG-001",
        "title": "MRI lumbar spine without contrast",
        "cpt": ["72148"],
        "prior_auth": True,
        "covered_dx_prefixes": ["M54.1", "M51.2", "M48.0", "M54.5"],
        "criteria": {"conservative_weeks": 6, "red_flags_override": True},
        "text": (
            "Advanced imaging of the lumbar spine (MRI 72148) requires prior authorization. "
            "Covered for lumbar radiculopathy, disc displacement, spinal stenosis or low back pain. "
            "Medical necessity: at least 6 weeks of conservative therapy such as physical therapy, "
            "NSAIDs or a home exercise program, unless red flags are documented: cauda equina "
            "symptoms, progressive neurological deficit, suspected malignancy, infection or fracture."
        ),
    },
    {
        "id": "POL-IMG-002",
        "title": "MRI knee without contrast",
        "cpt": ["73721"],
        "prior_auth": True,
        "covered_dx_prefixes": ["M23.2", "S83.2", "M17.1", "S83.5"],
        "criteria": {"conservative_weeks": 4, "red_flags_override": True},
        "text": (
            "MRI of the knee joint (73721) requires prior authorization. Covered for meniscal tear, "
            "ligament injury or knee osteoarthritis. Medical necessity: 4 weeks of conservative care "
            "(physical therapy, bracing, NSAIDs) unless mechanical symptoms such as locking, "
            "instability or an acute traumatic injury with effusion are documented."
        ),
    },
    {
        "id": "POL-IMG-003",
        "title": "CT head without contrast",
        "cpt": ["70450"],
        "prior_auth": False,
        "covered_dx_prefixes": ["S06", "R51", "G44", "R42", "S09.9"],
        "criteria": {},
        "text": (
            "CT of the head or brain without contrast (70450) does not require prior authorization. "
            "Covered for head injury, concussion, headache, dizziness. No additional documentation."
        ),
    },
    {
        "id": "POL-SLP-001",
        "title": "Attended in-lab polysomnography",
        "cpt": ["95810"],
        "prior_auth": True,
        "covered_dx_prefixes": ["G47.33", "G47.30", "G47.4"],
        "criteria": {"requires_hst_failed": True},
        "text": (
            "In-laboratory attended sleep study, polysomnography (95810), requires prior authorization. "
            "Covered for obstructive sleep apnea and narcolepsy. Medical necessity: a home sleep apnea "
            "test was non-diagnostic, failed, or is contraindicated (for example severe COPD, heart "
            "failure or a neuromuscular disorder)."
        ),
    },
    {
        "id": "POL-REH-001",
        "title": "Therapeutic exercise (physical therapy)",
        "cpt": ["97110"],
        "prior_auth": False,
        "covered_dx_prefixes": ["M54", "M25.5", "M17", "S83", "M75", "Z96.6"],
        "criteria": {"visit_limit_without_auth": 12},
        "text": (
            "Physical therapy therapeutic exercise (97110). No prior authorization for the first 12 "
            "visits per calendar year. Visits beyond 12 require prior authorization with a progress note."
        ),
    },
    {
        "id": "POL-SUR-001",
        "title": "Knee arthroscopy with meniscectomy",
        "cpt": ["29881"],
        "prior_auth": True,
        "covered_dx_prefixes": ["M23.2", "S83.2"],
        "criteria": {"conservative_weeks": 6, "requires_imaging_confirmation": True},
        "text": (
            "Arthroscopic knee surgery with meniscectomy (29881) requires prior authorization. Covered "
            "for meniscal tear. Medical necessity: tear confirmed on MRI and at least 6 weeks of failed "
            "conservative treatment such as physical therapy or injection."
        ),
    },
    {
        "id": "POL-CAR-001",
        "title": "Transthoracic echocardiogram",
        "cpt": ["93306"],
        "prior_auth": False,
        "covered_dx_prefixes": ["I", "R07", "R00", "R01", "R06.0", "Q2"],
        "criteria": {},
        "text": (
            "Transthoracic echocardiography, cardiac ultrasound (93306), does not require prior "
            "authorization. Covered for heart disease, chest pain, palpitations, murmur, dyspnea."
        ),
    },
    {
        "id": "POL-SUR-002",
        "title": "Laparoscopic gastric bypass",
        "cpt": ["43644"],
        "prior_auth": True,
        "covered_dx_prefixes": ["E66.01", "E66.2", "Z68.4", "Z68.35", "Z68.36", "Z68.37", "Z68.38", "Z68.39"],
        "criteria": {"bmi_min": 40, "bmi_min_with_comorbidity": 35, "diet_months": 6},
        "text": (
            "Bariatric surgery, laparoscopic gastric bypass (43644), requires prior authorization. "
            "Covered for morbid obesity. Medical necessity: BMI of 40 or more, or BMI of 35 or more with "
            "an obesity-related comorbidity (type 2 diabetes, hypertension, sleep apnea), and completion "
            "of a 6-month supervised weight-loss program."
        ),
    },
    {
        "id": "POL-LAB-001",
        "title": "BRCA1/BRCA2 genetic testing",
        "cpt": ["81162"],
        "prior_auth": True,
        "covered_dx_prefixes": ["Z80.3", "Z80.41", "C50", "Z15.0"],
        "criteria": {"requires_family_or_personal_history": True},
        "text": (
            "Hereditary breast and ovarian cancer gene analysis, BRCA1 BRCA2 (81162), requires prior "
            "authorization. Medical necessity: personal history of breast or ovarian cancer, or a "
            "first-degree relative with breast or ovarian cancer, or a known familial mutation."
        ),
    },
    {
        "id": "POL-DRG-001",
        "title": "Denosumab injection",
        "cpt": ["J0897"],
        "prior_auth": True,
        "covered_dx_prefixes": ["M81.0", "M80.0"],
        "criteria": {"tscore_max": -2.5, "fracture_override": True},
        "text": (
            "Denosumab injection drug (J0897) requires prior authorization. Covered for osteoporosis. "
            "Medical necessity: bone density T-score of -2.5 or lower, or a prior fragility fracture."
        ),
    },
]

BY_ID = {p["id"]: p for p in POLICIES}
BY_CPT = {c: p for p in POLICIES for c in p["cpt"]}
