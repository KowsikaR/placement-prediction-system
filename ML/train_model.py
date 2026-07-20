import os
import sys

import joblib
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split


# ---------------------------------------------------------
# PROJECT FILE PATHS
# ---------------------------------------------------------

ML_DIR = os.path.dirname(
    os.path.abspath(__file__)
)

PROJECT_DIR = os.path.dirname(
    ML_DIR
)

DATASET_PATH = os.path.join(
    PROJECT_DIR,
    "Placement_data_full_class.csv"
)

MODEL_PATH = os.path.join(
    PROJECT_DIR,
    "placement_model.pkl"
)


# ---------------------------------------------------------
# REQUIRED DATASET COLUMNS
# ---------------------------------------------------------

FEATURE_COLUMNS = [
    "ssc_p",
    "hsc_p",
    "degree_p",
    "etest_p",
    "mba_p",
    "workex"
]

TARGET_COLUMN = "status"


# ---------------------------------------------------------
# LOAD DATASET
# ---------------------------------------------------------

def load_dataset():
    if not os.path.exists(DATASET_PATH):
        raise FileNotFoundError(
            "Placement_data_full_class.csv project folder-la illa."
        )

    try:
        dataset = pd.read_csv(
            DATASET_PATH
        )

    except Exception as error:
        raise RuntimeError(
            f"Dataset read panna mudiyala: {error}"
        )

    return dataset


# ---------------------------------------------------------
# VALIDATE DATASET
# ---------------------------------------------------------

def validate_dataset(dataset):
    required_columns = (
        FEATURE_COLUMNS
        + [TARGET_COLUMN]
    )

    missing_columns = [
        column
        for column in required_columns
        if column not in dataset.columns
    ]

    if missing_columns:
        raise ValueError(
            "Dataset-la indha required columns illa: "
            + ", ".join(missing_columns)
        )

    if dataset.empty:
        raise ValueError(
            "Dataset empty-ah irukku."
        )


# ---------------------------------------------------------
# CLEAN WORK EXPERIENCE COLUMN
# ---------------------------------------------------------

def encode_work_experience(value):
    value = str(value).strip().lower()

    positive_values = [
        "yes",
        "y",
        "1",
        "true"
    ]

    if value in positive_values:
        return 1

    return 0


# ---------------------------------------------------------
# CLEAN TARGET COLUMN
# ---------------------------------------------------------

def encode_placement_status(value):
    value = str(value).strip().lower()

    placed_values = [
        "placed",
        "place",
        "yes",
        "1",
        "true"
    ]

    if value in placed_values:
        return 1

    return 0


# ---------------------------------------------------------
# PREPROCESS DATASET
# ---------------------------------------------------------

def preprocess_dataset(dataset):
    working_data = dataset[
        FEATURE_COLUMNS
        + [TARGET_COLUMN]
    ].copy()

    working_data["workex"] = (
        working_data["workex"].apply(
            encode_work_experience
        )
    )

    working_data[TARGET_COLUMN] = (
        working_data[TARGET_COLUMN].apply(
            encode_placement_status
        )
    )

    numeric_columns = [
        "ssc_p",
        "hsc_p",
        "degree_p",
        "etest_p",
        "mba_p"
    ]

    for column in numeric_columns:
        working_data[column] = pd.to_numeric(
            working_data[column],
            errors="coerce"
        )

    working_data = working_data.dropna(
        subset=FEATURE_COLUMNS
        + [TARGET_COLUMN]
    )

    for column in numeric_columns:
        working_data = working_data[
            working_data[column].between(
                0,
                100
            )
        ]

    working_data["workex"] = (
        working_data["workex"].astype(int)
    )

    working_data[TARGET_COLUMN] = (
        working_data[TARGET_COLUMN].astype(int)
    )

    if working_data.empty:
        raise ValueError(
            "Cleaning mudinja piragu valid records illa."
        )

    if working_data[TARGET_COLUMN].nunique() < 2:
        raise ValueError(
            "Dataset-la Placed and Not Placed rendu classes-um venum."
        )

    return working_data


# ---------------------------------------------------------
# TRAIN LOGISTIC REGRESSION MODEL
# ---------------------------------------------------------

def train_model(dataset):
    features = dataset[
        FEATURE_COLUMNS
    ]

    target = dataset[
        TARGET_COLUMN
    ]

    (
        x_train,
        x_test,
        y_train,
        y_test
    ) = train_test_split(
        features,
        target,
        test_size=0.20,
        random_state=42
    )

    placement_model = LogisticRegression(
        max_iter=2000,
        solver="liblinear",
        random_state=42
    )

    placement_model.fit(
        x_train,
        y_train
    )

    predicted_values = placement_model.predict(
        x_test
    )

    model_accuracy = accuracy_score(
        y_test,
        predicted_values
    )

    return (
        placement_model,
        model_accuracy,
        y_test,
        predicted_values,
        len(x_train),
        len(x_test)
    )


# ---------------------------------------------------------
# SAVE TRAINED MODEL
# ---------------------------------------------------------

def save_model(placement_model):
    try:
        joblib.dump(
            placement_model,
            MODEL_PATH
        )

    except Exception as error:
        raise RuntimeError(
            f"Model save panna mudiyala: {error}"
        )

    if not os.path.exists(MODEL_PATH):
        raise RuntimeError(
            "Model file create aagala."
        )


# ---------------------------------------------------------
# MAIN TRAINING PROCESS
# ---------------------------------------------------------

def main():
    print("=" * 55)
    print("SMART PLACEMENT PREDICTION MODEL TRAINING")
    print("=" * 55)

    print(
        f"\nDataset path:\n{DATASET_PATH}"
    )

    print(
        f"\nModel save path:\n{MODEL_PATH}"
    )

    dataset = load_dataset()

    validate_dataset(
        dataset
    )

    cleaned_dataset = preprocess_dataset(
        dataset
    )

    print(
        "\nValid dataset records:",
        len(cleaned_dataset)
    )

    print(
        "Placed records:",
        int(
            cleaned_dataset[
                TARGET_COLUMN
            ].sum()
        )
    )

    print(
        "Not placed records:",
        int(
            (
                cleaned_dataset[
                    TARGET_COLUMN
                ] == 0
            ).sum()
        )
    )

    (
        placement_model,
        model_accuracy,
        y_test,
        predicted_values,
        training_records,
        testing_records
    ) = train_model(
        cleaned_dataset
    )

    save_model(
        placement_model
    )

    print(
        "\nTraining records:",
        training_records
    )

    print(
        "Testing records:",
        testing_records
    )

    print(
        "\nModel Accuracy:",
        f"{model_accuracy * 100:.2f}%"
    )

    print(
        "\nClassification Report:"
    )

    print(
        classification_report(
            y_test,
            predicted_values,
            target_names=[
                "Not Placed",
                "Placed"
            ],
            zero_division=0
        )
    )

    print(
        "Model saved successfully."
    )

    print(
        f"Saved model:\n{MODEL_PATH}"
    )

    print("=" * 55)


# ---------------------------------------------------------
# RUN TRAINING
# ---------------------------------------------------------

if __name__ == "__main__":
    try:
        main()

    except Exception as error:
        print(
            "\nModel training failed:"
        )

        print(
            error
        )

        sys.exit(1)