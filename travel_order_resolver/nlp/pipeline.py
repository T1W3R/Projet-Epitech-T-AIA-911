class NLPPipeline:

    def __init__(self, extractor, assigner, validator):
        self.extractor = extractor
        self.assigner = assigner
        self.validator = validator

    def process(self, sentence: str):
        """
        Process a sentence and return:
        - (departure, destination)
        - or "INVALID"
        """

        # 1️⃣ Extraction des lieux
        locations = self.extractor.extract(sentence)

        # 2️⃣ Attribution des rôles
        departure, destination = self.assigner.assign(sentence, locations)

        # 3️⃣ Validation
        if self.validator.validate(departure, destination):
            return departure, destination

        return "INVALID"