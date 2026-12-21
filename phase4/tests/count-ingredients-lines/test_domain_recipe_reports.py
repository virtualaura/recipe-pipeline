"""Offline boundary, decile and read-only population checks."""
import csv
from pathlib import Path
import sqlite3
import tempfile
import unittest

import domain_recipe_reports as r


class ReportsTest(unittest.TestCase):
    def test_every_boundary_is_in_one_band(self):
        sizes=[19,20,49,50,99,100,250,251,499,500,999,1000,4999,5000,5001]
        counts={str(i):n for i,n in enumerate(sizes)}
        rows=r.bands(counts)
        self.assertEqual([x['domains'] for x in rows[:-1]],[2,2,2,2,2,2,2,1])
        self.assertEqual(rows[-1]['recipes'],sum(sizes))

    def test_deciles_are_minimum_whole_domain_counts(self):
        counts={'big.example':80,'medium.example':15,'small.example':5}
        rows=r.deciles(counts)
        self.assertEqual([x['domains_needed'] for x in rows],[1,1,1,1,1,1,1,1,2,3])
        self.assertEqual(rows[0]['actual_percent_of_recipes'],80)
        self.assertEqual(rows[-1]['recipes_covered'],100)

    def test_empty_population_and_hostname_normalisation(self):
        self.assertEqual(r.bands({})[-1]['recipes'],0)
        self.assertTrue(all(x['domains_needed']==0 for x in r.deciles({})))
        self.assertEqual(r.domain('https://WWW.example.com./a'),'example.com')
        self.assertEqual(r.domain('https://other.example.com/a'),'other.example.com')

    def test_population_and_source_databases_unchanged(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);db=root/'join.db';pages=root/'phase4.db'
            with sqlite3.connect(db) as c:
                c.execute('CREATE TABLE recipe(url,rgd_ingredients,srp_ingredients_orig,source_store,srp_url_status,srp_url_http_code,srp_redirect_to_url,rgd_validation_status,srp_validation_status,recipe_name,language)')
                for host,lang,status in [('www.example.com','en','live'),('example.com','en','live'),('cookbooks.com','en','live'),('www.cookbooks.com','en','live'),('foreign.example','fr','live'),('dead.example','en','dead'),('short.example','en','live')]:
                    c.execute('INSERT INTO recipe VALUES(?,?,?,?,?,?,?,?,?,?,?)',('https://'+host+'/r','[]',None,'rgd',None,None,None,status,None,'Soup',lang))
            with sqlite3.connect(pages) as c:
                c.execute('CREATE TABLE page(url,store,missing,title,visible_chars,jsonld_recipes,microdata,plugin,ingredients_heading,ld_name)')
                for host in ['www.example.com','example.com','cookbooks.com','www.cookbooks.com','foreign.example','dead.example','short.example']:
                    c.execute('INSERT INTO page VALUES(?,?,?,?,?,?,?,?,?,?)',('https://'+host+'/r','rgd',0,'Soup',199 if host=='short.example' else 200,1,0,0,1,'Soup'))
            before=[p.read_bytes() for p in [db,pages]]
            repo=Path(__file__).resolve().parents[3]
            # Installed tests sit next to the script in phase4/tests/count-ingredients-lines.
            if not (repo/'monitor').is_dir():
                repo=Path('/Users/laura/GitHub-mini2025/recipe-global-database')
            r.run(db,pages,repo,root/'reports')
            self.assertEqual(before,[p.read_bytes() for p in [db,pages]])
            with (root/'reports/domain-recipe-bands-12OCT2026.csv').open() as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(rows[-1]['domains'],'1')
            self.assertEqual(rows[-1]['recipes'],'2')
            # The count-good ingredient result is intentionally irrelevant: both lists above are empty.
            r.run(db,pages,repo,root/'reports')  # Report overwrite allowed.


if __name__=='__main__':
    unittest.main()
