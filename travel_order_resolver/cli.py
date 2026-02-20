import sys

from nlp import NLPPipeline
from nlp.entity_extractor import EntityExtractor
from nlp.role_assigner import RoleAssigner
from nlp.validator import OrderValidator


def main():
    pipeline = NLPPipeline(
        extractor=EntityExtractor(),
        assigner=RoleAssigner(),
        validator=OrderValidator()
    )

    for line in sys.stdin:
        line = line.strip()

        if not line:
            continue

        try:
            sentence_id, sentence = line.split(",", 1)
        except ValueError:
            print("FORMAT_ERROR")
            continue

        result = pipeline.process(sentence)

        if result == "INVALID":
            print(f"{sentence_id},INVALID")
        else:
            departure, destination = result
            print(f"{sentence_id},{departure},{destination}")


if __name__ == "__main__":
    main()