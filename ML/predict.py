import os
import joblib
import pandas as pd


# ---------------------------------------------------------
# MODEL FILE PATH
# ---------------------------------------------------------

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

MODEL_PATH = os.path.join(
    BASE_DIR,
    "placement_model.pkl"
)


# ---------------------------------------------------------
# LOAD TRAINED MODEL
# ---------------------------------------------------------

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(
        "placement_model.pkl file project folder-la illa."
    )

try:
    model = joblib.load(MODEL_PATH)

except Exception as error:
    raise RuntimeError(
        f"Placement model load panna mudiyala: {error}"
    )


# ---------------------------------------------------------
# SAFE NUMBER CONVERSION
# ---------------------------------------------------------

def convert_to_float(value, default=0.0):
    try:
        return float(value)

    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------
# SCORE VALIDATION
# ---------------------------------------------------------

def validate_percentage(value, field_name):
    value = convert_to_float(value)

    if value < 0 or value > 100:
        raise ValueError(
            f"{field_name} value 0 to 100 kulla irukanum."
        )

    return value


# ---------------------------------------------------------
# WORK EXPERIENCE ENCODING
# ---------------------------------------------------------

def encode_work_experience(work_experience):
    accepted_values = [
        "yes",
        "1",
        "true",
        "completed",
        "available"
    ]

    if str(work_experience).strip().lower() in accepted_values:
        return 1

    return 0


# ---------------------------------------------------------
# PLACEMENT PREDICTION FUNCTION
# ---------------------------------------------------------

def predict_placement(
    ssc_percentage,
    hsc_percentage,
    degree_percentage,
    aptitude_score,
    pg_percentage,
    work_experience
):
    """
    Placement prediction generate pannum.

    Input order:
    1. 10th percentage
    2. 12th percentage
    3. UG percentage
    4. Aptitude score
    5. PG percentage
    6. Internship or work experience

    Return:
    prediction, probability, readiness_level
    """

    ssc_percentage = validate_percentage(
        ssc_percentage,
        "10th percentage"
    )

    hsc_percentage = validate_percentage(
        hsc_percentage,
        "12th percentage"
    )

    degree_percentage = validate_percentage(
        degree_percentage,
        "UG percentage"
    )

    aptitude_score = validate_percentage(
        aptitude_score,
        "Aptitude score"
    )

    pg_percentage = validate_percentage(
        pg_percentage,
        "PG percentage"
    )

    work_experience = encode_work_experience(
        work_experience
    )

    input_data = pd.DataFrame(
        [
            {
                "ssc_p": ssc_percentage,
                "hsc_p": hsc_percentage,
                "degree_p": degree_percentage,
                "etest_p": aptitude_score,
                "mba_p": pg_percentage,
                "workex": work_experience
            }
        ]
    )

    expected_features = [
        "ssc_p",
        "hsc_p",
        "degree_p",
        "etest_p",
        "mba_p",
        "workex"
    ]

    input_data = input_data[expected_features]

    try:
        prediction = int(
            model.predict(input_data)[0]
        )

        probabilities = model.predict_proba(
            input_data
        )[0]

        model_classes = list(
            model.classes_
        )

        if 1 in model_classes:
            placed_class_index = model_classes.index(1)

        else:
            placed_class_index = len(
                probabilities
            ) - 1

        placement_probability = (
            probabilities[placed_class_index] * 100
        )

    except Exception as error:
        raise RuntimeError(
            f"Prediction generate panna mudiyala: {error}"
        )

    placement_probability = round(
        float(placement_probability),
        2
    )

    if placement_probability >= 80:
        readiness_level = "HIGH"

    elif placement_probability >= 60:
        readiness_level = "MEDIUM"

    else:
        readiness_level = "LOW"

    return (
        prediction,
        placement_probability,
        readiness_level
    )