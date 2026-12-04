"""Synthetic evidence used only by isolated integration tests."""
from model import TODAY, date, timedelta


TEST_PG_NAMES = ("Nestly QA Residence", "Nestly QA Whitefield")


def add_evidence(db):
    residents = [db.execute(
        "insert into users(name,email,password,role) values(?,?,'unused','student')",
        ("Fixture resident "+str(i),f"fixture-{i}@qa.invalid"),
    ).lastrowid for i in (1,2)]
    pgs = []
    for name, locality, rent, ratings in (
        (TEST_PG_NAMES[0], "Koramangala", 15000, (4, 5)),
        (TEST_PG_NAMES[1], "Whitefield", 10000, (3, 4)),
    ):
        pid = db.execute(
            """insert into pgs(owner,name,description,address,city,locality,rent,deposit,facilities,
            food,safety,contact,rooms,lat,lon,status,featured,demo)
            values(2,?,'Test-only listing','10 Test Road','Bangalore',?,?,?,'Laundry',
            'Test meals','Test entry','qa@example.invalid',2,12.9352,77.6245,'approved',0,0)""",
            (name, locality, rent, rent * 2),
        ).lastrowid
        pgs.append(pid)
        for student, rating in zip(residents, ratings):
            db.execute(
                "insert into verifications(pg,student,evidence,note,status) values(?,?, '', 'Test evidence approved','approved')",
                (pid, student),
            )
            rid = db.execute(
                "insert into reviews(pg,student,overall,cleanliness,management,body,status,created) values(?,?,?,?,?,?,'approved',?)",
                (pid, student, rating, rating, 4, "Isolated test review.", TODAY()),
            ).lastrowid
            db.execute(
                "insert into food_ratings values(?,?,?,?,?)",
                (rid, rating, 5, 4, rating),
            )
            db.execute(
                "insert into safety_ratings values(?,?,?,?,?)",
                (rid, 5, rating, 4, 4),
            )
            db.execute(
                "insert into deposits values(?,?,?,?,?)",
                (rid, rent * 2, "Still resident", 0, "Test-only deposit terms."),
            )
        db.execute(
            "insert into photos(pg,uploader,path,source,created) values(?,?,?,'resident',?)",
            (
                pid,
                residents[0], "/static/images/update1.jpg",
                (date.today() - timedelta(days=2)).isoformat(),
            ),
        )
    db.commit()
    return tuple(pgs)
