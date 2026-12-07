"""Підрахунок SUS за десятьма відповідями кожного учасника."""
import argparse
import csv
from statistics import mean


def score(answers):
    if len(answers) != 10 or any(not 1 <= value <= 5 for value in answers):
        raise ValueError("Вкажіть 10 оцінок від 1 до 5.")
    return 2.5 * sum(value - 1 if i % 2 == 0 else 5 - value
                     for i, value in enumerate(answers))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    args = parser.parse_args()
    scores = []
    with open(args.csv, encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            if all(not row[f"q{i}"].strip() for i in range(1, 11)):
                continue
            value = score([int(row[f"q{i}"]) for i in range(1, 11)])
            scores.append(value)
            print(f"{row['participant']}: {value:.1f}")
    if scores:
        print(f"SUS: {mean(scores):.1f} (n={len(scores)})")
    else:
        print("Анкет ще не заповнено.")


if __name__ == "__main__":
    main()
