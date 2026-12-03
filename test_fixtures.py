"""Synthetic evidence used only by isolated integration tests."""
from model import TODAY, date, timedelta

def add_evidence(db):
    for i in range(1,6):
        rent = db.execute("select rent from pgs where id=?", (i,)).fetchone()[0]
        for student in [1, 4]:
            db.execute(
                "insert into verifications(pg,student,evidence,note,status) values(?,?, '', 'Test evidence approved','approved')",
                (i, student),
            )
            rating = ([5, 4, 4, 4, 5] if student == 1 else [4, 5, 5, 3, 4])[i - 1]
            body = [
                "The shared spaces are kept clean and the evening meals have a good variety.",
                "The entrance is staffed in the evening. Management explained the deposit terms when I moved in.",
            ][student == 4]
            if i == 4 and student == 4:
                body = "The rent suited my budget. My deposit arrived later than promised, and I had to follow up twice."
            rid = db.execute(
                "insert into reviews(pg,student,overall,cleanliness,management,body,status,created) values(?,?,?,?,?,?,'approved',?)",
                (i, student, rating, rating, 4, body + " Residence " + str(i), TODAY()),
            ).lastrowid
            db.execute(
                "insert into food_ratings values(?,?,?,?,?)",
                (rid, rating, 5 if i != 4 else 4, 3 if i == 2 else 4, rating),
            )
            db.execute(
                "insert into safety_ratings values(?,?,?,?,?)",
                (rid, 5, rating, 4, 4 if i in (3, 4) else 5),
            )
            db.execute(
                "insert into deposits values(?,?,?,?,?)",
                (
                    rid,
                    rent * 2,
                    (
                        "Delayed"
                        if i == 4 and student == 4
                        else ("Returned" if student == 4 else "Still resident")
                    ),
                    int(i == 4 and student == 4),
                    (
                        "Refund arrived two weeks late."
                        if i == 4 and student == 4
                        else "Written deposit terms provided."
                    ),
                ),
            )
        db.execute(
            "insert into photos(pg,uploader,path,source,created) values(?,1,?,'resident',?)",
            (
                i,
                "/static/images/update" + str(i) + ".jpg",
                (
                    date.today() - timedelta(days=36 if i == 5 else i * 2)
                ).isoformat(),
            ),
        )

    db.commit()
