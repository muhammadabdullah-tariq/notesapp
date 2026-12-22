FROM postgres:16

# The postgres image runs every .sql file in this folder the first time
# it starts with an empty data directory.
COPY init.sql /docker-entrypoint-initdb.d/01-init.sql

EXPOSE 5432
