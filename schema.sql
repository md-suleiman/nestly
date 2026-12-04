PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE COLLATE NOCASE NOT NULL,password TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('student','owner','admin')),active INTEGER DEFAULT 1,demo INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS pgs(id INTEGER PRIMARY KEY,owner INTEGER NOT NULL REFERENCES users,name TEXT NOT NULL,description TEXT NOT NULL,address TEXT NOT NULL,city TEXT NOT NULL,locality TEXT NOT NULL,rent INTEGER NOT NULL CHECK(rent>0),deposit INTEGER NOT NULL CHECK(deposit>=0),sharing TEXT NOT NULL DEFAULT 'Unspecified',gender TEXT NOT NULL DEFAULT 'Unspecified',facilities TEXT NOT NULL,food TEXT NOT NULL,safety TEXT NOT NULL,contact TEXT NOT NULL,rooms INTEGER NOT NULL CHECK(rooms>=0),lat REAL,lon REAL,status TEXT DEFAULT 'pending',featured INTEGER DEFAULT 0,demo INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS verifications(id INTEGER PRIMARY KEY,pg INTEGER NOT NULL REFERENCES pgs,student INTEGER NOT NULL REFERENCES users,evidence TEXT NOT NULL,submitted_at TEXT,note TEXT NOT NULL,status TEXT DEFAULT 'pending',UNIQUE(pg,student));
CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY,pg INTEGER NOT NULL REFERENCES pgs,student INTEGER NOT NULL REFERENCES users,overall INTEGER,cleanliness INTEGER,management INTEGER,body TEXT NOT NULL,status TEXT DEFAULT 'pending',created TEXT NOT NULL,residency_status TEXT NOT NULL DEFAULT 'previously',UNIQUE(pg,student));
CREATE TABLE IF NOT EXISTS food_ratings(review INTEGER PRIMARY KEY REFERENCES reviews,taste INTEGER,hygiene INTEGER,variety INTEGER,meal_quality INTEGER);
CREATE TABLE IF NOT EXISTS safety_ratings(review INTEGER PRIMARY KEY REFERENCES reviews,security INTEGER,cctv INTEGER,neighborhood INTEGER,curfew INTEGER);
CREATE TABLE IF NOT EXISTS deposits(review INTEGER PRIMARY KEY REFERENCES reviews,amount INTEGER,refund TEXT,dispute INTEGER,experience TEXT);
CREATE TABLE IF NOT EXISTS photos(id INTEGER PRIMARY KEY,pg INTEGER NOT NULL REFERENCES pgs,uploader INTEGER NOT NULL REFERENCES users,path TEXT NOT NULL,source TEXT NOT NULL CHECK(source IN ('owner','resident')),created TEXT NOT NULL,status TEXT DEFAULT 'published',caption TEXT NOT NULL DEFAULT '',is_cover INTEGER NOT NULL DEFAULT 0 CHECK(is_cover IN (0,1)));
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY,pg INTEGER NOT NULL REFERENCES pgs,photo INTEGER REFERENCES photos,reporter INTEGER NOT NULL REFERENCES users,reason TEXT NOT NULL,status TEXT DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS login_attempts(key TEXT PRIMARY KEY,started INTEGER,attempts INTEGER);


CREATE TABLE IF NOT EXISTS favourites(student INTEGER NOT NULL REFERENCES users, pg INTEGER NOT NULL REFERENCES pgs, PRIMARY KEY(student,pg));
CREATE TABLE IF NOT EXISTS schema_updates(version INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS uploads(name TEXT PRIMARY KEY, category TEXT NOT NULL, content BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS reviews_pg_status ON reviews(pg,status);
CREATE INDEX IF NOT EXISTS photos_pg_status ON photos(pg,status);
CREATE UNIQUE INDEX IF NOT EXISTS pgs_illustration_identity ON pgs(name,city,locality) WHERE demo=1;

CREATE TABLE IF NOT EXISTS practice_reviews(student INTEGER NOT NULL REFERENCES users,pg INTEGER NOT NULL REFERENCES pgs,body TEXT NOT NULL,stars INTEGER NOT NULL,created TEXT NOT NULL,PRIMARY KEY(student,pg));
CREATE TABLE IF NOT EXISTS pg_activity(pg INTEGER NOT NULL REFERENCES pgs,event TEXT NOT NULL,quantity INTEGER NOT NULL DEFAULT 1,practice INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(pg,event,practice));
CREATE TABLE IF NOT EXISTS practice_stays(id INTEGER PRIMARY KEY,student INTEGER NOT NULL REFERENCES users,pg INTEGER NOT NULL REFERENCES pgs,start_date TEXT NOT NULL,end_date TEXT,status TEXT NOT NULL CHECK(status IN ('current','completed')),practice_verified INTEGER NOT NULL DEFAULT 1 CHECK(practice_verified=1),UNIQUE(student,pg));
CREATE TABLE IF NOT EXISTS preview_feedback(id INTEGER PRIMARY KEY,pg INTEGER NOT NULL REFERENCES pgs,practice_stay INTEGER UNIQUE REFERENCES practice_stays(id),source TEXT NOT NULL CHECK(source IN ('sample','practice')),body TEXT NOT NULL,overall INTEGER NOT NULL CHECK(overall BETWEEN 1 AND 5),cleanliness INTEGER NOT NULL CHECK(cleanliness BETWEEN 1 AND 5),management INTEGER NOT NULL CHECK(management BETWEEN 1 AND 5),taste INTEGER NOT NULL CHECK(taste BETWEEN 1 AND 5),hygiene INTEGER NOT NULL CHECK(hygiene BETWEEN 1 AND 5),variety INTEGER NOT NULL CHECK(variety BETWEEN 1 AND 5),meal_quality INTEGER NOT NULL CHECK(meal_quality BETWEEN 1 AND 5),security INTEGER NOT NULL CHECK(security BETWEEN 1 AND 5),cctv INTEGER NOT NULL CHECK(cctv BETWEEN 1 AND 5),neighborhood INTEGER NOT NULL CHECK(neighborhood BETWEEN 1 AND 5),curfew INTEGER NOT NULL CHECK(curfew BETWEEN 1 AND 5),amount INTEGER NOT NULL CHECK(amount>=0),refund TEXT NOT NULL,dispute INTEGER NOT NULL CHECK(dispute IN (0,1)),experience TEXT NOT NULL,resident_context TEXT NOT NULL,created TEXT NOT NULL,residency_status TEXT NOT NULL DEFAULT 'previously' CHECK(residency_status IN ('currently','previously')));
CREATE TABLE IF NOT EXISTS practice_photos(id INTEGER PRIMARY KEY,stay INTEGER NOT NULL REFERENCES practice_stays(id),path TEXT NOT NULL,caption TEXT NOT NULL,created TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS preview_feedback_pg ON preview_feedback(pg);
CREATE INDEX IF NOT EXISTS practice_stays_student ON practice_stays(student,status);
CREATE INDEX IF NOT EXISTS practice_photos_stay ON practice_photos(stay);
