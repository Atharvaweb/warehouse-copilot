import numpy as np

from sklearn.linear_model import LogisticRegression


class SigmoidCalibrator:

    def __init__(self):

        self.model = LogisticRegression(
            C=1.0,
            max_iter=1000,
        )

    @staticmethod
    def transform_scores(probabilities):

        probabilities = np.asarray(
            probabilities,
            dtype=float,
        )

        if not np.isfinite(probabilities).all():
            raise ValueError("Non-finite probabilities")

        if (
            (probabilities < 0).any()
            or (probabilities > 1).any()
        ):
            raise ValueError("Invalid probabilities")

        probabilities = np.clip(
            probabilities,
            1e-6,
            1 - 1e-6,
        )

        logits = np.log(
            probabilities / (1 - probabilities)
        )

        return logits.reshape(-1, 1)

    def fit(
        self,
        probabilities,
        y,
        sample_weight=None,
    ):

        scores = self.transform_scores(
            probabilities
        )

        self.model.fit(
            scores,
            y,
            sample_weight=sample_weight,
        )

        if self.model.coef_[0, 0] <= 0:

            raise ValueError(
                "Calibration must preserve score ranking"
            )

        return self

    def predict(self, probabilities):

        scores = self.transform_scores(
            probabilities
        )

        return self.model.predict_proba(
            scores
        )[:, 1]