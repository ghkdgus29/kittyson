-- The tables. Run on every start (db.py), so each statement has to be fine with what is already there.

-- One cat a day. The photo itself is a file: data/cats/daily/YYYY-MM-DD.jpg
CREATE TABLE IF NOT EXISTS cats (
    day      date PRIMARY KEY,
    source   text NOT NULL,              -- where the photo came from: pixabay, wikimedia
    photo_id text NOT NULL,              -- the photo's id there
    credit   jsonb,
    theme    jsonb NOT NULL              -- the text colors that suit the photo
);

-- Photos looked at and passed over: not a cat, or like the disliked ones. They are not looked at again.
CREATE TABLE IF NOT EXISTS skipped_photos (
    photo_id text PRIMARY KEY
);

-- One quote a day.
CREATE TABLE IF NOT EXISTS quotes (
    day    date PRIMARY KEY,
    line   text NOT NULL,
    by     text NOT NULL,
    source text NOT NULL,                -- claude, or where it was found
    credit jsonb
);

-- What people think of a day's cat and quote. One voter has one vote on each.
CREATE TABLE IF NOT EXISTS votes (
    day   date NOT NULL,
    kind  text NOT NULL CHECK (kind IN ('cat', 'quote')),
    voter uuid NOT NULL,                 -- made by the app, a new one for each day's cat and quote
    side  text NOT NULL CHECK (side IN ('up', 'down')),
    PRIMARY KEY (day, kind, voter)
);
