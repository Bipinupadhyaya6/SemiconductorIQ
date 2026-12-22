
"""SECOM data ingestion and quality validation."""
import json
from pathlib import Path

from machine_learning.secom_api.export import development


def load_and_validate():
    # Load the existing development dataset
    (train_x, train_y), (val_x, val_y) = development()

    # Validate dataset dimensions
    if train_x.shape != (1096, 590):
        raise ValueError("Invalid training dataset dimensions.")

    if val_x.shape != (235, 590):
        raise ValueError("Invalid validation dataset dimensions.")

    # Validate sensor column consistency
    if not train_x.columns.equals(val_x.columns):
        raise ValueError("Training and validation columns differ.")

    # Check labels
    if not set(train_y).issubset({0, 1}):
        raise ValueError("Invalid training labels.")

    if not set(val_y).issubset({0, 1}):
        raise ValueError("Invalid validation labels.")

    # Generate data quality report
    report = {
        "training_rows": len(train_x),
        "validation_rows": len(val_x),
        "sensor_columns": len(train_x.columns),
        "missing_values": int(train_x.isna().sum().sum()),
        "sensors_with_missing_values": int(
            train_x.isna().any().sum()
        ),
        "empty_sensors": int(
            train_x.isna().all().sum()
        ),
        "pass_labels": int((train_y == 0).sum()),
        "fail_labels": int((train_y == 1).sum())
    }

    # Save report to JSON
    output_dir = Path("data/processed")
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "secom_quality_report.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    print(f"\nReport saved to: {output_file}")

    return report


if __name__ == "__main__":
    result = load_and_validate()

    print("\nSECOM DATA QUALITY REPORT")
    print("------------------------")

    for key, value in result.items():
        print(f"{key}: {value}")
