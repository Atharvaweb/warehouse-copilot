import math


def evaluate_ranking(
    retrieved_ids,
    relevant_ids,
    k=5,
    mrr_k=10,
):

    if k <= 0 or mrr_k <= 0:

        raise ValueError(
            "Evaluation cutoffs must be positive"
        )

    relevant = set(relevant_ids)

    if not relevant:

        raise ValueError(
            "Ranking metrics require relevant evidence labels"
        )

    if len(retrieved_ids) != len(set(retrieved_ids)):

        raise ValueError(
            "Duplicate retrieved identifiers"
        )

    top_results = retrieved_ids[:k]

    hits = sum(

        identifier in relevant

        for identifier in top_results
    )

    precision = hits / k

    recall = hits / len(relevant)

    hit_rate = float(hits > 0)

    reciprocal_rank = 0.0

    for rank, identifier in enumerate(
        retrieved_ids[:mrr_k],
        start=1,
    ):

        if identifier in relevant:

            reciprocal_rank = 1.0 / rank

            break

    dcg = sum(

        1.0 / math.log2(rank + 1)

        for rank, identifier in enumerate(
            top_results,
            start=1,
        )

        if identifier in relevant
    )

    ideal_hits = min(
        len(relevant),
        k,
    )

    idcg = sum(

        1.0 / math.log2(rank + 1)

        for rank in range(
            1,
            ideal_hits + 1,
        )
    )

    ndcg = dcg / idcg

    return {

        "precision_at_5": precision,

        "recall_at_5": recall,

        "hit_rate_at_5": hit_rate,

        "mrr_at_10": reciprocal_rank,

        "ndcg_at_5": ndcg,
    }