"""A review is consumed exactly once, before dispatch to a target."""

import json

from sqlalchemy import delete

from .access import digest
from .intelligence import Problem
from .store import Review, now


def binding(session, user, target, url, action, sql, effective, tables):
    return digest(
        json.dumps(
            [
                "policy-v1",
                session,
                user.id,
                target.workspace,
                target.id,
                url,
                action,
                sql,
                effective,
                tables,
            ],
            sort_keys=True,
            default=str,
        )
    )


def issue(db, key):
    db.execute(delete(Review).where(Review.expires <= now()))
    review = Review(binding=key, expires=now() + 120)
    db.add(review)
    db.flush()
    return review


def consume(db, review_id, key):
    result = db.execute(
        delete(Review).where(
            Review.id == review_id, Review.binding == key, Review.expires > now()
        )
    )
    if result.rowcount != 1:
        raise Problem(
            "Review missing, changed, expired or already used. Review the statement again."
        )
    db.commit()
