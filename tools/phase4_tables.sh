#!/bin/sh
# Size of every table of state/phase4.db, without its indexes. Read-only. Writes docs/results/phase4-tables.csv
cd "$(dirname "$0")/.." || exit 1
out=docs/results/phase4-tables.csv
echo "table,read by the path,MB" > $out
for t in $(sqlite3 -readonly state/phase4.db "select name from sqlite_master where type='table' and name not like 'sqlite%'" ); do
  case $t in page|redirect|phrase_memory) u=yes ;; *) u=no ;; esac
  [ "$t" = page ] && continue   # the rest of the file; reading its size takes minutes
  echo "$t,$u,$(sqlite3 -readonly -cmd '.timeout 20000' state/phase4.db "select round(sum(pgsize)/1e6,1) from dbstat where name='$t' and aggregate=1")" &
done >> $out
wait
awk -F, '$2=="no"{n++; s+=$3} END{print n" unused tables, "s" MB"}' $out
