CREATE TABLE stores(email TEXT PRIMARY KEY, salt TEXT NOT NULL, password TEXT NOT NULL, data TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 0);
--> statement-breakpoint
CREATE TABLE sessions(token TEXT PRIMARY KEY, email TEXT NOT NULL, expiry INTEGER NOT NULL);
--> statement-breakpoint
CREATE TABLE limits(k TEXT PRIMARY KEY, n INTEGER NOT NULL, expiry INTEGER NOT NULL);
