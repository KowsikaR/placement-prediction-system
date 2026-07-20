from flask import (
    Flask,
    render_template,
    request,
    redirect,
    session,
    url_for,
    send_file
)

import os
import sys
import json
from io import BytesIO


# =========================================================
# PROJECT PATH
# =========================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ML_DIR = os.path.join(BASE_DIR, "ML")

if ML_DIR not in sys.path:
    sys.path.append(ML_DIR)


# =========================================================
# IMPORT ML PREDICTION
# =========================================================

try:
    from predict import predict_placement
except ImportError:
    predict_placement = None


# =========================================================
# FLASK APPLICATION
# =========================================================

app = Flask(__name__)

app.secret_key = "smart-placement-system-secret-key-2026"


# =========================================================
# COMMON FUNCTIONS
# =========================================================

STUDENT_RECORDS_FILE = os.path.join(BASE_DIR, "student_records.json")


def load_student_records():
    """Load all student records from a local JSON file."""
    if not os.path.exists(STUDENT_RECORDS_FILE):
        return []

    try:
        with open(STUDENT_RECORDS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_student_records(records):
    """Persist all student records to a local JSON file."""
    try:
        with open(STUDENT_RECORDS_FILE, "w", encoding="utf-8") as file:
            json.dump(records, file, indent=4, ensure_ascii=False)
    except OSError:
        pass


def get_form_value(*field_names, default=""):
    """
    Return the first available form value.
    """

    for field_name in field_names:
        value = request.form.get(field_name)

        if value is not None:
            if isinstance(value, str):
                return value.strip()

            return value

    return default


def convert_to_float(value, default=0.0):
    """
    Safely convert a value into float.
    """

    try:
        return float(value)

    except (TypeError, ValueError):
        return default


def convert_to_percentage(value):
    """
    Convert CGPA values into percentage.

    Example:
    8.2 becomes 82
    75 remains 75
    """

    number = convert_to_float(value)

    if 0 < number <= 10:
        return number * 10

    return number


def clamp(value, minimum=0, maximum=100):
    """
    Keep value between minimum and maximum.
    """

    return max(minimum, min(maximum, value))


def validate_score(value, field_name, minimum=0, maximum=100):
    """
    Validate academic and assessment scores.
    """

    if value < minimum or value > maximum:
        raise ValueError(
            f"{field_name} must be between "
            f"{minimum} and {maximum}."
        )


def round_probability(value):
    """
    Convert model probability into percentage.
    """

    probability = convert_to_float(value)

    if 0 <= probability <= 1:
        probability = probability * 100

    return int(round(clamp(probability)))


def get_placement_status(probability):
    """
    Return High, Medium or Low status.
    """

    if probability >= 80:
        return "HIGH"

    if probability >= 60:
        return "MEDIUM"

    return "LOW"


# =========================================================
# DEPARTMENT GROUP
# =========================================================

def get_department_group(department):
    """
    Identify department category.
    """

    value = (department or "").strip().lower()

    computer_keywords = [
        "computer",
        "software systems",
        "information technology",
        "artificial intelligence",
        "data science",
        "bca",
        "mca",
        "cyber",
        "b.tech",
        "msc cs",
        "m.sc cs"
    ]

    commerce_keywords = [
        "b.com",
        "m.com",
        "commerce",
        "accounting",
        "finance"
    ]

    management_keywords = [
        "bba",
        "mba",
        "management",
        "business administration"
    ]

    arts_keywords = [
        "ba english",
        "ba tamil",
        "ba history",
        "ba economics",
        "ba journalism",
        "arts",
        "english",
        "tamil",
        "history",
        "journalism"
    ]

    science_keywords = [
        "mathematics",
        "physics",
        "chemistry",
        "biotechnology",
        "microbiology",
        "electronics",
        "science"
    ]

    if any(keyword in value for keyword in computer_keywords):
        return "computer"

    if any(keyword in value for keyword in commerce_keywords):
        return "commerce"

    if any(keyword in value for keyword in management_keywords):
        return "management"

    if any(keyword in value for keyword in arts_keywords):
        return "arts"

    if any(keyword in value for keyword in science_keywords):
        return "science"

    return "other"


# =========================================================
# MULTIPLE VALUE PROCESSING
# =========================================================

def split_multiple_values(value):
    """
    Convert comma-separated value into a clean list.
    """

    if not value:
        return []

    if isinstance(value, list):
        raw_values = value
    else:
        raw_values = str(value).split(",")

    cleaned_values = []

    for item in raw_values:
        item = str(item).strip()

        if (
            item
            and item.lower() not in {
                "none",
                "select",
                "select skills",
                "select certification",
                "other"
            }
            and item not in cleaned_values
        ):
            cleaned_values.append(item)

    return cleaned_values


def get_multiple_form_values(field_name):
    """
    Receive values from either:

    1. Multiple HTML select fields
    2. Hidden comma-separated fields
    """

    submitted_values = request.form.getlist(field_name)

    final_values = []

    for submitted_value in submitted_values:
        final_values.extend(
            split_multiple_values(submitted_value)
        )

    return list(dict.fromkeys(final_values))


# =========================================================
# READINESS SCORE
# =========================================================

def calculate_readiness_score(
    academic_score,
    aptitude_score,
    communication_score,
    internship_completed,
    certification_count
):
    """
    Calculate overall student readiness score.
    """

    internship_score = (
        100 if internship_completed == 1 else 0
    )

    certification_score = min(
        100,
        certification_count * 20
    )

    readiness_score = (
        academic_score * 0.35
        + aptitude_score * 0.30
        + communication_score * 0.20
        + internship_score * 0.10
        + certification_score * 0.05
    )

    return int(
        round(
            clamp(readiness_score)
        )
    )


# =========================================================
# ELIGIBLE COMPANIES
# =========================================================

def get_eligible_companies(
    tenth,
    twelfth,
    ug_percentage,
    probability,
    department
):
    """
    Match student details with sample company criteria.
    """

    company_rules = [
        {
            "name": "TCS",
            "tenth": 60,
            "twelfth": 60,
            "ug": 60,
            "probability": 50
        },
        {
            "name": "Wipro",
            "tenth": 60,
            "twelfth": 60,
            "ug": 60,
            "probability": 50
        },
        {
            "name": "Infosys",
            "tenth": 60,
            "twelfth": 60,
            "ug": 65,
            "probability": 60
        },
        {
            "name": "Accenture",
            "tenth": 60,
            "twelfth": 60,
            "ug": 65,
            "probability": 60
        },
        {
            "name": "Cognizant",
            "tenth": 60,
            "twelfth": 60,
            "ug": 65,
            "probability": 60
        },
        {
            "name": "Capgemini",
            "tenth": 60,
            "twelfth": 60,
            "ug": 60,
            "probability": 50
        },
        {
            "name": "HCL",
            "tenth": 60,
            "twelfth": 60,
            "ug": 60,
            "probability": 50
        },
        {
            "name": "Zoho",
            "tenth": 55,
            "twelfth": 60,
            "ug": 65,
            "probability": 55
        },
        {
            "name": "Deloitte",
            "tenth": 60,
            "twelfth": 60,
            "ug": 70,
            "probability": 70
        },
        {
            "name": "IBM",
            "tenth": 60,
            "twelfth": 60,
            "ug": 70,
            "probability": 70
        }
    ]

    eligible_companies = []

    for company in company_rules:
        if (
            tenth >= company["tenth"]
            and twelfth >= company["twelfth"]
            and ug_percentage >= company["ug"]
            and probability >= company["probability"]
        ):
            eligible_companies.append(
                company["name"]
            )

    department_group = get_department_group(
        department
    )

    if department_group != "computer":
        non_technical_companies = [
            "HDFC Bank",
            "ICICI Bank",
            "Axis Bank",
            "Genpact",
            "Amazon Operations"
        ]

        if (
            tenth >= 55
            and twelfth >= 55
            and ug_percentage >= 55
            and probability >= 45
        ):
            eligible_companies.extend(
                non_technical_companies
            )

    eligible_companies = list(
        dict.fromkeys(eligible_companies)
    )

    if not eligible_companies:
        eligible_companies.append(
            "Entry-Level and Internship Opportunities"
        )

    return eligible_companies


# =========================================================
# IMPROVEMENT AREAS
# =========================================================

def get_improvement_areas(
    logical,
    quantitative,
    verbal,
    technical,
    communication,
    internship,
    department
):
    """
    Generate multiple student improvement suggestions.
    """

    improvement_areas = []

    if quantitative < 60:
        improvement_areas.append(
            "Practice quantitative aptitude questions regularly."
        )

    if logical < 60:
        improvement_areas.append(
            "Improve logical reasoning and problem-solving skills."
        )

    if verbal < 60:
        improvement_areas.append(
            "Practice grammar, vocabulary and verbal aptitude."
        )

    if communication < 60:
        improvement_areas.append(
            "Improve communication and presentation skills."
        )

    if (
        get_department_group(department) == "computer"
        and technical < 60
    ):
        improvement_areas.append(
            "Strengthen programming, database and technical concepts."
        )

    if internship == 0:
        improvement_areas.append(
            "Complete an internship or practical project."
        )

    if not improvement_areas:
        improvement_areas = [
            "Practice mock interviews.",
            "Improve your resume and LinkedIn profile.",
            "Participate in aptitude and technical mock tests."
        ]

    return improvement_areas[:6]


# =========================================================
# CERTIFICATION RECOMMENDATIONS
# =========================================================

def get_certification_recommendations(
    department,
    completed_certifications
):
    """Continuously recommend the next incomplete certifications."""

    department_group = get_department_group(department)

    certification_data = {
        "computer": [
            "AWS Certified Cloud Practitioner",
            "Microsoft Azure Fundamentals",
            "Python Programming Certification",
            "SQL and Database Certification",
            "Web Development Certification",
            "Data Analytics with Power BI",
            "Machine Learning Fundamentals",
            "Git and GitHub Certification",
            "Java Programming Certification",
            "Cybersecurity Fundamentals",
            "Cloud Computing Fundamentals",
            "Docker Fundamentals",
            "Linux Fundamentals",
            "Data Structures and Algorithms",
            "API Development with Python",
            "Advanced Python Programming",
            "Django Web Development",
            "FastAPI Backend Development",
            "React Frontend Development",
            "Full Stack Web Development",
            "AWS Solutions Architect Associate",
            "Microsoft Azure Administrator Associate",
            "Google Cloud Digital Leader",
            "DevOps Fundamentals",
            "Kubernetes Fundamentals",
            "CI/CD with GitHub Actions",
            "Database Design and Optimization",
            "Advanced SQL Certification",
            "MongoDB Developer Fundamentals",
            "Data Analytics Professional",
            "Artificial Intelligence Fundamentals",
            "Deep Learning Fundamentals",
            "Natural Language Processing Fundamentals",
            "Software Testing Fundamentals",
            "Agile and Scrum Fundamentals",
            "System Design Fundamentals",
            "Network Security Fundamentals",
            "Ethical Hacking Fundamentals",
            "UI/UX Design Fundamentals",
            "Generative AI Fundamentals"
        ],
        "commerce": [
            "Tally Prime Certification",
            "GST Practitioner Certification",
            "Advanced Excel Certification",
            "Power BI Certification",
            "Financial Accounting Certification",
            "Banking and Finance Certification",
            "NISM Certification",
            "Income Tax Fundamentals",
            "Financial Modelling Certification",
            "Business Communication Certification"
        ],
        "management": [
            "Digital Marketing Certification",
            "Human Resource Analytics",
            "Business Analytics Certification",
            "Project Management Fundamentals",
            "Six Sigma Yellow Belt",
            "CRM Certification",
            "Advanced Excel Certification",
            "Leadership and Team Management",
            "Sales Management Certification",
            "Entrepreneurship Fundamentals"
        ],
        "arts": [
            "Content Writing Certification",
            "Public Speaking Certification",
            "Digital Marketing Certification",
            "Adobe Photoshop Certification",
            "Creative Writing Certification",
            "Journalism Fundamentals",
            "Business Communication Certification",
            "Social Media Marketing",
            "Presentation Skills Certification"
        ],
        "science": [
            "Data Analysis with Excel",
            "Research Methodology Certification",
            "Laboratory Safety Certification",
            "Power BI Fundamentals",
            "Python for Data Analysis",
            "Bioinformatics Fundamentals",
            "Scientific Writing Certification",
            "Statistics Fundamentals",
            "Quality Control Fundamentals"
        ],
        "other": [
            "Microsoft Office Certification",
            "Advanced Excel Certification",
            "Business Communication Certification",
            "Digital Marketing Fundamentals",
            "Project Management Fundamentals",
            "Power BI Fundamentals",
            "Interview Skills Certification"
        ]
    }

    def normalize(value):
        ignored_words = {
            "certified", "certification", "certificate",
            "course", "fundamental", "fundamentals",
            "completed", "complete", "training"
        }
        cleaned = "".join(
            character.lower() if character.isalnum() else " "
            for character in str(value or "")
        )
        return " ".join(
            word for word in cleaned.split()
            if word not in ignored_words
        )

    completed_normalized = {
        normalize(item)
        for item in split_multiple_values(completed_certifications)
        if normalize(item)
    }

    available = certification_data.get(
        department_group,
        certification_data["other"]
    )

    pending = []
    for certification in available:
        normalized = normalize(certification)
        already_completed = any(
            normalized == completed
            or (normalized and completed and normalized in completed)
            or (normalized and completed and completed in normalized)
            for completed in completed_normalized
        )
        if not already_completed:
            pending.append(certification)

    return pending[:5]


# =========================================================
# ML PREDICTION
# =========================================================

def run_ml_prediction(
    tenth,
    twelfth,
    ug_percentage,
    aptitude_score,
    pg_percentage,
    internship
):
    """
    Run ML model when predict.py is available.

    Otherwise, calculate a safe demo probability.
    """

    if predict_placement is not None:
        try:
            result = predict_placement(
                tenth,
                twelfth,
                ug_percentage,
                aptitude_score,
                pg_percentage,
                internship
            )

            if isinstance(result, tuple):
                if len(result) == 3:
                    return result

                if len(result) == 2:
                    prediction_label = result[0]
                    probability = result[1]

                    return (
                        prediction_label,
                        probability,
                        "ML model loaded successfully"
                    )

            return (
                "Placed" if result else "Not Placed",
                result,
                "ML model loaded successfully"
            )

        except Exception as error:
            print("ML prediction error:", error)

    fallback_probability = (
        tenth * 0.10
        + twelfth * 0.10
        + ug_percentage * 0.30
        + pg_percentage * 0.20
        + aptitude_score * 0.25
        + internship * 5
    )

    fallback_probability = clamp(
        fallback_probability
    )

    prediction_label = (
        "Placed"
        if fallback_probability >= 60
        else "Not Placed"
    )

    return (
        prediction_label,
        fallback_probability,
        "Demo calculation used"
    )


# =========================================================
# FORM PROCESSING
# =========================================================

def process_prediction_form():
    """
    Read student form and generate prediction.
    """

    name = get_form_value(
        "name",
        default="Student"
    )

    roll_number = get_form_value(
        "roll_no",
        "roll_number",
        default=session.get(
            "student_roll_number",
            ""
        )
    ).upper()

    email = get_form_value("email")

    department = get_form_value(
        "department",
        default="Other"
    )

    skills_list = get_multiple_form_values(
        "skills"
    )

    certifications_list = get_multiple_form_values(
        "certification"
    )

    other_skill = get_form_value(
        "other_skill",
        "custom_skill"
    )

    other_certification = get_form_value(
        "other_certification",
        "custom_certification"
    )

    if other_skill:
        skills_list.extend(
            split_multiple_values(other_skill)
        )

    if other_certification:
        certifications_list.extend(
            split_multiple_values(
                other_certification
            )
        )

    skills_list = list(
        dict.fromkeys(skills_list)
    )

    certifications_list = list(
        dict.fromkeys(certifications_list)
    )

    skills_text = ", ".join(
        skills_list
    )

    certifications_text = ", ".join(
        certifications_list
    )

    tenth = convert_to_float(
        get_form_value(
            "tenth_percentage",
            "tenth"
        )
    )

    twelfth = convert_to_float(
        get_form_value(
            "twelfth_percentage",
            "twelfth"
        )
    )

    ug_raw = convert_to_float(
        get_form_value(
            "ug_percentage",
            "ug"
        )
    )

    ug_percentage = convert_to_percentage(
        ug_raw
    )

    pg_raw = convert_to_float(
        get_form_value(
            "pg_cgpa",
            "pg_percentage",
            "pg"
        )
    )

    pg_percentage = convert_to_percentage(
        pg_raw
    )

    communication = convert_to_float(
        get_form_value(
            "communication_score",
            "communication"
        )
    )

    logical = convert_to_float(
        get_form_value(
            "logical_score",
            "logical"
        )
    )

    quantitative = convert_to_float(
        get_form_value(
            "quantitative_score",
            "quantitative"
        )
    )

    verbal = convert_to_float(
        get_form_value(
            "verbal_score",
            "verbal"
        )
    )

    technical_raw = get_form_value(
        "technical_score",
        "technical",
        default="NA"
    )

    department_group = get_department_group(
        department
    )

    if (
        department_group != "computer"
        or str(technical_raw).upper() == "NA"
    ):
        technical = 0
        technical_display = "NA"

    else:
        technical = convert_to_float(
            technical_raw
        )

        technical_display = int(
            round(technical)
        )

    internship_raw = get_form_value(
        "internship",
        default="No"
    )

    internship = (
        1
        if internship_raw.strip().lower()
        in {
            "yes",
            "1",
            "true",
            "completed"
        }
        else 0
    )

    required_fields = {
        "Student name": name,
        "Roll number": roll_number,
        "Email address": email,
        "Department": department,
        "Skills": skills_text
    }

    for field_name, field_value in required_fields.items():
        if not field_value:
            raise ValueError(
                f"{field_name} is required."
            )

    validate_score(
        tenth,
        "10th percentage"
    )

    validate_score(
        twelfth,
        "12th percentage"
    )

    validate_score(
        ug_percentage,
        "UG percentage"
    )

    validate_score(
        pg_percentage,
        "PG percentage"
    )

    validate_score(
        communication,
        "Communication score"
    )

    validate_score(
        logical,
        "Logical score"
    )

    validate_score(
        quantitative,
        "Quantitative score"
    )

    validate_score(
        verbal,
        "Verbal score"
    )

    if department_group == "computer":
        validate_score(
            technical,
            "Technical score"
        )

        aptitude_scores = [
            logical,
            quantitative,
            verbal,
            technical
        ]

    else:
        aptitude_scores = [
            logical,
            quantitative,
            verbal
        ]

    aptitude_score = sum(
        aptitude_scores
    ) / len(aptitude_scores)

    academic_score = (
        tenth
        + twelfth
        + ug_percentage
        + pg_percentage
    ) / 4

    prediction_label, raw_probability, model_status = (
        run_ml_prediction(
            tenth=tenth,
            twelfth=twelfth,
            ug_percentage=ug_percentage,
            aptitude_score=aptitude_score,
            pg_percentage=pg_percentage,
            internship=internship
        )
    )

    model_probability = round_probability(
        raw_probability
    )

    profile_probability = (
        tenth * 0.10
        + twelfth * 0.10
        + ug_percentage * 0.25
        + pg_percentage * 0.15
        + aptitude_score * 0.20
        + communication * 0.15
        + internship * 5
    )

    probability = int(
        round(
            model_probability * 0.50
            + profile_probability * 0.50
        )
    )

    probability = int(
        clamp(probability, maximum=92)
    )

    status = get_placement_status(
        probability
    )

    profiles = session.get(
        "student_profiles",
        {}
    )

    current_profile = profiles.get(
        roll_number,
        {}
    )

    previous_certifications = current_profile.get(
        "completed_certifications",
        []
    )

    completed_certifications = list(
        previous_certifications
    )

    completed_lower = {
        certification.lower()
        for certification in completed_certifications
    }

    for certification in certifications_list:
        if certification.lower() not in completed_lower:
            completed_certifications.append(
                certification
            )

            completed_lower.add(
                certification.lower()
            )

    readiness_score = calculate_readiness_score(
        academic_score=academic_score,
        aptitude_score=aptitude_score,
        communication_score=communication,
        internship_completed=internship,
        certification_count=len(
            completed_certifications
        )
    )

    eligible_companies = get_eligible_companies(
        tenth=tenth,
        twelfth=twelfth,
        ug_percentage=ug_percentage,
        probability=probability,
        department=department
    )

    improvement_areas = get_improvement_areas(
        logical=logical,
        quantitative=quantitative,
        verbal=verbal,
        technical=technical,
        communication=communication,
        internship=internship,
        department=department
    )

    recommended_certifications = (
        get_certification_recommendations(
            department,
            completed_certifications
        )
    )

    saved_form_data = {
        "name": name,
        "roll_no": roll_number,
        "email": email,
        "department": department,
        "skills": skills_text,
        "certification": certifications_text,
        "tenth_percentage": tenth,
        "twelfth_percentage": twelfth,
        "ug_percentage": ug_raw,
        "pg_cgpa": pg_raw,
        "communication_score": communication,
        "logical_score": logical,
        "quantitative_score": quantitative,
        "verbal_score": verbal,
        "technical_score": technical_display,
        "internship": (
            "Yes" if internship else "No"
        )
    }

    prediction_result = {
        "name": name,
        "roll_no": roll_number,
        "email": email,
        "department": department,
        "skills": skills_text,
        "skills_list": skills_list,
        "internship": (
            "Yes" if internship else "No"
        ),
        "tenth": round(tenth, 2),
        "twelfth": round(twelfth, 2),
        "ug_percentage": round(
            ug_percentage,
            2
        ),
        "pg_cgpa": round(
            pg_raw,
            2
        ),
        "communication": int(
            round(communication)
        ),
        "logical": int(round(logical)),
        "quantitative": int(
            round(quantitative)
        ),
        "verbal": int(round(verbal)),
        "technical": technical_display,
        "aptitude_score": int(
            round(aptitude_score)
        ),
        "academic": int(
            round(academic_score)
        ),
        "probability": probability,
        "initial_probability": probability,
        "initial_completed_certification_count": len(completed_certifications),
        "certification_improvement": 0,
        "status": status,
        "readiness_score": readiness_score,
        "companies": eligible_companies,
        "areas": improvement_areas,
        "certifications": recommended_certifications,
        "completed_certifications": (
            completed_certifications
        ),
        "model_accuracy": 83.72,
        "model_status": model_status,
        "prediction_label": prediction_label
    }

    previous_history = current_profile.get(
        "history",
        []
    )

    history_entry = {
        "probability": probability,
        "readiness_score": readiness_score,
        "status": status,
        "completed_certifications": list(
            completed_certifications
        )
    }

    history = previous_history + [
        history_entry
    ]

    student_record = {
        **prediction_result,
        "history": history
    }

    profiles[roll_number] = {
        "form_data": saved_form_data,
        "prediction_result": prediction_result,
        "completed_certifications": (
            completed_certifications
        ),
        "student_record": student_record,
        "history": history
    }

    session["student_profiles"] = profiles
    session["form_data"] = saved_form_data
    session["prediction_result"] = prediction_result
    session["completed_certifications"] = (
        completed_certifications
    )

    student_records = load_student_records()

    student_records = [
        record
        for record in student_records
        if record.get("roll_no") != roll_number
    ]

    student_records.append(student_record)
    save_student_records(student_records)

    session.modified = True

    return prediction_result


# =========================================================
# HOME PAGE
# =========================================================

@app.route("/")
def home():
    return render_template(
        "index.html"
    )


@app.route("/index")
def index():
    return render_template(
        "index.html"
    )


# =========================================================
# STUDENT LOGIN
# =========================================================

@app.route(
    "/student-login",
    methods=["GET", "POST"]
)
def student_login():
    if request.method == "POST":
        roll_number = get_form_value(
            "roll_number",
            "roll_no"
        ).upper()

        password = get_form_value(
            "password"
        )

        if not roll_number or not password:
            return render_template(
                "student_login.html",
                error_message=(
                    "Enter roll number and password."
                )
            )

        expected_password = (
            f"{roll_number}@"
        )

        if password != expected_password:
            return render_template(
                "student_login.html",
                error_message=(
                    "Invalid roll number or password."
                )
            )

        session["student_logged_in"] = True
        session["student_roll_number"] = (
            roll_number
        )

        profiles = session.get(
            "student_profiles",
            {}
        )

        profile = profiles.get(
            roll_number
        )

        # Load the student's permanently saved data after logout/login.
        if not profile:
            student_records = load_student_records()

            saved_record = next(
                (
                    record
                    for record in student_records
                    if str(record.get("roll_no", "")).upper()
                    == roll_number
                ),
                None
            )

            if saved_record:
                saved_form_data = {
                    "name": saved_record.get("name", ""),
                    "roll_no": saved_record.get("roll_no", roll_number),
                    "email": saved_record.get("email", ""),
                    "department": saved_record.get("department", ""),
                    "skills": saved_record.get("skills", ""),
                    "certification": ", ".join(
                        saved_record.get(
                            "completed_certifications",
                            []
                        )
                    ),
                    "tenth_percentage": saved_record.get("tenth", ""),
                    "twelfth_percentage": saved_record.get("twelfth", ""),
                    "ug_percentage": saved_record.get("ug_percentage", ""),
                    "pg_cgpa": saved_record.get("pg_cgpa", ""),
                    "communication_score": saved_record.get(
                        "communication",
                        ""
                    ),
                    "logical_score": saved_record.get("logical", ""),
                    "quantitative_score": saved_record.get(
                        "quantitative",
                        ""
                    ),
                    "verbal_score": saved_record.get("verbal", ""),
                    "technical_score": saved_record.get(
                        "technical",
                        "NA"
                    ),
                    "internship": saved_record.get("internship", "No")
                }

                saved_prediction = dict(saved_record)
                saved_prediction.pop("history", None)

                profile = {
                    "form_data": saved_form_data,
                    "prediction_result": saved_prediction,
                    "completed_certifications": saved_record.get(
                        "completed_certifications",
                        []
                    ),
                    "student_record": saved_record,
                    "history": saved_record.get("history", [])
                }

                profiles[roll_number] = profile
                session["student_profiles"] = profiles

        if profile:
            session["form_data"] = profile.get(
                "form_data",
                {}
            )

            session["prediction_result"] = (
                profile.get(
                    "prediction_result",
                    {}
                )
            )

            session[
                "completed_certifications"
            ] = profile.get(
                "completed_certifications",
                []
            )

        else:
            session.pop(
                "form_data",
                None
            )

            session.pop(
                "prediction_result",
                None
            )

            session.pop(
                "completed_certifications",
                None
            )

        return redirect(
            url_for(
                "student_dashboard"
            )
        )

    return render_template(
        "student_login.html"
    )


# =========================================================
# ADMIN LOGIN
# =========================================================

@app.route(
    "/admin-login",
    methods=["GET", "POST"]
)
def admin_login():
    if request.method == "POST":
        username = get_form_value(
            "username"
        )

        password = get_form_value(
            "password"
        )

        if (
            username == "admin"
            and password == "admin@123"
        ):
            session["admin_logged_in"] = True

            return redirect(
                url_for(
                    "admin_dashboard"
                )
            )

        return render_template(
            "admin_login.html",
            error_message=(
                "Invalid admin username or password."
            )
        )

    return render_template(
        "admin_login.html"
    )


# =========================================================
# STUDENT DASHBOARD
# =========================================================

@app.route("/student-dashboard")
def student_dashboard():
    roll_number = session.get(
        "student_roll_number",
        ""
    )

    profiles = session.get(
        "student_profiles",
        {}
    )

    profile = profiles.get(
        roll_number,
        {}
    )

    student_data = profile.get(
        "form_data",
        session.get(
            "form_data",
            {}
        )
    )

    prediction_result = profile.get(
        "prediction_result",
        session.get(
            "prediction_result",
            {}
        )
    )

    history = profile.get(
        "history",
        []
    )

    return render_template(
        "student_dashboard.html",
        student=student_data,
        student_data=student_data,
        prediction_result=prediction_result,
        probability=prediction_result.get(
            "probability",
            0
        ),
        readiness_score=prediction_result.get(
            "readiness_score",
            0
        ),
        history=history
    )


# =========================================================
# STUDENT FORM
# =========================================================

@app.route(
    "/student-form",
    methods=["GET", "POST"]
)
def student_form():
    if request.method == "POST":
        try:
            prediction_result = (
                process_prediction_form()
            )

            return render_template(
                "prediction.html",
                **prediction_result
            )

        except (
            ValueError,
            TypeError,
            KeyError
        ) as error:
            print(
                "Student form error:",
                error
            )

            entered_data = (
                request.form.to_dict()
            )

            entered_data["skills"] = (
                ", ".join(
                    get_multiple_form_values(
                        "skills"
                    )
                )
            )

            entered_data[
                "certification"
            ] = ", ".join(
                get_multiple_form_values(
                    "certification"
                )
            )

            return render_template(
                "student_form.html",
                student=entered_data,
                saved=entered_data,
                error_message=str(error)
            )

        except Exception as error:
            print(
                "Prediction error:",
                error
            )

            entered_data = (
                request.form.to_dict()
            )

            return render_template(
                "student_form.html",
                student=entered_data,
                saved=entered_data,
                error_message=(
                    "Prediction could not be generated. "
                    "Check the entered details and ML files."
                )
            )

    roll_number = session.get(
        "student_roll_number",
        ""
    )

    profiles = session.get(
        "student_profiles",
        {}
    )

    profile = profiles.get(
        roll_number,
        {}
    )

    saved_form_data = dict(
        profile.get(
            "form_data",
            session.get(
                "form_data",
                {}
            )
        )
    )

    if not saved_form_data:
        saved_form_data = {
            "roll_no": roll_number
        }

    elif not saved_form_data.get(
        "roll_no"
    ):
        saved_form_data[
            "roll_no"
        ] = roll_number

    return render_template(
        "student_form.html",
        student=saved_form_data,
        saved=saved_form_data
    )


# =========================================================
# PREDICTION PAGE
# =========================================================

@app.route(
    "/prediction",
    methods=["GET", "POST"]
)
def prediction():
    if request.method == "POST":
        try:
            prediction_result = (
                process_prediction_form()
            )

            return render_template(
                "prediction.html",
                **prediction_result
            )

        except Exception as error:
            print(
                "Prediction route error:",
                error
            )

            return redirect(
                url_for(
                    "student_form"
                )
            )

    prediction_result = session.get(
        "prediction_result"
    )

    if not prediction_result:
        return redirect(
            url_for(
                "student_form"
            )
        )

    return render_template(
        "prediction.html",
        **prediction_result
    )


# =========================================================
# UPDATE CERTIFICATION
# =========================================================

@app.route(
    "/update-certification",
    methods=["GET", "POST"]
)
def update_certification():
    roll_number = str(
        session.get("student_roll_number", "")
    ).strip().upper()

    profiles = session.get("student_profiles", {})
    profile = profiles.get(roll_number, {})

    form_data = profile.get(
        "form_data",
        session.get("form_data", {})
    ) or {}

    prediction_result = profile.get(
        "prediction_result",
        session.get("prediction_result", {})
    ) or {}

    completed_certifications = list(dict.fromkeys(
        split_multiple_values(
            profile.get(
                "completed_certifications",
                session.get(
                    "completed_certifications",
                    prediction_result.get(
                        "completed_certifications",
                        []
                    )
                )
            )
        )
    ))

    department = prediction_result.get(
        "department",
        form_data.get("department", "Other")
    )

    success_message = None
    error_message = None

    if request.method == "POST":
        # Support all likely HTML field names.
        new_certifications = []
        for field_name in (
            "certification",
            "certifications",
            "completed_certification",
            "completed_certifications",
            "new_certification",
            "certificate",
            "certificate_name",
            "selected_certification",
            "recommended_certification"
        ):
            new_certifications.extend(
                get_multiple_form_values(field_name)
            )

        for field_name in (
            "other_certification",
            "custom_certification",
            "manual_certification"
        ):
            manual_value = get_form_value(field_name)
            if manual_value:
                new_certifications.extend(
                    split_multiple_values(manual_value)
                )

        new_certifications = list(dict.fromkeys(
            split_multiple_values(new_certifications)
        ))

        if not new_certifications:
            error_message = (
                "Select or enter at least one certification."
            )
        else:
            existing_lower = {
                item.strip().lower()
                for item in completed_certifications
            }

            added_items = []
            for certification in new_certifications:
                key = certification.strip().lower()
                if key and key not in existing_lower:
                    completed_certifications.append(certification)
                    existing_lower.add(key)
                    added_items.append(certification)

            if not added_items:
                error_message = (
                    "The selected certification is already completed."
                )
            else:
                added_count = len(added_items)

                recommendations = get_certification_recommendations(
                    department,
                    completed_certifications
                )

                current_probability_before_update = float(
                    prediction_result.get("probability", 0) or 0
                )

                stored_total_improvement = float(
                    prediction_result.get(
                        "certification_improvement",
                        prediction_result.get("total_improvement", 0)
                    ) or 0
                )

                # Preserve the true baseline even for older saved records.
                initial_probability = float(
                    prediction_result.get(
                        "initial_probability",
                        max(
                            0,
                            current_probability_before_update
                            - stored_total_improvement
                        )
                    ) or 0
                )

                initial_count = int(
                    prediction_result.get(
                        "initial_completed_certification_count",
                        max(
                            0,
                            len(completed_certifications) - added_count
                        )
                    ) or 0
                )

                # Certification improvement is tracked separately from
                # placement probability. Probability may already be capped at
                # 92%, but completed certifications must still increase the
                # Total Improvement value.
                completed_after_initial = max(
                    0,
                    len(completed_certifications) - initial_count
                )

                count_based_improvement = completed_after_initial * 2
                added_based_improvement = (
                    stored_total_improvement + (added_count * 2)
                )

                new_total_improvement = round(
                    max(
                        stored_total_improvement,
                        count_based_improvement,
                        added_based_improvement
                    ),
                    2
                )

                # Keep probability capped at 92 without resetting the
                # separately tracked certification improvement.
                new_probability = min(
                    92,
                    current_probability_before_update + (added_count * 2)
                )

                readiness_score = min(
                    100,
                    int(
                        prediction_result.get(
                            "readiness_score",
                            0
                        ) or 0
                    ) + added_count * 2
                )

                prediction_result.update({
                    "completed_certifications": completed_certifications,
                    "certifications": recommendations,
                    "recommendations": recommendations,
                    "next_recommendations": recommendations,
                    "probability": new_probability,
                    "readiness_score": readiness_score,
                    "status": get_placement_status(new_probability),
                    "initial_probability": initial_probability,
                    "initial_completed_certification_count": initial_count,
                    "certification_improvement": new_total_improvement,
                    "total_improvement": new_total_improvement,
                    "improvement_value": new_total_improvement
                })

                history = list(profile.get("history", []))
                history.append({
                    "probability": new_probability,
                    "readiness_score": readiness_score,
                    "status": prediction_result["status"],
                    "completed_certifications": list(
                        completed_certifications
                    )
                })

                profile.update({
                    "form_data": form_data,
                    "prediction_result": prediction_result,
                    "completed_certifications": completed_certifications,
                    "history": history,
                    "student_record": {
                        **prediction_result,
                        "history": history
                    }
                })

                profiles[roll_number] = profile
                session["student_profiles"] = profiles
                session["completed_certifications"] = (
                    completed_certifications
                )
                session["prediction_result"] = prediction_result
                session.modified = True

                # Update an existing JSON record or create it when missing.
                student_records = load_student_records()
                updated_record = {
                    **form_data,
                    **prediction_result,
                    "roll_no": roll_number,
                    "history": history
                }

                record_found = False
                for index, student in enumerate(student_records):
                    if str(
                        student.get("roll_no", "")
                    ).strip().upper() == roll_number:
                        student_records[index] = {
                            **student,
                            **updated_record
                        }
                        record_found = True
                        break

                if not record_found:
                    student_records.append(updated_record)

                save_student_records(student_records)

                success_message = (
                    f"{added_count} certification"
                    f"{'s' if added_count > 1 else ''} "
                    "added successfully. New recommendations are ready."
                )

    recommendations = get_certification_recommendations(
        department,
        completed_certifications
    )

    # When the certification pathway is completed, move the student
    # to aptitude/interview preparation instead of showing an empty box.
    pathway_completed = len(recommendations) == 0
    next_stage_suggestions = []
    if pathway_completed:
        next_stage_suggestions = get_improvement_areas(
            logical=convert_to_float(
                prediction_result.get("logical", 0)
            ),
            quantitative=convert_to_float(
                prediction_result.get("quantitative", 0)
            ),
            verbal=convert_to_float(
                prediction_result.get("verbal", 0)
            ),
            technical=convert_to_float(
                prediction_result.get("technical", 0)
            ),
            communication=convert_to_float(
                prediction_result.get("communication", 0)
            ),
            internship=(
                1 if str(
                    prediction_result.get("internship", "No")
                ).lower() == "yes" else 0
            ),
            department=department
        )

    prediction_result["certifications"] = recommendations
    prediction_result["recommendations"] = recommendations

    return render_template(
        "update_certification.html",
        department=department,
        certifications=recommendations,
        recommendations=recommendations,
        next_recommendations=recommendations,
        completed_certifications=completed_certifications,
        prediction_result=prediction_result,
        success_message=success_message,
        error_message=error_message,
        pathway_completed=pathway_completed,
        next_stage_suggestions=next_stage_suggestions,
        aptitude_suggestions=next_stage_suggestions
    )


# =========================================================
# IMPROVEMENT ANALYSIS
# =========================================================

@app.route("/improvement-analysis")
def improvement_analysis():
    roll_number = str(
        session.get("student_roll_number", "")
    ).strip().upper()

    profiles = session.get("student_profiles", {})
    profile = profiles.get(roll_number, {})

    prediction_result = profile.get(
        "prediction_result",
        session.get("prediction_result", {})
    ) or {}

    # Restore from JSON when the browser session does not contain data.
    if not prediction_result and roll_number:
        for record in load_student_records():
            if str(
                record.get("roll_no", "")
            ).strip().upper() == roll_number:
                prediction_result = dict(record)
                prediction_result.pop("history", None)
                break

    current_probability = float(
        prediction_result.get("probability", 0) or 0
    )
    initial_probability = float(
        prediction_result.get(
            "initial_probability",
            current_probability
        ) or 0
    )
    stored_improvement = float(
        prediction_result.get(
            "certification_improvement",
            prediction_result.get(
                "total_improvement",
                prediction_result.get("improvement_value", 0)
            )
        ) or 0
    )

    calculated_improvement = max(
        0,
        current_probability - initial_probability
    )

    # Old records may have saved initial_probability incorrectly.
    history = profile.get("history", []) or []
    history_improvement = 0
    if history:
        history_probabilities = [
            float(item.get("probability", 0) or 0)
            for item in history
            if isinstance(item, dict)
        ]
        if history_probabilities:
            history_improvement = max(
                0,
                max(history_probabilities) - min(history_probabilities)
            )

    completed_certifications = list(dict.fromkeys(
        split_multiple_values(
            profile.get(
                "completed_certifications",
                session.get(
                    "completed_certifications",
                    prediction_result.get(
                        "completed_certifications",
                        []
                    )
                )
            )
        )
    ))

    initial_certification_count = int(
        prediction_result.get(
            "initial_completed_certification_count",
            len(completed_certifications)
        ) or 0
    )

    certification_count_improvement = max(
        0,
        len(completed_certifications)
        - initial_certification_count
    ) * 2

    improvement_value = round(
        max(
            stored_improvement,
            calculated_improvement,
            history_improvement,
            certification_count_improvement
        ),
        2
    )

    # Repair older saved records automatically.
    prediction_result["certification_improvement"] = improvement_value
    prediction_result["total_improvement"] = improvement_value
    prediction_result["improvement_value"] = improvement_value

    department = prediction_result.get("department", "Other")

    improvement_areas = get_improvement_areas(
        logical=convert_to_float(
            prediction_result.get("logical", 0)
        ),
        quantitative=convert_to_float(
            prediction_result.get("quantitative", 0)
        ),
        verbal=convert_to_float(
            prediction_result.get("verbal", 0)
        ),
        technical=convert_to_float(
            prediction_result.get("technical", 0)
        ),
        communication=convert_to_float(
            prediction_result.get("communication", 0)
        ),
        internship=(
            1 if str(
                prediction_result.get("internship", "No")
            ).strip().lower() == "yes" else 0
        ),
        department=department
    )

    next_recommendations = get_certification_recommendations(
        department,
        completed_certifications
    )

    # Persist repaired improvement and recommendation values.
    prediction_result["certifications"] = next_recommendations
    prediction_result["recommendations"] = next_recommendations
    prediction_result["next_recommendations"] = next_recommendations

    if roll_number:
        profile["prediction_result"] = prediction_result
        profile["completed_certifications"] = completed_certifications
        profiles[roll_number] = profile
        session["student_profiles"] = profiles
        session["prediction_result"] = prediction_result
        session["completed_certifications"] = completed_certifications
        session.modified = True

        records = load_student_records()
        for index, record in enumerate(records):
            if str(record.get("roll_no", "")).strip().upper() == roll_number:
                records[index] = {
                    **record,
                    **prediction_result,
                    "completed_certifications": completed_certifications
                }
                break
        save_student_records(records)

    # Provide different aliases because old and new HTML versions
    # may use different variable names.
    return render_template(
        "improvement_analysis.html",
        prediction_result=prediction_result,
        student=prediction_result,
        initial_probability=initial_probability,
        current_probability=current_probability,
        probability=current_probability,
        improvement_value=improvement_value,
        certification_improvement=improvement_value,
        readiness_score=prediction_result.get(
            "readiness_score",
            0
        ),
        completed_certifications=completed_certifications,
        next_recommendations=next_recommendations,
        recommendations=next_recommendations,
        certifications=next_recommendations,
        improvement_areas=improvement_areas,
        improvement_suggestions=improvement_areas,
        areas=improvement_areas,
        aptitude_suggestions=improvement_areas
    )


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@app.route("/admin-dashboard")
def admin_dashboard():
    student_records = load_student_records()

    # Also include records that exist in the current Flask session.
    profiles = session.get("student_profiles", {})
    records_by_roll = {}

    for record in student_records:
        roll = str(record.get("roll_no", "")).strip().upper()
        if roll:
            records_by_roll[roll] = dict(record)

    for roll, profile in profiles.items():
        form_data = profile.get("form_data", {}) or {}
        prediction_data = profile.get("prediction_result", {}) or {}
        session_record = {
            **form_data,
            **prediction_data,
            "roll_no": str(roll).strip().upper(),
            "completed_certifications": profile.get(
                "completed_certifications",
                prediction_data.get(
                    "completed_certifications",
                    []
                )
            ),
            "history": profile.get("history", [])
        }
        records_by_roll[str(roll).strip().upper()] = {
            **records_by_roll.get(
                str(roll).strip().upper(),
                {}
            ),
            **session_record
        }

    prepared_students = []

    for student in records_by_roll.values():
        prepared = dict(student)

        prepared["name"] = prepared.get(
            "name",
            prepared.get("student_name", "Student")
        )
        prepared["roll_no"] = prepared.get(
            "roll_no",
            prepared.get("roll_number", "")
        )
        prepared["department"] = prepared.get(
            "department",
            prepared.get("course", "Not Available")
        )
        prepared["probability"] = prepared.get(
            "probability",
            prepared.get("placement_probability", 0)
        )
        prepared["readiness_score"] = prepared.get(
            "readiness_score",
            prepared.get("readiness", 0)
        )
        prepared["eligible_companies"] = prepared.get(
            "eligible_companies",
            prepared.get("companies", [])
        )
        prepared["companies"] = prepared["eligible_companies"]
        prepared["completed_certifications"] = (
            split_multiple_values(
                prepared.get(
                    "completed_certifications",
                    prepared.get("certification", [])
                )
            )
        )
        prepared["improvement_suggestions"] = prepared.get(
            "improvement_suggestions",
            prepared.get("areas", [])
        )
        prepared["areas"] = prepared[
            "improvement_suggestions"
        ]

        prepared_students.append(prepared)

    prepared_students.sort(
        key=lambda item: str(
            item.get("roll_no", "")
        ).upper()
    )

    total_students = len(prepared_students)
    high_chance_count = sum(
        str(item.get("status", "")).upper() == "HIGH"
        for item in prepared_students
    )
    medium_chance_count = sum(
        str(item.get("status", "")).upper() == "MEDIUM"
        for item in prepared_students
    )
    low_chance_count = sum(
        str(item.get("status", "")).upper() == "LOW"
        for item in prepared_students
    )

    def percentage(count):
        if total_students == 0:
            return 0
        return int(round(count / total_students * 100))

    return render_template(
        "admin_dashboard.html",
        students=prepared_students,
        student_records=prepared_students,
        records=prepared_students,
        reports=prepared_students,
        total_students=total_students,
        high_chance_count=high_chance_count,
        medium_chance_count=medium_chance_count,
        low_chance_count=low_chance_count,
        high_percentage=percentage(high_chance_count),
        medium_percentage=percentage(medium_chance_count),
        low_percentage=percentage(low_chance_count)
    )


# =========================================================
# STUDENT REPORT
# =========================================================

@app.route("/student-report/<roll_no>")
def student_report(roll_no):
    requested_roll_number = str(
        roll_no
    ).strip().upper()

    student_records = load_student_records()

    selected_student = None

    for student in student_records:
        student_roll_number = str(
            student.get(
                "roll_no",
                ""
            )
        ).strip().upper()

        if (
            student_roll_number
            == requested_roll_number
        ):
            selected_student = dict(
                student
            )
            break

    if selected_student is None:
        profiles = session.get(
            "student_profiles",
            {}
        )

        profile = profiles.get(
            requested_roll_number
        )

        if profile:
            form_data = profile.get(
                "form_data",
                {}
            )

            prediction_result = profile.get(
                "prediction_result",
                {}
            )

            selected_student = {
                **form_data,
                **prediction_result
            }

            selected_student[
                "completed_certifications"
            ] = profile.get(
                "completed_certifications",
                prediction_result.get(
                    "completed_certifications",
                    []
                )
            )

            selected_student[
                "history"
            ] = profile.get(
                "history",
                []
            )

    if selected_student is None:
        return render_template(
            "student_report.html",
            student={
                "name": "Student Not Found",
                "roll_no": requested_roll_number,
                "status": "Not Available",
                "probability": 0,
                "readiness_score": 0,
                "skills": [],
                "completed_certifications": [],
                "eligible_companies": [],
                "improvement_suggestions": []
            }
        ), 404

    selected_student[
        "eligible_companies"
    ] = selected_student.get(
        "eligible_companies",
        selected_student.get(
            "companies",
            []
        )
    )

    selected_student[
        "improvement_suggestions"
    ] = selected_student.get(
        "improvement_suggestions",
        selected_student.get(
            "areas",
            []
        )
    )

    selected_student[
        "skills"
    ] = selected_student.get(
        "skills_list",
        selected_student.get(
            "skills",
            []
        )
    )

    selected_student[
        "tenth_percentage"
    ] = selected_student.get(
        "tenth_percentage",
        selected_student.get(
            "tenth",
            "-"
        )
    )

    selected_student[
        "twelfth_percentage"
    ] = selected_student.get(
        "twelfth_percentage",
        selected_student.get(
            "twelfth",
            "-"
        )
    )

    selected_student[
        "logical_score"
    ] = selected_student.get(
        "logical_score",
        selected_student.get(
            "logical",
            0
        )
    )

    selected_student[
        "quantitative_score"
    ] = selected_student.get(
        "quantitative_score",
        selected_student.get(
            "quantitative",
            0
        )
    )

    selected_student[
        "verbal_score"
    ] = selected_student.get(
        "verbal_score",
        selected_student.get(
            "verbal",
            0
        )
    )

    selected_student[
        "communication_score"
    ] = selected_student.get(
        "communication_score",
        selected_student.get(
            "communication",
            0
        )
    )

    selected_student[
        "technical_score"
    ] = selected_student.get(
        "technical_score",
        selected_student.get(
            "technical",
            "NA"
        )
    )

    return render_template(
        "student_report.html",
        student=selected_student
    )


@app.route("/student-report/<roll_no>/download")
def download_student_report(roll_no):
    requested_roll_number = str(roll_no).strip().upper()
    selected_student = None

    for student in load_student_records():
        if str(student.get("roll_no", "")).strip().upper() == requested_roll_number:
            selected_student = dict(student)
            break

    if selected_student is None:
        profiles = session.get("student_profiles", {})
        profile = profiles.get(requested_roll_number)
        if profile:
            selected_student = {
                **(profile.get("form_data", {}) or {}),
                **(profile.get("prediction_result", {}) or {}),
                "completed_certifications": profile.get("completed_certifications", []),
                "history": profile.get("history", [])
            }

    if selected_student is None:
        return "Student report not found", 404

    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
            PageBreak, KeepTogether
        )
    except ImportError:
        return (
            "ReportLab is not installed. Run: pip install reportlab",
            500
        )

    def value(*keys, default="-"):
        for key in keys:
            item = selected_student.get(key)
            if item not in (None, "", []):
                return item
        return default

    def list_value(*keys):
        raw = value(*keys, default=[])
        return split_multiple_values(raw)

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"Student Placement Report - {requested_roll_number}"
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=25,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=5
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        alignment=TA_CENTER,
        textColor=colors.HexColor("#64748B"),
        fontSize=9,
        spaceAfter=14
    )
    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=colors.HexColor("#1E40AF"),
        spaceBefore=10,
        spaceAfter=7
    )
    body_style = ParagraphStyle(
        "BodySmall",
        parent=styles["BodyText"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155")
    )

    story = [
        Paragraph("SMART PLACEMENT PREDICTION SYSTEM", title_style),
        Paragraph("Student Placement Readiness Report", subtitle_style)
    ]

    summary_data = [
        ["Student Name", str(value("name", "student_name")), "Roll Number", requested_roll_number],
        ["Department", str(value("department", "course")), "Email", str(value("email"))],
        ["Placement Status", str(value("status", default="Not Analysed")), "Probability", f'{value("probability", "placement_probability", default=0)}%'],
        ["Readiness Score", f'{value("readiness_score", "readiness", default=0)}/100', "Total Improvement", f'+{value("total_improvement", "certification_improvement", "improvement_value", default=0)}%']
    ]
    summary_table = Table(summary_data, colWidths=[32*mm, 58*mm, 34*mm, 56*mm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTNAME", (2,0), (2,-1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0,0), (-1,-1), colors.HexColor("#334155")),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("LEFTPADDING", (0,0), (-1,-1), 7),
        ("RIGHTPADDING", (0,0), (-1,-1), 7),
        ("TOPPADDING", (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    story += [summary_table, Spacer(1, 8)]

    story.append(Paragraph("Academic Details", section_style))
    academic_data = [
        ["10th %", value("tenth_percentage", "tenth"), "12th %", value("twelfth_percentage", "twelfth")],
        ["UG %", value("ug_percentage"), "PG CGPA", value("pg_cgpa", "cgpa")],
        ["Internship", value("internship"), "Academic Score", value("academic", default="-")]
    ]
    academic_table = Table(academic_data, colWidths=[32*mm, 58*mm, 34*mm, 56*mm])
    academic_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.white),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#DCE3ED")),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTNAME", (2,0), (2,-1), "Helvetica-Bold"),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("LEFTPADDING", (0,0), (-1,-1), 7),
        ("TOPPADDING", (0,0), (-1,-1), 6),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    story.append(academic_table)

    story.append(Paragraph("Assessment Scores", section_style))
    scores = [
        ["Communication", value("communication_score", "communication", default=0),
         "Logical", value("logical_score", "logical", default=0),
         "Quantitative", value("quantitative_score", "quantitative", default=0)],
        ["Verbal", value("verbal_score", "verbal", default=0),
         "Technical", value("technical_score", "technical", default="NA"),
         "Aptitude", value("aptitude_score", default=0)]
    ]
    score_table = Table(scores, colWidths=[27*mm, 28*mm, 27*mm, 28*mm, 27*mm, 33*mm])
    score_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#EFF6FF")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#BFDBFE")),
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTNAME", (2,0), (2,-1), "Helvetica-Bold"),
        ("FONTNAME", (4,0), (4,-1), "Helvetica-Bold"),
        ("ALIGN", (1,0), (1,-1), "CENTER"),
        ("ALIGN", (3,0), (3,-1), "CENTER"),
        ("ALIGN", (5,0), (5,-1), "CENTER"),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING", (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    story.append(score_table)

    sections = [
        ("Skills", list_value("skills_list", "skills")),
        ("Completed Certifications", list_value("completed_certifications", "certification")),
        ("Eligible Companies", list_value("eligible_companies", "companies")),
        ("Improvement Suggestions", list_value("improvement_suggestions", "areas"))
    ]
    for heading, items in sections:
        story.append(Paragraph(heading, section_style))
        if items:
            rows = [[Paragraph(f"• {item}", body_style)] for item in items]
        else:
            rows = [[Paragraph("No information available.", body_style)]]
        section_table = Table(rows, colWidths=[180*mm])
        section_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
            ("BOX", (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
            ("INNERGRID", (0,0), (-1,-1), 0.25, colors.HexColor("#EEF2F7")),
            ("LEFTPADDING", (0,0), (-1,-1), 9),
            ("RIGHTPADDING", (0,0), (-1,-1), 9),
            ("TOPPADDING", (0,0), (-1,-1), 6),
            ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ]))
        story.append(section_table)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
        canvas.line(15*mm, 12*mm, 195*mm, 12*mm)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(15*mm, 8*mm, "Generated by Smart Placement Prediction System")
        canvas.drawRightString(195*mm, 8*mm, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    buffer.seek(0)

    safe_roll = "".join(ch for ch in requested_roll_number if ch.isalnum() or ch in "-_" )
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"Student_Report_{safe_roll}.pdf",
        mimetype="application/pdf"
    )


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():
    session.pop(
        "student_logged_in",
        None
    )

    session.pop(
        "student_roll_number",
        None
    )

    session.pop(
        "admin_logged_in",
        None
    )

    session.pop(
        "form_data",
        None
    )

    session.pop(
        "prediction_result",
        None
    )

    session.pop(
        "completed_certifications",
        None
    )

    return redirect(
        url_for("home")
    )


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":
    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000
    )